"""一次性探针(spike): ma_filter 是「通用市场闸」还是「dt_inst_net 独有交互」。

对 5 个观察因子各自跑 P1 的回归分解(α, β1 residual beta, β2 gate 无条件效应, β3 交乘),
比较 β2 的 NW-t(vol标准化) 与系数(经济幅度)。ma_filter 是同一把市场闸(同一 market, 同一 115),
若它是通用市场闸 → 所有因子 β2 应同号显著; 若只 dt_inst_net 显著 → 因子特有 regime 交互。
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from src.agent import param_tuner as pt
from src.agent import regime_invariance as ri

H = 20
LAGS = H
FACTORS = [("dt_inst_net", "high"), ("size", "low"), ("analyst_upside", "high"),
           ("insider_net", "low"), ("smart_analyst", "high")]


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


rows = []
for name, direction in FACTORS:
    net, dates, market, static = pt._backtest_factor(name, direction, H)
    if len(net) < 100:
        print(f"### {name}: 样本不足({len(net)}), 跳过\n")
        continue
    if not dates.is_monotonic_increasing:
        idx = np.argsort(dates.values)
        net = net[idx]
        dates = dates[idx]
    inp = pt._prep_inputs(net, dates, market)
    w = pt._weight("ma_filter", 115.0, inp)

    raw = pt._eval(net, np.ones(len(net)), H)
    filt = pt._eval(net, w, H)

    m = market.reindex(dates, method="ffill")
    r_mkt_h = (m.shift(-H) / m - 1.0).values
    valid = ~np.isnan(net) & ~np.isnan(r_mkt_h)
    net_v = net[valid]
    w_v = w[valid]
    r_v = r_mkt_h[valid]
    n = len(net_v)
    on = w_v > 0.5
    off = ~on

    def nwt(x):
        return ri.newey_west_t(x, LAGS)[0] if len(x) >= 30 else float("nan")

    mean_on = float(net_v[on].mean())
    mean_off = float(net_v[off].mean())
    t_on = nwt(net_v[on])
    t_off = nwt(net_v[off])

    X = np.column_stack([r_v, w_v.astype(float), r_v * w_v.astype(float)])
    beta, t = nw_ols_t(net_v, X, LAGS)

    rows.append({
        "name": name, "dir": direction, "n": n,
        "on": int(on.sum()), "off": int(off.sum()),
        "sharpe_raw": raw["sharpe"], "sharpe_filt": filt["sharpe"],
        "mean_on": mean_on, "mean_off": mean_off, "t_on": t_on, "t_off": t_off,
        "b1": beta[1], "t1": t[1], "b2": beta[2], "t2": t[2],
        "b3": beta[3], "t3": t[3],
    })

    print(f"\n### {name} (dir={direction}, n={n}, gate on={int(on.sum())}/off={int(off.sum())})")
    print(f"  sharpe: 裸={raw['sharpe']} → ma_filter={filt['sharpe']}  "
          f"maxDD {raw['max_dd']}→{filt['max_dd']}")
    print(f"  条件均值: on={mean_on*100:+.3f}%/期(NW-t {t_on:+.2f})  "
          f"off={mean_off*100:+.3f}%/期(NW-t {t_off:+.2f})  diff={((mean_on-mean_off)*100):+.3f}")
    print(f"  回归: β1(r_mkt)={beta[1]*100:+.2f}%(t {t[1]:+.2f})  "
          f"β2(gate)={beta[2]*100:+.3f}%(t {t[2]:+.2f})  "
          f"β3(交乘)={beta[3]*100:+.2f}%(t {t[3]:+.2f})")

print("\n" + "=" * 72)
print("汇总: β2(gate 无条件效应) 跨因子对比 —— NW-t 是 vol 标准化后的显著性")
print("=" * 72)
print(f"{'factor':16} {'dir':5} {'n':>5} {'β2%/期':>9} {'NW-t':>7} {'β1_t':>6} {'β3_t':>6} "
      f"{'sharpe裸→滤':>16}")
for r in rows:
    print(f"{r['name']:16} {r['dir']:5} {r['n']:5} {r['b2']*100:9.3f} {r['t2']:7.2f} "
          f"{r['t1']:6.2f} {r['t3']:6.2f} {str(r['sharpe_raw'])+'→'+str(r['sharpe_filt']):>16}")
