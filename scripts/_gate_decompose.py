"""一次性探针(spike): ma_filter 对 dt_inst_net 的效果分解 —— 结构(β2) vs regime开关(β3)。

针对「跨因子套用 / 裸择时隔离」两缺陷的修正版检验。三个测试:
  1. 条件均值分解: E[net|gate=1] vs E[net|gate=0], NW-t(重叠窗口校正)。
  2. 逐年持续性: 改善是否跨子期稳定(替代马尔可夫转移矩阵 —— 后者测的是市场指数自身的
     MA 穿越频率, 与 dt_inst_net 无关, 不能区分「对因子结构」vs「市场属性」)。
  3. 回归分解(缺陷二修正): net = α + β1·r_mkt_h + β2·gate + β3·(r_mkt_h × gate) + ε,
     NW 校正。β2 显著=纯因子择时(结构); β3 显著=beta择时(regime开关)。

关键口径修正: net = excess_net = top_decile − 横截面均值 = 多空 spread(近似市场中性),
不是 beta=1 的长多组合。所以「裸指数择时」是错的对照; 这里对 spread 自身 + 其残差 beta 拆解。
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from src.agent import param_tuner as pt
from src.agent import regime_invariance as ri

H = 20
LAGS = H  # 重叠窗口 NW 滞后 >= 持有期 h

net, dates, market, static = pt._backtest_factor("dt_inst_net", "high", H)
if not dates.is_monotonic_increasing:
    idx = np.argsort(dates.values)
    net = net[idx]
    dates = dates[idx]
inp = pt._prep_inputs(net, dates, market)
w = pt._weight("ma_filter", 115.0, inp)

# sanity: 复现冻结 ma_filter 单独指标
ev = pt._eval(net, w, H)
print(f"[sanity] ma_filter(115) 单独: sharpe={ev['sharpe']} maxDD={ev['max_dd']} "
      f"net={ev['net']} t_nw={ev['t_nw']} keep={ev['keep']}")
print(f"  冻结预期: sharpe=0.5107 maxDD=0.0641 net=0.044815 keep=0.547\n")

# 市场 h 日前向收益(与 net 同窗口)
m = market.reindex(dates, method="ffill")
r_mkt_h = (m.shift(-H) / m - 1.0).values

valid = ~np.isnan(net) & ~np.isnan(r_mkt_h)
net_v = net[valid]
w_v = w[valid]
r_v = r_mkt_h[valid]
dates_v = dates[valid]
n = len(net_v)

on = w_v > 0.5
off = ~on
print(f"有效样本 n={n}  gate-on={int(on.sum())}  gate-off={int(off.sum())}")

# ── 1. 条件均值分解 ──
def summ(name, x):
    if len(x) < 30:
        return None
    t, _ = ri.newey_west_t(x, LAGS)
    return {"name": name, "n": len(x), "mean": float(x.mean()),
            "std": float(x.std(ddof=1)), "nw_t": round(float(t), 3)}

s_on = summ("gate=1(市场>MA115)", net_v[on])
s_off = summ("gate=0(市场<MA115)", net_v[off])
print("\n[1] 条件均值分解")
for s in (s_on, s_off):
    if s:
        print(f"  {s['name']}: n={s['n']} mean={s['mean']*100:.4f}%/期 "
              f"std={s['std']*100:.4f}% NW-t={s['nw_t']}")
if s_on and s_off:
    diff = net_v[on].mean() - net_v[off].mean()
    print(f"  → 条件均值差(gate on − off) = {diff*100:.4f}%/期")

# ── 2. 逐年持续性 ──
years = pd.Series(dates_v).dt.year.values
print("\n[2] 逐年持续性 (diff = mean_on − mean_off, %/期)")
for yr in sorted(set(years)):
    my = years == yr
    on_y = my & on
    off_y = my & off
    if on_y.sum() >= 20 and off_y.sum() >= 20:
        d = net_v[on_y].mean() - net_v[off_y].mean()
        print(f"  {yr}: on={int(on_y.sum())} off={int(off_y.sum())} diff={d*100:+.4f}")
    else:
        print(f"  {yr}: on={int(on_y.sum())} off={int(off_y.sum())} (样本不足, 跳过)")

# ── 3. 回归分解 ──
def nw_ols_t(y, X, lags=LAGS):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n = len(y)
    X1 = np.column_stack([np.ones(n), X])
    beta, *_ = np.linalg.lstsq(X1, y, rcond=None)
    resid = y - X1 @ beta
    p = X1.shape[1]
    S = np.zeros((p, p))
    for i in range(n):
        xi = X1[i] * resid[i]
        S += np.outer(xi, xi)
        for k in range(1, min(lags, n - 1 - i) + 1):
            wgt = 1.0 - k / (lags + 1.0)
            S += wgt * (np.outer(xi, X1[i + k] * resid[i + k])
                        + np.outer(X1[i + k] * resid[i + k], xi))
    XtX_inv = np.linalg.inv(X1.T @ X1)
    cov = XtX_inv @ S @ XtX_inv
    se = np.sqrt(np.diag(cov))
    return beta, beta / se

X = np.column_stack([r_v, w_v.astype(float), r_v * w_v.astype(float)])
beta, t = nw_ols_t(net_v, X, LAGS)
print("\n[3] 回归分解: net = α + β1·r_mkt_h + β2·gate + β3·(r_mkt_h × gate) + ε")
print(f"  α (截距)          = {beta[0]*100:+.4f}%/期  NW-t={t[0]:+.3f}")
for nm, b, tt in zip(["β1 r_mkt_h", "β2 gate", "β3 r_mkt_h×gate"], beta[1:], t[1:]):
    print(f"  {nm} = {b*100:+.4f}%/期  NW-t={tt:+.3f}")
