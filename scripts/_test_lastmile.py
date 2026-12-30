"""Verify last-mile upgrades: slippage, strategy decay, panic mode."""
import sys; sys.path.insert(0, '.')

# 1. Slippage
from src.simulation.paper_broker import PaperBroker
pb = PaperBroker(portfolio_name="main_paper")
slip = pb._get_slippage_penalty("000001", 1000, 10.0, "BUY")
print(f"1. Slippage for Hunter 000001 x1000: {slip:.4f} ({slip*100:.2f}%)")
pb2 = PaperBroker(portfolio_name="portfolio_2")
slip2 = pb2._get_slippage_penalty("000001", 1000, 10.0, "BUY")
print(f"   Slippage for Validator 000001 x1000: {slip2:.4f} ({slip2*100:.2f}%)")
assert slip >= 0.001, "Hunter base slippage too low"
print("   OK: Slippage model")

# 2. Strategy decay
from src.agent.strategist import Strategist
s = Strategist()
orig = dict(s._strategy_weights)
perf = {"momentum": 0.5, "mean_reversion": -0.3, "value_investing": 0.2,
        "trend_following": 1.2, "risk_control": -0.1}
new_w = s.decay_weights(perf, benchmark_sharpe=0.0)
print(f"2. Strategy decay applied")
for k in sorted(new_w):
    delta = new_w[k] - orig.get(k, 1.0)
    print(f"   {k:20s}: {orig.get(k,1.0):.3f} → {new_w[k]:.3f} ({delta:+.3f})")
assert new_w["trend_following"] > orig.get("trend_following", 1), "Winner should gain weight"
assert new_w["mean_reversion"] < orig.get("mean_reversion", 1), "Loser should lose weight"
print("   OK: Strategy decay")

# 3. Panic mode
from src.utils.global_state import global_state
assert not global_state.panic_mode
from src.agent.risk_manager import RiskManager
# Test with no real data — should return non-panic
result = RiskManager.check_market_breadth()
print(f"3. Market breadth: up_ratio={result['up_ratio']:.1%} panic={result['panic']}")
assert 'up_ratio' in result
print("   OK: Panic mode check")

global_state.panic_mode = False
print("\nAll 3 last-mile upgrades verified")
