"""accrual_bs 组合测试 · **同口径**那一半 (2026-09-24 分片作业, 只读诊断)。

为什么要有这一份(与 `scripts/run_accrual_orth.py` 的 B1 分工):
  `FactorBacktester.backtest_composite()` 的起始日由 `fl.composite_available_since(components)`
  **自动取各分量的 max**, ⛔ **不接受 since 覆盖**。而 accrual_bs 属 fundamental
  (available_since=2016-04-30), C1/C2/C3 的分量都在 2016-01-04 ⇒ 加进 accrual 后组合起点
  自动后移 4 个月。若直接拿「基线(2016-01-04+)」比「扩展(2016-04-30+)」, 那是**口径变化**
  不是改善/恶化([[work-style-flip-same-caliber]])。
  ⇒ 本脚本用**同样既有**的两个零件 `fl.compute_composite()` + `bt.backtest_generated()`
    (后者**接受显式 since**)把两条腿钉在**同一个 since** 上, 得到可比的双向数值;
    并额外把基线在 2016-01-04/2016-04-30 各跑一次, **量出这 4 个月口径差本身多大**。
  ⛔ 不新造评判机制: 组合的构造仍走 `compute_composite`(与 backtest_composite 内部同一个函数),
    审判仍走 `backtest_generated` 的**同一套 11 闸门**。

⚠ `backtest_generated` 不产 `vs_best_single`(那是 `backtest_composite` 的特有输出)
  ⇒ 增量读数由 `scripts/run_accrual_orth.py` 的 B1 提供, 两份合起来读。

运行: python -m scripts.run_accrual_orth_b2 --out generated_factors/accrual_orth_b2.json
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np

from src.agent import factor_library as fl
from src.agent.factor_backtester import FactorBacktester
from scripts.run_accrual_orth import (ACC, ACC_ENTRY, ACC_SINCE, COMBOS, H, NAN_ZERO,
                                      SELECTION)

BASELINE_SINCE = "2016-01-04"


def _fmt(r: dict, tag: str, since: str, secs: float) -> dict:
    te = r.get("test") or {}
    v = r.get("verdict") or {}
    return {
        "tag": tag, "since_used": since, "seconds": round(secs, 1),
        "test_excess": te.get("excess_per_horizon"),
        "test_t": te.get("excess_t"),
        "test_net": te.get("excess_net_per_horizon"),
        "test_net_t": te.get("excess_net_t"),
        "train_net": (r.get("train") or {}).get("excess_net_per_horizon"),
        "train_net_t": (r.get("train") or {}).get("excess_net_t"),
        "ic_ir": te.get("ic_ir"),
        "dsr": v.get("dsr"), "pbo": (r.get("overfit") or {}).get("pbo"),
        "coverage": (r.get("full") or {}).get("coverage"),
        "capacity_med_amount": (r.get("full") or {}).get("capacity_med_amount"),
        "n_test_dates": te.get("n_dates"),
        "verdict": v.get("verdict"), "failed_gates": v.get("failed_gates"),
        "neutralized_test_excess": r.get("neutralized_test_excess"),
        "neutralized_test_t": r.get("neutralized_test_t"),
    }


def _mechanism_probe(df) -> dict:
    """accrual_bs 与 accrual_proxy 的**构造差**: 同分子、不同分母?

    代数: accrual_proxy=(eps_diluted−ocfps)/|bvps| =(dnp−cfo)/(shares·|bvps|)=(dnp−cfo)/|equity|
          accrual_bs   =(dnp−cfo)/total_assets
      ⇒ 若两者**分子相同**, 则 accrual_proxy = accrual_bs × ta/|equity| = accrual_bs/(1−debt_to_asset)。
      ⇒ 探针 = 算 corr(accrual_bs/(1−dta/100), accrual_proxy)。
        显著高于 corr(accrual_bs, accrual_proxy) ⇒ 「只差分母」坐实;
        仍不上去 ⇒ 分子也不同(或 debt_to_asset 口径不匹配) ⇒ 照实报, ⛔ 不硬套解释。
    """
    from scripts.run_accrual_orth import pooled_rank_corr
    acc = fl._accrual_bs(df).to_numpy(float)
    pro = fl.compute_factor(df, "accrual_proxy").to_numpy(float)
    dta = df["debt_to_asset"].to_numpy(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        adj = np.where(np.isfinite(dta) & (np.abs(1.0 - dta / 100.0) > 1e-6),
                       acc / (1.0 - dta / 100.0), np.nan)
    base = pooled_rank_corr(acc, pro)
    adjr = pooled_rank_corr(adj, pro)
    return {"corr_accrual_bs__accrual_proxy": base,
            "corr_accrual_bs_over_(1-dta)__accrual_proxy": adjr,
            "n_adj_finite": int(np.isfinite(adj).sum()),
            "dta_finite": int(np.isfinite(dta).sum()),
            "note": "全部为池化 Spearman(与 factor_units._domination 同口径)"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="generated_factors/accrual_orth_b2.json")
    ap.add_argument("--only", default="C1", help="只跑名字含该串的组合(省时)")
    ap.add_argument("--only-probe", action="store_true", help="只跑构造机制探针")
    args = ap.parse_args()

    t0 = time.time()
    bt = FactorBacktester()
    df = bt._data()["df"]
    print(f"[b2] df shape={df.shape} load={time.time()-t0:.0f}s", flush=True)

    fl.FACTORS["accrual_bs"] = ACC_ENTRY            # ← 仅内存登记, 进程退出即消失
    fl.FACTOR_DIRECTION["accrual_bs"] = "low"

    out: dict = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "df_shape": list(df.shape), "acc_since": ACC_SINCE,
                 "baseline_since_natural": BASELINE_SINCE,
                 "nan_zero": NAN_ZERO, "selection": SELECTION, "horizon": H,
                 "rows": []}

    try:
        out["mechanism_probe"] = _mechanism_probe(df)
        print(f"[b2] 构造机制探针: {json.dumps(out['mechanism_probe'], ensure_ascii=False)}",
              flush=True)
    except Exception as e:
        out["mechanism_probe"] = {"error": str(e)[:300]}
        print(f"[b2] 探针失败: {str(e)[:200]}", flush=True)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2, default=str)
    if args.only_probe:
        return 0

    def _call(fv, name, since):
        ts = time.time()
        r = bt.backtest_generated(fv, name, since, direction="high",
                                  selection=SELECTION, horizon=H)
        return _fmt(r, name, since, time.time() - ts)

    for cname, comps, ws in COMBOS:
        if args.only and args.only not in cname:
            continue
        print(f"\n[b2] ===== {cname} =====", flush=True)
        fv_base = fl.compute_composite(df, comps, ws, nan_zero=NAN_ZERO)
        for since in (BASELINE_SINCE, ACC_SINCE):
            rec = _call(fv_base, f"base::{cname}", since)
            rec["combo"] = cname
            rec["kind"] = "baseline"
            rec["components"] = [c["factor"] for c in comps]
            rec["weights"] = ws
            out["rows"].append(rec)
            print(f"  base since={since} net={rec['test_net']} net_t={rec['test_net_t']} "
                  f"t={rec['test_t']} dsr={rec['dsr']} cov={rec['coverage']} "
                  f"verdict={rec['verdict']} ({rec['seconds']}s)", flush=True)
        del fv_base
        gc.collect()
        for w in (-1, 1):
            fv_ext = fl.compute_composite(df, comps + [ACC], ws + [w], nan_zero=NAN_ZERO)
            rec = _call(fv_ext, f"{cname}+accrual(w={w:+d})", ACC_SINCE)
            rec["combo"] = cname
            rec["kind"] = "extended"
            rec["accrual_weight"] = w
            rec["components"] = [c["factor"] for c in comps] + ["accrual_bs"]
            rec["weights"] = ws + [w]
            out["rows"].append(rec)
            print(f"  ext w={w:+d} since={ACC_SINCE} net={rec['test_net']} "
                  f"net_t={rec['test_net_t']} t={rec['test_t']} dsr={rec['dsr']} "
                  f"cov={rec['coverage']} verdict={rec['verdict']} ({rec['seconds']}s)", flush=True)
            del fv_ext
            gc.collect()
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2, default=str)

    out["elapsed_s"] = round(time.time() - t0, 1)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n[b2] 完成 {out['elapsed_s']}s → {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
