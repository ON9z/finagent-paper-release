"""Check Hunter (main_paper) status, signals, and active pool."""
import urllib.request, json, sqlite3
from datetime import date

today = str(date.today())
base = "http://127.0.0.1:8888"

# 1. Hunter portfolio
print("=" * 60)
print("1. Hunter Portfolio (main_paper)")
print("=" * 60)
try:
    d = json.loads(urllib.request.urlopen(f"{base}/api/portfolio?portfolio=main_paper", timeout=5).read())
    print(f"  Name:       {d.get('name','?')}")
    print(f"  Cash:       {d.get('cash',0):,.0f}")
    print(f"  Total Value:{d.get('total_value',0):,.0f}")
    print(f"  Return:     {d.get('return_pct',0):+.1f}%")
    print(f"  Positions:  {d.get('num_positions',0)}")
    print(f"  Turnover:   {d.get('turnover_pct',0):.0f}%")
    print(f"  Source:     {d.get('source','?')}")
    for p in d.get('positions', []):
        print(f"    {p['symbol']} {p.get('name','')}: qty={p['qty']} cost={p['cost']} price={p['price']} pnl={p.get('pnl_pct',0):+.1f}% value={p.get('value',0):,.0f}")
except Exception as e:
    print(f"  ERROR: {e}")

# 2. Daemon status (Hunter trades/signals)
print("\n" + "=" * 60)
print("2. Daemon Status")
print("=" * 60)
try:
    d = json.loads(urllib.request.urlopen(f"{base}/api/daemon", timeout=5).read())
    print(f"  Status:       {d.get('status','?')}")
    print(f"  Last Scan:    {d.get('last_scan','?')}")
    print(f"  Trades Today: {d.get('trades_today',0)}")
    print(f"  Signals Today:{d.get('signals_today',0)}")
    print(f"  Safe Mode:    {d.get('safe_mode',False)}")
    print(f"  Panic Mode:   {d.get('panic_mode',False)}")
except Exception as e:
    print(f"  ERROR: {e}")

# 3. Today's trades for both accounts
print("\n" + "=" * 60)
print("3. Today's Trades")
print("=" * 60)
try:
    trades = json.loads(urllib.request.urlopen(f"{base}/api/trades", timeout=5).read())
    print(f"  Total: {len(trades)}")
    hunter_trades = [t for t in trades if t.get('portfolio') == 'main_paper']
    validator_trades = [t for t in trades if t.get('portfolio') == 'portfolio_2']
    print(f"  Hunter:    {len(hunter_trades)} trades")
    for t in hunter_trades:
        print(f"    {t['direction']} {t['symbol']} {t.get('name','')} @ {t['price']} x{t['quantity']} | {t.get('time','')}")
    print(f"  Validator: {len(validator_trades)} trades")
    for t in validator_trades:
        print(f"    {t['direction']} {t['symbol']} {t.get('name','')} @ {t['price']} x{t['quantity']} | {t.get('time','')}")
except Exception as e:
    print(f"  ERROR: {e}")

# 4. Hunter positions from DB (active pool)
print("\n" + "=" * 60)
print("4. Hunter Active Positions (from DB)")
print("=" * 60)
try:
    conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    pf = conn.execute("SELECT id, name, cash, initial_capital FROM sim_portfolios WHERE name='main_paper'").fetchone()
    if pf:
        pid = pf[0]
        pos_rows = conn.execute(
            "SELECT p.symbol, p.total_qty, p.available_qty, p.avg_cost, p.current_price, "
            "p.market_value, p.unrealized_pnl, p.holding_days, s.name "
            "FROM sim_positions p LEFT JOIN stocks s ON s.code=p.symbol "
            "WHERE p.portfolio_id=? AND p.total_qty>0", (pid,)
        ).fetchall()
        print(f"  Portfolio: {pf[1]}  Cash: {pf[2]:,.0f}  Initial: {pf[3]:,.0f}")
        print(f"  Active positions: {len(pos_rows)}")
        for r in pos_rows:
            pnl = r[6] or 0
            pnl_pct = (pnl / (r[3]*r[4]) * 100) if r[3] and r[4] else 0
            print(f"    {r[0]} {r[8] or '?'}: qty={r[1]} avail={r[2]} cost={r[3]:.2f} "
                  f"price={r[4]:.2f} val={r[5]:,.0f} pnl={pnl_pct:+.1f}% hold={r[7]}d")
    conn.close()
except Exception as e:
    print(f"  ERROR: {e}")

# 5. Market signals (recent from daemon memory)
print("\n" + "=" * 60)
print("5. Market Signals & Observations")
print("=" * 60)
try:
    d = json.loads(urllib.request.urlopen(f"{base}/api/memories", timeout=5).read())
    for m in d:
        cat = m.get('category','')
        content = m.get('content','')[:150]
        print(f"  [{cat}] {content}")
except Exception as e:
    print(f"  ERROR: {e}")

# 6. Trading day check + regime
print("\n" + "=" * 60)
print("6. Trading Day & Regime")
print("=" * 60)
try:
    d = json.loads(urllib.request.urlopen(f"{base}/api/trading_day", timeout=5).read())
    print(f"  Is Trading: {d.get('is_trading_day')}")
    print(f"  Today:      {d.get('today')}")
    print(f"  Next Trade: {d.get('next_trading_day')}")
    print(f"  Source:     {d.get('source')}")
except Exception as e:
    print(f"  ERROR: {e}")

# 7. Check for any stop/halt conditions in daemon
print("\n" + "=" * 60)
print("7. Potential Blockers")
print("=" * 60)
try:
    d = json.loads(urllib.request.urlopen(f"{base}/api/dashboard", timeout=5).read())
    safe = d.get('safe_mode', {})
    print(f"  Safe Mode: {safe}")
    # Check if market is in lunch break (11:30-13:00)
    from datetime import datetime
    now = datetime.now().time()
    from datetime import time
    if time(11,30) <= now <= time(13,0):
        print(f"  ⚠️ 午休时间 ({now}) — 守护进程暂停交易")
    elif time(9,25) <= now <= time(15,0):
        print(f"  交易时段 ({now}) — 应正常运行")
    else:
        print(f"  非交易时段 ({now}) — 正常不交易")
except Exception as e:
    print(f"  ERROR: {e}")

print("\n" + "=" * 60)
print("Check Complete")
