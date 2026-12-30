import sys, time
sys.path.insert(0, ".")
from datetime import date, timedelta
from src.data.market.dragon_tiger import fetch_dragon_tiger_direct, fetch_dragon_tiger_seats
from src.utils.calendar import get_calendar

cal = get_calendar()
trading_dates = cal._trading_dates  # 已排序的交易日列表

# 最近 30 个交易日（截至今天）
today = date.today()
recent = [d for d in trading_dates if d <= today][-30:]

print(f"补拉最近 {len(recent)} 个交易日的龙虎榜...")
total = 0
total_seat = 0
for d in recent:
    ds = d.strftime("%Y-%m-%d")
    n = fetch_dragon_tiger_direct(ds)
    total += n
    m = fetch_dragon_tiger_seats(ds)
    total_seat += m
    print(f"  {ds}: 列表 {n} 条, 席位 {m} 条")
    time.sleep(0.5)  # 限速

print(f"\n累计补拉 {total} 条龙虎榜 + {total_seat} 条席位明细")
