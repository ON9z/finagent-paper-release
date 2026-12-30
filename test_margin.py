import sys; sys.path.insert(0, ".")
from src.data.margin_fetcher import MarginFetcher

mf = MarginFetcher()
rows = mf.fetch_recent(5)
print(f"融资融券最近 {len(rows)} 天:")
for r in rows:
    print(f"  {r['date']}: 融资余额 {r['margin_balance']/1e12:.2f}万亿 融资买入 {r['margin_buy']/1e8:.0f}亿 差值 {r['net_change']/1e8:.0f}亿")

change = mf.get_margin_change(5)
print(f"\n5日融资余额变化: {change:+.3f}%")

# 存储到 DB
n = mf.store_to_db(30)
print(f"存储: {n} 行")
