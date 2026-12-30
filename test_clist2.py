import urllib.request, json

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36", "Referer": "https://data.eastmoney.com/"}

def get(url):
    req = urllib.request.Request(url, headers=UA)
    return json.loads(urllib.request.urlopen(req, timeout=10).read().decode("utf-8"))

# 测试1: pz 上限
url1 = "https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=200&po=1&np=1&fltt=2&invt=2&fid=f62&fs=m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23,m:0+t:81+s:2048&fields=f12,f14,f184,f69,f75,f81,f87"
d1 = get(url1).get("data") or {}
print("测试1 pz=200:", "total=", d1.get("total"), "返回=", len(d1.get("diff") or []))

# 测试2: secids 参数（一次拉指定股票）
secids = "1.600519,0.000001,1.600036,0.000858,1.601318"
url2 = ("https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=100&po=1&np=1&fltt=2&invt=2"
        "&fid=f62&fs=b:MK0021&fields=f12,f14,f184,f69,f75,f81,f87&secids=" + secids)
try:
    d2 = get(url2).get("data") or {}
    print("测试2 secids:", "返回=", len(d2.get("diff") or []), (d2.get("diff") or [])[:2])
except Exception as e:
    print("测试2 secids ERR:", e)

# 测试3: ulist 批量接口（secids 专用）
url3 = ("https://push2.eastmoney.com/api/qt/ulist.np/get?fltt=2&invt=2"
        "&fields=f12,f14,f62,f184,f66,f69,f72,f75,f78,f81,f84,f87&secids=" + secids)
try:
    d3 = get(url3).get("data") or {}
    diff = d3.get("diff") or []
    print("测试3 ulist:", "返回=", len(diff), diff[:2])
except Exception as e:
    print("测试3 ulist ERR:", e)
