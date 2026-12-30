"""Integration smoke tests — verify key modules import and initialize.

These tests ensure that code changes don't break module import chains
or initialization paths. They are not meant to test logic exhaustively.
"""

import pytest


class TestImports:
    """Verify all key modules can be imported without errors."""

    def test_import_agent_modules(self):
        from src.agent.strategist import Strategist
        from src.agent.risk_manager import RiskManager
        from src.agent.memory import AgentMemory
        from src.agent.llm_client import LLMClient
        assert True

    def test_import_simulation_modules(self):
        from src.simulation.fee_calculator import calculate_total_fee
        from src.simulation.constraints import check_board_lot
        from src.simulation.backtester import Backtester
        assert True

    def test_import_analysis_modules(self):
        from src.analysis.regime import detect_regime
        from src.analysis.technical import compute_rsi, compute_macd
        assert True

    def test_import_data_modules(self):
        from src.data.storage.repositories import StockRepo
        from src.utils.config_loader import get_config, get_data_dir
        from src.utils.cache import FileCache
        assert True

    def test_import_signal_modules(self):
        from src.agent.signal_engine import SignalEngine
        from src.agent.market_adaptive import get_adaptive
        assert True


class TestInitNoCrash:
    """Verify key classes can be instantiated without a database."""

    def test_strategist_init(self):
        from src.agent.strategist import Strategist
        s = Strategist()
        assert s.min_confidence == 0.45

    def test_risk_manager_init(self):
        from src.agent.risk_manager import RiskManager
        rm = RiskManager()
        assert rm.stop_loss_pct == 0.05

    def test_signal_engine_init(self):
        from src.agent.signal_engine import SignalEngine
        se = SignalEngine("small")
        assert se.account_size == "small"

    def test_backtester_init(self):
        from src.simulation.backtester import Backtester
        bt = Backtester(initial_capital=100000)
        assert bt.initial_capital == 100000

    def test_file_cache_init(self):
        import tempfile
        from src.utils.cache import FileCache
        with tempfile.TemporaryDirectory() as d:
            fc = FileCache(d)
            fc.set("test", {"value": 42})
            assert fc.get("test") == {"value": 42}

    def test_config_loader_loads(self):
        from src.utils.config_loader import ConfigLoader
        loader = ConfigLoader("config")
        cfg = loader.load()
        assert "system" in cfg


class TestStrategyEdgeCases:
    """Edge case tests that protect against silent regressions."""

    def test_strategist_no_llm_works(self):
        """Strategist should work with llm_client=None."""
        from src.agent.strategist import Strategist
        s = Strategist(llm_client=None)
        result = s.recommend({}, "RANGING", signals=[])
        assert result["reasoning"] != ""  # Uses default reasoning

    def test_risk_manager_zero_value_portfolio(self):
        """RiskManager should handle zero-value portfolios gracefully."""
        from src.agent.risk_manager import RiskManager
        rm = RiskManager()
        size = rm.calculate_position_size(0.6, 2.0, 0)
        assert size == 0.0

    def test_backtester_insufficient_dates(self):
        """<2 dates should raise error."""
        import pandas as pd
        from datetime import date
        from src.simulation.backtester import Backtester
        bt = Backtester()
        df = pd.DataFrame({
            "date": [date(2025, 1, 1)], "symbol": ["600519"],
            "open": [100], "close": [100], "pre_close": [100],
        })
        bt.load_data(df)
        with pytest.raises(ValueError):
            bt.run(lambda d, dt: [])

    def test_regime_all_none_indicators(self):
        """Regime detection should work with all optional indicators None."""
        from src.analysis.regime import detect_regime
        df = pd.DataFrame({"close": [100]*30, "volume": [1e6]*30, "change_pct": [0]*30})
        result = detect_regime(df, market_breadth=None, volume_ratio=None,
                               northbound_trend=None, volatility=None)
        # With flat prices + no indicators, can be RANGING or WEAK_BEAR depending on config
        assert result["regime"] in ("RANGING", "WEAK_BEAR", "WEAK_BULL")
        assert result["confidence"] >= 0

    def test_fee_calculator_all_symbols(self):
        """Fee calculator should handle all board prefixes."""
        from src.simulation.fee_calculator import calculate_total_fee
        for sym in ["600519", "000001", "300750", "688981", "830799", "510050", "159915"]:
            fees = calculate_total_fee(10000, sym, "BUY")
            assert fees["total"] > 0

    def test_constraints_all_board_price_limits(self):
        """Price limits should be correct for all boards."""
        from src.simulation.constraints import check_price_limit
        # Main board: 10%
        assert check_price_limit("600519", 10, 10, "SH")["limit_pct"] == 0.10
        # ChiNext: 20%
        assert check_price_limit("300750", 10, 10, "SZ")["limit_pct"] == 0.20
        # STAR: 20%
        assert check_price_limit("688981", 50, 50, "SH")["limit_pct"] == 0.20
        # ST: 5% (ST always caps regardless of board)
        assert check_price_limit("600000", 5, 5, "SH", is_st=1)["limit_pct"] == 0.05


# Import pandas at module level for test_regime
import pandas as pd
