"""应计因子(资产负债表口径) → `backtest_generated` 全闸门回测(2026-09-24 分片作业)。

与 `scripts/run_researched_factors.py` **逐字同惯例**: 候选因子 compute 定义在
`src/agent/factor_library.py`(单一实现处), 本脚本只调用 + 打判决, **不新造任何评判机制**:

  走 `FactorBacktester.backtest_generated()` —— 它复用 `_backtest_series` + `_finalize` +
  `_verdict` 的**全部 11 道闸门**(PBO/置换/DSR去膨胀/覆盖/缺失机制/数据契约/NW-t/容量/成本净额),
  与手写登记因子**同审判**。⛔ 没有简化版, ⛔ 没有跳过任何闸门。

⛔ **本脚本不登记 FACTORS**: ⚠⚠ **2026-10-31 起，本句给出的理由已失效** —— `DSR_N_TRIALS` 已冻结为
   整数字面量（用户裁决），**登记 FACTORS 不再推动它**。⭐ 但**结论不变**：仍然不登记（登记会影响
   `factor_registry` 的一致性 / 产生 W-7 级 orphan，与本常量无关）。以下原文保留：
   登记会把 `factor_backtester.DSR_N_TRIALS` 从 44 推到 45,
   ⚠⚠ **2026-09-30 补注（⚠ 下列数字已过期，⛔ 原文保留）**：那一句写于 `len(FACTORS)=44` 的时代。
   ⭐ 现在 `len(FACTORS)=48`、而 `DSR_N_TRIALS=45`（⭐ 那是【**独立假设数**】口径：48 − 3 个同源登记，
   见 `factor_library.NON_INDEPENDENT_FACTORS`）⇒ ⚠ **常量恰好也是 45，但与本段说的「登记一个因子
   把它推上去」不是同一件事** —— ⭐ 别把它读成「那件事已经发生过」。⚠ 而本段的**结论不变**：
   ⛔ 本脚本仍**不登记** FACTORS ✓
   ⚠⚠ **2026-10-31 16:3x 再加一层（上两层的数字均已过期，⛔ 原文一律保留）**：今天实测
   `len(FACTORS)=61`、`NON_INDEPENDENT_FACTORS=5`（⇒ 库内独立数 **56**）、`DSR_N_TRIALS=**61**`
   （= 56 + FN-4 的 `k_ind`=5，见 `docs/audit-20261031/fn4-backtest-ntrials-prereg-20261031.md` §3）。
   ⛔ **别把 `DSR_N_TRIALS=61` 与 `len(FACTORS)=61` 当同一个数** —— 那是巧合。
   而那会**改动库内其余 44 个因子的 DSR 判决**(见该常量自身注释「必须同步重跑受影响的判决定论」),
   且 `factor_registry` 若不同步就会再多一条 W-7 级的 orphan(本分片禁止写生产库)。
   ⇒ 采「研究轨先跑、存活后再单独登记」的既有先例(09-19 那 11 个因子即如此)。

运行(重活, 前台跑):
  python -m scripts.run_accrual_bs
  python -m scripts.run_accrual_bs --since 2018-01-01 --direction low --horizons 5,10,20
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent import factor_library as fl
from src.agent.factor_backtester import FactorBacktester

TRIAL_COUNTER = r"<EXCLUDED_DATA_ROOT>\database\factor_trial_count.json"


def _read_counter() -> int | None:
    try:
        with open(TRIAL_COUNTER, "r", encoding="utf-8") as f:
            return int(json.load(f).get("trial_count", 0))
    except (OSError, ValueError):
        return None


def _fmt(res: dict) -> dict:
    """把一条判决压成报告用的平坦记录(只取数, 不做任何再解释)。"""
    te = res.get("test") or {}
    tr = res.get("train") or {}
    fu = res.get("full") or {}
    v = res.get("verdict") or {}
    return {
        "factor": res.get("factor"),
        "direction": res.get("direction"),
        "horizon": res.get("horizon_days"),
        "since": res.get("available_since"),
        "verdict": v.get("verdict"),
        "failed_gates": v.get("failed_gates"),
        "dsr": v.get("dsr"),
        "trial_count_constant": v.get("trial_count"),
        # test 口径
        "test_excess": te.get("excess_per_horizon"),
        "test_t": te.get("excess_t"),
        "test_t_naive": te.get("excess_t_naive"),
        "test_net": te.get("excess_net_per_horizon"),
        "test_net_t": te.get("excess_net_t"),
        "test_n_dates": te.get("n_dates"),
        # train 口径(同号闸门)
        "train_excess": tr.get("excess_per_horizon"),
        "train_t": tr.get("excess_t"),
        # 覆盖/容量/稳定性
        "coverage": fu.get("coverage"),
        "capacity_med_amount": fu.get("capacity_med_amount"),
        "sign_consistent_frac": (res.get("stability") or {}).get("sign_consistent_frac"),
        "p_value_permuted": res.get("p_value_permuted"),
        "pbo": (res.get("overfit") or {}).get("pbo"),
        "neutralized_test_excess": res.get("neutralized_test_excess"),
        "neutralized_test_t": res.get("neutralized_test_t"),
        "ic_ir": te.get("ic_ir"),
        "data_contract_all_pass": (res.get("data_contract") or {}).get("all_pass"),
        "regime_warning": (res.get("regime_stability") or {}).get("warning"),
        "narrow_note": v.get("narrow_note"),
        "gates": v.get("gates"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="accrual_bs → backtest_generated 全闸门回测")
    ap.add_argument("--since", default="2016-04-30",
                    help="回测起点(默认=declared available_since, 用满基本面全历史)")
    ap.add_argument("--selection", type=float, default=0.10)
    ap.add_argument("--direction", default="low", choices=["low", "high"],
                    help="low=做多低应计(Sloan 原假设方向, 主口径)")
    ap.add_argument("--horizons", default="5,10,20")
    ap.add_argument("--db", default=r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    ap.add_argument("--out", default=None, help="结果 JSON 落盘路径(可选)")
    args = ap.parse_args()

    horizons = [int(x) for x in args.horizons.split(",") if x.strip()]
    before = _read_counter()

    bt = FactorBacktester(args.db)            # 一次载入 df, 全部 horizon 复用
    data = bt._data()
    df = data["df"]
    need = ["deducted_net_profit", "total_assets", "cfo_to_assets", "report_date"]
    print(f"[accrual_bs] df shape={df.shape}  since={args.since}  direction={args.direction}",
          flush=True)
    print(f"[accrual_bs] 必需列在场: "
          f"{ {c: (c in df.columns) for c in need} }", flush=True)
    missing = [c for c in need if c not in df.columns]
    if missing:
        print(f"[accrual_bs] ERROR: 缺列 {missing} —— 加载层 SELECT 未接上, 中止(不静默跳过)",
              flush=True)
        return 2
    nn = df["total_assets"].notna().sum()
    print(f"[accrual_bs] total_assets 非空行={int(nn)}  report_date 非空={int(df['report_date'].notna().sum())}",
          flush=True)

    fv = fl._accrual_bs(df)
    print(f"[accrual_bs] 因子值: 非空={int(fv.notna().sum())}  "
          f"median={fv.median():.6f}  p1={fv.quantile(.01):.4f}  p99={fv.quantile(.99):.4f}",
          flush=True)

    records = []
    for h in horizons:
        try:
            res = bt.backtest_generated(fv, "accrual_bs", args.since,
                                        direction=args.direction,
                                        selection=args.selection, horizon=h)
            rec = _fmt(res)
            records.append(rec)
            print(f"  [accrual_bs h={h:2d} dir={args.direction:4s}] verdict={rec['verdict']:7s} "
                  f"ex={rec['test_excess']} t={rec['test_t']} net={rec['test_net']} "
                  f"net_t={rec['test_net_t']} cov={rec['coverage']} dsr={rec['dsr']}", flush=True)
            print(f"       fail={rec['failed_gates']}", flush=True)
        except Exception as e:  # 单点失败不吞掉其余 horizon
            print(f"  [accrual_bs h={h:2d}] ERROR: {str(e)[:200]}", flush=True)
            records.append({"factor": "accrual_bs", "direction": args.direction,
                            "horizon": h, "verdict": "ERROR", "error": str(e)[:300]})
        finally:
            gc.collect()

    after = _read_counter()
    print(f"\n[accrual_bs] trial_counter {before} -> {after} (ΣΔ={None if before is None or after is None else after - before})",
          flush=True)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2, default=str)
        print(f"[accrual_bs] 结果已落盘 {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
