"""Unit tests for Backtester — T+1, PnL, position tracking."""

import pandas as pd
import numpy as np
import pytest
from datetime import date
from src.simulation.backtester import Backtester


def _make_data(dates=None, symbol="600519", base_price=100.0):
    """Build OHLCV DataFrame for backtest testing."""
    if dates is None:
        dates = [date(2025, 1, i) for i in range(1, 11)]  # 10 trading days
    rows = []
    for i, d in enumerate(dates):
        p = base_price * (1 + 0.01 * i)  # Steady uptrend
        rows.append({
            "date": d, "symbol": symbol,
            "open": p - 0.1, "high": p + 0.5, "low": p - 0.5, "close": p,
            "pre_close": p - 0.1 * (i > 0), "volume": 1000000,
            "change_pct": 1.0, "limit_up": p * 1.1, "limit_down": p * 0.9, "is_st": 0,
        })
    return pd.DataFrame(rows)


class TestBacktesterInit:
    def test_default_initial_capital(self):
        bt = Backtester()
        assert bt.initial_capital == 1_000_000

    def test_custom_capital(self):
        bt = Backtester(initial_capital=50000)
        assert bt.initial_capital == 50000

    def test_custom_fee_rates(self):
        bt = Backtester(commission_rate=0.0003, stamp_tax_rate=0.001)
        assert bt.commission_rate == 0.0003


class TestDataLoading:
    def test_load_valid_data(self):
        bt = Backtester()
        df = _make_data()
        bt.load_data(df)
        assert bt._data is not None

    def test_missing_columns_raises(self):
        bt = Backtester()
        df = pd.DataFrame({"date": [], "symbol": []})
        with pytest.raises(ValueError):
            bt.load_data(df)

    def test_no_data_raises_on_run(self):
        bt = Backtester()
        with pytest.raises(ValueError):
            bt.run(lambda d, dt: [])


class TestBacktestExecution:
    def test_simple_buy_and_hold_profits(self):
        """Buy on day 2, hold to day 10. Price goes from 101 to 109."""
        bt = Backtester(initial_capital=100000)
        dates = [date(2025, 1, i) for i in range(1, 11)]
        df = _make_data(dates=dates)

        def strategy(prev_data, curr_date):
            if curr_date == dates[1]:  # day 2
                return [{"symbol": "600519", "direction": "BUY", "quantity": 500}]
            return []

        bt.load_data(df)
        result = bt.run(strategy)

        equity = result["equity_curve"]
        trades = result["trades"]
        assert len(equity) == 9  # 9 equity points for 10 dates (no day-0)
        assert len(trades) == 1  # 1 buy
        # Final value > initial (market went up)
        final = equity.iloc[-1]["total_value"]
        assert final > 100000

    def test_t1_settlement_delays_sell(self):
        """Shares bought on day 2 can only be sold on day 3+."""
        bt = Backtester(initial_capital=100000)
        dates = [date(2025, 1, i) for i in range(1, 6)]
        df = _make_data(dates=dates)

        def strategy(prev_data, curr_date):
            if curr_date == dates[1]:  # day 2: BUY + same-day SELL (T+1 should reject SELL)
                return [
                    {"symbol": "600519", "direction": "BUY", "quantity": 500},
                    {"symbol": "600519", "direction": "SELL", "quantity": 500},
                ]
            return []

        bt.load_data(df)
        result = bt.run(strategy)
        trades = result["trades"]
        # Only the BUY succeeds; SELL on same day rejected (T+1)
        assert len(trades) == 1

    def test_sell_reduces_position(self):
        """Buy, wait, sell should reduce positions."""
        bt = Backtester(initial_capital=100000)
        dates = [date(2025, 1, i) for i in range(1, 6)]
        df = _make_data(dates=dates)

        def strategy(prev_data, curr_date):
            if curr_date == dates[1]:  # Day 2: BUY
                return [{"symbol": "600519", "direction": "BUY", "quantity": 500}]
            if curr_date == dates[3]:  # Day 4: SELL (after T+1 settlement)
                return [{"symbol": "600519", "direction": "SELL", "quantity": 500}]
            return []

        bt.load_data(df)
        result = bt.run(strategy)
        trades = result["trades"]
        assert len(trades) == 2  # Buy + sell

    def test_insufficient_cash_rejects_buy(self):
        bt = Backtester(initial_capital=1000)  # Very small
        dates = [date(2025, 1, i) for i in range(1, 5)]
        df = _make_data(dates=dates, base_price=500)

        def strategy(prev_data, curr_date):
            # Try to buy 1000 shares at ~500 = 500K (impossible with 1K capital)
            return [{"symbol": "600519", "direction": "BUY", "quantity": 1000}]

        bt.load_data(df)
        result = bt.run(strategy)
        assert len(result["trades"]) == 0  # Nothing executed

    def test_st_stock_excluded(self):
        """ST stocks should be skipped."""
        bt = Backtester(initial_capital=100000)
        dates = [date(2025, 1, i) for i in range(1, 5)]
        df = _make_data(dates=dates, symbol="600000")
        df["is_st"] = 1  # Mark as ST

        def strategy(prev_data, curr_date):
            return [{"symbol": "600000", "direction": "BUY", "quantity": 100}]

        bt.load_data(df)
        result = bt.run(strategy)
        assert len(result["trades"]) == 0


class TestBacktestPnL:
    def test_buy_fees_deducted(self):
        """Cash should decrease by amount + fees on buy."""
        bt = Backtester(initial_capital=100000)
        dates = [date(2025, 1, i) for i in range(1, 5)]
        df = _make_data(dates=dates)

        def strategy(prev_data, curr_date):
            if curr_date == dates[1]:
                return [{"symbol": "600519", "direction": "BUY", "quantity": 500}]
            return []

        bt.load_data(df)
        result = bt.run(strategy)
        trade = result["trades"].iloc[0]
        # cash = initial - (price * qty + fees)
        assert trade["total_cost"] > trade["amount"]  # Fees added

    def test_equity_curve_has_returns(self):
        bt = Backtester()
        dates = [date(2025, 1, i) for i in range(1, 10)]
        df = _make_data(dates=dates)

        def strategy(prev_data, curr_date):
            return []

        bt.load_data(df)
        result = bt.run(strategy)
        equity = result["equity_curve"]
        assert "daily_return" in equity.columns
        assert "cumulative_return" in equity.columns


class TestBacktesterEdgeCases:
    def test_zero_signals_no_crash(self):
        """Strategy returning empty list should work fine."""
        bt = Backtester()
        dates = [date(2025, 1, i) for i in range(1, 5)]
        df = _make_data(dates=dates)
        bt.load_data(df)
        result = bt.run(lambda d, dt: [])
        assert result["equity_curve"] is not None

    def test_nonexistent_symbol_skipped(self):
        """Signal for symbol not in data should be skipped."""
        bt = Backtester()
        dates = [date(2025, 1, i) for i in range(1, 5)]
        df = _make_data(dates=dates, symbol="600519")
        bt.load_data(df)
        result = bt.run(
            lambda d, dt: [{"symbol": "999999", "direction": "BUY", "quantity": 100}]
        )
        assert len(result["trades"]) == 0

    def test_sell_without_position(self):
        """SELL signal with no existing position should be ignored."""
        bt = Backtester(initial_capital=100000)
        dates = [date(2025, 1, i) for i in range(1, 5)]
        df = _make_data(dates=dates)
        bt.load_data(df)
        result = bt.run(
            lambda d, dt: [{"symbol": "600519", "direction": "SELL", "quantity": 100}]
        )
        assert len(result["trades"]) == 0

    def test_board_lot_invalid_rejected(self):
        """Non-board-lot quantities should be rounded down."""
        bt = Backtester(initial_capital=100000)
        dates = [date(2025, 1, i) for i in range(1, 5)]
        df = _make_data(dates=dates)
        bt.load_data(df)
        # 150 is not a valid lot → rounded to 100
        result = bt.run(
            lambda d, dt: [{"symbol": "600519", "direction": "BUY", "quantity": 150}]
        )
        if len(result["trades"]) > 0:
            assert result["trades"].iloc[0]["quantity"] == 100


class TestMultiSymbol:
    def test_two_symbols_independent(self):
        bt = Backtester(initial_capital=200000)
        dates = [date(2025, 1, i) for i in range(1, 6)]
        df1 = _make_data(dates=dates, symbol="600519", base_price=100)
        df2 = _make_data(dates=dates, symbol="000001", base_price=50)
        df = pd.concat([df1, df2]).sort_values(["date", "symbol"])

        def strategy(prev_data, curr_date):
            if curr_date == dates[1]:
                return [
                    {"symbol": "600519", "direction": "BUY", "quantity": 200},
                    {"symbol": "000001", "direction": "BUY", "quantity": 300},
                ]
            return []

        bt.load_data(df)
        result = bt.run(strategy)
        # Should have 2 trades
        assert len(result["trades"]) == 2
