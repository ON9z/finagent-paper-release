"""Test F10 API full response for shareholder concentration."""
import urllib.request, json

H = {"User-Agent": "Mozilla/5.0", "Referer": "https://emweb.securities.eastmoney.com"}

for code in ["SZ300750", "SH600519", "SZ000001"]:
    url = f"https://emweb.securities.eastmoney.com/PC_HSF10/ShareholderResearch/PageAjax?code={code}"
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=10).read().decode("utf-8")
        d = json.loads(raw)
        gdrs = d.get("gdrs", [])
        if gdrs:
            latest = gdrs[0]
            print(f"\n{code}:")
            for k, v in latest.items():
                print(f"  {k}: {v}")
        else:
            print(f"\n{code}: no gdrs data")
    except Exception as e:
        print(f"\n{code}: {e}")
