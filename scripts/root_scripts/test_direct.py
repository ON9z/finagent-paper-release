import urllib.request, json, httpx

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"}

print("=== 1. Eastmoney 龙虎榜 datacenter JSON 接口（urllib 直接抓）===")
try:
    url = ("https://datacenter-web.eastmoney.com/api/data/v1/get"
           "?reportName=RPT_DAILYBILLBOARD_DETAILSNEW&columns=ALL"
           "&filter=(TRADE_DATE%3D%272026-08-12%27)&pageSize=5&sortColumns=BILLBOARD_NET_AMT&sortTypes=-1"
           "&source=WEB&client=WEB")
    req = urllib.request.Request(url, headers=UA)
    r = urllib.request.urlopen(req, timeout=10)
    data = json.loads(r.read().decode("utf-8"))
    result = data.get("result") or {}
    rows = result.get("data") or []
    print(f"  成功！返回 {len(rows)} 行龙虎榜数据")
    if rows:
        print(f"  样例: {rows[0].get('SECURITY_NAME_ABBR')} {rows[0].get('BILLBOARD_NET_AMT')}")
except Exception as e:
    print(f"  ERR: {type(e).__name__}: {e}")

print("\n=== 2. 财联社电报 API（httpx 不同请求头测试）===")
for name, headers in [
    ("基础UA", {"User-Agent": "Mozilla/5.0", "Referer": "https://www.cls.cn/telegram"}),
    ("完整浏览器头", {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
                  "Referer": "https://www.cls.cn/telegram", "Accept": "application/json, text/plain, */*"}),
]:
    try:
        with httpx.Client(timeout=15, headers=headers) as c:
            resp = c.get("https://www.cls.cn/api/telegraph/list?category=all&rn=5&last_time=")
            d = resp.json()
            items = (d.get("data") or {}).get("roll_data") or []
            print(f"  [{name}] status={resp.status_code}, 返回 {len(items)} 条")
    except Exception as e:
        print(f"  [{name}] ERR: {type(e).__name__}: {e}")

print("\n=== 3. 财联社网页（HTML 首页）===")
try:
    req = urllib.request.Request("https://www.cls.cn/", headers=UA)
    r = urllib.request.urlopen(req, timeout=10)
    html = r.read().decode("utf-8", errors="replace")
    print(f"  成功！网页长度 {len(html)}")
except Exception as e:
    print(f"  ERR: {type(e).__name__}: {e}")

print("\n完成")
