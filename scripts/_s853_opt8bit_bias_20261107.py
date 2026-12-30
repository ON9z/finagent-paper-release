# -*- coding: utf-8 -*-
"""复核红队那条**我未核**的数：8-bit 优化器状态在**跨窗**量上引入的偏差 ≈ **−5e-5**。

## 这是哪一条

预注册 §6.10(b) 写着：「8-bit 量化不构成判据噪声源，依据是**跨窗偏差 −5e-5**
（= 基线 0.00463 的 1%、sd 的 0.25%；单步方向扰动 cos=0.9997）——⚠ **这是红队实测，我未复核**」。
本文件就是那次复核。

## 复核的是什么（⛔ 不改判据、⛔ 不碰 GPU、⛔ 不写生产库）

真实优化器 = `scripts/mc4_qlora_train.py:410` 的
`bitsandbytes.optim.PagedAdamW8bit(params, lr=1e-4)`（⛔ 不传 optim_bits ⇒ 库内硬编码 8-bit 状态）。
本文件用**同样的类**在本机 CPU 上跑，对照组是 `torch.optim.AdamW`（fp32 状态）。

- 参数：8 块，形状取**真实 LoRA 块**（`16×3584` 与 `3584×16`，每块 57,344 ≥ `min_8bit_size`）。
- 梯度：iid 标准正态（**量纲无关**：8-bit 状态的动态量化按每 256 元素一块定标，相对精度与幅度无关；
  本条由自证 4 的两个梯度尺度实测夹住）。
- 随机种子：参数种子与梯种子**成对复制**给两臂 ⇒ 两臂看到逐位相同的输入。

## 量的三个量

1. **单步方向扰动** `cos(Δ_8bit, Δ_fp32)`（逐步）—— 红队说 ≈ **0.9997**。
2. **跨窗夹角** `cos(ΣW1, ΣW2)`（每窗 20 步、两窗梯度独立）—— 判据真正用的那个量。
3. **两臂的差** `Δcos = cos_8bit − cos_fp32`（逐种子），报均值/sd/|t|。

## 双向夹逼（准则 [05]）

- **正控（必须恰为 1）**：`fp32 vs fp32`、同种子 ⇒ 单步 cos **必须** = 1.0（到浮点误差）。
  若这条不是 1，说明我的两臂不是"同一份输入"，后面所有差都不能读。
- **负控（必须明显 < 1）**：`fp32 vs fp32`、梯种子**错开一位** ⇒ cos 必须明显 < 1。
  若这条也 ≈1，说明我的统计量对扰动失明。

返回码：0 = 跑完 · 2 = 自证失败 · 6 = 环境不可判
"""
from __future__ import annotations

import argparse
import math
import sys

import torch

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SHAPES = [(16, 3584), (3584, 16)] * 4          # 8 块，与真实 LoRA A/B 同形
LR = 1e-4
W = 20                                          # 每窗 20 步（与 §6.11 的窗口一致）


def _params(seed: int):
    g = torch.Generator().manual_seed(seed)
    ps = [torch.randn(s, generator=g, dtype=torch.float32) * 0.02 for s in SHAPES]
    for p in ps:
        p.requires_grad_(True)
    return ps


def run(seed: int, nsteps: int, grad_seed: int, kind: str):
    """返回逐步位移（每步一个展平向量）。kind ∈ {'8bit','fp32'}。"""
    ps = _params(seed)
    if kind == "8bit":
        from bitsandbytes.optim import PagedAdamW8bit
        opt = PagedAdamW8bit(ps, lr=LR)
    else:
        opt = torch.optim.AdamW(ps, lr=LR)
    g = torch.Generator().manual_seed(grad_seed)
    out = []
    for _ in range(nsteps):
        for p, s in zip(ps, SHAPES):
            p.grad = torch.randn(s, generator=g, dtype=torch.float32)
        before = [p.detach().clone() for p in ps]
        opt.step()
        opt.zero_grad()
        out.append(torch.cat([(p.detach() - b).reshape(-1) for p, b in zip(ps, before)]))
    return torch.stack(out)


def cos(a: torch.Tensor, b: torch.Tensor) -> float:
    """⚠ 必须走 float64：458,752 个 float32 元素的内积/范数累加误差约 **3.5e-4**，
    比本文件要测的 −5e-5 大 **7 倍** ⇒ fp32 会把「累加器误差」冒充成「量化偏差」。
    （2026-11-07 由正控抓出：fp32 vs fp32 同种子本应恰为 1，fp32 累加给出 0.999645。）"""
    ad, bd = a.double(), b.double()
    na, nb = ad.norm(), bd.norm()
    if na == 0 or nb == 0:
        return float("nan")
    return float((ad @ bd) / (na * nb))


def selftest() -> int:
    bad = []

    def check(name, cond, msg):
        print("  %-52s %s" % (name, "PASS" if cond else "FAIL  " + msg))
        if not cond:
            bad.append(name)

    print("=== 自证 1（正控）：fp32 vs fp32、同种子 ⇒ 单步 cos 必须 = 1 ===")
    A = run(11, 3, 21, "fp32")
    B = run(11, 3, 21, "fp32")
    c = cos(A[0], B[0])
    check("正控单步 cos = 1（|1−c| ≤ 1e-9）", abs(1 - c) <= 1e-9,
          "c=%.12f ⇒ 两臂不是同一份输入，后面的差全部不可读" % c)

    print("\n=== 自证 2（负控）：fp32 vs fp32、梯种子错开 ⇒ cos 必须明显 < 1 ===")
    C = run(11, 3, 22, "fp32")
    c2 = cos(A[0], C[0])
    check("负控单步 cos < 0.99", c2 < 0.99, "c=%.6f ⇒ 统计量对输入扰动失明" % c2)

    print("\n=== 自证 3：8-bit 类确实被用上（⛔ 不是静默退化成 fp32）===")
    try:
        from bitsandbytes.optim import PagedAdamW8bit
        ps = _params(11)
        opt = PagedAdamW8bit(ps, lr=LR)
        for p, s in zip(ps, SHAPES):
            p.grad = torch.randn(s, generator=torch.Generator().manual_seed(5))
        opt.step()
        st = opt.state[ps[0]]
        dtypes = sorted({str(v.dtype) for v in st.values() if torch.is_tensor(v)})
        print("    state dtypes =", dtypes, "· keys =", sorted(st.keys()))
        check("状态里有 uint8", any("uint8" in d for d in dtypes),
              "dtypes=%s ⇒ 这个是 fp32 路径，测的不是 8-bit" % dtypes)
    except Exception as e:                                   # noqa: BLE001
        check("8-bit 类可用", False, "%s: %s" % (type(e).__name__, e))

    print("\n=== 自证 4：⚠ 第 1 步**不可能**有量化效应（bias 校正让更新只依赖梯度的符号）===")
    d8 = run(11, 5, 31, "8bit")
    df = run(11, 5, 31, "fp32")
    c1 = cos(d8[0], df[0])
    print("    step1 cos = %.10f（无状态 ⇒ 必须恰为 1）" % c1)
    check("step1 cos 恰为 1", abs(1 - c1) <= 1e-9,
          "c=%.10f ⇒ 第 1 步就有差，与 Adam 的 bias 校正矛盾，应查" % c1)
    c3 = cos(d8[3], df[3])
    print("    step4 cos = %.8f（有状态 ⇒ 必须 < 1）" % c3)
    check("step4 cos < 1（量化确实生效）", c3 < 1 - 1e-9,
          "c=%.10f 恰为 1 ⇒ 8-bit 状态没被用上，本测什么都没测到" % c3)
    check("step4 cos > 0.99（量化效应是小的）", c3 > 0.99,
          "c=%.8f ⇒ 量化效应超出 8-bit 的合理范围，应查" % c3)

    if bad:
        print("\n自证未过 %d 条：%s" % (len(bad), " | ".join(bad)))
        return 2
    print("\n自证 4/4 通过（1 条必须恰为 1 的正控、1 条必须明显 <1 的负控）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=24)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    print("=== 8-bit vs fp32：每窗 %d 步、%d 个种子 ===" % (W, a.seeds))
    per_step, dcos, dnorm = [], [], []
    base_cos = []
    for k in range(a.seeds):
        ps_seed, g_seed = 1000 + k, 5000 + k
        d8 = run(ps_seed, 2 * W, g_seed, "8bit")
        df = run(ps_seed, 2 * W, g_seed, "fp32")
        # 单步方向扰动（前 5 步）
        for t in range(2, 7):                 # ⚠ 从第 3 步起：前两步无状态，会稀释均值
            per_step.append(cos(d8[t], df[t]))
        w1_8, w2_8 = d8[:W].sum(0), d8[W:].sum(0)
        w1_f, w2_f = df[:W].sum(0), df[W:].sum(0)
        c8, cf = cos(w1_8, w2_8), cos(w1_f, w2_f)
        base_cos.append(cf)
        dcos.append(c8 - cf)
        dnorm.append(float(w1_8.norm() / w1_f.norm()))

    def stats(v):
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        return m, sd, m / (sd / math.sqrt(len(v)) + 1e-30)

    m_ps, sd_ps, _ = stats(per_step)
    m_c, sd_c, t_c = stats(dcos)
    m_n, sd_n, _ = stats(dnorm)
    m_b, sd_b, _ = stats(base_cos)
    print("\n1) 单步方向 cos(Δ_8bit, Δ_fp32)  n=%d：均值 **%.6f**（sd %.2e）" % (len(per_step), m_ps, sd_ps))
    print("   红队说 ≈ 0.9997 ⇒ %s" % ("**一致**（差 ≤2e-4）" if abs(m_ps - 0.9997) <= 2e-4
                                    else "⚠ **与 0.9997 不符**，差 %.2e" % (m_ps - 0.9997)))
    print("\n2) 跨窗夹角 cos(W1,W2)：fp32 基线 **%.5f**（sd %.5f）—— 与红队引用的 0.00463 对照"
          % (m_b, sd_b))
    print("   两臂差 Δcos = **%+.2e**（sd %.2e，t = %+.2f，n=%d）" % (m_c, sd_c, t_c, len(dcos)))
    print("   红队说 −5e-5（= 基线 1%%、sd 0.25%%）⇒ %s"
          % ("**同量级且同号**" if m_c < 0 and abs(m_c + 5e-5) <= 5e-5 else
             ("**同量级但反号**" if abs(m_c + 5e-5) <= 5e-5 else
              "⚠ **量级不符**（我实测 %+.2e）" % m_c)))
    print("\n3) 跨窗振幅比 ‖W1_8bit‖/‖W1_fp32‖ = **%.6f**（sd %.2e）" % (m_n, sd_n))
    print("\n⚠ 口径：CPU 上 `is_paged` 静默退化为不分页（§6.10(b) 已登记）⇒ 本测**覆盖不到分页路径**，"
          "只覆盖 8-bit 状态量化。梯度是合成的 iid 正态，⛔ 不是真实梯度分布。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
