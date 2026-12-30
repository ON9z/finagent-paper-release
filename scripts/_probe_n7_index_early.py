"""N7 探针：index_daily 里 1991-2004 那 768 行 high==low==close 是源特性还是缺陷？

只读。判据：若某一 code 在某年**全部**行的 high==low==close ⇒ 源头就只给了收盘价
（如**指数发布前回填的历史**），属**源特性**；若只有**部分** ⇒ 更像单行污染。
"""
import sqlite3

DB = "file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
c = sqlite3.connect(DB, uri=True)

print("=== 000300 按年：总行数 vs 退化行数 ===")
q1 = (
    "SELECT substr(date,1,4) AS y, COUNT(*) AS tot, "
    "SUM(CASE WHEN high=low AND low=close THEN 1 ELSE 0 END) AS bad "
    "FROM index_daily WHERE code=? GROUP BY 1 ORDER BY 1"
)
for y, tot, bad in c.execute(q1, ("000300",)):
    mark = "  ← **全中**" if tot == bad else ("" if not bad else "  ← 部分")
    print(f"   {y}  总 {tot:4d}  退化 {bad:4d}{mark}")

print()
print("=== 沪深300 发布日(2005-04-08)前后逐行 ===")
q2 = ("SELECT date,open,high,low,close FROM index_daily WHERE code=? "
      "AND date>=? AND date<=? ORDER BY date")
for r in c.execute(q2, ("000300", "2005-04-01", "2005-04-15")):
    print("   ", r)

print()
print("=== 399001 早期（1991-1995）===")
q3 = (
    "SELECT substr(date,1,4) AS y, COUNT(*) AS tot, "
    "SUM(CASE WHEN high=low AND low=close THEN 1 ELSE 0 END) AS bad "
    "FROM index_daily WHERE code=? AND date<? GROUP BY 1 ORDER BY 1"
)
for y, tot, bad in c.execute(q3, ("399001", "1996-01-01")):
    mark = "  ← **全中**" if tot == bad else ("" if not bad else "  ← 部分")
    print(f"   {y}  总 {tot:4d}  退化 {bad:4d}{mark}")

print()
print("=== 全库：每个 code 的「退化占比」分布（只列占比>0 的）===")
q4 = (
    "SELECT code, COUNT(*) tot, "
    "SUM(CASE WHEN high=low AND low=close THEN 1 ELSE 0 END) bad "
    "FROM index_daily GROUP BY code HAVING bad>0 ORDER BY bad DESC LIMIT 12"
)
for code, tot, bad in c.execute(q4):
    print(f"   {code:<10} {bad:5d}/{tot:<6d} = {100*bad/tot:5.2f}%")
