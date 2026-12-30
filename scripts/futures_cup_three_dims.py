# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 三个未测维度：⭐ 方向不对称 + 市场状态 + 日历效应。

## 为什么（⚠ 都是我没测过的）
| # | 维度 | 为什么可能有效 |
|---|---|---|
| **1** | ⭐ **方向不对称**（做多 vs 做空）| ⚠️ 商品期货有【便利收益/仓储】⇒ 上下跳空可能不对称 |
| **2** | ⭐ **市场状态交互**（σ 归一信号 × 全市场波动率）| ⚠️ 我测过"跳空反转 × σ 分位"（⚠ 但那是【固定阈值】版）⇒ **σ 归一版没测过** |
| **3** | ⭐ **日历效应**（星期 / 月份 / 长假前后）| ⚠️ 长假效应在【大跳空】上显著（+0.66% t=3.81）⇒ ⭐ 值得看是不是所有假期效应 |
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")
COST = 0.00020
THR = 2.5


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 800 "
        "ORDER BY c DESC")]
    syms = [s for s in syms if s not in EXCL]
    data = {}
    market = collections.defaultdict(list)
    for s in syms:
        data[s] = list(conn.execute(
            "SELECT trade_date, open, close, close_oi FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
        prev = None
        for d, o, c, oi in data[s]:
            if c and prev:
                r = c / prev - 1.0
                if abs(r) < 0.15:
                    market[d].append(r)
            prev = c if c else prev
    conn.close()
    idx = {d: sum(v) / len(v) for d, v in market.items() if len(v) >= 10}
    ds_all = sorted(idx)
    mvol = {}
    for i in range(20, len(ds_all)):
        w = [idx[ds_all[j]] for j in range(i - 19, i + 1)]
        mu = sum(w) / 20
        mvol[ds_all[i]] = math.sqrt(sum((x - mu) ** 2 for x in w) / 19)
    print("⭐⭐⭐⭐⭐ 三个未测维度（σ 归一信号）")
    print("═" * 104)
    obs = []
    for s, rows in data.items():
        recs, prev = [], None
        for d, o, c, oi in rows:
            if c and prev:
                recs.append((d, o, c, prev, oi))
            prev = c if c else prev
        for i in range(21, len(recs)):
            d, o, c, pc, oi = recs[i]
            if not o or not pc or not c:
                continue
            gap = o / pc - 1.0
            oi_prev = recs[i - 1][4]
            oich = (abs(oi - oi_prev) / oi_prev) if (oi and oi_prev) else None
            if abs(gap) > 0.10:
                continue
            if abs(gap) > 0.04 and (oich is not None and oich > 0.20):
                continue
            w = [recs[k][2] / recs[k][3] - 1.0 for k in range(i - 20, i)]
            mu = sum(w) / len(w)
            sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
            if not sd:
                continue
            z = gap / sd
            if abs(z) <= THR or abs(z) > 8:
                continue
            obs.append((d, s, z, gap, c / o - 1.0, mvol.get(d)))
    print("  ⭐ 观测 **%d**（⚠ 已用 OI 判据剔换月）" % len(obs))
    print()
    # ══ 1 方向不对称 ══
    print("  ── ① ⭐ 方向不对称（⚠ 做多 vs 做空）──")
    print("     %-18s %8s %12s %9s %10s" % ("方向", "数量", "净收益", "t", "胜率"))
    print("     " + "-" * 58)
    for nm, cond in (("⭐ 做多（z < −2.5）", lambda z: z < 0),
                     ("⚠ 做空（z > +2.5）", lambda z: z > 0)):
        sub = [(-1.0 if z > 0 else 1.0) * seg - COST for _, _, z, g, seg, mv in obs if cond(z)]
        mu, t, n = st(sub)
        win = sum(1 for y in sub if y > 0) / len(sub) if sub else 0
        print("     %-18s %8d %+11.4f%% %+8.2f %9.1f%%" % (nm, n, mu * 100, t, win * 100))
    print()
    # ══ 2 市场状态交互 ══
    print("  ── ② ⭐ 市场状态交互（⚠ 全市场 σ 分位 · 5 档）──")
    sub = [(mv, (-1.0 if z > 0 else 1.0) * seg - COST) for _, _, z, g, seg, mv in obs if mv]
    sub.sort(key=lambda x: x[0])
    q = len(sub) // 5
    print("     %-14s %8s %12s %9s %10s" % ("σ 分位", "数量", "净收益", "t", "胜率"))
    print("     " + "-" * 56)
    for k in range(5):
        seg = sub[k * q:(k + 1) * q] if k < 4 else sub[4 * q:]
        ys = [y for _, y in seg]
        mu, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / len(ys)
        print("     %-14s %8d %+11.4f%% %+8.2f %9.1f%%" % ("第 %d 分位" % (k + 1), n, mu * 100, t, win * 100))
    print()
    # ══ 3 日历效应 ══
    print("  ── ③ ⭐ 日历效应 ──")
    print("     ⭐ 按【星期】：")
    for nm, keyf in (("星期", lambda d: dt.date.fromisoformat(d).weekday()),
                     ("月份", lambda d: int(d[5:7]))):
        g = collections.defaultdict(list)
        for d, s, z, gap, seg, mv in obs:
            g[keyf(d)].append((-1.0 if z > 0 else 1.0) * seg - COST)
        parts = []
        for k in sorted(g):
            if len(g[k]) < 30:
                continue
            mu, t, n = st(g[k])
            lab = "周%d" % (k + 1) if nm == "星期" else "%d月" % k
            parts.append("%s:%+.3f%%(t=%+.1f,n=%d)" % (lab, mu * 100, t, n))
        print("        ⭐ %s" % " ".join(parts))
    # ⭐ 长假前后（⚠ 间隔 ≥4 日）
    print("     ⭐ 长假后首日 vs 平时：")
    hol, nrm = [], []
    for d, s, z, gap, seg, mv in obs:
        try:
            prevd = None
            for dd in ds_all:
                if dd < d:
                    prevd = dd
                else:
                    break
            gd = (dt.date.fromisoformat(d) - dt.date.fromisoformat(prevd)).days if prevd else 1
        except Exception:
            gd = 1
        y = (-1.0 if z > 0 else 1.0) * seg - COST
        (hol if gd >= 4 else nrm).append(y)
    for nm, v in (("⭐ 长假后首日", hol), ("⚠ 平时", nrm)):
        mu, t, n = st(v)
        print("        ⭐ %-12s n=%-5d 净 %+.4f%% · t **%+.2f**" % (nm, n, mu * 100, t))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **σ 归一信号 + OI 剔换月**（⚠ 判据 R5）")
    print("     ② ⚠ **市场状态只用了 σ**（⚠ 未试趋势/偏度）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
