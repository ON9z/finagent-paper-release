"""#312 收口 V4.1: dt_inst_net 净卖/净买 构成控制分析。

问题(用户点2): 净卖 h20 会员效应 -1.384%/NW-t -5.62 是净买 -0.773%/-2.51 的 1.8倍/2.2倍,
是否来自已知风险暴露(ST/微盘/低流动性/困境) 而非独立信号?

方法:
  1. 构成表: 净卖(<0) vs 净买(>0) vs 可见(notna) 子集的 市值/ST率/流动性/前20日动量。
  2. Fama-MacBeth 回归(每日OLS→系数时间序列→NW-t):
     R1(within 活跃子集): fwd_ret(h20) ~ net_sell_d + log_mv + ST + log_amt + mom20, 参考=净买。
     R2(全宇宙): fwd_ret(h20) ~ net_sell_d + net_buy_d + log_mv + ST + log_amt + mom20, 参考=非活跃。

裁决: R1/R2 控市值/ST/流动性/动量后 net_sell 系数仍显著负 → 「机构买/卖分开建代理」立项;
      控后不显著 → 分开建代理价值低, 不立项(负alpha来自已知暴露, 非独立信号)。

用法: python scripts/_dtinstnet_composition_control.py  (前台, 加载~6min)
"""
from __future__ import annotations

import sqlite3
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import (
    FactorBacktester, _add_calendar_aligned_forward, _sellable_exit_close,
)
from src.agent import factor_library as fl


def nw_t(x: np.ndarray):
    """返回 (mean, sd, rho1, VIF, n_eff, t_nw)"""
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 30:
        return None
    mu = x.mean()
    sd = x.std(ddof=1)
    xc = x - mu
    rho = []
    for k in range(1, 21):
        den = np.sum(xc ** 2)
        rho.append(np.sum(xc[k:] * xc[:-k]) / den if den else 0.0)
    rho = np.array(rho)
    L = 20
    w = 1.0 - np.arange(1, L + 1) / (L + 1)
    VIF = 1.0 + 2.0 * np.sum(w * rho)
    n_eff = n / VIF
    t_nw = mu / (sd / np.sqrt(n_eff))
    return dict(n=n, mu=mu, sd=sd, rho1=rho[0], VIF=VIF, n_eff=n_eff, t_nw=t_nw)


def _is_st_name(name):
    if name is None:
        return False
    return name.startswith("ST") or name.startswith("*ST") or name.startswith("SST")


def _fm_regress(df, ycol, xcols, min_n=30):
    """Fama-MacBeth: 每日 OLS, 返回 {xcol: 系数序列}。df 已按需过滤。"""
    out = {c: [] for c in xcols}
    for date, sub in df.groupby("date", sort=False):
        if len(sub) < min_n:
            continue
        y = sub[ycol].to_numpy(dtype=float)
        X = np.column_stack([np.ones(len(sub))] + [sub[c].to_numpy(dtype=float) for c in xcols])
        try:
            beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        except np.linalg.LinAlgError:
            continue
        for c, b in zip(xcols, beta[1:]):
            out[c].append(b)
    return out


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    data = bt._data()
    df = data["df"].copy()
    print(f"[load] {len(df)} 行, {time.time()-t0:.0f}s", flush=True)

    since = fl.FACTORS["dt_inst_net"]["available_since"]
    df = df[df["date"] >= since].copy()
    df["dt_inst"] = fl.compute_factor(df, "dt_inst_net", {"days": 10}).values

    # join name(→ST) + industry from stocks (is_st 列从不填充, 用名字前缀)
    con = sqlite3.connect("<EXCLUDED_DATA_ROOT>/database/market_data.db")
    stk = pd.read_sql_query("SELECT code, name, industry_sw_l1 FROM stocks", con)
    con.close()
    df = df.merge(stk, on="code", how="left")
    df["is_st"] = df["name"].apply(_is_st_name).astype(float)

    # 控制变量
    df["log_mv"] = np.log(df["total_mv"].where(df["total_mv"] > 0))
    df["log_amt"] = np.log(df["amount"].where(df["amount"] > 0))
    df["mom20"] = df.groupby("code", sort=False)["close"].transform(
        lambda s: s / s.shift(20) - 1.0)

    # 前向收益 h20(单一 horizon, 快于 membership 3h×3口径)
    d = _add_calendar_aligned_forward(df, 20, 1)
    d["fwd_close"] = _sellable_exit_close(d, 20)
    d["fwd_ret"] = d["fwd_close"] / d["entry_open"] - 1.0

    net_buy = d["dt_inst"] > 0
    net_sell = d["dt_inst"] < 0
    visible = d["dt_inst"].notna()

    # ── 1. 构成表 ──
    print("\n== 构成表(净卖 vs 净买 vs 可见) ==")
    print(f"{'子集':10s} {'中位市值(亿)':>12s} {'ST率':>7s} {'中位成交额(万)':>13s} "
          f"{'mom20中位':>10s} {'覆盖':>7s}")
    for name, m in [("净买>0", net_buy), ("净卖<0", net_sell), ("可见notna", visible)]:
        sub = d[m]
        cov = m.groupby(d["date"]).mean().mean()
        med_mv = np.exp(sub["log_mv"].median()) / 1e4       # 万元→亿
        st_rate = sub["is_st"].mean()
        med_amt = np.exp(sub["log_amt"].median()) / 1e4     # 元→万
        med_mom = sub["mom20"].median()
        print(f"{name:10s} {med_mv:12.1f} {st_rate*100:7.1f}% {med_amt:13.0f} "
              f"{med_mom*100:10.2f}% {cov*100:7.2f}%")

    # 无控制基线: 净卖 − 净买 会员效应差
    base = (d[net_sell].groupby("date")["fwd_ret"].mean()
            - d[net_buy].groupby("date")["fwd_ret"].mean()).dropna()
    bs = nw_t(base.values)
    print("\n== 无控制基线(净卖 − 净买, h20) ==")
    if bs:
        print(f"  均值 {bs['mu']*100:+.3f}%  NW-t {bs['t_nw']:+.2f}  (n={bs['n']})")

    # ── 2. 回归 ──
    ok = d[d["log_mv"].notna() & d["log_amt"].notna() & d["mom20"].notna()
           & d["fwd_ret"].notna()].copy()
    ok["net_sell_d"] = (ok["dt_inst"] < 0).astype(float)
    ok["net_buy_d"] = (ok["dt_inst"] > 0).astype(float)

    controls = ["log_mv", "st_d", "log_amt", "mom20"]
    ok["st_d"] = ok["is_st"]

    # R1: within 活跃子集(参考=净买), net_sell + controls
    active = ok[ok["dt_inst"].notna()]
    r1 = _fm_regress(active, "fwd_ret", ["net_sell_d"] + controls)

    # R2: 全宇宙(参考=非活跃), net_sell + net_buy + controls
    r2 = _fm_regress(ok, "fwd_ret", ["net_sell_d", "net_buy_d"] + controls)

    def _show(title, res):
        print(f"\n== {title} ==")
        print(f"{'变量':12s} {'均值(×100)':>12s} {'NW-t':>8s} {'ρ1':>6s} {'N_eff':>7s} {'n':>6s}")
        for k, arr in res.items():
            s = nw_t(np.array(arr))
            if s is None:
                continue
            print(f"{k:12s} {s['mu']*100:12.3f} {s['t_nw']:8.2f} {s['rho1']:6.2f} "
                  f"{s['n_eff']:7.0f} {s['n']:6d}")

    _show("R1 within活跃(参考=净买): fwd_ret ~ net_sell + 市值+ST+流动性+动量", r1)
    _show("R2 全宇宙(参考=非活跃): fwd_ret ~ net_sell + net_buy + 市值+ST+流动性+动量", r2)

    print(f"\n[done] {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
