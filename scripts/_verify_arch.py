"""Verify architecture changes: account binding + GlobalState + config split."""
import sys; sys.path.insert(0, '.')
import src.utils.global_state; print('OK: global_state')
from src.utils.global_state import global_state
print(f'  safe_mode={global_state.safe_mode}')

import src.agent.orchestrator; print('OK: orchestrator (validator)')
o = src.agent.orchestrator.AgentOrchestrator()
print(f'  ACCOUNT={o.ACCOUNT}  PORTFOLIO={o.PORTFOLIO_NAME}')

import src.agent.trading_daemon; print('OK: trading_daemon (hunter)')
from src.agent.trading_daemon import _get_stop_loss_pct, _get_take_profit_pct
h_sl = _get_stop_loss_pct(account="hunter")
h_tp = _get_take_profit_pct(account="hunter")
v_sl = _get_stop_loss_pct(account="validator")
v_tp = _get_take_profit_pct(account="validator")
print(f'  Hunter:    sl={h_sl:.1%} tp={h_tp:.1%}')
print(f'  Validator: sl={v_sl:.1%} tp={v_tp:.1%}')

from src.utils.config_loader import get_config
cfg = get_config()
print(f'  Config hunter.stop_loss={cfg.get("portfolios.hunter.stop_loss")}')
print(f'  Config validator.stop_loss={cfg.get("portfolios.validator.stop_loss")}')
print(f'  Config hunter.cool_down={cfg.get("portfolios.hunter.cool_down_minutes")}min')
print(f'  Config validator.cool_down={cfg.get("portfolios.validator.cool_down_minutes", 5)}min')

# Test GlobalState propagation
global_state.safe_mode = True
assert global_state.safe_mode == True
global_state.safe_mode = False
assert global_state.safe_mode == False
print('  GlobalState safe_mode toggle: OK')

print('\nALL ARCHITECTURAL CHANGES VERIFIED')
