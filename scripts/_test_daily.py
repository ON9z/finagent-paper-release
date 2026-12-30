import sys; sys.path.insert(0, '.')
from scripts.backfill_daily import fetch_sina_daily
for code in ['000001', '600519', '300750']:
    bars = fetch_sina_daily(code)
    if bars:
        print(f"[OK] {code}: {len(bars)} bars, {bars[0]['date']} ~ {bars[-1]['date']}")
    else:
        print(f"[FAIL] {code}")
