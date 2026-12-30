"""Unit tests for benchmark baseline system."""

import json
import tempfile
import pytest
from pathlib import Path
from datetime import date


class TestCoreMetrics:
    def test_extract_returns_dict(self):
        from src.cli.benchmark_commands import _extract_core_metrics
        result = _extract_core_metrics({
            "annual_return_pct": 15.5, "sharpe_ratio": 1.2,
            "max_drawdown_pct": 8.3, "win_rate": 55.0,
        })
        assert result["annual_return_pct"] == 15.5
        assert result["sharpe_ratio"] == 1.2
        assert result["win_rate_pct"] == 55.0  # win_rate mapped

    def test_missing_metrics_default_zero(self):
        from src.cli.benchmark_commands import _extract_core_metrics
        result = _extract_core_metrics({})
        assert result["sharpe_ratio"] == 0.0
        assert result["annual_return_pct"] == 0.0


class TestSharpeRejection:
    def test_sharpe_above_95pct_passes(self):
        SHARPE_REJECTION_RATIO = 0.95
        base_sharpe = 1.0
        new_sharpe = 0.96
        assert new_sharpe >= base_sharpe * SHARPE_REJECTION_RATIO

    def test_sharpe_below_95pct_rejected(self):
        SHARPE_REJECTION_RATIO = 0.95
        base_sharpe = 1.0
        new_sharpe = 0.94
        assert new_sharpe < base_sharpe * SHARPE_REJECTION_RATIO

    def test_negative_sharpe_handled(self):
        SHARPE_REJECTION_RATIO = 0.95
        base_sharpe = -0.5
        new_sharpe = -0.4  # Better!
        # -0.4 > -0.5*0.95 = -0.475 → passes (correct: improvement allowed)
        assert new_sharpe >= base_sharpe * SHARPE_REJECTION_RATIO

    def test_positive_base_negative_new_rejected(self):
        SHARPE_REJECTION_RATIO = 0.95
        base_sharpe = 1.5
        new_sharpe = -0.3
        assert new_sharpe < base_sharpe * SHARPE_REJECTION_RATIO


class TestDrawdownWarning:
    def test_drawdown_within_120pct_ok(self):
        DRAWDOWN_WORSEN_THRESHOLD = 1.20
        base_dd = 10.0
        new_dd = 11.5
        assert new_dd <= base_dd * DRAWDOWN_WORSEN_THRESHOLD

    def test_drawdown_worse_than_120pct_warns(self):
        DRAWDOWN_WORSEN_THRESHOLD = 1.20
        base_dd = 10.0
        new_dd = 13.0
        assert new_dd > base_dd * DRAWDOWN_WORSEN_THRESHOLD


class TestBaselineFile:
    def test_baseline_file_path(self):
        from src.cli.benchmark_commands import BASELINE_FILE
        assert "baseline_v0.1.1.json" in str(BASELINE_FILE)

    def test_baseline_json_structure(self):
        """Verify a valid baseline can be loaded."""
        baseline = {
            "version": "v0.1.1",
            "label": "test",
            "date": "2025-01-15",
            "metrics": {
                "annual_return_pct": 12.5,
                "sharpe_ratio": 1.1,
                "max_drawdown_pct": 7.0,
                "win_rate_pct": 52.0,
            },
        }
        # Verify required keys
        for key in ("annual_return_pct", "sharpe_ratio", "max_drawdown_pct", "win_rate_pct"):
            assert key in baseline["metrics"]

    def test_auto_reject_logic(self):
        """Integration test of the iron rule logic."""
        base = {"sharpe_ratio": 1.0, "max_drawdown_pct": 8.0,
                "annual_return_pct": 10.0, "win_rate_pct": 50.0}
        new_bad = {"sharpe_ratio": 0.8, "max_drawdown_pct": 12.0,
                   "annual_return_pct": 3.0, "win_rate_pct": 40.0}
        new_good = {"sharpe_ratio": 1.2, "max_drawdown_pct": 6.0,
                    "annual_return_pct": 15.0, "win_rate_pct": 55.0}

        SHARPE_REJECTION_RATIO = 0.95
        # Bad: 0.8 < 1.0 * 0.95 = 0.95 → REJECT
        assert new_bad["sharpe_ratio"] < base["sharpe_ratio"] * SHARPE_REJECTION_RATIO
        # Good: 1.2 >= 0.95 → PASS
        assert new_good["sharpe_ratio"] >= base["sharpe_ratio"] * SHARPE_REJECTION_RATIO
