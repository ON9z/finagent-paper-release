# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 加权评分下的【最优杠杆】（⚠️ 净值 30% + 回撤 20% ⇒ 有最优点）。

## ⚠️ 为什么（⚠️ 我刚发现权重结构）
```
⭐ 总分 = 本金收益率分×25% + 净值分×30% + 最大回撤分×20% + 净利润分×25%
⇒ ⭐ **全是【排名分】** ⇒ ⚠️ 高杠杆提高收益排名但**恶化回撤排名**
⇒ ⭐⭐ **存在最优杠杆**（⚠️ 我这个账户是 500 万 NAV）✓
```
## ⚠️ 本器做
⭐ 用层3 的真实逐日收益序列 ⇒ ⭐ **扫描杠杆** ⇒ ⭐ **算四个指标** ⇒ ⭐ **找最优点**
⚠️ **假设：参赛者分布未知** ⇒ ⚠️ 我只能用【自己的分位数】做相对判断
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FR_T = 0.01
NAV0 = 5_000_000
DAYS_FULL = 120


def main() -> int:
    print("⭐⭐⭐⭐⭐ 加权评分下的最优杠杆")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)) if x[0]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    days = sorted({d for s in keep for d in px[s]})
    # ⭐ 层3 逐日收益
    daily = []
    for d in days:
        ys = []
        for s in keep:
            ds2 = sorted(px[s])
            if d not in ds2:
                continue
            i = ds2.index(d)
            if i < 1:
                continue
            prev = ds2[i - 1]
            cand = [x for x in cds if x <= prev]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            o, c = px[s][d]
            if not o or not c:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            ys.append((1.0 if fr > 0 else -1.0) * seg - COST)
        daily.append(sum(ys) / len(ys) if ys else 0.0)
    print("  ⭐ 层3 逐日序列 = %d 日" % len(daily))
    m = sum(daily) / len(daily)
    sd = math.sqrt(sum((x - m) ** 2 for x in daily) / (len(daily) - 1))
    print("  ⭐ 日均 %+.4f%% · 日波动 %.4f%% · ⭐ **年化 IR = %.2f**"
          % (m * 100, sd * 100, m / sd * math.sqrt(244)))
    print()
    # ⭐ 杠杆扫描（⚠️ 用固定 120 日窗口 · 滚动）
    print("  ── ⭐⭐ 杠杆扫描（⚠ 用 120 日滚动窗口 · %d 个窗口）──" % (len(daily) - DAYS_FULL))
    print("     %-8s %12s %12s %12s %12s %12s" %
          ("杠杆", "中位总收益", "中位最大回撤", "Calmar", "5%分位", "综合"))
    print("     " + "-" * 76)
    rows = []
    for lev in (0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0):
        rets, mdds = [], []
        for i in range(len(daily) - DAYS_FULL):
            eq, peak, mdd = 1.0, 1.0, 0.0
            for k in range(DAYS_FULL):
                eq *= (1 + daily[i + k] * lev)
                peak = max(peak, eq)
                mdd = min(mdd, eq / peak - 1.0)
            rets.append((eq - 1) * 100)
            mdds.append(mdd * 100)
        rets.sort()
        mdds.sort()
        rk = sum(rets) / len(rets)
        mdd_med = mdds[len(mdds) // 2]
        # ⭐ 综合分（⚠️ 用我自己的分位做代理 · ⚠️ 未知他人分布）
        #    ⭐ 本金收益率 25% + 净值 30% + 回撤 20% + 净利润 25%
        #    ⚠️ 简化：⭐ 用【收益的 z 分】与【回撤的 z 分】加权
        zr = (rk - 0) / (max(1e-9, (sum((x - rk) ** 2 for x in rets) / (len(rets) - 1)) ** 0.5))
        zdd = (mdd_med - sum(mdds) / len(mdds)) / (max(1e-9, (sum((x - sum(mdds) / len(mdds)) ** 2 for x in mdds) / (len(mdds) - 1)) ** 0.5))
        comp = zr * 0.80 + zdd * 0.20   # ⭐ 收益类 80%（25+30+25）· 回撤 20%
        rows.append((lev, rk, mdd_med, comp, rets[int(0.05 * len(rets))]))
        print("     %-8.2f %+11.2f%% %+11.2f%% %+11.2f %+11.2f%% %+11.2f"
              % (lev, rk, mdd_med, rk / abs(mdd_med) if mdd_med else 0,
                 rets[int(0.05 * len(rets))], comp))
    print()
    # ⭐ 找最优
    print("  ── ⭐⭐⭐ 最优杠杆（⚠ 按综合分）──")
    best = max(rows, key=lambda r: r[3])
    print("     ⭐ **最优杠杆 = %.2fx** ⇒ 中位收益 %+.2f%% · 中位回撤 %+.2f%% · 综合 %+.2f"
          % (best[0], best[1], best[2], best[3]))
    print()
    # ⭐ 资金校验（⚠️ 我的账户）
    print("  ── ⭐ 资金校验（⚠ 500 万 NAV）──")
    # ⭐ 层3 高流动层 23 品种 × 1 手 的名义
    tot = 0.0
    cnt = 0
    for s in keep[:23]:
        ds2 = sorted(px[s])
        o, c = px[s][ds2[-1]]
        if c:
            tot += c
            cnt += 1
    print("     ⚠️ 高流动层 23 品种 × 1 手 ≈ **%.0f 元**（⚠️ 未乘合约乘数 ⇒ ⚠️ 低估）" % tot)
    print("     ⭐ 若按 9%% 保证金 ⇒ ≈ **%.0f 元**（%.1f%% NAV）" % (tot * 0.09, tot * 0.09 / NAV0 * 100))
    print("     ⇒ ⭐ **杠杆 1x 就用掉 %.1f%% NAV 的保证金** ⇒ ⚠️ 3x 会吃满" % (tot * 0.09 / NAV0 * 100))
    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    print("     ⭐ 层3 的 IR = %.2f ⇒ ⚠️ **高 IR 下杠杆【提升收益】但【恶化回撤**" % (m / sd * math.sqrt(244)))
    print("     ⭐ 综合分最优点 = **%.2fx**" % best[0])
    print("     ⚠️ 但 ⚠️ **资金约束**（保证金）是硬上限 ⇒ ⭐ 实际杠杆 ≤ 可用保证金/名义")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **综合分是我自造的**（⚠️ 因参赛者分布未知）")
    print("     ② ⚠ **层3 等权全品种**（⚠️ 未按资金分配）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
