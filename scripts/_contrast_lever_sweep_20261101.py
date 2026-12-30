#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""对比杠杆扫描（E2）—— 2026-11-01

问题：`docs/research/marathon-lifecycle-formalization-20261101.md` §4 的 `A(c)=0.9869`
是不是孤例？也就是：**同一条 L 轴上，其它预注册形状假设的轴集中度是多少？**

⛔ 本脚本**不给「过/不过」**。它只算**分布**：每条假设的 `A_i(c)`（i = 哪一根单臂轴）。
理由：定阈值 τ 需要一次「A0 轴不变、形状变」的对照实验，本仓没有 ⇒ 给一个猜的 τ
      会把判据变成装饰（本文 §6-F4 已如此声明）。

━━ 定义（与 §4.1 逐字一致）━━
`c` 是单位化的对比向量（Σc = 0，‖c‖ = 1）。
「**把第 i 臂当对照、其余为处理**」的单位轴：`u_i ∝ e_i − (1/(n−1))·Σ_{j≠i} e_j`。
`A_i(c) ≜ (c · u_i)² / ‖c‖²`   ∈ [0,1]
`A_i = 1` ⇔ 这条对比**恰好**就是「第 i 臂 vs 其余」。
无阈值描述量：
  `argmax_i A_i`  —— 这条对比实际最像「谁 vs 其余」
  `ratio = max_i A_i / (1 − max_i A_i)` —— 集中度（∞ 表示恰好单臂轴）

━━ 输入（每条都标了出处；⛔ 不是我从结果反推的）━━
1. **nominal-peak@L31**  `(-1,-1,+3,-1)` —— 预注册形状 `↑↑↓`，峰在 `A2=L31`
   （`docs/mc4-exam-v6-design-20261019.md:1746` 逐字「主镜预测 ↑↑↓，峰在 A2=L31」；
    `docs/lifecycle-face-census-20261018.md:159` 逐字「四臂 Σc·score 单峰（峰在 A2=L31）」）
   ⚠ **形是我选的**：`Σc=0` ∧ 峰臂对称的**唯一**整数解。
2. **nominal-monotone-down** `(+3,+1,-1,-3)` —— 预注册 `↓↓↓`，score 随 L 单调降
   （`docs/lifecycle-face-census-20261018.md:162` 逐字「#4a：score 随 L 单调降（↓↓↓）」）
   ⚠ **形是我选的**：等间距 L（0/16/31/48）下的线性递减。等间距本身是近似。
3. **operational-A5** —— `c = (TSB − mean)/‖·‖`，`TSB = (-5.6380,+1.7024,+2.8118,+2.4071)`
   （`docs/marathon/A5-llm-instantiation.md:1893` 记录值；`:1729` 定义式）
   这是**实际被冻结件拿去算 T 的那一条**。
4. **dose-linear-up** `(-3,-1,+1,+3)` —— 参考基准：纯「随 L 线性上升」，与 2 恰好反号。

用法：
    python -X utf8 scripts/_contrast_lever_sweep_20261101.py
"""
from __future__ import annotations

import math
import sys

ARMS = ["L0", "L16", "L31", "L48"]

CONTRASTS = [
    dict(name="nominal-peak@L31", c=[-1, -1, 3, -1],
         src="mc4-exam-v6-design-20261019.md:1746 · lifecycle-face-census-20261018.md:159",
         nominal="四臂单峰，峰在 A2=L31"),
    dict(name="nominal-monotone-down", c=[3, 1, -1, -3],
         src="lifecycle-face-census-20261018.md:162 (#4a)",
         nominal="score 随 L 单调降（↓↓↓）"),
    dict(name="dose-linear-up", c=[-3, -1, 1, 3],
         src="（参考基准 · 非预注册）",
         nominal="score 随 L 线性上升"),
]


def unit(c):
    m = sum(c) / len(c)
    d = [x - m for x in c]
    n = math.sqrt(sum(x * x for x in d))
    if n < 1e-12:
        return None
    return [x / n for x in d]


def u_at(n: int, i: int):
    v = [-1.0 / (n - 1)] * n
    v[i] = 1.0
    m = sum(v) / n
    v = [x - m for x in v]
    nn = math.sqrt(sum(x * x for x in v))
    return [x / nn for x in v]


def stats(c_raw):
    c = unit(c_raw)
    if c is None:
        return None
    n = len(c)
    A = []
    for i in range(n):
        d = sum(a * b for a, b in zip(c, u_at(n, i)))
        A.append(d * d)
    p = [x * x for x in c]
    neff = 1.0 / sum(x * x for x in p)
    lam = [abs(c[i] - c[i + 1]) for i in range(n - 1)]
    return dict(c=c, A=A, neff=neff, lam=lam)


def main() -> int:
    print("[E2] 对比杠杆扫描 · 无阈值 · ⛔ 不给过/不过")
    print(f"[E2] 臂 = {ARMS} · n = {len(ARMS)}")
    print(f"[E2] python = {sys.executable}\n")

    rows = []
    for spec in CONTRASTS:
        st = stats(spec["c"])
        rows.append((spec, st))

    # operational
    TSB = [-5.6380, 1.7024, 2.8118, 2.4071]
    ops = dict(name="operational-A5(frozen)", c=TSB, src="A5:1893 / :1729",
               nominal="（实际被拿去算 T 的那条）")
    rows.append((ops, stats(TSB)))

    hdr = (f"{'name':<24}{'maxA':>8}{'argmax':>8}{'2nd':>8}"
           f"{'n_eff':>7}{'lam_min':>9}{'lam_max':>9}{'max/min':>9}")
    print(hdr)
    print("-" * len(hdr))
    for spec, st in rows:
        A = st["A"]
        order = sorted(range(len(A)), key=lambda i: -A[i])
        runner = A[order[1]]
        lo, hi = min(st["lam"]), max(st["lam"])
        # ⚠ λ_min 可以是 0（对比给相邻两臂**等权** ⇒ 对那一对无杠杆）⇒ 比值 = inf，⛔ 不能除
        ratio = f"{hi / lo:>9.3f}" if lo > 1e-12 else f"{'inf':>9}"
        print(f"{spec['name']:<24}{A[order[0]]:>8.4f}{ARMS[order[0]]:>8}"
              f"{runner:>8.4f}{st['neff']:>7.3f}"
              f"{lo:>9.6f}{hi:>9.6f}{ratio}")

    print("\n── 逐条：A_i（把第 i 臂当对照、其余为处理）──")
    for spec, st in rows:
        s = "  ".join(f"{ARMS[i]}={st['A'][i]:.4f}" for i in range(len(ARMS)))
        print(f"  {spec['name']:<24} {s}")
        print(f"  {'':<24} c = [{', '.join(f'{x:+.6f}' for x in st['c'])}]  "
              f"Σc={sum(st['c']):+.2e}  ‖c‖={math.sqrt(sum(x*x for x in st['c'])):.6f}")
        print(f"  {'':<24} nominal = {spec['nominal']}")
        print(f"  {'':<24} src     = {spec['src']}")
        print()

    print("── 两两相关（余弦，绝对形状相似度）──")
    names = [s["name"] for s, _ in rows]
    w = max(len(n) for n in names) + 2
    print(" " * w + "".join(f"{n[:12]:>14}" for n in names))
    for i, (s1, st1) in enumerate(rows):
        line = f"{s1['name']:<{w}}"
        for j, (s2, st2) in enumerate(rows):
            line += f"{sum(a*b for a,b in zip(st1['c'], st2['c'])):>14.4f}"
        print(line)

    print("\n[E2] 结论只到这一步：上面是**分布**。⛔ 没有任何一行被判「好/坏」。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
