# -*- coding: utf-8 -*-
"""组合风险闸：明确违规必须红；未知 VaR 不许冒充通过；影子不改权重。"""
from __future__ import annotations

import pytest

from src.portfolio.risk_gate import evaluate_targets

_PRICES = {"A": 10.0, "B": 20.0, "C": 30.0, "D": 40.0}
_IND = {"A": "bank", "B": "tech", "C": "tech", "D": "energy"}


def _returns(n=30, value=0.0):
    return [value] * n


def test_known_good_passes_and_keeps_targets():
    targets = {"A": 0.10, "B": 0.10, "C": 0.10, "D": 0.10}
    out = evaluate_targets({}, targets, _PRICES, _IND, nav=100_000,
                           returns=_returns(), mode="shadow")
    assert out["ok"] is True
    assert out["adjusted"] == targets
    assert out["metrics"]["var_status"] == "ok"


def test_projected_single_name_breach_fails_even_when_current_is_zero():
    targets = {"A": 0.30}
    out = evaluate_targets({"A": {"qty": 0}}, targets, _PRICES, _IND,
                           nav=100_000, returns=_returns(), mode="shadow")
    assert out["ok"] is False
    assert any(r["code"] == "max_single" for r in out["reasons"])
    assert out["adjusted"] == targets  # shadow 不改


def test_enforce_rejects_and_empties_adjusted():
    out = evaluate_targets({}, {"A": 0.30}, _PRICES, _IND, nav=100_000,
                           returns=_returns(), mode="enforce")
    assert out["ok"] is False
    assert out["adjusted"] == {}


def test_industry_gross_top5_and_hhi_breaches():
    out = evaluate_targets({}, {"A": 0.10, "B": 0.30, "C": 0.30, "D": 0.30},
                           _PRICES, _IND, nav=100_000, returns=_returns())
    codes = {r["code"] for r in out["reasons"]}
    assert "max_industry" in codes
    assert "max_gross" in codes
    assert "max_top5" in codes
    assert "max_hhi" in codes


def test_var_unknown_is_not_a_pass_under_enforce():
    out = evaluate_targets({}, {"A": 0.10}, _PRICES, _IND, nav=100_000,
                           returns=[0.0] * 5, mode="enforce")
    assert out["ok"] is False
    assert any(r["code"] == "var_unknown" for r in out["reasons"])
    assert out["adjusted"] == {}


def test_var_breach_fails():
    rets = [-0.10] * 30
    out = evaluate_targets({}, {"A": 0.10}, _PRICES, _IND, nav=100_000,
                           returns=rets, mode="shadow")
    assert out["ok"] is False
    assert any(r["code"] == "max_var95" for r in out["reasons"])


def test_unknown_industry_is_exempt_from_industry_cap():
    out = evaluate_targets({}, {"A": 0.10, "B": 0.10},
                           _PRICES, {"A": "unknown", "B": "tech"},
                           nav=100_000, returns=_returns())
    assert not any(r["code"] == "max_industry" for r in out["reasons"])


def test_dataframe_returns_are_collapsed_to_portfolio_series():
    import pandas as pd
    frame = pd.DataFrame({"a": [-0.10] * 30, "b": [-0.10] * 30})
    out = evaluate_targets({}, {"A": 0.10}, _PRICES, _IND, nav=100_000,
                           returns=frame, mode="shadow")
    assert any(r["code"] == "max_var95" for r in out["reasons"])


def test_bad_mode_rejected():
    with pytest.raises(ValueError):
        evaluate_targets({}, {}, _PRICES, _IND, nav=1.0, mode="report")
