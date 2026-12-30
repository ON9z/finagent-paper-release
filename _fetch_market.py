import sys
sys.path.insert(0, '.')
from datetime import date
from src.data.pipeline import DailyPipeline

print(f"=== 全市场日线采集 {date.today()} ===", flush=True)
try:
    with DailyPipeline() as pl:
        result = pl.fetch_market_data(date.today())
        print(f"结果: indices={result.get('indices',0)}, stocks_new={result.get('stocks_daily', result.get('stocks_master',0))}", flush=True)
except Exception as e:
    print(f"采集失败: {e}", flush=True)
