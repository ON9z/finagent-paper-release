"""Fast data check — DB only, no API calls."""
import sqlite3
from datetime import date, datetime, timedelta

today = str(date.today())
now = datetime.now().strftime("%H:%M:%S")
print(f"=== Data Check === {now} | {today}")

c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

# Daily data
for table, label in [
    ("stock_daily", "Stock Daily"),
    ("index_daily", "Index Daily"),
    ("northbound_flow", "Northbound"),
    ("margin_trading", "Margin"),
    ("dragon_tiger", "DragonTiger"),
]:
    row = c.execute(f"SELECT MAX(date), COUNT(*) FROM {table}").fetchone()
    latest, cnt = row[0] or "EMPTY", row[1] or 0
    age = (date.today() - date.fromisoformat(str(latest))).days if latest != "EMPTY" else 999
    flag = "⚠️" if age > 2 else "✅"
    print(f"  {flag} {label:<15}: {latest} ({age}d ago) | {cnt:,} rows")

# Stock daily per date
dates = c.execute(
    "SELECT date, COUNT(DISTINCT code) FROM stock_daily WHERE close>0 "
    "GROUP BY date ORDER BY date DESC LIMIT 5"
).fetchall()
print(f"\n  Stock daily per date:")
for d, cnt in dates:
    print(f"    {d}: {cnt} stocks")

total = c.execute("SELECT COUNT(DISTINCT code) FROM stock_daily WHERE close>0").fetchone()[0]
master = c.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
print(f"  Coverage: {total}/{master} ({total/master*100:.0f}%)")

# News
nc = c.execute("SELECT COUNT(*), MAX(publish_time) FROM news_articles").fetchone()
print(f"  News: {nc[0]} articles, latest={nc[1]}")

c.close()

# Minute bars
c2 = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
tb = c2.execute(
    "SELECT COUNT(*), COUNT(DISTINCT code) FROM minute_bars WHERE timestamp LIKE ?",
    (today + "%",)
).fetchone()
print(f"\n  Minute bars today: {tb[0]:,} bars, {tb[1]} stocks")

md = c2.execute(
    "SELECT substr(timestamp,1,10) as d, COUNT(*) as cnt, COUNT(DISTINCT code) as sc "
    "FROM minute_bars GROUP BY d ORDER BY d DESC LIMIT 8"
).fetchall()
print(f"  By date:")
for d, cnt, sc in md:
    print(f"    {d}: {cnt:>8,} bars, {sc:>5} stocks")

last = c2.execute("SELECT MAX(timestamp) FROM minute_bars").fetchone()[0]
print(f"  Last bar: {last}")

r5m = c2.execute(
    "SELECT COUNT(*) FROM minute_bars WHERE timestamp >= datetime('now','-5 minutes')"
).fetchone()[0]
print(f"  Last 5min: {r5m} bars {'✅ Active' if r5m > 0 else '⚠️ Stale'}")

old = c2.execute(
    "SELECT COUNT(*) FROM minute_bars WHERE timestamp < ?",
    ((datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d"),)
).fetchone()[0]
all_bars = c2.execute("SELECT COUNT(*) FROM minute_bars").fetchone()[0]
print(f"  Old (>7d): {old:,}/{all_bars:,} ({old/all_bars*100:.0f}%)")
c2.close()

# Summary
print(f"\n=== Issues ===")
issues = []
if total < 100: issues.append(f"Stock daily coverage: only {total} stocks")
if tb[0] < 100: issues.append(f"Minute bars today: only {tb[0]}")
if r5m == 0: issues.append("Minute collector NOT writing")
# ⛔ Old bars are ML training data — NOT an issue
if not issues: print("  ✅ All healthy")
else:
    for i in issues: print(f"  ❌ {i}")
