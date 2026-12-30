"""Quick backfill status check."""
import sqlite3, os
from datetime import date

# Minute bars
conn = sqlite3.connect("<EXCLUDED_DATA_ROOT>/minute_bars.db")
mb_bars = conn.execute("SELECT COUNT(*) FROM minute_bars").fetchone()[0]
mb_stocks = conn.execute("SELECT COUNT(DISTINCT code) FROM minute_bars").fetchone()[0]
mb_days = conn.execute(
    "SELECT COUNT(DISTINCT substr(timestamp,1,10)) FROM minute_bars"
).fetchone()[0]
mb_500 = conn.execute(
    "SELECT COUNT(*) FROM (SELECT code FROM minute_bars GROUP BY code HAVING COUNT(*)>=500)"
).fetchone()[0]
mb_etf = conn.execute(
    "SELECT COUNT(DISTINCT code) FROM minute_bars WHERE code LIKE '1%' OR code LIKE '5%'"
).fetchone()[0]
mb_etf_ok = conn.execute(
    "SELECT COUNT(*) FROM (SELECT code FROM minute_bars WHERE (code LIKE '1%' OR code LIKE '5%') GROUP BY code HAVING COUNT(*)>=500)"
).fetchone()[0]
dr_mb = conn.execute(
    "SELECT MIN(timestamp), MAX(timestamp) FROM minute_bars"
).fetchone()
conn.close()
mb_size = os.path.getsize("<EXCLUDED_DATA_ROOT>/minute_bars.db") / (1024 * 1024)

# Daily bars
conn2 = sqlite3.connect("<EXCLUDED_DATA_ROOT>/ml_training.db")
dl_bars = conn2.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]
dl_stocks = conn2.execute("SELECT COUNT(DISTINCT code) FROM stock_daily").fetchone()[0]
dl_progress = conn2.execute("SELECT COUNT(*) FROM _daily_backfill_progress").fetchone()[0]
dr_dl = conn2.execute("SELECT MIN(date), MAX(date) FROM stock_daily").fetchone()
conn2.close()
dl_size = os.path.getsize("<EXCLUDED_DATA_ROOT>/ml_training.db") / (1024 * 1024)

print("=== Minute Bars ===")
print(f"  Bars:       {mb_bars:>12,}")
print(f"  Stocks:     {mb_stocks:>10}")
print(f"  Days:       {mb_days:>10}")
print(f"  >=500 bars: {mb_500:>10}")
print(f"  ETFs:       {mb_etf:>10} ({mb_etf_ok} with >=500)")
print(f"  Range:      {dr_mb[0][:10]} ~ {dr_mb[1][:10]}")
print(f"  DB size:    {mb_size:>10.0f} MB")

print()
print("=== Daily K-line ===")
print(f"  Bars:       {dl_bars:>12,}")
print(f"  Stocks:     {dl_stocks:>10}")
print(f"  Attempted:  {dl_progress:>10}")
print(f"  Range:      {dr_dl[0]} ~ {dr_dl[1]}")
print(f"  DB size:    {dl_size:>10.0f} MB")

target = 6750 * 450
pct = dl_bars / target * 100 if target > 0 else 0
print(f"  Complete:   {pct:.1f}% of target (~{target:,} bars)")

# Check if daily backfill process is still running
print()
print("=== Active Tasks ===")
import subprocess
r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq python.exe"], capture_output=True, text=True, errors="replace")
py_count = r.stdout.count("python.exe")
print(f"  Python processes: {py_count}")
if py_count > 0:
    print("  (backfill may still be running)")
