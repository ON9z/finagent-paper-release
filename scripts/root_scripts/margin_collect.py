"""融资融券余额每日落库 — 15:30 收盘后采集。

积累融资余额历史，为情绪因子提供时间序列。
"""
import sys; sys.path.insert(0, ".")
from src.data.margin_fetcher import MarginFetcher
from datetime import datetime

print(f"=== 融资融券采集 {datetime.now().strftime('%H:%M:%S')} ===")
mf = MarginFetcher()
n = mf.store_to_db(days=30)
change = mf.get_margin_change(5)
print(f"存储: {n} 行, 5日变化: {change:+.3f}%")
