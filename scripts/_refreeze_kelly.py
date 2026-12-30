"""#196 重冻结探针: 用修好的 shift(h) 代码重算 ma_filter_kelly 的诚实 expected 块。

口径与 _dsr_mafilter.py / _horizon_forward_prep.py / config 一致:
- sharpe_is = _eval["sharpe"](mean/std 日频重叠点估计, = tracker realized_is.sharpe)。
- sharpe(forward) = sharpe_is − SE, SE=sqrt((1+0.5SR²)/n_eff)(Lo2002)。
- deflation 在非重叠 per-bet(held[::h])上: n_eff/n_bets/sr_bet/skew/kurt/DSR@108/SR*(108)。
只打印, 不写任何库/账本。
"""
import sys
import math
import json
import numpy as np

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from src.agent import param_tuner as pt
from src.agent import regime_invariance as ri
from src.agent.factor_backtester import _deflated_sharpe, _n_eff, _norm_ppf

H = 20
TRIALS = 108
EMC = 0.5772156649015329


def moments(x):
    z = (x - x.mean()) / x.std(ddof=1)
    return float(np.mean(z ** 3)), float(np.mean(z ** 4))


def em(n_tr, sr_var):
    return math.sqrt(sr_var) * ((1.0 - EMC) * _norm_ppf(1.0 - 1.0 / n_tr)
                                + EMC * _norm_ppf(1.0 - 1.0 / (n_tr * math.e)))


net, dates, market, static = pt._backtest_factor("dt_inst_net", "high", H)
if not dates.is_monotonic_increasing:
    idx = np.argsort(dates.values)
    net = net[idx]
    dates = dates[idx]
inp = pt._prep_inputs(net, dates, market)


def full_block(label, overlays):
    w = np.ones(len(net))
    for name, p in overlays:
        w = w * pt._weight(name, float(p), inp)
    f = pt._eval(net, w, H)                      # sharpe/max_dd/t_nw/net + keep
    held = net[w > 0] * w[w > 0]
    held = held[~np.isnan(held)]
    n_eff = _n_eff(held, H)
    bets = held[::H]
    nb = len(bets)
    sr_bet = float(bets.mean() / bets.std(ddof=1)) if bets.std(ddof=1) > 0 else 0.0
    sk, ku = moments(bets)
    dsr = _deflated_sharpe(sr_bet, nb, sk, ku, TRIALS)
    sr_var = (1.0 - sk * sr_bet + (ku - 1.0) / 4.0 * sr_bet ** 2) / (nb - 1.0) if nb > 1 else 0.0
    sr_star = em(TRIALS, sr_var) if sr_var > 0 else None
    se = math.sqrt((1.0 + 0.5 * f["sharpe"] ** 2) / n_eff)
    fwd = f["sharpe"] - se
    block = {
        "sharpe": round(fwd, 4), "sharpe_is": round(f["sharpe"], 4),
        "t_nw": f["t_nw"], "net": f["net"], "maxDD": f["max_dd"], "keep": f["keep"],
        "deflation": {"n_eff": n_eff, "n_bets": nb, "sr_bet": round(sr_bet, 4),
                      "skew": round(sk, 3), "kurt": round(ku, 3),
                      "dsr_t108": round(dsr, 4) if dsr is not None else None,
                      "sr_star_t108": round(sr_star, 4) if sr_star is not None else None,
                      "method": "sharpe=forward=IS-1SE, SE=sqrt((1+0.5SR^2)/n_eff)(Lo2002); DSR=B&LP去膨胀概率P(trueSR>0)"},
    }
    print(f"\n=== {label} ===")
    print(json.dumps(block, ensure_ascii=False, indent=2))
    return block


full_block("dt_inst_net : ma_filter(115)", [("ma_filter", 115.0)])
full_block("dt_inst_net : ma_filter(115)×kelly(0.05)", [("ma_filter", 115.0), ("kelly", 0.05)])
