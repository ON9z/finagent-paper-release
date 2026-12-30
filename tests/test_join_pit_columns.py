# -*- coding: utf-8 -*-
"""`_join_pit_columns` 的双向夹逼测试（2026-10-31 从 `_load_qfq` 内联块提出来时补）。

## 为什么要这条测试
该函数承载一条**不可违反**的约束：as-of join 之后 `report_date` 必须**原样还回去**
（`_asof_join_fundamental` 末尾会无条件把它改成本帧的报告期，而 `finance_pit` 结构性缺 Q4/年报
⇒ 不还原就会把 18 个既有基本面因子的报告期换成另一条数据源的口径）。
⇒ 本测试**两个方向都断言**：
  ① `report_date` **被改写的那种输入**下，函数跑完必须回到原值（「还原」方向）；
  ② 金额列确实按 `avail_date ≤ date` 前向填充（「真的接上了」方向，防止「什么都没做也算还原」）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent.factor_backtester import _join_pit_columns  # noqa: E402


def _df() -> pd.DataFrame:
    return pd.DataFrame({
        "code": ["000001"] * 4 + ["000002"] * 4,
        "date": ["2020-01-02", "2020-02-03", "2020-03-02", "2020-04-01"] * 2,
        # 这是 fi 那条源的报告期 —— 函数跑完之后必须逐字还是这些值
        "report_date": ["2019-09-30"] * 8,
        "close": [1.0] * 8,
    })


def _pit() -> pd.DataFrame:
    return pd.DataFrame({
        "code": ["000001"] * 2,
        "report_date": ["2019-09-30", "2020-02-20"],   # ⚠ 第二条**晚于** fi 的 2019-09-30
        "avail_date": ["2019-11-01", "2020-02-25"],
        "fpit_f1": [10.0, 20.0],
        "fpit_f2": [1.0, 2.0],
    })


def test_amounts_are_asof_filled_by_avail_date():
    out = _join_pit_columns(_df(), _pit())
    assert "fpit_f1" in out.columns and "fpit_f2" in out.columns
    got = out.loc[out["code"] == "000001", "fpit_f1"].tolist()
    # 2020-01-02 已过 avail 2019-11-01 ⇒ 10 ; 2020-02-03 未到 2020-02-25 ⇒ 仍是 10 ;
    # 2020-03-02 / 04-01 已过 2020-02-25 ⇒ 20
    assert got == [10.0, 10.0, 20.0, 20.0], got
    # 000002 在 pit 里没有行 ⇒ 全 NaN（⛔ 不是 0）
    assert out.loc[out["code"] == "000002", "fpit_f1"].isna().all()


def test_report_date_is_restored_to_the_fi_value():
    out = _join_pit_columns(_df(), _pit())
    # ⚠ 这一条是**双向夹逼**的另一半：若函数没做还原，000001 在 2020-03-02 之后会变成 2020-02-20
    assert out["report_date"].tolist() == ["2019-09-30"] * 8, out["report_date"].tolist()


def test_empty_pit_returns_frame_untouched():
    df = _df()
    out = _join_pit_columns(df, pd.DataFrame(columns=["code", "report_date", "avail_date", "fpit_f1"]))
    assert out is df
    assert list(out.columns) == ["code", "date", "report_date", "close"]
    assert out["report_date"].tolist() == ["2019-09-30"] * 8
