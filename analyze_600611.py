"""Analyze Hunter's heavy BUY of 600611 大众交通 and Validator's simultaneous SELL."""
import sqlite3, urllib.request, json
from datetime import date, datetime

today = str(date.today())
base = "http://127.0.0.1:8888"

print("=" * 60)
print("1. Hunter BUY 600611 — Signal Details")
print("=" * 60)

# Check daemon memories for 600611
d = json.loads(urllib.request.urlopen(f"{base}/api/memories", timeout=5).read())
for m in d:
    if '600611' in m.get('content', '') or '大众' in m.get('content', ''):
        print(f"  [{m['category']}] {m['content'][:200]}")

print("\n" + "=" * 60)
print("2. Validator auto-pruned 600611 at same time")
print("=" * 60)
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
# Validator's SELL
rows = c.execute("""
    SELECT o.notes, t.direction, t.quantity, t.price, t.amount, t.executed_at
    FROM sim_trades t JOIN sim_orders o ON t.order_id=o.id
    WHERE t.symbol='600611' AND o.notes LIKE '%auto_prune%'
    ORDER BY t.executed_at DESC LIMIT 5
""").fetchall()
for r in rows:
    print(f"  {r[1]} {r[2]}股 @ {r[3]} = {r[4]:,.0f} | {r[0]} | {r[5]}")

# Hunter's BUY
rows2 = c.execute("""
    SELECT o.notes, t.direction, t.quantity, t.price, t.amount, t.executed_at
    FROM sim_trades t JOIN sim_orders o ON t.order_id=o.id
    WHERE t.symbol='600611' AND t.direction='BUY' AND o.notes NOT LIKE '%auto_prune%'
    ORDER BY t.executed_at DESC LIMIT 5
""").fetchall()
print("\nHunter BUY:")
for r in rows2:
    print(f"  {r[1]} {r[2]}股 @ {r[3]} = {r[4]:,.0f} | {r[0]} | {r[5]}")

c.close()

print("\n" + "=" * 60)
print("3. 600611 大众交通 — Market Data")
print("=" * 60)
import sys; sys.path.insert(0, ".")
from src.data.sources.sina_client import SinaClient
sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
q = sc.get_stock_quotes(["600611"])
if q is not None and len(q) > 0:
    r = q.iloc[0]
    print(f"  Price: {r['price']} | Change: {r['change_pct']:+.2f}%")
    print(f"  Open: {r['open']} | High: {r['high']} | Low: {r['low']}")
    print(f"  Volume: {r['volume']:,.0f} | Amount: {r['amount']:,.0f}")

# Get daily data
daily = sc.get_stock_daily("600611", "20260801", today)
if daily is not None and len(daily) > 0:
    print(f"\n  Recent daily:")
    for _, r in daily.tail(5).iterrows():
        print(f"    {r['date']}: close={r['close']} chg={r.get('change_pct',0):+.2f}% vol={r.get('volume',0):,.0f}")

# Check stock info
c2 = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
info = c2.execute("SELECT code, name, industry_sw_l1, is_st FROM stocks WHERE code='600611'").fetchone()
if info:
    print(f"\n  Stock: {info[1]} | Industry: {info[2] or '未分类'} | ST: {info[3]}")
c2.close()

print("\n" + "=" * 60)
print("4. Cross-Account Conflict Analysis")
print("=" * 60)
print("""
  Validator: SELL 600611 15000股 (auto-prune, weakness=0.63)
  Hunter:    BUY  600611  2200股 (redeploy from freed cash)

  ⚠️  ANTI-HEDGING VIOLATION?
  - Validator sold (bearish on 600611)
  - Hunter bought (bullish on 600611)
  - Same stock, opposite directions → dual_portfolio.check_anti_hedging() should block
""")

# Check if anti-hedging was triggered
mem_anti = [m for m in d if 'anti_hedg' in m.get('content','').lower() or '对冲' in m.get('content','')]
if mem_anti:
    print("  Anti-hedging memory found:")
    for m in mem_anti:
        print(f"    {m['content'][:200]}")
else:
    print("  No anti-hedging memory found — check passed or not checked")

print("\n" + "=" * 60)
print("5. Position Sizing Analysis")
print("=" * 60)
buy_amount = 2200 * 5.48
print(f"  600611 BUY: {2200}股 @ 5.48 = {buy_amount:,.0f} CNY")
print(f"  Hunter TV: ~49,500 → position = {buy_amount/49500*100:.1f}% of portfolio")
print(f"  Defensive limit: 5% per position = {49500*0.05:,.0f} CNY")
print(f"  {buy_amount:,.0f} vs {49500*0.05:,.0f} → {'⚠️ OVER LIMIT' if buy_amount > 49500*0.05 else '✅ within limit'}")
