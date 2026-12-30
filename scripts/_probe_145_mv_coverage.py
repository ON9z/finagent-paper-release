# -*- coding: utf-8 -*-
"""#145 探针: stock_daily_qfq 每日 total_mv 覆盖率 —— 定位估值缺口范围。只读。"""
from __future__ import annotations
import sqlite3, sys
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=120)
    rows = c.execute(
        "SELECT date, COUNT(*) tot, COUNT(total_mv) hasmv FROM stock_daily_qfq "
        "WHERE date >= '2026-07-01' GROUP BY date ORDER BY date").fetchall()
    bad = [r for r in rows if r[2] < r[1] * 0.5]
    print("=== 近 30 日 total_mv 覆盖率 ===")
    for d, tot, has in rows[-30:]:
        pct = 100.0 * has / max(tot, 1)
        mark = "" if pct >= 50 else "   <== 缺口"
        print(f"  {d}  总={tot:>5}  有估值={has:>5}  {pct:>5.1f}%{mark}")
    print()
    print(f"⇒ 覆盖率<50% 的日期数 = {len(bad)}")
    for r in bad:
        print(f"    {r[0]}  {r[2]}/{r[1]}")
    # 全期统计
    nb = c.execute("SELECT COUNT(DISTINCT date) FROM stock_daily_qfq WHERE total_mv IS NOT NULL").fetchone()[0]
    nd = c.execute("SELECT COUNT(DISTINCT date) FROM stock_daily_qfq").fetchone()[0]
    print(f"\n有 total_mv 的日期数 = {nb} / 总日期数 {nd}")
    c.close()


if __name__ == "__main__":
    main()
