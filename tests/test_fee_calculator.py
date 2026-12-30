"""Unit tests for A-share fee calculator."""

import pytest
from src.simulation.fee_calculator import (
    calculate_commission,
    calculate_stamp_tax,
    calculate_transfer_fee,
    calculate_total_fee,
    calculate_breakeven_price,
    calculate_roundtrip_cost,
)


class TestCommission:
    def test_below_minimum_returns_min(self):
        # 10000 * 0.025% = 2.5 → below 5 CNY min → returns 5
        fee = calculate_commission(10000, rate=0.00025, min_fee=5.0)
        assert fee == 5.0

    def test_above_minimum(self):
        fee = calculate_commission(50000, rate=0.00025)
        assert fee == 12.5

    def test_minimum_at_boundary(self):
        fee = calculate_commission(20000, rate=0.00025)
        assert fee == 5.0

    def test_negative_amount_raises(self):
        with pytest.raises(ValueError):
            calculate_commission(-100)


class TestStampTax:
    def test_sell_only(self):
        assert calculate_stamp_tax(10000, "SELL", rate=0.0005) == 5.0

    def test_buy_zero(self):
        assert calculate_stamp_tax(10000, "BUY", rate=0.0005) == 0.0

    def test_case_insensitive(self):
        assert calculate_stamp_tax(10000, "sell", rate=0.0005) == 5.0
        assert calculate_stamp_tax(10000, "buy", rate=0.0005) == 0.0

    def test_invalid_direction_raises(self):
        with pytest.raises(ValueError):
            calculate_stamp_tax(10000, "HOLD")


class TestTransferFee:
    def test_shanghai_applies(self):
        fee = calculate_transfer_fee(10000, "600519", rate=0.00001)
        assert fee == 0.1

    def test_shenzhen_applies(self):
        # 2022-04-29 起过户费统一对沪深两市股票(0/3/6 开头)收取
        fee = calculate_transfer_fee(10000, "000001", rate=0.00001)
        assert fee == 0.1

    def test_star_market_applies(self):
        fee = calculate_transfer_fee(10000, "688981", rate=0.00001)
        assert fee == 0.1


class TestTotalFee:
    def test_buy_shanghai(self):
        fees = calculate_total_fee(50000, "600519", "BUY")
        assert fees["commission"] == 12.5
        assert fees["stamp_tax"] == 0.0
        assert fees["transfer_fee"] == 0.5
        assert fees["total"] == 13.0

    def test_sell_shanghai(self):
        fees = calculate_total_fee(50000, "600519", "SELL")
        assert fees["stamp_tax"] == 25.0
        assert fees["total"] == 38.0

    def test_buy_shenzhen(self):
        fees = calculate_total_fee(50000, "000001", "BUY")
        assert fees["transfer_fee"] == 0.5
        assert fees["total"] == 13.0

    def test_small_trade_min_commission(self):
        fees = calculate_total_fee(1000, "600519", "BUY")
        assert fees["commission"] == 5.0


class TestBreakevenPrice:
    def test_breakeven_above_entry(self):
        bp = calculate_breakeven_price(10.00, "600519")
        assert bp > 10.00

    def test_shenzhen_cheaper_breakeven(self):
        bp_sh = calculate_breakeven_price(10.00, "600519")
        bp_sz = calculate_breakeven_price(10.00, "000001")
        assert bp_sh >= bp_sz

    def test_negative_price_raises(self):
        with pytest.raises(ValueError):
            calculate_breakeven_price(-5, "600519")


class TestRoundtripCost:
    def test_profitable_roundtrip(self):
        result = calculate_roundtrip_cost(10.00, 10.50, 100, "600519")
        assert result["gross_profit"] == 50.0
        assert result["net_profit"] < 50.0
        assert result["total_fees"] > 0

    def test_losing_roundtrip(self):
        result = calculate_roundtrip_cost(10.00, 9.50, 100, "600519")
        assert result["net_profit"] < result["gross_profit"]
