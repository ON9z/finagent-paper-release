# -*- coding: utf-8 -*-
"""只读 SQL 证据批（file:/D:/... 三斜杠 + uri=True + query_only=1）。"""
from __future__ import annotations
import sqlite3
con = sqlite3.connect("file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
con.execute("PRAGMA query_only=1")
cur = con.cursor()
def q(label, sql):
    try:
        rows = cur.execute(sql).fetchall()
    except sqlite3.Error as e:
        print(f"{label}\tERROR {type(e).__name__}: {e}")
        return None
    print(f"{label}\t{rows}")
    return rows

cols = lambda t: [r[1] for r in cur.execute(f"PRAGMA table_info({t})")]
print("A131 cols", cols("llm_call_log"))
q("A131 prod_null", "SELECT COUNT(*) FROM llm_call_log WHERE origin='production' AND task IS NULL")
q("A131 prod_all", "SELECT COUNT(*) FROM llm_call_log WHERE origin='production'")
q("A131 total", "SELECT COUNT(*) FROM llm_call_log")
q("A131 llm_calls cols", "SELECT COUNT(*) FROM llm_calls")
print("llm_calls cols", cols("llm_calls"))
q("W9 analyzed", "SELECT COUNT(*) FROM news_articles WHERE is_analyzed=1 AND date(publish_time) >= '2026-09-11'")
q("W59 fills", "SELECT COUNT(*) FROM exec_fills")
q("W59 orders", "SELECT COUNT(*) FROM exec_orders")
q("52 pending", "SELECT status, COUNT(*) FROM pending_orders GROUP BY status")
q("106 monthly920", "SELECT COUNT(*) FROM daily_basic_monthly WHERE ts_code LIKE '920%'")
q("106 pos92", "SELECT COUNT(*) FROM exec_positions WHERE symbol LIKE '92%'")
q("106 posall", "SELECT COUNT(*) FROM exec_positions")
q("1 fp_dates", "SELECT date, COUNT(*) FROM factor_pnl GROUP BY date ORDER BY date DESC LIMIT 8")
q("1 fp_1012", "SELECT COUNT(*) FROM factor_pnl WHERE date IN ('2026-10-12','2026-10-13')")
q("1 fp_all", "SELECT COUNT(DISTINCT date), COUNT(*) FROM factor_pnl")
q("16 moneyflow", "SELECT MAX(date), COUNT(*) FROM money_flow WHERE date='2026-10-08'")
q("16 plateboom", "SELECT MAX(date), COUNT(*) FROM plate_boom WHERE date='2026-10-08'")
q("16 dragon", "SELECT COUNT(*) FROM dragon_tiger WHERE date='2026-10-08'")
q("16 margin", "SELECT COUNT(*) FROM margin_trading WHERE date='2026-10-08'")
q("16 block", "SELECT COUNT(*) FROM block_trades WHERE date='2026-10-08'")
q("A135 mb", "SELECT MIN(date), MAX(date), COUNT(*) FROM minute_bars") if "minute_bars" in [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")] else print("A135 mb\tno table")
q("W29 qfq", "SELECT date, COUNT(*) FROM stock_daily_qfq GROUP BY date ORDER BY date DESC LIMIT 5")
con.close()
