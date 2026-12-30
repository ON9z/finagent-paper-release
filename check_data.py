"""Check daily and minute data freshness/coverage."""
import sqlite3
from datetime import date, datetime

today = str(date.today())
now = datetime.now().strftime("%H:%M:%S")
print(f"=== Data Pipeline Check === {now}")
print(f"Today: {today} ({['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][date.today().weekday()]})")

# =========================================================================
# 1. Daily Data (market_data.db)
# =========================================================================
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

# Latest date per table
for table, label in [
    ("stock_daily", "Stock Daily"),
    ("index_daily", "Index Daily"),
    ("fund_daily", "Fund Daily"),
    ("northbound_flow", "Northbound Flow"),
    ("margin_trading", "Margin Trading"),
    ("dragon_tiger", "Dragon Tiger"),
]:
    row = c.execute(f"SELECT MAX(date), COUNT(*) FROM {table}").fetchone()
    latest = row[0] or "EMPTY"
    count = row[1] or 0
    age = "?"
    if latest != "EMPTY":
        try:
            age = (date.today() - date.fromisoformat(str(latest))).days
        except:
            pass
    stale = "⚠️ STALE" if isinstance(age, int) and age > 2 else ""
    print(f"  {label:<20}: latest={latest} rows={count:>8,} age={age}d {stale}")

# Latest stock_daily date — count stocks per date
latest_dates = c.execute(
    "SELECT date, COUNT(DISTINCT code) FROM stock_daily WHERE close>0 "
    "GROUP BY date ORDER BY date DESC LIMIT 5"
).fetchall()
print(f"\n  Stock daily per date:")
for d, cnt in latest_dates:
    print(f"    {d}: {cnt} stocks")

# Total unique stocks with data
total_stocks = c.execute("SELECT COUNT(DISTINCT code) FROM stock_daily WHERE close>0").fetchone()[0]
total_master = c.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
print(f"  Coverage: {total_stocks}/{total_master} ({total_stocks/total_master*100:.0f}%)")

# Index data
idx = c.execute("SELECT code, COUNT(*), MAX(date) FROM index_daily GROUP BY code").fetchall()
print(f"\n  Index coverage:")
for code, cnt, latest in idx:
    print(f"    {code}: {cnt} rows, latest={latest}")

# News
news_cnt = c.execute("SELECT COUNT(*) FROM news_articles").fetchone()[0]
news_latest = c.execute("SELECT MAX(publish_time) FROM news_articles").fetchone()[0]
print(f"\n  News articles: {news_cnt} total, latest={news_latest}")

c.close()

# =========================================================================
# 2. Minute Data (minute_bars.db)
# =========================================================================
c2 = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")

# Today's minute bars
today_bars = c2.execute(
    "SELECT COUNT(*), COUNT(DISTINCT code) FROM minute_bars "
    "WHERE timestamp LIKE ?", (today + "%",)
).fetchone()
print(f"\n  Minute bars today: {today_bars[0]:,} bars, {today_bars[1]} stocks")

# Recent dates in minute_bars
mb_dates = c2.execute(
    "SELECT substr(timestamp,1,10) as d, COUNT(*) as cnt, COUNT(DISTINCT code) as stocks "
    "FROM minute_bars GROUP BY d ORDER BY d DESC LIMIT 10"
).fetchall()
print(f"  Minute bars by date:")
for d, cnt, stocks in mb_dates:
    print(f"    {d}: {cnt:>8,} bars, {stocks:>5} stocks")

# Total
total_mb = c2.execute("SELECT COUNT(*), COUNT(DISTINCT substr(timestamp,1,10)) FROM minute_bars").fetchone()
print(f"  Total minute bars: {total_mb[0]:,} bars across {total_mb[1]} days")

# Minute collector status — last collection time
last_mb = c2.execute("SELECT MAX(timestamp) FROM minute_bars").fetchone()[0]
print(f"  Last minute bar: {last_mb}")

# Data lifecycle check
from datetime import timedelta
cutoff = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
old_bars = c2.execute(
    "SELECT COUNT(*) FROM minute_bars WHERE timestamp < ?", (cutoff,)
).fetchone()[0]
total_all = c2.execute("SELECT COUNT(*) FROM minute_bars").fetchone()[0]
print(f"  Old bars (>7d): {old_bars:,} / {total_all:,} ({old_bars/total_all*100:.0f}%)")

# Check if minute collector is running (look for recent writes)
recent_5min = c2.execute(
    "SELECT COUNT(*) FROM minute_bars WHERE timestamp >= datetime('now','-5 minutes')"
).fetchone()[0]
print(f"  Bars in last 5 min: {recent_5min} {'✅ Active' if recent_5min > 0 else '⚠️ Stale'}")

c2.close()

# =========================================================================
# 3. Data Sources
# =========================================================================
print(f"\n=== Data Sources ===")
try:
    from src.data.sources.sina_client import SinaClient
    sc = SinaClient(cache_enabled=True)
    # Test connection
    q = sc.get_stock_quotes(["000001"])
    if q is not None and len(q) > 0:
        print(f"  Sina API: ✅ OK (000001 @ {q.iloc[0]['price']})")
    else:
        print(f"  Sina API: ⚠️ No data")
except Exception as e:
    print(f"  Sina API: ❌ {e}")

try:
    from src.data.sources.akshare_client import AKShareClient
    ak = AKShareClient(cache_enabled=True)
    sl = ak.get_stock_list()
    if sl is not None and len(sl) > 0:
        print(f"  AKShare: ✅ OK ({len(sl)} stocks)")
    else:
        print(f"  AKShare: ⚠️ No data")
except Exception as e:
    print(f"  AKShare: ❌ {e}")

# =========================================================================
# 4. Summary
# =========================================================================
print(f"\n=== SUMMARY ===")
issues = []
if total_stocks < 100:
    issues.append(f"Stock coverage low: {total_stocks}")
if today_bars[0] < 100:
    issues.append(f"Minute bars low today: {today_bars[0]}")
if recent_5min == 0:
    issues.append("Minute collector not writing")
if old_bars > total_all * 0.5:
    issues.append(f"Too many stale bars: {old_bars}")

if issues:
    for i in issues:
        print(f"  ❌ {i}")
else:
    print(f"  ✅ All data pipelines healthy")
