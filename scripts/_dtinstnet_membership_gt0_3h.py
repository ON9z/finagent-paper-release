"""#312 v2 预注册前置: dt_inst_net 会员效应(活跃 = dt_inst_net>0 净买入) 三 horizon + 重叠 + 增量 + 检验力。

修正上一轮 notna() 口径缺陷(批评③ proxy≠dimension):
  notna() = 近10日机构席位有任何活动(净买 OR 净卖), 不是「净买入」。
  构念是「机构龙虎榜净买入」, 活跃定义应为 dt_inst_net>0(净买入, 无参数)。
  inst_net>0 ⟺ dt_inst_net>0 (amount>0 恒成立)。

输出(供 #PR-002 v2 冻结):
  1. 活跃>0 覆盖分布
  2. 会员效应(活跃>0 vs 其余) h∈{5,10,20} + NW 校正 + 检验力(年)
  3. 重叠率(活跃>0 vs flow顶20) + 增量检验(独立部分)
  4. 慢漂移签名(逐日漂移) + 容差 ε 校验

用法: python scripts/_dtinstnet_membership_gt0_3h.py  (前台, 数据加载~5min)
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


def nw_stats(x: np.ndarray, label: str, per_day: bool = True):
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 30:
        print(f"=== {label}: 样本不足 n={n} ===")
        return None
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
    snr = mu / sd  # 日频信噪比(均值/标准差), 非 rank IC 的 ICIR
    za, zb = 2.13, 0.842  # k=3 单侧 Bonferroni + 80% power
    n_need = ((za + zb) / abs(snr)) ** 2
    days = n_need * VIF
    if per_day:
        unit = "/日"
        m = mu * 100
        s = sd * 100
    else:
        unit = "/期"
        m = mu * 100
        s = sd * 100
    print(f"=== {label} ===\n"
          f"  n={n}  mean={m:+.4f}%{unit}  std={s:.4f}%{unit}\n"
          f"  rho_1={rho[0]:.3f} rho_5={rho[4]:.3f} rho_10={rho[9]:.3f} mean(rho_6..20)={rho[5:].mean():.3f}\n"
          f"  VIF={VIF:.3f} N_eff={n_eff:.0f} SE={s/np.sqrt(n_eff):.4f}%{unit} "
          f"t_naive={t_naive:.2f} t_nw={t_nw:.2f} 信噪比={snr:+.4f}\n"
          f"  N_eff_needed(80%power,k=3单侧)={n_need:.0f} -> 交易日={days:.0f} ≈ {days/244:.2f}年")
    return dict(n=n, mu=mu, sd=sd, rho1=rho[0], rho5=rho[4], VIF=VIF, n_eff=n_eff,
                t_nw=t_nw, snr=snr, n_need=n_need, days=days)


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    data = bt._data()
    df = data["df"].copy()
    print(f"[load] {len(df)} 行, {time.time()-t0:.0f}s", flush=True)

    since = fl.FACTORS["dt_inst_net"]["available_since"]
    df = df[df["date"] >= since].copy()
    dt_inst = fl.compute_factor(df, "dt_inst_net", {"days": 10})
    flow = fl.compute_factor(df, "main_net_flow", {"days": 10})
    df["dt_inst"] = dt_inst.values
    df["flow"] = flow.values

    # 活跃定义: dt_inst_net > 0 (净买入)
    df["active_gt0"] = df["dt_inst"] > 0

    # 覆盖分布
    cov = df.groupby("date")["active_gt0"].mean()
    print(f"\n== 活跃>0 覆盖分布 ==\n"
          f"  均值={cov.mean()*100:.2f}%  中位={cov.median()*100:.2f}%  "
          f"p5={cov.quantile(0.05)*100:.2f}%  p95={cov.quantile(0.95)*100:.2f}%")

    # 会员效应: 活跃>0 vs 其余(净卖 + 无活动), 三 horizon
    rows = []
    for h in (5, 10, 20):
        d = _add_calendar_aligned_forward(df, h, 1)
        d["fwd_close"] = _sellable_exit_close(d, h)
        d["fwd_ret"] = d["fwd_close"] / d["entry_open"] - 1.0
        active = d["active_gt0"]
        ga = d[active].groupby("date")["fwd_ret"].mean()
        gi = d[~active].groupby("date")["fwd_ret"].mean()
        diff = (ga - gi).dropna()
        print(f"\n[会员效应 h={h} 活跃>0 vs 其余] 逐日漂移均值={diff.mean()/h*100:+.4f}%/日")
        nw_stats(diff.values, f"会员效应 h={h} (活跃>0 − 其余)", per_day=False)
        rows.append((h, ga, gi))
    h20_ga, h20_gi = rows[-1][1], rows[-1][2]

    # 重叠 + 增量 (h=20)
    print("\n== 重叠率(活跃>0 vs flow顶20) 与 增量检验(h=20) ==")
    ov_list, inc_ov, inc_nonov, n_act_list = [], [], [], []
    for d, g in df.groupby("date", sort=False):
        if len(g) < 30:
            continue
        act = g["active_gt0"]
        flow_ok = g["flow"].notna()
        A = set(g.index[act])
        B = set(g.index[flow_ok & (g["flow"].rank(pct=True, method="first") >= 0.8)])
        if len(A) < 3:
            continue
        ov_list.append(len(A & B) / max(len(A), 1))
        n_act_list.append(len(A))
        A_ov = A & B
        A_non = A - B
        inc_ov.append(len(A_ov))
        inc_nonov.append(len(A_non))
    ov = pd.Series(ov_list)
    print(f"  |活跃>0 ∩ flow顶20|/|活跃>0| = {ov.mean():.3f} (std {ov.std():.3f})")
    print(f"  活跃>0 日均股数 = {np.mean(n_act_list):.1f}  (∩flow顶20 {np.mean(inc_ov):.1f} / \\flow顶20 {np.mean(inc_nonov):.1f})")

    # 增量检验 h=20: 活跃>0 ∩ flow顶20 vs 活跃>0 \ flow顶20
    df20 = _add_calendar_aligned_forward(df, 20, 1)
    df20["fwd_close"] = _sellable_exit_close(df20, 20)
    df20["fwd_ret"] = df20["fwd_close"] / df20["entry_open"] - 1.0
    gi20 = df20[~df20["active_gt0"]].groupby("date")["fwd_ret"].mean()
    ser_ov, ser_non = {}, {}
    for d, g in df20.groupby("date", sort=False):
        act = g["active_gt0"]
        flow_ok = g["flow"].notna()
        A = set(g.index[act])
        B = set(g.index[flow_ok & (g["flow"].rank(pct=True, method="first") >= 0.8)])
        A_ov = A & B
        A_non = A - B
        if A_ov:
            ser_ov[d] = g.loc[list(A_ov), "fwd_ret"].mean()
        if A_non:
            ser_non[d] = g.loc[list(A_non), "fwd_ret"].mean()
    so = pd.Series(ser_ov)
    sn = pd.Series(ser_non)
    ov_eff = (so - gi20).dropna()
    non_eff = (sn - gi20).dropna()
    nw_stats(ov_eff.values, "增量 活跃>0∩flow顶20 − 其余 (重叠部分)", per_day=False)
    nw_stats(non_eff.values, "增量 活跃>0\\flow顶20 − 其余 (独立部分)", per_day=False)

    print(f"\n[done] {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
