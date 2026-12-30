#!/usr/bin/env python
"""研报评级/目标价因子回测(妙想 MCP 家族1, 稀疏机构事件)。

数据已由 backfill_analyst_rating_akshare.py 回补全 4 年(35万条/4593只/103机构),
本脚本重跑两个因子:
  - analyst_rating: 评级共识分(低=最看多, direction=low)
  - analyst_upside: 目标价上行空间(高=预期涨幅大, direction=high)

用法: python scripts/backtest_analyst_factor.py [--horizon 5 20]
"""
from __future__ import annotations

import argparse
import json
import sys
import time

sys.path.insert(0, r"C:/Users/<USER>/finagent")
from src.agent.factor_backtester import FactorBacktester


def fmt(res: dict) -> str:
    te = res.get("test", {}) or {}
    tr = res.get("train", {}) or {}
    st = res.get("stability", {}) or {}
    return (
        f"verdict={res.get('verdict')} "
        f"test超额={te.get('excess_per_horizon', 0):+.4f} t={te.get('excess_t', 0):+.2f} "
        f"train超额={tr.get('excess_per_horizon', 0):+.4f} t={tr.get('excess_t', 0):+.2f} "
        f"子区间={st.get('chunks')}"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--horizon", type=int, nargs="+", default=[5, 20])
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    bt = FactorBacktester(horizon=5)
    cases = [
        ("analyst_rating", {}, "low"),
        ("analyst_upside", {}, "high"),
    ]
    for h in args.horizon:
        for name, p, d in cases:
            t0 = time.time()
            try:
                res = bt.backtest(name, p, direction=d, horizon=h)
                print(f"[{name} dir={d} h={h}] {fmt(res)} 耗时{time.time()-t0:.1f}s",
                      flush=True)
                if res.get("failed_gates"):
                    print(f"    失败闸门: {res['failed_gates']}", flush=True)
            except Exception as e:
                print(f"[{name} dir={d} h={h}] 异常: {type(e).__name__}: {e}",
                      flush=True)


if __name__ == "__main__":
    main()
