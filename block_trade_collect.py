"""大宗交易每日采集 — 15:30 收盘后运行，抓当天大宗交易落库。

数据源: Eastmoney datacenter JSON 接口（普通 HTTP）。
落库: block_trades 独立表（幂等：先清空当天再插入）。
"""
import sys
sys.path.insert(0, ".")
from datetime import date, datetime
from src.data.market.block_trade import fetch_block_trades_direct

print(f"=== 大宗交易采集 {datetime.now().strftime('%H:%M:%S')} ===")
today = date.today().strftime("%Y-%m-%d")
n = fetch_block_trades_direct(today)
print(f"大宗交易采集完成: {n} 条")
