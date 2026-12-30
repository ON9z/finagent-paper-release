"""A-share market trading constraints and validation.

This module enforces real A-share market trading rules for paper trading:
- T+1 settlement: shares bought today cannot be sold until next trading day.
- Price limits: stocks have daily up/down limits based on market and ST status.
- Circuit breakers: trading is blocked when a stock hits its price limit.
- ST stock rules: optionally exclude ST (Special Treatment) stocks.
- Board lots: orders must be in multiples of the board lot size (default 100).
"""

from __future__ import annotations

import re
from typing import Optional


# ---------------------------------------------------------------------------
# Board-lot constants
# ---------------------------------------------------------------------------

DEFAULT_BOARD_LOT = 100
"""Default board lot size for A-share stocks (shares per lot)."""


# ---------------------------------------------------------------------------
# Price-limit percentages by market type
# ---------------------------------------------------------------------------

def get_limit_pct(market: str, is_st: int = 0) -> float:
    """Return the daily price limit percentage for a market segment (main-board rule).

    2026-08-29 修: 原实现把「ST 一律 5%」放在最前, 但北京交易所没有 ST 单独 5% 限制
    (北交所全部 30%), 且创业板/科创板 ST 是 20%(注册制后)。本函数是**主板通用**规则
    (无 symbol 参数), 创业板/科创板 ST 的 20% 覆盖在 ``_get_price_limit_pct_for_symbol``
    里(symbol-aware)。凡有 symbol 的调用请优先用那个函数。

    Rules (as a fraction of 1, e.g. 0.10 for 10%):
        - Beijing Exchange (all incl. 风险警示股): 30%
        - Main-board ST / *ST (is_st >= 1):        5%
        - Main board (all else):                   10%

    Args:
        market: Market code -- ``"SH"``, ``"SZ"``, or ``"BJ"``.
        is_st: ST flag, where 0 = normal, 1 = ST, 2 = \\*ST.

    Returns:
        Limit fraction (e.g. 0.10 for 10%).
    """
    if market == "BJ":
        return 0.30
    if is_st >= 1:
        return 0.05
    return 0.10


def _detect_market_from_symbol(symbol: str) -> str:
    """Infer the market code from a stock symbol prefix.

    Mapping:
        - ``6xxxxx``  -> SH (Shanghai main / STAR)
        - ``5xxxxx``  -> SH (Shanghai ETFs/LOFs)
        - ``0xxxxx``, ``3xxxxx`` -> SZ (Shenzhen main / ChiNext)
        - ``1xxxxx``, ``2xxxxx`` -> SZ (Shenzhen ETFs/LOFs)
        - ``8xxxxx``, ``4xxxxx``, ``9xxxxx`` -> BJ (Beijing)

    Args:
        symbol: A-share stock code as a string (e.g. ``"600519"``).

    Returns:
        Market code: ``"SH"``, ``"SZ"``, or ``"BJ"``.
    """
    symbol = symbol.strip()
    if not symbol:
        raise ValueError("symbol must not be empty")

    first_char = symbol[0]
    if first_char in ("6", "5"):  # Shanghai stocks + ETFs
        return "SH"
    if first_char in ("0", "3", "1", "2"):  # Shenzhen stocks + ETFs + LOFs
        return "SZ"
    if first_char in ("8", "4", "9"):
        return "BJ"
    raise ValueError(f"Cannot determine market from symbol: {symbol!r}")


def _get_price_limit_pct_for_symbol(symbol: str, market: str, is_st: int = 0) -> float:
    """Return the price limit percentage factoring in symbol-based overrides.

    2026-08-29 修: 原实现把「ST 一律 5%」放在 symbol 前缀判定**之前**, 导致创业板/
    科创板 ST 股被错算成 5% 涨停价(实际注册制后仍是 20%)。正确顺序: 先按 symbol 前缀
    判创业板/科创板(含 ST 都是 20%)→ 北交所(30%)→ 主板 ST(5%)→ 主板(10%)。

    ChiNext (300/301/302xxx) and STAR (688xxx) — including their ST stocks — are
    20%; Beijing Exchange is 30%; only main-board ST is 5%.
    """
    symbol_clean = symbol.strip()

    if symbol_clean.startswith(("300", "301", "302")):  # ChiNext (incl. 注册制 301xxx, ST 也 20%)
        return 0.20
    if symbol_clean.startswith(("688", "689")):  # STAR / 科创板CDR (ST 也 20%)
        # ⚠ 2026-09-28 补漏: 原为 `"688"` 单值 ⇒ **689xxx（科创板 CDR）漏判**，
        #   落到下面主板分支 ⇒ 返回 0.10（甚至 is_st 时 0.05）⇒ ⛔ 错。
        #   实测判据（不靠规则文档，用它自己的行情）: 689009 九号公司
        #     high/pre_close 多日**恰为 +20.0%**（2020-11-05 61.353/51.128、
        #     2020-11-20 83.073/69.229；2025-02-21 +19.6%）
        #   校准（同一测法在已知组上）: 已知 10% 板 five（600519/600036/000001/
        #     601318/600030）max|chg| 全 ≤10.04、日振幅全 ≤0.1432 ⇒ 10% 被排除。
        #   ⭐ 同形状的 `limit_up.limit_pct` 一直写的是 `("30","68","689")` ⇒ 两实现
        #     此前**分叉**（守卫 `test_price_limit_implementations_agree` 抓到）。
        return 0.20
    if market == "BJ":
        return 0.30  # 北交所(含风险警示股)30%, 无 ST 单独 5%
    if is_st >= 1:
        return 0.05  # 主板 ST
    return 0.10  # 主板


# ---------------------------------------------------------------------------
# T+1 constraint
# ---------------------------------------------------------------------------

def check_t1_constraint(
    position: Optional[object],
    direction: str,
    quantity: float,
) -> tuple[bool, str]:
    """Check whether T+1 settlement allows the requested trade.

    - **BUY**: always allowed (no restriction on buying).
    - **SELL**: the position's *available quantity* (shares settled from prior
      days) must be at least *quantity*.

    Args:
        position: A ``SimPosition`` ORM object (or any object with an
            ``available_qty`` attribute), or ``None`` if no position exists.
        direction: ``"BUY"`` or ``"SELL"``.
        quantity: Number of shares requested.

    Returns:
        ``(allowed, reason)`` tuple.
    """
    direction = direction.upper().strip()
    if direction == "BUY":
        return True, ""

    if position is None:
        return False, "No position — cannot sell what you don't own"

    # Support both ORM objects and dicts
    if isinstance(position, dict):
        available = position.get("available_qty", 0) or 0
    else:
        available = getattr(position, "available_qty", 0) or 0

    if available < quantity:
        return False, f"T+1: insufficient available shares (have {available}, need {quantity})"
    return True, ""


# ---------------------------------------------------------------------------
# Price-limit check
# ---------------------------------------------------------------------------

def check_price_limit(
    symbol: str,
    price: float,
    pre_close: float,
    market: str,
    is_st: int = 0,
) -> dict:
    """Compute limit-up / limit-down prices and flag whether *price* is at a
    limit.

    Args:
        symbol: Stock code (e.g. ``"600519"``). Used to detect ChiNext / STAR.
        price: Current trading price.
        pre_close: Previous closing price.
        market: Market code (``"SH"``, ``"SZ"``, ``"BJ"``).
        is_st: ST flag (0 = normal, 1 = ST, 2 = \\*ST).

    Returns:
        dict with keys:
            - ``is_limit_up`` (bool)
            - ``is_limit_down`` (bool)
            - ``limit_up_price`` (float)
            - ``limit_down_price`` (float)
            - ``limit_pct`` (float)

    Raises:
        ValueError: If *pre_close* is zero or negative.
    """
    if pre_close <= 0:
        raise ValueError(f"pre_close must be positive, got {pre_close!r}")

    limit_pct = _get_price_limit_pct_for_symbol(symbol, market, is_st)

    # A股涨跌停价按"四舍五入"(half-up)到 0.01 元; Python round 是 banker's rounding(.xx5 取偶),
    # 且 float 乘法在 .xx5 边界会掉 1 分(实测 0.35×1.3 → 0.45 应为 0.46, 80000 样本 141 处)。用 Decimal 精确算。
    from decimal import Decimal, ROUND_HALF_UP
    pc = Decimal(str(pre_close))
    pct = Decimal(str(limit_pct))
    limit_up_price = float((pc * (1 + pct)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    limit_down_price = float((pc * (1 - pct)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    # ST stocks and some edge cases: limit_down cannot be negative
    if limit_down_price < 0.01:
        limit_down_price = 0.01

    is_limit_up = price >= limit_up_price
    is_limit_down = price <= limit_down_price

    return {
        "is_limit_up": is_limit_up,
        "is_limit_down": is_limit_down,
        "limit_up_price": limit_up_price,
        "limit_down_price": limit_down_price,
        "limit_pct": limit_pct,
    }


# ---------------------------------------------------------------------------
# Circuit-breaker check
# ---------------------------------------------------------------------------

def check_circuit_breaker(
    is_limit_up: bool,
    is_limit_down: bool,
    direction: str,
) -> tuple[bool, str]:
    """Check whether the trading direction is blocked by a circuit breaker.

    - If the stock is at **limit up**, BUY orders are rejected (you cannot
      chase a涨停板).
    - If the stock is at **limit down**, SELL orders are rejected (you cannot
      dump into a跌停板).

    Args:
        is_limit_up: Whether the current price equals the limit-up price.
        is_limit_down: Whether the current price equals the limit-down price.
        direction: ``"BUY"`` or ``"SELL"``.

    Returns:
        ``(allowed, reason)`` tuple.
    """
    direction = direction.upper().strip()

    if is_limit_up and direction == "BUY":
        return False, "Cannot buy at limit-up price (circuit breaker)"
    if is_limit_down and direction == "SELL":
        return False, "Cannot sell at limit-down price (circuit breaker)"

    return True, ""


# ---------------------------------------------------------------------------
# ST stock check
# ---------------------------------------------------------------------------

def check_st_stock(is_st: int, exclude_st: bool = True) -> tuple[bool, str]:
    """Check whether trading is allowed for an ST / \\*ST stock.

    When *exclude_st* is ``True``, any stock with ``is_st >= 1`` is rejected.

    Args:
        is_st: ST flag (0 = normal, 1 = ST, 2 = \\*ST).
        exclude_st: If True, reject ST stocks outright.

    Returns:
        ``(allowed, reason)`` tuple.
    """
    if exclude_st and is_st >= 1:
        label = "ST" if is_st == 1 else "*ST"
        return False, f"{label} stocks are excluded from trading"
    return True, ""


# ---------------------------------------------------------------------------
# Board-lot validation
# ---------------------------------------------------------------------------

def get_board_lot_rule(symbol: str) -> tuple[int, int]:
    """Return ``(min_qty, increment)`` board-lot rule for a stock symbol.

    A股手数规则(2024):
        - 科创板 688xxx: 最低 200 股, 之后 **1 股递增**(非 100 整数倍)
        - 北交所 8/4/9xxx: 最低 100 股, 之后 **1 股递增**
        - 主板/创业板: 最低 100 股, 100 股整数倍

    Args:
        symbol: Stock code (e.g. ``"688017"``, ``"830799"``, ``"600519"``).

    Returns:
        ``(min_qty, increment)``.
    """
    s = symbol.strip()
    if s.startswith("688"):             # 科创板(ST 也 200 股起)
        return (200, 1)
    if s and s[0] in ("8", "4", "9"):   # 北交所
        return (100, 1)
    return (100, 100)                    # 主板/创业板


def check_board_lot(
    quantity: float,
    board_lot: int = DEFAULT_BOARD_LOT,
    symbol: Optional[str] = None,
) -> tuple[bool, int]:
    """Validate board-lot alignment and return the adjusted quantity.

    2026-08-29 修: 原实现全线用 ``board_lot=100`` 整数倍, 漏掉科创板 688
    (最低 200 股后 1 股递增)与北交所(100 股后 1 股递增), 会把 688 的 100 股
    误判合法、把 250 股误判非法。现加 ``symbol`` 参数: 传了 symbol 就用
    symbol 感知规则; 否则回退到 ``board_lot`` 整数倍(默认 100)。

    Args:
        quantity: Requested number of shares.
        board_lot: Shares per board lot (default 100), 仅在未传 ``symbol`` 时生效。
        symbol: 可选, 股票代码, 用于科创板/北交所手数规则。

    Returns:
        ``(valid, adjusted_quantity)``. ``valid`` 为 ``True`` 表示 quantity
        已是合法手数(无需调整), ``False`` 表示非法/需调整; ``adjusted_quantity``
        为对齐后的数量(低于最低手数时返回 0 以触发调用方拒绝)。
    """
    qty = int(quantity)

    if symbol:
        min_qty, inc = get_board_lot_rule(symbol)
        if inc == 1:
            # 科创板/北交所: 最低 N 股, 之后任意整数(低于最低 → 拒绝)
            if qty < min_qty:
                return False, 0
            return True, qty
        # 主板/创业板: 100 整数倍
        lots = qty // inc
        adjusted = lots * inc
        return (adjusted == qty), adjusted

    if board_lot <= 0:
        raise ValueError(f"board_lot must be positive, got {board_lot!r}")

    lots = qty // board_lot
    adjusted = lots * board_lot
    valid = adjusted == qty
    return valid, adjusted


# ---------------------------------------------------------------------------
# Master validation
# ---------------------------------------------------------------------------

def check_sell_lot(
    quantity: float,
    held: float,
    symbol: Optional[str] = None,
) -> tuple[bool, str]:
    """A 股**卖出委托**的手数规则。**口径以交易所原文为准，⛔ 不是自编。**

    ## 权威来源（2026-09-25 实取原文；⚠ 之前两版都是我按口述/推断写的）

      · **深交所投资者服务部**（`investor.szse.cn/institute/rules/t20230706_601604.html`）逐字：
        「通过竞价交易买入主板或创业板股票的，申报数量应当为100股或其整数倍。
        **卖出股票时，余额不足100股部分，应当一次性申报卖出**。」
      · **证监会吉林监管局**（`csrc.gov.cn/jilin/c105397/c1267916/content.shtml`）逐字：
        「申报卖出时，单笔申报数量应当不小于200股，超过200股的部分，可以以1股为单位递增。
        **余额不足200股时，应当一次性申报卖出**，如，199股需一次性申报卖出。」

    ## ⭐ 规则约束的是【余额不足 `lot` 的那一部分】

    它必须**一次性**申报卖出（⛔ 不能拆开）。⭐ 它**没有**要求「卖出必须 ≥1 手整手 + 零股」。
      ⇒ 持仓 **150 卖 50** = 把「不足 100 股的那 50」一次性卖出 ⇒ **合法**
      ⇒ 持仓 **150 卖 120** = 零股部分被拆（卖 20 留 30）⇒ **非法**

    ## ⚠ 两处我【造】过的口径（2026-09-25 一并撤回，都靠原文纠正）

      ① **过度限制**：第一版（按用户 4 条口述实现）多加了 `q > odd_h`「至少含 1 手整手」。
         ⛔ 该条件**在交易所规则里不存在** ⇒ 会把合法的「150 卖 50」误拒。
      ② **过度宽松**：原写「`inc == 1` ⇒ 任意整数皆可（无零股概念）」。
         而原文是「单笔申报数量应当**不小于 200 股**」⇒ ⭐ **1150 股卖 1 股在交易所是废单**。
      ⇒ 两处都不是"口述不清"，是**我没去查那个能决定结论的地方**。

    公式（`q` 委托量 · `h` 持仓 · `min_qty`/`inc` 见 `get_board_lot_rule`）：
      · **主板/创业板**（`inc == 100`）：`q % 100 == 0` **或** `q % 100 == h % 100`
      · **科创板 688 / 北交所**（`inc == 1`）：`q >= min_qty` **或** `q == h`
      （`q == h` 在两种情形下都被各自的分支覆盖：整手全卖 · 与"余额不足时一次性全卖"）

    ⚠ **诚实边界（未核）**：**北交所**那条**未取到原文**，按科创板同构**推断**（`q>=100 或 q==h`）；
      **沪市主板**原文亦未单独取 —— 深市主板/创业板的原文已取，两市该条同口径，按同一公式处理，
      ⛔ 但"沪市同口径"这一句是**推断**而非实测。

    Returns:
        ``(ok, reason)``。``reason`` 仅在 ``ok=False`` 时有值。
    """
    q, h = int(quantity), int(held)
    if q <= 0:
        return False, f"卖出数量必须 > 0, 得 {q}"
    if q > h:
        return False, f"卖出 {q} 超过持仓 {h}"
    min_qty, inc = get_board_lot_rule(symbol) if symbol else (100, 100)
    if inc == 1:
        # 科创板/北交所：单笔 ≥ min_qty，或"余额不足 min_qty 时一次性全卖"
        if q >= min_qty or q == h:
            return True, ""
        return False, (f"手数违规: {symbol} 单笔申报须 ≥ {min_qty} 股"
                       f"（余额不足 {min_qty} 股时才可一次性全卖）—— 卖出 {q}、持仓 {h}")
    # 主板/创业板：整手，或"余额不足 100 股的那部分一次性卖出"
    lot = 100
    if q % lot == 0 or q % lot == h % lot:
        return True, ""
    return False, (f"手数违规: 持仓 {h}、卖出 {q} —— 既非 {lot} 股整数倍, "
                   f"也非「一次性卖出不足 {lot} 股的那 {h % lot} 股」(会拆开零股)")


def validate_order(
    order_params: dict,
    position: Optional[object],
    stock_info: dict,
) -> dict:
    """Run all A-share trading constraint checks against a proposed order.

    This is the single-entry validation that mimics a broker's pre-trade risk
    checks.

    Args:
        order_params:
            Dictionary with keys:
                - ``symbol`` (str)
                - ``direction`` (str, ``"BUY"`` / ``"SELL"``)
                - ``price`` (float)
                - ``quantity`` (int)
                - ``market`` (str, optional -- auto-detected if omitted)
        position:
            Current ``SimPosition`` for the symbol, or ``None``.
            Must have ``available_qty`` attribute for SELL checks.
        stock_info:
            Dictionary with keys:
                - ``pre_close`` (float) -- previous close, **required**
                - ``is_st`` (int, optional, default 0)

    Returns:
        dict with keys:
            - ``valid`` (bool)
            - ``reason`` (str) -- empty string when valid
            - ``adjusted_qty`` (int) -- board-lot-adjusted quantity
            - ``check_details`` (dict) -- per-check breakdown
    """
    symbol = order_params.get("symbol", "")
    direction = str(order_params.get("direction", "")).upper().strip()
    price = float(order_params.get("price", 0))
    quantity = int(order_params.get("quantity", 0))
    market = order_params.get("market") or _detect_market_from_symbol(symbol)

    pre_close = float(stock_info.get("pre_close", 0))
    is_st = int(stock_info.get("is_st", 0))
    exclude_st = bool(stock_info.get("exclude_st", True))
    board_lot = int(stock_info.get("board_lot", DEFAULT_BOARD_LOT))

    checks: dict = {}
    reasons: list[str] = []

    # --- 1. Direction ---
    if direction not in ("BUY", "SELL"):
        return {
            "valid": False,
            "reason": f"Invalid direction: {direction!r} (must be BUY or SELL)",
            "adjusted_qty": 0,
            "check_details": {},
        }

    # --- 2. Board lot ---
    lot_valid, adjusted_qty = check_board_lot(quantity, board_lot, symbol=symbol)
    checks["board_lot"] = {"valid": lot_valid, "adjusted_qty": adjusted_qty}
    if adjusted_qty <= 0:
        reasons.append(
            f"Quantity {quantity} rounds to 0 after board-lot ({board_lot}) adjustment"
        )
        return {
            "valid": False,
            "reason": "; ".join(reasons),
            "adjusted_qty": 0,
            "check_details": checks,
        }
    if not lot_valid:
        reasons.append(
            f"Quantity {quantity} is not a multiple of board lot {board_lot}; "
            f"adjusted to {adjusted_qty}"
        )
    quantity = adjusted_qty

    # --- 3. ST stock ---
    st_allowed, st_reason = check_st_stock(is_st, exclude_st)
    checks["st_stock"] = {"allowed": st_allowed, "reason": st_reason}
    if not st_allowed:
        reasons.append(st_reason)

    # --- 4. Price limit ---
    if pre_close <= 0:
        reasons.append(f"Missing or invalid pre_close: {pre_close}")
    else:
        limit_info = check_price_limit(symbol, price, pre_close, market, is_st)
        checks["price_limit"] = limit_info

        # --- 5. Circuit breaker ---
        cb_allowed, cb_reason = check_circuit_breaker(
            limit_info["is_limit_up"],
            limit_info["is_limit_down"],
            direction,
        )
        checks["circuit_breaker"] = {"allowed": cb_allowed, "reason": cb_reason}
        if not cb_allowed:
            reasons.append(cb_reason)

    # --- 6. T+1 ---
    t1_ok, t1_reason = check_t1_constraint(position, direction, quantity)
    checks["t1_constraint"] = {"valid": t1_ok, "reason": t1_reason}
    if not t1_ok:
        reasons.append(t1_reason)

    valid = len(reasons) == 0
    reason = "; ".join(reasons)

    return {
        "valid": valid,
        "reason": reason,
        "adjusted_qty": quantity,
        "check_details": checks,
    }
