"""Test Eastmoney 千股千评 API for 300750."""
import urllib.request, json, re

H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Referer": "https://data.eastmoney.com"}

# Try known API endpoints for the stock comment page
# The "千股千评" data comes from a JSON API. Try several known endpoints.

# 1. Try the direct HTML page (contains embedded JSON)
print("=== 1. HTML page (embedded data) ===")
try:
    url = "https://data.eastmoney.com/stockcomment/stock/300750.html"
    req = urllib.request.Request(url, headers=H)
    raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="replace")
    print(f"  Page size: {len(raw)} bytes")
    # Search for key data patterns
    for pattern in ["主力控盘", "机构参与度", "次日上涨概率", "综合评价", "主力成本"]:
        idx = raw.find(pattern)
        if idx > 0:
            snippet = raw[idx:idx+120].replace("\n", " ").replace("\r", "")
            print(f"  Found '{pattern}': ...{snippet}...")
        else:
            print(f"  Not found: {pattern}")
except Exception as e:
    print(f"  Failed: {e}")

# 2. Try the F10 API for institutional holding
print("\n=== 2. F10 API (institutional) ===")
try:
    url = ("https://emweb.securities.eastmoney.com/PC_HSF10/ShareholderResearch/"
           "PageAjax?code=SZ300750")
    req = urllib.request.Request(url, headers=H)
    raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8")
    print(f"  Response: {raw[:300]}")
except Exception as e:
    print(f"  Failed: {e}")

# 3. Try the money flow ranking API (already know works)
print("\n=== 3. Money flow (known working) ===")
try:
    url = ("https://push2.eastmoney.com/api/qt/stock/get"
           "?secid=0.300750&fields=f43,f169,f170,f171,f172,f173,f184,f66,f69,f72,f75"
           "&ut=fa5fd1943c7b386f172d6893dbf28f45")
    req = urllib.request.Request(url, headers=H)
    raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8")
    d = json.loads(raw)
    data = d.get("data", {})
    print(f"  300750 fields:")
    for f, name in [("f184","主力净占比"),("f66","主力买"),("f69","主力卖"),("f72","超大单买"),("f75","超大单卖")]:
        val = data.get(f, "")
        print(f"    {name}: {val}")
except Exception as e:
    print(f"  Failed: {e}")
