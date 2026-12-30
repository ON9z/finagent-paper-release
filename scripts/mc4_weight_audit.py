# -*- coding: utf-8 -*-
"""MC-4 · **权重层审计** —— 判 (i) vs (ii) 的**决定性**判据（顾问第 24 轮 G1 逐字给的伪码）。

出处（逐字）：`docs/audit-20261008/deepseek-mc4-round24-probe-result-20261008.md` 的 G1 第 2 条：
    对每个目标 `Linear4bit`：
        Wq, qs = B_nf4_layer.weight.data, B_nf4_layer.weight.quant_state
        W  = dequantize_4bit(Wq, qs)
        Δ  = scaling * (lora_B @ lora_A)
        Wm = W + Δ
        Qm = quantize_4bit(Wm, quant_type="nf4", blocksize=qs.blocksize)
    比较：
      · `Qm.packed == B_nf4.weight.data` 且 `M_nf4` 最终权重也 == `B_nf4` ⇒ **(i) 成立**，
        Δ 被最终 NF4 取整抹到**同一组 code**；
      · `Qm != B_nf4` 但 `M_nf4 == B_nf4` ⇒ **merge 路径没按预期落权重**，类似 (ii)；
      · `Qm == M_nf4 != B_nf4` 但分数仍一样 ⇒ **不是 (i)**，是评测/输出不敏感。

⚠ 顾问 G1 逐字告诫我上一版的措辞病：「通过/失败逐条一致 **≠ 生成逐字一致，更 ≠ Δ 张量为零，
  更 ≠ 最终 NF4 权重逐位相同**」⇒ 本脚本量的**正是最后那一条**。

⭐⭐ **主口径（本版定死）**：`Qm_peftfaithful` —— 它就是上面那段顾问伪码**逐字**实现
  （`W = dequantize_4bit(Wq, qs)` → `Δ = scaling*(B@A)` → `Wm = W + Δ` → `quantize_4bit(Wm, ...)`，
  全程**没有** bf16 降位 —— 因为 `W` 是 bf16 而 `Δ` 是 **fp32**（探针实测），`bf16 + fp32` 自动提升到 fp32）。
  ⚠ 实测它**逐层等于** peft `merge_and_unload()` 的落盘权重（252/252）。
  对照变体 `Qm_b16downcast` = 我先前自加的「先把和降到 bf16 再量化」⇒ ⛔ **不是**顾问伪码，⛔ 不参与三分支判定。

⚠⚠ **曾把对照变体当成主口径（真错，已修）**：我一度拿 bf16 降位那条（232/252）去判三分支 ⇒
  把「Qm == M_nf4」判成不成立；而那 20 层的差**是我自己复刻不忠实**，⛔ 不是 peft 的行为。
  ⭐ 教训 = 准则 23：写下一条谓词后要问「它该用在几处？」—— 我一度只修了 ③，①② 还挂在错口径上。

⭐ 本版补两件（上一版的量**看不全**）：
  1. ⭐ **反量化后逐元素比**（`frac_elems_differing` / `max_abs_diff`）——
     ⛔ 只比 packed code byte 会漏掉「同一组 code 配不同的 scale 也是不同的权重」。
  2. ⭐ 直接量 **`Qm == M_nf4` ？** —— 顾问三分支里，它决定 (ii) 与「第三种（不是 (i)）」的分界。
     ⚠ 两条支路**各算一次**（主/对照），报告里同名带后缀，⛔ 不混。
  3. ⭐ **复刻是否连尺度都一致**（`Qm` 的 `absmax` 码 == `M_nf4` 落盘的 `absmax` 码）——
     ⛔ 只比 `packed` 只证到一半：packed 同而尺度不同 ⇒ 反量化结果**仍会不同**。
     实测：忠实复刻 **252/252** 一致；对照变体(bf16 降位) **0/252** ⇒ 它是**另一个**量化，⛔ 不是复刻。
  4. ⭐ **比例类聚合的两个口径**（`mean_*` = 逐层平权 vs `pooled_*` = 元素加权池化）**都报**。
     ⚠⚠ 实测同一 232 层：平权 **0.105305** vs 池化 **0.059398**（差 1.8×）。
     ⭐ 那个差**不是测量误差**、也**不是尺子不一**（`probe_two_replicas.py` 证过：我的复刻与 peft 落盘
     packed 相同、`absmax` 码 0/8192 不同、反量化差异逐层相等）—— **差只来自加权**。
     ⚠ 大 MLP 层元素多而比例低 ⇒ 平权会**系统性偏高** ⇒ ⛔ 单报一个数会骗人。

⚠⚠ **上一版三处实测真错（都已被本版修掉，⛔ 别再犯）**：
  1. **名字口径不一致**：LoRA 层名带 peft 前缀 `base_model.model.`，而未包装底模的名字不带
     ⇒ 按名字配对 ⇒ 252 层**全部**落进 skip ⇒ 打印「审计层数 = 0」而**看起来只是没数据**。
     ⭐ 正解 = 从 LoRA 包装层自己拿 `base_layer`（名字由构造保证一致，⛔ 不做字符串对缝）。
  2. **没有下界断言**：所以上面那次塌陷**不会红**。本版 `assert` 审到的层数 == LoRA 层数。
  3. ⚠⚠ **反量化比较的 dtype 口径不一致（2026-10-09 实测）**：`dequantize_4bit` 的输出精度取自
     `quant_state.dtype`；peft 的 merge **从 fp32 再量化** ⇒ `M_nf4` 的 dtype = **fp32**，
     而 `B_nf4` 的 = **bf16** ⇒ 直接对减 = 比「fp32 值 vs bf16 值」⇒ 差异比例 **0.8929**。
     ⭐ 那是**口径差**：把两侧都强制 bf16 后，**code 相同**的 232 层差异比例 = **0.0594**、
     **code 不同**的 20 层 = **0.2522**（独立探针 `logs/tmp/_mc4/probe_dequant_common_dtype.py`）。
     ⛔ 这个数**曾被我读成「权重被改掉 89%」** ⇒ 故本版一律走 `_deq(..., dt)` 强制同精度。

⭐ 全程 **CPU**（`device_map={"": "cpu"}`）—— ⛔ 不与评测抢显存，也⛔ 不写生产库。
⛔ 用 venv 跑。
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import pathlib
import sys
import time

os.environ["HF_HUB_OFFLINE"] = "1"


def _deq(pk, qs, dt=None):
    """反量化，⭐ 可**强制**输出精度。

    ⚠⚠ 为什么必须有这个（实测真错，2026-10-09）：`dequantize_4bit` 的输出精度取自
    `quant_state.dtype`，而 peft 的 merge 是**从 fp32 再量化**的 ⇒ `M_nf4` 的 `quant_state.dtype
    = torch.float32`，而底模 `B_nf4` 的是 `torch.bfloat16`。
    ⛔ 直接两侧对减 ⇒ 比的是「bf16 舍入值 vs 全精度值」⇒ 差异比例 0.8929
    —— 那**是口径差，⛔ 不是权重差**（三条独立探针实测：见 `logs/tmp/_mc4/probe_dequant_common_dtype.py`）。
    ⭐ 正解 = 两侧**强制同一 dtype** 再比；默认取 bf16（= 模型实际的 compute dtype）。
    """
    if dt is None:
        return BF.dequantize_4bit(pk, qs)
    q = copy.copy(qs)                 # ⚠ 浅拷 ⇒ 张量共享，⛔ 不动原状态
    q.dtype = dt
    return BF.dequantize_4bit(pk, q)

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
SNAP = ("C:/Users/<USER>/.cache/huggingface/hub/"
        "models--Qwen--Qwen2.5-3B-Instruct/snapshots/aa8e72537993ba99e69dfaafa59ed015b17504d1")

import torch                                                             # noqa: E402
import bitsandbytes.functional as BF                                     # noqa: E402
from transformers import AutoModelForCausalLM, BitsAndBytesConfig        # noqa: E402
from peft import PeftModel                                               # noqa: E402


def _bnb():
    return BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                              bnb_4bit_compute_dtype=torch.bfloat16,
                              bnb_4bit_use_double_quant=True)


def _load_nf4_cpu():
    return AutoModelForCausalLM.from_pretrained(SNAP, quantization_config=_bnb(),
                                                device_map={"": "cpu"})


def _sha(t) -> str:
    """打包权重的内容哈希 —— ⛔ 不把 1.6 GB 权重留在内存里，只留指纹。"""
    return hashlib.sha1(t.detach().reshape(-1).contiguous().cpu().numpy().tobytes()).hexdigest()


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", default="logs/tmp/_mc4/probe_adapter")
    ap.add_argument("--out", default="logs/tmp/_mc4/weight_audit.json")
    a = ap.parse_args()
    adapter = str((REPO / a.adapter).resolve())

    print("=== ① 载入 NF4 底模（CPU）+ adapter（⛔ 不 merge）===", flush=True)
    base = _load_nf4_cpu()
    q_layers = {n: m for n, m in base.named_modules() if type(m).__name__ == "Linear4bit"}
    print(f"  NF4 底模量化层（未包装模型的名字）= {len(q_layers)}")

    peft_m = PeftModel.from_pretrained(base, adapter)
    loras = {}
    for n, m in peft_m.named_modules():
        if hasattr(m, "lora_A") and hasattr(m, "lora_B") and len(list(m.lora_A.keys())):
            loras[n] = m
    print(f"  挂上 adapter 的层 = {len(loras)}")
    if not loras:
        print("⛔ 没找到任何 LoRA 层 ⇒ 审计无意义")
        return 2

    # ⭐ 按 `base_layer` 对齐（⛔ 不做字符串对缝 —— 上一版就是死在这一步）
    q_by_lora = {}
    for n, m in loras.items():
        bl = getattr(m, "base_layer", None)
        if bl is not None and hasattr(getattr(bl, "weight", None), "quant_state"):
            q_by_lora[n] = bl
    print(f"  ⭐ 能在【同一个名字下】找到量化底层的 = {len(q_by_lora)}", flush=True)
    if not q_by_lora:
        print("⛔ LoRA 层下找不到量化底层 ⇒ 审计无意义")
        return 2
    # ⭐ 名字口径的**唯一桥**：按**对象身份**把 peft 前缀名映射回未包装模型的名字
    #   （⛔ 上一版在 ③ 又用带前缀的名字去查无前缀的字典 ⇒ 可比层数塌成 0 而不红）
    base_name_of = {id(m): k for k, m in q_layers.items()}
    assert len(base_name_of) == len(q_layers), "⛔ 底模层对象身份不唯一"
    for n, l4 in q_by_lora.items():
        assert id(l4) in base_name_of, f"⛔ {n} 的 base_layer 不在未包装底模里 ⇒ 名字桥断了"

    print("\n=== ② 逐层算 Qm = quantize_4bit(dequant(W) + Δ)（顾问伪码）===", flush=True)
    print("  ⭐ 主口径 = Qm_peftfaithful（忠实复刻 peft 求值路径：dequant bf16 + fp32 delta ⇒ fp32 和"
          " ⇒ 从 fp32 量化）——⭐ 它**同时就是**顾问 G1 伪码逐字 ⇒ 三分支判据用它", flush=True)
    print("  ⚠ 对照 = Qm_b16downcast（我先前自加的「先降到 bf16 再量化」变体）"
          " —— ⛔ 不是顾问伪码，只用来**检验**「Qm 与 M_nf4 的分歧 = 求值路径」这个解释"
          "（⚠ 上一条解释已被否证一次）", flush=True)
    per_layer, sha_b16, sha_faithful = [], {}, {}
    sha_qs_peft_absmax, sha_qs_b16_absmax = {}, {}     # ⭐ 复刻是否连**尺度**都一致
    for idx, (n, lm) in enumerate(loras.items()):
        l4 = q_by_lora.get(n)
        if l4 is None:
            per_layer.append({"layer": n, "skip": "该 LoRA 层下没有量化底层"})
            continue
        A = lm.lora_A["default"].weight.detach()          # (r, in)
        B = lm.lora_B["default"].weight.detach()          # (out, r)
        scaling = float(lm.scaling["default"])
        Wq = l4.weight.data.contiguous()
        qs = l4.weight.quant_state
        W_native = BF.dequantize_4bit(Wq, qs)              # ⚠ peft 用的就是这一支（原生 dtype）
        W = W_native.float()
        delta = (B.float() @ A.float()) * scaling
        if tuple(delta.shape) != tuple(W.shape):
            per_layer.append({"layer": n, "skip": f"形状不符 {tuple(delta.shape)} vs {tuple(W.shape)}"})
            continue
        if idx == 0:
            print(f"  [探针] qs.absmax: dtype={qs.absmax.dtype} shape={tuple(qs.absmax.shape)} "
                  f"· blocksize={qs.blocksize} · double_quant={hasattr(qs, 'state2') and qs.state2 is not None} "
                  f"· dequant 原生 dtype={W_native.dtype} · lora dtype={B.dtype}", flush=True)
        # 支路 A = ⚠ **不是**顾问伪码 —— 是我先前自加的一个「先降到 bf16 再量化」变体
        #   （顾问 G1 伪码里**没有** `.to(bfloat16)` 这一步）⇒ 它只作对照，⛔ 不参与三分支判定
        Qm_b16, qs_m_b16 = BF.quantize_4bit((W + delta).to(torch.bfloat16), blocksize=qs.blocksize,
                                            compress_statistics=True, quant_type="nf4")
        # 支路 C = **忠实**复刻 peft（读源码得到，⛔ 不是猜的）：
        #   ⭐ 它**同时就是**顾问 G1 伪码逐字（`W = dequantize_4bit(Wq, qs)` → `Δ = scaling*(B@A)`
        #      → `Wm = W + Δ` → `quantize_4bit(Wm, ...)`，全程**无 bf16 降位**）⇒ 三分支判据用【这一条】
        #   `dequantize_bnb_weight()` → bf16 ｜ `get_delta_weight()` → `transpose(B@A, False) * scaling`
        #     ⚠ `transpose(w, False)` 在 fan_in_fan_out=False 时是**恒等**；B/A 是 **fp32**（探针实测）
        #   ⇒ `bf16 + fp32` **自动提升到 fp32** ⇒ `Params4bit(...)` 从 **fp32** 量化
        #   ⚠ 支路 A 把和先降到 bf16 ⇒ 是**另一个**变体，**不是**忠实复刻（⚠ 它**没删**，留在报告里当对照）
        Qm_peft, qs_m_peft = BF.quantize_4bit(W + delta, blocksize=qs.blocksize,
                                              compress_statistics=True, quant_type="nf4")
        assert Qm_b16.numel() == Wq.numel() == Qm_peft.numel(), \
            f"{n}: 打包尺寸不符 {Qm_b16.numel()} / {Qm_peft.numel()} vs {Wq.numel()}"
        n_el = Qm_b16.numel()
        code_dif = int((Qm_b16.reshape(-1) != Wq.reshape(-1)).sum())
        code_dif_c = int((Qm_peft.reshape(-1) != Wq.reshape(-1)).sum())
        # ⭐ 顾问第 25 轮 G3 的判据⑤ 逐字口径 = 「NF4 data **code** 元素数」——
        #   ⚠ 而上面 `code_dif_c` 数的是**字节**（1 字节 = 2 个 4-bit code）⇒ **粒度比事实粗一档**
        #     （准则 29）⇒ 字节比例 ≥ code 比例。这里补**逐 code**（解半字节）的口径，两个都报。
        #   ⭐ 差异计数对「哪个 nibble 属于哪个元素」**不敏感** ⇒ ⛔ 不需要知道打包交错序。
        _hi_p, _lo_p = (Qm_peft.reshape(-1) >> 4) & 0xF, Qm_peft.reshape(-1) & 0xF
        _hi_b, _lo_b = (Wq.reshape(-1) >> 4) & 0xF, Wq.reshape(-1) & 0xF
        code_el_dif = int((_hi_p != _hi_b).sum()) + int((_lo_p != _lo_b).sum())
        n_code_el = 2 * n_el
        # ⭐ 反量化后逐元素比 —— ⛔ code 相同但 scale 不同也是不同的权重
        #   ⭐ 主口径 = 忠实复刻那条（= 顾问伪码）；⚠ bf16 降位那条只留当对照
        #   ⚠⚠ 两侧**强制 bf16**（= compute dtype）再比 —— 见 `_deq()` 的告诫
        Wm_back_c = _deq(Qm_peft, qs_m_peft, torch.bfloat16).float()
        Wm_back = _deq(Qm_b16, qs_m_b16, torch.bfloat16).float()
        deq_dif = int((Wm_back.reshape(-1) != W.reshape(-1)).sum())
        deq_dif_c = int((Wm_back_c.reshape(-1) != W.reshape(-1)).sum())
        deq_max = float((Wm_back - W).abs().max())
        deq_max_c = float((Wm_back_c - W).abs().max())
        # ⚠⛔ 上一版这里拿 `qs.absmax` 当「取整格」的尺子 —— **错的**：
        #    探针实测 `qs.absmax.dtype == torch.uint8`（double-quant 把 absmax 自己也量化了）
        #    ⇒ 那是**未反量化的码值**，拿它算「Δ 相当于几个格」是**代理量当锚点**（准则 16）⇒ 已撤。
        per_layer.append({
            "layer": n,
            "n_code_bytes": n_el,
            "code_bytes_differing": code_dif_c,                       # ⭐ 主 = 忠实复刻
            "frac_code_bytes_differing": round(code_dif_c / n_el, 6),
            # ⭐ G3 判据⑤ 的**逐字口径**（code 元素，⛔ 不是字节）
            "n_codes": n_code_el,
            "codes_differing": code_el_dif,
            "frac_codes_differing": round(code_el_dif / n_code_el, 6),
            "code_bytes_differing_b16downcast": code_dif,
            "n_elems": int(W.numel()),
            "elems_dequant_differing": deq_dif_c,
            "frac_elems_dequant_differing": round(deq_dif_c / W.numel(), 6),
            "max_abs_diff_dequant": deq_max_c,
            "elems_dequant_differing_b16downcast": deq_dif,
            "frac_elems_dequant_differing_b16downcast": round(deq_dif / W.numel(), 6),
            "max_abs_diff_dequant_b16downcast": deq_max,
            "delta_absmax": float(delta.abs().max()),
            "delta_absmean": float(delta.abs().mean()),
            "W_absmean": float(W.abs().mean()),
            "delta_over_W_absmean": (round(float(delta.abs().mean()) / float(W.abs().mean()), 8)
                                     if float(W.abs().mean()) else None),
            "Qm_peftfaithful_packed_equals_B_nf4": bool(code_dif_c == 0),
            # ⚠⚠ 顾问第 25 轮 G1② 点出的**真缺口**：我前面那个「absmax 252/252 一致」
            #   是【我的复刻 vs peft 落盘】，⛔ 不是【Qm vs B_nf4】⇒ 它证不了 (i) 里
            #   「NF4 权重**值**全同」那一半（packed 同而 scale 不同 ⇒ 权重仍不同）。
            #   ⭐ 补这一条，才让「(i) 逐字被否」覆盖 data code **和** scale code 两面。
            "Qm_peftfaithful_absmax_equals_B_nf4": bool(_sha(qs_m_peft.absmax) == _sha(qs.absmax)),
            "Qm_peftfaithful_dequant_equals_B_nf4": bool(deq_dif_c == 0),
            "Qm_b16downcast_packed_equals_B_nf4": bool(code_dif == 0),
            "Qm_b16downcast_dequant_equals_B_nf4": bool(deq_dif == 0),
        })
        # ⭐ 留到 ③ 比 `Qm == M_nf4`；⚠ **键 = 未包装底模的名字**（走身份桥，⛔ 不用 LoRA 前缀名）
        bn = base_name_of[id(l4)]
        sha_faithful[bn], sha_b16[bn] = _sha(Qm_peft), _sha(Qm_b16)
        # ⭐ 只比 packed 还不够 —— 还要比 **尺度码**（`absmax`）：
        #   ⚠ 独立探针实测（`probe_two_replicas.py`）：我的复刻 vs peft 落盘的 absmax 码 **0/8192 不同**
        #      ⇒ 这才是「复刻是否**完整**」的判据（⛔ packed 相同、尺度不同 ⇒ 反量化结果仍会不同）
        sha_qs_peft_absmax[bn] = _sha(qs_m_peft.absmax)
        sha_qs_b16_absmax[bn] = _sha(qs_m_b16.absmax)
        del W, delta, Qm_b16, Qm_peft, Wm_back, Wm_back_c, W_native

    ok = [p for p in per_layer if "frac_code_bytes_differing" in p]
    # ⭐ 下界断言（⛔ 不许静默塌成 0 —— 上一版就是这么塌的，且不会红）
    assert len(ok) == len(loras), (f"⛔ 只审到 {len(ok)}/{len(loras)} 层 ⇒ 判据塌陷，"
                                   f"skips = {[p for p in per_layer if 'skip' in p][:3]}")

    print("\n=== ③ M_nf4（merge+requant）的落盘权重 vs B_nf4 / vs Qm ===", flush=True)
    print("  ⚠ 需重跑一次 merge（⛔ 不落盘、⛔ 不评测）", flush=True)
    base2 = _load_nf4_cpu()
    merged = PeftModel.from_pretrained(base2, adapter).merge_and_unload()
    q2 = {n: m for n, m in merged.named_modules() if type(m).__name__ == "Linear4bit"}

    same_pk, diff_pk, diff_names = 0, 0, []
    eq_b16, eq_faithful = 0, 0
    eq_qs_peft, eq_qs_b16 = 0, 0                     # ⭐ 连尺度码都一致吗（比 packed 更强）
    m_deq_dif_fracs, m_deq_max = [], 0.0
    dt_observed = {"B_nf4": set(), "M_nf4": set()}     # ⭐ 把「口径差」本身量出来并留档
    n_cmp = 0
    for n, l4 in q_layers.items():
        if n not in q2:
            continue
        n_cmp += 1
        m_pk = q2[n].weight.data
        dt_observed["B_nf4"].add(str(getattr(l4.weight.quant_state, "dtype", None)))
        dt_observed["M_nf4"].add(str(getattr(q2[n].weight.quant_state, "dtype", None)))
        if torch.equal(l4.weight.data, m_pk):
            same_pk += 1
        else:
            diff_pk += 1
            diff_names.append(n)
        # ⭐ 顾问三分支的分界：`Qm == M_nf4` ？（⚠ 键名走身份桥，见 ①；⛔ 不比权重本身，只比指纹）
        h = _sha(m_pk)
        eq_b16 += (sha_b16.get(n) == h)
        eq_faithful += (sha_faithful.get(n) == h)
        # ⭐ 尺度码（absmax）也各比一次 —— 缺了它，「复刻完整」只证到 packed 那一半
        h_qs = _sha(q2[n].weight.quant_state.absmax)
        eq_qs_peft += (sha_qs_peft_absmax.get(n) == h_qs)
        eq_qs_b16 += (sha_qs_b16_absmax.get(n) == h_qs)
        # 反量化后 M_nf4 vs B_nf4
        #   ⚠⚠ 必须**强制同一 dtype**：M_nf4 的 quant_state.dtype = fp32、B_nf4 的 = bf16
        #      ⇒ ⛔ 两侧都 .float() 后直接比 = 拿 fp32 舍入值比 bf16 舍入值 ⇒ 0.8929（**口径差**）
        W_b = _deq(l4.weight.data, l4.weight.quant_state, torch.bfloat16).float()
        W_m = _deq(m_pk, q2[n].weight.quant_state, torch.bfloat16).float()
        d = int((W_b.reshape(-1) != W_m.reshape(-1)).sum())
        m_deq_dif_fracs.append(d / W_b.numel())
        m_deq_max = max(m_deq_max, float((W_b - W_m).abs().max()))
        del W_b, W_m
    assert n_cmp == len(q_layers) == same_pk + diff_pk, \
        f"⛔ 可比层数不闭合：可比 {n_cmp} vs 底模 {len(q_layers)} vs 同+异 {same_pk + diff_pk}"
    # ⭐ 下界断言（⛔ 这两个计数器上一版塌成 0 而**不红** —— 空满足会把判据悄悄变哑）
    assert len(sha_faithful) == len(sha_b16) == n_cmp, \
        f"⛔ 指纹可比层数塌陷：忠实 {len(sha_faithful)} / bf16降位 {len(sha_b16)} vs 应比 {n_cmp}"
    assert len(sha_qs_peft_absmax) == len(sha_qs_b16_absmax) == n_cmp, \
        f"⛔ 尺度码指纹塌陷：{len(sha_qs_peft_absmax)}/{len(sha_qs_b16_absmax)} vs 应比 {n_cmp}"
    qm_eq_m, qm_ne_m = eq_faithful, n_cmp - eq_faithful      # ⭐ 主 = 忠实复刻（= 顾问伪码）
    print(f"  M_nf4 vs B_nf4 packed：同 {same_pk} / 异 {diff_pk}（可比 {n_cmp} 层）")
    print(f"  Qm(忠实复刻 = 顾问伪码逐字) vs M_nf4 packed：同 {eq_faithful} / 异 {n_cmp - eq_faithful}"
          f"（可比 {n_cmp} 层）  ← ⭐ 三分支判据用这一条")
    print(f"  Qm(bf16降位 · 我的对照变体) vs M_nf4 packed：同 {eq_b16} / 异 {n_cmp - eq_b16}（可比 {n_cmp} 层）"
          f"  ⚠ 它不等于顾问伪码，⛔ 别用它判分支")
    print(f"  ⭐ 尺度码 absmax 也一致：Qm[忠实复刻] {eq_qs_peft}/{n_cmp}"
          f" · Qm[bf16降位] {eq_qs_b16}/{n_cmp}"
          f"  （⚠ 只比 packed 只证到**一半**：packed 同而尺度不同 ⇒ 反量化仍不同）")
    print(f"  M_nf4 vs B_nf4 反量化后逐元素差异比例 均值 = {sum(m_deq_dif_fracs)/len(m_deq_dif_fracs):.6f}"
          f" · 最大绝对差 = {m_deq_max:.3e}")
    # ⭐ 交叉表：把「码相同」与「码不同」两组分开 —— 否则均值会把两件事混成一个数
    #   ⭐ 分组口径 = 主口径（忠实复刻）
    x_groups = {}
    for p in ok:
        g = "code_same" if p["Qm_peftfaithful_packed_equals_B_nf4"] else "code_diff"
        x_groups.setdefault(g, []).append(p)
    x_report = {}
    for g, ps in x_groups.items():
        n_el_g = sum(p["n_elems"] for p in ps)
        # ⚠⚠ 两个口径**都要报**（2026-10-09 踩过的坑）：层间**平权均值** vs **元素加权池化**
        #   实测同一组 232 层：平权 = 0.105305 · 池化 = 0.059398（差 1.8×）
        #   ⛔ 两者的差 **不是错**，是**加权方式**；⚠ 大 MLP 层元素多而比例低 ⇒ 平权会系统性偏高
        #   ⭐ 判据：凡「比例」类聚合，报告里**必须同时打出**这两个数 + 各自的**分母**
        x_report[g] = {
            "n_layers": len(ps),
            "n_elems": n_el_g,
            "mean_frac_elems_dequant_differing": round(sum(p["frac_elems_dequant_differing"] for p in ps) / len(ps), 6),
            "pooled_frac_elems_dequant_differing": round(
                sum(p["elems_dequant_differing"] for p in ps) / n_el_g, 6) if n_el_g else None,
            "max_abs_diff_dequant": max(p["max_abs_diff_dequant"] for p in ps),
        }
    for g, v in x_report.items():
        print(f"  ⭐ [{g}] {v['n_layers']} 层 / {v['n_elems']} 元素："
              f"反量化差异比例 平权={v['mean_frac_elems_dequant_differing']}"
              f" · 池化={v['pooled_frac_elems_dequant_differing']}"
              f" · 最大绝对差 = {v['max_abs_diff_dequant']:.3e}")
    if diff_names:
        agg = {}
        for n in diff_names:
            k = n.rsplit(".", 1)[-1]
            agg[k] = agg.get(k, 0) + 1
        print(f"  ⭐ packed 不同的层按投影类型聚合 = {agg}")

    # ⭐ 判据 = 顾问三分支，逐条**机械可读**（⛔ 不由我手写结论）
    #   ⚠⚠ 三条**全部**用主口径（忠实复刻 = 顾问 G1 伪码逐字），⛔ 不是只改 ③ 那一处
    #      （准则 23：这条谓词该用在几处？—— 我一度只改了 ③，①② 还挂在 bf16 降位那条上）
    n_code_same = sum(1 for p in ok if p["Qm_peftfaithful_packed_equals_B_nf4"])
    n_code_diff = len(ok) - n_code_same
    n_code_same_b16 = sum(1 for p in ok if p["Qm_b16downcast_packed_equals_B_nf4"])
    i_holds = bool(ok) and n_code_diff == 0 and diff_pk == 0
    ii_holds = bool(ok) and n_code_diff > 0 and diff_pk == 0
    # ⚠⚠ 分支 ③ 的判据必须用【忠实复刻】那条（= 顾问 G1 伪码逐字）——
    #    ⛔ 我一度用「bf16 降位」那条（232/252）⇒ 会把 ③ 判成「不命中」，
    #    而那 20 层的差**是我自己复刻不忠实**，⛔ 不是 peft 的行为（准则 02：转述必须复算）。
    third = diff_pk > 0 and eq_faithful == n_cmp
    if i_holds:
        branch = "① (i) 成立：Δ 被最终 NF4 取整抹到同一组 code"
    elif ii_holds:
        branch = "② 类 (ii)：Qm != B_nf4 而 M_nf4 == B_nf4 ⇒ merge 路径没按预期落权重"
    elif third:
        branch = ("③ 第三种（不是 (i)）：Qm == M_nf4 != B_nf4 而同分 ⇒ 权重确实变了；"
                  "⭐ 措辞按顾问 25 轮 G1③ 收紧：只能说『在该 32 题训练集、greedy、256 token 协议下，"
                  "未观察到评分差异』，⛔ 不可写『输出/评测/泛化不敏感』")
    else:
        branch = (f"⚠ 三分支都不干净命中（code 不同 {n_code_diff}/{len(ok)} 层 · "
                  f"M_nf4 不同 {diff_pk} 层 · "
                  f"Qm[忠实复刻]==M_nf4 {eq_faithful}/{n_cmp} 层 · "
                  f"Qm[bf16降位]==M_nf4 {eq_b16}/{n_cmp} 层）⇒ ⛔ 不硬套")

    rep = {
        "source": "advisor round24 G1 pseudo-code",
        "counter_naming": ("主口径 = Qm_peftfaithful（忠实复刻 peft，⭐ 同时也是顾问 G1 伪码逐字，"
                           "全程无 bf16 降位）；Qm_b16downcast = 我先前自加的「先降到 bf16 再量化」对照变体，"
                           "⛔ 不是顾问伪码，⛔ 不参与三分支判定"),
        "adapter": a.adapter,
        "n_quant_layers_base": len(q_layers),
        "n_lora_layers": len(loras),
        "n_layers_audited": len(ok),
        "n_layers_skipped": len(per_layer) - len(ok),
        "Qm_peftfaithful_packed_equals_B_nf4_all_layers": bool(ok) and n_code_diff == 0,
        "n_layers_Qm_peftfaithful_packed_equals_B_nf4": n_code_same,
        "n_layers_Qm_peftfaithful_packed_differs": n_code_diff,
        "n_layers_Qm_b16downcast_packed_equals_B_nf4": n_code_same_b16,
        "n_layers_Qm_b16downcast_packed_differs": len(ok) - n_code_same_b16,
        "n_layers_Qm_peftfaithful_dequant_equals_B_nf4": sum(
            1 for p in ok if p["Qm_peftfaithful_dequant_equals_B_nf4"]),
        # ⭐ 顾问第 25 轮 G1② 要求补的那一面：scale code 也要跟 B_nf4 比
        "n_layers_Qm_peftfaithful_absmax_equals_B_nf4": sum(
            1 for p in ok if p["Qm_peftfaithful_absmax_equals_B_nf4"]),
        "max_frac_code_bytes_differing": max((p["frac_code_bytes_differing"] for p in ok), default=None),
        "mean_frac_code_bytes_differing": (round(sum(p["frac_code_bytes_differing"] for p in ok) / len(ok), 6)
                                           if ok else None),
        # ⭐ G3 判据⑤ 的逐字口径 = **逐 code 元素**（⛔ 字节更粗一档，见 per_layer 注释）
        #   顾问逐字：「对每个量化层 ℓ … r_ℓ = c_ℓ / N_ℓ … 过门当且仅当 max_ℓ r_ℓ < 1%」
        "max_frac_codes_differing": max((p["frac_codes_differing"] for p in ok), default=None),
        "mean_frac_codes_differing": (round(sum(p["frac_codes_differing"] for p in ok) / len(ok), 6)
                                      if ok else None),
        "pooled_frac_codes_differing": (round(sum(p["codes_differing"] for p in ok)
                                              / sum(p["n_codes"] for p in ok), 6) if ok else None),
        "n_layers_frac_codes_ge_0.01": sum(1 for p in ok if p["frac_codes_differing"] >= 0.01),
        "criterion5_max_layer": (max(ok, key=lambda p: p["frac_codes_differing"])["layer"] if ok else None),
        "criterion5_verdict_per_layer_max": (bool(max(p["frac_codes_differing"] for p in ok) < 0.01)
                                             if ok else None),
        "mean_frac_elems_dequant_differing": (round(sum(p["frac_elems_dequant_differing"] for p in ok) / len(ok), 6)
                                              if ok else None),
        # ⭐ 同上一行的**池化**口径（元素加权）—— ⚠ 两者是不同的加权，⛔ 不是同一个数的两种写法
        "pooled_frac_elems_dequant_differing": (
            round(sum(p["elems_dequant_differing"] for p in ok) / sum(p["n_elems"] for p in ok), 6)
            if ok else None),
        "n_elems_total_audited": sum(p["n_elems"] for p in ok),
        "agg_caliber_note": ("比例类聚合的两个口径：mean_* = 逐层平权；pooled_* = 元素加权池化。"
                             "⚠ 实测同一 232 层 0.105305 vs 0.059398（差 1.8×）——"
                             "差来自**加权**，⛔ 不是测量误差；大 MLP 层元素多而比例低 ⇒ 平权偏高"),
        "max_abs_diff_dequant": max((p["max_abs_diff_dequant"] for p in ok), default=None),
        "delta_vs_W_scale": {
            "mean_delta_absmean": (round(sum(p["delta_absmean"] for p in ok) / len(ok), 8) if ok else None),
            "mean_W_absmean": (round(sum(p["W_absmean"] for p in ok) / len(ok), 8) if ok else None),
            "mean_delta_over_W_absmean": (round(sum((p["delta_over_W_absmean"] or 0) for p in ok) / len(ok), 8)
                                          if ok else None),
            "note": ("⚠ 「Δ = 几个取整格」**未测**：`qs.absmax` 在 double-quant 下是 uint8 码值，"
                     "⛔ 不能当 scale（上一版真犯过，已撤）"),
        },
        "cross_by_code_identity": x_report,
        "M_nf4_layers_compared": n_cmp,
        "M_nf4_packed_identical_layers": same_pk,
        "M_nf4_packed_differing_layers": diff_pk,
        "M_nf4_differing_layer_names": diff_names,
        "Qm_peftfaithful_packed_equals_M_nf4_layers": qm_eq_m,
        "Qm_peftfaithful_packed_differs_from_M_nf4_layers": qm_ne_m,
        "Qm_peftfaithful_packed_comparable_layers": qm_eq_m + qm_ne_m,
        "Qm_b16downcast_packed_equals_M_nf4_layers": eq_b16,
        "Qm_b16downcast_packed_differs_from_M_nf4_layers": n_cmp - eq_b16,
        "faithful_replica_matches_merge": bool(eq_faithful == n_cmp),
        # ⭐ 更强的忠实性判据：不只 packed，连**尺度码**都一致
        "faithful_replica_absmax_matches_merge_layers": eq_qs_peft,
        "faithful_replica_absmax_comparable_layers": n_cmp,
        "faithful_replica_absmax_matches_merge_all": bool(eq_qs_peft == n_cmp),
        "b16downcast_replica_absmax_matches_merge_layers": eq_qs_b16,
        "dequant_caliber": ("⭐ 两侧强制同一 dtype 再比（bf16 = 模型 compute dtype）。"
                            "⚠ M_nf4 的 quant_state.dtype 是 fp32、B_nf4 的是 bf16 ⇒ "
                            "⛔ 不强制就会出现 0.8929 这个**口径差**（上一版真犯过）"),
        "quant_state_dtype_observed": {k: sorted(v) for k, v in dt_observed.items()},
        "M_nf4_vs_B_nf4_mean_frac_elems_dequant_differing": (
            round(sum(m_deq_dif_fracs) / len(m_deq_dif_fracs), 6) if m_deq_dif_fracs else None),
        "M_nf4_vs_B_nf4_max_abs_diff_dequant": m_deq_max,
        "branch_fired": branch,
        "verdict_rule": ("(i) 需 Qm.packed == B_nf4 且 M_nf4 == B_nf4；"
                         "Qm != B_nf4 而 M_nf4 == B_nf4 ⇒ 类 (ii) merge 路径不按预期落权重；"
                         "Qm == M_nf4 != B_nf4 而分数同 ⇒ 不是 (i)"),
        "per_layer": per_layer,
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    out = REPO / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n" + "=" * 72)
    print(f"  审计层数 = {len(ok)}（分母 = LoRA 层数 {len(loras)}）· skip = {rep['n_layers_skipped']}")
    print(f"  Qm[主·忠实复刻] packed == B_nf4 的层数 = "
          f"{rep['n_layers_Qm_peftfaithful_packed_equals_B_nf4']} / {len(ok)}"
          f"  ⚠ 对照[bf16降位] = {rep['n_layers_Qm_b16downcast_packed_equals_B_nf4']} / {len(ok)}")
    print(f"  Qm[主·忠实复刻] 反量化 == B_nf4 的层数 = "
          f"{rep['n_layers_Qm_peftfaithful_dequant_equals_B_nf4']} / {len(ok)}")
    print(f"  ⭐ Qm[主·忠实复刻] 的 absmax(尺度码) == B_nf4 的层数 = "
          f"{rep['n_layers_Qm_peftfaithful_absmax_equals_B_nf4']} / {len(ok)}"
          f"  （⚠ 顾问 25 轮 G1② 点出的缺口：先前那个 252/252 是【复刻 vs 落盘】，⛔ 不是这个）")
    print(f"  code byte 差异比例 均值/最大 = {rep['mean_frac_code_bytes_differing']} / "
          f"{rep['max_frac_code_bytes_differing']}")
    print(f"  ⭐ [G3 判据⑤ 逐字口径 = 逐 code 元素] 平权均值 = {rep['mean_frac_codes_differing']} · "
          f"池化 = {rep['pooled_frac_codes_differing']} · 单层最大 = {rep['max_frac_codes_differing']}"
          f"（{rep['criterion5_max_layer']}）")
    print(f"  ⭐ 判据⑤ 逐层元素加权取 max ⇒ {'过门' if rep['criterion5_verdict_per_layer_max'] else '不过门'}"
          f"（≥1% 的层数 = {rep['n_layers_frac_codes_ge_0.01']}）")
    print(f"  反量化后逐元素差异比例 平权 = {rep['mean_frac_elems_dequant_differing']}"
          f" · 池化 = {rep['pooled_frac_elems_dequant_differing']}"
          f"（分母 {rep['n_elems_total_audited']} 元素）· 最大绝对差 = {rep['max_abs_diff_dequant']}")
    print(f"  Δ 均值 / W 均值 = {rep['delta_vs_W_scale']['mean_delta_absmean']} / "
          f"{rep['delta_vs_W_scale']['mean_W_absmean']}"
          f" = {rep['delta_vs_W_scale']['mean_delta_over_W_absmean']}"
          f"（⚠ 「几个取整格」未测，见 note）")
    print(f"  M_nf4 vs B_nf4 packed 同/异 = {same_pk}/{diff_pk}（可比 {n_cmp}）"
          f" · Qm[主·忠实复刻] vs M_nf4 同/异 = {qm_eq_m}/{qm_ne_m}"
          f" · Qm[对照·bf16降位] vs M_nf4 同/异 = {eq_b16}/{n_cmp - eq_b16}")
    print(f"  M_nf4 vs B_nf4 反量化差异比例 均值 = "
          f"{rep['M_nf4_vs_B_nf4_mean_frac_elems_dequant_differing']}"
          f" · 最大绝对差 = {rep['M_nf4_vs_B_nf4_max_abs_diff_dequant']}")
    print(f"  ⭐ 命中分支 = {branch}")
    print(f"✅ 落盘 {out}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
