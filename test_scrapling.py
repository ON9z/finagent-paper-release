import sys
sys.path.insert(0, ".")

print("=== Scrapling 基础 Fetcher 测试 ===")
from scrapling import Fetcher

# 1. 财联社电报 API（之前 httpx 返回 0）
print("\n[1] 财联社电报 API")
try:
    page = Fetcher.get(
        "https://www.cls.cn/api/telegraph/list?category=all&rn=10&last_time=",
        headers={"Referer": "https://www.cls.cn/telegram"},
    )
    print(f"  status={page.status}")
    body = str(page.body)[:300]
    print(f"  body前300字: {body}")
except Exception as e:
    print(f"  ERR: {type(e).__name__}: {e}")

# 2. Eastmoney 龙虎榜（akshare 超时的数据）
print("\n[2] Eastmoney 龙虎榜网页")
try:
    page = Fetcher.get("https://data.eastmoney.com/stock/tradedetail.html")
    print(f"  status={page.status}, 长度={len(str(page.body))}")
except Exception as e:
    print(f"  ERR: {type(e).__name__}: {e}")

# 3. Eastmoney 龙虎榜 JSON API（直接数据接口）
print("\n[3] Eastmoney 龙虎榜 JSON 接口")
try:
    url = ("https://datacenter-web.eastmoney.com/api/data/v1/get"
           "?reportName=RPT_DAILYBILLBOARD_DETAILSNEW&columns=ALL"
           "&filter=(TRADE_DATE='2026-08-12')&pageSize=5&sortColumns=BILLBOARD_NET_AMT&sortTypes=-1")
    page = Fetcher.get(url)
    print(f"  status={page.status}")
    body = str(page.body)[:400]
    print(f"  body前400字: {body}")
except Exception as e:
    print(f"  ERR: {type(e).__name__}: {e}")

print("\n完成")
