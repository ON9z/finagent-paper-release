"""Comprehensive minute data quality audit."""
import sqlite3, sys
from datetime import date
import numpy as np

conn = sqlite3.connect("<EXCLUDED_DATA_ROOT>/minute_bars.db")
cur = conn.cursor()

PASS, FAIL, WARN = 0, 0, 0

def ok(msg): global PASS; PASS += 1; print(f"  [OK]    {msg}")
def bad(msg): global FAIL; FAIL += 1; print(f"  [FAIL]  {msg}")
def warn(msg): global WARN; WARN += 1; print(f"  [WARN]  {msg}")

print("=" * 55)
print("  Minute Data Quality Audit")
print("=" * 55)

# 1. Basic stats
cur.execute("SELECT COUNT(*), COUNT(DISTINCT code), COUNT(DISTINCT substr(timestamp,1,10)) FROM minute_bars")
total, stocks, days = cur.fetchone()
ok(f"Total: {total:,} bars, {stocks} stocks, {days} trading days")
ok(f"DB size: {__import__('os').path.getsize('<EXCLUDED_DATA_ROOT>/minute_bars.db')/(1024*1024):.0f} MB")

# 2. Date range
cur.execute("SELECT MIN(timestamp), MAX(timestamp) FROM minute_bars")
ts_min, ts_max = cur.fetchone()
ok(f"Date range: {ts_min} ~ {ts_max}")

# 3. Per-stock coverage distribution
cur.execute("""
    SELECT cnt FROM (
        SELECT code, COUNT(*) as cnt FROM minute_bars GROUP BY code
    ) ORDER BY cnt DESC
""")
dist = [r[0] for r in cur.fetchall()]
if dist:
    p10 = np.percentile(dist, 10)
    p50 = np.percentile(dist, 50)
    p90 = np.percentile(dist, 90)
    ok(f"Bars/stock: p10={p10:.0f}  p50={p50:.0f}  p90={p90:.0f}  max={max(dist)}")
    stocks_500 = sum(1 for d in dist if d >= 500)
    stocks_1000 = sum(1 for d in dist if d >= 1000)
    ok(f"Stocks >= 500 bars: {stocks_500} | >= 1000 bars: {stocks_1000}")

# 4. Check for negative / zero prices
cur.execute("SELECT COUNT(*) FROM minute_bars WHERE open <= 0 OR high <= 0 OR low <= 0 OR close <= 0")
neg = cur.fetchone()[0]
if neg == 0:
    ok("No negative/zero prices")
else:
    bad(f"{neg} rows with negative/zero prices")

# 5. Check OHLC ordering (high >= open,close >= low)
cur.execute("SELECT COUNT(*) FROM minute_bars WHERE high < open OR high < close OR low > open OR low > close")
bad_ohlc = cur.fetchone()[0]
if bad_ohlc == 0:
    ok("OHLC ordering correct (H>=O,C>=L)")
else:
    warn(f"{bad_ohlc} rows with OHLC ordering issues ({bad_ohlc/total*100:.1f}%)")

# 6. Check for extreme values (potential data errors)
cur.execute("""
    SELECT COUNT(*) FROM minute_bars
    WHERE close < -0.01 OR close > 10000
""")
extreme = cur.fetchone()[0]
if extreme == 0:
    ok("No extreme price values (< -0.01 or > 10000)")
else:
    warn(f"{extreme} rows with extreme prices")

# 7. Volume sanity
cur.execute("SELECT COUNT(*) FROM minute_bars WHERE volume < 0")
neg_vol = cur.fetchone()[0]
if neg_vol == 0:
    ok("No negative volume")
else:
    bad(f"{neg_vol} rows with negative volume")

cur.execute("SELECT COUNT(*) FROM minute_bars WHERE volume > 0 AND volume < 1e9")
ok_vol = cur.fetchone()[0]
ok(f"{ok_vol:,} rows with positive volume <= 1B")

# 8. Zombie bars (volume=0 and all OHLC equal)
cur.execute("SELECT COUNT(*) FROM minute_bars WHERE volume=0 AND open=close AND close=high AND high=low")
zombie = cur.fetchone()[0]
if zombie == 0:
    ok("Zero zombie bars")
else:
    warn(f"{zombie} zombie bars remain ({zombie/total*100:.2f}%)")

# 9. Check timestamp format consistency
# ⚠⚠ 2026-09-28 改（账本 #202）：原来这一项报的是「<N> timestamps with invalid format」，
#   而实测那 7,715,338 行**不是坏数据** —— 它们是**另一种有效格式**（`YYYY-MM-DD HH:MM`，无秒）。
#   ⭐ 把「另一种格式」说成「invalid」⇒ **把一条真实的不一致当成噪音**（⛔ 正是它到今天才被看见的原因）。
#   现在改成：**两种格式各自计数 + 只在【两种并存】时报警**（并存才意味着同一分钟被存成两行）。
cur.execute("SELECT COUNT(*) FROM minute_bars WHERE length(timestamp)=16")
n_nosec = cur.fetchone()[0]
cur.execute("SELECT COUNT(*) FROM minute_bars WHERE timestamp LIKE '____-__-__ __:__:__'")
n_full = cur.fetchone()[0]
if n_nosec == 0:
    ok(f"All timestamps in YYYY-MM-DD HH:MM:SS format ({n_full} rows)")
elif n_full == 0:
    warn(f"All timestamps are YYYY-MM-DD HH:MM (no seconds): {n_nosec} rows")
else:
    # ⭐ 并存 = 同一个 (code, 分钟) 可能被存成【两行】（主键是 (code, timestamp)）
    cur.execute("""
        SELECT COUNT(*) FROM (
            SELECT m1.code, substr(m1.timestamp,1,16) k
            FROM minute_bars m1 JOIN minute_bars m2
              ON m2.code=m1.code AND m2.timestamp = substr(m1.timestamp,1,16)||':00'
            WHERE length(m1.timestamp)=16
            GROUP BY m1.code, k)""")
    dup = cur.fetchone()[0]
    bad(f"timestamp column holds TWO formats: {n_full} with seconds + {n_nosec} without; "
        f"{dup} (code, minute) pairs exist in BOTH => those minutes are stored twice "
        f"(see backlog #202; writer = src/ml/minute_collector.py minute_key)")

# 10. Trading hours: should be between 09:30 and 15:00
cur.execute("""
    SELECT COUNT(*) FROM minute_bars
    WHERE cast(substr(timestamp,12,2) as integer)*60 + cast(substr(timestamp,15,2) as integer) < 9*60+30
       OR cast(substr(timestamp,12,2) as integer)*60 + cast(substr(timestamp,15,2) as integer) > 15*60+5
""")
outside = cur.fetchone()[0]
if outside == 0:
    ok("All bars within trading hours (09:30-15:05)")
elif outside < total * 0.01:
    warn(f"{outside} bars outside trading hours ({outside/total*100:.2f}%)")
else:
    bad(f"{outside} bars outside trading hours ({outside/total*100:.1f}%)")

# 11. Check for gaps: consecutive bars within same stock+day should be ~5 min apart
cur.execute("""
    SELECT COUNT(*) FROM (
        SELECT code, substr(timestamp,1,10) as d,
               cast(substr(timestamp,12,2) as integer)*60 + cast(substr(timestamp,15,2) as integer) as mins,
               LEAD(cast(substr(timestamp,12,2) as integer)*60 + cast(substr(timestamp,15,2) as integer))
                   OVER (PARTITION BY code, substr(timestamp,1,10) ORDER BY timestamp) as next_mins
        FROM minute_bars
    ) WHERE next_mins IS NOT NULL AND next_mins - mins > 10
""")
gaps = cur.fetchone()[0]
gap_pct = gaps / max(total, 1) * 100
if gap_pct < 1:
    warn(f"{gaps} gaps > 10min between consecutive bars ({gap_pct:.2f}%) — may be lunch break")
elif gap_pct < 5:
    warn(f"{gaps} gaps > 10min ({gap_pct:.1f}%) — some stocks have sparse data")
else:
    bad(f"{gaps} gaps > 10min ({gap_pct:.1f}%) — significant data fragmentation")

# 12. Sample data from top stocks
print("\n  --- Sample data check ---")
for code in ["600519", "000001", "300750"]:
    cur.execute("""
        SELECT timestamp, open, high, low, close, volume
        FROM minute_bars WHERE code=? ORDER BY timestamp DESC LIMIT 3
    """, (code,))
    rows = cur.fetchall()
    name = {"600519": "贵州茅台", "000001": "平安银行", "300750": "宁德时代"}.get(code, code)
    if rows:
        ok(f"{code} ({name}): {len(rows)} latest bars")
        for r in rows:
            print(f"           {r[0]}  O:{r[1]:>8.2f} H:{r[2]:>8.2f} L:{r[3]:>8.2f} C:{r[4]:>8.2f} V:{r[5]:>10.0f}")
    else:
        bad(f"{code} ({name}): NO DATA")

conn.close()

print(f"\n{'='*55}")
total_checks = PASS + FAIL + WARN
print(f"  RESULT: {PASS} pass, {WARN} warn, {FAIL} fail ({total_checks} checks)")
if FAIL == 0:
    print("  VERDICT: DATA QUALITY GOOD")
else:
    print("  VERDICT: ISSUES FOUND — see [FAIL] above")
print("=" * 55)
