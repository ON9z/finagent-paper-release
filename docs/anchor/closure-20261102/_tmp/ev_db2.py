# -*- coding: utf-8 -*-
from __future__ import annotations
import sqlite3
con = sqlite3.connect("file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
con.execute("PRAGMA query_only=1")
cur = con.cursor()
def q(label, sql):
    try:
        rows = cur.execute(sql).fetchall(); print(f"{label}\t{rows}"); return rows
    except sqlite3.Error as e:
        print(f"{label}\tERROR {type(e).__name__}: {e}")
cols = lambda t: [r[1] for r in cur.execute(f"PRAGMA table_info({t})")]
print("fp cols", cols("observation_factor_pnl"))
q("1 fp by date", "SELECT date, COUNT(*) FROM observation_factor_pnl GROUP BY date ORDER BY date DESC LIMIT 10")
q("1 fp total", "SELECT COUNT(DISTINCT date), COUNT(*) FROM observation_factor_pnl")
print("mf cols", cols("money_flow_daily"))
q("16 mf 1008", "SELECT COUNT(*) FROM money_flow_daily WHERE date='2026-10-08'")
q("16 mf max", "SELECT MAX(date), COUNT(*) FROM money_flow_daily WHERE date=(SELECT MAX(date) FROM money_flow_daily)")
print("pb cols", cols("observation_plate_boom"))
q("16 pb 1008", "SELECT COUNT(*) FROM observation_plate_boom WHERE date='2026-10-08'")
q("16 pb max", "SELECT MAX(date) FROM observation_plate_boom")
print("llm_calls cols", cols("llm_calls"))
q("A131 prod_null", "SELECT COUNT(*) FROM llm_calls WHERE origin='production' AND task IS NULL")
q("A131 prod_all", "SELECT COUNT(*) FROM llm_calls WHERE origin='production'")
q("A131 by origin", "SELECT origin, COUNT(*) FROM llm_calls GROUP BY origin")
con.close()
