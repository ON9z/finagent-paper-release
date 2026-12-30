# -*- coding: utf-8 -*-
"""只读复算「横截面覆盖率 coverage」—— 为 F2/N2 的覆盖地板决策提供**实测**基线。

为什么需要: `docs/decision-coverage-floor-20260919.md` 的核心选择题（`COVERAGE_SPARSE_MIN`
3% vs 5%）**只取决于 `smart_analyst high h=5` 的覆盖值**落在 [3%,5%) 还是 <3%。
该值**没有任何现存产物记载**（jsonl 不存 coverage；npz 缓存只有 h20；p08 明标「二手证据/未实测」）。

⛔ 为什么不跑 `bt.backtest()`: 它会 `_increment_trial_count()` 写全局
`factor_trial_count.json`（只增不减），污染 DSR 的 T —— 而 DSR_N_TRIALS 正是另一条任务线。
本探针**只调用 factor_backtester 自己的取数/对齐辅助函数**（不是重新实现），
复刻 `_backtest_series:1071-1099` 的宇宙构造，然后数 `n_cov/n_uni`。
**不跑判定、不算 trial、不写任何文件。**

标定（必须先过）: 同一方法对两个**有文档记载**的值应复现 ——
  dt_inst_net  h5/h10 覆盖 ≈ 3.7%（`factor_library.py:530` / `factor_backtester.py:918` 双处）
  smart_analyst h10  覆盖 ≈ 2.98%（`docs/param-tuner-combo-report.md:186`）
标定不过 ⇒ 本探针的数不可用（宁可不给数，也不给错数）。

用法: python -X utf8 scripts/_probe_coverage_readonly.py
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np  # noqa: E402

from src.agent import factor_backtester as fb  # noqa: E402
from src.agent import factor_library as fl  # noqa: E402

DOCUMENTED = {
    ("dt_inst_net", 5): 0.037,
    ("dt_inst_net", 10): 0.037,
    ("smart_analyst", 10): 0.0298,
}
TARGETS = [
    ("smart_analyst", "high", 5),    # ← 决策的关键未知量
    ("smart_analyst", "high", 10),   # 标定锚点
    ("smart_analyst", "high", 20),
    ("dt_inst_net", "high", 5),      # 标定锚点
    ("dt_inst_net", "high", 10),     # 标定锚点
    ("dt_inst_net", "high", 20),
]


def coverage_of(df_all, factor: str, h: int) -> dict:
    """复刻 `_backtest_series` 的宇宙构造(1071-1099), 只统计覆盖, 不做选股/判定。"""
    bt = fb.FactorBacktester(horizon=h)
    df = df_all.copy()
    fv = fl.compute_factor(df, factor, None)
    df["f"] = fv.values
    since = fl.FACTORS[factor]["available_since"]
    df = df[df["date"] >= since].copy()
    df = fb._add_calendar_aligned_forward(df, h, 1)
    df["fwd_close"] = fb._sellable_exit_close(df, h)
    df["fwd_ret"] = df["fwd_close"] / df["entry_open"] - 1.0
    lim = fb._limit_pct_by_code(df)
    lim_frac = (lim - 0.3) / 100.0
    buyable = df["entry_gap"].notna() & (df["entry_gap"] < lim_frac)
    df = df[df["fwd_ret"].notna() & buyable].copy()

    covs, ndays, n_uni_tot, n_cov_tot = [], 0, 0, 0
    for _d, g in df.groupby("date", sort=False):
        if len(g) < 30:
            continue
        n_uni = len(g)
        gc = g[g["f"].notna()]
        n_cov = len(gc)
        if n_cov < 30:
            continue
        covs.append(n_cov / n_uni)
        ndays += 1
        n_uni_tot += n_uni
        n_cov_tot += n_cov
    return {
        "coverage": float(np.mean(covs)) if covs else None,
        "coverage_min": float(np.min(covs)) if covs else None,
        "coverage_max": float(np.max(covs)) if covs else None,
        "n_dates": ndays,
        "pooled": (n_cov_tot / n_uni_tot) if n_uni_tot else None,
    }


def main():
    print("== 只读覆盖率复算 | 不跑判定/不写 trial_count ==")
    df_all = fb.FactorBacktester(horizon=5)._data()["df"]
    print(f"   面板 {len(df_all)} 行 {df_all['date'].min()} ~ {df_all['date'].max()}\n")
    print(f"{'factor':16s} {'h':>3s} {'coverage':>10s} {'pooled':>9s} {'min':>8s} {'max':>8s} "
          f"{'n_dates':>8s}  标定")
    print("-" * 88)
    got = {}
    for factor, _dir, h in TARGETS:
        r = coverage_of(df_all, factor, h)
        got[(factor, h)] = r["coverage"]
        doc = DOCUMENTED.get((factor, h))
        mark = ""
        if doc is not None:
            rel = abs((r["coverage"] or 0) - doc) / doc
            mark = f"文档≈{doc:.2%} 偏差{rel:.0%} {'✅' if rel < 0.25 else '❌'}"
        print(f"{factor:16s} {h:>3d} {(r['coverage'] or float('nan')):>10.4%} "
              f"{(r['pooled'] or float('nan')):>9.4%} {(r['coverage_min'] or float('nan')):>8.2%} "
              f"{(r['coverage_max'] or float('nan')):>8.2%} {r['n_dates']:>8d}  {mark}")
    print("-" * 88)

    # ── 标定闸 ──
    print("\n【标定闸】方法必须先复现有文档记载的值, 否则本探针的数不可用:")
    ok = True
    for (factor, h), doc in DOCUMENTED.items():
        v = got.get((factor, h))
        if v is None:
            print(f"  ❌ {factor} h{h}: 无值")
            ok = False
            continue
        rel = abs(v - doc) / doc
        good = rel < 0.25
        ok &= good
        print(f"  {'✅' if good else '❌'} {factor} h{h}: 复算 {v:.4%} vs 文档 {doc:.2%} (偏差 {rel:.0%})")
    print(f"  ⇒ 标定{'通过' if ok else '未通过 —— 下面的决策数不得使用'}")

    sa5 = got.get(("smart_analyst", 5))
    print(f"\n【决策关键量】smart_analyst high h=5 覆盖 = "
          f"{sa5:.4%}" if sa5 is not None else "【决策关键量】缺失")
    if sa5 is not None and ok:
        floor3 = sa5 >= 0.03
        floor5 = sa5 >= 0.05
        print(f"  地板 3%: {'够得到 → 降地板会把它变成 NARROW' if floor3 else '够不到 → 降地板到 3% 仍然 FAIL'}")
        print(f"  地板 5%: {'够得到' if floor5 else '够不到 → 当前判 FAIL 的直接原因'}")
    elif sa5 is not None:
        print("  ⚠ 标定未过 ⇒ 此数**不可用于决策**（宁可不给数, 也不给错数）")


if __name__ == "__main__":
    main()
