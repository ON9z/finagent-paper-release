"""探测东财 datacenter 资金流报表 RPT_DMSK_TS_STOCKNEW 支持哪些中单/小单列。"""
import requests, json

url = "http://datacenter-web.eastmoney.com/api/data/v1/get"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0",
    "Referer": "https://data.eastmoney.com/",
}
# 已知可用的列(现有代码) + 候选中单/小单列
known = "SECURITY_CODE,TRADE_DATE,PRIME_INFLOW,SUPERDEAL_INFLOW,SUPERDEAL_OUTFLOW,BIGDEAL_INFLOW,BIGDEAL_OUTFLOW"
candidates = [
    "MEDIUMDEAL_INFLOW,MEDIUMDEAL_OUTFLOW",
    "MIDDLE_INFLOW,MIDDLE_OUTFLOW",
    "SMALL_INFLOW,SMALL_OUTFLOW",
    "SMALLDEAL_INFLOW,SMALLDEAL_OUTFLOW",
    "MEDIUM_INFLOW,MEDIUM_OUTFLOW",
]


def fetch(cols):
    params = {
        "reportName": "RPT_DMSK_TS_STOCKNEW",
        "columns": cols,
        "filter": "(TRADE_DATE='2026-08-24')",
        "pageNumber": 1, "pageSize": 2,
        "sortColumns": "SECURITY_CODE", "sortTypes": 1,
        "source": "WEB", "client": "WEB",
    }
    r = requests.get(url, params=params, headers=HEADERS, timeout=12)
    d = r.json()
    res = d.get("result")
    rows = (res or {}).get("data") if res else None
    return rows, res


# 1. 先确认已知列能通(基线)
rows, res = fetch(known)
if rows:
    print("基线(已知列)OK, 返回字段:", sorted(rows[0].keys()))
    print("样例:", json.dumps(rows[0], ensure_ascii=False))
else:
    print("基线也失败, res=", json.dumps(res, ensure_ascii=False)[:300])
    raise SystemExit

# 2. 逐个候选列试探
for cand in candidates:
    try:
        rows, res = fetch(known + "," + cand)
        if rows and any(c.split(",")[0] in rows[0] for c in [cand]):
            ok = [k for k in rows[0] if k in cand]
            vals = {k: rows[0].get(k) for k in ok}
            print(f"候选 {cand}: 命中 {ok} = {json.dumps(vals, ensure_ascii=False)}")
        else:
            print(f"候选 {cand}: 未命中(返回字段不含这些列)")
    except Exception as e:
        print(f"候选 {cand}: 异常 {type(e).__name__} {str(e)[:100]}")
