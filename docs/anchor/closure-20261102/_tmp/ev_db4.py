from __future__ import annotations
import sqlite3
con = sqlite3.connect("file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
con.execute("PRAGMA query_only=1")
cur=con.cursor()
def q(l,s):
    try: print(l, cur.execute(s).fetchall())
    except sqlite3.Error as e: print(l,"ERR",e)
q("53 sim_positions", "SELECT COUNT(*) FROM sim_positions")
q("53 sim_trades", "SELECT COUNT(*), COUNT(DISTINCT symbol) FROM sim_trades")
q("A26 llm_call_log accounts", "SELECT account, COUNT(*) FROM llm_call_log GROUP BY account")
q("A26 llm_calls accounts", "SELECT account, COUNT(*) FROM llm_calls GROUP BY account")
q("A26 main_paper rows", "SELECT COUNT(*) FROM llm_calls WHERE account LIKE '%main_paper%' OR account LIKE '%猎豹%'")
con.close()
