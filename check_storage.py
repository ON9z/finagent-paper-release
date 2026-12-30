"""Check data storage footprint."""
import os, sqlite3
from pathlib import Path

print("=== Database Files ===")
dbs = {
    "market_data.db": r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
    "minute_bars.db": r"<EXCLUDED_DATA_ROOT>\minute_bars.db",
    "agent_memory.db": r"C:/Users/<USER>\finagent\agent_memory.db",
}
for name, path in dbs.items():
    if os.path.exists(path):
        sz = os.path.getsize(path) / 1024 / 1024
        print(f"  {name}: {sz:.1f} MB")

print("\n=== Cache Dir ===")
cache = Path(r"<EXCLUDED_DATA_ROOT>\cache")
if cache.exists():
    files = list(cache.glob("*.json"))
    total = sum(f.stat().st_size for f in files)
    print(f"  {len(files)} files, {total/1024/1024:.1f} MB")

print("\n=== Table Row Counts ===")
table_db_map = {
    "stock_daily": r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
    "index_daily": r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
    "northbound_flow": r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
    "margin_trading": r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
    "news_articles": r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
    "sim_trades": r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
    "sim_positions": r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
    "stocks": r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
    "minute_bars": r"<EXCLUDED_DATA_ROOT>\minute_bars.db",
    "daily_factor": r"<EXCLUDED_DATA_ROOT>\minute_bars.db",
    "agent_memories": r"C:/Users/<USER>\finagent\agent_memory.db",
}
for table, db in table_db_map.items():
    try:
        c = sqlite3.connect(db)
        cnt = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        c.close()
        print(f"  {table}: {cnt:,}")
    except Exception as e:
        print(f"  {table}: ({e})")

print("\n=== Models Dir ===")
models = Path(r"<EXCLUDED_DATA_ROOT>\models")
if models.exists():
    for f in models.glob("*.pt"):
        print(f"  {f.name}: {f.stat().st_size/1024/1024:.1f} MB")
    for f in models.glob("*.json"):
        print(f"  {f.name}: {f.stat().st_size/1024:.1f} KB")

print("\n=== Data Dir Total ===")
data_dir = Path(r"<EXCLUDED_DATA_ROOT>")
if data_dir.exists():
    total = sum(f.stat().st_size for f in data_dir.rglob("*") if f.is_file())
    print(f"  <EXCLUDED_DATA_ROOT> total: {total/1024/1024:.1f} MB ({total/1024/1024/1024:.2f} GB)")
