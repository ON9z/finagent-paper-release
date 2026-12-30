import urllib.request, json

# Trades
d = json.loads(urllib.request.urlopen('http://127.0.0.1:8888/api/trades', timeout=5).read())
print(f"=== Today Trades: {len(d)} ===")
for t in d:
    print(f"  {t['direction']} {t['symbol']} @ {t.get('price','?')} | {t}")

# Daemon
d2 = json.loads(urllib.request.urlopen('http://127.0.0.1:8888/api/daemon', timeout=5).read())
print(f"\n=== Daemon ===")
print(f"  status: {d2['status']}")
print(f"  last_scan: {d2.get('last_scan')}")
print(f"  trades_today: {d2.get('trades_today',0)}")
print(f"  signals_today: {d2.get('signals_today',0)}")

# Latest memories via API
try:
    d3 = json.loads(urllib.request.urlopen('http://127.0.0.1:8888/api/memories', timeout=5).read())
    print(f"\n=== Recent Memories: {len(d3)} ===")
    for m in d3[:8]:
        print(f"  [{m.get('category','')}] {m.get('content','')[:120]}")
except Exception as e:
    print(f"\n=== Memories API: {e} ===")
