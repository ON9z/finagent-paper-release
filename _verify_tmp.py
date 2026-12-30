import sqlite3, sys; sys.stdout.reconfigure(encoding='utf-8')
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
# 1. adj 表
try:
    r = c.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM stock_daily_qfq_2018_adj").fetchone()
    print(f"adj表: {r[0]} 行 {r[1]}~{r[2]}")
except Exception as e:
    print(f"adj表 ERR {str(e)[:80]}")
# 2. 临时表按年覆盖 + 估值
print("\n临时表按年覆盖:")
for r in c.execute("""SELECT substr(date,1,4) yr, COUNT(*), COUNT(DISTINCT code),
    SUM(CASE WHEN total_mv IS NOT NULL THEN 1 ELSE 0 END) tm,
    SUM(CASE WHEN pe_ttm IS NOT NULL THEN 1 ELSE 0 END) pe,
    SUM(CASE WHEN close>0 THEN 1 ELSE 0 END) c_ok
    FROM stock_daily_qfq_2018_tmp GROUP BY yr ORDER BY yr"""):
    print(f"  {r[0]}: {r[1]:>8}行 {r[2]:>5}只  total_mv {r[3]/r[1]*100 if r[1] else 0:3.0f}%  pe {r[4]/r[1]*100 if r[1] else 0:3.0f}%  close>0 {r[5]/r[1]*100 if r[1] else 0:3.0f}%")
# 3. 价格一致性: 临时表 vs 主表 重叠段
print("\n价格一致性(临时表 vs 主表, 同日同股):")
for code in ["600519","000858","300750","601318","600036"]:
    rows = c.execute("""SELECT a.date, a.close tc, b.close mc, a.pre_close tp, b.pre_close mp
        FROM stock_daily_qfq_2018_tmp a JOIN stock_daily_qfq b ON a.code=b.code AND a.date=b.date
        WHERE a.code=? AND a.date IN ('2022-08-01','2023-06-01','2024-03-01','2025-01-02')
        ORDER BY a.date""", (code,)).fetchall()
    for d, tc, mc, tp, mp in rows:
        diff = (tc-mc)/mc*100 if mc else float('nan')
        pdiff = (tp-mp)/mp*100 if mp else float('nan')
        print(f"  {code} {d}: tmp={tc:.3f} main={mc:.3f} diff={diff:+.3f}% | pre tmp={tp} main={mp} pdiff={pdiff:+.3f}%")
c.close()
