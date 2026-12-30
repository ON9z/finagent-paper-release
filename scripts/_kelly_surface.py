"""#3 kelly 参数面: 平台还是尖峰。

对每个 horizon h, 固定 ma_filter(窗口 per-h), 扫 kelly 参数 p, 看 sharpe/maxDD/net
随 p 的曲线是「平台」(宽平区间稳健=有效) 还是「尖峰」(单一窄峰+跨h漂移=过拟合)。

kelly 语义(param_tuner._weight): w = clip(p * roll_mean/roll_var, 0, 2)
  = p × 因子自身近60日 sharpe 代理(已 shift(1) 无前视), 上限钳 2(即最多 2 倍杠杆)。
  注意: 若 ratio 大, p 稍大即触 2.0 顶 → kelly≈常数杠杆, p 只影响「何时离顶」。
"""
import sys
import numpy as np

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from src.agent import param_tuner as pt

MA_WIN = {10: 115.0, 20: 115.0, 60: 349.0}
# 对数步进, 覆盖 horizon 探针发现的最优点(2.0/0.05/0.54)附近
KELLY_GRID = [0.005, 0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 0.18, 0.25, 0.35,
              0.5, 0.7, 1.0, 1.4, 2.0, 2.8, 4.0]


def load(h):
    net, dates, market, _ = pt._backtest_factor("dt_inst_net", "high", h)
    if not dates.is_monotonic_increasing:
        idx = np.argsort(dates.values)
        net, dates = net[idx], dates[idx]
    return net, dates, market


def flatness_width(ps, sharpes, frac=0.05):
    """峰值 sharpe − frac 以内的 p 区间宽度(log10 跨度)。宽=平台, 窄=尖峰。"""
    s = np.asarray(sharpes, dtype=float)
    smax = s.max()
    mask = s >= (smax - frac)
    ps = np.asarray(ps, dtype=float)
    in_band = ps[mask]
    if len(in_band) < 2:
        return 0.0, smax
    return float(np.log10(in_band.max()) - np.log10(in_band.min())), smax


for h in [10, 20, 60]:
    net, dates, market = load(h)
    inp = pt._prep_inputs(net, dates, market)
    w_ma = pt._weight("ma_filter", MA_WIN[h], inp)
    e_ma = pt._eval(net, w_ma, h)
    print(f"\n=== h={h}  (ma_filter win={MA_WIN[h]}, ma_filter-only sharpe={e_ma['sharpe']} maxDD={e_ma['max_dd']}) ===")
    print(f"{'kelly_p':>8} {'sharpe':>8} {'maxDD':>8} {'net':>10} {'keep':>6}  {'kelly-alone sharpe':>18}")
    rows = []
    for p in KELLY_GRID:
        w_k = pt._weight("kelly", p, inp)
        w_combo = w_ma * w_k
        e = pt._eval(net, w_combo, h)
        e_konly = pt._eval(net, w_k, h)
        rows.append((p, e["sharpe"] if e["sharpe"] is not None else float("nan"),
                     e["max_dd"], e["net"], e["keep"]))
        print(f"{p:>8} {e['sharpe'] if e['sharpe'] is not None else 'NA':>8} {e['max_dd']:>8} "
              f"{e['net']:>10} {e['keep']:>6}  {e_konly['sharpe'] if e_konly['sharpe'] is not None else 'NA':>18}")
    ps = [r[0] for r in rows]
    ss = [r[1] for r in rows]
    width, smax = flatness_width(ps, ss, frac=0.05)
    pmax = ps[int(np.argmax(np.array(ss, dtype=float)))]
    dds = [r[2] for r in rows]
    # maxDD 随 kelly 的单调性: 是否每个 p 都放大回撤
    dd_ma = e_ma["max_dd"]
    n_worse = sum(1 for d in dds if d > dd_ma + 0.005)
    print(f"  → 峰值 p*={pmax} sharpe_max={smax:.4f} | 平台宽度(log10,±0.05sharpe)={width:.2f}"
          f" | maxDD 比 ma_filter-only 更差的网格点={n_worse}/{len(dds)}")
