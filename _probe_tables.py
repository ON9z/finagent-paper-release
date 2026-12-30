# -*- coding: utf-8 -*-
"""确认领先题材回测所需底层表: 复权收益 / 市值 / 行业。只读。"""
import sqlite3, sys
sys.stdout.reconfigure(encoding="utf-8")
db = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
conn = sqlite3.connect(db)
conn.row_factory = sqlite3.Row

def q(sql, args=()):
    return [dict(r) for r in conn.execute(sql, args).fetchall()]

print("=== 全部表名(找 qfq/复权/市值/行业) ===")
for r in q("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
    n = r["name"]
    if any(k in n.lower() for k in ("qfq", "adj", "price", "cap", "mv", "industry", "stock_daily", "stock_info", "stock_basic", "daily")):
        print("  ", n)

print("\n=== stock_daily schema(看市值/行业/复权字段) ===")
for r in q("PRAGMA table_info(stock_daily)"):
    print(f"  {r['name']} {r['type']}")

print("\n=== 候选: 找含 total_mv / float_mv / industry / close 的表 ===")
for r in q("SELECT name FROM sqlite_master WHERE type='table'"):
    n = r["name"]
    cols = [c["name"] for c in q(f"PRAGMA table_info({n})")]
    hits = [c for c in cols if c in ("total_mv", "float_mv", "industry", "close", "adj_factor", "pre_close")]
    if hits:
        print(f"  {n}: {hits}")
