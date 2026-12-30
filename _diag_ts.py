import sys; sys.stdout.reconfigure(encoding='utf-8')
def _token():
    for line in open(".env", encoding="utf-8"):
        if line.startswith("TUSHARE_TOKEN"):
            return line.split("=",1)[1].strip().strip('"').strip("'")
import tushare as ts
ts.set_token(_token()); pro = ts.pro_api()
# 测试三个接口访问
for name, fn, kw in [
    ("daily", pro.daily, {"trade_date":"20200102"}),
    ("daily_basic", pro.daily_basic, {"trade_date":"20200102"}),
    ("adj_factor", pro.adj_factor, {"trade_date":"20200102"}),
    ("trade_cal", pro.trade_cal, {"exchange":"SSE","start_date":"20180101","end_date":"20180110","is_open":"1"}),
]:
    try:
        df = fn(**kw)
        print(f"{name:12} OK  {len(df)} 行  cols={list(df.columns)[:8]}")
    except Exception as e:
        print(f"{name:12} FAIL {str(e)[:90]}")
