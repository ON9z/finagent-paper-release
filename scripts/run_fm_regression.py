"""11 教科书因子 → 行业+市值中性化 Fama-MacBeth 横截面回归 + 正交增量 IC (#270 后续)。

用户的诊断: 单因子多空 t 糊在一起三样东西(边际预测力/影子暴露/成本)。FM 干净拆出边际预测力:
  r_{i,t+h} = α_t + Σ_k β_k,t f_{i,k,t} + ε_{i,t},  β_k 的 FM t = mean_t(β_k,t)/std_t(β_k,t)·√T
「正交后增量 IC」= f_k 对其它 10 因子回归取残差后的 RankIC(残差, fwd_ret)。

设计:
  - 数据: generated_factors/df.parquet(投影 16 列, 免重载 SQLite 4.5GB)。
  - 前向收益: close_{t+20}/close_t - 1(与多空 h=20 同口径, close-to-close)。
  - 预处理: 日内 winsorize 1%/99% → FWL 行业+市值中性化 → 日内 z-score。
  - 非重叠网格: 每第 20 个交易日取横截面(~105 个), 前向窗口不重叠 → 无自相关, 朴素 t 即可。
  - 联合 FM: 每截面 OLS(fwd_ret ~ 11 因子) → FM 边际 t + Bonferroni 阈值。
  - 正交增量 IC: 每因子对其它 10 个回归取残差 → RankIC + ICIR + t。报未正交简单 RankIC 对照。

运行(detach 别后台 OOM, 见 run_fm_detached.bat): python -m scripts.run_fm_regression
"""
from __future__ import annotations

import gc
import importlib.util
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

H = 20
SINCE = "2018-01-01"
PARQUET = os.path.join(os.path.dirname(__file__), "..", "generated_factors", "df.parquet")
NEEDED = ["code", "date", "close", "change_pct", "amount", "volume", "total_mv", "industry",
          "eps_diluted", "ocfps", "bvps", "asset_growth", "equity_growth",
          "current_ratio", "quick_ratio", "operating_margin"]


def _load_researched():
    """复用 run_researched_factors 的 11 个 compute 函数(避免代码漂移)。"""
    p = os.path.join(os.path.dirname(__file__), "run_researched_factors.py")
    spec = importlib.util.spec_from_file_location("run_researched_factors", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.CANDIDATES


def _neutralize_fwl(f: pd.Series, df: pd.DataFrame) -> pd.Series:
    """行业去均值 + 市值去线性成分(FWL), 向量化。无市值者保持行业中性值。"""
    ind = df["industry"].fillna("未知")
    u_f = f - f.groupby([df["date"], ind]).transform("mean")
    logmv = np.log(df["total_mv"].where(df["total_mv"] > 0))
    u_s = logmv - logmv.groupby([df["date"], ind]).transform("mean")
    valid = u_f.notna() & u_s.notna()
    num = (u_f * u_s).where(valid)
    den = (u_s * u_s).where(valid)
    # 每 date 内 cov/var(用均值之比), transform 广播回全 df index
    num_m = num.groupby(df["date"]).transform("mean")
    den_m = den.groupby(df["date"]).transform("mean")
    b = (num_m / den_m.where(den_m.abs() > 0)).fillna(0.0)
    return (u_f - b * u_s.fillna(0.0)).where(u_f.notna())


def _zscore(f: pd.Series, df: pd.DataFrame) -> pd.Series:
    m = f.groupby(df["date"]).transform("mean")
    sd = f.groupby(df["date"]).transform("std").replace(0, np.nan)
    return (f - m) / sd


def _rank_ic(a: pd.Series, b: pd.Series) -> float:
    ok = a.notna() & b.notna()
    if ok.sum() < 30:
        return np.nan
    a = a[ok].rank().values
    b = b[ok].rank().values
    if a.std() == 0 or b.std() == 0:
        return np.nan
    return float(np.corrcoef(a, b)[0, 1])


def main() -> int:
    t0 = time.time()
    candidates = _load_researched()
    names = [c["name"] for c in candidates]
    fn_by_name = {c["name"]: c["compute"] for c in candidates}
    dir_by_name = {c["name"]: c["direction"] for c in candidates}

    print(f"[fm] 读 parquet {PARQUET}", flush=True)
    df = pd.read_parquet(PARQUET, columns=NEEDED)
    df["date"] = df["date"].astype(str)
    df = df[df["date"] >= SINCE].reset_index(drop=True)
    df = df.sort_values(["code", "date"], kind="stable")
    print(f"[fm] df shape={df.shape} since={SINCE}  用时 {time.time()-t0:.0f}s", flush=True)

    # 前向 h 日收益(close-to-close, 无前视: 只用 t+h 的 close)
    print("[fm] 前向收益 + 11 因子计算...", flush=True)
    df["fwd_ret"] = df.groupby("code", sort=False)["close"].shift(-H) / df["close"] - 1.0

    factor_cols = {}
    for name in names:
        fv = fn_by_name[name](df)
        factor_cols[name] = pd.Series(np.asarray(fv, dtype=float), index=df.index)
        del fv
        gc.collect()
        print(f"    {name} 原始值 ok, NaN 占比 {factor_cols[name].isna().mean():.1%}", flush=True)

    # 预处理: winsorize → FWL 中性化 → z-score
    print("[fm] winsorize + 中性化 + z-score...", flush=True)
    for name in names:
        raw = factor_cols[name]
        # winsorize: 对 compute 结果按 date 分位 1%/99% 截断
        q = raw.groupby(df["date"]).quantile([0.01, 0.99]).unstack()
        q.columns = ["q01", "q99"]
        w = raw.clip(df["date"].map(q["q01"]), df["date"].map(q["q99"]))
        n = _neutralize_fwl(w, df)
        z = _zscore(n, df)
        factor_cols[name] = z
        gc.collect()
        print(f"    {name} 中性化 z-score ok", flush=True)

    F = pd.DataFrame(factor_cols, index=df.index)
    F["date"] = df["date"].values
    F["fwd_ret"] = df["fwd_ret"].values
    F["industry"] = df["industry"].fillna("未知").values
    del df, factor_cols
    gc.collect()

    # 非重叠网格: 每第 H 个交易日一个横截面
    dates = sorted(F["date"].unique())
    grid = dates[::H]
    print(f"[fm] 交易日 {len(dates)} → 非重叠网格 {len(grid)} 个截面", flush=True)

    # ── 1. 联合 FM ──
    print("[fm] 联合 FM 回归...", flush=True)
    coeffs = {n: [] for n in names}
    for d in grid:
        g = F[F["date"] == d]
        y = g["fwd_ret"].to_numpy()
        X = g[names].to_numpy(dtype=float)
        ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
        if ok.sum() < 50:
            continue
        Xw = np.column_stack([np.ones(ok.sum()), X[ok]])
        beta, *_ = np.linalg.lstsq(Xw, y[ok], rcond=None)
        for i, n in enumerate(names):
            coeffs[n].append(beta[1 + i])

    fm_t = {}
    for n in names:
        b = np.array(coeffs[n])
        if len(b) < 5:
            fm_t[n] = np.nan
            continue
        m, sd = b.mean(), b.std(ddof=1)
        fm_t[n] = m / (sd / np.sqrt(len(b))) if sd > 0 else np.nan

    # ── 2. 简单 RankIC + 正交增量 RankIC ──
    print("[fm] RankIC(简单 + 正交)...", flush=True)
    simple_ic = {n: [] for n in names}
    orth_ic = {n: [] for n in names}
    others = {n: [o for o in names if o != n] for n in names}
    for d in grid:
        g = F[F["date"] == d]
        y = g["fwd_ret"]
        if y.notna().sum() < 30:
            continue
        Xall = g[names].to_numpy(dtype=float)
        for n in names:
            simple_ic[n].append(_rank_ic(g[n], y))
            # 正交: f_k ~ 其它 10 因子, 取残差
            xx = g[others[n]].to_numpy(dtype=float)
            yk = g[n].to_numpy(dtype=float)
            ok = np.isfinite(yk) & np.isfinite(xx).all(axis=1) & np.isfinite(y.to_numpy())
            if ok.sum() < 30:
                orth_ic[n].append(np.nan)
                continue
            Xw = np.column_stack([np.ones(ok.sum()), xx[ok]])
            b = np.linalg.lstsq(Xw, yk[ok], rcond=None)[0]
            resid = yk[ok] - Xw @ b
            gres = pd.Series(resid)
            orth_ic[n].append(_rank_ic(gres, y[ok].reset_index(drop=True)))

    def ic_stat(vals):
        v = np.array([x for x in vals if x == x])  # 去 NaN
        if len(v) < 5:
            return (np.nan, np.nan, 0)
        m, sd = v.mean(), v.std(ddof=1)
        t = m / (sd / np.sqrt(len(v))) if sd > 0 else np.nan
        return m, t, len(v)

    rows = []
    for n in names:
        s_ic, s_t, _ = ic_stat(simple_ic[n])
        o_ic, o_t, _ = ic_stat(orth_ic[n])
        fm = fm_t[n]
        d = dir_by_name[n]
        rows.append({"factor": n, "direction": d,
                     "fm_marginal_t": round(float(fm), 3) if fm == fm else None,
                     "simple_IC": round(float(s_ic), 4) if s_ic == s_ic else None,
                     "simple_IC_t": round(float(s_t), 3) if s_t == s_t else None,
                     "orth_IC": round(float(o_ic), 4) if o_ic == o_ic else None,
                     "orth_IC_t": round(float(o_t), 3) if o_t == o_t else None})

    # 方向一致性: direction=low 期望负 IC/负边际 t; high 期望正
    for r in rows:
        if r["fm_marginal_t"] is None:
            r["sign_ok"] = None
        else:
            want_neg = r["direction"] == "low"
            r["sign_ok"] = (r["fm_marginal_t"] < 0) if want_neg else (r["fm_marginal_t"] > 0)

    print("\n=== 行业+市值中性化 FM 边际 t + 正交增量 IC (h=20, since 2018) ===", flush=True)
    print(f"{'factor':18s} {'dir':4s} {'FM边际t':>8s} {'方向一致':>6s} "
          f"{'简单IC':>8s} {'简单ICt':>8s} {'正交IC':>8s} {'正交ICt':>8s}", flush=True)
    print("-" * 80, flush=True)
    for r in rows:
        fm = "—" if r["fm_marginal_t"] is None else f"{r['fm_marginal_t']:+.3f}"
        sok = "—" if r["sign_ok"] is None else ("✓" if r["sign_ok"] else "✗")
        sic = "—" if r["simple_IC"] is None else f"{r['simple_IC']:+.4f}"
        sit = "—" if r["simple_IC_t"] is None else f"{r['simple_IC_t']:+.2f}"
        oic = "—" if r["orth_IC"] is None else f"{r['orth_IC']:+.4f}"
        oit = "—" if r["orth_IC_t"] is None else f"{r['orth_IC_t']:+.2f}"
        print(f"{r['factor']:18s} {r['direction']:4s} {fm:>8s} {sok:>6s} "
              f"{sic:>8s} {sit:>8s} {oic:>8s} {oit:>8s}", flush=True)

    bonf = 2.80  # 11 因子 Bonferroni 0.05/11 ≈ 0.0045, t ≈ 2.8
    n_sig_marg = sum(1 for r in rows if r["fm_marginal_t"] is not None and abs(r["fm_marginal_t"]) >= bonf)
    n_sig_orth = sum(1 for r in rows if r["orth_IC_t"] is not None and abs(r["orth_IC_t"]) >= bonf)
    print(f"\n网格截面数: {len(grid)}, Bonferroni(11) 阈值 |t|≈{bonf}", flush=True)
    print(f"FM 边际 t 通过 Bonferroni 的因子: {n_sig_marg}/11", flush=True)
    print(f"正交增量 IC t 通过 Bonferroni 的因子: {n_sig_orth}/11", flush=True)
    print(f"总用时 {time.time()-t0:.0f}s", flush=True)

    out = os.path.join(os.path.dirname(__file__), "..", "generated_factors", "fm_regression_result.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"grid_dates": grid, "n_grid": len(grid),
                   "bonferroni_t": bonf, "rows": rows}, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n结果 → {out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
