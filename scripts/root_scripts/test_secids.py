import urllib.request, json, time

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36", "Referer": "https://data.eastmoney.com/"}

def get(url, retries=3):
    for a in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            return json.loads(urllib.request.urlopen(req, timeout=10).read().decode("utf-8"))
        except Exception as e:
            if a == retries - 1:
                return {"_err": str(e)}
            time.sleep(3 + a * 3)
    return {}

# secids 方案: 用 ulist.np/get 一次拉指定股票
secids = "1.600519,0.000001,1.600036,0.000858,1.601318,0.300750,1.600030,0.000333"
url = ("https://push2.eastmoney.com/api/qt/ulist.np/get?fltt=2&invt=2"
       "&fields=f12,f14,f62,f184,f66,f69,f72,f75,f78,f81,f84,f87&secids=" + secids)
d = get(url)
if "_err" in d:
    print("ulist ERR:", d["_err"])
else:
    data = d.get("data") or {}
    diff = data.get("diff") or []
    print("ulist 返回:", len(diff), "只")
    for row in diff[:3]:
        print("  ", row.get("f12"), row.get("f14"), "主力%=", row.get("f184"), "超大%=", row.get("f69"), "大单%=", row.get("f75"))
