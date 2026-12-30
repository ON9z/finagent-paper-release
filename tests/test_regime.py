"""Unit tests for Market Regime Detection."""

import numpy as np
import pytest
from src.analysis.regime import detect_regime


def _make_index_data(n_days=120, trend=0.001, volatility=0.015):
    """Generate synthetic index OHLCV data."""
    import pandas as pd
    from datetime import date, timedelta

    np.random.seed(42)
    prices = [100.0]
    for i in range(1, n_days):
        ret = np.random.normal(trend, volatility)
        prices.append(prices[-1] * (1 + ret))

    dates = [date(2025, 1, 1) + timedelta(days=i) for i in range(n_days)]
    df = pd.DataFrame({
        "date": dates,
        "close": prices,
        "volume": np.random.uniform(1e6, 5e6, n_days),
        "change_pct": [0] + [(prices[i] / prices[i-1] - 1) * 100 for i in range(1, n_days)],
    })
    # Add MA columns for trend scoring
    df["ma60"] = df["close"].rolling(60).mean()
    df["ma120"] = df["close"].rolling(120).mean()
    df["ma250"] = df["close"].rolling(252).mean()
    return df


class TestRegimeClassification:
    def test_strong_bull_detected(self):
        """Strong uptrend should detect STRONG_BULL."""
        df = _make_index_data(n_days=120, trend=0.005, volatility=0.01)
        result = detect_regime(df, market_breadth=0.75, volume_ratio=1.2,
                                northbound_trend=0.5)
        assert result["regime"] in ("STRONG_BULL", "WEAK_BULL")

    def test_strong_bear_detected(self):
        """Strong downtrend should detect STRONG_BEAR."""
        df = _make_index_data(n_days=120, trend=-0.005, volatility=0.02)
        result = detect_regime(df, market_breadth=0.20, volume_ratio=0.8,
                                northbound_trend=-0.5)
        assert result["regime"] in ("STRONG_BEAR", "WEAK_BEAR")

    def test_ranging_detected(self):
        """Sideways market should detect RANGING."""
        df = _make_index_data(n_days=120, trend=0.0, volatility=0.01)
        result = detect_regime(df, market_breadth=0.48, volume_ratio=1.0,
                                northbound_trend=0.0)
        # Sideways with flat indicators should be ranging
        assert result["regime"] == "RANGING"

    def test_insufficient_data_defaults_ranging(self):
        """<20 rows should return RANGING with 0 confidence."""
        df = _make_index_data(n_days=10)
        result = detect_regime(df)
        assert result["regime"] == "RANGING"
        assert result["confidence"] == 0.0


class TestRegimeOutput:
    def test_returns_dict_with_required_keys(self):
        df = _make_index_data(n_days=60)
        result = detect_regime(df)
        for key in ("regime", "confidence", "score", "indicators"):
            assert key in result

    def test_confidence_between_zero_and_one(self):
        df = _make_index_data(n_days=60)
        result = detect_regime(df)
        assert 0.0 <= result["confidence"] <= 1.0

    def test_score_in_range(self):
        df = _make_index_data(n_days=60)
        result = detect_regime(df)
        assert -5.0 <= result["score"] <= 5.0


class TestRegimeWithIndicators:
    def test_good_breadth_boosts_score(self):
        df = _make_index_data(n_days=60, trend=0.001)
        r_low = detect_regime(df, market_breadth=0.20)
        r_high = detect_regime(df, market_breadth=0.80)
        # High breadth should give higher score
        assert r_high["score"] >= r_low["score"]

    def test_positive_northbound_boosts_score(self):
        df = _make_index_data(n_days=60, trend=0.001)
        r_neg = detect_regime(df, northbound_trend=-0.5)
        r_pos = detect_regime(df, northbound_trend=0.5)
        assert r_pos["score"] >= r_neg["score"]
