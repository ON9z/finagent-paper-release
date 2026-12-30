import sys; sys.path.insert(0, '.')
import src.agent.trading_daemon
from src.agent.trading_daemon import _apply_crocodile_filter
from src.utils.global_state import global_state

for regime in ['STRONG_BEAR','WEAK_BEAR','RANGING','WEAK_BULL','STRONG_BULL']:
    global_state.current_regime = regime
    r = _apply_crocodile_filter('000001', 0.20)
    print(f'{regime:12s}  20% -> {r:.0%}')

print(f'Min clamp: {_apply_crocodile_filter("x", 0.01):.0%}')
print(f'Max clamp: {_apply_crocodile_filter("x", 0.30):.0%}')
print('Crocodile filter OK')
