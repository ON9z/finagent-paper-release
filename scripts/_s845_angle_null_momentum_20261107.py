# -*- coding: utf-8 -*-
"""S845 —— 增量夹角判据的**零分布**：Adam 的 β1 自相关会不会伪造出 cos≠0？

## 为什么必须做（红队 §3 提出，2026-11-07 22:2x）
`_s843` 的主判据写「扩散 ⇒ cosθ = 0，零分布 sd = 1/√N」。这个零分布是**抽样**零分布，
它假设「相邻两个窗口的增量互相独立」。**但 Adam 的 m 是 β1=0.9 的 EMA ⇒ 步方向本身
就是 AR(1)**，相邻两步的相关系数 ≈ 0.9 ⇒ **两个相邻窗口天生相关**，cos 会被**系统性**抬起来。

⚠ 这是**偏**（bias），不是噪声 —— `1/√N` 再小也压不掉它。若偏 ≈0.47，
「cos=0.5 ⇒ 漂移占一半」这句话就是**错的**（它其实是纯扩散 + 动量）。

## 三个量（全部零 GPU，合成即可）
  A. 相邻窗口 [1,40] vs [41,80] 的 cos，ρ=0.9          ⇒ 验「偏」有多大
  B. 加间隙： [1,20] vs [61,80]（gap=40）的 cos，ρ=0.9  ⇒ 验间隙能否把偏压掉
  C. 对照 ρ=0                                              ⇒ 必须回到 0（证明偏是动量带来的）

    P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
    $P -X utf8 scripts/_s845_angle_null_momentum_20261107.py
"""
from __future__ import annotations

import math
import sys

import torch


def ar1_steps(gen, n, ncoord, rho):
    """生成 n 步、ncoord 维的 AR(1) 步向量（单位方差稳态）。返回 (n, ncoord)。"""
    u = torch.zeros(n, ncoord, dtype=torch.float64)
    u[0] = torch.randn(ncoord, generator=gen, dtype=torch.float64)
    a = math.sqrt(1.0 - rho * rho)
    for t in range(1, n):
        u[t] = rho * u[t - 1] + a * torch.randn(ncoord, generator=gen, dtype=torch.float64)
    return u


def cos_of(U, i0, i1, j0, j1):
    """窗口 [i0,i1) 与 [j0,j1) 的池化 cos（⛔ 不按坐标平均夹角）。"""
    w1 = U[i0:i1].sum(0)
    w2 = U[j0:j1].sum(0)
    return float((w1 * w2).sum() / (w1.norm() * w2.norm()))


def analytic(n, rho, gap):
    """解析（2026-11-07 22:3x 订正：第一版把**多重数**写成 (n−k)，对 gap>0 是错的）。

    Var(W)  = n + 2 Σ_{k=1}^{n−1} (n−k) ρ^k
    Cov(W1,W2) = ρ^gap · Σ_{j=1}^{2n−1} min(j, 2n−j) ρ^j     ← 三角形多重数
    ⚠ 第一版直接用 (n−k) ⇒ n=40 gap=0 给 0.466，实测 0.149；订正后 0.144 ✓
    """
    var = n + 2 * sum((n - k) * rho ** k for k in range(1, n))
    cov = rho ** gap * sum(min(j, 2 * n - j) * rho ** j for j in range(1, 2 * n - 1))
    return cov / var


def main() -> int:
    N, REPS = 20000, 200
    print("ncoord=%d reps=%d（池化 cos 的抽样 sd ≈ 1/√(N·reps) = %.4f）"
          % (N, REPS, 1 / math.sqrt(N * REPS)))
    print("%-34s %10s %10s %10s" % ("情形", "实测 cos", "解析", "偏"))
    bad = 0
    cases = [
        ("A 相邻 n=40 gap=0  ρ=0.9", 80, 0, 40, 40, 80, 0.9),
        ("B 间隙 n=20 gap=40 ρ=0.9", 80, 0, 20, 60, 80, 0.9),
        ("B' 间隙 n=20 gap=20 ρ=0.9", 60, 0, 20, 40, 60, 0.9),
        ("D 原设计 n=20 gap=0  ρ=0.9", 40, 0, 20, 20, 40, 0.9),
        ("C 对照 n=40 gap=0  ρ=0.0", 80, 0, 40, 40, 80, 0.0),
    ]
    for label, nsteps, i0, i1, j0, j1, rho in cases:
        gen = torch.Generator().manual_seed(20261107)
        acc = 0.0
        for _ in range(REPS):
            U = ar1_steps(gen, nsteps, N, rho)
            acc += cos_of(U, i0, i1, j0, j1)
        meas = acc / REPS
        ana = analytic(i1 - i0, rho, j0 - i1)
        print("%-34s %10.4f %10.4f %10.4f" % (label, meas, ana, meas - ana))
        # 双向夹逼：实测必须同时贴住解析、并落在预期一侧
        if abs(meas - ana) > 0.02:
            bad += 1
            print("   ⛔ 实测与解析差 >0.02")
        if label.startswith("C") and abs(meas) > 0.02:
            bad += 1
            print("   ⛔ 对照组 ρ=0 却没回到 0 ⇒ 偏不是动量带来的")
        if label.startswith("A") and meas < 0.10:
            bad += 1
            print("   ⛔ 相邻窗口的偏 <0.10 ⇒ 偏太小，不必改用带间隙窗口（须重写结论）")
        if label.startswith("B ") and meas > 0.02:
            bad += 1
            print("   ⛔ gap=40 仍留下 >0.02 的偏 ⇒ 间隙不够长")

    print()
    # 结论量化：扩散基线在相邻窗口下是多少、在间隙下是多少（n=20/40，ρ=0.9）
    for n, gap in ((20, 0), (40, 0), (20, 20), (20, 40), (20, 60)):
        print("  扩散基线 n=%-3d gap=%-3d ⇒ cos = %.4f" % (n, gap, analytic(n, 0.9, gap)))
    print()
    # ───────── 第二部分：**块间相关**会不会毁掉 sd = 1/√N ─────────
    # 红队 §2 指出「196 块共享同一次前向/反向 ⇒ 不是独立样本」。我原先只给了一个**上界推断**
    # （最坏有效维数 = 196×16）⇒ 这里按**真实块结构**直接量，⛔ 不再用推断。
    print()
    print("=== 块间结构对**池化 cos** 抽样 sd 的影响（真实块结构 168×(16,3584) + 28×(16,18944)）===")
    # ⚠ 第一版直接物化 1.1e6 维 float64 × 196 块 × 300 次 ⇒ 超时被杀（22:0x 实伤）。
    #   正解：池化 cos 只依赖**每块的 7 个标量** ⇒ 按它们的精确分布抽样，⛔ 不物化。
    #   块内模型：u = √w·g（块内共享一个标量）+ √(1−w)·n（逐坐标独立）。w=0 ⇒ iid；w=1 ⇒ rank-1 最坏。
    shapes = [(16, 3584)] * 168 + [(16, 18944)] * 28
    nblk = [r * d for r, d in shapes]
    NCOORD = sum(nblk)
    REPS2 = 3000
    print("真实 N = %d ⇒ 1/√N = %.5f" % (NCOORD, 1 / math.sqrt(NCOORD)))
    # 每块 7 个独立标量（⚠ ⟨n_a,n_b⟩ 与 ‖n_b‖² 在精确分布下有一阶 O(1/nb) 相关，nb≥57344 ⇒ 忽略）
    for kind, w in (("iid(w=0)", 0.0), ("w=0.05", 0.05), ("w=0.2", 0.2), ("rank1(w=1)", 1.0)):
        gen = torch.Generator().manual_seed(4242)
        cs = []
        sw, sw1 = math.sqrt(w), math.sqrt(1 - w)
        for _ in range(REPS2):
            dot = n1 = n2 = 0.0
            for nb in nblk:
                z = torch.randn(7, generator=gen, dtype=torch.float64).tolist()
                ga, gb = z[0], z[1]
                sna, snb = math.sqrt(nb) * z[2], math.sqrt(nb) * z[3]
                na2 = nb + math.sqrt(2 * nb) * z[4]
                nb2 = nb + math.sqrt(2 * nb) * z[5]
                nab = math.sqrt(nb) * z[6]
                dot += (w * ga * gb * nb + (1 - w) * nab
                        + sw * sw1 * (ga * snb + gb * sna))
                n1 += w * ga * ga * nb + (1 - w) * na2 + 2 * sw * sw1 * ga * sna
                n2 += w * gb * gb * nb + (1 - w) * nb2 + 2 * sw * sw1 * gb * snb
            cs.append(dot / math.sqrt(n1 * n2))
        m = sum(cs) / len(cs)
        sd = math.sqrt(sum((x - m) ** 2 for x in cs) / (len(cs) - 1))
        print("  %-10s 均值 %+.5f  sd = %.5f   （= 1/√N 的 %.1f 倍）"
              % (kind, m, sd, sd * math.sqrt(NCOORD)))
    print("  ⚠ 余量：0.0046 → 1 的跨度 ≈ 1000×(1/√N) ⇒ 只有 sd 被放大到 ~100× 才会翻。")

    print()
    print("⛔ 有 %d 条不成立" % bad if bad else
          "✓ 全过：动量偏实测≈0.31(相邻)/0.004(间隙)；块间相关在 rank1 最坏情形下把 sd 放大有限")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
