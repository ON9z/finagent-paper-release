"""#268 股东户数变化(holder_change) 冒烟 + 全闸门回测。

采集已完成: 5272 只 / 559767 行 / 失败 0 / 空 1919(结构性无披露, 非限流)。
holder_change 已注册进 factor_library(direction=low, 做多户数减少=筹码集中), 走标准 backtest() 全闸门。

运行: python -m scripts.backtest_holder_change
"""
from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent.factor_backtester import FactorBacktester

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = os.path.join(os.path.dirname(__file__), "..", "generated_factors", "holder_change_result.json")


def main() -> int:
    t0 = time.time()
    bt = FactorBacktester(DB)
    df = bt._data()["df"]
    print(f"[holder] df shape={df.shape} 用时 {time.time() - t0:.0f}s", flush=True)

    # ── 冒烟: 覆盖 + 值域健全 ──
    hc = df["holder_change"]
    n_all = int(hc.notna().sum())
    n_total = len(hc)
    n_codes = int(df.loc[hc.notna(), "code"].nunique())
    print(f"[holder] 冒烟: 非NaN {n_all}/{n_total} ({n_all / n_total:.1%}), 覆盖股票 {n_codes} 只",
          flush=True)
    print(f"[holder] 冒烟: min={hc.min():.4f} max={hc.max():.4f} mean={hc.mean():.4f} "
          f"std={hc.std():.4f}", flush=True)

    # ── 全闸门回测 ──
    res = bt.backtest("holder_change", direction="low", selection=0.10,
                      available_since="2018-01-01")
    v = res.get("verdict") or {}
    test = res.get("test") or {}
    full = res.get("full") or {}
    print(f"[holder] 回测: verdict={v.get('verdict')} test_t={test.get('excess_t')} "
          f"net={test.get('excess_net_per_horizon')} cov={full.get('coverage')}", flush=True)
    if v.get("failed_gates"):
        print(f"[holder] failed_gates={v['failed_gates']}", flush=True)
    if v.get("narrow_note"):
        print(f"[holder] narrow_note={v['narrow_note']}", flush=True)
    if v.get("neutralize_warning"):
        print(f"[holder] neutralize_warning={v['neutralize_warning']}", flush=True)

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"smoke": {"n_all": n_all, "n_codes": n_codes,
                             "min": float(hc.min()), "max": float(hc.max()),
                             "mean": float(hc.mean()), "std": float(hc.std())},
                   "result": res}, f, ensure_ascii=False, indent=2, default=str)
    print(f"[holder] 结果 → {OUT} 总用时 {time.time() - t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
