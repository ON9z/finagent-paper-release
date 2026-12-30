"""龙虎榜每日采集 — 15:30 收盘后运行，抓当天龙虎榜落库。

数据源: Eastmoney datacenter JSON 接口（绕过 akshare 超时）。
落库: dragon_tiger 表（幂等：先清空当天再插入）。
"""
import sys
sys.path.insert(0, ".")
from datetime import date, datetime
from src.data.market.dragon_tiger import fetch_dragon_tiger_direct, fetch_dragon_tiger_seats

print(f"=== 龙虎榜采集 {datetime.now().strftime('%H:%M:%S')} ===")
today = date.today().strftime("%Y-%m-%d")
n = fetch_dragon_tiger_direct(today)
print(f"龙虎榜列表采集完成: {n} 条")
m = fetch_dragon_tiger_seats(today)
print(f"龙虎榜席位明细采集完成: {m} 条")
