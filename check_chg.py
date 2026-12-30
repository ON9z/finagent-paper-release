import sqlite3
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
print("08-13 change_pct 分布:")
for r in c.execute("SELECT MIN(change_pct), MAX(change_pct), AVG(change_pct) FROM stock_daily WHERE date='2026-08-13' AND change_pct IS NOT NULL").fetchall():
    print(" ", r)
print("涨幅>9%的股票数:", c.execute("SELECT COUNT(*) FROM stock_daily WHERE date='2026-08-13' AND change_pct>9").fetchone()[0])
print("涨幅>0.09的股票数:", c.execute("SELECT COUNT(*) FROM stock_daily WHERE date='2026-08-13' AND change_pct>0.09").fetchone()[0])
c.close()
