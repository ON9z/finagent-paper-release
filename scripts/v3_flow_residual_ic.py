"""资金流代理族正交残差 IC — 测「≥2 独立方向是否各自显著」(v4.1flash #309 判据)。

对 11 代理算时间平均 Spearman 相关矩阵, 取 top-3 特征向量, 把逐日 rank-标准化的 11 代理
投影到 PC1/PC2/PC3, 算每个 PC 的横截面 rank IC(对 horizon=20 前向收益), 报均值/IR/t。
回答: 负 α 是 1 个共同因子, 还是 ≥2 个独立方向各自显著。

判据(配合 v3 §5): 若仅 PC1 显著 → 「1 共同因子负」; 若 PC1 且 PC2(或 PC3)显著 →
「≥2 独立方向负」。谱已示 λ1+λ2=68%(~2 强方向), 这里补 IC 显著性实锤。

用法(前台): python -m scripts.v3_flow_residual_ic
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from src.agent import factor_library as fl

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

COMBOS: list[tuple[str, int]] = [
    ("main_net_flow", 1), ("main_net_flow", 5), ("main_net_flow", 10), ("main_net_flow", 30),
    ("super_large_flow", 1), ("super_large_flow", 5),
    ("super_large_flow", 10), ("super_large_flow", 30),
    ("moneyflow_surge", 5), ("moneyflow_surge", 20), ("moneyflow_surge", 60),
]
HORIZON = 20
STEP = 5  # 相关性/IC 是结构属性, 每 5 交易日采一次即可


def load_mf() -> pd.DataFrame:
    c = sqlite3.connect(DB)
    df = pd.read_sql_query(
        "SELECT symbol AS code, date, main_net, super_large FROM money_flow_daily "
        "WHERE main_net IS NOT NULL OR super_large IS NOT NULL", c)
    c.close()
    return df.sort_values(["code", "date"]).reset_index(drop=True)


def load_fwd() -> pd.DataFrame:
    c = sqlite3.connect(DB)
    df = pd.read_sql_query(
        "SELECT code, date, close FROM stock_daily_qfq "
        "WHERE date >= '2016-01-01'", c)
    c.close()
    df = df.sort_values(["code", "date"])
    df["fwd"] = df.groupby("code")["close"].shift(-HORIZON) / df["close"] - 1
    return df[["code", "date", "fwd"]]


def load_industry() -> pd.DataFrame:
    c = sqlite3.connect(DB)
    df = pd.read_sql_query("SELECT code, industry_sw_l1 AS ind FROM stocks", c)
    c.close()
    return df


def main() -> None:
    mf = load_mf()
    cols: list[str] = []
    for name, days in COMBOS:
        col = f"{name}_{days}"
        mf[col] = fl.compute_factor(mf, name, {"days": days})
        cols.append(col)
    fwd = load_fwd()
    ind = load_industry()
    df = mf.merge(fwd, on=["code", "date"], how="inner").merge(ind, on="code", how="left")
    df = df[df["ind"].notna() & (df["ind"] != "待分类")]
    print(f"合并后 {len(df)} 行, {df['date'].nunique()} 交易日, {df['code'].nunique()} 只")

    # 1) 时间平均 Spearman 相关矩阵 + top-3 特征向量
    dates = sorted(df["date"].unique())[::STEP]
    mats: list[np.ndarray] = []
    for d in dates:
        g = df[df["date"] == d].set_index("code")[cols].rank().dropna(how="any")
        if len(g) < 200:
            continue
        mats.append(g.corr().values)
    corr = np.mean(mats, axis=0)
    eig, eigvec = np.linalg.eigh(corr)
    order = np.argsort(eig)[::-1]
    eig, eigvec = eig[order], eigvec[:, order]
    print(f"\ntop-4 特征值: " + ", ".join(f"{e:.2f}" for e in eig[:4]))

    # 2) 逐日 rank-标准化 11 代理 → 投影到 top-3 特征向量, 算原始 IC + 板块中性化 IC
    wide = df[["code", "date", "ind"] + cols + ["fwd"]]
    pc_ics: dict[int, dict[str, list[float]]] = {
        1: {"raw": [], "sec": []}, 2: {"raw": [], "sec": []}, 3: {"raw": [], "sec": []},
    }
    for d in dates:
        g = wide[wide["date"] == d].copy()
        g = g.dropna(subset=cols + ["fwd"])  # 只留 11 因子 + 前向收益 全非 NaN 的行
        if len(g) < 200:
            continue
        z = g[cols].rank().astype(float)
        z = (z - z.mean()) / z.std(ddof=0)  # 逐列 rank → z
        for k, pc_idx in enumerate((1, 2, 3)):
            tmp = pd.DataFrame({
                "pc": z.values @ eigvec[:, k],
                "ind": g["ind"].values,
                "fwd": g["fwd"].values,
            })
            tmp["pc_sec"] = tmp["pc"] - tmp.groupby("ind")["pc"].transform("mean")
            raw_ic = tmp["pc"].corr(tmp["fwd"], method="spearman")
            sec_ic = tmp["pc_sec"].corr(tmp["fwd"], method="spearman")
            pc_ics[pc_idx]["raw"].append(raw_ic)
            pc_ics[pc_idx]["sec"].append(sec_ic)

    print(f"\n=== 正交残差 IC(horizon={HORIZON}, 采样 {len(pc_ics[1]['raw'])} 截面) ===")
    for k in (1, 2, 3):
        for mode, label in (("raw", "原始"), ("sec", "板块中性化")):
            arr = np.array(pc_ics[k][mode])
            n = len(arr)
            mean_ic = arr.mean()
            ir = mean_ic / arr.std(ddof=1) if arr.std(ddof=1) > 0 else 0.0
            t = ir * np.sqrt(n)
            print(f"  PC{k}(λ={eig[k-1]:.2f}) {label}IC: 均值={mean_ic:+.4f}  ICIR={ir:+.2f}  t={t:+.2f}  "
                  f"|IC|={abs(arr).mean():.4f}")


if __name__ == "__main__":
    main()
