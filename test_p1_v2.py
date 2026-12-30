"""Test P1 sources v2 — debug correct URLs."""
import urllib.request, json

H = {"User-Agent": "Mozilla/5.0"}

# 1. Sina futures — try different URL formats
print("=== Futures ===")
for url in [
    "https://hq.sinajs.cn/list=CFF_IF0,CFF_IC0,CFF_IH0",
    "https://hq.sinajs.cn/list=IF0,IC0,IH0",
]:
    try:
        r = urllib.request.Request(url, headers={**H, "Referer": "https://finance.sina.com.cn"})
        raw = urllib.request.urlopen(r, timeout=8).read().decode("gbk")
        print(f"  {url[:50]}... → {len(raw)} bytes")
        if len(raw) > 20:
            for line in raw.strip().split("\n")[:3]:
                print(f"    {line[:120]}")
    except Exception as e:
        print(f"  {url[:50]}... → {e}")

# 2. Eastmoney financial report — fix URL encoding
print("\n=== Financials ===")
try:
    # Simpler approach: use Eastmoney's RPT API
    url = ("https://datacenter.eastmoney.com/securities/api/data/v1/get"
           "?reportName=RPT_LICO_FN_CPD"
           "&columns=SECURITY_CODE,SECURITY_NAME_ABBR,ROE_WEIGHT,GROSS_PROFIT_RATIO,DEBT_ASSET_RATIO,NOTICE_DATE"
           "&filter=(SECURITY_CODE%3D%22600519%22)"
           "&pageNumber=1&pageSize=1"
           "&sortColumns=NOTICE_DATE&sortTypes=-1")
    r = urllib.request.Request(url, headers=H)
    raw = urllib.request.urlopen(r, timeout=10).read().decode("utf-8")
    d = json.loads(raw)
    if d.get("success"):
        data = d["result"]["data"]
        if data:
            r = data[0]
            print(f"  600519: ROE={r.get('ROE_WEIGHT')}% Margin={r.get('GROSS_PROFIT_RATIO')}% Debt={r.get('DEBT_ASSET_RATIO')}%")
        else:
            print(f"  Empty data")
    else:
        print(f"  API: {d.get('message','?')}")
except Exception as e:
    print(f"  Failed: {e}")

# 3. Try AKShare for financial data (might work for cached reports)
print("\n=== AKShare Financials ===")
try:
    import akshare as ak
    df = ak.stock_financial_abstract_ths(symbol="600519", indicator="按报告期")
    if df is not None and len(df) > 0:
        latest = df.iloc[0]
        print(f"  AKShare got {len(df)} rows")
        print(f"  Columns: {list(df.columns)[:10]}")
        print(f"  Latest: {dict(latest)[:200]}")
    else:
        print(f"  No data")
except Exception as e:
    print(f"  Failed: {e}")

# 4. Sina stock fundamental data (simple HTTP)
print("\n=== Sina Fundamental ===")
try:
    # Sina finance stock page has PE/PB in real-time quote
    url = "https://hq.sinajs.cn/list=sh600519"
    r = urllib.request.Request(url, headers={**H, "Referer": "https://finance.sina.com.cn"})
    raw = urllib.request.urlopen(r, timeout=8).read().decode("gbk")
    fields = raw.split("=")[1].strip('" ;\n').split(",")
    # Sina stock quote fields: name,open,prev_close,price,high,low,...,PE
    # PE is typically field 39 or 40
    print(f"  Total fields: {len(fields)}")
    print(f"  Name: {fields[0]} Price: {fields[3]}")
    # Print fields 30-45 which usually contain PE/PB/market cap
    print(f"  Fields[30:45]: {fields[30:45] if len(fields)>45 else 'too short'}")
except Exception as e:
    print(f"  Failed: {e}")
