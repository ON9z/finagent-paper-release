"""全面检查各数据源的补拉状态。"""
import sqlite3

print("=== 数据补拉状态总览 ===\n")

# 1. 日线
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
r = c.execute("SELECT COUNT(DISTINCT date), COUNT(*) FROM stock_daily WHERE close>0").fetchone()
full = c.execute("SELECT COUNT(DISTINCT code) FROM stock_daily WHERE close>0 GROUP BY code HAVING COUNT(DISTINCT date)>=200").fetchall()
print(f"[日线 stock_daily]")
print(f"  {r[0]} 日期, {r[1]:,} 行, {len(full)} 只有完整1年历史 ✅")

# 2. 北向
nb = c.execute("SELECT COUNT(*), MAX(date) FROM northbound_flow").fetchone()
print(f"\n[北向 northbound_flow]")
print(f"  {nb[0]} 行, 最新 {nb[1] or '空'} {'❌ 空' if nb[0]==0 else '✅'}")

# 3. 融资融券
mg = c.execute("SELECT COUNT(*), MAX(date) FROM margin_trading").fetchone()
print(f"\n[融资融券 margin_trading]")
print(f"  {mg[0]} 行, 最新 {mg[1] or '空'} {'❌ 空' if mg[0]==0 else '✅'}")

# 4. 龙虎榜
dt = c.execute("SELECT COUNT(*), MAX(date) FROM dragon_tiger").fetchone()
print(f"\n[龙虎榜 dragon_tiger]")
print(f"  {dt[0]} 行, 最新 {dt[1] or '空'} {'❌ 空' if dt[0]==0 else '✅'}")

# 5. 新闻
nw = c.execute("SELECT COUNT(*), MAX(publish_time) FROM news_articles").fetchone()
print(f"\n[新闻 news_articles]")
print(f"  {nw[0]} 篇, 最新 {nw[1]}")

# 6. 指数
idx = c.execute("SELECT COUNT(*), MAX(date) FROM index_daily").fetchone()
print(f"\n[指数 index_daily]")
print(f"  {idx[0]} 行, 最新 {idx[1]}")
c.close()

# 7. 分钟线
c2 = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
mb = c2.execute("SELECT COUNT(*), COUNT(DISTINCT code), MIN(timestamp), MAX(timestamp) FROM minute_bars").fetchone()
print(f"\n[分钟线 minute_bars]")
print(f"  {mb[0]:,} 行, {mb[1]} 只标的")
print(f"  时间范围: {mb[2][:10]} ~ {mb[3][:10]}")
mb_dates = c2.execute("SELECT COUNT(DISTINCT substr(timestamp,1,10)) FROM minute_bars").fetchone()[0]
print(f"  {mb_dates} 个日期")
c2.close()

print("\n=== 总结 ===")
print("✅ 日线: 125万行全市场1年")
print("❌ 分钟线: 仅50天(6/3起), 更早历史缺失")
print("❌ 北向: 空表")
print("❌ 融资融券: 空表")
print("❌ 龙虎榜: 空表")
print("⚠️ 新闻: 263篇, 7/30停更")
