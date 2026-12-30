"""一次性实测: 逐日超额序列的自相关 ρ + 名义 t vs Newey-West t 的夸大倍数。

目的: 验证现有 factor_backtester._summ 的裸 t 是否因重叠窗口被系统性夸大,
     量化「报的 t」 vs 「真实 t」差多少。用完即删。
"""
import sys
sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
from src.agent import factor_backtester as fb
from src.agent import factor_library as fl


def newey_west_t(e: np.ndarray, L: int) -> tuple[float, float]:
    """Newey-West t 值 + 均值方差。L=滞后阶(Bartlett 权重 w_k=1-k/(L+1))。"""
    n = len(e)
    mu = float(e.mean())
    c = e - mu
    g0 = float(c @ c) / n
    s = g0
    for k in range(1, L + 1):
        gk = float(c[k:] @ c[:-k]) / n
        s += 2.0 * (1.0 - k / (L + 1.0)) * gk
    var_mean = s / n
    t = mu / np.sqrt(var_mean) if var_mean > 0 else 0.0
    return t, var_mean


def analyze(r, h: int, label: str):
    e = r["excess"].to_numpy(dtype=float)
    en = r["excess_net"].to_numpy(dtype=float)
    n = len(e)
    mu = float(e.mean())
    sd = float(e.std(ddof=1))
    t_naive = mu / sd * np.sqrt(n) if sd > 0 else 0.0

    # 自相关 1..h
    rho = [float(np.corrcoef(e[k:], e[:-k])[0, 1]) for k in range(1, h + 1)]
    rho_sum = sum(rho)

    # NW t (L=h) —— 重叠窗口下真实显著性
    t_nw, var_mean = newey_west_t(e, h)
    # 名义均值方差(裸 t 隐含的)
    var_naive = (sd * sd) / n
    infl = t_naive / t_nw if abs(t_nw) > 1e-12 else float("inf")
    n_eff_ratio = var_naive / var_mean if var_mean > 0 else float("inf")

    # 净超额(动态成本后)同样算一遍 —— gate2 用的序列
    mun = float(en.mean()); sdn = float(en.std(ddof=1))
    t_naive_net = mun / sdn * np.sqrt(n) if sdn > 0 else 0.0
    t_nw_net, _ = newey_west_t(en, h)
    infl_net = t_naive_net / t_nw_net if abs(t_nw_net) > 1e-12 else float("inf")

    print(f"\n===== {label}  (n={n}) =====")
    print(f"  名义 t(裸)      gross={t_naive:+.2f}   net={t_naive_net:+.2f}")
    print(f"  Newey-West t    gross={t_nw:+.2f}   net={t_nw_net:+.2f}")
    print(f"  夸大倍数        gross={infl:.2f}x     net={infl_net:.2f}x")
    print(f"  有效样本占比    n_eff/n = {n_eff_ratio:.3f}")
    print(f"  ρ1={rho[0]:+.2f} ρ2={rho[1]:+.2f} ρ3={rho[2]:+.2f} ρh={rho[-1]:+.2f}  Σρ(1..h)={rho_sum:+.2f}")
    return t_naive, t_nw, t_naive_net, t_nw_net, infl, infl_net, rho


def main():
    bt = fb.FactorBacktester()
    data = bt._data()
    df = data["df"]

    cases = [
        ("size", {}, "low", 5, "size @ h=5 (gate 判 FAIL, net_t=-1.24)"),
        ("size", {}, "low", 20, "size @ h=20 (gate 判 PASS, net_t=+7.14)"),
        ("dt_inst_net", {}, "high", 10, "dt_inst_net @ h=10 (最强因子, t=9.33)"),
    ]
    print("=" * 72)
    print("逐日超额序列: 重叠窗口自相关 → 裸 t 夸大倍数")
    print("=" * 72)
    rows = []
    for factor, params, direction, h, label in cases:
        since = fl.FACTORS[factor]["available_since"]
        fv = fl.compute_factor(df, factor, params)
        r, *_ = bt._backtest_series(df, fv, since, direction, 0.10, h)
        if len(r) == 0:
            print(f"\n{factor} @ h={h}: 无样本")
            continue
        res = analyze(r, h, label)
        rows.append((label, res))

    print("\n" + "=" * 72)
    print("结论速览(净超额, gate2 用的序列):")
    for label, (_, _, _, t_nw_net, _, infl_net, _) in rows:
        print(f"  {label:40s} 报的 net_t 应除以 {infl_net:.1f}")


if __name__ == "__main__":
    main()
