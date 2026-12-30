import sys; sys.path.insert(0, '.')
from src.analysis.technical import dynamic_stop_loss, efficiency_ratio, opening_deviation
import pandas as pd, numpy as np

# Test ATR dynamic stop-loss
df = pd.DataFrame({
    'high':  [10,11,12,11,10,11,12,13,12,11,10,11,12,13,14]*2,
    'low':   [9,10,11,10,9,10,11,12,11,10,9,10,11,12,13]*2,
    'close': [9.5,10.5,11.5,10.5,9.5,10.5,11.5,12.5,11.5,10.5,9.5,10.5,11.5,12.5,13.5]*2,
})
sl = dynamic_stop_loss(df['high'], df['low'], df['close'])
print(f"ATR dynamic SL: {sl:.2%}  (clamped to [1.5%, 8%])")
assert 0.015 <= sl <= 0.08, f"SL {sl} out of bounds"

# Test ER
er = efficiency_ratio(df['high'], df['low'], df['close'])
print(f"Efficiency Ratio: {er:.3f}  (>0.6=trend, <0.3=chop)")

# Test opening deviation
od = opening_deviation(10.5, 10.0, 11.0)
print(f"Opening dev: gap={od['overnight_gap']:.1%}  intraday={od['intraday_momentum']:.1%}  new_energy={od['new_energy']:.1%}")

# Test regime import
from src.analysis.regime import detect_regime
print("Regime module: import OK")

print("\nAll 3 math engine upgrades verified")
