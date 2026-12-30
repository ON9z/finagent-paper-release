"""Deep dive: why Hunter (main_paper) didn't trade today."""
import sys; sys.path.insert(0, r"C:/Users/<USER>\finagent")
from src.simulation.portfolio import PaperPortfolio
from src.simulation.paper_broker import PaperBroker
from src.agent.timing_engine import TimingEngine
from src.agent.market_adaptive import MarketAdaptive
from datetime import date, datetime, time

today = date.today()
now = datetime.now().time()

print("=" * 60)
print("1. Account Allocation Logic")
print("=" * 60)

# Check timing engine state
te = TimingEngine()
hunter_profile = te.get_profile("main_paper")
validator_profile = te.get_profile("portfolio_2")

print(f"Hunter max positions (market_adaptive):")
ma = MarketAdaptive()
for regime in ["WEAK_BULL", "WEAK_BEAR", "RANGING"]:
    thresholds = ma._sig_thresholds.get(regime, {})
    print(f"  {regime}: max_positions={thresholds.get('max_positions','?')}, "
          f"position_size_pct={thresholds.get('position_size_pct','?')}, "
          f"min_confidence={thresholds.get('min_confidence','?')}")

print(f"\nHunter profile:")
print(f"  entry_delay: {hunter_profile['entry_delay_minutes']}min")
print(f"  time_window: {hunter_profile['time_window']}")
print(f"  order_type:  {hunter_profile['entry_order_type']}")
print(f"  stop_loss:   {hunter_profile.get('stop_loss_delay_seconds',0)}s delay")

print(f"\nValidator profile:")
print(f"  entry_delay: {validator_profile['entry_delay_minutes']}min")
print(f"  time_window: {validator_profile['time_window']}")

# 2. Signal filtering analysis
print("\n" + "=" * 60)
print("2. Why Hunter's 4 signals weren't acted on")
print("=" * 60)
pf = PaperPortfolio(use_sqlite3=True, name="main_paper")
print(f"  Cash: {pf.cash:,.0f}")
print(f"  Total: {pf.total_value:,.0f}")
print(f"  Positions: {len(pf.get_active_positions())}")

# MIN_TRADE_VALUE check
MIN_TRADE_VALUE = 1100
print(f"\n  MIN_TRADE_VALUE: {MIN_TRADE_VALUE} CNY")
print(f"  Available cash: {pf.cash:,.0f}")
investable = pf.cash * 0.25  # 25% single position cap for small account
print(f"  Max single position (25%): {investable:,.0f}")

# Check if positions hit max
max_pos = ma._sig_thresholds.get("WEAK_BULL", {}).get("max_positions", 5)
print(f"  Max positions (WEAK_BULL): {max_pos}")
print(f"  Current positions: {len(pf.get_active_positions())}")
if len(pf.get_active_positions()) >= max_pos:
    print(f"  ⚠️  AT POSITION LIMIT — cannot open new positions!")
else:
    print(f"  Room for {max_pos - len(pf.get_active_positions())} more positions")

# 3. Check if Hunter is in cooldown
print("\n" + "=" * 60)
print("3. Cooldown & Timing Check")
print("=" * 60)
can_enter = te.can_enter("main_paper", {"symbol": "600276"}, now)
print(f"  can_enter(main_paper, 600276): {can_enter}")
can_enter2 = te.can_enter("main_paper", {"symbol": "601857"}, now)
print(f"  can_enter(main_paper, 601857): {can_enter2}")
can_enter3 = te.can_enter("portfolio_2", {"symbol": "600276"}, now)
print(f"  can_enter(portfolio_2, 600276): {can_enter3}")

# 4. Check noise filter
print("\n" + "=" * 60)
print("4. Noise Filter Check")
print("=" * 60)
from src.agent.daily_cycle import NoiseFilter
nf = NoiseFilter()
print(f"  Valid time now ({now}): {nf.is_valid_time(now)}")
print(f"  Valid at 10:30: {nf.is_valid_time(time(10,30))}")
print(f"  Valid at 14:30: {nf.is_valid_time(time(14,30))}")

# 5. Check today's daily cycle
print("\n" + "=" * 60)
print("5. Perturbation Status")
print("=" * 60)
from src.agent.daily_cycle import PerturbationEngine
pe = PerturbationEngine()
p = pe.draw_today()
print(f"  Today's perturbation: {p}")
params = pe.get_explorer_params()
print(f"  Explorer params: {params}")

# 6. Check daemon trading loop logic
print("\n" + "=" * 60)
print("6. Daemon Loop — Signal Flow")
print("=" * 60)
print("""
  Daemon scan (every 45-60s):
    1. Fetch quotes → ~500-750 stocks
    2. _scan_signals() → generates BUY/SELL signals
    3. For each signal:
       a. Check MIN_TRADE_VALUE (>=1100)       ← Hunter cash=21126: PASS
       b. Check fee_pct (<1%)                  ← PASS if trade > 1100
       c. Check T+1 for SELL                   ← Not relevant for BUY
       d. ETF bonus (30% boost)                ← Not ETF
       e. Position sizing                      ← 25% cap for small
       f. Check max positions                  ← ⚠️ 4/5: borderline
       g. Execute via PaperBroker → portfolio   ← Should work now after fixes
""")

print(f"\n7. CONCLUSION")
print("=" * 60)
pos_count = len(pf.get_active_positions())
if pos_count >= max_pos:
    print(f"  PRIMARY: Position limit reached ({pos_count}/{max_pos})")
elif pf.cash < MIN_TRADE_VALUE:
    print(f"  PRIMARY: Insufficient cash ({pf.cash:,.0f} < {MIN_TRADE_VALUE})")
elif not nf.is_valid_time(now):
    print(f"  PRIMARY: Not in valid trading window ({now})")
else:
    print(f"  No obvious blocker found.")
    print(f"  Most likely: signals were generated before server restart (13:21)")
    print(f"  and the original daemon state was lost. New daemon may need")
    print(f"  time to build up signal confidence before executing trades.")

pf.close()
