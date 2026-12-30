# -*- coding: utf-8 -*-
"""`GridBacktester._metrics` 的回归锁 —— 锁住 2026-10-02 修的那个**基线缺陷**。

## 背景（账本 `44` 重跑时实测出来的）
`grid_backtester.py` 原写 `fair_ret = base_pct * buyhold_ret`，注释断言
「网格平均暴露≈base」，报告还把它标成「公平基线」。⛔ 那条断言**从来没被量过**，
且实测不成立：8 只 2016 起的真 ETF / 2611 天，网格**实际**平均暴露 0.025~0.581，
**7/8 偏离 0.50 超 0.05**（最坏 159934 黄金 ETF：0.025）⇒ α 被算歪最多 **145pp**。

## 这个测试锁什么
① `mean_exposure` 真按 `shares*close/equity` 逐日算 ⇒ 与手算值一致；
② `fair_return_measured` 用的是**实测**敞口，⛔ 不是 `base_pct`；
③ ⭐ **双向**：敞口 ≠ base 时，两个口径的 α **必须不同**（否则这条锁对
   「退回旧写法」失明 —— 本仓 `work-style-one-sided-assertion-blind-to-loosening`）。

⛔ 不连库：合成 `daily` 列表直接喂 `_metrics`。
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.agent.grid_backtester import GridBacktester, GridConfig  # noqa: E402


def _bt(**kw) -> GridBacktester:
    cfg = GridConfig(code="TEST", **kw)
    return GridBacktester(cfg)


def _daily(shares, closes, cash=0.0):
    """按 (股数, 收盘) 造 daily；equity = shares*close + cash。"""
    out = []
    for i, (sh, cl) in enumerate(zip(shares, closes)):
        out.append({"date": "2020-01-%02d" % (i + 1), "close": float(cl),
                    "level": 0, "shares": float(sh),
                    "cash": float(cash), "equity": float(sh) * float(cl) + float(cash),
                    "in_range": True})
    return out


def _df(closes):
    import pandas as pd
    return pd.DataFrame({"date": ["2020-01-%02d" % (i + 1) for i in range(len(closes))],
                         "open": closes, "high": closes, "low": closes,
                         "close": [float(c) for c in closes]})


def test_mean_exposure_is_measured_not_assumed():
    """① 敞口必须【量】出来；② 基线必须用实测敞口。"""
    bt = _bt(base_pct=0.50, lot=None)
    bt.df = _df([10.0, 20.0, 40.0])
    # 场景：价格一路涨 ⇒ 股数一路减 ⇒ 敞口远低于 base_pct
    daily = _daily(shares=[50, 10, 2], closes=[10.0, 20.0, 40.0], cash=1000.0)
    m = bt._metrics(daily, realized=0.0)

    # ① 手算：50*10/1500 = 0.3333 ; 10*20/1200 = 0.1667 ; 2*40/1080 = 0.0741
    expect = (50 * 10 / 1500.0 + 10 * 20 / 1200.0 + 2 * 40 / 1080.0) / 3
    assert m["mean_exposure"] == pytest.approx(expect, abs=1e-9), \
        "mean_exposure 不是按 shares*close/equity 逐日算的"

    # ② 实测敞口基线 = 实测敞口 × 全仓持有收益
    assert m["fair_return_measured"] == pytest.approx(
        m["mean_exposure"] * m["buyhold_return"], abs=1e-12)
    assert m["harvest_measured"] == pytest.approx(
        m["grid_return"] - m["fair_return_measured"], abs=1e-12)


def test_two_baselines_differ_when_exposure_differs_from_base():
    """③ 双向锁：敞口 ≠ base ⇒ 两个口径的 α 必须不同。

    ⚠ 若有人把实现退回成只用 `base_pct`（或让 mean_exposure 恒等于 base_pct），
      这条会红 —— ⛔ 单向断言对「放松」方向失明，故这里断言的是【不等】。
    """
    bt = _bt(base_pct=0.50, lot=None)
    bt.df = _df([10.0, 40.0])
    daily = _daily(shares=[10, 1], closes=[10.0, 40.0], cash=5000.0)
    m = bt._metrics(daily, realized=0.0)

    assert m["mean_exposure"] != pytest.approx(0.50, abs=0.05), \
        "本例敞口本就远离 0.50，量出来却贴着 base ⇒ 多半是退回了假设值"
    assert m["harvest"] != pytest.approx(m["harvest_measured"], abs=1e-9), \
        "两个口径的 α 相同 ⇒ mean_exposure 多半没真的进基线"


def test_zero_equity_day_does_not_crash():
    """边界：equity==0 的那天必须被跳掉，⛔ 不是把 NaN 混进均值。"""
    bt = _bt(lot=None)
    bt.df = _df([10.0, 10.0])
    d = _daily(shares=[10, 0], closes=[10.0, 10.0])
    d[1]["equity"] = 0.0          # 人为造一个 0 权益
    m = bt._metrics(d, realized=0.0)
    assert m["mean_exposure"] == pytest.approx(1.0, abs=1e-9)  # 只剩第一天 = 100% 仓
