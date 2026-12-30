"""Unit tests for Data Freshness Sentinel (safe mode)."""

import pytest
from unittest.mock import MagicMock, patch, PropertyMock
from datetime import date, datetime, timedelta


class TestSafeModeInit:
    def test_orchestrator_starts_not_in_safe_mode(self):
        from src.agent.orchestrator import AgentOrchestrator
        orch = AgentOrchestrator()
        assert orch.safe_mode is False
        assert orch._last_data_timestamp is None
        assert orch._safe_mode_triggered_at is None


class TestSafeModeObserve:
    def test_stale_data_triggers_safe_mode(self):
        """When last_data_timestamp is >120s old, safe_mode should activate."""
        from src.agent.orchestrator import AgentOrchestrator
        orch = AgentOrchestrator()
        orch._last_data_timestamp = datetime.now() - timedelta(seconds=300)

        # Mock calendar to report trading day
        orch._calendar.is_trading_day = lambda d: True

        context = {}
        with patch('src.data.sources.sina_client.SinaClient') as mock_sina:
            # Make SinaClient return empty data (simulating API failure)
            mock_instance = MagicMock()
            mock_instance.get_stock_quotes.return_value = None
            mock_instance.get_index_quotes.return_value = None
            mock_sina.return_value = mock_instance

            result = orch._stage_observe(date.today(), context)

            # Should be in safe_mode since _last_data_timestamp is stale
            # AND the live probe also failed (mocked to return None)
            assert orch.safe_mode is True
            assert result["status"] == "safe_mode"

    def test_fresh_data_does_not_trigger(self):
        """When data is fresh (<120s), safe_mode should stay False."""
        from src.agent.orchestrator import AgentOrchestrator
        orch = AgentOrchestrator()
        orch._last_data_timestamp = datetime.now()  # Just now
        orch._calendar.is_trading_day = lambda d: True

        context = {}
        # Even with stale _last_data_timestamp, if probe succeeds,
        # safe_mode should not trigger
        with patch('src.data.sources.sina_client.SinaClient') as mock_sina:
            mock_sc = MagicMock()
            # Live probe returns valid data
            import pandas as pd
            probe_df = pd.DataFrame([{"code": "000001", "price": 10.0, "change_pct": 0.5}])
            mock_sc.get_stock_quotes.return_value = probe_df
            mock_sc.get_index_quotes.return_value = probe_df
            mock_sina.return_value = mock_sc

            result = orch._stage_observe(date.today(), context)

            # Fresh probe succeeded → not in safe mode
            assert orch.safe_mode is False
            assert result["status"] in ("ok", "recovered")

    def test_auto_recovery_from_safe_mode(self):
        """When fresh data returns, safe_mode should auto-exit."""
        from src.agent.orchestrator import AgentOrchestrator
        orch = AgentOrchestrator()
        orch.safe_mode = True
        orch._safe_mode_triggered_at = datetime.now() - timedelta(minutes=5)
        orch._last_data_timestamp = datetime.now()  # Fresh!

        # Mock calendar to report trading day
        orch._calendar.is_trading_day = lambda d: True

        context = {}
        with patch('src.data.sources.sina_client.SinaClient') as mock_sina:
            import pandas as pd
            probe_df = pd.DataFrame([{"code": "000001", "price": 10.0, "change_pct": 0.5}])
            mock_sc = MagicMock()
            mock_sc.get_stock_quotes.return_value = probe_df
            mock_sc.get_index_quotes.return_value = probe_df
            mock_sina.return_value = mock_sc

            result = orch._stage_observe(date.today(), context)

            assert orch.safe_mode is False
            assert orch._safe_mode_triggered_at is None
            assert result["status"] == "recovered"


class TestSafeModeAct:
    def test_safe_mode_day1_freeze_only(self):
        """Day 1: only freeze BUY, no forced liquidation."""
        from src.agent.orchestrator import AgentOrchestrator
        orch = AgentOrchestrator()
        orch.safe_mode = True
        orch._safe_mode_triggered_at = datetime.now()  # Just now (Day 1)

        context = {}
        result = orch._stage_act_safe_only(date.today(), context)

        assert result["safe_mode"] is True
        assert result["action"] == "freeze_only"
        assert result["safe_mode_days"] == 1

    def test_safe_mode_day3_reduces(self):
        """Day 3: should attempt gradual 20% reduction."""
        from src.agent.orchestrator import AgentOrchestrator
        orch = AgentOrchestrator()
        orch.safe_mode = True
        orch._safe_mode_triggered_at = datetime.now() - timedelta(days=3)

        context = {}
        # 固定交易日数为 3(Day 3), 并短路减仓闸门避免触碰真实 DB/网络
        with patch.object(type(orch._calendar), "trading_days_count", return_value=3), \
             patch.object(orch, "_safe_reduction_already_done", return_value=True):
            result = orch._stage_act_safe_only(date.today(), context)

        assert result["safe_mode"] is True
        # Day 3: 交易日数=3(非日历天), 已过 Day1 冻结
        assert result["safe_mode_days"] == 3
        assert result["action"] != "freeze_only"
