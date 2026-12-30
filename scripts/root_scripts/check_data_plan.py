import sqlite3, sys
from datetime import datetime, timedelta

c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

print("=" * 70)
print("market_data.db 各表行数 + 最新日期")
print("=" * 70)

tables = [r[0] for r in c.execute(
    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
).fetchall()]

for t in tables:
    try:
        n = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    except Exception as e:
        print(f"{t:35s} ERROR {e}")
        continue
    # 尝试找日期列
    cols = [r[1] for r in c.execute(f"PRAGMA table_info({t})").fetchall()]
    date_col = None
    for cand in ("date", "trade_date", "publish_date", "created_at", "timestamp", "execute_at"):
        if cand in cols:
            date_col = cand
            break
    latest = ""
    if date_col:
        try:
            latest = c.execute(f"SELECT MAX({date_col}) FROM {t}").fetchone()[0]
        except Exception:
            latest = ""
    print(f"{t:35s} {n:>10d}  latest={latest}")

c.close()

# minute_bars.db
print()
print("=" * 70)
print("minute_bars.db")
print("=" * 70)
m = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\minute_bars.db")
for r in m.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
    t = r[0]
    try:
        n = m.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"{t:35s} {n:>10d}")
    except Exception as e:
        print(f"{t:35s} ERROR {e}")
try:
    # 分钟线最新时间
    for t in ("minute_bars", "minute_bars_1m", "bars", "minute"):
        try:
            mx = m.execute(f"SELECT MAX(datetime) FROM {t}").fetchone()[0]
            if mx:
                print(f"  {t} 最新时间: {mx}")
        except Exception:
            pass
except Exception:
    pass
m.close()
