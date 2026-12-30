"""最终验证：日期格式统一 + 数据完整性。"""
import sqlite3

conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

# 1. 无连字符日期检查
bad = conn.execute(
    "SELECT COUNT(*) FROM stock_daily WHERE date NOT LIKE '%-%'"
).fetchone()[0]
print(f"无连字符日期残留: {bad} {'✅ 全部统一' if bad == 0 else '❌ 仍有残留'}")

# 2. 日期分布
dates = conn.execute(
    "SELECT date, COUNT(DISTINCT code) FROM stock_daily WHERE close>0 "
    "GROUP BY date ORDER BY date DESC LIMIT 12"
).fetchall()
print(f"\n日期分布(最近12天):")
for d, cnt in dates:
    print(f"  {d}: {cnt} 只")

# 3. 覆盖统计
total_stocks = conn.execute(
    "SELECT COUNT(DISTINCT code) FROM stock_daily WHERE close>0").fetchone()[0]
# 真正应该统计的股票数(排除ETF/B股)
real_stocks = conn.execute(
    "SELECT COUNT(*) FROM stocks WHERE code NOT LIKE '5%' AND code NOT LIKE '9%' AND code NOT LIKE '1%'"
).fetchone()[0]
print(f"\n股票覆盖: {total_stocks} 只有数据 / {real_stocks} 只真正股票")

# 4. 完整性检查——最近日期是否有缺
latest = conn.execute(
    "SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()[0]
print(f"最新日期: {latest}")

# 5. 今日(8/13)是否有数据
today = "2026-08-13"
today_cnt = conn.execute(
    "SELECT COUNT(*) FROM stock_daily WHERE date=?", (today,)
).fetchone()[0]
print(f"今日 {today}: {today_cnt} 行 {'✅ 已有' if today_cnt > 0 else '⏳ 未开盘/未拉取'}")

conn.close()
print("\n=== 验证完成 ===")
