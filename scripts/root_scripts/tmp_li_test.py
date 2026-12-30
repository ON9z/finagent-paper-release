import json, urllib.request, sys, sqlite3, statistics, math, time
sys.stdout.reconfigure(encoding='utf-8')
d = json.load(open('C:/Users/<USER>/.claude.json', encoding='utf-8'))
key = d['mcpServers']['mx-ds-mcp']['headers']['em_api_key']
url = 'https://mxapi.eastmoney.com/mxds/mcp'


def call(name, query):
    body = {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
            'params': {'name': name, 'arguments': {'query': query}}}
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method='POST')
    req.add_header('Content-Type', 'application/json')
    req.add_header('Accept', 'application/json, text/event-stream')
    req.add_header('em_api_key', key)
    r = urllib.request.urlopen(req, timeout=90)
    return json.loads(r.read().decode('utf-8', 'replace'))


# 妙想 MCP 偶发返回空 data, 重试直到拿到数据
def call_retry(name, query, tries=5):
    for i in range(tries):
        r = call(name, query)
        txt = r['result']['content'][0]['text']
        try:
            inner = json.loads(txt)
            if inner.get('data'):
                return inner
        except Exception:
            pass
        time.sleep(2)
    raise RuntimeError('mx_macro_data 连续空返回')


inner = call_retry('mx_macro_data', '碳酸锂价格日频走势近两年')
blk = inner['data'][0]
cols = blk['columns']


def pv(v):
    s = str(v).replace('万', '').replace('亿', '').replace(',', '').replace('%', '').strip()
    try:
        return float(s)
    except Exception:
        return None


li = {}
for item in blk['items']:
    if '碳酸锂' in str(item[0]):
        for cc, vv in zip(cols[2:], item[2:]):
            digits = str(cc).replace('-', '')
            if len(digits) == 8 and digits.isdigit():
                x = pv(vv)
                if x:
                    li[digits[:4] + '-' + digits[4:6] + '-' + digits[6:]] = x
        break
li_dates = sorted(li)
print(f'碳酸锂 points={len(li_dates)}  {li_dates[0]} ~ {li_dates[-1]}')

basket = ['002460', '002466', '000792', '002240', '002756', '002176', '600711', '002497', '600884']
c = sqlite3.connect('<EXCLUDED_DATA_ROOT>/database/market_data.db')
prices = {}
for code in basket:
    for dt, cl in c.execute('SELECT date,close FROM stock_daily WHERE code=? AND date>=? AND date<=? AND close>0 ORDER BY date',
                            (code, li_dates[0], li_dates[-1])).fetchall():
        prices.setdefault(dt, {})[code] = cl
c.close()
b_dates = sorted(prices.keys())

common = [dt for dt in b_dates if dt in li]
li_p = [li[dt] for dt in common]
b_p = [statistics.mean(prices[dt].values()) for dt in common]
print(f'aligned days: {len(common)}  ({common[0]} ~ {common[-1]})')


def mom(series, w):
    return [series[i] / series[i - w] - 1 for i in range(w, len(series))]


def fwd(series, f):
    return [series[i + f] / series[i] - 1 for i in range(0, len(series) - f)]


def pearson(a, b):
    n = len(a)
    ma = sum(a) / n
    mb = sum(b) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    return cov / math.sqrt(va * vb) if va * vb > 0 else 0.0


print()
print('=== 领先-滞后: 碳酸锂 momentum(过去w天) vs 锂电篮子未来f天收益 (Pearson) ===')
header = 'w\\f    ' + ''.join(f'{f:>9}' for f in [1, 5, 10, 20, 60])
print(header)
for w in [1, 5, 10, 20, 60]:
    m = mom(li_p, w)
    row = [f'{w:<6}']
    for f in [1, 5, 10, 20, 60]:
        ff = fwd(b_p, f)
        L = min(len(m), len(ff))
        row.append(f'{pearson(m[:L], ff[:L]):>9.3f}')
    print(''.join(row))

print()
print('=== 方向性: 碳酸锂20日动量>0 vs <=0, 篮子未来收益 ===')
m20 = mom(li_p, 20)
for f in [5, 20]:
    ff = fwd(b_p, f)
    up = [ff[i] for i in range(len(m20)) if m20[i] > 0]
    dn = [ff[i] for i in range(len(m20)) if m20[i] <= 0]
    print(f'未来{f}日: 锂涨 均 {statistics.mean(up)*100:.2f}% (n={len(up)}) | 锂跌 均 {statistics.mean(dn)*100:.2f}% (n={len(dn)})')

print()
print('=== 同期对照: 碳酸锂20日动量 vs 篮子同期/未来, 看是否只是同涨同跌(非领先) ===')
for w in [10, 20]:
    m = mom(li_p, w)
    # 同期: 篮子过去w天
    mm = mom(b_p, w)
    L = min(len(m), len(mm))
    print(f'w={w}: corr(锂momentum, 篮子同期momentum) = {pearson(m[:L], mm[:L]):.3f}')
