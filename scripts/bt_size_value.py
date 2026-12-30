#!/usr/bin/env python
"""size/value 因子诚实回测(市值/估值 4 年数据回补后接线验证)。

用法: python scripts/bt_size_value.py
"""
from __future__ import annotations
import sys, time, json
sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester

def main():
    bt = FactorBacktester(horizon=5)
    t0 = time.time()
    df = bt._data()["df"]
    print(f"[load] {len(df)} 行 耗时 {time.time()-t0:.0f}s", flush=True)
    for col in ["total_mv", "circ_mv", "pe_ttm", "pb"]:
        nn = df[col].notna().sum()
        print(f"  {col}: {nn}/{len(df)} ({nn/len(df)*100:.1f}%)", flush=True)

    # size 三档持有期 + 价值两因子
    jobs = [
        ("size", {}, "low", 5),
        ("size", {}, "low", 10),
        ("size", {}, "low", 20),
        ("pb", {}, "low", 10),
        ("pe_ttm", {}, "low", 10),
    ]
    for name, params, direction, h in jobs:
        t1 = time.time()
        res = bt.backtest(name, params, direction=direction, horizon=h)
        te = res.get("test", {}) or {}
        tr = res.get("train", {}) or {}
        print(f"\n=== {name} {direction} h={h} 耗时 {time.time()-t1:.0f}s ===", flush=True)
        print(json.dumps({
            "verdict": res.get("verdict", {}).get("verdict"),
            "failed_gates": res.get("verdict", {}).get("failed_gates"),
            "train_excess": tr.get("excess_per_horizon"), "train_t": tr.get("excess_t"),
            "test_excess": te.get("excess_per_horizon"), "test_t": te.get("excess_t"),
            "test_ic": te.get("ic_mean"), "test_ic_ir": te.get("ic_ir"),
            "stability_chunks": res.get("stability", {}).get("chunks"),
            "sfc": res.get("stability", {}).get("sign_consistent_frac"),
            "p_perm": res.get("p_value_permuted"),
            "n_dates_full": res.get("full", {}).get("n_dates"),
        }, ensure_ascii=False, default=str), flush=True)

if __name__ == "__main__":
    main()
