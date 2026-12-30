"""资金流追高 3 冻结构念预注册前置 — 实测 σ/ICIR 供检验力估算(⚠️4)。

对 3 冻结构念 (main_net_flow_10 / super_large_flow_10 / moneyflow_surge_20) 算每日 rank IC
(因子值 t 日 vs 未来 20 日收益横截面 Spearman), 每 5 交易日采样(降 4x 重叠), 报 mean/σ/ICIR,
再按单侧 Bonferroni k=3 / power 80% 反推 N_eff → 所需交易日 → 年限。

只读 money_flow_daily + stock_daily_qfq, 轻活, 前台跑。
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from src.agent import factor_library as fl

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
HORIZON = 20
STEP = 5

# 3 冻结构念(与预注册一致)
FREEZE = [("main_net_flow", 10), ("super_large_flow", 10), ("moneyflow_surge", 20)]

# 标准正态分位数(无 erfinv): 单侧 α/k=0.0167 → z=2.128; power 80% → z=0.8416
Z_CRIT = 2.128   # 单侧, k=3, α=0.05
Z_POW = 0.8416   # power 80%


def main() -> None:
    c = sqlite3.connect(DB)
    mf = pd.read_sql_query(
        "SELECT symbol AS code, date, main_net, super_large FROM money_flow_daily "
        "WHERE main_net IS NOT NULL OR super_large IS NOT NULL", c)
    fwd = pd.read_sql_query(
        "SELECT code, date, close FROM stock_daily_qfq WHERE date >= '2016-01-01'", c)
    c.close()

    mf = mf.sort_values(["code", "date"]).reset_index(drop=True)
    for name, days in FREEZE:
        col = f"{name}_{days}"
        mf[col] = fl.compute_factor(mf, name, {"days": days})

    fwd = fwd.sort_values(["code", "date"])
    fwd["fwd"] = fwd.groupby("code")["close"].shift(-HORIZON) / fwd["close"] - 1

    cols = [f"{n}_{d}" for n, d in FREEZE]
    df = mf.merge(fwd[["code", "date", "fwd"]], on=["code", "date"], how="inner")
    print(f"合并 {len(df)} 行, {df['date'].nunique()} 交易日, {df['code'].nunique()} 只")

    # 双口径: STEP=5(重叠, naive σ) vs STEP=20(非重叠, 真实独立 σ)
    results: dict[int, dict[str, dict]] = {}
    for step in (5, 20):
        dates = sorted(df["date"].unique())[::step]
        res = {}
        for col in cols:
            ics = []
            for d in dates:
                g = df[df["date"] == d][["code", col, "fwd"]].dropna()
                if len(g) < 200:
                    continue
                ics.append(g[col].corr(g["fwd"], method="spearman"))
            arr = np.array(ics)
            mean_ic = arr.mean()
            sigma = arr.std(ddof=1)
            icir = mean_ic / sigma if sigma > 0 else 0.0
            t_raw = icir * np.sqrt(len(arr))
            res[col] = dict(n=len(arr), mean=mean_ic, sigma=sigma, icir=icir, t_raw=t_raw)
        results[step] = res

    for step in (5, 20):
        label = "重叠(naive σ)" if step == 5 else "非重叠(独立 σ)"
        print(f"\n=== 逐日 rank IC (horizon={HORIZON}, STEP={step} {label}, "
              f"采样 {results[step][cols[0]]['n']} 截面) ===")
        for col in cols:
            r = results[step][col]
            print(f"  {col:22s} n={r['n']:4d}  mean_IC={r['mean']:+.4f}  σ={r['sigma']:.4f}  "
                  f"ICIR={r['icir']:+.3f}  t_raw={r['t_raw']:+.2f}")

    # 检验力: 用非重叠(STEP=20)真实独立 ICIR, 单侧 k=3 power 80%
    print("\n=== 检验力(单侧 k=3 α=0.05, power 80%, 用非重叠独立 ICIR) ===")
    for col in ("main_net_flow_10", "super_large_flow_10"):
        icir = abs(results[20][col]["icir"])
        n_eff = ((Z_CRIT + Z_POW) / icir) ** 2
        days = n_eff * HORIZON
        years = days / 243
        print(f"  {col:22s} ICIR_ind={icir:+.3f} → N_eff={n_eff:.1f} "
              f"→ {days:.0f} 交易日 ≈ {years:.1f} 年")


if __name__ == "__main__":
    main()
