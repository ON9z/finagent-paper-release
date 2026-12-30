"""Quick test: Sina minute K-line API."""
import urllib.request, json

# Test for 000001 (平安银行, SZ)
for code, sc in [("000001", "sz000001"), ("600519", "sh600519")]:
    url = (f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           f"CN_MarketData.getKLineData?symbol={sc}&scale=5&ma=no&datalen=5")
    req = urllib.request.Request(url, headers={
        "Referer": "https://finance.sina.com.cn",
        "User-Agent": "Mozilla/5.0"
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("gbk", errors="replace"))
        if data and isinstance(data, list) and len(data) > 0:
            b = data[-1]
            print(f"[OK] {code} ({sc}): {len(data)} bars, latest={b['day']} C={b['close']} V={b['volume']}")
        else:
            print(f"[EMPTY] {code} ({sc}): no data returned")
    except Exception as e:
        print(f"[FAIL] {code} ({sc}): {type(e).__name__}: {e}")
