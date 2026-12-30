# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 新因子（横截面逆）的【流动性稳健性】复查（⚠️ 层2 已被同一把尺子证伪）。

## ⚠️ 为什么（⚠️ 层2 的教训）
```
⛔ 层2 的 t=+3.60 在【剔流动性差品种】后变成 −0.46
⇒ ⭐ **必须用同一把尺子复查新因子**（⚠️ 否则我就是在双标）
```
## ⚠️ 本器测（⚠️ 逐级加严）
| 级别 | 过滤 |
|---|---|
| **L0** | ⚠️ 无（⚠️ 基准）|
| **L1** | ⭐ 剔死品种 |
| **L2** | ⭐ 剔死 + 流动性 ≥5000 手 |
| **L3** | ⭐ 剔死 + 流动性 ≥20000 手 |
| **L4** | ⭐ 剔死 + 流动性 ≥50000 手 |
| **L5** | ⭐ 剔死 + 流动性 ≥100000 手 |
"""
from __future__ import annotations

import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 新因子的流动性稳健性复查")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        rows = list(mc.execute(
            "SELECT trade_date, open, close, volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
        px[s] = dict((r[0], (r[1], r[2])) for r in rows if r[1] and r[2])
        v = [r[3] for r in rows[-250:] if r[3]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    days = sorted({d for s in syms for d in px[s]})
    print("  ⭐ 交易日 = %d · 品种 = %d" % (len(days), len(syms)))
    print()
    levels = [("L0 无过滤", None), ("L1 剔死品种", 0),
              ("L2 量≥5,000", 5000), ("L3 量≥20,000", 20000),
              ("L4 量≥50,000", 50000), ("L5 量≥100,000", 100000)]
    print("  ── ⭐ 逐级加严（⚠ |rel|≥1.5%% · 逆）──")
    print("     %-18s %8s %8s %14s %9s %10s" % ("级别", "n", "品种", "净收益", "t", "胜率"))
    print("     " + "-" * 78)
    for nm, thr in levels:
        ok = [s for s in syms if (thr is None) or
              (s not in DEAD and vol.get(s, 0) >= thr)]
        if len(ok) < 6:
            continue
        obs = []
        for i in range(1, len(days)):
            d0, d1 = days[i - 1], days[i]
            row = []
            for s in ok:
                a, b = px[s].get(d0), px[s].get(d1)
                if not a or not b or not a[0] or not a[1] or not b[0] or not b[1]:
                    continue
                s0 = a[1] / a[0] - 1.0
                s1 = b[1] / b[0] - 1.0
                if abs(s0) > 0.20 or abs(s1) > 0.20:
                    continue
                row.append((s, s0, s1))
            if len(row) < 6:
                continue
            avg = sum(x[1] for x in row) / len(row)
            for s, s0, s1 in row:
                rel = s0 - avg
                if abs(rel) >= 0.015:
                    obs.append((-1.0 if rel > 0 else 1.0) * s1 - COST)
        m, t, n = st(obs)
        win = sum(1 for y in obs if y > 0) / n if n else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-18s %8d %8d %+13.4f%% %+8.2f %9.1f%% %s"
              % (nm, n, len(ok), m * 100, t, win * 100, vd))
    print()
    print("  ── ⭐ 最严过滤（L4 量≥50,000）下的分档 ──")
    ok = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    allobs = []
    for i in range(1, len(days)):
        d0, d1 = days[i - 1], days[i]
        row = []
        for s in ok:
            a, b = px[s].get(d0), px[s].get(d1)
            if not a or not b or not a[0] or not a[1] or not b[0] or not b[1]:
                continue
            s0 = a[1] / a[0] - 1.0
            s1 = b[1] / b[0] - 1.0
            if abs(s0) > 0.20 or abs(s1) > 0.20:
                continue
            row.append((s, s0, s1))
        if len(row) < 6:
            continue
        avg = sum(x[1] for x in row) / len(row)
        for s, s0, s1 in row:
            allobs.append((d1, s0 - avg, s1))
    for thr in (0.0, 0.010, 0.015, 0.020, 0.030):
        sub = [(r, s1) for _, r, s1 in allobs if abs(r) >= thr]
        if len(sub) < 100:
            continue
        ys = [(-1.0 if r > 0 else 1.0) * s1 - COST for r, s1 in sub]
        m, t, n = st(ys)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ |rel|≥%.1f%% n=%-6d 净 %+.4f%% · t **%+.2f** %s"
              % (thr * 100, n, m * 100, t, vd))
    print()
    print("  ── ⭐ 最严过滤下的逐年 ──")
    sub = [(d, (-1.0 if r > 0 else 1.0) * s1 - COST) for d, r, s1 in allobs
           if abs(r) >= 0.015]
    byy = collections.defaultdict(list)
    for d, y in sub:
        byy[d[:4]].append(y)
    for y in sorted(byy):
        m, t, n = st(byy[y])
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
        print("     ⭐ %s n=%-5d 净 %+.4f%% · t **%+.2f** %s" % (y, n, m * 100, t, vd))
    print()
    print("  ⚠ 两条边界（照实）：")
    print("     ① ⚠ **流动性门槛用近 250 日均量**")
    print("     ② ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
