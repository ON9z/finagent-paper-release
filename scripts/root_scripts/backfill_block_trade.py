import sys, time
sys.path.insert(0, ".")
from datetime import date
from src.data.market.block_trade import fetch_block_trades_direct
from src.utils.calendar import get_calendar

cal = get_calendar()
today = date.today()
recent = [d for d in cal._trading_dates if d <= today][-30:]

print(f"补拉最近 {len(recent)} 个交易日的大宗交易...")
total = 0
for d in recent:
    ds = d.strftime("%Y-%m-%d")
    n = fetch_block_trades_direct(ds)
    total += n
    print(f"  {ds}: {n} 条")
    time.sleep(0.5)

print(f"\n累计补拉 {total} 条大宗交易数据")
