"""测试东财 filter 正确语法。"""
import urllib.request, json, urllib.parse

H = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.eastmoney.com"}

# 测试多种 filter 格式
filters = [
    "(FREE_DATE>='2026-08-13')",
    "(FREE_DATE>=2026-08-13)",
    "FREE_DATE>='2026-08-13'",
]

for f in filters:
    encoded = urllib.parse.quote(f, safe="()>=.'")
    url = (f"https://datacenter-web.eastmoney.com/api/data/v1/get"
           f"?reportName=RPT_LIFT_STAGE&columns=ALL&pageNumber=1&pageSize=5"
           f"&filter={encoded}&sortColumns=FREE_DATE&sortTypes=1")
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=8).read().decode("utf-8")
        d = json.loads(raw)
        if d.get("success") and d.get("result"):
            data = d["result"].get("data", [])
            print(f"✅ filter={f}: {len(data)} 行")
            for r in data[:3]:
                print(f"   {r.get('SECURITY_CODE')} 解禁={r.get('FREE_DATE')}")
        else:
            print(f"❌ filter={f}: {d.get('message','?')}")
    except Exception as e:
        print(f"❌ filter={f}: {e}")
