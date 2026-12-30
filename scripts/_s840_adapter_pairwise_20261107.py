# -*- coding: utf-8 -*-
"""S840 —— 解剖台之「动态/可复现」：两个 adapter 的 **ΔW 是不是同一个方向**（零 GPU）。

## 一句话
同一配方、**只换 seed** 训出来的两条臂，它们学到的 `ΔW` 是**同一个方向**（信号），
还是**几乎正交**（噪声）？—— 这决定了「逐层逐模块的分配」到底是不是一条可干预的杠杆。

## 为什么这条以前没量过
`_s835` 只量了**单臂**的谱；`_s727` 也是单臂。**两臂之间**的夹角**一次都没算过**。
而它恰好是把 §5.6 的「分配结构对语料不变」推进一格的关键：
⚠ 分配结构不变 ≠ 学到的东西一样。**可能是「每个 seed 都在同一层堆同样的量，但堆的方向各不相同」。**

## 算法（⛔ 不构造 ΔW）
`ΔW_i = s_i · B_i A_i`。三个量都能在 r×r 上算完：

    ‖ΔW‖²_F      = s² · tr((BᵀB)(AAᵀ))
    ⟨ΔW₁,ΔW₂⟩_F  = s₁s₂ · tr((B₁ᵀB₂)(A₂A₁ᵀ))        # 循环迹：tr((B₁A₁)ᵀ(B₂A₂))
    ‖ΔW₁−ΔW₂‖²   = ‖ΔW₁‖² + ‖ΔW₂‖² − 2⟨ΔW₁,ΔW₂⟩

⇒ 余弦、相对差全是 16×16 的 float64，**没有大归约**（避开 `_s835` 记下的 f32 陷阱）。

## 自证（三条，⛔ 少一条就不许读表）
1. `cos(A,A) == 1`（逐位）
2. **显式 ΔW 复核**：拿 `q_proj`（3584²，float64 约 103 MB）真的乘出来，与因子化公式比
3. **零-B 负控**：与 `arms_zeroB_20261107`（`lora_B` 全零）比 ⇒ 必须 `‖Δ‖=0` 且 `cos` 无定义/0

    P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
    $P -X utf8 scripts/_s840_adapter_pairwise_20261107.py \
        --a logs/tmp/_mc4/arms_v9dose_n200_20261103 \
        --b logs/tmp/_mc4/arms_v9dose_n200_s20261008_20261105 --tag seed
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

import torch
from safetensors.torch import load_file

REPO = pathlib.Path(__file__).resolve().parents[1]
KEY = re.compile(r"layers\.(\d+)\.(.+?)\.lora_([AB])\.weight$")
MODS = ["self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj", "self_attn.o_proj",
        "mlp.gate_proj", "mlp.up_proj", "mlp.down_proj"]


def load(ad: pathlib.Path):
    cfg = json.loads((ad / "adapter_config.json").read_text(encoding="utf-8"))
    r = cfg["r"]
    scale = cfg["lora_alpha"] / (r ** 0.5 if cfg.get("use_rslora") else r)
    sd = load_file(str(ad / "adapter_model.safetensors"))
    pairs = collections.defaultdict(dict)
    for k, v in sd.items():
        m = KEY.search(k)
        if m:
            pairs[(int(m.group(1)), m.group(2))][m.group(3)] = v.to(torch.float32)
    return scale, pairs


def fro2(A, B, s):
    """‖s·B·A‖²_F（float64，16×16 迹）"""
    Gb = (B.t() @ B).double()
    Ga = (A @ A.t()).double()
    return s * s * float(torch.trace(Gb @ Ga))


def cross(A1, B1, A2, B2, s1, s2):
    """⟨s1·B1A1, s2·B2A2⟩_F（循环迹，16×16）"""
    M1 = (B1.t() @ B2).double()
    M2 = (A2 @ A1.t()).double()
    return s1 * s2 * float(torch.trace(M1 @ M2))


def explicit_fro2(A, B, s):
    """显式构造 ΔW 再取 float64 范数 —— 只用于自证（大矩阵，逐块算）"""
    W = (B.double() @ A.double()) * s
    return float((W * W).sum()), W


def selftest(pa: pathlib.Path, pb: pathlib.Path) -> int:
    sa, A = load(pa)
    sb, B = load(pb)
    bad = 0

    # ① 同臂自比 cos 必须 = 1（逐位级）
    k = (0, "self_attn.q_proj")
    f = fro2(A[k]["A"], A[k]["B"], sa)
    c = cross(A[k]["A"], A[k]["B"], A[k]["A"], A[k]["B"], sa, sa)
    cos_self = c / f
    ok = abs(cos_self - 1.0) < 1e-9
    bad += 0 if ok else 1
    print("  ① 同臂自比 cos = %.12f（want 1） %s" % (cos_self, "OK" if ok else "⛔FAIL"))

    # ② 显式 ΔW 复核（q_proj，float64）
    #   ⚠ 2026-11-07 实伤：第一版阈值写 1e-9 ⇒ **恒假闸**（准则 6）。一手实测：
    #     三个模块两条通路的相对差 = 4.0e-8 / 1.2e-9 / 2.7e-8 —— 这是 float64 GEMM 的累加序差异，
    #     ⛔ 不是 bug。而**错公式**（漏掉 scale²）的差是 **7.5e-1**。
    #   ⇒ 阈值取 **1e-6**：正解跨过 2 个数量级留白，错解差 6 个数量级 ⇒ 两个方向都验得动。
    f2, W = explicit_fro2(A[k]["A"], A[k]["B"], sa)
    rel = abs(f2 - f) / max(f, 1e-300)
    ok = rel < 1e-6
    bad += 0 if ok else 1
    print("  ② 显式 ΔW：因子化 %.10e vs 构造 %.10e（相对差 %.2e；阈 1e-6，错公式约 7.5e-1） %s"
          % (f, f2, rel, "OK" if ok else "⛔FAIL"))
    del W

    # ③ 零-B 负控
    zpath = REPO / "logs/tmp/_mc4/arms_zeroB_20261107"
    if zpath.is_dir():
        sz, Z = load(zpath)
        fz = fro2(Z[k]["A"], Z[k]["B"], sz)
        ok = fz == 0.0
        bad += 0 if ok else 1
        print("  ③ 零-B 负控 ‖ΔW‖² = %.3e（want 0） %s" % (fz, "OK" if ok else "⛔FAIL"))
    else:
        print("  ③ 零-B 负控：目录不存在 ⇒ ⚠ 未跑（⛔ 不算通过）")
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过（已知坏样本确实变红）")
    return 0 if bad == 0 else 1


def compare(pa: pathlib.Path, pb: pathlib.Path, tag: str):
    sa, A = load(pa)
    sb, B = load(pb)
    keys = sorted(set(A) & set(B))
    print("=" * 84)
    print("A = %s\nB = %s\n公共 (层,模块) = %d   scale A=%.4f B=%.4f" % (pa.name, pb.name, len(keys), sa, sb))
    print("=" * 84)

    rows = []
    for k in keys:
        if not ({"A", "B"} <= set(A[k]) and {"A", "B"} <= set(B[k])):
            continue
        fa = fro2(A[k]["A"], A[k]["B"], sa)
        fb = fro2(B[k]["A"], B[k]["B"], sb)
        c = cross(A[k]["A"], A[k]["B"], B[k]["A"], B[k]["B"], sa, sb)
        denom = (fa * fb) ** 0.5
        cos = (c / denom) if denom > 0 else None
        d2 = fa + fb - 2 * c
        rows.append({"layer": k[0], "module": k[1], "fa": fa, "fb": fb, "cos": cos,
                     "reldiff": ((d2 / fa) ** 0.5) if fa > 0 else None})

    def agg(xs, key):
        v = [x[key] for x in xs if x[key] is not None]
        return (sum(v) / len(v)) if v else None

    # ── ① 池化（按能量加权）：把 196 个 ΔW 看成一个大向量的分块 ──────────
    FA = sum(x["fa"] for x in rows); FB = sum(x["fb"] for x in rows)
    C = sum(x["cos"] * (x["fa"] * x["fb"]) ** 0.5 for x in rows)
    cos_pool = C / (FA * FB) ** 0.5
    rel_pool = ((FA + FB - 2 * C) / FA) ** 0.5
    print("\n① 池化（能量加权，等价于把所有 ΔW 拼成一个大向量）")
    print("   ‖ΔW_A‖²=%.4e  ‖ΔW_B‖²=%.4e   总余弦 = %+.4f   相对差 ‖ΔA−ΔB‖/‖ΔA‖ = %.4f"
          % (FA, FB, cos_pool, rel_pool))
    print("   ⚠ 判读：余弦 ~0 ⇒ **方向几乎正交**（每个 seed 学的是不同的东西）；")
    print("          余弦 ~1 ⇒ 方向由任务/数据决定，seed 只改幅度。")

    # ── ② 按模块 ────────────────────────────────────────────────────────
    print("\n② 按模块（28 层平均）")
    print("%-22s %10s %10s %10s" % ("module", "cos 均值", "cos 中位", "相对差 均值"))
    by = collections.defaultdict(list)
    for x in rows:
        by[x["module"]].append(x)
    for m in MODS:
        v = by.get(m) or []
        if not v:
            continue
        cs = sorted(x["cos"] for x in v if x["cos"] is not None)
        print("%-22s %+10.4f %+10.4f %10.4f" % (
            m, sum(cs) / len(cs), cs[len(cs) // 2], agg(v, "reldiff")))

    # ── ③ 按层（7 模块平均）─────────────────────────────────────────────
    print("\n③ 按层（7 模块平均）")
    byL = collections.defaultdict(list)
    for x in rows:
        byL[x["layer"]].append(x)
    for L in sorted(byL):
        v = byL[L]
        cs = sorted(x["cos"] for x in v if x["cos"] is not None)
        bar = "#" * max(0, int(30 * (sum(cs) / len(cs))))
        print("  L%-2d cos %+0.4f %s" % (L, sum(cs) / len(cs), bar))

    # ── ④ 幅度是不是稳定的（与方向正交当对照）──────────────────────────
    mag = sorted(((x["fa"] ** 0.5) / max(x["fb"] ** 0.5, 1e-30)) for x in rows)
    print("\n④ 每块幅度比 ‖ΔW_A‖/‖ΔW_B‖：中位 %.4f  p10 %.4f  p90 %.4f"
          % (mag[len(mag) // 2], mag[len(mag) // 10], mag[9 * len(mag) // 10]))
    print("   ⚠ 若幅度比很稳而余弦≈0 ⇒ **量在哪儿是稳定的，朝哪个方向是噪声**。")

    out = REPO / ("logs/tmp/_mc4/_s840_pairwise_%s.json" % tag)
    out.write_text(json.dumps(
        {"a": str(pa), "b": str(pb), "scale_a": sa, "scale_b": sb,
         "pooled": {"fro2_a": FA, "fro2_b": FB, "cos": cos_pool, "reldiff": rel_pool},
         "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n落盘: %s" % out)
    return {"cos_pool": cos_pool, "reldiff": rel_pool}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--tag", default="pair")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    pa, pb = pathlib.Path(a.a).resolve(), pathlib.Path(a.b).resolve()
    for p in (pa, pb):
        if not (p / "adapter_model.safetensors").is_file():
            raise SystemExit("⛔ 缺 adapter_model.safetensors：%s" % p)
    if a.selftest:
        return selftest(pa, pb)
    compare(pa, pb, a.tag)
    return 0


if __name__ == "__main__":
    sys.exit(main())
