"""Test P1 data sources: futures basis + financial fundamentals."""
import urllib.request, json, re

HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}

# =========================================================================
# 1. Futures basis — Sina real-time futures quotes
# =========================================================================
print("=== 1. Futures Basis (Sina) ===")
try:
    url = "https://hq.sinajs.cn/list=IF00,IC00,IH00"
    req = urllib.request.Request(url, headers=HEADERS)
    raw = urllib.request.urlopen(req, timeout=10).read().decode("gbk")
    for line in raw.strip().split("\n"):
        if "=" in line:
            name, data = line.split("=", 1)
            name = name.replace("var hq_str_", "")
            fields = data.strip('" ;').split(",")
            if len(fields) > 10:
                print(f"  {name}: price={fields[3]} open={fields[1]} high={fields[2]} low={fields[4]} "
                      f"prev={fields[5]} vol={fields[8]} date={fields[12]}")
except Exception as e:
    print(f"  FAILED: {e}")

# =========================================================================
# 2. Financial data — Eastmoney API
# =========================================================================
print("\n=== 2. Financials (Eastmoney) ===")
# Test: get financial report for 600519
try:
    url = ("https://datacenter.eastmoney.com/securities/api/data/v1/get"
           "?reportName=RPT_LICO_FN_CPD&columns=SECURITY_CODE,SECURITY_NAME_ABBR,"
           "TOTAL_OPERATE_INCOME,OPERATE_INCOME_YOY,PARENT_NETPROFIT,PARENT_NETPROFIT_YOY,"
           "ROE_WEIGHT,GROSS_PROFIT_RATIO,DEBT_ASSET_RATIO,NOTICE_DATE"
           "&filter=(SECURITY_CODE=\"600519\")&pageNumber=1&pageSize=1"
           "&sortColumns=NOTICE_DATE&sortTypes=-1")
    req = urllib.request.Request(url, headers=HEADERS)
    raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8")
    d = json.loads(raw)
    if d.get("success") and d.get("result") and d["result"].get("data"):
        r = d["result"]["data"][0]
        print(f"  600519 {r.get('SECURITY_NAME_ABBR','?')}:")
        print(f"    Revenue: {r.get('TOTAL_OPERATE_INCOME')}  YoY: {r.get('OPERATE_INCOME_YOY',0):+.1f}%")
        print(f"    NetProfit: {r.get('PARENT_NETPROFIT')}  YoY: {r.get('PARENT_NETPROFIT_YOY',0):+.1f}%")
        print(f"    ROE: {r.get('ROE_WEIGHT',0):.1f}%  GrossMargin: {r.get('GROSS_PROFIT_RATIO',0):.1f}%")
        print(f"    DebtRatio: {r.get('DEBT_ASSET_RATIO',0):.1f}%  Date: {r.get('NOTICE_DATE')}")
    else:
        print(f"  No data: {d.get('message','?')}")
except Exception as e:
    print(f"  FAILED: {e}")

# =========================================================================
# 3. Industry classification — Eastmoney API
# =========================================================================
print("\n=== 3. Industry (Eastmoney) ===")
try:
    url = ("https://push2.eastmoney.com/api/qt/stock/get"
           "?secid=1.600519&fields=f100,f127,f128"
           "&ut=fa5fd1943c7b386f172d6893dbf28f45")
    req = urllib.request.Request(url, headers=HEADERS)
    raw = urllib.request.urlopen(req, timeout=5).read().decode("utf-8")
    d = json.loads(raw)
    data = d.get("data", {})
    print(f"  600519 industry fields: f100={data.get('f100')} f127={data.get('f127')} f128={data.get('f128')}")
except Exception as e:
    print(f"  FAILED: {e}")
