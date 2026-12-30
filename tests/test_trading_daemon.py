"""Unit tests for the TradingDaemon execution-layer sizing helpers.

Regression coverage for the step-1 fixes to Hunter position sizing:
  1. ``_confidence_size_factor`` maps [min_conf, 1.0] -> [0.5, 1.0] instead
     of the old miscalibrated clamp that collapsed low-confidence signals.
"""

from src.agent.trading_daemon import _confidence_size_factor


class TestConfidenceSizeFactor:
    def test_min_conf_maps_to_floor(self):
        # Signal at the entry threshold should get the 0.5 floor, not 0.
        assert _confidence_size_factor(0.60, 0.60) == 0.5

    def test_full_conf_maps_to_one(self):
        assert _confidence_size_factor(1.0, 0.60) == 1.0

    def test_midpoint_is_linear(self):
        # (0.80 - 0.60) / (1.0 - 0.60) = 0.5 -> 0.5 + 0.5*0.5 = 0.75
        assert abs(_confidence_size_factor(0.80, 0.60) - 0.75) < 1e-9

    def test_below_min_conf_clamps_to_floor(self):
        assert _confidence_size_factor(0.40, 0.60) == 0.5
        assert _confidence_size_factor(0.0, 0.60) == 0.5

    def test_above_one_conf_clamps_to_one(self):
        assert _confidence_size_factor(1.5, 0.60) == 1.0

    def test_monotonic_non_decreasing(self):
        factors = [_confidence_size_factor(c, 0.60) for c in
                   (0.55, 0.60, 0.70, 0.80, 0.90, 1.0)]
        assert factors == sorted(factors)

    def test_low_conf_signal_no_longer_collapses(self):
        """Old formula gave 0.5 for conf in [0.60, 0.65]; new must be > 0.5."""
        # 0.65 was previously clamped to 0.5 -> target rounded to 1 lot.
        assert _confidence_size_factor(0.65, 0.60) > 0.5
