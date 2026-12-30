# -*- coding: utf-8 -*-
"""组合权重：共享 vol_inv、ERC 数学、篮子回退（⛔ 默认仍 equal）。"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.portfolio import basket  # noqa: E402
from src.portfolio.weights import risk_parity_weights  # noqa: E402
from src.research.weights import vol_inv_weights  # noqa: E402


# ── vol_inv 共享口径 ───────────────────────────────────────────────────────

def test_vol_inv_is_one_over_vol_and_fills_missing_with_the_median():
    w = vol_inv_weights(["A", "B", "C", "D"],
                        {"A": 0.01, "B": 0.02, "C": None, "D": -1})
    # 有效逆波动率 = 100, 50 ⇒ 中位 75；C/D 补 75
    assert w["A"] == pytest.approx(100 / 300)
    assert w["B"] == pytest.approx(50 / 300)
    assert w["C"] == pytest.approx(75 / 300)
    assert w["D"] == pytest.approx(75 / 300)
    assert sum(w.values()) == pytest.approx(1.0)


def test_vol_inv_with_no_valid_vol_falls_back_to_equal():
    w = vol_inv_weights(["A", "B"], {"A": None, "B": None})
    assert w == {"A": 0.5, "B": 0.5}


# ── ERC ────────────────────────────────────────────────────────────────────

def _returns(sigmas, corr=0.0, n=400, seed=7):
    rng = np.random.default_rng(seed)
    k = len(sigmas)
    common = rng.normal(size=(n, 1))
    idio = rng.normal(size=(n, k))
    data = np.sqrt(corr) * common + np.sqrt(1 - corr) * idio
    data = data * np.asarray(sigmas)
    return pd.DataFrame(data, columns=[f"S{i}" for i in range(k)])


def _risk_contributions(weights: dict, returns: pd.DataFrame) -> np.ndarray:
    cols = list(weights)
    cov = returns[cols].cov().to_numpy()
    w = np.array([weights[c] for c in cols])
    mrc = cov @ w
    return w * mrc


def test_erc_on_diagonal_cov_is_inverse_volatility():
    returns = _returns([0.01, 0.02, 0.04], corr=0.0, n=3000, seed=11)
    weights, reason = risk_parity_weights(list(returns.columns), returns,
                                          window=3000, min_periods=100)
    assert reason == ""
    expected = np.array([1 / 0.01, 1 / 0.02, 1 / 0.04])
    expected = expected / expected.sum()
    got = np.array([weights[c] for c in returns.columns])
    assert np.allclose(got, expected, atol=0.04)


def test_erc_on_equal_corr_and_vol_is_equal():
    returns = _returns([0.01, 0.01, 0.01], corr=0.6, n=3000, seed=5)
    weights, reason = risk_parity_weights(list(returns.columns), returns,
                                          window=3000, min_periods=100)
    assert reason == ""
    got = np.array([weights[c] for c in returns.columns])
    assert np.allclose(got, 1 / 3, atol=0.02)


def test_erc_equalizes_risk_contributions():
    returns = _returns([0.01, 0.02, 0.015, 0.03], corr=0.4, n=3000, seed=3)
    weights, reason = risk_parity_weights(list(returns.columns), returns,
                                          window=3000, min_periods=100)
    assert reason == ""
    rc = _risk_contributions(weights, returns)
    assert rc.min() > 0
    assert rc.max() / rc.min() < 1.10


def test_erc_refuses_zero_variance_and_short_history():
    frame = pd.DataFrame({"A": np.zeros(100), "B": np.ones(100) * 0.01})
    weights, reason = risk_parity_weights(["A", "B"], frame,
                                          window=100, min_periods=20)
    assert weights is None and reason == "zero_variance"
    short = _returns([0.01, 0.02], n=10)
    weights, reason = risk_parity_weights(["S0", "S1"], short,
                                          window=60, min_periods=20)
    assert weights is None and reason == "insufficient_history"


# ── 篮子接线 ───────────────────────────────────────────────────────────────

def _rows():
    return [{"symbol": "S0", "score": 1.0}, {"symbol": "S1", "score": 2.0}]


def test_basket_vol_inv_uses_the_shared_weights():
    returns = _returns([0.01, 0.02], corr=0.0, n=200, seed=9)
    w, reason = basket._weights(_rows(), {"top_n": 2, "weighting": "vol_inv"},
                                returns)
    assert reason == ""
    assert w["S0"] == pytest.approx(2 / 3, abs=0.05)


def test_basket_risk_parity_and_fallbacks_are_visible():
    returns = _returns([0.01, 0.02], corr=0.0, n=200, seed=9)
    w, reason = basket._weights(_rows(),
                                {"top_n": 2, "weighting": "risk_parity"},
                                returns)
    assert reason == ""
    assert w["S0"] > w["S1"]

    w, reason = basket._weights(_rows(), {"top_n": 2, "weighting": "risk_parity"},
                                None)
    assert (w, reason) == ({"S0": 0.5, "S1": 0.5}, "no_returns")

    w, reason = basket._weights(_rows(), {"top_n": 2, "weighting": "vol_inv"},
                                None)
    assert w == {"S0": 0.5, "S1": 0.5} and reason == "no_returns"


def test_basket_default_stays_equal():
    w, reason = basket._weights(_rows(), {"top_n": 2})
    assert w == {"S0": 0.5, "S1": 0.5}
    assert reason == ""
    assert basket.DEFAULT_CONFIG["weighting"] == "equal"
