import urllib.request, json, sqlite3
from datetime import date, datetime, time

base = "http://127.0.0.1:8888"
today = str(date.today())

# 1. Daemon
d = json.loads(urllib.request.urlopen(f"{base}/api/daemon", timeout=5).read())
print(f"=== Daemon ===")
print(f"Status: {d['status']} | Scan: {d.get('last_scan')} | Trades: {d.get('trades_today',0)} | Signals: {d.get('signals_today',0)}")
print(f"Safe: {d.get('safe_mode')} | Panic: {d.get('panic_mode')} | Mode: {d.get('hunter_mode','?')}")

# 2. Time window
from src.agent.hunter_strategy import HunterStrategy
hs = HunterStrategy()
now = datetime.now().time()
print(f"\n=== Time Window ===")
print(f"Now: {now} | Mode: {hs.mode} | In window: {hs.is_trading_window(now)}")
print(f"Params: conf>={hs.params['min_confidence']:.0%} pos<={hs.params['max_positions']} size={hs.params['single_position_pct']:.0%}")

# 3. Hunter portfolio
p = json.loads(urllib.request.urlopen(f"{base}/api/portfolio?portfolio=main_paper", timeout=5).read())
print(f"\n=== Hunter (main_paper) ===")
print(f"Cash: {p['cash']:,.0f} | TV: {p['total_value']:,.0f} | Ret: {p['return_pct']:+.1f}% | Pos: {p['num_positions']}")

# 4. Today's trades
trades = json.loads(urllib.request.urlopen(f"{base}/api/trades", timeout=5).read())
ht = [t for t in trades if t.get('portfolio') == 'main_paper']
vt = [t for t in trades if t.get('portfolio') == 'portfolio_2']
print(f"\n=== Trades Today ===")
print(f"Hunter: {len(ht)} | Validator: {len(vt)}")
for t in ht:
    print(f"  {t['direction']} {t['symbol']} {t.get('name','')} @ {t['price']} x{t['quantity']} | {t.get('time','')}")
if not ht and d.get('signals_today',0) > 0:
    print(f"  (Signals generated but none executed — check confidence/limits)")

# 5. Activity pool
pool = hs.build_activity_pool(0)
print(f"\n=== Activity Pool ===")
print(f"Size: {len(pool)}")
if pool:
    print(f"Top10: {', '.join(pool[:10])}")

# 6. Recent signals from daemon memory
mem = json.loads(urllib.request.urlopen(f"{base}/api/memories", timeout=5).read())
signals = [m for m in mem if m.get('category') in ('trade_decision',)]
print(f"\n=== Recent Decision Memories ===")
for m in signals[:5]:
    print(f"  {m['content'][:150]}")

# 7. Check _check_all_stop_loss triggered?
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
recent_sells = c.execute(
    "SELECT symbol, direction, notes, executed_at FROM sim_trades t "
    "JOIN sim_orders o ON t.order_id=o.id "
    "WHERE t.direction='SELL' AND o.notes LIKE '%止损%' "
    "ORDER BY t.executed_at DESC LIMIT 5"
).fetchall()
if recent_sells:
    print(f"\n=== Recent Stop-Loss Sells ===")
    for s in recent_sells:
        print(f"  {s[0]} {s[1]} | {s[2]} | {s[3]}")
c.close()

# Summary
print(f"\n=== SUMMARY ===")
if hs.is_trading_window(now) and len(pool) > 0 and p['num_positions'] < hs.params['max_positions']:
    print("✅ Window open, pool ready, room for positions — Hunter should trade")
elif not hs.is_trading_window(now):
    print(f"❌ Outside trading window (next in {hs.next_window_in(now):.0f}s)")
elif len(pool) == 0:
    print("❌ Activity pool empty")
elif p['num_positions'] >= hs.params['max_positions']:
    print("❌ Position limit reached")
else:
    print("⚠️  Check daemon logs")
