import sqlite3, sys; sys.stdout.reconfigure(encoding='utf-8')
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
# stocks 表结构
try:
    cols=[r[1] for r in c.execute("PRAGMA table_info(stocks)").fetchall()]
    print("stocks cols:", cols)
except Exception as e: print("stocks ERR", e)
# list_date / delist_date 覆盖
try:
    r = c.execute("SELECT COUNT(*), SUM(list_date IS NOT NULL), SUM(delist_date IS NOT NULL AND delist_date IS NOT NULL) FROM stocks").fetchone()
    print(f"stocks 总 {r[0]} 只, 有list_date {r[1]}, 有delist_date {r[2]}")
except Exception as e: print("ERR", str(e)[:80])
# delist 按年分布
for col in ["delist_date","list_date"]:
    try:
        print(f"\n{col} 按年:")
        for r in c.execute(f"SELECT substr(CAST({col} AS TEXT),1,4) y, COUNT(*) FROM stocks WHERE {col} IS NOT NULL GROUP BY y ORDER BY y"):
            print(f"  {r[0]}: {r[1]}只")
    except Exception as e: print(f"{col} ERR {str(e)[:60]}")
# 2018 时点 universe: list_date <= 2018-01 且 (delist 为空 或 >= 2018)
try:
    r = c.execute("SELECT COUNT(*) FROM stocks WHERE list_date <= '2018-01-01' AND (delist_date IS NULL OR delist_date >= '2018-01-01')").fetchone()
    print(f"\n2018-01 时点应存在股票数: {r[0]}  (对比 临时表 2018年 3724只)")
except Exception as e: print("univ ERR", str(e)[:80])
c.close()
