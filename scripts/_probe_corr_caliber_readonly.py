"""只读探针 #2: 量化「两处相关口径不一致」的实际后果。

背景(本次审计 A 段发现的缺陷, 见 docs/evidence-20260919-factor-design-audit.md §B.2.5):
  `factor_researcher._screening():232` 的新颖性闸门用 `_series_corr()` =
  **pd.concat([a,b]).dropna() 后的池化 Pearson** —— 一个跨全panel(1100 万行 × 10 年)的混合相关。
  而整个系统的因子关系定义是**当日内横截面秩**(`_backtest_series:1125` rank / `:1129` `_spearman`)。

  池化相关的变异**主要由时间维(共同行情)贡献**, 横截面相关只吃当日秩。
  ⇒ 两者不是同一个量 ⇒ 用池化相关当「横截面冗余」的判据 = 跨口径。

本探针实测三件事(全部在 11 个「只需 stock_daily_qfq 的因子」子集上):
  ① 池化 Pearson(现状口径) vs 逐日横截面 Spearman 均值(应然口径) 的**差**
  ② 两个口径各自会**放行哪些对**(阈值 0.95 / 0.7)
  ③ 有效独立因子数(参与率) —— 回答「名义等权 1/n 高估独立性多少」

⛔ 只读; 复用探针 #1 写下的临时缓存(不重载 DB, 不动生产文件)。
   缓存缺失时自行装载(只读 stock_daily_qfq)。
运行: python -X utf8 scripts/_probe_corr_caliber_readonly.py
"""
from __future__ import annotations

import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from src.agent import factor_library as fl

CACHE = os.path.join(os.environ.get("TEMP", "."), "finagent_probe_turnover_corr.pkl")
BASE_FACTORS = ["ret", "rel_ret", "turnover_avg", "turnover_zscore", "vol_ratio",
                "close_pos", "ret_vol", "gap", "pe_ttm", "pb", "size"]
STEP = 5          # 每 5 个交易日取一个截面(降本 5×; 对「均值相关」的估计无系统偏)
THRESHOLDS = (0.95, 0.70)


def _load():
    if os.path.exists(CACHE):
        with open(CACHE, "rb") as fh:
            df, fvals = pickle.load(fh)
        print(f"[cache] {CACHE}", flush=True)
        return df, fvals
    raise SystemExit(f"缺缓存 {CACHE} —— 先跑 scripts/_probe_turnover_corr_readonly.py")


def main() -> int:
    df, fvals = _load()
    print(f"[panel] {len(df):,} 行 / {df['date'].min()}~{df['date'].max()}", flush=True)

    # ── ① 池化 Pearson(现状口径) ────────────────────────────────────────────
    pooled = pd.DataFrame({n: fvals[n] for n in BASE_FACTORS})
    C_pool = pooled.corr(method="pearson").values          # pandas 自动 pairwise dropna
    print(f"\n=== ① 现状口径: pd.concat().dropna() 池化 Pearson ===")
    print(f"    说明: 这正是 `_series_corr()`(factor_researcher.py:232-241) 的算法")

    # ── ② 应然口径: 逐日横截面 Spearman 均值(向量化) ────────────────────────
    sub = pd.DataFrame({"date": df["date"].values})
    for n in BASE_FACTORS:
        sub[n] = np.asarray(fvals[n], dtype=float)
    dates = sorted(sub["date"].unique())[::STEP]
    sub = sub[sub["date"].isin(set(dates))]
    print(f"\n=== ② 应然口径: 逐日横截面 Spearman 均值(每 {STEP} 交易日取 1 截面, "
          f"共 {len(dates)} 个截面) ===", flush=True)
    # 按日分组 rank(pct) —— 向量化, 一次算完
    rank = sub.groupby("date")[BASE_FACTORS].rank(pct=True)
    rank["date"] = sub["date"].values
    acc, cnt = None, None
    for _, g in rank.groupby("date", sort=False):
        g = g[BASE_FACTORS]
        if g.shape[0] < 100:
            continue
        C = g.corr(method="spearman", min_periods=50).values
        ok = (~np.isnan(C)).astype(float)          # 逐格 nan 计数, 避免 NaN 污染累加器
        acc = np.nan_to_num(C) if acc is None else acc + np.nan_to_num(C)
        cnt = ok if cnt is None else cnt + ok
    C_xs = np.divide(acc, np.maximum(cnt, 1))
    print(f"    有效截面 {int(np.nanmax(cnt))} 个(逐格计数, 见脚本注释)")

    # ── ③ 差 ────────────────────────────────────────────────────────────────
    print(f"\n=== ③ 两口径的差(上三角, 按 |Δ| 降序) ===")
    print(f"    {'pair':40s} {'pooled':>8s} {'xsec':>8s} {'Δ':>8s}")
    rows = []
    for i in range(len(BASE_FACTORS)):
        for j in range(i + 1, len(BASE_FACTORS)):
            a, b = BASE_FACTORS[i], BASE_FACTORS[j]
            p, x = C_pool[i, j], C_xs[i, j]
            if np.isnan(p) or np.isnan(x):
                continue
            rows.append((f"{a} ~ {b}", p, x, p - x))
    rows.sort(key=lambda r: -abs(r[3]))
    for nm, p, x, d in rows[:18]:
        print(f"    {nm:40s} {p:8.3f} {x:8.3f} {d:+8.3f}")
    ds = np.array([r[3] for r in rows])
    print(f"\n    Δ 分布: mean={ds.mean():+.3f}  median={np.median(ds):+.3f}  "
          f"min={ds.min():+.3f}  max={ds.max():+.3f}")
    print(f"    |Δ|>=0.20 的对数 = {int((np.abs(ds) >= 0.20).sum())} / {len(rows)}")

    # ── ④ 两口径各自的判据后果 ──────────────────────────────────────────────
    print(f"\n=== ④ 同一对因子在两个口径下「是否被判冗余」的差异 ===")
    for th in THRESHOLDS:
        n_pool = sum(1 for r in rows if abs(r[1]) >= th)
        n_xs = sum(1 for r in rows if abs(r[2]) >= th)
        print(f"    阈值 |r|>={th:.2f}:  池化口径拦 {n_pool} 对   |   横截面口径拦 {n_xs} 对")
    flips = [r for r in rows
             if (abs(r[2]) >= 0.95) != (abs(r[1]) >= 0.95)]
    print(f"    ⚠ 在 0.95 阈值下两口径**判决不同**的对数 = {len(flips)}")
    for nm, p, x, d in flips[:8]:
        print(f"       {nm:40s} pooled={p:+.3f} xsec={x:+.3f}  "
              f"⇒ 池化{'放行' if abs(p) < .95 else '拦截'} / 横截面{'放行' if abs(x) < .95 else '拦截'}")

    # ── ⑤ 有效独立因子数 ───────────────────────────────────────────────────
    print(f"\n=== ⑤ 有效独立因子数(参与率)= (Σλ)²/Σλ² ===")
    for tag, C in (("池化 Pearson", C_pool), ("横截面 Spearman", C_xs)):
        M = np.nan_to_num(C, nan=0.0)
        M = (M + M.T) / 2
        np.fill_diagonal(M, 1.0)
        ev = np.linalg.eigvalsh(M)
        ev = ev[ev > 1e-9]
        pr = (ev.sum() ** 2) / (ev ** 2).sum()
        print(f"    {tag:18s}: 有效独立 {pr:.2f} / {len(BASE_FACTORS)}"
              f"   ⇒ 名义等权 1/n 高估独立性 {len(BASE_FACTORS)/pr:.2f}×"
              f"   第一特征值占比 {np.sort(ev)[::-1][0]/ev.sum():.1%}")

    # ── ⑥ 与 size 的相关(「组合被 size 支配」的机制) ────────────────────────
    print(f"\n=== ⑥ 与 size 的相关(池化 vs 横截面) ===")
    if "size" in BASE_FACTORS:
        i = BASE_FACTORS.index("size")
        for j, n in enumerate(BASE_FACTORS):
            if n == "size":
                continue
            print(f"    size ~ {n:16s} pooled={C_pool[i,j]:+.3f}  xsec={C_xs[i,j]:+.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
