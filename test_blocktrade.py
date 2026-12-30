import urllib.request, json

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
      "Referer": "https://data.eastmoney.com/dzjy/"}

def try_report(report, date):
    url = (f"https://datacenter-web.eastmoney.com/api/data/v1/get"
           f"?reportName={report}&columns=ALL"
           f"&filter=(TRADE_DATE%3D%27{date}%27)&pageSize=3"
           f"&sortColumns=DEAL_AMT&sortTypes=-1&source=WEB&client=WEB")
    try:
        req = urllib.request.Request(url, headers=UA)
        d = json.loads(urllib.request.urlopen(req, timeout=10).read().decode("utf-8"))
        result = d.get("result") or {}
        rows = result.get("data") or []
        if rows:
            print(f"  [{report}] ✅ 返回 {len(rows)} 行，字段样例:")
            for k, v in list(rows[0].items())[:20]:
                print(f"      {k}: {v}")
            return True
        else:
            print(f"  [{report}] 返回 0 行")
            return False
    except Exception as e:
        print(f"  [{report}] ERR: {type(e).__name__}: {e}")
        return False

print("=== 测试大宗交易 datacenter 接口（2026-08-13）===")
for report in ["RPT_BLOCKTRADE_DETAILS", "RPT_BLOCKTRADE", "RPT_DATA_BLOCKTRADE",
               "RPT_BLOCKTRADE_MX", "RPT_DATA_BLOCKTRADE_DETAILS"]:
    if try_report(report, "2026-08-13"):
        break
