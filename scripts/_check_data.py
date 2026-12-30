"""Quick data volume check across all training databases."""
import sqlite3

dbs = {
    "ml_training": "<EXCLUDED_DATA_ROOT>/ml_training.db",
    "market_data": "<EXCLUDED_DATA_ROOT>/database/market_data.db",
    "minute_bars": "<EXCLUDED_DATA_ROOT>/minute_bars.db",
}

for name, path in dbs.items():
    conn = sqlite3.connect(path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]
    print(f"\n=== {name} ===")
    for tbl in tables:
        cur.execute(f'SELECT COUNT(*) FROM "{tbl}"')
        cnt = cur.fetchone()[0]
        date_range = ""
        try:
            cur.execute(f'SELECT MIN(date), MAX(date) FROM "{tbl}"')
            row = cur.fetchone()
            if row and row[0]:
                date_range = f"  [{row[0]} ~ {row[1]}]"
        except Exception:
            pass
        print(f"  {tbl}: {cnt:,} rows{date_range}")
    conn.close()
