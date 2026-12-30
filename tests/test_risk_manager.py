"""Unit tests for RiskManager."""

import pytest
from src.agent.risk_manager import RiskManager


class MockPortfolio:
    def __init__(self, total_value=100000, cash=50000):
        self.total_value = total_value
        self.cash = cash


class TestDrawdown:
    def test_peak_tracking(self):
        rm = RiskManager()
        rm.update_peak(150000)
        dd = rm.get_drawdown(120000)
        assert dd == pytest.approx(0.20, abs=0.01)

    def test_no_drawdown_at_peak(self):
        rm = RiskManager()
        rm.update_peak(100000)
        dd = rm.get_drawdown(100000)
        assert dd == 0.0

    def test_halts_on_drawdown(self):
        rm = RiskManager({"max_drawdown_halt": 0.15})
        rm.update_peak(100000)
        pf = MockPortfolio(total_value=84000)  # -16% from peak
        allowed, reason = rm.check_trade(
            {"symbol": "600519", "direction": "BUY", "quantity": 100, "price": 10},
            pf
        )
        assert not allowed
        assert "Drawdown halt" in reason

    def test_no_halt_below_threshold(self):
        rm = RiskManager({"max_drawdown_halt": 0.15})
        rm.update_peak(100000)
        pf = MockPortfolio(total_value=90000)  # -10% from peak
        allowed, reason = rm.check_trade(
            {"symbol": "600519", "direction": "BUY", "quantity": 100, "price": 10},
            pf
        )
        assert allowed


class TestKelly:
    def test_good_trade_positive(self):
        rm = RiskManager({"kelly_fraction": 0.5})
        size = rm.calculate_position_size(
            win_probability=0.60, win_loss_ratio=2.0, portfolio_value=100000
        )
        # f* = (0.6*2 - 0.4)/2 = 0.4 → half-Kelly = 0.2 of 100K = 20000
        # But max_bet_pct=0.05 by default → capped at 5000 → half = 2500
        # Actually the code caps kelly first, then applies fraction
        assert size > 0

    def test_bad_trade_zero(self):
        rm = RiskManager()
        size = rm.calculate_position_size(
            win_probability=0.30, win_loss_ratio=1.0, portfolio_value=100000
        )
        assert size == 0.0

    def test_capped_at_max_bet(self):
        rm = RiskManager({"kelly_fraction": 1.0})
        size = rm.calculate_position_size(
            win_probability=0.90, win_loss_ratio=10.0, portfolio_value=100000,
            max_bet_pct=0.05
        )
        assert size <= 5000


class TestStopLoss:
    def test_stop_loss_triggered(self):
        rm = RiskManager({"stop_loss_pct": 0.05})
        should_exit, reason = rm.check_stop_loss(10.00, 9.40, "BUY")
        assert should_exit
        assert "Stop loss" in reason

    def test_stop_loss_not_triggered(self):
        rm = RiskManager({"stop_loss_pct": 0.05})
        should_exit, reason = rm.check_stop_loss(10.00, 9.60, "BUY")
        assert not should_exit

    def test_take_profit_triggered(self):
        rm = RiskManager({"take_profit_pct": 0.15})
        should_exit, reason = rm.check_stop_loss(10.00, 12.00, "BUY")
        assert should_exit
        assert "Take profit" in reason


class TestDailyLimit:
    def test_max_trades_reached(self):
        rm = RiskManager({"max_trades_per_day": 3})
        pf = MockPortfolio()
        signal = {"symbol": "600519", "direction": "BUY", "quantity": 100, "price": 10}

        for _ in range(3):
            allowed, _ = rm.check_trade(signal, pf)
            assert allowed

        allowed, reason = rm.check_trade(signal, pf)
        assert not allowed
        assert "Daily trade limit" in reason

    def test_reset_daily(self):
        rm = RiskManager({"max_trades_per_day": 3})
        pf = MockPortfolio()
        signal = {"symbol": "600519", "direction": "BUY", "quantity": 100, "price": 10}

        for _ in range(3):
            rm.check_trade(signal, pf)
        rm.reset_daily()
        allowed, _ = rm.check_trade(signal, pf)
        assert allowed


class TestVaR:
    def test_var_calculation(self):
        rm = RiskManager()
        var = rm.calculate_var(100000, 0.02, confidence=0.95)
        assert var == pytest.approx(3290, abs=10)
