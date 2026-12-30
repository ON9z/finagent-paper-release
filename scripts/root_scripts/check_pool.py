import sqlite3

# Stock pool (top 50 by amount, excl ETFs/BJ)
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
pools = [r[0] for r in c.execute(
    "SELECT code FROM stock_daily "
    "WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
    "AND close>0 AND amount>10000000 "
    "AND code NOT LIKE '1%' AND code NOT LIKE '5%' AND code NOT LIKE '8%' "
    "AND code NOT LIKE '92%' "
    "ORDER BY amount DESC LIMIT 50"
).fetchall()]
print(f"Stock pool ({len(pools)}):")
for i in range(0, len(pools), 10):
    print(f"  {', '.join(pools[i:i+10])}")

# ETF pool (top 15)
etfs = [r[0] for r in c.execute(
    "SELECT code FROM stock_daily "
    "WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
    "AND close>0 AND amount>5000000 "
    "AND (code LIKE '51%' OR code LIKE '15%' OR code LIKE '58%') "
    "AND code NOT LIKE '511%' "
    "ORDER BY amount DESC LIMIT 15"
).fetchall()]
print(f"\nETF pool ({len(etfs)}):")
print(f"  {', '.join(etfs)}")
c.close()

# Surge capture (last 5 min, >2% intraday swing)
c2 = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
surge = [r[0] for r in c2.execute(
    "SELECT DISTINCT code FROM minute_bars "
    "WHERE timestamp >= datetime('now','-5 minutes') "
    "AND code NOT LIKE '8%' AND code NOT LIKE '4%' "
    "GROUP BY code HAVING (MAX(close)-MIN(close))/MIN(close)*100 > 2.0"
).fetchall()]
print(f"\nSurge capture ({len(surge)}):")
if surge:
    print(f"  {', '.join(surge[:20])}")
else:
    print(f"  (none in last 5 min)")
c2.close()

# Current positions (both accounts)
c3 = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
for pn, label in [("main_paper","Hunter"), ("portfolio_2","Validator")]:
    pf = c3.execute("SELECT id FROM sim_portfolios WHERE name=?", (pn,)).fetchone()
    if pf:
        pos = c3.execute(
            "SELECT p.symbol, s.name, p.total_qty FROM sim_positions p "
            "LEFT JOIN stocks s ON s.code=p.symbol "
            "WHERE p.portfolio_id=? AND p.total_qty>0", (pf[0],)
        ).fetchall()
        print(f"\n{label} positions ({len(pos)}):")
        for sym, name, qty in pos:
            print(f"  {sym} {name or '?'} qty={int(qty)}")
c3.close()
