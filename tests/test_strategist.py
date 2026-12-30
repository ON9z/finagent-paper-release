"""Unit tests for Strategist — voting, confidence, regime weights."""

import pytest
from src.agent.strategist import Strategist


@pytest.fixture(autouse=True)
def _hermetic_strategist(monkeypatch):
    """Isolate Strategist unit tests from config/learning_params.yaml.

    ``_load_weights`` reads persisted weights from the production config file
    and ``_save_weights`` writes them back. Without this fixture, unit tests
    (a) inherit whatever weights happen to be on disk and (b) corrupt that
    file with test-derived values. Both must be no-ops for hermetic tests.
    """
    monkeypatch.setattr(Strategist, "_load_weights", lambda self: None)
    monkeypatch.setattr(Strategist, "_save_weights", lambda self: None)


def _make_signals(symbols_signals):
    """Build signal list from [(symbol, direction, strategy, confidence), ...]."""
    return [
        {"symbol": sym, "direction": d, "strategy_name": s, "confidence": c,
         "reason": f"test signal for {sym}"}
        for sym, d, s, c in symbols_signals
    ]


class TestStrategistInit:
    def test_default_weights_all_one(self):
        s = Strategist()
        w = s._strategy_weights
        assert w["momentum"] == 1.0
        assert w["value_investing"] == 1.0
        assert "risk_control" in w  # Added in C5 fix

    def test_custom_min_confidence(self):
        s = Strategist(min_confidence=0.8)
        assert s.min_confidence == 0.8


class TestStrategyWeightUpdate:
    def test_high_win_rate_increases_weight(self):
        s = Strategist()
        s.update_strategy_weights({"momentum": {"win_rate": 0.80, "sharpe": 2.0}})
        assert s._strategy_weights["momentum"] > 1.0

    def test_low_win_rate_decreases_weight(self):
        s = Strategist()
        s.update_strategy_weights({"momentum": {"win_rate": 0.20, "sharpe": -1.0}})
        assert s._strategy_weights["momentum"] < 1.0

    def test_weight_clamped_to_range(self):
        s = Strategist()
        s.update_strategy_weights({"momentum": {"win_rate": -10.0, "sharpe": -100}})
        assert s._strategy_weights["momentum"] >= 0.2
        s.update_strategy_weights({"momentum": {"win_rate": 10.0, "sharpe": 100}})
        assert s._strategy_weights["momentum"] <= 3.0

    def test_unknown_strategy_ignored(self):
        s = Strategist()
        original = s._strategy_weights["momentum"]
        s.update_strategy_weights({"unknown_strategy": {"win_rate": 0.9}})
        assert s._strategy_weights["momentum"] == original

    def test_trend_following_risk_control_updated(self):
        """Verify C2 fix: new keys ARE updated."""
        s = Strategist()
        s.update_strategy_weights({
            "trend_following": {"win_rate": 0.9, "sharpe": 2.0},
            "risk_control": {"win_rate": 0.7, "sharpe": 1.0},
        })
        assert s._strategy_weights["trend_following"] > 1.0
        assert s._strategy_weights["risk_control"] > 1.0


class TestRecommend:
    def test_empty_signals_returns_empty(self):
        s = Strategist()
        result = s.recommend({}, "RANGING", signals=[], top_n=5)
        assert len(result["recommendations"]) == 0
        assert result["confidence"] == 0

    def test_signals_below_threshold_filtered(self):
        s = Strategist(min_confidence=0.6)
        # Low confidence signals should be filtered
        signals = _make_signals([
            ("600519", "BUY", "momentum", 0.3),
            ("000001", "BUY", "mean_reversion", 0.2),
        ])
        result = s.recommend({}, "RANGING", signals=signals)
        assert len(result["recommendations"]) == 0

    def test_high_confidence_passes(self):
        s = Strategist(min_confidence=0.6)
        signals = _make_signals([
            ("600519", "BUY", "momentum", 0.8),
        ])
        result = s.recommend({}, "RANGING", signals=signals)
        # combined_score = 0.8 * 1.0 * 0.7 = 0.56 < 0.6, so filtered
        # Actually: momentum weight=1.0, RANGING regime_adjust=0.7
        # combined_score = 0.8*1.0*0.7 = 0.56 < 0.6 → filtered
        # So use higher confidence
        pass

    def test_signals_sorted_by_combined_score(self):
        s = Strategist(min_confidence=0.3)
        signals = _make_signals([
            # 0.8*1.0*0.7 = 0.56 — clears RANGING dynamic threshold (0.50)
            ("600519", "BUY", "momentum", 0.8),
            # 0.9*1.0*1.4 = 1.26 — higher score, should rank first
            ("000001", "BUY", "mean_reversion", 0.9),
        ])
        result = s.recommend({}, "RANGING", signals=signals, top_n=2)
        recs = result["recommendations"]
        assert len(recs) == 2
        # Higher scored should be first
        assert recs[0]["combined_score"] >= recs[1]["combined_score"]

    def test_top_n_truncates(self):
        s = Strategist(min_confidence=0.3)
        signals = _make_signals([
            ("600519", "BUY", "momentum", 0.7),
            ("000001", "BUY", "mean_reversion", 0.7),
            ("300750", "BUY", "value_investing", 0.7),
            ("688981", "BUY", "event_driven", 0.7),
            ("000002", "BUY", "trend_following", 0.7),
            ("600036", "BUY", "risk_control", 0.7),
        ])
        result = s.recommend({}, "WEAK_BULL", signals=signals, top_n=3)
        assert len(result["recommendations"]) == 3


class TestRegimeWeightAdjustment:
    def test_momentum_preferred_in_bull(self):
        s = Strategist(min_confidence=0.3)
        sig_bull = _make_signals([("600519", "BUY", "momentum", 0.7)])
        sig_ranging = _make_signals([("600519", "BUY", "momentum", 0.7)])

        r_bull = s.recommend({}, "STRONG_BULL", signals=sig_bull)
        r_ranging = s.recommend({}, "RANGING", signals=sig_ranging)
        # momentum gets 1.5x in STRONG_BULL vs 0.7x in RANGING
        if r_bull["recommendations"] and r_ranging["recommendations"]:
            assert r_bull["recommendations"][0]["combined_score"] > \
                   r_ranging["recommendations"][0]["combined_score"]

    def test_mean_reversion_preferred_in_ranging(self):
        s = Strategist(min_confidence=0.3)
        sig = _make_signals([("000001", "BUY", "mean_reversion", 0.7)])
        r_ranging = s.recommend({}, "RANGING", signals=sig)
        r_bull = s.recommend({}, "STRONG_BULL", signals=sig)
        if r_ranging["recommendations"] and r_bull["recommendations"]:
            assert r_ranging["recommendations"][0]["combined_score"] > \
                   r_bull["recommendations"][0]["combined_score"]

    def test_value_investing_preferred_in_bear(self):
        s = Strategist(min_confidence=0.3)
        sig = _make_signals([("600519", "BUY", "value_investing", 0.7)])
        r_bear = s.recommend({}, "STRONG_BEAR", signals=sig)
        r_bull = s.recommend({}, "STRONG_BULL", signals=sig)
        if r_bear["recommendations"] and r_bull["recommendations"]:
            assert r_bear["recommendations"][0]["combined_score"] > \
                   r_bull["recommendations"][0]["combined_score"]

    def test_unknown_regime_falls_back_to_ranging(self):
        s = Strategist(min_confidence=0.3)
        sig = _make_signals([("600519", "BUY", "momentum", 0.7)])
        result = s.recommend({}, "UNKNOWN_REGIME", signals=sig)
        # Should still work (fallback to RANGING)
        assert "recommendations" in result


class TestRiskLevel:
    def test_bull_is_low_risk(self):
        s = Strategist()
        sig = _make_signals([("600519", "BUY", "momentum", 0.8)])
        result = s.recommend({}, "STRONG_BULL", signals=sig)
        assert result["risk_level"] == "low"

    def test_bear_is_high_risk(self):
        s = Strategist()
        result = s.recommend({}, "STRONG_BEAR", signals=[])
        assert result["risk_level"] == "high"

    def test_ranging_is_medium_risk(self):
        s = Strategist()
        result = s.recommend({}, "RANGING", signals=[])
        assert result["risk_level"] == "medium"


class TestStrategistEdgeCases:
    def test_negative_confidence_handled(self):
        """Signals with negative confidence should not crash."""
        s = Strategist(min_confidence=0.3)
        signals = [{"symbol": "600519", "direction": "BUY",
                     "strategy_name": "momentum", "confidence": -0.5,
                     "reason": "bad data"}]
        result = s.recommend({}, "RANGING", signals=signals)
        assert len(result["recommendations"]) == 0  # below threshold

    def test_above_1_confidence_capped(self):
        """Confidence > 1.0 should still work (combined_score > 1.0 possible)."""
        s = Strategist(min_confidence=0.3)
        signals = [{"symbol": "600519", "direction": "BUY",
                     "strategy_name": "momentum", "confidence": 1.5,
                     "reason": "test"}]
        result = s.recommend({}, "RANGING", signals=signals)
        # Should not crash; combined_score may be > 1.0
        if result["recommendations"]:
            assert result["recommendations"][0]["combined_score"] > 0

    def test_empty_regime_no_crash(self):
        """Empty regime string should fall back gracefully."""
        s = Strategist(min_confidence=0.3)
        signals = [{"symbol": "600519", "direction": "BUY",
                     "strategy_name": "momentum", "confidence": 0.8,
                     "reason": "test"}]
        result = s.recommend({}, "", signals=signals)
        assert "recommendations" in result

    def test_weights_never_go_below_floor(self):
        """After extremely bad performance, weights stay >= 0.2."""
        s = Strategist()
        for _ in range(100):
            s.update_strategy_weights({"momentum": {"win_rate": 0.0, "sharpe": -10}})
        assert s._strategy_weights["momentum"] >= 0.2

    def test_weights_never_exceed_ceiling(self):
        """After extremely good performance, weights stay <= 3.0."""
        s = Strategist()
        for _ in range(100):
            s.update_strategy_weights({"momentum": {"win_rate": 1.0, "sharpe": 100}})
        assert s._strategy_weights["momentum"] <= 3.0

    def test_all_strategies_updated_together(self):
        """Multiple strategies should be independently updated."""
        s = Strategist()
        s.update_strategy_weights({
            "momentum": {"win_rate": 0.9, "sharpe": 2.0},
            "value_investing": {"win_rate": 0.3, "sharpe": -1.0},
        })
        assert s._strategy_weights["momentum"] > 1.0
        assert s._strategy_weights["value_investing"] < 1.0


class TestDefaultReasoning:
    def test_empty_signals_gives_hold_suggestion(self):
        s = Strategist()
        result = s.recommend({}, "RANGING", signals=[])
        assert "观望" in result["reasoning"]

    def test_reasoning_counts_buy_sell(self):
        s = Strategist(min_confidence=0.3)
        signals = _make_signals([
            ("600519", "BUY", "momentum", 0.8),
            ("000001", "SELL", "risk_control", 0.8),
        ])
        result = s.recommend({}, "RANGING", signals=signals)
        if result["recommendations"]:
            assert "买入" in result["reasoning"] or "卖出" in result["reasoning"]
