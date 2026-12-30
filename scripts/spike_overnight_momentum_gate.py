"""P1 spike 第二步: 隔夜动量(做多高开/高隔夜收益)过全闸门。

承接 spike_t1_overnight_reversal.py 的发现: IC(overnight_t, total_next_t)=+0.026(t=+15.5) 显著为正,
即「隔夜收益」有正持续性(高开→次日总收益更高), 而日内收益反号(反转), 总动量被净掉。

本脚本把「隔夜动量」当条件化动量测: 用现有 gap 因子(open/pre_close-1) 方向翻成 high(做多高开),
过 backtest 全闸门 + sector,size 中性化, 判它是 α 还是低波/市值 β 马甲。
对照: gap direction=low(现有「做多低开」, 已死)。
"""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent.factor_backtester import FactorBacktester

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2018-01-01"


def _fmt(x):
    return "—" if x is None else f"{x:+.4f}"


def _run(bt, factor, direction, entry_lag, horizon):
    res = bt.backtest(factor, direction=direction, selection=0.10, horizon=horizon,
                      available_since=SINCE, entry_lag=entry_lag, neutralize="sector,size")
    test = res.get("test") or {}
    full = res.get("full") or {}
    v = res.get("verdict") or {}
    print(f"  {factor} dir={direction:4s} h={horizon:2d} lag={entry_lag}: "
          f"t={_fmt(test.get('excess_t'))} net_t={_fmt(test.get('excess_net_t'))} "
          f"neu_t={_fmt(test.get('excess_neutral_t'))} "
          f"net={_fmt(test.get('excess_net_per_horizon'))} "
          f"cov={_fmt(full.get('coverage'))} dsr={_fmt(v.get('dsr'))} "
          f"verdict={v.get('verdict')}", flush=True)
    return res


def main() -> int:
    bt = FactorBacktester(DB)
    t0 = time.time()
    bt._data()  # 预热(载入 qfq 11M 行, 后续 backtest 复用缓存)
    print(f"[load] {time.time() - t0:.0f}s", flush=True)

    print("\n== 隔夜动量: gap direction=high (做多高开) ==", flush=True)
    for h in [5, 20, 40]:
        _run(bt, "gap", "high", entry_lag=0, horizon=h)
    print("\n== 隔夜动量: entry_lag=1 对照(次日开盘入场) ==", flush=True)
    _run(bt, "gap", "high", entry_lag=1, horizon=20)
    print("\n== 对照: gap direction=low (现有「做多低开」, 已死) ==", flush=True)
    _run(bt, "gap", "low", entry_lag=0, horizon=20)
    return 0


if __name__ == "__main__":
    sys.exit(main())
