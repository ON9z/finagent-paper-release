# -*- coding: utf-8 -*-
"""`_s853` 的**敏感性补测**：跨窗 Δcos 是不是一个只属于「我的合成基线」的数。

## 为什么要这一件

`_s853 --seeds 24` 给出：
  单步 cos(Δ_8bit, Δ_fp32) = **0.999855**（红队 0.9997 ⇒ 一致）
  跨窗 Δcos                = **−3.17e-04**（红队 −5e-05 ⇒ 差 6.3×）

⚠ **但两边的基线不是同一个数**：我 fp32 基线的跨窗 cos = **0.260**，红队引用 **0.00463**，差 56×。
⇒ ⛔ 不许直接拿两个 Δcos 相减来判「谁对」（准则 [16]：代理量当锚点会双向错）。

## 已查明的基线来源（2026-11-07 实测，⛔ 不是推测）

- 裸梯度是白的：`cos(g0,g1)=−0.00140`、`cos(g0,g20)=+0.00142`、`‖40步均值‖/‖单步‖=0.15814`（= 1/√40）。
- 窗口划分无偏：同一批梯度喂 `sign` 求和，`cos(w1,w2) = −0.00153`。
- **β1=0 时基线塌回 0**：`cos(w1,w2) = −0.00207`；**β1=0.9 时 = +0.25963** ⇒ 共享成分**全部**来自动量。
- 逐步位移与「全步均值方向」的 cos 稳定在 **+0.63**，且 `cos(Δ5,Δ25)=+0.101`、`cos(Δ10,Δ30)=+0.113`
  在梯度互不相交的情况下仍显著为正 ⇒ 共享的是**二阶矩 v̂ 的长记忆（β2=0.999）**
  在重尾上形成的「低 v̂ 坐标掩码」，⛔ 不是梯度相关性。

## 本文件量什么

固定 8-bit vs fp32 的**同一对照**，把 (β1, β2) 扫一遍，看：
1. fp32 基线跨窗 cos 随 (β1,β2) 怎么动；
2. **Δcos 的绝对值是否稳定** —— 稳 ⇒ 它是量化效应的量，可以直接与 −5e-5 比；
   随基线缩放 ⇒ 它是相对量，⛔ 不能跨基线比。

⛔ 只读 CPU、⛔ 不碰 GPU、⛔ 不写生产库。返回码：0 跑完 · 2 自证失败。
"""
from __future__ import annotations

import importlib.util
import math
import pathlib
import sys

import torch

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_spec = importlib.util.spec_from_file_location(
    "_s853", pathlib.Path(__file__).with_name("_s853_opt8bit_bias_20261107.py"))
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

SHAPES, LR, W, COS = M.SHAPES, M.LR, M.W, M.cos


def run(seed: int, nsteps: int, grad_seed: int, kind: str, betas, wd: float = 0.0):
    ps = M._params(seed)
    if kind == "8bit":
        from bitsandbytes.optim import PagedAdamW8bit
        opt = PagedAdamW8bit(ps, lr=LR, betas=betas, weight_decay=wd)
    else:
        opt = torch.optim.AdamW(ps, lr=LR, betas=betas, weight_decay=wd)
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


def stats(v):
    m = sum(v) / len(v)
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
    return m, sd, m / (sd / math.sqrt(len(v)) + 1e-30)


def main() -> int:
    seeds = 12
    configs = [(0.9, 0.999), (0.9, 0.9), (0.0, 0.999), (0.0, 0.9)]

    # 自证：β1=0、同一批梯度 ⇒ 基线必须塌回白噪声量级（否则本文件测的不是基线）
    d = run(1000, 2 * W, 5000, "fp32", (0.0, 0.999))
    base0 = COS(d[:W].sum(0), d[W:].sum(0))
    print("自证前置：β1=0 的 fp32 基线 cos = %+.5f（应 ≈0；实测 1/√d = %.5f）" % (base0, 1 / math.sqrt(d.shape[1])))
    if abs(base0) > 0.02:
        print("⚠ 基线没塌回 0 ⇒ 本文件的对照不成立，停。")
        return 2

    print("\n%-16s %12s %10s %12s %10s %10s" % ("betas", "fx32 基线", "sd", "Δcos", "sd", "|Δcos|/基线"))
    rows = []
    for betas in configs:
        bases, dcs, pss = [], [], []
        for k in range(seeds):
            ps_seed, g_seed = 1000 + k, 5000 + k
            d8 = run(ps_seed, 2 * W, g_seed, "8bit", betas)
            df = run(ps_seed, 2 * W, g_seed, "fp32", betas)
            for t in range(2, 7):
                pss.append(COS(d8[t], df[t]))
            cf = COS(df[:W].sum(0), df[W:].sum(0))
            bases.append(cf)
            dcs.append(COS(d8[:W].sum(0), d8[W:].sum(0)) - cf)
        mb, sdb, _ = stats(bases)
        mc, sdc, tc = stats(dcs)
        mp, _, _ = stats(pss)
        rel = abs(mc) / abs(mb) if mb else float("nan")
        rows.append((betas, mb, sdb, mc, sdc, tc, mp, rel))
        print("%-16s %12.5f %10.5f %+12.2e %10.2e %9.1f%%   (单步 cos %.6f)"
              % ("β1=%.1f,β2=%.3f" % betas, mb, sdb, mc, sdc, 100 * rel, mp))

    print("\n=== 判读 ===")
    vals = [abs(r[3]) for r in rows]
    spread = max(vals) / min(vals)
    print("|Δcos| 在 4 个基线下：%s  ⇒ 极差 **%.1f×**" %
          (" · ".join("%.2e" % v for v in vals), spread))
    print("基线跨度：%.4f → %.4f（%.0f×）" %
          (min(r[1] for r in rows), max(r[1] for r in rows),
           abs(max(r[1] for r in rows) / min(r[1] for r in rows))))
    if spread <= 3:
        print("⇒ ✅ Δcos **绝对值稳定**（不随基线缩放）⇒ 它是量化效应的绝对量，可直接与 −5e-5 比。")
    else:
        print("⇒ ⚠ Δcos **随基线结构变**（%.1f×）⇒ 它含基线几何的成分，⛔ 不能跨基线比绝对值。" % spread)
        print("   唯一可移植的读法：Δcos 相对**判据地板** sd_pr = 0.01786 的比。")
        print("   4 个基线下的 |Δcos| 占地板：%s" %
              " · ".join("%.2f%%" % (100 * v / 0.01786) for v in vals))
    return 0


if __name__ == "__main__":
    sys.exit(main())
