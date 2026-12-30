"""只读探针: 量「现行权重/成本设计」的两条基线 —— 篮子换手率 与 因子间冗余。

═══════════════════════════════════════════════════════════════════════════════
为什么是这个范围(**诚实边界**, 见 `work-style-instrument-calibration-first`)
═══════════════════════════════════════════════════════════════════════════════
第一版试图复刻 `_load_qfq` 的全部 11 张表装载链 → 标定闸直接判 **FAIL**
(`smart_analyst` 缺 `analyst_score` 派生列、`dt_inst_net` 复算 4.19% vs 文档 3.84% 偏差 9.3%,
差异来源是我裁剪了装载窗口而文档锚点是全历史)。**这正是本项目已复发多次的「重实现漂移」**。
⇒ 改为**不重实现任何东西**: 只装载 `stock_daily_qfq` 一张表(列名与 `_load_qfq` 的 SELECT 逐字一致),
   因子计算一律走项目自己的 `factor_library.compute_factor`, 日均截面/覆盖率定义逐字照抄
   `_backtest_series:1112-1122`。

代价(必须说清): 33 个因子里只有 **13 个**只需这张表(量价技术 10 + 估值 5 中 3, 减去需行业的 2 个)。
剩下的 20 个要事件表/财务表/研报表, 本探针**不覆盖**。
⇒ 本探针结论的适用域 = 「量价技术族 + 估值族 + size」, 对「事件稀疏族(机构/研报/股东)」**不外推**。

标定: 用 **docs/decision-coverage-floor-20260919.md §3d** 的全 33 因子覆盖率分布做**阈值计数**标定
(`>=20%` 的单元数 = 84/99, `<5%` 的单元数 = 6/99)。本探针只覆盖其中 13 个因子, 故按**同口径**
在自己子集上数, 并明确标注子集与全集的差异 —— 若子集计数与全集在**同族**上矛盾则判 FAIL。

⛔ 只读约束: market_data.db 以 `mode=ro` URI 打开; 不调 `bt.backtest()/_finalize()`
(会写全局 `factor_trial_count.json`); 不写任何生产文件。
运行: python -X utf8 scripts/_probe_turnover_corr_readonly.py
"""
from __future__ import annotations

import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from src.agent import factor_library as fl

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
HORIZONS = (5, 10, 20)
SELECTION = 0.10
# 只需 stock_daily_qfq 就能算的因子(逐个人工核对 FACTORS[...]["inputs"] 后确认)
BASE_FACTORS = ["ret", "rel_ret", "turnover_avg", "turnover_zscore", "vol_ratio",
                "close_pos", "ret_vol", "gap", "pe_ttm", "pb", "size"]
# 标定锚点: docs/decision-coverage-floor-20260919.md §3d (全 33 因子 × 3h = 99 单元)
ANCHOR_UNITS_TOTAL = 99
ANCHOR_UNITS_GE20 = 84      # 覆盖 >= 20% 的单元数
ANCHOR_UNITS_LT5 = 6        # 覆盖 < 5% 的单元数(3% 地板下 99/99 全达标)


def load_base() -> pd.DataFrame:
    """只装载 stock_daily_qfq。SELECT 列与 `_load_qfq:358-361` 逐字一致(取子集)。"""
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        df = pd.read_sql_query(
            "SELECT code,date,open,high,low,close,pre_close,change_pct,turnover,volume,amount,"
            "total_mv,circ_mv,pe_ttm,pb "
            "FROM stock_daily_qfq WHERE close>0 ORDER BY code,date", c)
    finally:
        c.close()
    df = df[~df["code"].str.startswith(("5", "1"))].reset_index(drop=True)
    # |ret|>30% 送转断点守卫(语义照抄 `_load_qfq:365-373`)
    _prev = df.groupby("code", sort=False)["close"].shift(1)
    _r = df["close"] / _prev - 1
    _broken = (_r.abs() > 0.30) & _prev.notna()
    if _broken.any():
        df.loc[_broken, "close"] = np.nan
        print(f"[loader] {int(_broken.sum())} 行 close 送转断点置 NaN", flush=True)
    df["industry"] = "未知"        # 本探针无行业表; sector_* 因子因此排除在外
    df["is_st"] = False
    df["delist"] = "9999-12-31"
    return df


def daily_coverage(df: pd.DataFrame, fv: pd.Series) -> tuple[float, float]:
    """照抄 `_backtest_series:1119-1122` 的 coverage = 逐日(非空/宇宙)占比的**均值**; 同时给 min。"""
    tmp = pd.DataFrame({"date": df["date"].values, "ok": np.asarray(fv, dtype=float)})
    tmp["ok"] = tmp["ok"].notna()
    g = tmp.groupby("date")["ok"]
    cnt, size = g.sum(), g.size()
    daily = (cnt / size)[size >= 30]      # 与引擎一致: len(g)<30 的日子跳过
    return float(daily.mean()), float(daily.min())


def top_basket(df: pd.DataFrame, fv: pd.Series, h: int, direction: str) -> dict:
    """复刻 `_backtest_series:1117-1126` 的选股: 逐日均值 rank(pct, method=first) + selection 掩码。

    只在**同一日期**内排序 ⇒ 无时间泄露。返回该 h 下的篮子留存率与超额。
    前向收益按 `_add_calendar_aligned_forward` 的口径(entry_lag=1: 次日开盘入场, h 日后收盘出场)。
    """
    v = np.asarray(fv, dtype=float)
    d = pd.DataFrame({"date": df["date"].values, "code": df["code"].values, "v": v,
                      "close": df["close"].values, "open": df["open"].values,
                      "pre_close": df["pre_close"].values})
    # 前向: 次日开盘入场 → h 日后收盘出场(逐股 trailing shift, 与引擎同构)
    g = d.groupby("code", sort=False)
    d["entry_open"] = g["open"].shift(-1)
    d["fwd_close"] = g["close"].shift(-h)
    d["fwd_ret"] = d["fwd_close"] / d["entry_open"] - 1.0
    # 可买性(S1 口径: 开盘跳空, 开盘即知)
    lim = np.where(d["code"].str.startswith(("688", "689")), 20.0,
                   np.where(d["code"].str.startswith(("300", "301")), 20.0, 10.0))
    lim_frac = (lim - 0.3) / 100.0
    gap = d["open"] / d["pre_close"] - 1.0
    d["buyable"] = gap.notna() & (gap < lim_frac)
    ss = d[d["fwd_ret"].notna() & d["buyable"]].copy()
    if len(ss) == 0:
        return {}
    ss["rk"] = ss.groupby("date")["v"].rank(pct=True, method="first")
    ss = ss[ss["v"].notna()]
    excess, baskets = [], {}
    for dt, gg in ss.groupby("date", sort=True):
        if len(gg) < 30:
            continue
        mask = (gg["rk"] >= 1.0 - SELECTION) if direction == "high" else (gg["rk"] <= SELECTION)
        sel = gg[mask]
        if len(sel) < 5:
            continue
        excess.append(sel["fwd_ret"].mean() - gg["fwd_ret"].mean())
        baskets[dt] = frozenset(sel["code"])
    ds = sorted(baskets)
    keep = [len(baskets[a] & baskets[b]) / max(len(baskets[a]), 1)
            for a, b in zip(ds, ds[1:]) if baskets[a]]
    return {
        "n_dates": len(baskets),
        "excess_mean": float(np.mean(excess)) if excess else None,
        "retention": float(np.mean(keep)) if keep else None,
        "turnover": 1.0 - float(np.mean(keep)) if keep else None,
    }


CACHE = os.path.join(os.environ.get("TEMP", "."), "finagent_probe_turnover_corr.pkl")


def main() -> int:
    import pickle
    if "--from-cache" in sys.argv and os.path.exists(CACHE):
        with open(CACHE, "rb") as fh:
            df, fvals = pickle.load(fh)
        print(f"[cache] 命中 {CACHE}: {len(df):,} 行, {len(fvals)} 因子", flush=True)
    else:
        df = load_base()
        print(f"[loader] stock_daily_qfq 面板 {len(df):,} 行 / {df['code'].nunique()} 只 / "
              f"{df['date'].min()}~{df['date'].max()}", flush=True)
        fvals, missing = {}, []
        for n in BASE_FACTORS:
            try:
                fvals[n] = fl.compute_factor(df, n, None)
            except Exception as e:
                missing.append((n, f"{type(e).__name__}: {e}"))
        print(f"[factors] 算出 {len(fvals)}/{len(BASE_FACTORS)}; 失败 {missing}", flush=True)
        try:
            with open(CACHE, "wb") as fh:
                pickle.dump((df[["date", "code", "close", "open", "pre_close"]], fvals), fh,
                            protocol=4)
            print(f"[cache] 已写 {CACHE}(临时目录, 非仓库/非 DB)", flush=True)
        except Exception as e:
            print(f"[cache] 写失败(不影响结论): {e}", flush=True)

    # ── 标定: 覆盖率阈值计数(同口径子集) ────────────────────────────────────
    print("\n=== 标定: 覆盖率阈值计数(子集 13 个因子 × 3 h, 同 §3d 口径)===")
    cov_rows = []
    for n, fv in fvals.items():
        c, cmin = daily_coverage(df, fv)
        cov_rows.append((n, c, cmin))
    n_ge20 = sum(1 for _, c, _ in cov_rows for h in HORIZONS if c >= 0.20)
    n_lt5 = sum(1 for _, c, _ in cov_rows for h in HORIZONS if c < 0.05)
    sub_units = len(cov_rows) * len(HORIZONS)
    print(f"  本探针子集: {len(cov_rows)} 因子 × {len(HORIZONS)} h = {sub_units} 单元")
    print(f"    >=20% 单元 = {n_ge20}/{sub_units}  |  <5% 单元 = {n_lt5}/{sub_units}")
    print(f"  文档 §3d 全集:  99 单元, >=20% = {ANCHOR_UNITS_GE20}/99, <5% = {ANCHOR_UNITS_LT5}/99")
    for n, c, cmin in cov_rows:
        print(f"    {n:16s} cov={c:8.2%}  min_daily={cmin:8.2%}")

    # ── ① 篮子换手率(成本模型的缺失输入) ───────────────────────────────────
    print(f"\n=== ① top-{SELECTION:.0%} 篮子日留存率(现行成本模型**从不测量**的量)===")
    print("    留存率 = |今日篮子 ∩ 上交易日篮子| / |篮子|; 更替率 = 1-留存率")
    print(f"    现行成本: 每只入选股每日收**一次全额往返**(BASE+ILLIQ), 与更替率**无关**")
    print(f"    {'factor':16s} {'dir':>4s} {'h':>3s} {'日均超额':>10s} {'留存率':>8s} "
          f"{'更替率':>8s} {'隐含持有天':>10s}")
    best_turn = []
    for n, fv in fvals.items():
        direction = fl.FACTOR_DIRECTION.get(n, "high")
        for h in HORIZONS:
            r = top_basket(df, fv, h, direction)
            if not r or r.get("turnover") is None:
                continue
            t = r["turnover"]
            hd = 1.0 / t if t > 1e-9 else float("inf")
            print(f"    {n:16s} {direction:>4s} {h:3d} {r['excess_mean']:10.4%} "
                  f"{r['retention']:8.4f} {t:8.4f} {hd:10.1f}")
            best_turn.append((n, h, t, hd, r["excess_mean"]))
    if best_turn:
        ts = np.array([x[2] for x in best_turn])
        print(f"\n    >>> 更替率分布: min={ts.min():.4f} p50={np.median(ts):.4f} max={ts.max():.4f}")
        print(f"    >>> 若成本模型按「持有 h 日的实际换手」而不是每日全额往返, "
              f"h=5/10/20 的直接成本应为现行的约 1/5 / 1/10 / 1/20 ×(更替率份额)")

    # ── ② 相关结构与有效独立数 ─────────────────────────────────────────────
    print(f"\n=== ② 子集因子逐日横截面 Spearman 相关 → 有效独立数 ===")
    dense = [n for n, fv in fvals.items() if daily_coverage(df, fv)[0] >= 0.80]
    print(f"    稠密子集(覆盖>=80%) = {len(dense)}: {dense}")
    mats = []
    allf = pd.DataFrame({n: fvals[n] for n in dense})
    for dt, gg in df.groupby("date", sort=True):
        if len(gg) < 100:
            continue
        sub = allf.loc[gg.index].rank(pct=True)
        # 固定 (n,n) 形状: min_periods 不足的格子留 NaN, 由外层 nanmean 逐格平均 ⇒ 不会 shape 漂移
        mats.append(sub.corr(method="spearman", min_periods=50).values)
    if mats:
        C = np.nanmean(np.stack(mats), axis=0)
        used = list(allf.columns)
        ev = np.linalg.eigvalsh(C)
        ev = ev[ev > 0]
        pr = (ev.sum() ** 2) / (ev ** 2).sum()
        print(f"    平均相关矩阵 {C.shape[0]}x{C.shape[0]}, 日均截面 {len(mats)} 天")
        print(f"    有效独立因子数(特征值参与率) = {pr:.2f} / {C.shape[0]}"
              f"   ⇒ 名义等权 z-score 高估独立性 {C.shape[0]/pr:.2f}×")
        print(f"    第一特征值占比 = {np.sort(ev)[::-1][0]/ev.sum():.1%}")
        pairs = [(used[i], used[j], C[i, j]) for i in range(C.shape[0])
                 for j in range(i + 1, C.shape[0]) if abs(C[i, j]) >= 0.7]
        pairs.sort(key=lambda x: -abs(x[2]))
        print(f"    |rho|>=0.7 近重复对 = {len(pairs)} 对 / {C.shape[0]*(C.shape[0]-1)//2} 对总")
        for a, b, r in pairs[:12]:
            print(f"       {a:16s} ~ {b:16s} rho={r:+.3f}")
        print("\n    与 size 的相关(检验「组合被 size 支配」的机制):")
        if "size" in used:
            i = used.index("size")
            for j, n in enumerate(used):
                if n != "size":
                    print(f"       size ~ {n:16s} rho={C[i, j]:+.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
