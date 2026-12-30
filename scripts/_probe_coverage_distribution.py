# -*- coding: utf-8 -*-
"""33 因子 × h5/10/20 的**横截面覆盖率全分布** —— 覆盖地板标定的真正依据。

为什么需要: `docs/decision-coverage-floor-20260919.md` 的推荐只基于 **2 个因子** 的覆盖率。
对全局常量 `COVERAGE_SPARSE_MIN` 下结论前, 必须知道**全 33 因子的分布**,
才看得出 3% / 5% 各切掉多少。这是 `work-style-instrument-calibration-first` 的直接要求
(先量基线, 再定阈值)。

⛔ 只读: 不跑 `bt.backtest()`(会写全局 `factor_trial_count.json`)。
⛔ 不写任何文件: 产出打到 stdout。

**优化 + 验证**: 逐 (factor,h) 忠实复刻要跑 99 次重活(~90min)。本探针改为
「每 h 对齐一次 + 每因子算一次因子值」(36 次重活), 再用**已有的 6 个标定值**验证等价性 ——
对不上就报失败并拒绝给结论(宁可不给数, 也不给错数)。

标定锚点(来自 `scripts/_probe_coverage_readonly.py` 的忠实版, 已对文档标定通过):
  smart_analyst h5=3.0818% h10=3.0804% h20=3.0772%
  dt_inst_net   h5=3.8352% h10=3.8323% h20=3.8274%

用法: python -X utf8 scripts/_probe_coverage_distribution.py
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.agent import factor_backtester as fb  # noqa: E402
from src.agent import factor_library as fl  # noqa: E402

HORIZONS = (5, 10, 20)
ANCHORS = {
    ("smart_analyst", 5): 0.030818,
    ("smart_analyst", 10): 0.030804,
    ("smart_analyst", 20): 0.030772,
    ("dt_inst_net", 5): 0.038352,
    ("dt_inst_net", 10): 0.038323,
    ("dt_inst_net", 20): 0.038274,
}
TOL = 2e-4          # 绝对容差(20bp); 优化版若不等价, 差异会远大于此


def build_universe(df_all: pd.DataFrame, h: int):
    """对齐一次, 返回 (universe_frame, 说明)。不依赖具体因子。"""
    df = df_all.copy()
    df = fb._add_calendar_aligned_forward(df, h, 1)
    df["fwd_close"] = fb._sellable_exit_close(df, h)
    df["fwd_ret"] = df["fwd_close"] / df["entry_open"] - 1.0
    lim = fb._limit_pct_by_code(df)
    lim_frac = (lim - 0.3) / 100.0
    buyable = df["entry_gap"].notna() & (df["entry_gap"] < lim_frac)
    return df[df["fwd_ret"].notna() & buyable]


def coverage_fast(uni: pd.DataFrame, fv: pd.Series, since: str) -> dict:
    """在**已对齐的宇宙**上数非空占比。fv 以原面板 index 对齐。"""
    d = uni[uni["date"] >= since]
    if d.empty:
        return {"coverage": None, "n_dates": 0}
    f = fv.reindex(d.index)
    ok = f.notna()
    grp = d.groupby("date", sort=False)
    n_uni = grp.size()
    n_cov = f[ok].groupby(d.loc[ok, "date"], sort=False).size().reindex(n_uni.index).fillna(0)
    m = (n_uni >= 30) & (n_cov >= 30)
    if not m.any():
        return {"coverage": None, "n_dates": 0}
    cov = (n_cov[m] / n_uni[m])
    return {"coverage": float(cov.mean()), "n_dates": int(m.sum()),
            "coverage_min": float(cov.min()), "coverage_max": float(cov.max())}


def main():
    print("== 33 因子 × h5/10/20 覆盖率全分布 | 只读 | 不跑 backtest() ==", flush=True)
    df_all = fb.FactorBacktester(horizon=5)._data()["df"]
    print(f"   面板 {len(df_all)} 行 {df_all['date'].min()} ~ {df_all['date'].max()}", flush=True)

    factors = sorted(fl.FACTORS.keys())
    print(f"   因子数 = {len(factors)}", flush=True)

    # 因子值算一次(每因子一次)
    print("\n算因子值 ...", flush=True)
    fvals = {}
    for i, f in enumerate(factors, 1):
        try:
            fvals[f] = fl.compute_factor(df_all, f, None)
        except Exception as e:  # noqa: BLE001
            fvals[f] = None
            print(f"   ⚠ {f} compute_factor 失败: {type(e).__name__}: {e}", flush=True)
        if i % 8 == 0:
            print(f"   ... {i}/{len(factors)}", flush=True)

    # 每 h 对齐一次
    print("\n对齐宇宙 ...", flush=True)
    uni_by_h = {}
    for h in HORIZONS:
        uni_by_h[h] = build_universe(df_all, h)
        print(f"   h={h:>2}: 宇宙 {len(uni_by_h[h])} 行", flush=True)

    # ── 计算 ──
    res: dict[tuple[str, int], dict] = {}
    for f in factors:
        fv = fvals.get(f)
        if fv is None:
            continue
        since = fl.FACTORS[f]["available_since"]
        for h in HORIZONS:
            res[(f, h)] = coverage_fast(uni_by_h[h], fv, since)

    # ── 验证闸: 必须复现忠实版的 6 个锚点 ──
    print("\n【验证闸】优化版必须复现忠实版锚点, 否则本表不得用于决策:", flush=True)
    ok = True
    for (f, h), want in ANCHORS.items():
        got = (res.get((f, h)) or {}).get("coverage")
        if got is None:
            print(f"  ❌ {f} h{h}: 无值")
            ok = False
            continue
        d = abs(got - want)
        good = d <= TOL
        ok &= good
        print(f"  {'✅' if good else '❌'} {f} h{h}: 优化 {got:.6%} vs 忠实 {want:.6%} (差 {d*100:.4f}pp)")
    print(f"  ⇒ 优化版{'等价, 全表可用' if ok else '不等价 —— 本表不得用于决策'}", flush=True)
    if not ok:
        return

    # ── 全表 ──
    print("\n" + "=" * 92, flush=True)
    print(f"{'factor':18s} {'h5':>10s} {'h10':>10s} {'h20':>10s}   {'min(h)':>9s}  3%?  5%?", flush=True)
    print("-" * 92, flush=True)
    rows = []
    for f in factors:
        if (f, HORIZONS[0]) not in res:
            continue
        cs = [res[(f, h)].get("coverage") for h in HORIZONS]
        cs_v = [c for c in cs if c is not None]
        if not cs_v:
            print(f"{f:18s} {'—':>10s} {'—':>10s} {'—':>10s}   (无数据)", flush=True)
            continue
        m = min(cs_v)
        rows.append((f, cs, m))
        def _lbl(x): return "✅" if x >= 0.03 else "❌"
        def _lbl5(x): return "✅" if x >= 0.05 else "❌"
        print(f"{f:18s} " + " ".join(
            (f"{c:>10.4%}" if c is not None else f"{'—':>10s}") for c in cs)
            + f"   {m:>9.4%}  {_lbl(m)}  {_lbl5(m)}", flush=True)
    print("-" * 92, flush=True)

    # ── 分布摘要(标定的真正依据) ──
    allc = np.array([r["coverage"] for (_f, _h), r in res.items()
                     if r.get("coverage") is not None])
    mins = np.array([m for _f, _cs, m in rows])
    print(f"\n【分布摘要】共 {len(allc)} 个 (factor,h) 单元 / {len(rows)} 个因子", flush=True)

    def q(a, name):
        ps = [1, 5, 10, 25, 50, 75, 90, 95, 99]
        s = " ".join(f"p{p}={np.percentile(a, p):.2%}" for p in ps)
        print(f"  {name:26s} {s}", flush=True)
    q(allc, "单元覆盖率(全部 factor×h)")
    q(mins, "因子最低覆盖率(min over h)")

    for thr in (0.03, 0.05, 0.10, 0.20):
        n_u = int((allc >= thr).sum())
        n_f = int((mins >= thr).sum())
        print(f"  阈值 {thr:>5.0%}: 单元 {n_u}/{len(allc)} ({n_u/len(allc):.0%}) | "
              f"因子(全 h 均达标) {n_f}/{len(rows)}", flush=True)

    print(f"\n  ⚠ NARROW 候选(因子级, 需 min>地板 才可能三档都进 [地板,20%)):", flush=True)
    lo = 0.03
    cand = [(f, cs[0], m) for f, cs, m in rows
            if 0.0 < m < 0.20 and any(lo <= c < 0.20 for c in cs if c is not None)]
    print(f"     在 [3%,20%) 内的因子数 = {len(cand)}", flush=True)
    for f, c5, m in sorted(cand, key=lambda x: x[2]):
        print(f"       {f:18s} h5={c5:.4%}  min={m:.4%}", flush=True)


if __name__ == "__main__":
    main()
