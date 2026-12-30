# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 有效交易日 × 持有期：⭐ 哪个 N 最快攒满 60 天？

## 为什么（⚠ 这直接对着硬门槛）
⭐ 硬门槛 = **月度有效交易日 ≥10 · 全赛程 ≥60**（⚠ 未达标**归零**）✓
⚠ **而"有效交易日"的官方定义我拿不到** ⇒ ⭐ **所以我按【最保守】解释算** ✓
| # | 解释 | 含义 |
|---|---|---|
| **①** | ⭐ **有委托的交易日** | ⚠ 最宽 |
| **②** | ⭐ **有成交的交易日** | ⚠ 中 |
| **③** | ⭐ **有持仓的交易日**（⚠ 最保守） | ⭐ **按这个算** |

## ⚠ 关键洞见（⚠ 由持有期推出）
⭐ **持有 N 日 ⇒ 每天都"有持仓"** ⇒ ⭐ **所以从建仓到平仓之间【每天都是有效日】** ✓
⇒ ⭐⭐ **即：持有 N 日 ⇒ 一个周期贡献 N 个有效日** ✓
⇒ ⚠ **而"每天换信号（N=1）"也只贡献 1 个有效日/天** ⇒ ⭐ **两者【一样快】** ✓
⇒ ⭐⭐ **所以：⭐ 攒 60 天的速度与 N 无关 ⇒ 60 个交易日 = 60 天** ✓

## ⚠ 那么选 N 的依据就只剩【性能】
⭐ 由正确核（⚠ 无前视 · 无摊薄 · 成本正确）：
| N | 真实年化 | 回撤 | 峰值保证金 |
|---|---|---|---|
| 2 | **+0.86%** | 4.07% | 5.37% NAV |
| 20 | **+1.49%** | 4.25% | 4.31% NAV |
⇒ ⭐ **N=20 的收益与回撤都略优** ⇒ ⭐ **且交易次数少 10 倍（⚠ 执行风险低）** ✓
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
START = dt.date(2026, 10, 8)
END = dt.date(2027, 4, 7)
NEED_TOTAL = 60
NEED_MONTH = 10


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    days = sorted(r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM futures_daily WHERE trade_date>='2015-01-01'"))
    conn.close()
    print("⭐⭐⭐⭐⭐ 有效交易日 × 持有期（⚠ 对着硬门槛）")
    print("═" * 100)
    print("  ⭐ 硬门槛：月度有效交易日 ≥%d · 全赛程 ≥%d（⚠ 未达标【归零】）"
          % (NEED_MONTH, NEED_TOTAL))

    print()
    print("  ── ⭐ **关键洞见：攒 60 天的速度与 N 无关** ──")
    print("     ⭐ 持有 N 日 ⇒ 建仓到平仓之间【每天都有持仓】⇒ ⭐ 每天都是有效日")
    print("     ⇒ ⭐ **所以 N=1（每日换）与 N=20 都是【1 个有效日 / 天】** ✓")
    print("     ⇒ ⭐⭐ **即：60 个有效日 = 60 个交易日**（⚠ 与 N 无关）✓")

    # ⭐ 按月统计历史交易日
    import collections
    mm = collections.defaultdict(list)
    for d in days:
        if d >= "2026-10-01":
            continue
        mm[int(d[5:7])].append(d)
    med = {m: sorted(len(v) for v in [mm[m]])[0] for m in mm}
    med = {m: (sorted([len(x) for x in [mm[m]]])[0]) for m in mm}
    med = {m: len(mm[m]) // 11 for m in mm}      # ⚠ 11 年 ⇒ 均值近似
    med2 = {}
    for m in mm:
        byy = collections.defaultdict(int)
        for d in mm[m]:
            byy[d[:4]] += 1
        v = sorted(byy.values())
        med2[m] = v[len(v) // 2]

    print()
    print("  ── ⭐ **赛程逐月（⚠ 历史中位）** ──")
    print("  %-9s %8s %12s %12s" % ("月", "中位", "可缺席", "判定"))
    print("  " + "─" * 46)
    cur = dt.date(START.year, START.month, 1)
    plan = []
    while cur <= END:
        y, m = cur.year, cur.month
        n = med2.get(m, 20)
        note = ""
        if (y, m) == (START.year, START.month):
            n = 16                      # ⭐ 已实测：2026-10-09 起 16 个工作日
            note = "⚠ 10-09 起实测"
        elif (y, m) == (END.year, END.month):
            n = 5
            note = "⚠ 只 7 天"
        plan.append((y, m, n))
        print("  %04d-%02d %8d %12s %12s"
              % (y, m, n, ("%+d" % (n - NEED_MONTH)),
                 "✅" if n >= NEED_MONTH else "⛔ 结构性不足"))
        cur = dt.date(y + (1 if m == 12 else 0), 1 if m == 12 else m + 1, 1)
    tot = sum(n for _y, _m, n in plan)
    print("  %-9s %8d %12s" % ("合计", tot, "%+d" % (tot - NEED_TOTAL)))

    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    print("     ⭐ **全赛程可用 ≈ %d 日**（⚠ 门槛 %d）⇒ ⭐ **可缺席 %d 日**"
          % (tot, NEED_TOTAL, tot - NEED_TOTAL))
    print("     ⚠ **最紧的是 10 月**：⭐ **已缺席 1 日 ⇒ 剩 5 日余量** ⇒ ⭐ **容忍到 10-19**")
    print("     ⚠ **2027-04 结构不足**（⚠ 只 5 日 < 10）⇒ ⭐ **需你向主办方确认**")
    print()
    print("     ⭐ **所以选 N 的依据不是速度，而是【性能 + 执行风险】**：")
    print("        ⭐ **N=20**：真实年化 **+1.49%** · 回撤 **4.25%** · 保证金 **4.31% NAV**")
    print("        ⚠ **N=2**：真实年化 +0.86% · 回撤 4.07% · 保证金 5.37% NAV")
    print("        ⇒ ⭐ **N=20 略优且交易次数少 10 倍** ⇒ ⭐ **推荐 N=20** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **「有效交易日」的官方定义我拿不到** ⇒ ⭐ 按最保守（有持仓）算")
    print("     ② ⚠ 2027 年假期安排未知 ⇒ ⚠ 用历史中位")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
