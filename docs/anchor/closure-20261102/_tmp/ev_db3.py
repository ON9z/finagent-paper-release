from __future__ import annotations
import sqlite3
con = sqlite3.connect("file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
con.execute("PRAGMA query_only=1")
cur = con.cursor()
def q(label, sql):
    try: print(f"{label}\t{cur.execute(sql).fetchall()}")
    except sqlite3.Error as e: print(f"{label}\tERROR {e}")
q("1 fp 1009_1016", "SELECT date, COUNT(*) FROM observation_factor_pnl WHERE date BETWEEN '2026-10-09' AND '2026-10-16' GROUP BY date ORDER BY date")
for t in ("observation_daban_opportunity","observation_sentiment","observation_plate_boom","observation_overseas_macro"):
    q(f"16 {t} max", f"SELECT MAX(date), COUNT(*) FROM {t}")
    q(f"16 {t} 1008", f"SELECT COUNT(*) FROM {t} WHERE date='2026-10-08'")
q("16 stock_daily 1008", "SELECT COUNT(*) FROM stock_daily WHERE date='2026-10-08'")
q("A131 null by origin", "SELECT origin, COUNT(*) FROM llm_calls WHERE task IS NULL GROUP BY origin")
q("A131 max ts", "SELECT MAX(ts), MIN(ts) FROM llm_calls WHERE origin='production'")
q("A131 prod recent", "SELECT COUNT(*) FROM llm_calls WHERE origin='production' AND ts >= '2026-10-01'")
con.close()
