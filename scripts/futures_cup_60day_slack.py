# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 60 天门槛的余量测算（⚠ 用真实交易日历 · 权威源）。

## 为什么（⚠ 由用户第 1 条消息推出）
⛔ 官方告知：**数据重置中，暂时不能操作，时间未定** ⇒
⚠ **即"缺席多少天"是未知的** ⇒ ⭐ **必须先算出【能缺席多少天】** ✓

## ⚠ 数据源（⭐ 用本仓自己的库，⛔ 不猜）
⭐ `futures_daily` 里 **2016—2026 每个年度的交易日** ⇒ ⭐ **按【年月】统计历史交易日数** ✓
⇒ ⭐ 由此得每个月"通常有多少个交易日" ⇒ ⭐ **再乘赛程的 6 个月** ✓
⚠ **但 2027 年的假期我拿不到** ⇒ ⭐ **用 2016—2026 的【同月均值】** ✓
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
START = dt.date(2026, 10, 8)      # ⚠ 开盘
END = dt.date(2027, 4, 7)         # ⚠ 结束
NEED_TOTAL = 60
NEED_MONTH = 10


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT DISTINCT trade_date FROM futures_daily WHERE trade_date>='2015-01-01'"))
    conn.close()
    alldays = sorted(r[0] for r in rows)
    print("⭐⭐⭐⭐⭐ 60 天门槛的余量测算")
    print("═" * 100)
    print("  ⭐ 赛程 **%s → %s**（⚠ %.0f 天 / %.1f 个月）"
          % (START, END, (END - START).days + 1, ((END - START).days + 1) / 30.44))
    print("  ⭐ 硬门槛：月度有效交易日 ≥ %d · 全赛程 ≥ %d（⚠ 未达标【归零】）"
          % (NEED_MONTH, NEED_TOTAL))

    # ⭐ 按月统计历史交易日数（⚠ 只到 2026-09 ⇒ 不污染）
    bymon = collections.defaultdict(list)
    for d in alldays:
        if d >= "2026-10-01":
            continue
        bymon[d[:7]].append(d)
    mm = collections.defaultdict(list)
    for k, v in bymon.items():
        mm[int(k[5:7])].append(len(v))
    print()
    print("  ── ⭐ **各月历史交易日数**（⚠ 2015-01 → 2026-09）──")
    print("  %-4s %6s %6s %6s %6s %7s" % ("月", "样本", "最少", "中位", "最多", "均值"))
    print("  " + "─" * 40)
    med = {}
    for m in range(1, 13):
        v = sorted(mm.get(m, []))
        if not v:
            continue
        median = v[len(v) // 2]
        med[m] = median
        print("  %-4d %6d %6d %6d %6d %7.1f"
              % (m, len(v), v[0], median, v[-1], sum(v) / len(v)))
    tot = sum(med.values())
    print("  %-4s %6s %6s %6s %6s %7.1f" % ("全年", "—", "—", "—", "—", tot))

    # ⭐ 赛程的 6 个月
    print()
    print("  ── ⭐ **赛程逐月测算**（⚠ 用上表中位数）──")
    print("  %-9s %8s %10s %12s %s" % ("月", "历史中位", "需 ≥10?", "缺席余量", "备注"))
    print("  " + "─" * 74)
    cur = dt.date(START.year, START.month, 1)
    plan = []
    while cur <= END:
        y, m = cur.year, cur.month
        n = med.get(m, 20)
        if (y, m) == (START.year, START.month):
            # ⚠ 10 月从 8 日起 ⇒ 大约扣掉 5 个交易日（10-01~10-07 是国庆）
            n = max(0, n - 5)
            note = "⚠ 从 10-08 起 ⇒ 已扣 5 日"
        elif (y, m) == (END.year, END.month):
            n = int(round(n * 7.0 / 30.44))
            note = "⚠ 到 04-07 止 ⇒ 约 7 天"
        else:
            note = ""
        plan.append((y, m, n))
        slack = n - NEED_MONTH
        print("  %04d-%02d %8d %10s %12s %s"
              % (y, m, n, "✅" if n >= NEED_MONTH else "⛔",
                 ("%+d 日" % slack) if slack >= 0 else ("⛔ 差 %d" % -slack), note))
        cur = dt.date(y + (1 if m == 12 else 0), 1 if m == 12 else m + 1, 1)

    total_avail = sum(n for _y, _m, n in plan)
    print()
    print("  ⭐ **赛程可用交易日合计 ≈ %d 日**（⚠ 门槛 60）" % total_avail)
    print("  ⭐ **可缺席总数 = %d − %d = %d 日**" % (total_avail, NEED_TOTAL,
                                                 total_avail - NEED_TOTAL))
    worst = min(n for _y, _m, n in plan)
    print("  ⚠ **最小月** = %d 日（⚠ 该月几乎无余量 ⇒ ⭐ 是最紧的约束）" % worst)

    print()
    print("  ── ⭐⭐⭐ 结论（⚠ 照实）──")
    slack_tot = total_avail - NEED_TOTAL
    print("     ⭐ **全赛程可缺席 %d 日**（= %.1f 周）" % (slack_tot, slack_tot / 5.0))
    print("     ⚠ **但逐月门槛更紧**：⭐ **任一月缺席 > (该月中位 − 10) 日 ⇒ 该月不达标** ✓")
    print("     ⭐ **今天（2026-10-08）的影响**：⭐ **10 月中位 %d − 5 = %d 日可用"
          % (med.get(10, 20), max(0, med.get(10, 20) - 5)))
    oct_slack = med.get(10, 20) - 5 - NEED_MONTH
    print("        ⇒ ⭐ **10 月可再缺席 %d 日**（⚠ 含今天）" % oct_slack)
    if oct_slack <= 0:
        print("        ⛔⛔ **10 月已无余量 ⇒ 今天必须交易**")
    elif oct_slack <= 3:
        print("        ⚠ **10 月余量仅 %d 日 ⇒ 尽快恢复**" % oct_slack)
    else:
        print("        ⭐ **10 月仍有 %d 日余量 ⇒ 不恐慌**" % oct_slack)
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 用**历史同月中位数**估 2027 年（⚠ 假期安排可能变）")
    print("     ② ⚠ 10 月按「扣 5 日」估（⚠ 国庆 10-01~10-07）")
    print("     ③ ⚠ **「有效交易日」的官方定义我拿不到**（⚠ 只知是「交易日」）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
