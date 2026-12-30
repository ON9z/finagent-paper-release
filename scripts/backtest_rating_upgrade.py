#!/usr/bin/env python
"""rating_upgrade 因子(研报评级调高)单因子回测 + 与 dt_inst_net 组合检验。

验证两点:
  1. 横截面化的 rating_upgrade(近N日调高计数)能否复现事件研究的 alpha(调高 h=5 +0.51%)。
  2. 与 dt_inst_net(龙虎榜机构净买, 同家族)组合是否有增量(vs_best_single) ——
     有增量=两个稀疏机构事件互补, 无增量=同一「机构看多」维度冗余。

用法: python scripts/backtest_rating_upgrade.py
"""
from __future__ import annotations

import json
import sys
import time

sys.path.insert(0, r"C:/Users/<USER>/finagent")
from src.agent.factor_backtester import FactorBacktester


def fmt(res: dict) -> str:
    te = res.get("test", {}) or {}
    tr = res.get("train", {}) or {}
    st = res.get("stability", {}) or {}
    return (f"verdict={res.get('verdict')} "
            f"test超额={te.get('excess_per_horizon', 0):+.4f} t={te.get('excess_t', 0):+.2f} "
            f"IC={te.get('ic_mean', 0):+.4f} "
            f"train超额={tr.get('excess_per_horizon', 0):+.4f} t={tr.get('excess_t', 0):+.2f} "
            f"子区间={st.get('chunks')}")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    bt = FactorBacktester(horizon=5)

    print("== 单因子 rating_upgrade (direction=high) ==", flush=True)
    for days in [5, 10, 20]:
        t0 = time.time()
        res = bt.backtest("rating_upgrade", {"days": days}, direction="high")
        print(f"[days={days}] {fmt(res)} 耗时{time.time()-t0:.1f}s", flush=True)

    print("\n== 对照: dt_inst_net (direction=high) ==", flush=True)
    res = bt.backtest("dt_inst_net", {"days": 10}, direction="high")
    print(f"[dt_inst_net days=10] {fmt(res)}", flush=True)

    print("\n== 组合: rating_upgrade(5) + dt_inst_net(10) 等权做多 ==", flush=True)
    t0 = time.time()
    comp = bt.backtest_composite(
        [{"factor": "rating_upgrade", "params": {"days": 5}},
         {"factor": "dt_inst_net", "params": {"days": 10}}],
        [1, 1], direction="high")
    print(f"{fmt(comp)} 耗时{time.time()-t0:.1f}s", flush=True)
    vs = comp.get("vs_best_single")
    if vs:
        print(f"  vs_best_single: 最强单因子={vs.get('best_factor')}({vs.get('best_direction')}) "
              f"test超额={vs.get('best_test_excess', 0):+.4f}, "
              f"组合增量={vs.get('excess_gain', 0):+.4f}", flush=True)


if __name__ == "__main__":
    main()
