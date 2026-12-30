# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 条件有效性热力图 v2（⚠ 重写 · 带自检）。

⚠ v1 有 bug（`ys` 空）⇒ ⭐ **本器从头重写，且【每步自检】** ✓
"""
from __future__ import annotations

import collections
import math
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.000364


def tstat(ys):
    n = len(ys)
    if n < 25:
        return (0.0, 0.0, n)
    m = sum(ys) / n
    sd = math.sqrt(sum((y - m) ** 2 for y in ys) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
syms = [r[0] for r in conn.execute(
    "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
    "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 1200 "
    "ORDER BY c DESC LIMIT 40")]
closes = {}
for s in syms:
    closes[s] = list(conn.execute(
        "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
        "ORDER BY trade_date", (s,)))
conn.close()

# ⭐ 1) 全市场指数（等权日收益）
bydate = collections.defaultdict(list)
for s, rows in closes.items():
    prev = None
    for d, o, c in rows:
        if c and prev:
            r = c / prev - 1.0
            if abs(r) < 0.15:
                bydate[d].append(r)
        prev = c if c else prev
idx = {d: sum(v) / len(v) for d, v in bydate.items() if len(v) >= 10}
ds = sorted(idx)
print("  ⭐ 指数 %d 日（%s ~ %s）" % (len(ds), ds[0], ds[-1]))

# ⭐ 2) 状态变量
vol20 = {}
for i in range(20, len(ds)):
    w = [idx[ds[j]] for j in range(i - 19, i + 1)]
    m = sum(w) / 20
    vol20[ds[i]] = math.sqrt(sum((x - m) ** 2 for x in w) / 19)
print("  ⭐ vol20 = %d" % len(vol20))

# ⭐ 3) 观测（⚠ 只保留在指数日历里的日期）
obs = []
for s, rows in closes.items():
    recs = {}
    prev = None
    for d, o, c in rows:
        if c and prev and d in vol20:
            recs[d] = (o, c, prev)
        prev = c if c else prev
    for d, (o, c, pc) in recs.items():
        if not o or not pc:
            continue
        gap = o / pc - 1.0
        if abs(gap) > 0.08:
            continue
        side = 1.0 if gap < -0.005 else (-1.0 if gap > 0.005 else 0.0)
        if side == 0:
            continue
        pnl = side * (c / o - 1.0) - COST
        if abs(pnl) > 0.5:
            continue
        obs.append((d, side, s, pnl))
print("  ⭐ 观测 %d" % len(obs))
if not obs:
    sys.exit(2)

# ⭐ 自检
sample = obs[:3]
print("  ⭐ 自检样本：%s" % [(a, b, c_, round(d * 100, 4)) for a, b, c_, d in sample])

# ⭐ 4) 时间尺度（⚠ 用指数日历）
print()
print("  ── ① 时间尺度（⚠ 持有 m 日）──")
di = {d: i for i, d in enumerate(ds)}
closeby = {}
for s, rows in closes.items():
    closeby[s] = {d: c for d, o, c in rows if c}
for m in (1, 2, 3, 5, 10):
    ys = []
    for d, side, s, _ in obs:
        i = di.get(d)
        if i is None or i + m >= len(ds):
            continue
        p0 = closeby[s].get(d)
        p1 = closeby[s].get(ds[i + m])
        o = None
        for dd, oo, cc in closes[s]:
            if dd == d:
                o = oo
                break
        if not o or not p0 or not p1:
            continue
        ys.append(side * (p1 / o - 1.0) - COST)
    mu, t, n = tstat(ys)
    win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
    print("     m=%-3d n=%-6d 净=%+.4f%% t=%+.2f 胜率=%.1f%%" % (m, n, mu * 100, t, win * 100))

# ⭐ 5) 状态分位（⚠ m=1）
print()
print("  ── ② 状态分位（⚠ m=1 · 5 分位）──")
for name, var in (("波动率", vol20),):
    o2 = [(d, side, s, pnl) for d, side, s, pnl in obs if d in var]
    o2.sort(key=lambda x: var[x[0]])
    q = len(o2) // 5
    print("     ⭐ %s（n=%d）：" % (name, len(o2)), end="")
    for k in range(5):
        seg = o2[k * q:(k + 1) * q] if k < 4 else o2[4 * q:]
        ys = [x[3] for x in seg]
        mu, t, n = tstat(ys)
        print(" Q%d:%+.3f%%(t=%+.1f,n=%d)" % (k + 1, mu * 100, t, n), end="")
    print()

# ⭐ 6) 时间单位（周/月/季/年）
print()
print("  ── ③ 时间单位（⚠ 该单位的平均 P&L）──")
for name, keyf in (("月", lambda d: d[:7]),
                   ("季", lambda d: "%sQ%d" % (d[:4], (int(d[5:7]) - 1) // 3 + 1)),
                   ("年", lambda d: d[:4])):
    g = collections.defaultdict(list)
    for d, side, s, pnl in obs:
        g[keyf(d)].append(pnl)
    rows = [(k, *tstat(v)) for k, v in g.items() if len(v) >= 25]
    rows.sort(key=lambda x: -x[1])
    print("     ⭐ %s（%d 组）：最好 %s" % (
        name, len(rows),
        " ".join("%s:%+.3f%%(t=%+.1f)" % (k, mu * 100, t) for k, mu, t, n in rows[:4])))
    print("        ⛔ 最差：%s" % " ".join("%s:%+.3f%%(t=%+.1f)" % (k, mu * 100, t)
                                          for k, mu, t, n in rows[-4:]))
print()
print("  ⚠ 边界：① 分组是事后选的 ② m>1 有重叠 ③ 本器不下单")
