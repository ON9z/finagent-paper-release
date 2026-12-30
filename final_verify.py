import sys; sys.path.insert(0, ".")
from src.data.margin_fetcher import get_margin_fetcher
from src.data.northbound_deal import fetch_northbound_deal

mf = get_margin_fetcher()
c = mf.get_margin_change(5)
print(f"融资余额5日变化: {c:+.3f}%")

r = fetch_northbound_deal(1)
names = [x["lead_stock_name"] for x in r[:3]]
print(f"北向活跃股: {names}")

print("\n=== 接入验证完成 ===")
