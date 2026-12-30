"""Deterministic order sizing for the Wave 1 execution path (O2-A).

The LLM proposal schema deliberately carries no quantity: the model picks a
symbol, a side, a confidence, a hypothesis and a horizon. This module turns
such a proposal -- plus the paper portfolio and a market price -- into an
integer share quantity using only the caps in spec §2.1:

* one symbol <= 10% of NAV (an add counts toward the same per-symbol cap);
* at most 3 *new* positions per trade date (an add is not a new position);
* cash floor: at least 20% of NAV stays in cash after a BUY;
* 100-share lot (a SELL below one lot is an odd-lot full exit);
* T+1: a SELL may only use ``available_qty``.

Every function is read-only and deterministic: the same inputs give the same
quantity, and nothing in the market DB is written. ``conn`` (the control DB)
is accepted for interface symmetry with the gateway but is not read.

Ambiguities are resolved in the safe direction and documented here, not left
to the caller:

* **fees**: a 0.1% buffer is reserved on top of ``price * qty`` when checking
  the cash floor, so ignored commission/stamp duty cannot eat into the 20%;
* **NULL ``market_value``**: NAV falls back to ``total_qty * (current_price,
  else avg_cost)``. If that fallback is also unknown the whole sizing fails
  closed (``unknown_nav``): silently counting the holding as 0 would *understate*
  NAV, and a lower NAV loosens the 20% cash floor -- the exact constraint the
  floor exists to enforce. Higher NAV is the tight direction;
* **existing position**: the per-symbol cap values it at ``total_qty * price``
  (today's sizing price), not a stale ``market_value``;
* **requested quantity**: an explicit positive ``quantity`` from the plan is a
  *ceiling*, not an exemption: BUY = ``min(requested, caps)``, SELL =
  ``min(requested, available)``. ``requested is None`` keeps the fill-to-cap
  behavior (the LLM proposal shape);
* **confidence**: validated (0..1) but does not scale the quantity; O2-A is a
  cap layer, not a Kelly layer (the reference case: confidence 0.6 still buys
  the full 10% NAV);
* **unknown positions schema**: when neither ``sim_trades(symbol, direction,
  executed_at)`` nor ``sim_positions(opened_at)`` is available, the daily
  new-position count is *unknown* and a BUY of a new symbol fails closed
  (``unknown_positions_schema``) instead of assuming 0 (which would bypass the
  3-position gate).

The zero-size reasons (``size_order_with_reason``) are stable strings; the
execution handler records them as ``zero_size:<reason>``.
"""
from __future__ import annotations

import math
import sqlite3

LOT = 100
MAX_SYMBOL_NAV_PCT = 0.10
MIN_CASH_NAV_PCT = 0.20
MAX_NEW_POSITIONS_PER_DAY = 3
FEE_BUFFER = 0.001  # reserved on top of price*qty for the cash floor


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    try:
        return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    except sqlite3.Error:
        return set()


def _rows(conn: sqlite3.Connection, sql: str, params=()) -> list[dict]:
    """SELECT rows as plain dicts (works with and without ``sqlite3.Row``)."""
    cur = conn.execute(sql, params)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def _number(value) -> float | None:
    """A finite float, or ``None`` for bools / junk / NaN / inf."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _positive(value) -> float | None:
    number = _number(value)
    return number if number is not None and number > 0 else None


def _lots(budget: float, unit_price: float) -> int:
    """Whole 100-share lots affordable for ``budget`` at ``unit_price``."""
    if budget is None or unit_price is None or budget <= 0 or unit_price <= 0:
        return 0
    lots = math.floor(budget / (unit_price * LOT) + 1e-9)
    return int(lots) * LOT


def _portfolio(conn: sqlite3.Connection, account: str) -> dict | None:
    if not {"id", "name", "cash"} <= _columns(conn, "sim_portfolios"):
        return None
    rows = _rows(conn, "SELECT id, cash FROM sim_portfolios WHERE name=? LIMIT 1",
                 (account,))
    if not rows:
        return None
    return {"id": int(rows[0]["id"]), "cash": _number(rows[0]["cash"]) or 0.0}


def _position(conn: sqlite3.Connection, portfolio_id: int,
              symbol: str) -> dict | None:
    if not {"portfolio_id", "symbol", "total_qty"} <= _columns(conn, "sim_positions"):
        return None
    rows = _rows(conn, "SELECT * FROM sim_positions WHERE portfolio_id=? AND symbol=?",
                 (portfolio_id, symbol))
    return rows[0] if rows else None


def _nav(conn: sqlite3.Connection, portfolio_id: int, cash: float) -> float | None:
    """NAV via :func:`account_metrics` -- the single implementation (O4-A).

    ``conn`` is the market/portfolio DB here (the historical parameter name).
    ``cash`` is kept for signature stability and no longer used: NAV is read
    from the portfolio row again inside ``account_metrics``, so there is one
    arithmetic path, not two.
    """
    del cash
    if not {"id", "name"} <= _columns(conn, "sim_portfolios"):
        return None
    rows = _rows(conn, "SELECT name FROM sim_portfolios WHERE id=?", (portfolio_id,))
    if not rows:
        return None
    metrics = account_metrics(None, conn, rows[0]["name"])
    return None if metrics is None else metrics["nav"]


def _available_qty(position: dict | None) -> int:
    if position is None:
        return 0
    # A NULL available_qty (column present) means "unknown / not yet settled":
    # selling it would need stock the account may not hold, so it is 0.
    if "available_qty" in position:
        available = _number(position.get("available_qty")) or 0.0
    else:
        available = _number(position.get("total_qty")) or 0.0
    return max(0, int(available))


def account_metrics(conn: sqlite3.Connection,
                    market_conn: sqlite3.Connection | None,
                    account: str) -> dict | None:
    """Single source of truth for NAV and per-position weights (O4-A).

    ``conn`` is the control DB (unused: the paper portfolio lives in the market
    DB) and is accepted for interface symmetry with
    :func:`size_order_with_reason`.

    ``None`` means the account's portfolio row cannot be read at all (missing
    table / columns / row) **or** a holding cannot be valued. The second case
    is exactly ``_nav``'s long-standing fail-closed rule: a holding whose
    ``market_value`` is NULL and whose ``current_price``/``avg_cost`` are also
    unknown is reported in ``unvalued`` and makes the whole answer ``None`` --
    counting it as 0 would understate NAV and thereby *loosen* the 20% cash
    floor. Consequently a non-``None`` result always has ``unvalued == 0``.

    Each position carries ``symbol``, ``qty``, ``available_qty``, ``price``
    (``current_price`` else ``avg_cost``; ``None`` when neither is known), the
    ``market_value`` used in NAV and ``weight`` (``market_value / nav``;
    ``None`` when NAV is not positive). :func:`_nav` delegates here, so sizing
    and the risk officer see one NAV formula.
    """
    del conn
    if market_conn is None:
        return None
    portfolio = _portfolio(market_conn, account)
    if portfolio is None:
        return None
    positions: list[dict] = []
    total = 0.0
    unvalued = 0
    if {"portfolio_id", "total_qty"} <= _columns(market_conn, "sim_positions"):
        for row in _rows(market_conn, "SELECT * FROM sim_positions WHERE portfolio_id=?",
                         (portfolio["id"],)):
            qty = _number(row.get("total_qty")) or 0.0
            if qty <= 0:
                continue
            price = _positive(row.get("current_price"))
            if price is None:
                price = _positive(row.get("avg_cost"))
            market_value = _number(row.get("market_value"))
            if market_value is None or market_value < 0:
                market_value = None if price is None else qty * price
            if market_value is None:
                unvalued += 1
            else:
                total += market_value
            positions.append({
                "symbol": str(row.get("symbol") or ""),
                "qty": int(qty),
                "available_qty": _available_qty(row),
                "price": price,
                "market_value": market_value,
            })
    if unvalued:
        # Match _nav exactly: an unvaluable holding makes the whole answer
        # unknown; never hand back a NAV that silently omits it.
        return None
    nav = portfolio["cash"] + total
    for position in positions:
        weight = None
        if nav > 0:
            weight = position["market_value"] / nav
        position["weight"] = weight
    return {"portfolio_id": portfolio["id"], "nav": nav, "cash": portfolio["cash"],
            "positions": positions, "unvalued": 0}


def _new_positions_today(conn: sqlite3.Connection, portfolio_id: int,
                         trade_date) -> int | None:
    """Distinct symbols opened on ``trade_date``; ``None`` when unknowable.

    ``None`` is not 0: the caller must fail closed, because "no readable
    schema" and "nothing opened today" are different facts and only the second
    one allows another new position.
    """
    if not trade_date:
        return None
    day = str(trade_date)
    trade_cols = _columns(conn, "sim_trades")
    if {"portfolio_id", "symbol", "direction", "executed_at"} <= trade_cols:
        row = conn.execute(
            "SELECT COUNT(DISTINCT symbol) FROM sim_trades"
            " WHERE portfolio_id=? AND UPPER(direction)='BUY'"
            " AND substr(executed_at, 1, 10)=substr(?, 1, 10)",
            (portfolio_id, day)).fetchone()
        return int(row[0] or 0)
    position_cols = _columns(conn, "sim_positions")
    for stamp in ("opened_at", "created_at"):
        if {"portfolio_id", "total_qty", stamp} <= position_cols:
            row = conn.execute(
                f"SELECT COUNT(*) FROM sim_positions WHERE portfolio_id=?"
                f" AND total_qty > 0 AND substr({stamp}, 1, 10)=substr(?, 1, 10)",
                (portfolio_id, day)).fetchone()
            return int(row[0] or 0)
    return None


def resolve_price(market_conn: sqlite3.Connection | None, symbol: str,
                  trade_date, *candidates) -> float | None:
    """First usable price: plan candidate, then daily close, then minute close.

    The DB lookups are point-in-time: only rows dated on or before
    ``trade_date`` count, so a later bar can never price today's order.
    Missing tables/columns are treated as "no price", not as an error.
    """
    if market_conn is None:
        return None
    for value in candidates:
        price = _positive(value)
        if price is not None:
            return price
    if not isinstance(symbol, str) or not symbol.strip():
        return None
    symbol = symbol.strip()
    day = str(trade_date or "")
    try:
        if {"code", "date", "close"} <= _columns(market_conn, "stock_daily"):
            row = market_conn.execute(
                "SELECT close FROM stock_daily WHERE code=? AND close IS NOT NULL"
                " AND close > 0 AND substr(date, 1, 10) <= substr(?, 1, 10)"
                " ORDER BY date DESC LIMIT 1", (symbol, day)).fetchone()
            price = _positive(row[0]) if row is not None else None
            if price is not None:
                return price
        if {"code", "timestamp", "close"} <= _columns(market_conn, "minute_bars"):
            row = market_conn.execute(
                "SELECT close FROM minute_bars WHERE code=? AND close IS NOT NULL"
                " AND close > 0 AND substr(timestamp, 1, 10) <= substr(?, 1, 10)"
                " ORDER BY timestamp DESC LIMIT 1", (symbol, day)).fetchone()
            price = _positive(row[0]) if row is not None else None
            if price is not None:
                return price
    except sqlite3.Error:
        return None
    return None


def size_order_with_reason(
    conn: sqlite3.Connection,
    market_conn: sqlite3.Connection | None,
    *,
    account: str,
    symbol: str,
    side: str,
    price,
    confidence=None,
    trade_date="",
    requested_qty: int | None = None,
) -> tuple[int, str]:
    """Return ``(quantity, reason)``; ``reason`` is "" on a positive size.

    ``requested_qty`` is the plan's own quantity, when present: it is a
    *ceiling* applied after the caps (BUY) or after ``available_qty`` (SELL).
    ``None`` means the plan carried no quantity and the caps fill it.

    ``conn`` is the control DB (unused here: sizing is a pure read of the
    market/portfolio DB). ``confidence`` is validated (0..1) but intentionally
    does not scale the result -- see the module docstring.
    """
    del conn  # interface symmetry with the gateway; nothing to read here
    if market_conn is None:
        return 0, "no_market_db"
    if not isinstance(symbol, str) or not symbol.strip():
        return 0, "no_symbol"
    symbol = symbol.strip()
    if side not in ("BUY", "SELL"):
        return 0, "bad_side"
    unit_price = _positive(price)
    if unit_price is None:
        return 0, "no_price"
    if confidence is not None:
        level = _number(confidence)
        if level is None or not 0.0 <= level <= 1.0:
            return 0, "bad_confidence"
    requested = None
    if requested_qty is not None:
        number = _number(requested_qty)
        if number is None or number <= 0:
            return 0, "bad_requested_qty"
        requested = int(number)

    portfolio = _portfolio(market_conn, account)
    if portfolio is None:
        return 0, "unknown_account"
    position = _position(market_conn, portfolio["id"], symbol)

    if side == "SELL":
        held = _number((position or {}).get("total_qty")) or 0.0
        if position is None or held <= 0:
            return 0, "no_position"
        available = _available_qty(position)
        if available <= 0:
            return 0, "no_available"
        if requested is None:
            # A sub-lot holding is sold as an odd-lot full exit; otherwise lots.
            quantity = available if available < LOT else (available // LOT) * LOT
        else:
            wanted = available if requested >= available else (requested // LOT) * LOT
            quantity = min(wanted, available)
        if quantity <= 0:
            return 0, "below_lot"
        return int(quantity), ""

    nav = _nav(market_conn, portfolio["id"], portfolio["cash"])
    if nav is None:
        return 0, "unknown_nav"
    if nav <= 0:
        return 0, "no_nav"
    held = int(_number((position or {}).get("total_qty")) or 0)
    if held <= 0:
        opened = _new_positions_today(market_conn, portfolio["id"], trade_date)
        if opened is None:
            return 0, "unknown_positions_schema"
        if opened >= MAX_NEW_POSITIONS_PER_DAY:
            return 0, "max_new_positions"
    room = MAX_SYMBOL_NAV_PCT * nav - held * unit_price
    candidate = _lots(room, unit_price)
    spendable = portfolio["cash"] - MIN_CASH_NAV_PCT * nav
    affordable = _lots(spendable, unit_price * (1.0 + FEE_BUFFER))
    capacity = min(candidate, affordable)
    if capacity <= 0:
        # Report the binding constraint: no spendable cash beats a full symbol.
        return 0, ("cash_floor" if affordable <= 0 else "symbol_cap")
    if requested is None:
        return int(capacity), ""
    requested_lots = (requested // LOT) * LOT
    if requested_lots <= 0:
        return 0, "below_lot"
    return int(min(requested_lots, capacity)), ""


def size_order(
    conn: sqlite3.Connection,
    market_conn: sqlite3.Connection | None,
    *,
    account: str,
    symbol: str,
    side: str,
    price,
    confidence=None,
    trade_date="",
    requested_qty: int | None = None,
) -> int:
    """The integer quantity contract; 0 means "do not submit" (see reasons)."""
    return size_order_with_reason(
        conn, market_conn, account=account, symbol=symbol, side=side,
        price=price, confidence=confidence, trade_date=trade_date,
        requested_qty=requested_qty)[0]
