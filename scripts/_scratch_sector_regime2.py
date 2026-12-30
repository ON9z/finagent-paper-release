# -*- coding: utf-8 -*-
"""板块因子 × 市场因素 regime 分面 + size 中性化(scratch v2)。

修正 v1 的 direction 缓存碰撞(param_tuner._backtest_factor 缓存键缺 direction)。
直接调 FactorBacktester._backtest_series, 对 4 个 factor×direction 各跑一次 neutralize='size',
回答两个问题:
  1) 板块因子是否 regime 依赖(MA200 牛熊 + 回撤深度分层)?
  2) 其 alpha 是否 size β 马甲(中性化后是否缩水/翻号)?
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import factor_backtester as fb
from src.agent import factor_library as fl
from src.agent import regime_invariance as ri
from src.agent import param_tuner as pt

H = 20
CASES = [
    ("sector_ret", "high"),
    ("sector_ret", "low"),
    ("sector_rel_ret", "high"),
    ("sector_rel_ret", "low"),
]


def _bucket(v, mask):
    v = np.asarray(v, dtype=float)[np.asarray(mask, dtype=bool)]
    v = v[~np.isnan(v)]
    if len(v) < 20:
        return None
    return {
        "n": int(len(v)),
        "mean%": 100 * v.mean(),
        "pos%": 100 * (v > 0).mean(),
        "ir": v.mean() / v.std() if v.std() > 1e-12 else np.nan,
    }


bt = fb.FactorBacktester(horizon=H)
df = bt._data()["df"]
market = pt._load_market()
print(f"df 行数={len(df)} market 行数={len(market)}", flush=True)

for factor, direction in CASES:
    since = fl.FACTORS[factor]["available_since"]
    fv = fl.compute_factor(df, factor, None)
    r, raw, audit, contract = bt._backtest_series(df, fv, since, direction, 0.10, H, neutralize="size")

    dates = pd.to_datetime(r["date"])
    net = r["excess_net"].values
    net_n = r["excess_net_neutral"].values if "excess_net_neutral" in r else np.full(len(net), np.nan)

    bull = ri.ma200_regime(dates, market) == "bull"
    m_prev = market.reindex(dates, method="ffill").shift(1)
    peak = market.rolling(250, min_periods=1).max().shift(1).reindex(dates)
    dd = (m_prev / peak - 1.0).fillna(0.0).values
    dd_reg = pt._regime_labels(dd)

    print(f"\n=== {factor} [{direction}] h={H} ===  (size 中性化列在括号内)", flush=True)
    print(f"  全样本 raw: n={int((~np.isnan(net)).sum())} mean={100*np.nanmean(net):+.3f}%  |  size中性: mean={100*np.nanmean(net_n):+.3f}%", flush=True)

    for lbl, m in [("bull", bull), ("bear", ~bull)]:
        b = _bucket(net, m)
        bn = _bucket(net_n, m)
        bstr = f"n={b['n']:4d} mean={b['mean%']:+.3f}% pos={b['pos%']:3.0f}% ir={b['ir']:+.3f}" if b else "样本不足"
        nstr = f"mean={bn['mean%']:+.3f}% ir={bn['ir']:+.3f}" if bn else "样本不足"
        print(f"  MA200 {lbl:4s}: {bstr}   | size中性 {nstr}", flush=True)

    for lbl, k in [("危机", 0), ("调整", 1), ("高位", 2)]:
        b = _bucket(net, dd_reg == k)
        bn = _bucket(net_n, dd_reg == k)
        bstr = f"n={b['n']:4d} mean={b['mean%']:+.3f}% pos={b['pos%']:3.0f}% ir={b['ir']:+.3f}" if b else "样本不足"
        nstr = f"mean={bn['mean%']:+.3f}% ir={bn['ir']:+.3f}" if bn else "样本不足"
        print(f"  回撤 {lbl:4s}: {bstr}   | size中性 {nstr}", flush=True)
