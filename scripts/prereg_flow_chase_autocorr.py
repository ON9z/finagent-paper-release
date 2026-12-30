"""资金流追高 — 每日 rank IC 自相关 + NW 有效样本(补 #311 检验力缺口)。

用户 V4.1flash round-5 抓到的矛盾: N_eff=48 与「IC 自相关≈0」冲突。若自相关≈0, 有效独立观察=
每日 IC(≈2598 个), 检验力只需 ~48 个「每日」观察≈2.3 月, 而非我错乘 horizon 的 956 天。

本脚本直接算「每日」(非 STEP 采样) rank IC 序列的自相关 ρ_k + Bartlett-kernel NW 长期方差,
报: 每日σ / ρ_1..ρ_20 / 方差膨胀因子 / 有效独立数 N_eff / 检验力所需「交易日」(不再 ×horizon)。

只读 money_flow_daily + stock_daily_qfq, 轻活前台跑。
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from src.agent import factor_library as fl

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
HORIZON = 20
MAX_LAG = 20

Z_CRIT = 2.128   # 单侧, k=3, α=0.05
Z_POW = 0.8416   # power 80%


def _daily_ics(df: pd.DataFrame, col: str, dates: list[str]) -> np.ndarray:
    ics = []
    for d in dates:
        g = df[df["date"] == d][[col, "fwd"]].dropna()
        if len(g) < 200:
            ics.append(np.nan)
            continue
        ics.append(g[col].corr(g["fwd"], method="spearman"))
    return np.array(ics)


def _nw(ics: np.ndarray, max_lag: int) -> dict:
    """Bartlett-kernel Newey-West: 有效独立数 = n / (1 + 2Σ w_k ρ_k)。"""
    x = ics - ics.mean()
    var = float((x * x).mean())
    infl = 1.0
    rhos = {}
    for k in range(1, max_lag + 1):
        rho = float((x[:-k] * x[k:]).mean() / var) if var > 0 else 0.0
        w = 1.0 - k / (max_lag + 1)
        infl += 2.0 * w * rho
        rhos[k] = rho
    return {"infl": max(infl, 1.0), "rhos": rhos}


def main() -> None:
    c = sqlite3.connect(DB)
    mf = pd.read_sql_query(
        "SELECT symbol AS code, date, main_net, super_large FROM money_flow_daily "
        "WHERE main_net IS NOT NULL OR super_large IS NOT NULL", c)
    fwd = pd.read_sql_query(
        "SELECT code, date, close FROM stock_daily_qfq WHERE date >= '2016-01-01'", c)
    c.close()

    mf = mf.sort_values(["code", "date"]).reset_index(drop=True)
    for name, days in (("main_net_flow", 10), ("super_large_flow", 10)):
        mf[f"{name}_{days}"] = fl.compute_factor(mf, name, {"days": days})
    fwd = fwd.sort_values(["code", "date"])
    fwd["fwd"] = fwd.groupby("code")["close"].shift(-HORIZON) / fwd["close"] - 1

    df = mf.merge(fwd[["code", "date", "fwd"]], on=["code", "date"], how="inner")
    dates = sorted(df["date"].unique())
    print(f"合并 {len(df)} 行, {len(dates)} 交易日")

    for col in ("main_net_flow_10", "super_large_flow_10"):
        ics = _daily_ics(df, col, dates)
        valid = ics[~np.isnan(ics)]
        n = len(valid)
        mean = valid.mean()
        sigma = valid.std(ddof=1)
        icir = mean / sigma if sigma > 0 else 0.0
        nw = _nw(valid, MAX_LAG)
        n_eff = n / nw["infl"]
        t_nw = icir * np.sqrt(n_eff)
        # 检验力: 需 N_power 个「每日独立」观察; 换算交易日(不再 ×horizon)
        n_power = ((Z_CRIT + Z_POW) / abs(icir)) ** 2
        days = n_power * nw["infl"]  # 每日自相关轻微膨胀, 乘回
        print(f"\n=== {col} (每日 IC, n={n}) ===")
        print(f"  mean_IC={mean:+.4f}  σ_daily={sigma:.4f}  ICIR={icir:+.3f}  t_raw={icir*np.sqrt(n):+.2f}")
        print(f"  ρ_1..ρ_5 = " + ", ".join(f"{nw['rhos'][k]:+.3f}" for k in range(1, 6)))
        print(f"  ρ_6..ρ_20 均值 = {np.mean([nw['rhos'][k] for k in range(6, 21)]):+.3f}")
        print(f"  NW 方差膨胀因子 = {nw['infl']:.3f}  → 有效独立数 N_eff = {n_eff:.0f} (≈ {n_eff/243:.1f} 年存量)")
        print(f"  NW t(全样本) = {t_nw:+.2f}")
        print(f"  检验力所需独立观察 N_power = {n_power:.0f} → 交易日 ≈ {days:.0f} (≈ {days/243:.2f} 年 ≈ {days/21.5:.1f} 月)")


if __name__ == "__main__":
    main()
