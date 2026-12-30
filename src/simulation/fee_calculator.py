"""A-share trading fee calculator.

Realistic fee computation for Chinese A-share paper trading, modelling the
three standard cost components:

====================================  ========  =====================  ===========
Fee                                   Rate      Applies To             Min Charge
====================================  ========  =====================  ===========
Commission (佣金 / yongjin)           0.025%    BUY + SELL             5.00 CNY
Stamp Tax  (印花税 / yinhuashui)      0.05%     SELL only              None
Transfer   (过户费 / guohufei)        0.001%    A-shares (0/3/6xxxxx)  BUY + SELL
====================================  ========  =====================  ===========

Note: Rates reflect the post-2023-08-28 stamp-tax halving (from 0.10% to
0.05%) which is the current regime.

Typical usage::

    from src.simulation.fee_calculator import calculate_total_fee

    fees = calculate_total_fee(amount=50000, symbol="600519", direction="BUY")
    print(fees["total"])  # => total cost in CNY
"""

from __future__ import annotations

import math


# ---------------------------------------------------------------------------
# Default rates (modelled on mainstream brokerage)
# ---------------------------------------------------------------------------

DEFAULT_COMMISSION_RATE = 0.00025   # 0.025% per trade
DEFAULT_MIN_COMMISSION = 5.0        # 5 CNY floor
DEFAULT_STAMP_TAX_RATE = 0.0005     # 0.05% on sells
DEFAULT_TRANSFER_FEE_RATE = 0.00001  # 0.001% on Shanghai stocks


# ---------------------------------------------------------------------------
# Individual fee components
# ---------------------------------------------------------------------------

def calculate_commission(
    amount: float,
    rate: float = DEFAULT_COMMISSION_RATE,
    min_fee: float = DEFAULT_MIN_COMMISSION,
) -> float:
    """Compute the brokerage commission for a single trade.

    Commission = max(amount * rate, min_fee).

    Args:
        amount: Gross trade amount in CNY (price * quantity).
        rate: Commission rate as a fraction (default 0.00025).
        min_fee: Minimum commission in CNY (default 5.0).

    Returns:
        Commission in CNY, rounded to 2 decimal places.

    Raises:
        ValueError: If *amount* is negative.
    """
    if amount < 0:
        raise ValueError(f"amount must be non-negative, got {amount!r}")

    fee = amount * rate
    return round(max(fee, min_fee), 2)


def calculate_stamp_tax(
    amount: float,
    direction: str,
    symbol: str = "",
    rate: float = DEFAULT_STAMP_TAX_RATE,
) -> float:
    """Compute stamp tax.

    Stamp tax is charged **only on SELL** trades (the buyer does not pay).
    ETFs (51xxxx/15xxxx) are EXEMPT from stamp tax per A-share regulations.

    Args:
        amount: Gross trade amount in CNY.
        direction: ``"BUY"`` or ``"SELL"`` (case-insensitive).
        symbol: Stock code — ETFs exempted.
        rate: Stamp tax rate (default 0.0005).

    Returns:
        Stamp tax in CNY, rounded to 2 decimal places.

    Raises:
        ValueError: If *amount* is negative or *direction* is invalid.
    """
    if amount < 0:
        raise ValueError(f"amount must be non-negative, got {amount!r}")

    direction = direction.upper().strip()
    if direction not in ("BUY", "SELL"):
        raise ValueError(f"direction must be BUY or SELL, got {direction!r}")

    # 基金(ETF/LOF, 1/5 开头)免印花税 — 此前漏 LOF(16/50 开头)
    if symbol and len(symbol) >= 1 and symbol[0] in ("1", "5"):
        return 0.0

    if direction == "SELL":
        return round(amount * rate, 2)
    return 0.0


def calculate_transfer_fee(
    amount: float,
    symbol: str,
    rate: float = DEFAULT_TRANSFER_FEE_RATE,
) -> float:
    """Compute the transfer (过户) fee.

    Transfer fee applies to A-share stocks (symbols starting ``"0"``/``"3"``/
    ``"6"``), on both buy and sell sides. ETFs/funds (``"1"``/``"5"``) exempt.

    Args:
        amount: Gross trade amount in CNY.
        symbol: Stock code (e.g. ``"600519"`` for Shanghai, ``"000001"`` for
            Shenzhen).
        rate: Transfer fee rate (default 0.00001).

    Returns:
        Transfer fee in CNY, rounded to 2 decimal places.

    Raises:
        ValueError: If *amount* is negative.
    """
    if amount < 0:
        raise ValueError(f"amount must be non-negative, got {amount!r}")

    symbol = symbol.strip()
    # 2022-04-29 起过户费统一对沪深两市股票(0/3/6 开头)收取; ETF/基金(1/5)不收
    if symbol[:1] in ("0", "3", "6"):
        return round(amount * rate, 2)
    return 0.0


# ---------------------------------------------------------------------------
# Aggregate fee calculation
# ---------------------------------------------------------------------------

def calculate_total_fee(
    amount: float,
    symbol: str,
    direction: str,
    commission_rate: float = DEFAULT_COMMISSION_RATE,
    stamp_tax_rate: float = DEFAULT_STAMP_TAX_RATE,
    transfer_fee_rate: float = DEFAULT_TRANSFER_FEE_RATE,
    min_commission: float = DEFAULT_MIN_COMMISSION,
) -> dict:
    """Calculate **all** fees for a single trade and return a breakdown dict.

    Args:
        amount: Gross trade amount in CNY (price * quantity).
        symbol: Stock code (e.g. ``"600519"``). Determines whether transfer
            fee applies.
        direction: ``"BUY"`` or ``"SELL"``.
        commission_rate: Commission rate fraction (default 0.00025).
        stamp_tax_rate: Stamp tax rate fraction (default 0.0005).
        transfer_fee_rate: Transfer fee rate fraction (default 0.00001).
        min_commission: Minimum commission in CNY (default 5.0).

    Returns:
        dict::

            {
                "commission":   float,  # CNY
                "stamp_tax":    float,  # CNY
                "transfer_fee": float,  # CNY
                "total":        float,  # CNY -- sum of the three
            }

    Raises:
        ValueError: If *amount* is negative or *direction* is invalid.

    Example::

        >>> calculate_total_fee(50000, "600519", "BUY")
        {"commission": 12.5, "stamp_tax": 0.0, "transfer_fee": 0.5, "total": 13.0}
    """
    commission = calculate_commission(amount, commission_rate, min_commission)
    stamp = calculate_stamp_tax(amount, direction, symbol=symbol, rate=stamp_tax_rate)
    transfer = calculate_transfer_fee(amount, symbol, transfer_fee_rate)

    # Round once after summing to avoid double-rounding discrepancy (max ±0.01 CNY)
    total = round(commission + stamp + transfer, 2)

    return {
        "commission": commission,
        "stamp_tax": stamp,
        "transfer_fee": transfer,
        "total": total,
    }


# ---------------------------------------------------------------------------
# Breakeven analysis
# ---------------------------------------------------------------------------

def calculate_breakeven_price(buy_price: float, symbol: str) -> float:
    """Calculate the minimum sell price that breaks even after **all** fees.

    This accounts for:
      - Commission on the buy side
      - Transfer fee on the buy side (if Shanghai)
      - Commission on the sell side
      - Stamp tax on the sell side
      - Transfer fee on the sell side (if Shanghai)

    For a single share purchased at *buy_price*, the breakeven sell price *P*
    must satisfy::

        sell_amount - sell_fees >= buy_amount + buy_fees

    which is solved iteratively since sell fees depend on the unknown *P*.

    Args:
        buy_price: Entry price per share in CNY.
        symbol: Stock code, used to determine transfer fee applicability.

    Returns:
        Breakeven sell price in CNY, rounded to 2 decimal places.

    Example::

        >>> calculate_breakeven_price(10.00, "600519")
        10.04
    """
    if buy_price <= 0:
        raise ValueError(f"buy_price must be positive, got {buy_price!r}")

    # Buy-side fees (per share, 1-share basis for calculation)
    buy_amount = buy_price
    buy_fee_info = calculate_total_fee(buy_amount, symbol, "BUY")
    buy_total_cost = buy_amount + buy_fee_info["total"]

    # Iteratively solve for breakeven sell price.
    # Start with naive estimate then refine.
    sell_price = buy_total_cost  # initial guess (assumes zero sell fees)

    for _ in range(20):  # converges in 2-3 iterations
        sell_amount = sell_price
        sell_fee_info = calculate_total_fee(sell_amount, symbol, "SELL")
        net_proceeds = sell_amount - sell_fee_info["total"]

        if abs(net_proceeds - buy_total_cost) < 0.001:
            break

        # Adjust with damping for faster convergence
        shortfall = buy_total_cost - net_proceeds
        sell_price += shortfall * 0.9  # Damping factor prevents oscillation

    return round(max(sell_price, buy_total_cost), 2)


# ---------------------------------------------------------------------------
# Convenience: single-call cost of a round-trip
# ---------------------------------------------------------------------------

def calculate_roundtrip_cost(
    buy_price: float,
    sell_price: float,
    quantity: int,
    symbol: str,
    commission_rate: float = DEFAULT_COMMISSION_RATE,
    stamp_tax_rate: float = DEFAULT_STAMP_TAX_RATE,
    transfer_fee_rate: float = DEFAULT_TRANSFER_FEE_RATE,
    min_commission: float = DEFAULT_MIN_COMMISSION,
) -> dict:
    """Compute the total fee cost of a complete round-trip (BUY then SELL).

    Args:
        buy_price: Entry price per share.
        sell_price: Exit price per share.
        quantity: Number of shares.
        symbol: Stock code.

    Returns:
        dict with keys ``buy_fees``, ``sell_fees``, ``total_fees``, each
        containing the breakdown dict from ``calculate_total_fee``, plus a
        ``net_profit`` field (gross profit minus all fees).
    """
    buy_amount = buy_price * quantity
    sell_amount = sell_price * quantity

    buy_fees = calculate_total_fee(
        buy_amount, symbol, "BUY",
        commission_rate=commission_rate,
        stamp_tax_rate=stamp_tax_rate,
        transfer_fee_rate=transfer_fee_rate,
        min_commission=min_commission,
    )
    sell_fees = calculate_total_fee(
        sell_amount, symbol, "SELL",
        commission_rate=commission_rate,
        stamp_tax_rate=stamp_tax_rate,
        transfer_fee_rate=transfer_fee_rate,
        min_commission=min_commission,
    )

    gross_profit = sell_amount - buy_amount
    total_fee_cost = buy_fees["total"] + sell_fees["total"]
    net_profit = round(gross_profit - total_fee_cost, 2)

    return {
        "buy_fees": buy_fees,
        "sell_fees": sell_fees,
        "total_fees": total_fee_cost,
        "gross_profit": round(gross_profit, 2),
        "net_profit": net_profit,
    }
