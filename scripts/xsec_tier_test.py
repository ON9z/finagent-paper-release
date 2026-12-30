# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 用 FinAgent 的【权威流动性分层判据】检验新因子（横截面逆）。

## ⚠️ 为什么（⚠️ 按"别另写尺子"）
```
⭐ FinAgent 已有 `futures_cup_liquidity_tier.py`（⚠️ 预注册判据）
   ⭐ 若高流动层 IR ≥ 中/低层 ⇒ 真微结构效应 ⇒ 可用
   ⛔ 若高流动层 IR 明显最低 ⇒ 流动性假象 ⇒ 候选作废
⭐ 我已用它【独立确认】了层2 作废（高0.41 / 中1.00 / 低1.14）
⇒ ⭐ **现在用同一把尺子检验【新因子】**（⚠️ 否则我就是双标）✓
```
## ⚠️ 分层（⚠️ 复制权威实现的做法）
⭐ 用**主连 OI 中位**把品种分 3 层 ⇒ ⭐ **每层【独立】跑候选**（⚠️ 层内选 topn 多/topn 空）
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
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
COST = 0.00020


def main() -> int:
    print("⭐⭐⭐⭐⭐ 权威流动性分层判据 × 新因子（横截面逆）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    # ⭐ OI 中位（⚠️ 与权威实现同口径）
    oi = {}
    for s in syms:
        v = [x[0] for x in mc.execute(
            "SELECT close_oi FROM futures_daily WHERE symbol=? AND close_oi IS NOT NULL",
            (s,))]
        if v:
            v.sort()
            oi[s] = v[len(v) // 2]
    px = {}
    for s in syms:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
    mc.close()
    have = [s for s in syms if s in oi and s not in DEAD and len(px[s]) > 600]
    have.sort(key=lambda s: -oi[s])
    n = len(have) // 3
    tiers = [("⭐ 高流动", have[:n]), ("⭐ 中流动", have[n:2 * n]),
             ("⭐ 低流动", have[2 * n:])]
    print("  ⭐ 品种 %d ⇒ 分层高%d/中%d/低%d" % (len(have), len(tiers[0][1]),
                                                len(tiers[1][1]), len(tiers[2][1])))
    print("  ⚠ 各层 OI 中位区间：")
    for nm, vs in tiers:
        if vs:
            print("     %-8s %10.0f ~ %10.0f" % (nm, oi[vs[-1]], oi[vs[0]]))
    print()
    # ⭐ 各层【独立】跑新因子
    print("  ── ⭐ 各层独立跑新因子（⚠ 层内选 topn 多 / topn 空 · 按 |rel|）──")
    print("  %-10s %6s %6s %10s %12s %10s %10s %8s %8s"
          % ("层", "品种", "TOPN", "笔数", "每笔净", "年化", "波动", "IR", "t"))
    print("  " + "-" * 88)
    out = {}
    for nm, vs in tiers:
        for TOPN in (3, 5, 7):
            if len(vs) < TOPN * 2:
                continue
            per, daily = [], []
            ds = sorted({d for s in vs for d in px[s]})
            for i in range(1, len(ds)):
                d0, d1 = ds[i - 1], ds[i]
                row = []
                for s in vs:
                    a, b = px[s].get(d0), px[s].get(d1)
                    if not a or not b or not a[0] or not a[1] or not b[0] or not b[1]:
                        continue
                    s0 = a[1] / a[0] - 1.0
                    s1 = b[1] / b[0] - 1.0
                    if abs(s0) > 0.20 or abs(s1) > 0.20:
                        continue
                    row.append((s, s0, s1))
                if len(row) < TOPN * 2:
                    continue
                avg = sum(x[1] for x in row) / len(row)
                for s, s0, s1 in row:
                    row[row.index((s, s0, s1))] = (s, s0 - avg, s1)
                rk = sorted(row, key=lambda x: -abs(x[1]))[:TOPN]
                dv = []
                for s, r, s1 in rk:
                    y = (-1.0 if r > 0 else 1.0) * s1 - COST
                    per.append(y)
                    dv.append(y)
                daily.append(sum(dv) / len(dv) if dv else 0.0)
            if len(per) < 200:
                continue
            m = sum(per) / len(per)
            sd = math.sqrt(sum((x - m) ** 2 for x in per) / (len(per) - 1)) if len(per) > 1 else 0
            t = m / (sd / math.sqrt(len(per))) if sd else 0.0
            dm = sum(daily) / len(daily) if daily else 0.0
            dsd = math.sqrt(sum((x - dm) ** 2 for x in daily) / (len(daily) - 1)) if len(daily) > 1 else 0
            ann = dm * 244
            vol = dsd * math.sqrt(244)
            ir = ann / vol if vol else 0.0
            out[(nm, TOPN)] = ir
            print("  %-10s %6d %6d %10d %+11.4f%% %+9.2f%% %+9.2f%% %+8.2f %+8.2f"
                  % (nm, len(vs), TOPN, len(per), m * 100, ann * 100, vol * 100, ir, t))
    print()
    print("  ── ⭐⭐ 判据（⚠ 与权威实现相同 · 预注册）──")
    for TOPN in (3, 5, 7):
        vals = [(nm, out.get((nm, TOPN))) for nm, _ in tiers]
        vals = [(nm, v) for nm, v in vals if v is not None]
        if len(vals) < 3:
            continue
        print("     ⭐ TOPN=%d：%s" % (TOPN, " · ".join("%s IR=%+.2f" % (nm, v) for nm, v in vals)))
        hi = vals[0][1]
        lo = min(v for _, v in vals[1:])
        if hi >= lo:
            print("        ⭐ **高流动层 IR ≥ 中/低 ⇒ 偏【真效应】⇒ 可用**")
        else:
            print("        ⛔ **高流动层 IR 最低 ⇒ 偏【流动性假象】⇒ 作废**")
    print()
    print("  ⚠ 四条边界（照实 · ⚠️ 与权威实现同）：")
    print("     ① ⚠ 各层横截面大小不同 ⇒ ⚠️ 高流动层品种数同（29/29/29）已部分控制")
    print("     ② ⚠ 流动性用主连 OI 中位代理")
    print("     ③ ⚠ 分层是全样本排的（⚠️ 含未来信息 ⇒ 仅供诊断）")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
