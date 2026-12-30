"""Backfill money flow data via AKShare with timeout guard."""
import sys; sys.path.insert(0, ".")
from datetime import date, timedelta

today = date.today()
start = today - timedelta(days=5)
print(f"Fetching {start} to {today}...")

results = {}

# 1. Northbound
try:
    print("\n[1/3] Northbound flow...")
    from src.data.sources.akshare_client import AKShareClient
    ak = AKShareClient(cache_enabled=False, rate_limit_per_minute=10)
    df = ak.get_northbound_flow(str(start), str(today))
    if df is not None and len(df) > 0:
        print(f"  Got {len(df)} rows: {list(df.columns)[:5]}...")
        # Store via pipeline
        from src.data.pipeline import DailyPipeline
        with DailyPipeline() as pl:
            pl.fetch_money_flow(today)
        results["northbound"] = f"{len(df)} rows"
    else:
        results["northbound"] = "no data"
except Exception as e:
    results["northbound"] = str(e)[:100]
    print(f"  Failed: {e}")

# 2. Margin
try:
    print("\n[2/3] Margin trading...")
    ak = AKShareClient(cache_enabled=False, rate_limit_per_minute=10)
    df = ak.get_margin_data(str(start), str(today))
    if df is not None and len(df) > 0:
        results["margin"] = f"{len(df)} rows"
    else:
        results["margin"] = "no data"
except Exception as e:
    results["margin"] = str(e)[:100]

# 3. Dragon Tiger
try:
    print("\n[3/3] Dragon Tiger...")
    ak = AKShareClient(cache_enabled=False, rate_limit_per_minute=10)
    df = ak.get_dragon_tiger(str(today))
    if df is not None and len(df) > 0:
        results["dragontiger"] = f"{len(df)} rows"
    else:
        results["dragontiger"] = "no data"
except Exception as e:
    results["dragontiger"] = str(e)[:100]

print(f"\n=== Results ===")
for k, v in results.items():
    print(f"  {k}: {v}")
