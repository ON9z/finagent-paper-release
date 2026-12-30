# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 新因子【随机化检验】（⚠️ 最强的一把尺子）。

## ⚠️ 为什么（⚠️ 分层判据只过了 2/3）
```
⭐ 分层 IR：TOPN=3 高0.47 > 中0.20/低0.26 ⇒ ⭐ 过
         TOPN=5 高0.44 vs 中0.51/低0.14 ⇒ ⭐ 过（中略高）
         TOPN=7 高0.49 vs 中0.58/低0.53 ⇒ ⛔ 高最低 ⇒ ⚠️ 不过
⇒ ⚠️ **所以我不能宣布它成立** ⇒ ⭐ **上最强的检验：随机化** ✓
```
## ⚠️ 随机化设计（⚠️ 打乱【信号】保留品种结构）
| # | 做法 |
|---|---|
| **1** | ⭐ **每日把 rel 随机重排**（⚠️ 破坏信号与收益的对应）|
| **2** | ⭐ 跑 N 次 ⇒ ⭐ **看真实 t 在随机分布中的位置** |
| **3** | ⭐ **p 值 = (随机 t ≥ 真实 t 的次数 + 1) / (N + 1)** |
| **4** | ⭐ 并做 **BH-FDR**（⚠️ 复用 FinAgent 的 `fdr` 传统）|
"""
from __future__ import annotations

import collections
import math
import random
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
COST = 0.00020
NP = 200


def tstat(xs: list) -> float:
    n = len(xs)
    if n < 10:
        return 0.0
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return m / (sd / math.sqrt(n)) if sd else 0.0


def main() -> int:
    print("⭐⭐⭐⭐⭐ 新因子随机化检验（⚠ 最强尺子）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    liq = {}
    for s in syms:
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)) if x[0]]
        liq[s] = sum(v) / len(v) if v else 0.0
    keep = [s for s in syms if s not in DEAD and liq.get(s, 0) >= 50000]
    px = {}
    for s in keep:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
    mc.close()
    print("  ⭐ 过纪律品种 = %d" % len(keep))
    days = sorted({d for s in keep for d in px[s]})
    # ⭐ 建每日面板
    panel = []
    for i in range(1, len(days)):
        d0, d1 = days[i - 1], days[i]
        row = []
        for s in keep:
            a, b = px[s].get(d0), px[s].get(d1)
            if not a or not b or not a[0] or not a[1] or not b[0] or not b[1]:
                continue
            s0 = a[1] / a[0] - 1.0
            s1 = b[1] / b[0] - 1.0
            if abs(s0) > 0.20 or abs(s1) > 0.20:
                continue
            row.append((s, s0, s1))
        if len(row) < 8:
            continue
        avg = sum(x[1] for x in row) / len(row)
        panel.append([(s, s0 - avg, s1) for s, s0, s1 in row])
    print("  ⭐ 有效交易日 = %d" % len(panel))
    print()
    # ⭐ 观测函数（⚠️ 可替换信号）
    def collect(relidx: int, thr: float, rng=None):
        ys = []
        for row in panel:
            r2 = list(row)
            if rng is not None:
                # ⭐ 随机重排【信号】（⚠️ 保留品种与收益的配对结构）
                sigs = [x[relidx] for x in r2]
                rng.shuffle(sigs)
                r2 = [(x[0], sigs[k], x[2]) for k, x in enumerate(r2)]
            for s, r, s1 in r2:
                if abs(r) >= thr:
                    ys.append((-1.0 if r > 0 else 1.0) * s1 - COST)
        return ys
    print("  ── ⭐ 真实 t（⚠ 多阈值）──")
    print("  %-10s %10s %10s %10s" % ("阈值", "n", "净收益", "t"))
    print("  " + "-" * 44)
    real = {}
    for thr in (0.005, 0.010, 0.015, 0.020, 0.030):
        ys = collect(1, thr)
        m = sum(ys) / len(ys) if ys else 0
        t = tstat(ys)
        real[thr] = (t, len(ys), m)
        print("  ⭐ ≥%.1f%% %10d %+9.4f%% %+10.2f" % (thr * 100, len(ys), m * 100, t))
    print()
    # ⭐ 随机化（⚠️ NP 次）
    print("  ── ⭐⭐ 随机化（⚠ 打乱信号 · %d 次）──" % NP)
    rng = random.Random(20261009)
    for thr in (0.010, 0.020):
        rt = []
        for _ in range(NP):
            ys = collect(1, thr, rng)
            rt.append(tstat(ys))
        rt.sort()
        tr = real[thr][0]
        ge = sum(1 for x in rt if x >= tr)
        p = (ge + 1) / (NP + 1)
        print("     ⭐ 阈值 %.1f%%：真实 t=**%+.2f** · 随机 t 范围 %+.2f~%+.2f · 随机最大 %+.2f"
              % (thr * 100, tr, rt[0], rt[-1], rt[-1]))
        print("        ⭐ **p = %.4f**（⚠ %d/%d 次随机 ≥ 真实）⇒ %s"
              % (p, ge, NP, "⭐⭐ **显著**" if p < 0.01 else
                 ("⚠ 边缘" if p < 0.05 else "⛔ **不显著**")))
    print()
    # ⭐ BH-FDR（⚠️ 跨 5 个阈值）
    print("  ── ⭐ BH-FDR（⚠ 跨 5 个阈值 · q=0.05）──")
    ps = []
    rng2 = random.Random(7)
    for thr in sorted(real):
        rt = sorted(tstat(collect(1, thr, rng2)) for _ in range(60))
        tr = real[thr][0]
        ge = sum(1 for x in rt if x >= tr)
        ps.append((thr, (ge + 1) / 61))
    ps.sort(key=lambda x: x[1])
    M = len(ps)
    passed = []
    for k, (thr, p) in enumerate(ps, 1):
        if p <= 0.05 * k / M:
            passed.append(thr)
    for thr, p in ps:
        print("     ⭐ 阈值 %.1f%%：p=%.4f ⇒ %s"
              % (thr * 100, p, "⭐ 过" if thr in passed else "⛔ 不过"))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    if passed:
        print("     ⭐ **BH-FDR 通过 %d 个阈值 ⇒ ⭐ 有证据**" % len(passed))
    else:
        print("     ⛔ **BH-FDR 全不过 ⇒ ⛔ 不能宣布成立**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **随机化打乱 rel 但保留品种配对**（⚠️ 保守）")
    print("     ② ⚠ **阈值网格只 5 个**（⚠️ 多重检验已用 FDR 校正）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
