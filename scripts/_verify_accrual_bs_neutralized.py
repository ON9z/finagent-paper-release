"""独立复核前分片的一条**具体主张**(2026-09-24 分片作业):

  主张(逐字转述自 `finagent-accrual-bs-verdict.md`):
    「raw t≈0.77–1.07, 但**行业+市值中性化后** excess 转大 / **t=2.23/2.29/2.27**
     (三 horizon 全 >2, 且无 neutralize_warning)⇒ 原始因子的 size/sector 暴露吃掉了残差 alpha。
     ⚠ 但本项目中性化只是报告项不改判决, 且这是「3 horizon × 2 口径」里挑出的有利格
     = 多重比较, **不作为 PASS**, 仅登记为观察。」

  为什么值得单独核: 这是该因子三栏里**唯一指向「长处」的定量线索**
  (①(d))。⛔ 但它同时是**多重比较里挑出来的有利格** ⇒ 复核要报**全部格**,
  ⛔ 不能只报那一格([[work-style-answer-the-asked-list]] 的反面: 只报有利格 = 挑格子)。

  口径(⛔ 与作业单一致, 不改定义/不调参): fv = `fl._accrual_bs(df)`(直接调用, 不重写);
    since=2016-04-30(declared available_since) · direction=low(Sloan 原假设) ·
    selection=0.10 · horizon ∈ {5,10,20} · `neutralize='sector,size'`(默认)。
  ⚠ 走 `backtest_generated`(每次只一份 `_backtest_series`)而非 `backtest_composite`,
    理由见 [[finagent-factorpnl-rebuild-oom-fix]] §2026-09-24(16GB 机的并发放大 OOM)。

输出: **3 horizon × 2 口径 = 6 格全报**, 外加 `neutralize_warning` 原文。
运行: python -m scripts._verify_accrual_bs_neutralized --out generated_factors/accrual_neut.json
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent import factor_library as fl
from src.agent.factor_backtester import FactorBacktester

SINCE = "2016-04-30"
SELECTION = 0.10
HORIZONS = (5, 10, 20)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="generated_factors/accrual_neut.json")
    ap.add_argument("--db", default=None)
    args = ap.parse_args()

    t0 = time.time()
    bt = FactorBacktester(args.db) if args.db else FactorBacktester()
    df = bt._data()["df"]
    print(f"[neut] df shape={df.shape} load={time.time()-t0:.0f}s", flush=True)
    fv = fl._accrual_bs(df)
    print(f"[neut] accrual_bs 非空={int(fv.notna().sum())} median={fv.median():.6f}", flush=True)

    rows = []
    for h in HORIZONS:
        ts = time.time()
        r = bt.backtest_generated(fv, "accrual_bs", SINCE, direction="low",
                                  selection=SELECTION, horizon=h)
        te = r.get("test") or {}
        v = r.get("verdict") or {}
        rec = {
            "horizon": h, "since": SINCE, "direction": "low", "selection": SELECTION,
            "neutralize": r.get("neutralize", "sector,size"),
            # ── 原始(未中性化)口径 ──
            "raw_excess": te.get("excess_per_horizon"),
            "raw_t_naive": te.get("excess_t_naive"),
            "raw_t_nw": te.get("excess_t"),
            "raw_net": te.get("excess_net_per_horizon"),
            "raw_net_t": te.get("excess_net_t"),
            # ── 行业+市值中性化(报告项, 不硬改判决) ──
            "neut_excess": r.get("neutralized_test_excess"),
            "neut_t": r.get("neutralized_test_t"),
            "neutralize_warning": r.get("neutralize_warning"),
            # ── 其余现场 ──
            "coverage": (r.get("full") or {}).get("coverage"),
            "ic_ir": te.get("ic_ir"),
            "dsr": v.get("dsr"),
            "verdict": v.get("verdict"),
            "failed_gates": v.get("failed_gates"),
            "seconds": round(time.time() - ts, 1),
        }
        rows.append(rec)
        print(f"  h={h:2d} raw: ex={rec['raw_excess']} t_naive={rec['raw_t_naive']} "
              f"t_nw={rec['raw_t_nw']} | neut: ex={rec['neut_excess']} t={rec['neut_t']} "
              f"| warn={rec['neutralize_warning']} | verdict={rec['verdict']} "
              f"({rec['seconds']}s)", flush=True)
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump({"rows": rows, "elapsed_s": round(time.time() - t0, 1)},
                      f, ensure_ascii=False, indent=2, default=str)
        gc.collect()

    print("\n[neut] ⚠ 6 格全报(3 horizon × 2 口径), 不挑格子:", flush=True)
    n_over2 = sum(1 for r in rows if (r["neut_t"] or 0) >= 2.0)
    print(f"[neut] 中性化 t>=2 的格数: {n_over2}/{len(rows)}; "
          f"原始 t_nw>=2 的格数: {sum(1 for r in rows if (r['raw_t_nw'] or 0) >= 2.0)}/{len(rows)}",
          flush=True)
    print(f"[neut] 前分片声称 2.23/2.29/2.27 ⇒ 实测 "
          f"{[r['neut_t'] for r in rows]}", flush=True)
    print(f"\n[neut] 完成 {time.time()-t0:.0f}s → {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
