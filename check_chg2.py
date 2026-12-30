import sqlite3
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

print("=== stock_daily 字段 ===")
cols = [r[1] for r in c.execute("PRAGMA table_info(stock_daily)").fetchall()]
print(cols)

print("\n=== 600519 茅台 08-13 样例 ===")
for r in c.execute("SELECT * FROM stock_daily WHERE code='600519' AND date='2026-08-13'").fetchall():
    print(r)

print("\n=== change_pct 非0 的行数（全表）===")
print(c.execute("SELECT COUNT(*) FROM stock_daily WHERE change_pct IS NOT NULL AND change_pct != 0").fetchone()[0])

print("\n=== pre_close 非0 的行数 ===")
print(c.execute("SELECT COUNT(*) FROM stock_daily WHERE pre_close IS NOT NULL AND pre_close > 0").fetchone()[0])

c.close()
