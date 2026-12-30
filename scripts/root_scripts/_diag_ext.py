import sqlite3, sys; sys.stdout.reconfigure(encoding='utf-8')
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
def t(t):
    try:
        r = c.execute(f"SELECT COUNT(*), MIN(date), MAX(date), COUNT(DISTINCT code) FROM {t}").fetchone()
        print(f"{t}: {r[0]} 行, {r[3]} 只, {r[1]} ~ {r[2]}")
    except Exception as e:
        print(f"{t}: 不存在或空 ({str(e)[:50]})")
for x in ["stock_daily_qfq", "stock_daily_qfq_2018_tmp", "stock_daily_qfq_2018_adj"]:
    t(x)
print("\nstock_daily_qfq 按年覆盖:")
for r in c.execute("""SELECT substr(date,1,4) yr, COUNT(*), COUNT(DISTINCT code),
    SUM(CASE WHEN total_mv IS NOT NULL THEN 1 ELSE 0 END) tm
    FROM stock_daily_qfq GROUP BY yr ORDER BY yr"""):
    print(f"  {r[0]}: {r[1]:>8}行 {r[2]:>5}只  total_mv覆盖 {r[3]/r[1]*100 if r[1] else 0:.0f}%")
c.close()
