# -*- coding: utf-8 -*-
"""只读 SQL 探针（file:/D:/... 三斜杠 + uri=True + query_only=1）。⛔ 不写库。"""
from __future__ import annotations

import sqlite3

DB = "file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
con = sqlite3.connect(DB, uri=True)
con.execute("PRAGMA query_only=1")
cur = con.cursor()


def q(label, sql):
    try:
        rows = cur.execute(sql).fetchall()
    except sqlite3.Error as e:
        print(f"[{label}] ERROR {type(e).__name__}: {e}")
        return
    print(f"[{label}] {rows[:6]}{' ...' if len(rows) > 6 else ''}")


def tables():
    return [r[0] for r in cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]


print("== tables containing keyword ==")
T = tables()
for kw in ("factor_pnl", "pending_orders", "llm_call", "news_articles",
           "exec_fills", "exec_orders", "exec_positions", "daily_basic_monthly",
           "stock_daily_qfq", "concept_board"):
    print(f"  {kw}: {[t for t in T if kw in t]}")

print("\n== 1 · factor_pnl 2026-10-12 / 10-13 ==")
fs = [t for t in T if t == "factor_pnl"]
if fs:
    q("1 factor_pnl cols", "SELECT * FROM factor_pnl LIMIT 0")
    cols = [r[1] for r in cur.execute("PRAGMA table_info(factor_pnl)")]
    print("  cols:", cols)
    dcol = "date" if "date" in cols else ("trade_date" if "trade_date" in cols else cols[0])
    q("1 by date", f"SELECT {dcol}, COUNT(*) FROM factor_pnl WHERE {dcol} IN ('2026-10-12','2026-10-13') GROUP BY {dcol}")

print("\n== 52 · pending_orders ==")
if "pending_orders" in T:
    q("52 by status", "SELECT status, COUNT(*) FROM pending_orders GROUP BY status")
    q("52 min/max created", "SELECT MIN(created_at), MAX(created_at) FROM pending_orders")

print("\n== A131 · llm_calls ==")
if "llm_calls" in T:
    q("A131", "SELECT COUNT(*) FROM llm_calls WHERE origin='production' AND task IS NULL")
    q("A131 total", "SELECT COUNT(*) FROM llm_calls")

print("\n== W9 · news_articles ==")
if "news_articles" in T:
    q("W9", "SELECT COUNT(*) FROM news_articles WHERE is_analyzed=1 AND date(publish_time) >= '2026-09-11'")

print("\n== W59 · exec_fills ==")
if "exec_fills" in T:
    q("W59 total", "SELECT COUNT(*) FROM exec_fills")
    q("W59 slippage", "SELECT COUNT(*) FROM exec_fills WHERE slippage_bps IS NOT NULL")
if "exec_orders" in T:
    q("W59 orders", "SELECT COUNT(*) FROM exec_orders")

print("\n== 106 · daily_basic_monthly / exec_positions ==")
if "daily_basic_monthly" in T:
    q("106 monthly 920", "SELECT COUNT(*) FROM daily_basic_monthly WHERE ts_code LIKE '920%'")
if "exec_positions" in T:
    q("106 positions 92", "SELECT COUNT(*) FROM exec_positions WHERE symbol LIKE '92%'")
    q("106 positions all", "SELECT COUNT(*) FROM exec_positions")

print("\n== 24 · cost rerun json（文件面，这里只确认表/列存在） ==")
for t in ("cost_rerun_results", "capacity_min_amount"):
    print(f"  {t}: {'存在' if t in T else '不存在'}")

print("\n== 16 · 10-08 / 10-15 逐表 cadence 相关表 ==")
for t in T:
    if t in ("money_flow", "dragon_tiger", "margin_trading", "block_trades", "plate_boom"):
        q(f"16 {t}", f"SELECT MIN(date), MAX(date), COUNT(*) FROM {t}")

con.close()
