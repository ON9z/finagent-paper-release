# -*- coding: utf-8 -*-
"""因子 → 列映射（``src/research/inputs.py``）回归锁（研究翼 R0b）。"""
from __future__ import annotations

import pytest

from src.agent import factor_library as fl
from src.research.inputs import (
    PRICE_CORE_COLUMNS,
    UnsupportedColumn,
    required_columns_for_factor,
    required_columns_for_spec,
)


def test_every_registered_factor_maps_to_a_nonempty_supported_set():
    # ⚠ 不写死因子数：工作区 factor_library 有 61 个（另一窗口的未提交工作），
    #   clean HEAD 上是 48 个。本测试的判据是「**每一个已注册**因子都映射到非空集」，
    #   与数量无关；写死 61 会让提交版在 clean 树上假红。
    assert len(fl.FACTORS) > 0
    # 本测试必须能在 clean HEAD 上 import（⛔ 不 import src.research.panel：
    # 它 import 了未跟踪的 finance_pit_factors）。用 raw_columns() 作为权威列表。
    supported = {r["name"] for r in fl.raw_columns()} | {"holder_change"}
    for name in fl.FACTORS:
        got = required_columns_for_factor(name)
        assert got, f"{name} 返回空集"
        assert got <= supported, f"{name} 要求了不支持的列 {got - supported}"


def test_momentum_does_not_require_fundamental_or_pit_families():
    got = required_columns_for_factor("ret")
    assert got == {"close"}
    assert not any(c.startswith("fpit_") for c in got)
    assert "roe_avg" not in got and "analyst_score" not in got


def test_unknown_factor_is_rejected_not_fallen_back_to_full_panel():
    with pytest.raises(UnsupportedColumn):
        required_columns_for_factor("mom_20")       # 未注册的因子名
    with pytest.raises(UnsupportedColumn):
        required_columns_for_factor("")


def test_unknown_input_is_rejected(monkeypatch):
    monkeypatch.setitem(fl.FACTORS, "_r0b_bad", {
        "description": "test", "available_since": "2016-01-01",
        "params": {}, "compute": lambda df: df["close"], "unit": "x",
        "inputs": ["not_a_real_column"],
    })
    with pytest.raises(UnsupportedColumn):
        required_columns_for_factor("_r0b_bad")


def test_single_factor_spec_adds_price_core():
    spec = {"factor": "ret", "params": {"days": 20}, "direction": "high"}
    got = required_columns_for_spec(spec)
    assert got == {"close"} | set(PRICE_CORE_COLUMNS)


def test_composite_spec_is_the_union_of_component_inputs():
    spec = {
        "components": [
            {"factor": "ret", "params": {"days": 20}},
            {"factor": "roe"},                      # inputs = ["roe_avg"]
        ],
        "weights": [1, 1],
    }
    got = required_columns_for_spec(spec)
    assert got == {"close", "roe_avg"} | set(PRICE_CORE_COLUMNS)
    assert "analyst_score" not in got


def test_composite_spec_rejects_unknown_component():
    spec = {"components": [{"factor": "no_such_factor"}], "weights": [1]}
    with pytest.raises(UnsupportedColumn):
        required_columns_for_spec(spec)
    with pytest.raises(UnsupportedColumn):
        required_columns_for_spec({"components": ["not-a-dict"], "weights": [1]})
    with pytest.raises(UnsupportedColumn):
        required_columns_for_spec({"neither": "nor"})
