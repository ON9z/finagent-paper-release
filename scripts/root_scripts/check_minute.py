import sqlite3

m = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\minute_bars.db")
tables = [r[0] for r in m.execute(
    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
).fetchall()]
print("minute_bars.db tables:", tables)
for t in tables:
    n = m.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    cols = [r[1] for r in m.execute(f"PRAGMA table_info({t})").fetchall()]
    print(f"  {t}: {n} rows, cols={cols}")
    # 尝试找时间列
    for cand in ("datetime", "dt", "time", "date", "trade_time"):
        if cand in cols:
            mx = m.execute(f"SELECT MAX({cand}) FROM {t}").fetchone()[0]
            mn = m.execute(f"SELECT MIN({cand}) FROM {t}").fetchone()[0]
            print(f"       {cand}: {mn} .. {mx}")
            break
m.close()
