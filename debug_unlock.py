"""调试限售解禁数据的 FREE_DATE 范围。"""
import urllib.request, json

H = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.eastmoney.com"}

# 不指定排序，看默认返回什么
url = ("https://datacenter-web.eastmoney.com/api/data/v1/get"
       "?reportName=RPT_LIFT_STAGE&columns=ALL&pageNumber=1&pageSize=10")
try:
    raw = urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=10).read().decode("utf-8")
    d = json.loads(raw)
    data = (d.get("result") or {}).get("data") or []
    print(f"默认返回 {len(data)} 行:")
    for r in data:
        print(f"  {r.get('SECURITY_CODE')} {r.get('SECURITY_NAME_ABBR')} 解禁日={r.get('FREE_DATE')} 市值={r.get('LIFT_MARKET_CAP')}")
except Exception as e:
    print(f"❌ {e}")

# 用 filter 查未来解禁
print("\n=== filter 未来解禁 ===")
import datetime
today = datetime.date.today().strftime("%Y-%m-%d")
url2 = ("https://datacenter-web.eastmoney.com/api/data/v1/get"
        "?reportName=RPT_LIFT_STAGE&columns=ALL&pageNumber=1&pageSize=10"
        f"&filter=(FREE_DATE>='{today}')"
        "&sortColumns=FREE_DATE&sortTypes=1")
try:
    raw = urllib.request.urlopen(urllib.request.Request(url2, headers=H), timeout=10).read().decode("utf-8")
    d = json.loads(raw)
    data = (d.get("result") or {}).get("data") or []
    print(f"未来解禁 {len(data)} 行:")
    for r in data[:5]:
        print(f"  {r.get('SECURITY_CODE')} {r.get('SECURITY_NAME_ABBR')} 解禁日={r.get('FREE_DATE')} 市值={r.get('LIFT_MARKET_CAP')}")
except Exception as e:
    print(f"❌ {e}")
