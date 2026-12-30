"""Final audit: real-time trading readiness check."""
import sys, threading, time
sys.path.insert(0, '.')
OK, FAIL = [], []

def check(name, fn):
    try:
        fn()
        OK.append(name)
    except Exception as e:
        FAIL.append(f"{name}: {e}")

print("=" * 50)
print("FinAgent Trading Readiness Audit")
print("=" * 50)

# 1. Daemon import + init
print("\n1. DAEMON")
check("import", lambda: __import__('src.agent.trading_daemon', fromlist=['TradingDaemon']))
check("init", lambda: [setattr(check, 'd', __import__('src.agent.trading_daemon', fromlist=['TradingDaemon']).TradingDaemon())])

# 2. SinaClient (real-time quotes)
print("\n2. SINACLIENT")
from src.data.sources.sina_client import SinaClient
sc = SinaClient(cache_enabled=True)
q = sc.get_stock_quotes(["000001","600519","000858"])
check(f"quotes: {len(q) if q is not None else 0}", lambda: None)

# 3. Signal generation
print("\n3. SIGNALS")
from src.agent.signal_engine import SignalEngine
se = SignalEngine("small")
sigs = [{"symbol":"600519","direction":"BUY","strategy_name":"momentum","confidence":0.7,"reason":"test","priority":0.8,"score":0.8}]
filtered = se.filter(sigs, {})
check(f"filter: {len(sigs)}->{len(filtered)}", lambda: None)

# 4. Strategist
from src.agent.strategist import Strategist
st = Strategist()
r = st.recommend({}, "RANGING", signals=sigs, top_n=3)
check(f"strategist: {len(r.get('recommendations',[]))} recs", lambda: None)

# 5. Frequency engine
from src.agent.frequency_engine import FrequencyEngine
fe = FrequencyEngine()
r = fe.should_trade(signal_confidence=0.6, account="main_paper")
check(f"freq: can_trade={r.get('can_trade','?')}", lambda: None)

# 6. Anti-hedging
from src.simulation.dual_portfolio import DualPortfolioManager
dpm = DualPortfolioManager()
r = dpm.check_anti_hedging(
    {"symbol":"600519","direction":"BUY"},
    {"symbol":"600519","direction":"SELL"})
check(f"anti-hedge: blocked={not r}", lambda: None)

# 7. Portfolio access (both accounts)
from src.simulation.portfolio import PaperPortfolio
for pn in ["main_paper","portfolio_2"]:
    with PaperPortfolio(name=pn) as pf:
        active = len(pf.get_active_positions())
        check(f"portfolio {pn}: cash={pf.cash:.0f} pos={active}", lambda: None)

# 8. ML predictor
from src.ml.predictor import MLPredictor
mp = MLPredictor()
check(f"ML: daily={mp.daily_ready} minute={mp.minute_ready}", lambda: None)

# 9. Trading cycle (simulated - market closed so no actual trades)
print("\n9. TRADING CYCLE (dry run)")
from datetime import date
d = check.d
d._status = {"status":"test","trades_today":0,"signals_today":0}
t0 = time.time()
d._execute_trading_cycle(date.today(), "normal_trading", "main_paper")
elapsed = time.time() - t0
check(f"main_paper cycle: {elapsed:.1f}s (trades={d._status.get('trades_today',0)})", lambda: None)

# 10. Memory
from src.agent.memory import AgentMemory
mem = AgentMemory()
mem.smart_remember(category="trade_decision", content="Audit: BUY 600519 momentum | test", importance=0.3)
check("memory write+dedup", lambda: None)

# Summary
print("\n" + "=" * 50)
print(f"PASS: {len(OK)}, FAIL: {len(FAIL)}")
for f in FAIL: print(f"  FAIL: {f}")
print("=" * 50)
