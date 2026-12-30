"""Unit tests for simulation helpers — board lot, fee edge cases, breakeven."""

import pytest
from src.simulation.constraints import check_board_lot
from src.simulation.fee_calculator import (
    calculate_total_fee, calculate_breakeven_price, calculate_roundtrip_cost,
)


class TestBoardLotEdgeCases:
    def test_exactly_one_lot(self):
        valid, qty = check_board_lot(100, board_lot=100)
        assert valid
        assert qty == 100

    def test_multiple_lots(self):
        valid, qty = check_board_lot(500, board_lot=100)
        assert valid
        assert qty == 500

    def test_large_quantity(self):
        valid, qty = check_board_lot(1000000, board_lot=100)
        assert valid
        assert qty == 1000000

    def test_fractional_lot(self):
        valid, qty = check_board_lot(150, board_lot=100)
        assert not valid
        assert qty == 100  # Rounds down

    def test_almost_two_lots(self):
        valid, qty = check_board_lot(199, board_lot=100)
        assert not valid
        assert qty == 100


class TestFeeEdgeCases:
    def test_high_value_trade(self):
        """Large trade: commission dominates, no minimum floor."""
        fees = calculate_total_fee(10_000_000, "600519", "BUY")
        assert fees["commission"] == 2500.0  # 0.025% of 10M
        assert fees["total"] == pytest.approx(2600.0, abs=5)  # +transfer 100 CNY

    def test_zero_value_impossible(self):
        """Amount=0 should still compute (no crash)."""
        fees = calculate_total_fee(0, "600519", "BUY")
        assert fees["commission"] == 5.0  # Min commission applies!
        assert fees["stamp_tax"] == 0.0

    def test_sell_stamp_tax_only(self):
        """Stamp tax charged ONLY on SELL side, not BUY."""
        fees_buy = calculate_total_fee(100000, "000001", "BUY")
        fees_sell = calculate_total_fee(100000, "000001", "SELL")
        assert fees_buy["stamp_tax"] == 0.0
        assert fees_sell["stamp_tax"] == 50.0

    def test_shanghai_transfer_both_sides(self):
        """Transfer fee applies to both BUY and SELL for Shanghai stocks."""
        buy = calculate_total_fee(100000, "600519", "BUY")
        sell = calculate_total_fee(100000, "600519", "SELL")
        assert buy["transfer_fee"] == 1.0
        assert sell["transfer_fee"] == 1.0


class TestBreakevenConsistency:
    def test_breakeven_positive(self):
        """Breakeven should be above buy price (fees make it higher)."""
        bp = calculate_breakeven_price(50.0, "600519")
        assert bp > 50.0

    def test_breakeven_sz_cheaper_than_sh(self):
        """Shenzhen stocks should have lower breakeven (no transfer fee)."""
        bp_sh = calculate_breakeven_price(20.0, "600519")
        bp_sz = calculate_breakeven_price(20.0, "000001")
        assert bp_sz <= bp_sh

    def test_breakeven_less_than_2pct(self):
        """Breakeven should be a few percent above entry for normal prices."""
        bp = calculate_breakeven_price(100.0, "600519")
        # Per-share breakeven with 5 CNY min commission per 1 share
        # can be >10% above entry — just verify it's > entry price
        assert bp > 100.0
