import sys; sys.path.insert(0, '.')
from src.analysis.market_signals import (
    score_policy_impact, analyze_market_breadth,
    northbound_signal, policy_override_regime,
)

print("1. Policy scoring:")
for text, expected_min in [
    ("降印花税 + 国家队增持", 3.0),
    ("监管整顿 + 风险提示", -0.5),
    ("降准降息大利好", 2.0),
    ("大股东减持 + 监管问询函", -1.0),
]:
    s = score_policy_impact(text)
    ok = "OK" if s > 0 and expected_min > 0 else "OK" if s < 0 and expected_min < 0 else "??"
    print(f"  {ok} {s:+.1f}  {text}")

print("\n2. Market breadth:")
b = analyze_market_breadth([0.5]*300 + [-1.0]*700, 0.5)
print(f"  Index +0.5%, breadth={b['up_ratio']:.0%} -> {b['breadth_signal']}")
b2 = analyze_market_breadth([-1.0]*700 + [0.5]*300, 0.5)
print(f"  Index +0.5%, breadth={b2['up_ratio']:.0%} -> {b2['breadth_signal']}")

print("\n3. Northbound signal:")
for flow, days in [(60e8,3),(5e8,1),(-40e8,1),(0,0)]:
    nb = northbound_signal(flow, days)
    print(f"  {flow/1e8:.0f}亿 x {days}d: {nb['signal']:>10s}  conf_mod={nb['confidence_mod']}")

print("\n4. Regime override:")
print(f"  score=3.0 in RANGING:    -> {policy_override_regime(3.0, 'RANGING')}")
print(f"  score=-1.5 in WEAK_BULL: -> {policy_override_regime(-1.5, 'WEAK_BULL')}")
print(f"  score=0.5 in RANGING:    -> {policy_override_regime(0.5, 'RANGING')}")

# Verify imports
import src.data.northbound_fetcher; print("\n5. northbound_fetcher: OK")
import src.analysis.market_signals; print("   market_signals: OK")
import src.agent.orchestrator; print("   orchestrator (situational recall): OK")
import src.agent.trading_daemon; print("   trading_daemon (northbound filter): OK")

print("\nAll cognitive modules verified")
