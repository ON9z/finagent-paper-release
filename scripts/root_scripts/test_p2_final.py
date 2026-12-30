import sys; sys.path.insert(0, ".")
print("=== Macro ===")
from src.data.macro import MacroMonitor
mm = MacroMonitor()
s = mm.get_macro_score(force=True)
print(f"  Sentiment: {s['sentiment']}  Score: {s['score']}  Multiplier: {s['position_multiplier']}")
for k, v in s["indicators"].items():
    print(f"    {k}: {v}")

print("\n=== Shareholder ===")
from src.data.shareholder import ShareholderMonitor
sm = ShareholderMonitor()
for sym in ["600519", "000001", "600276"]:
    r = sm.check_stock(sym, force=True)
    flags = r["risk_flags"]
    print(f"  {sym}: pledge={r['pledge_ratio']}% alerts={flags if flags else 'none'}")
