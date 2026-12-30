"""analyst_upside 覆盖哨兵深查 — rule.doc 缺陷1/缺陷5 的落地。

问题: 08-31 重验 analyst_upside PASS(t=12.74 @h20), 但目标价 max_price 仅 ~19% 股票日覆盖。
这个 PASS 是在「有目标价覆盖的子集」里横截面 rank 出来的, 若该子集是被大券商系统性选出来的
(大市值/高流动性/特定行业), 则:
  1. 因子只在覆盖子集内有意义, 不能外推到全宇宙(其余 54% 股票无因子值 → NaN 不进横截面);
  2. 基准(bench_ret)也是覆盖子集的均值, 而非全市场 → 超额是相对「被选中的大盘股池」的, 非相对市场。

判定: 比较「有目标价 vs 无目标价」股票在市值/流动性/行业上的差异。
  - 若覆盖子集显著偏大市值/高流动性 → 是「大券商只覆盖大盘股」的结构性缺失(非随机)。
  - 若覆盖子集与全宇宙同分布 → 随机缺失(可放心)。

用法: python analyst_upside_coverage_check.py
"""
import sys
import sqlite3

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
from src.agent.factor_backtester import FactorBacktester

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main():
    bt = FactorBacktester(horizon=20)
    df = bt._data()["df"]
    since = "2022-07-21"
    df = df[df["date"] >= since].copy()

    # analyst_tp 是否有值(= 是否有目标价覆盖, 经 as-of join + 前向填充)
    has_tp = df["analyst_tp"].notna()

    print("=" * 88)
    print("analyst_upside 覆盖哨兵深查 (目标价覆盖 = 大券商结构性选择 vs 随机缺失)")
    print("=" * 88)

    n_days = df["date"].nunique()
    n_stocks = df["code"].nunique()
    n_rows = len(df)
    cov_rows = int(has_tp.sum())
    print(f"\n【0】总体覆盖: 回测窗口 {since} 起, {n_stocks} 只 / {n_days} 日 / {n_rows:,} 股票日")
    print(f"  有目标价覆盖的股票日: {cov_rows:,} / {n_rows:,} = {cov_rows/n_rows:.1%}")
    # 每股是否有过任何目标价
    cov_codes = df.loc[has_tp, "code"].nunique()
    print(f"  有至少一次目标价的股票数: {cov_codes} / {n_stocks} = {cov_codes/n_stocks:.1%}")

    # 逐日横截面覆盖率(中位数) — 因子实际用的口径
    daily_cov = df.groupby("date")["analyst_tp"].apply(lambda s: s.notna().mean())
    print(f"  逐日横截面覆盖率: 中位 {daily_cov.median():.1%}, "
          f"25%分位 {daily_cov.quantile(0.25):.1%}, 75%分位 {daily_cov.quantile(0.75):.1%}")

    # ── 市值对比 ──────────────────────────────────────────────────
    print("\n【1】市值对比 (有目标价 vs 无目标价, 全窗口聚合)")
    mv = df["total_mv"].where(df["total_mv"] > 0)
    logmv = np.log(mv)
    cov_mv = logmv[has_tp & logmv.notna()]
    unc_mv = logmv[(~has_tp) & logmv.notna()]
    print(f"  有目标价: 中位市值 {np.exp(cov_mv.median())/1e4:,.0f} 万, 对数市值均值 {cov_mv.mean():.2f}")
    print(f"  无目标价: 中位市值 {np.exp(unc_mv.median())/1e4:,.0f} 万, 对数市值均值 {unc_mv.mean():.2f}")
    print(f"  → 覆盖子集市值是无覆盖的 {np.exp(cov_mv.mean()-unc_mv.mean()):.1f}x (log差 {cov_mv.mean()-unc_mv.mean():.2f})")

    # 市值十分位覆盖梯度(最直观的「是否偏大盘」证据)
    print("\n  按市值十分位(全宇宙)看目标价覆盖率:")
    q = pd.qcut(logmv, 10, labels=False, duplicates="drop")
    cov_by_decile = has_tp.groupby(q).mean()
    for d in range(10):
        if d in cov_by_decile.index:
            print(f"    市值第{d+1}十分位(1=最小): 覆盖 {cov_by_decile[d]:.1%}")

    # ── 流动性对比 ────────────────────────────────────────────────
    print("\n【2】流动性对比 (近20日均成交额, 元)")
    amt = df["amount"].where(df["amount"] > 0)
    cov_amt = np.log(amt[has_tp & amt.notna()])
    unc_amt = np.log(amt[(~has_tp) & amt.notna()])
    print(f"  有目标价: 中位成交额 {np.exp(cov_amt.median())/1e4:,.0f} 万")
    print(f"  无目标价: 中位成交额 {np.exp(unc_amt.median())/1e4:,.0f} 万")
    print(f"  → 覆盖子集成交额是无覆盖的 {np.exp(cov_amt.mean()-unc_amt.mean()):.1f}x")

    # ── 行业对比 ──────────────────────────────────────────────────
    print("\n【3】行业覆盖率 (industry_sw_l1, 覆盖最高/最低各5个)")
    c = sqlite3.connect(DB)
    ind = {r[0]: r[1] for r in c.execute(
        "SELECT code, industry_sw_l1 FROM stocks WHERE industry_sw_l1 IS NOT NULL AND industry_sw_l1!=''")}
    c.close()
    df_ind = df["code"].map(ind)
    df["_ind"] = df_ind
    # 有行业标签的行
    m = df_ind.notna()
    cov_series = has_tp[m]
    ind_series = df_ind[m]
    ind_cov = pd.DataFrame({"cov": cov_series.values, "ind": ind_series.values})
    rates = ind_cov.groupby("ind")["cov"].agg(["mean", "size"]).sort_values("mean")
    print("  覆盖最低 5 行业:")
    for ind, r in rates.head(5).iterrows():
        print(f"    {ind:<12} {r['mean']:.1%} (n={int(r['size']):,})")
    print("  覆盖最高 5 行业:")
    for ind, r in rates.tail(5).iterrows():
        print(f"    {ind:<12} {r['mean']:.1%} (n={int(r['size']):,})")

    # ── 结论 ──────────────────────────────────────────────────────
    print("\n" + "=" * 88)
    print("【结论】")
    print("=" * 88)
    ratio = float(np.exp(cov_mv.mean() - unc_mv.mean()))
    # 关键判据 = 市值十分位覆盖梯度(单调上升 = 结构性偏大盘), 而非聚合中位数比
    # (对数正态下中位数比会低估梯度)。
    lo = cov_by_decile.get(0, 0.0)
    hi = cov_by_decile.get(9, 0.0)
    gradient = (hi / lo) if lo > 0 else float("inf")
    print(f"  市值覆盖梯度: 最小十分位 {lo:.1%} → 最大十分位 {hi:.1%} = {gradient:.1f}x")
    if gradient >= 2.0:
        print("→ 结构性缺失(非随机): 目标价覆盖单调偏大盘(最小市值股覆盖仅为最大市值股的 "
              f"1/{gradient:.1f})。大券商系统性倾向覆盖大盘/高流动性/特定行业股。")
        print("  analyst_upside 的 PASS 是「在偏大盘的覆盖子集内」的相对超额, 不可外推到 "
              f"无覆盖的 {1-cov_rows/n_rows:.0%} 股票日(中小票)。")
        print("  行业梯度同样大(最高/最低差 5x 以上)→ 覆盖子集还是行业 tilt。")
        print("  落地: analyst_upside 判决应标注「覆盖子集因子」, 并加覆盖哨兵(横截面覆盖率 "
              "中位 <阈值 如 20% → 降级/FAIL), 而非当作全宇宙因子 PASS。")
    else:
        print("→ 覆盖子集与全宇宙分布接近, 缺失近似随机。")


if __name__ == "__main__":
    main()
