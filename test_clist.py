import urllib.request, json

# Eastmoney 资金流排行列表接口（一次拉全市场当日资金流）
url = (
    "https://push2.eastmoney.com/api/qt/clist/get"
    "?pn=1&pz=10&po=1&np=1&fltt=2&invt=2&fid=f62"
    "&fs=m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23,m:0+t:81+s:2048"
    "&fields=f12,f14,f62,f184,f66,f69,f72,f75,f78,f81,f84,f87"
)
req = urllib.request.Request(url, headers={
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://data.eastmoney.com/",
})
try:
    r = urllib.request.urlopen(req, timeout=10)
    data = json.loads(r.read().decode("utf-8"))
    d = data.get("data") or {}
    total = d.get("total", 0)
    diff = d.get("diff") or []
    print("total:", total, "返回条数:", len(diff))
    for row in diff[:5]:
        print(row)
except Exception as e:
    print("ERR:", e)
