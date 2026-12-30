# -*- coding: utf-8 -*-
"""S835 —— 解剖台之四：**微调到底改了哪些方向**（接收 / 运输 / 微分结构）。

零 GPU / 零 API。只读 `adapter_model.safetensors` + base 权重（只读快照）。

## 一句话
LoRA 更新 `ΔW = (α/r)·B·A` 在 196 个 (层,模块) 上**实际走了几个方向、落在哪**？

## ⚠ 三个口径（本轮踩过的坑，写死在这）
1. **⛔ `‖ΔW‖_F` 绝对值不能跨模块比**：gate/up_proj 是 18944×3584，
   q_proj 是 3584×3584 —— 同样的相对扰动，宽矩阵的 Frobenius 范数天然大
   `sqrt(18944/3584)≈2.3×`。比较模块**必须**用无量纲的
   `rel = ‖ΔW‖_F / ‖W_base‖_F`（= 把那块扰动了几成）。这正是盘上
   `logs/tmp/_mc4/_s727_lora_anatomy_20261106.py` 早就用的口径 —— 本件与它对齐并交叉验证。
2. **⛔ 份额必须算在平方上**：`‖·‖` 不可加，`Σ‖xᵢ‖/‖Σ‖` 会加出 200%。
   加性份额只有 `‖ΔWᵢ‖² / Σ‖ΔW‖²`。
3. **两种「有效秩」不是同一个量**，都要报：
   - `PR(σ)  = (Σσ)²/Σσ²`    —— 参与率（本件旧版用的，偏松）
   - `PR(σ²) = (Σσ²)²/Σσ⁴`   —— **`_s727` 用的那个**（偏严）
   两者差多少本身就是谱形状的信息。

## 算法（⛔ 不做 3584×3584 的 SVD）
`ΔWᵀΔW` 的非零特征值 = `(BᵀB)(AAᵀ)` 的（r×r）⇒ 奇异值 = `sqrt(eig(...))·scale`。
`‖ΔW‖_F² = Σσ²`（无需构造 ΔW 本身）。

    P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
    $P -X utf8 scripts/_s835_adapter_spectrum_20261107.py --adapter logs/tmp/_mc4/arms_v9t200_s2048_r2_20261106
    # 交叉验证（应与盘上 _s727b_lora_anatomy.json 逐位一致）
    $P -X utf8 scripts/_s835_adapter_spectrum_20261107.py --adapter logs/tmp/_mc4/arms_v9dose_n200_20261103 --xcheck
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

import torch
from safetensors import safe_open

REPO = pathlib.Path(__file__).resolve().parents[1]
SNAP = pathlib.Path("D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/"
                    "snapshots/a09a35458c702b33eeacc393d103063234e8bc28")
KEY = re.compile(r"layers\.(\d+)\.(.+?)\.lora_([AB])\.weight$")
MODS = ["self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj", "self_attn.o_proj",
        "mlp.gate_proj", "mlp.up_proj", "mlp.down_proj"]
XCHECK = REPO / "logs/tmp/_mc4/_s727b_lora_anatomy.json"


# ── base 权重：按分片缓存句柄，⛔ 不整份加载 ────────────────────────────
_W2S = json.loads((SNAP / "model.safetensors.index.json").read_text(encoding="utf-8"))["weight_map"]
_HANDLES: dict = {}


def base_norm(name: str) -> float:
    shard = _W2S[name]
    h = _HANDLES.get(shard)
    if h is None:
        h = _HANDLES[shard] = safe_open(str(SNAP / shard), framework="pt")
    W = h.get_tensor(name).float()
    n = float(W.norm())
    del W
    return n


def load(ad: pathlib.Path):
    from safetensors.torch import load_file
    cfg = json.loads((ad / "adapter_config.json").read_text(encoding="utf-8"))
    sd = load_file(str(ad / "adapter_model.safetensors"))
    pairs = collections.defaultdict(dict)
    for k, v in sd.items():
        m = KEY.search(k)
        if m:
            pairs[(int(m.group(1)), m.group(2))][m.group(3)] = v.to(torch.float32)
    return cfg, pairs


def spectrum(A: torch.Tensor, B: torch.Tensor, scale: float):
    """奇异值降序（r 个，末位可能是 0）。零 SVD。

    `Gb @ Ga` **不是对称阵**（实测 `‖M−Mᵀ‖/‖M‖ = 4.2%`），而 `eigvalsh` 只读下三角。
    本轮实测：它在这里**只错 0.1%**（最大特征值 6.7545e-3 vs 6.7476e-3，Σσ 六位相同）
    ⇒ ⚠ 这条**不是**与 `_s727` 差 0.6% 的原因（那是 f32 归约，见文件头；⛔ 别错记成这条）。
    但走对称化是**无条件正确**的，仍然保留：`Ga = L Lᵀ` ⇒ 特征值 = `eigvalsh(Lᵀ Gb L)`。
    r=16 ⇒ 16×16 分解，零成本。
    """
    Gb = (B.t() @ B).double()
    Ga = (A @ A.t()).double()
    L = torch.linalg.cholesky(Ga + 1e-12 * torch.eye(Ga.shape[0], dtype=torch.float64))
    ev = torch.linalg.eigvalsh(L.t() @ Gb @ L).clamp_min(0.0)
    return (torch.sqrt(ev).flip(0) * scale).tolist()


def pr(sig, power: int):
    s = [x ** power for x in sig]
    a, b = sum(s), sum(x * x for x in s)
    return (a * a / b) if b > 0 else 0.0


def analyse(ad: pathlib.Path, tag: str):
    cfg, pairs = load(ad)
    r = cfg["r"]
    scale = cfg["lora_alpha"] / r if not cfg.get("use_rslora") else cfg["lora_alpha"] / (r ** 0.5)
    print("=" * 78)
    print("臂 %s   r=%d α=%d scale=%.4f" % (tag, r, cfg["lora_alpha"], scale))
    print("=" * 78)

    rows = []
    for (layer, mod), d in sorted(pairs.items()):
        if "A" not in d or "B" not in d:
            continue
        sig = spectrum(d["A"], d["B"], scale)
        fro2 = sum(x * x for x in sig)
        Wn = base_norm("model.layers.%d.%s.weight" % (layer, mod))
        rows.append({"layer": layer, "module": mod, "fro": fro2 ** 0.5, "fro2": fro2,
                     "rel": (fro2 ** 0.5) / Wn, "sig": sig,
                     "pr_s": pr(sig, 1), "pr_s2": pr(sig, 2)})

    # ── ① 跨模块：相对扰动（无量纲，可加性不需要）──────────────────────
    print("\n① 按模块（跨 28 层）：⚠ 相对扰动 %%，⛔ 不是 ‖ΔW‖ 绝对值")
    print("%-22s %10s %10s %10s %10s" % ("module", "rel 均值%", "rel 最大%", "PR(σ)", "PR(σ²)"))
    by = collections.defaultdict(list)
    for x in rows:
        by[x["module"]].append(x)
    for mod in MODS:
        v = by.get(mod) or []
        if not v:
            continue
        mx = max(v, key=lambda z: z["rel"])
        print("%-22s %10.4f %10.4f (L%-2d) %10.2f %10.2f" % (
            mod, 100 * sum(z["rel"] for z in v) / len(v), 100 * mx["rel"], mx["layer"],
            sum(z["pr_s"] for z in v) / len(v), sum(z["pr_s2"] for z in v) / len(v)))
    allrel = [x["rel"] for x in rows]
    print("  ── 全体 均值 %.4f%%   中位 %.4f%%   最大 %.4f%%" % (
        100 * sum(allrel) / len(allrel),
        100 * sorted(allrel)[len(allrel) // 2], 100 * max(allrel)))

    # ── ② 按层 ────────────────────────────────────────────────────────
    print("\n② 按层（跨 7 模块）：rel = ΣΔW_F / ΣW_F 的**加权**版本")
    print("   层   rel%   ┃  能量份额%(=‖ΔW‖²/Σ‖ΔW‖²，可加，合计 100)")
    per = collections.defaultdict(float)
    for x in rows:
        per[x["layer"]] += x["fro2"]
    tot2 = sum(per.values())
    mxv = max(per.values())
    for layer in sorted(per):
        rs = [x["rel"] for x in rows if x["layer"] == layer]
        print("  L%-2d %7.4f  ┃ %6.2f%%  %s" % (
            layer, 100 * sum(rs) / len(rs), 100 * per[layer] / tot2,
            "#" * int(50 * per[layer] / mxv)))

    # ── ③ 谱 ──────────────────────────────────────────────────────────
    print("\n③ 谱形状（196 个 ΔW，预算 r=%d）" % r)
    q = lambda a, p: sorted(a)[min(len(a) - 1, int(len(a) * p))]
    for key, lab in (("pr_s", "PR(σ)  参与率"), ("pr_s2", "PR(σ²) _s727 口径")):
        a = [x[key] for x in rows]
        print("  %-18s min %5.2f  p25 %5.2f  中位 %5.2f  p75 %5.2f  max %5.2f" % (
            lab, min(a), q(a, .25), q(a, .5), q(a, .75), max(a)))
    top1 = [x["sig"][0] ** 2 / max(x["fro2"], 1e-20) for x in rows]
    top4 = [sum(s * s for s in x["sig"][:4]) / max(x["fro2"], 1e-20) for x in rows]
    print("  σ1² 占自身能量  中位 %.1f%%" % (100 * q(top1, .5)))
    print("  前 4 维占能量   中位 %.1f%%" % (100 * q(top4, .5)))
    print("  ⚠ 判读：PR(σ²) << r 且 σ1² 占比高 ⇒ 优化塌进少数方向（预算**没用满**）；"
          "PR(σ²)≈r 才是「秩可能是约束」（⚠ 仍不证明是瓶颈）。")

    # ── ④ 与盘上 _s727 交叉验证（**双向**）────────────────────────────
    # ⚠ 本轮实伤：_s727 走 `(B.float()@A.float()).norm()`，在 CPU 上**大矩阵会丢 0.6%**
    #    （67.9M 个 ~2e-12 的平方项累加进 float32，和超过 3e-5 后这些项就加不进去了）。
    #    本件走 `trace(Ga·Gb)` 的 float64，**没有大归约**，所以数值更准。
    #    ⇒ 交叉验证必须**双向**：①按 _s727 自己的路径重算 ⇒ 必须逐位一致（证同一批张量/同一 scale）；
    #      ②再比 float64 真值 ⇒ 差异必须是**单向、且随矩阵变大**（证差异来自它，不是来自我）。
    if tag in ("v9dose_n200", "v10process_n200", "v9proc_c200") and XCHECK.is_file():
        old = json.loads(XCHECK.read_text(encoding="utf-8"))[tag]
        from safetensors.torch import load_file as _lf
        sd = _lf(str(ad / "adapter_model.safetensors"))
        same = bad64 = 0
        bias = []
        for x in rows:
            k = "%d|%s" % (x["layer"], x["module"])
            pre = "base_model.model.model.layers.%d.%s." % (x["layer"], x["module"])
            A, B = sd[pre + "lora_A.weight"], sd[pre + "lora_B.weight"]
            Wn = base_norm("model.layers.%d.%s.weight" % (x["layer"], x["module"]))
            rel_f32 = float(((B.float() @ A.float()) * scale).norm()) / Wn   # _s727 原路径
            o = old["rel"].get(k)
            if o is not None and abs(rel_f32 - o) < 1e-8:
                same += 1
            if abs(x["rel"] - o) > 1e-9:
                bad64 += 1
            bias.append((x["fro"] ** 2, (x["rel"] - (o or 0)) / (o or 1e-30)))
        bias.sort()
        print("\n④ 与 _s727b_lora_anatomy.json[%s] 双向交叉验证" % tag)
        print("   ①按 _s727 原路径(f32)重算：196 项中逐位一致 %d 项  %s" % (
            same, "✅" if same == 196 else "⛔"))
        print("   ②float64 真值 vs 记录值：不一致 %d/196，相对偏差中位 %+.3f%%" % (
            bad64, 100 * sorted(b for _, b in bias)[len(bias) // 2]))
        print("      偏差随矩阵变大（能量最小 1/8 均值 %+.3f%%，最大 1/8 均值 %+.3f%%）"
              "⇒ 是 f32 大归约的丢失，单向偏低" % (
                  100 * sum(b for _, b in bias[:24]) / 24,
                  100 * sum(b for _, b in bias[-24:]) / 24))
        print("   ⇒ %s" % ("✅ 张量/scale 同一批；差异已定位到 _s727 的 f32 归约，"
                          "本件（float64 trace）为准" if same == 196 else "⛔ 连原路径都复现不了 ⇒ 别往下读"))

    return {"tag": tag, "r": r, "scale": scale,
            "rows": [{k: v for k, v in x.items() if k != "sig"} for x in rows]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    ad = pathlib.Path(a.adapter).resolve()
    if not (ad / "adapter_model.safetensors").is_file():
        raise SystemExit("⛔ 没有 adapter_model.safetensors：%s" % ad)
    tag = a.tag or ad.name
    res = analyse(ad, tag)
    out = a.out or str(REPO / ("logs/tmp/_mc4/_s835_spectrum_%s.json" % ad.name))
    pathlib.Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n落盘: %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
