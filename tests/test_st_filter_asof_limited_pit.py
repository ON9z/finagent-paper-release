# -*- coding: utf-8 -*-
"""`st_filter` 的**时点维度**与 `limited_pit` 标记（总账 `#201`，用户 2026-10-09 裁「as_of+limited_pit 做」）。

本文件守三件事：
  ① `is_st_by_name(name, as_of)` 的**三态** —— `True` / `False` / `UNKNOWN`，且 `UNKNOWN` ⛔ 不是 `False`
  ② `is_st(symbol, as_of)` 取**当前**名字快照后走同一判定；查不到 ⇒ `UNKNOWN`（⛔ 不是 `False`）
  ③ `factor_backtester._finalize` 的**返回值里真的带** `limited_pit`（⭐ 真调，⛔ 不读源码文本）

⚠ 为什么要有 ③ 这一条：本仓有过「接线 ≠ 生效」（准则 09）⇒ 只证「代码里写了」不算数，
   必须证「它**出现在被消费的输出里**」。故本文件**真跑** `_finalize`。
"""
from __future__ import annotations

import sqlite3
import sys
from datetime import date

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, r"C:/Users/<USER>\finagent")

from src.agent import factor_backtester as fb                       # noqa: E402
from src.utils.st_filter import (                                  # noqa: E402
    LIMITED_PIT, LIMITED_PIT_NOTE, UNKNOWN, is_st, is_st_by_name, is_st_name,
)

TODAY = date(2026, 10, 9)


# ---------------------------------------------------------------- ① 三态
def test_unknown_is_none_and_is_not_false():
    """⭐ `UNKNOWN` 必须是 `None`，⛔ **不是** `False` —— 两者语义相反。"""
    assert UNKNOWN is None
    assert UNKNOWN is not False
    # 反向：若有人把它改成 False，上面第二条会红 ⇒ 这条断言不是恒真
    assert (UNKNOWN is not False) is True


@pytest.mark.parametrize("name,want", [
    ("ST荣科", True), ("*ST航图", True), ("SST中纺", True), ("S*ST石化", True),
    ("贵州茅台", False), ("", False), (None, False),
])
def test_is_st_name_unchanged(name, want):
    """现行 `is_st_name`（无 as_of 维度）行为一字未改。"""
    assert is_st_name(name) is want


@pytest.mark.parametrize("as_of", [None, TODAY, date(2026, 10, 10), "2026-10-09",
                                   "2026-10-09 14:30:00"])
def test_is_st_by_name_current_is_bool(as_of):
    """`as_of` 为 None / >= 今天 ⇒ 当前快照**就是**该时点的值 ⇒ 给 `bool`（⛔ 不给 UNKNOWN）。"""
    assert is_st_by_name("ST荣科", as_of, today=TODAY) is True
    assert is_st_by_name("贵州茅台", as_of, today=TODAY) is False


@pytest.mark.parametrize("as_of", [date(2026, 10, 8), "2016-01-04", "2020-05-01 09:30:00"])
def test_is_st_by_name_history_is_unknown(as_of):
    """⭐ 历史时点 ⇒ `UNKNOWN`：拿今天的名字倒推历史 = 前视/幸存者偏差（仓里无历史 ST 源）。"""
    assert is_st_by_name("ST荣科", as_of, today=TODAY) is UNKNOWN
    assert is_st_by_name("贵州茅台", as_of, today=TODAY) is UNKNOWN


def test_is_st_by_name_unparsable_is_unknown_not_false():
    """⚠ 解析不了的 `as_of` ⇒ `UNKNOWN`（判不了）⛔ 不是 `False`（判过、不是）。"""
    assert is_st_by_name("ST荣科", "昨天", today=TODAY) is UNKNOWN
    assert is_st_by_name("ST荣科", object(), today=TODAY) is UNKNOWN


# ------------------------------------------------------ ② is_st(symbol, as_of)
@pytest.fixture()
def stocks_db(tmp_path):
    p = tmp_path / "s.db"
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE stocks(code TEXT, name TEXT)")
    c.executemany("INSERT INTO stocks VALUES (?,?)",
                  [("600519", "贵州茅台"), ("000005", "ST星源")])
    c.commit()
    c.close()
    return str(p).replace("\\", "/")


def test_is_st_by_symbol_uses_current_snapshot(stocks_db):
    assert is_st("600519", db_path=stocks_db, today=TODAY) is False
    assert is_st("000005", db_path=stocks_db, today=TODAY) is True
    assert is_st("000005", "2019-01-01", db_path=stocks_db, today=TODAY) is UNKNOWN


def test_is_st_by_symbol_unknown_when_code_missing(stocks_db):
    """查不到该 code ⇒ `UNKNOWN` ⛔ 不是 `False`（把「不知道」写成「不是」= 静默放行 ST）。"""
    assert is_st("999999", db_path=stocks_db, today=TODAY) is UNKNOWN


def test_is_st_by_symbol_unknown_when_db_unreadable(tmp_path):
    assert is_st("600519", db_path=str(tmp_path / "nope.db"), today=TODAY) is UNKNOWN


def test_is_st_accepts_explicit_name_without_db():
    """调用方已持有名字时免一次查询（⚠ 传 `name` 就不该再连库）。"""
    assert is_st("600519", name="贵州茅台", db_path="::broken::", today=TODAY) is False
    assert is_st("000005", name="ST星源", db_path="::broken::", today=TODAY) is True


# ------------------------------------------- ③ 接线：真的出现在 _finalize 的输出里
def _mini_finalize() -> dict:
    """真调 `FactorBacktester._finalize`（合成面板，⛔ 不连库、⛔ 不走 __init__）。"""
    bt = fb.FactorBacktester.__new__(fb.FactorBacktester)
    bt.db_path, bt.horizon, bt._cache = "unused", 5, None
    n = 60
    rng = np.random.default_rng(0)
    r = pd.DataFrame({
        "date": pd.date_range("2026-01-01", periods=n).strftime("%Y-%m-%d"),
        "excess": rng.normal(0.002, 0.01, n),
        "ic": rng.normal(0.02, 0.05, n),
        "n_sel": rng.integers(50, 80, n),
        "top_ret": rng.normal(0.003, 0.012, n),
        "bench_ret": rng.normal(0.001, 0.008, n),
        "cov": rng.uniform(0.5, 0.9, n),
        "cost_top": rng.uniform(0.0005, 0.002, n),
    })
    r["excess_net"] = r["excess"] - 0.0005
    return bt._finalize(r, {}, {"factor": "probe", "horizon_days": 5,
                                "direction": "high", "selection": 0.1})


def test_limited_pit_is_in_the_returned_result():
    """⭐ 真·调用 ⇒ `limited_pit` **出现在返回值里**（⛔ 不是「源码里有这个字符串」）。"""
    res = _mini_finalize()
    assert LIMITED_PIT in res, "⛔ _finalize 的结果里没有 limited_pit"
    assert res[LIMITED_PIT] == LIMITED_PIT_NOTE
    assert "limited_pit" in res[LIMITED_PIT] and "#112" in res[LIMITED_PIT]


def test_limited_pit_does_not_change_the_verdict_shape():
    """⚠ 加键是**附加**的：`verdict` 结构一字未变（⛔ 不改判决）。"""
    res = _mini_finalize()
    assert set(res["verdict"]) >= {"verdict", "failed_gates", "gates"}
    assert res["verdict"]["verdict"] in ("PASS", "FAIL")


def test_presence_assertion_is_falsifiable(monkeypatch):
    """⭐ 反向喂靶（准则 10）：把标记的**键**换掉 ⇒ 上一条断言必须**变红**。

    ⚠ 若这里 `LIMITED_PIT` 仍然在，说明上一条断言的「绿」不是这个标记带来的（那条断言恒真）。
    """
    monkeypatch.setattr(fb, "LIMITED_PIT", "_not_the_key_anymore")
    res = _mini_finalize()
    assert "_not_the_key_anymore" in res          # 换个键名它照样写
    assert LIMITED_PIT not in res                 # ⇒ 原断言确实可被违反 ✓


# ------------------------------------------- ④ 回放引擎的报告也带标记（⛔ 防分叉）
def test_replay_report_carries_limited_pit():
    """⭐ 真调 `replay_sequence`（`driver.py:680`）：报告里带 `limited_pit`
    （⚠ 这里走的是**空日**路径，而它与正常运行那条 `return` **共用同一处
    `_PIT_MARK`** —— 见 `driver._PIT_MARK`）。

    ⚠ 诚实边界：非空日的重放要建隔离库 + 跑真数据，本测试**不跑**那条路
    （⛔ 不声称已覆盖）；本测试证的是「函数返回的报告里确实有这个键」+「两条路径同源」。
    """
    from src.replay import driver as dr
    res = dr.replay_sequence([], account="hunter")
    assert LIMITED_PIT in res
    assert res[LIMITED_PIT] == LIMITED_PIT_NOTE
    # 两条 return 共用同一处 ⇒ 改一处不会漏另一处
    assert dr._PIT_MARK == {LIMITED_PIT: LIMITED_PIT_NOTE}


# ------------------------------------------- ⑤ 生成闭环的【落盘记录】也带标记
# ⚠ 为什么必须有这一条（2026-10-09 实测）：`factor_generator._run_candidate` 消费 `_finalize`
#   结果是**挑键**转存（`rec[...] = res.get(...)`）⇒ `limited_pit` 被**静默丢掉**
#   （准则 09 接线≠生效）。本条走**真** `_run_candidate`，把**真** `_finalize` 的产物喂进去，
#   再从**落盘文件**读回 ⇒ 证「它出现在被消费的输出里」，⛔ 不是「源码里有这个字符串」。
def test_generator_survivor_record_carries_limited_pit(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace

    from src.agent import factor_generator as fg

    g = fg.FactorGenerator.__new__(fg.FactorGenerator)   # ⛔ 不走 __init__：不连库
    g.out_dir = tmp_path
    (tmp_path / "survived").mkdir()
    (tmp_path / "rejected").mkdir()
    g.since, g.direction, g.selection, g.horizon = "2020-01-01", "high", 0.10, 5
    g.novelty_hard, g.novelty_gray = 0.9, 0.7
    g._wl_probe = lambda code: []

    # ⭐ 用【真】`_finalize` 的产物当回测返回值（⛔ 不手搓字典 ⇒ 不靠我自己写的字面量）
    real = _mini_finalize()
    # ⚠ 只翻 `verdict` 这一格（合成随机面板必判 FAIL）⇒ 为走**存活**分支 —— 那是唯一
    #   会落盘 `rec` 的分支（rejected 分支只 `_save_rejected(code)`，⛔ 不落 rec）。
    #   ⭐ `limited_pit` 仍逐字来自真 `_finalize`（本行未碰它）。
    real["verdict"]["verdict"] = "PASS"
    g.bt = SimpleNamespace(backtest_generated=lambda *a, **k: real)

    # 把回测之前的闸门全部短路成「通过」（⛔ 它们不是本条的受测对象）
    ser = pd.Series([0.1, 0.2, 0.3])
    monkeypatch.setattr(g, "_run_sandbox", lambda *a, **k: (ser, ser, None))
    monkeypatch.setattr(fg, "ast_scan_sandbox", lambda code: [])
    monkeypatch.setattr(fg, "ast_scan_future", lambda code: [])
    monkeypatch.setattr(fg, "validate_contract", lambda fv, df: (True, ""))
    monkeypatch.setattr(fg, "check_future_dynamic", lambda *a, **k: (True, ""))
    monkeypatch.setattr(fg, "novelty", lambda *a, **k: (0.0, "none"))

    rec = g._run_candidate({"name": "probe", "code": "def compute(df):\n    return df"},
                           {"df": pd.DataFrame(), "t0": 0.0, "existing": [],
                            "parquet_path": "unused"})

    assert rec["status"] == "survived", rec.get("reject_reason")
    assert LIMITED_PIT in rec, "⛔ 存活记录的 rec 里没有 limited_pit（转存把它丢了）"
    # ⭐ 落到盘上的那一份也要有（⚠ 断言读的是**文件**，不是内存里的 dict）
    files = list((tmp_path / "survived").glob("*.json"))
    assert len(files) == 1, files
    on_disk = json.loads(files[0].read_text(encoding="utf-8"))
    assert on_disk[LIMITED_PIT] == LIMITED_PIT_NOTE
