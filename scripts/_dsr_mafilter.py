"""DSR + n_eff 去膨胀探针: 把 ma_filter(及 ma_filter×kelly) 的 IS sharpe 从膨胀值降成前向期望。

口径(与 factor_backtester / factor_pnl_tracker 对齐):
- daily series = net[mask]·w[mask] = 持仓期日频加权超额(重叠窗口, 与 config expected 同口径)。
- daily sharpe / t_nw / n_eff: 日频重叠序列的 Sharpe / NW-t / 有效样本数。
- DSR 在「非重叠 per-bet」(held[::h]) 上算: 每 h=20 天一个独立下注, n_bets 天然独立, 不再需要
  n_eff 校正。这是 B&LP 口径的「每下注 Sharpe」。
- n_trials 灵敏度: 1(单因子无搜索) / 12(12 干预族) / 108(12×9 网格) / 1000(组合搜索保守上界)。
- skew/kurt = mean(z^3) / mean(z^4)(raw, 正态 skew=0 kurt=3), 与 factor_backtester._summ 同口径。
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from src.agent import param_tuner as pt
from src.agent import regime_invariance as ri
from src.agent.factor_backtester import _deflated_sharpe, _n_eff

H = 20
LAGS = H
TRIALS = [1, 12, 108, 1000]


def moments(x: np.ndarray):
    z = (x - x.mean()) / x.std(ddof=1)
    return float(np.mean(z ** 3)), float(np.mean(z ** 4))


net, dates, market, static = pt._backtest_factor("dt_inst_net", "high", H)
if not dates.is_monotonic_increasing:
    idx = np.argsort(dates.values)
    net = net[idx]
    dates = dates[idx]
inp = pt._prep_inputs(net, dates, market)


def analyze(label, overlays):
    w = np.ones(len(net))
    for name, p in overlays:
        w = w * pt._weight(name, float(p), inp)
    mask = w > 0
    held = net[mask] * w[mask]
    held = held[~np.isnan(held)]
    n = len(held)
    daily_sharpe = float(held.mean() / held.std(ddof=1)) if held.std(ddof=1) > 0 else 0.0
    t_nw, _ = ri.newey_west_t(held, LAGS)  # 第二返回值是长程方差 var_mean, 非 naive-t
    n_eff = _n_eff(held, LAGS)

    bets = held[::H]                      # 非重叠 per-bet(独立下注)
    nb = len(bets)
    sr_bet = float(bets.mean() / bets.std(ddof=1)) if bets.std(ddof=1) > 0 else 0.0
    skew, kurt = moments(bets)

    print(f"\n=== {label} ===")
    print(f"  日频(重叠)序列: n={n}  daily sharpe={daily_sharpe:.4f}  "
          f"NW-t={t_nw:.3f}  n_eff={n_eff}  (n_eff/n={n_eff/n:.2%})")
    print(f"  非重叠 per-bet:  n_bets={nb}  sr_bet={sr_bet:.4f}  skew={skew:+.3f}  kurt={kurt:.3f}")
    print(f"  DSR 灵敏度(P(true SR > 0), 非重叠口径):")
    for T in TRIALS:
        dsr = _deflated_sharpe(sr_bet, nb, skew, kurt, T)
        dsr_s = "None" if dsr is None else f"{dsr:.4f}"
        print(f"    n_trials={T:>5}: DSR={dsr_s}")
    # expected_max(SR* 去膨胀门槛) 在 n_trials=108 时
    sr_var = (1.0 - skew * sr_bet + (kurt - 1.0) / 4.0 * sr_bet ** 2) / (nb - 1.0)
    if sr_var > 0:
        import math
        from src.agent.factor_backtester import _norm_ppf
        emc = 0.5772156649015329
        def em(n_tr):
            return math.sqrt(sr_var) * ((1.0 - emc) * _norm_ppf(1.0 - 1.0 / n_tr)
                                        + emc * _norm_ppf(1.0 - 1.0 / (n_tr * math.e)))
        print(f"  去膨胀门槛 SR*(期望极值): n_trials=12 → {em(12):.4f}, "
              f"108 → {em(108):.4f}, 1000 → {em(1000):.4f}")
        print(f"  去膨胀后超额 sharpe = sr_bet − SR*(108) = {sr_bet - em(108):+.4f}")
    return daily_sharpe, t_nw, n_eff, sr_bet, nb, skew, kurt


analyze("dt_inst_net : ma_filter(115)", [("ma_filter", 115.0)])
analyze("dt_inst_net : ma_filter(115)×kelly(0.05)", [("ma_filter", 115.0), ("kelly", 0.05)])
print("\n(裸因子对照)")
raw = pt._eval(net, np.ones(len(net)), H)
print(f"  dt_inst_net 裸: sharpe={raw['sharpe']} t_nw={raw['t_nw']}")
