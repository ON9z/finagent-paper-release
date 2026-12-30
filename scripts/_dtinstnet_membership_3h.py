"""#312 预注册前置: dt_inst_net 会员效应(活跃 vs 非活跃)三 horizon h∈{5,10,20} 实测。

判据(b)要求 h=5/10/20 会员效应同号(全负)。h=20 已实测 -1.19%/20日(NW-t -4.50),
但 h=5/10 顶尾正超额(U/J形)可能使 h=5 会员效应不为负甚至转正 —— 冻结前必须先量清,
否则冻结一条已违反的判据(批评③ proxy≠dimension, 不拿 h=20 外推三 horizon)。

每个 horizon 都算: 活跃 vs 非活跃日频均值差 + NW 自相关校正(N_eff) + NW-t + 检验力(年)。

用法: python scripts/_dtinstnet_membership_3h.py  (前台, 数据加载~5min)
"""
from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester, _add_calendar_aligned_forward, _sellable_exit_close
from src.agent import factor_library as fl


def nw_stats(x: np.ndarray, label: str):
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 30:
        print(f"=== {label}: 样本不足 n={n} ===")
        return
    mu = x.mean()
    sd = x.std(ddof=1)
    xc = x - mu
    rho = []
    for k in range(1, 21):
        den = np.sum(xc**2)
        rho.append(np.sum(xc[k:] * xc[:-k]) / den if den else 0.0)
    rho = np.array(rho)
    L = 20
    w = 1.0 - np.arange(1, L + 1) / (L + 1)
    VIF = 1.0 + 2.0 * np.sum(w * rho)
    n_eff = n / VIF
    t_naive = mu / (sd / np.sqrt(n))
    t_nw = mu / (sd / np.sqrt(n_eff))
    icir = mu / sd
    za, zb = 2.13, 0.842
    n_need = ((za + zb) / abs(icir)) ** 2
    days = n_need * VIF
    print(f"=== {label} ===\n"
          f"  n={n}  mean={mu*100:+.4f}%/期  sigma_daily={sd*100:.4f}%\n"
          f"  rho_1={rho[0]:.3f} rho_5={rho[4]:.3f} rho_10={rho[9]:.3f} mean(rho_6..20)={rho[5:].mean():.3f}\n"
          f"  VIF={VIF:.3f} N_eff={n_eff:.0f} t_naive={t_naive:.2f} t_nw={t_nw:.2f} ICIR_daily={icir:+.4f}\n"
          f"  N_eff_needed={n_need:.0f} -> 交易日={days:.0f} ≈ {days/244:.2f}年")


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    data = bt._data()
    df = data["df"].copy()
    print(f"[load] {len(df)} 行, {time.time()-t0:.0f}s", flush=True)

    since = fl.FACTORS["dt_inst_net"]["available_since"]
    df = df[df["date"] >= since].copy()
    dt_inst = fl.compute_factor(df, "dt_inst_net", {"days": 10})
    df["dt_inst"] = dt_inst.values

    for h in (5, 10, 20):
        d = _add_calendar_aligned_forward(df, h, 1)
        d["fwd_close"] = _sellable_exit_close(d, h)
        d["fwd_ret"] = d["fwd_close"] / d["entry_open"] - 1.0
        active = d["dt_inst"].notna()
        # 日频会员效应: 每日 活跃均值 - 非活跃均值
        ga = d[active].groupby("date")["fwd_ret"].mean()
        gi = d[~active].groupby("date")["fwd_ret"].mean()
        diff = (ga - gi).dropna()
        nw_stats(diff.values, f"会员效应 h={h} (活跃-非活跃)")
    print(f"[done] {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
