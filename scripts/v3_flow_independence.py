"""资金流代理族独立性量化 — 量化「3 通道」到底多独立(v3 缺陷2)。

对资金流追高维度的 11 个代理(main_net_flow×4 + super_large_flow×4 + moneyflow_surge×3)
计算横截面 Spearman(rank) 相关矩阵(逐日算, 时间平均), 再算有效独立数 N_eff(特征值法)。

实测(2026-09-14): N_eff=3.73(特征值)/2.47(平均相关), 通道内 ρ≈0.55 通道间 ρ≈0.27。
推翻我此前「同源≈1.5」的断言——super_large⊂main_net 但大单是独立成分(同窗口 ρ≈0.5 非 0.9);
moneyflow_surge=z 变换扣水平留突变(与水平同窗口 ρ≈0 正交)。故「11/11 负」≈3 个独立构念全负,
仍不足以称维度级(事后化+只做多负+未成本容量), 但比我断言的要「厚」。

用法(前台, 轻活只读 money_flow_daily 一表):
    python -m scripts.v3_flow_independence
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from src.agent import factor_library as fl

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 11 个代理 = 3 通道 × 窗口(与 proxy_family.DIMENSIONS 资金流追高 一致)
COMBOS: list[tuple[str, int]] = [
    ("main_net_flow", 1), ("main_net_flow", 5), ("main_net_flow", 10), ("main_net_flow", 30),
    ("super_large_flow", 1), ("super_large_flow", 5),
    ("super_large_flow", 10), ("super_large_flow", 30),
    ("moneyflow_surge", 5), ("moneyflow_surge", 20), ("moneyflow_surge", 60),
]
CHANNEL = {  # 因子名 → 通道(构念)
    "main_net_flow": "main_net", "super_large_flow": "super_large",
    "moneyflow_surge": "surge",
}
STEP = 5  # 每 5 个交易日取一次(相关性是结构属性, 采样足够)


def load() -> pd.DataFrame:
    c = sqlite3.connect(DB)
    df = pd.read_sql_query(
        "SELECT symbol AS code, date, main_net, super_large FROM money_flow_daily "
        "WHERE main_net IS NOT NULL OR super_large IS NOT NULL", c)
    c.close()
    return df.sort_values(["code", "date"]).reset_index(drop=True)


def main() -> None:
    df = load()
    cols: list[str] = []
    for name, days in COMBOS:
        col = f"{name}_{days}"
        df[col] = fl.compute_factor(df, name, {"days": days})
        cols.append(col)
    print(f"加载 {len(df)} 行, {df['date'].nunique()} 交易日, {df['code'].nunique()} 只")

    # 每 STEP 个交易日取一个截面, 逐日 rank 后算 Spearman 相关矩阵, 时间平均
    dates = sorted(df["date"].dropna().unique())[::STEP]
    wide = df[["code", "date"] + cols]
    mats: list[np.ndarray] = []
    n_valid = 0
    for d in dates:
        g = wide[wide["date"] == d].set_index("code")[cols]
        g = g.rank().dropna(how="any")
        if len(g) < 200:  # 截面太薄跳过
            continue
        mats.append(g.corr().values)
        n_valid += 1
    corr = np.mean(mats, axis=0)  # 时间平均相关矩阵
    C = pd.DataFrame(corr, index=cols, columns=cols)

    # 有效独立数(特征值法): N_eff = (Σλ)² / Σλ², 相关矩阵 trace=m
    eig = np.linalg.eigvalsh(corr)
    eig = eig[eig > 1e-9]
    n_eff_eig = float(eig.sum() ** 2 / (eig ** 2).sum())
    # 平均相关法: N_eff = m / (1 + (m-1)*ρ̄)
    m = len(cols)
    rho_bar = float(corr[np.triu_indices(m, 1)].mean())
    n_eff_avg = m / (1 + (m - 1) * rho_bar)

    # 通道内 vs 通道间 平均相关
    def mean_corr(pairs):
        return float(np.mean([corr[cols.index(a), cols.index(b)] for a, b in pairs]))

    col_channel = {f"{name}_{days}": name for name, days in COMBOS}
    within = [(c, d) for c in cols for d in cols
              if c < d and CHANNEL[col_channel[c]] == CHANNEL[col_channel[d]]]
    between = [(c, d) for c in cols for d in cols
               if c < d and CHANNEL[col_channel[c]] != CHANNEL[col_channel[d]]]
    within_rho = mean_corr(within)
    between_rho = mean_corr(between)

    print(f"\n=== 资金流 11 代理独立性质化 ===")
    print(f"有效截面数(采样): {n_valid}")
    print(f"时间平均 Spearman 相关矩阵 (11×11):")
    with pd.option_context("display.width", 200, "display.max_columns", 20,
                           "display.float_format", lambda x: f"{x:.2f}"):
        print(C.to_string())
    print(f"\n通道内(同构念换窗口)平均相关 ρ_within = {within_rho:.3f}")
    print(f"通道间(不同构念)平均相关       ρ_between = {between_rho:.3f}")
    print(f"平均相关 ρ̄ = {rho_bar:.3f}")
    print(f"有效独立数 N_eff(特征值法) = {n_eff_eig:.2f}")
    print(f"有效独立数 N_eff(平均相关法) = {n_eff_avg:.2f}")
    print(f"\n结论: 11 个代理 ≈ {n_eff_eig:.1f} 个独立构念。若 N_eff < 2, 则「0/11 全负」= "
          f"「1 个主力净流入构念负」, 不构成维度级证据(代理≠维度)。")


if __name__ == "__main__":
    main()
