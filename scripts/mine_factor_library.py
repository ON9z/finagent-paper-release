# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 挖 FinAgent 的因子库 PnL（⚠ 直接找"已验证"的因子）。"""
from __future__ import annotations

import collections
import math
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
rows = list(conn.execute(
    "SELECT factor, date, net, cum_nav FROM observation_factor_pnl ORDER BY factor, date"))
conn.close()
byf = collections.defaultdict(list)
for f, d, net, nav in rows:
    byf[f].append((d, net, nav))
print("══ ⭐ 因子 PnL（%d 个因子 · 2016-01-04 → 2026-09-30）══" % len(byf))


def st(xs):
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


out = []
for f, v in byf.items():
    nets = [x[1] for x in v if x[1] is not None]
    if len(nets) < 200:
        continue
    mu, t, n = st(nets)
    # ⭐ 累计
    cum = 0.0
    for x in nets:
        cum += x
    # ⭐ 最大回撤
    c, pk, mdd = 0.0, 0.0, 0.0
    for x in nets:
        c += x
        pk = max(pk, c)
        mdd = max(mdd, pk - c)
    # ⭐ 近 3 年
    rec = [x[1] for x in v if x[1] is not None and x[0] >= "2024-01-01"]
    m2, t2, n2 = st(rec) if rec else (0, 0, 0)
    # ⭐ OOS：前 60% / 后 40%
    cut = int(0.6 * len(nets))
    m3, t3, _ = st(nets[:cut])
    m4, t4, _ = st(nets[cut:])
    out.append((f, n, mu * 100, t, cum * 100, mdd * 100, t2, m4 * 100, t4))
out.sort(key=lambda r: -r[3])
print()
print("  %-32s %6s %10s %8s %12s %10s %8s %8s" %
      ("因子", "n", "日均bp", "t", "累计%", "回撤%", "近3年t", "OOS t"))
print("  " + "-" * 104)
for f, n, mubp, t, cum, mdd, t2, mo, to in out[:22]:
    print("  %-32s %6d %+10.2f %+8.2f %+12.1f %10.1f %+8.2f %+8.2f"
          % (f, n, mubp * 100, t, cum, mdd, t2, to))
print()
print("  ── ⭐⭐ 同时满足【全样本 t>3】【近3年 t>2】【OOS t>2】的因子 ──")
good = [r for r in out if r[3] > 3 and r[6] > 2 and r[8] > 2]
print("     ⭐ 命中 **%d / %d**" % (len(good), len(out)))
for f, n, mubp, t, cum, mdd, t2, mo, to in good:
    print("        ⭐ %-32s 日均 %+.2fbp · t=%+.2f · 累计 %+.0f%% · 回撤 %.1f%% · 近3年 t=%+.2f · OOS t=%+.2f"
          % (f, mubp * 100, t, cum, mdd, t2, to))
