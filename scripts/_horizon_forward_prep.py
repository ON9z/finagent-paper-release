"""#4 准备: 算 dt_inst_net 在 h=10/20/60 的「裸 + ma_filter」IS 指标 + DSR 去膨胀, 供 config 新增条目用。

per-h ma_filter 窗口来自 09-08 horizon 探针记忆(115/115/349); 这里顺带复现验证。
"""
import sys
import numpy as np

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from src.agent import param_tuner as pt
from src.agent import regime_invariance as ri
from src.agent.factor_backtester import _deflated_sharpe, _n_eff

PARAMS = {10: 115.0, 20: 115.0, 60: 349.0}
TRIALS = 108


def moments(x):
    z = (x - x.mean()) / x.std(ddof=1)
    return float(np.mean(z ** 3)), float(np.mean(z ** 4))


for h in [10, 20, 60]:
    net, dates, market, static = pt._backtest_factor("dt_inst_net", "high", h)
    if not dates.is_monotonic_increasing:
        idx = np.argsort(dates.values)
        net = net[idx]
        dates = dates[idx]
    inp = pt._prep_inputs(net, dates, market)
    bare = pt._eval(net, np.ones(len(net)), h)
    w = pt._weight("ma_filter", PARAMS[h], inp)
    f = pt._eval(net, w, h)
    held = net[w > 0] * w[w > 0]
    held = held[~np.isnan(held)]
    n_eff = _n_eff(held, h)
    bets = held[::h]
    sr_bet = float(bets.mean() / bets.std(ddof=1)) if bets.std(ddof=1) > 0 else 0.0
    sk, ku = moments(bets)
    dsr = _deflated_sharpe(sr_bet, len(bets), sk, ku, TRIALS)
    se = np.sqrt((1.0 + 0.5 * f["sharpe"] ** 2) / n_eff)  # Lo(2002)
    fwd = f["sharpe"] - se
    print(f"\n=== h={h} (ma_filter win={PARAMS[h]}) ===")
    print(f"  裸:        sharpe={bare['sharpe']}  maxDD={bare['max_dd']}  net={bare['net']}  t_nw={bare['t_nw']}  keep={bare['keep']}")
    print(f"  ma_filter: sharpe={f['sharpe']}  maxDD={f['max_dd']}  net={f['net']}  t_nw={f['t_nw']}  keep={f['keep']}")
    print(f"  去膨胀:    n_eff={n_eff}  n_bets={len(bets)}  sr_bet={sr_bet:.4f}  skew={sk:+.2f}  kurt={ku:.2f}  "
          f"DSR@108={dsr}  SE={se:.4f}  forward={fwd:.4f}")
