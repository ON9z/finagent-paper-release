"""Simulation engine for Chinese A-share paper trading.

This package provides:

- **constraints**: T+1 settlement, price limits, circuit breakers, ST rules, board lots.
- **fee_calculator**: Commission, stamp tax, transfer fee computation.
- **portfolio**: Paper trading portfolio manager with positions, cash, and P&L tracking.
"""

from src.simulation.constraints import (
    DEFAULT_BOARD_LOT,
    check_t1_constraint,
    check_price_limit,
    check_circuit_breaker,
    check_st_stock,
    check_board_lot,
    get_limit_pct,
    validate_order,
)

from src.simulation.fee_calculator import (
    DEFAULT_COMMISSION_RATE,
    DEFAULT_MIN_COMMISSION,
    DEFAULT_STAMP_TAX_RATE,
    DEFAULT_TRANSFER_FEE_RATE,
    calculate_commission,
    calculate_stamp_tax,
    calculate_transfer_fee,
    calculate_total_fee,
    calculate_breakeven_price,
    calculate_roundtrip_cost,
)

from src.simulation.portfolio import PaperPortfolio

__all__ = [
    # constraints
    "DEFAULT_BOARD_LOT",
    "check_t1_constraint",
    "check_price_limit",
    "check_circuit_breaker",
    "check_st_stock",
    "check_board_lot",
    "get_limit_pct",
    "validate_order",
    # fee_calculator
    "DEFAULT_COMMISSION_RATE",
    "DEFAULT_MIN_COMMISSION",
    "DEFAULT_STAMP_TAX_RATE",
    "DEFAULT_TRANSFER_FEE_RATE",
    "calculate_commission",
    "calculate_stamp_tax",
    "calculate_transfer_fee",
    "calculate_total_fee",
    "calculate_breakeven_price",
    "calculate_roundtrip_cost",
    # portfolio
    "PaperPortfolio",
]
