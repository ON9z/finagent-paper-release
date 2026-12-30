"""Audit zombie/empty bars in minute_bars.db."""
import sqlite3

conn = sqlite3.connect("<EXCLUDED_DATA_ROOT>/minute_bars.db")
total = conn.execute("SELECT COUNT(*) FROM minute_bars").fetchone()[0]

# Zombie: zero volume + flat price
zombie = conn.execute(
    "SELECT COUNT(*) FROM minute_bars WHERE volume=0 AND open=close AND close=high AND high=low"
).fetchone()[0]

# Zero volume only
zero_vol = conn.execute("SELECT COUNT(*) FROM minute_bars WHERE volume=0").fetchone()[0]

# Stale: very low volume and flat
stale = conn.execute(
    "SELECT COUNT(*) FROM minute_bars WHERE volume<10 AND open=close AND close=high"
).fetchone()[0]

# Lunch break (11:30-12:59)
lunch = conn.execute(
    "SELECT COUNT(*) FROM minute_bars WHERE substr(timestamp,12,5) BETWEEN '11:30' AND '12:59'"
).fetchone()[0]

# Pre-market auction (before 09:30)
auction = conn.execute(
    "SELECT COUNT(*) FROM minute_bars WHERE substr(timestamp,12,5) < '09:30'"
).fetchone()[0]

conn.close()

print(f"Total bars:      {total:>10,}")
print(f"Zombie (0vol,flat): {zombie:>8,}  ({zombie/total*100:.1f}%)")
print(f"Zero volume:        {zero_vol:>8,}  ({zero_vol/total*100:.1f}%)")
print(f"Stale (vol<10):     {stale:>8,}")
print(f"Lunch period:       {lunch:>8,}")
print(f"Pre-market auction: {auction:>8,}")
print(f"\nCleanable: {zombie:,} bars = {zombie*100/total:.1f}% of DB")
print(f"After cleanup: ~{total - zombie:,} bars ({508*(total-zombie)/total:.0f} MB est.)")
