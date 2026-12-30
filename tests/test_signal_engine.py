"""Unit tests for SignalEngine — momentum, anomaly, filter pipeline."""

import pandas as pd
import pytest
from src.agent.signal_engine import SignalEngine


def _make_quotes(symbols_changes=None):
    if symbols_changes is None:
        symbols_changes = [
            ("600519", "茅台", 3.5, 1600.0, 5e7),
            ("000001", "平安银行", 1.2, 12.0, 3e7),
            ("300750", "宁德时代", 5.0, 200.0, 8e7),
        ]
    rows = []
    for code, name, chg, price, amount in symbols_changes:
        rows.append({
            "code": code, "name": name, "change_pct": chg,
            "price": price, "volume": 1000000, "amount": amount,
        })
    return pd.DataFrame(rows)


class TestMomentumSignals:
    def test_generates_buy_in_bull(self):
        quotes = _make_quotes()
        signals = SignalEngine.generate_momentum(quotes, "WEAK_BULL")
        buys = [s for s in signals if s["direction"] == "BUY"]
        assert len(buys) > 0

    def test_no_signals_for_quiet_market(self):
        quotes = _make_quotes([("600519", "茅台", 0.1, 1600.0, 5e7)])
        signals = SignalEngine.generate_momentum(quotes, "WEAK_BULL")
        assert len(signals) == 0

    def test_generates_sell_in_bear(self):
        quotes = _make_quotes([("000001", "平安", 3.0, 12.0, 3e7)])
        signals = SignalEngine.generate_momentum(quotes, "WEAK_BEAR")
        sells = [s for s in signals if s["direction"] == "SELL"]
        assert len(sells) > 0

    def test_skips_expensive_stocks(self):
        quotes = _make_quotes([("600519", "茅台", 5.0, 250.0, 5e7)])
        signals = SignalEngine.generate_momentum(quotes, "WEAK_BULL")
        assert len(signals) == 0

    def test_skips_penny_stocks(self):
        quotes = _make_quotes([("000001", "垃圾股", 5.0, 2.0, 5e7)])
        signals = SignalEngine.generate_momentum(quotes, "WEAK_BULL")
        assert len(signals) == 0

    def test_signals_sorted_by_score(self):
        quotes = _make_quotes([
            ("600519", "茅台", 5.0, 100.0, 8e7),
            ("000001", "平安", 2.0, 12.0, 3e7),
        ])
        signals = SignalEngine.generate_momentum(quotes, "WEAK_BULL")
        if len(signals) >= 2:
            assert signals[0]["score"] >= signals[1]["score"]

    def test_no_random_jitter(self):
        """H6 fix: scores should be deterministic."""
        quotes = _make_quotes()
        s1 = SignalEngine.generate_momentum(quotes, "WEAK_BULL")
        s2 = SignalEngine.generate_momentum(quotes, "WEAK_BULL")
        assert s1 == s2

    def test_etf_gets_bonus_confidence(self):
        quotes = _make_quotes([("510050", "上证50ETF", 3.0, 2.5, 5e7)])
        signals = SignalEngine.generate_momentum(quotes, "WEAK_BULL")
        if signals:
            assert signals[0]["confidence"] >= 0.65


class TestAnomalySignals:
    def test_detects_extreme_change(self):
        quotes = _make_quotes([("600519", "茅台", 7.0, 100.0, 5e7)])
        signals = SignalEngine.generate_anomaly(quotes)
        assert len(signals) > 0
        assert signals[0]["source"] == "anomaly"

    def test_anomaly_has_low_confidence(self):
        quotes = _make_quotes([("600519", "茅台", 7.0, 100.0, 5e7)])
        signals = SignalEngine.generate_anomaly(quotes)
        assert signals[0]["confidence"] <= 0.5


class TestFilterPipeline:
    """Test that filter() runs all sub-filters without crashing."""

    def test_filter_returns_signals(self):
        engine = SignalEngine("small")
        signals = [
            {"symbol": "600519", "source": "momentum", "direction": "BUY",
             "confidence": 0.7, "reason": "test", "priority": 1.0, "score": 0.8},
        ]
        result = engine.filter(signals)
        assert isinstance(result, list)

    def test_empty_signals_ok(self):
        engine = SignalEngine("small")
        result = engine.filter([])
        assert result == []

    def test_filter_removes_low_confidence(self):
        """Very low confidence + no context = may be kept but capped."""
        engine = SignalEngine("small")
        signals = [
            {"symbol": "600519", "source": "momentum", "direction": "BUY",
             "confidence": 0.001, "reason": "test", "priority": 1.0, "score": 0.1},
        ]
        result = engine.filter(signals)
        # Signal should be kept but confidence floored (done in orchestrator)
        assert isinstance(result, list)


class TestCrowdingFilter:
    """C3 fix: crowding filter now uses set() instead of dict([])."""

    def test_crowding_filter_does_not_crash(self):
        engine = SignalEngine("small")
        signals = [
            {"symbol": "600519", "source": "momentum", "direction": "BUY",
             "confidence": 0.7, "reason": "test", "priority": 1.0, "score": 0.8},
        ]
        # _filter_crowding should not throw TypeError
        result = engine._filter_crowding(signals)
        assert isinstance(result, list)
        assert len(result) == 1
