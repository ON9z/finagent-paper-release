"""End-of-day position maintenance for the ``agent_paper`` account.

The agent-owned account is written through ``PaperPortfolio(use_sqlite3=True)``
(exchange fills in ``src/simulation/portfolio.py``), which opens a position with
``available_qty=0`` and only updates ``total_qty``/``avg_cost``/``current_price``
on later buys.  Positions on this account are therefore *never* marked to
market unless something does it at close, and the deterministic exit scan
(``org_handlers.exit_candidate``) can never fire:

* ``available_qty`` stays 0 after the first buy (T+1 settlement in
  ``web_server`` only covers ``main_paper`` / ``portfolio_2``),
* ``peak_price`` and ``holding_days`` are never maintained for this account,
* ``market_value`` keeps the fill-time value, so NAV / daily return / drawdown
  read ~0 and the risk officer's daily-loss deny is vacuous.

``maintain`` fixes only that missing close-of-day step.  It runs once per
trading day at settlement (it is idempotent, so a retry is harmless) and does
not change any NAV semantics of its own -- ``write_snapshot`` still computes
NAV from ``cash + SUM(market_value)``.

Contract
--------
* Every ``sim_positions`` row of ``account`` with ``total_qty > 0`` is valued
  at the latest positive close on/before ``trade_date``.  Per row the close is
  taken from ``stock_daily`` first; only when that table has no usable row for
  the symbol does the row fall back to ``stock_daily_qfq`` (``price_source``
  ``qfq``).  A single row is never assembled from two tables, so MTM may mix
  sources *across symbols* but never *within one symbol's row*.
* A row with no usable close in either table is **left untouched** (not
  zeroed) and counted ``unvalued``.
* ``available_qty`` = ``total_qty`` minus the quantity bought **on
  ``trade_date`` itself** (T+1): yesterday's shares are sellable, today's are
  not.  When ``sim_trades`` is unreadable the stored ``available_qty`` is kept
  unchanged and ``available_unavailable: trades_unreadable`` is reported --
  never an unlock on absent evidence.
* ``market_value``/``current_price``/``unrealized_pnl`` are mark-to-market;
  ``unrealized_pnl`` is skipped (left as-is) when ``avg_cost`` is not positive
  because the cost basis is unknown.
* ``peak_price = max(existing peak, day's high)`` -- the daily ``high`` when
  the column exists (else the close; never below the close), so an intraday
  spike arms the trailing stop even if the close gave it back.  Peak only rises.
* ``holding_days`` is the **current holding period**, not the first ever buy:
  walk the symbol's ``sim_trades`` in time order, track cumulative quantity,
  reset at every wipe-out (cumulative <= 0), and use the last 0 -> positive
  crossing as the entry.  ``holding_days`` = trading days strictly after the
  entry date through ``trade_date`` (bought and settled the same day = 0).
  The calendar must cover ``trade_date`` and be a real calendar: a truncated
  calendar or a weekday fallback keeps the stored value and reports
  ``holding_days_unavailable: <reason>`` instead of silently computing a
  shortened span (which would freeze the time stop).
* Everything is validated before a single row is written: an unknown schema,
  a missing account or a write error returns ``{"error": ...}`` and leaves the
  table byte-identical (fail closed, no partial writes).  All writes are one
  ``SAVEPOINT``.

Returned counts: ``updated``, ``unvalued``, ``account``, ``trade_date``,
``price_sources`` (``{"stock_daily": n, "qfq": n}``), ``price_source``
(``stock_daily`` / ``qfq`` / ``mixed`` / ``none``), plus
``holding_days_unavailable`` and/or ``available_unavailable`` with the reason
when that field could not be maintained.
"""
from __future__ import annotations

import math
import sqlite3
from datetime import date, datetime

# Columns this module writes.  A table without all of them is an unknown schema
# (production carries ``peak_price`` via ``add_peak_price.py``); failing closed
# is safer than maintaining half the fields and leaving the rest stale.
_REQUIRED_POSITION_COLUMNS = frozenset({
    "portfolio_id", "symbol", "total_qty", "available_qty", "avg_cost",
    "current_price", "market_value", "unrealized_pnl", "holding_days",
    "peak_price",
})
_REQUIRED_PORTFOLIO_COLUMNS = frozenset({"id", "name"})
_REQUIRED_TRADE_COLUMNS = frozenset(
    {"portfolio_id", "symbol", "direction", "executed_at", "quantity"})

# Preference order, row by row: raw daily closes first, adjusted second.
# Exactly one table prices one row (never mixed within a row).
_PRICE_TABLES = ("stock_daily", "stock_daily_qfq")
_PRICE_COLUMNS = frozenset({"code", "date", "close"})
_PRICE_SOURCE = {"stock_daily": "stock_daily", "stock_daily_qfq": "qfq"}

_SAVEPOINT = "position_maintenance"


def _finite(value) -> float | None:
    """A finite float or ``None`` (``bool`` is not a number here)."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _as_date(value) -> date | None:
    """``date`` / ``datetime`` / ``'YYYY-MM-DD[...]'`` -> ``date``; else None."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        text = value.strip()[:10]
        if not text:
            return None
        try:
            return datetime.strptime(text, "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    """Column names of ``table``; empty when the table cannot be read."""
    try:
        return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    except sqlite3.Error:
        return set()


def _usable_price_tables(conn: sqlite3.Connection) -> list[tuple[str, bool]]:
    """``(table, has_high)`` for each price table with ``code/date/close``."""
    usable = []
    for table in _PRICE_TABLES:
        columns = _columns(conn, table)
        if _PRICE_COLUMNS <= columns:
            usable.append((table, "high" in columns))
    return usable


def _latest_bar(conn: sqlite3.Connection, table: str, symbol: str,
                trade_date: str, has_high: bool) -> tuple[float, float] | None:
    """Latest positive close on/before ``trade_date`` plus its peak reference.

    Returns ``(close, peak_reference)`` where ``peak_reference`` is the day's
    ``high`` when readable (and never below the close), else the close.  A
    missing table, a missing row or a non-positive close is ``None``.
    """
    select = "close, high" if has_high else "close"
    try:
        row = conn.execute(
            f'SELECT {select} FROM "{table}" WHERE code=?'
            " AND close IS NOT NULL AND close > 0"
            " AND substr(date, 1, 10) <= substr(?, 1, 10)"
            " ORDER BY date DESC LIMIT 1",
            (symbol, trade_date)).fetchone()
    except sqlite3.Error:
        return None
    if row is None:
        return None
    close = _finite(row[0])
    if close is None or close <= 0:
        return None
    day_high = _finite(row[1]) if has_high and len(row) > 1 else None
    if day_high is None or day_high <= 0:
        day_high = close
    return close, max(close, day_high)


def _calendar_last_day(calendar) -> date | None:
    """The last date the loaded calendar knows, or ``None`` when unknowable.

    A calendar whose last loaded date is before ``trade_date`` would silently
    truncate ``trading_days_between``; the caller must not compute with it.
    ``TradingCalendar`` keeps its dates in ``_trading_dates``; any calendar
    exposing only ``trading_days_between`` is probed across the whole range.
    """
    days = getattr(calendar, "_trading_dates", None)
    if days:
        try:
            last = max(days)
        except (TypeError, ValueError):
            last = None
        if isinstance(last, datetime):
            return last.date()
        if isinstance(last, date):
            return last
    between = getattr(calendar, "trading_days_between", None)
    if not callable(between):
        return None
    try:
        loaded = between(date.min, date.max)
    except Exception:
        return None
    if not loaded:
        return None
    last = loaded[-1]
    if isinstance(last, datetime):
        return last.date()
    return last if isinstance(last, date) else None


def _walk_trades(rows, trade_date: date) -> tuple[date | None, float, bool]:
    """Walk fills in time order: ``(entry_date, same_day_buy_qty, ok)``.

    ``entry_date`` is the start of the **current** holding period: the last
    0 -> positive crossing after a wipe-out.  Rows after ``trade_date`` are
    ignored (PIT).  Any unreadable BUY/SELL row makes ``ok`` false -- a partial
    walk could invent or drop a holding period, so the caller must fall back.
    """
    cumulative = 0.0
    entry: date | None = None
    same_day_buy = 0.0
    ok = True
    for direction, executed_at, quantity in rows:
        side = str(direction or "").strip().upper()
        if side not in ("BUY", "SELL"):
            continue
        executed = _as_date(executed_at)
        amount = _finite(quantity)
        if executed is None or amount is None or amount < 0:
            ok = False
            continue
        if executed > trade_date:
            continue
        if side == "BUY":
            if executed == trade_date:
                same_day_buy += amount
            if cumulative <= 0:
                entry = executed
            cumulative += amount
        else:  # SELL
            cumulative -= amount
            if cumulative <= 0:
                entry = None
    return entry, same_day_buy, ok


def _overall_source(stock_daily: int, qfq: int) -> str:
    if stock_daily and qfq:
        return "mixed"
    if stock_daily:
        return "stock_daily"
    if qfq:
        return "qfq"
    return "none"


def maintain(market_conn: sqlite3.Connection, trade_date, *,
             account: str = "agent_paper", calendar=None) -> dict:
    """Mark ``account``'s positions to market and settle T+1 at close.

    See the module docstring for the full contract.  Returns the counts dict
    (``updated``/``unvalued``/``price_sources``/optional unavailability notes)
    on success and ``{"error": "<why>"}`` (with nothing written) on any
    unusable input.
    """
    if market_conn is None:
        return {"error": "market_conn is None"}
    day = _as_date(trade_date)
    if day is None:
        return {"error": f"invalid trade_date: {trade_date!r}"}
    iso_day = day.isoformat()

    portfolio_columns = _columns(market_conn, "sim_portfolios")
    if not portfolio_columns:
        return {"error": "sim_portfolios table missing"}
    if not _REQUIRED_PORTFOLIO_COLUMNS <= portfolio_columns:
        missing = sorted(_REQUIRED_PORTFOLIO_COLUMNS - portfolio_columns)
        return {"error": f"sim_portfolios missing columns: {missing}"}

    position_columns = _columns(market_conn, "sim_positions")
    if not position_columns:
        return {"error": "sim_positions table missing"}
    if not _REQUIRED_POSITION_COLUMNS <= position_columns:
        missing = sorted(_REQUIRED_POSITION_COLUMNS - position_columns)
        return {"error": f"sim_positions missing columns: {missing}"}

    price_tables = _usable_price_tables(market_conn)
    if not price_tables:
        return {"error": "no price table (stock_daily/stock_daily_qfq with"
                         " code/date/close)"}

    try:
        portfolio = market_conn.execute(
            "SELECT id FROM sim_portfolios WHERE name=? ORDER BY id LIMIT 1",
            (account,)).fetchone()
    except sqlite3.Error as exc:
        return {"error": f"sim_portfolios unreadable: {exc}"}
    if portfolio is None:
        return {"error": f"portfolio not found: {account}"}
    portfolio_id = int(portfolio[0])

    try:
        rows = market_conn.execute(
            "SELECT symbol, total_qty, available_qty, avg_cost, current_price,"
            " market_value, unrealized_pnl, holding_days, peak_price"
            " FROM sim_positions WHERE portfolio_id=? AND total_qty > 0"
            " ORDER BY symbol", (portfolio_id,)).fetchall()
    except sqlite3.Error as exc:
        return {"error": f"sim_positions unreadable: {exc}"}

    trades_readable = _REQUIRED_TRADE_COLUMNS <= _columns(
        market_conn, "sim_trades")

    if calendar is None:
        try:
            from src.utils.calendar import get_calendar
            calendar = get_calendar()
        except Exception:
            calendar = None

    # A fallback or truncated calendar must never be used to compute holding
    # days: the span would silently stop growing and freeze the time stop.
    holding_reason: str | None = None
    if calendar is None:
        holding_reason = "calendar_unavailable"
    elif getattr(calendar, "is_fallback", False):
        holding_reason = "calendar_fallback"
    else:
        last_day = _calendar_last_day(calendar)
        if last_day is None:
            holding_reason = "calendar_unavailable"
        elif day > last_day:
            holding_reason = "calendar_truncated"
    if not trades_readable:
        holding_reason = holding_reason or "trades_unreadable"

    available_reason: str | None = "trades_unreadable" if not trades_readable else None
    sources = {"stock_daily": 0, "qfq": 0}

    updates: list[tuple] = []
    unvalued = 0
    for row in rows:
        symbol = str(row[0] or "").strip()
        total_qty = _finite(row[1])
        if not symbol or total_qty is None or total_qty <= 0:
            # The WHERE clause already requires total_qty > 0; an empty symbol
            # or a non-numeric quantity cannot be priced, so leave it alone.
            unvalued += 1
            continue

        # One row, one table.  stock_daily wins; qfq is the fallback only when
        # stock_daily has no usable row for this symbol.
        bar = None
        source = None
        for table, has_high in price_tables:
            bar = _latest_bar(market_conn, table, symbol, iso_day, has_high)
            if bar is not None:
                source = _PRICE_SOURCE[table]
                break
        if bar is None:
            unvalued += 1
            continue
        close, peak_reference = bar
        sources[source] += 1

        entry: date | None = None
        same_day_buy = 0.0
        walk_ok = False
        if trades_readable:
            try:
                trade_rows = market_conn.execute(
                    "SELECT direction, executed_at, quantity FROM sim_trades"
                    " WHERE portfolio_id=? AND symbol=?"
                    " ORDER BY substr(executed_at, 1, 10), executed_at, id",
                    (portfolio_id, symbol)).fetchall()
                entry, same_day_buy, walk_ok = _walk_trades(trade_rows, day)
            except sqlite3.Error:
                walk_ok = False

        # --- available_qty: T+1, same-day buys are not sellable ------------
        if trades_readable and walk_ok:
            available = max(0.0, total_qty - same_day_buy)
        else:
            available = row[2]          # keep the stored value, never unlock
            if available_reason is None:
                available_reason = "trades_unreadable"

        # --- holding_days: current holding period only ---------------------
        if not trades_readable or not walk_ok:
            holding_days = row[7]
            if holding_reason is None:
                holding_reason = "trades_unreadable"
        elif holding_reason is not None:
            holding_days = row[7]       # truncated/fallback: never compute
        elif entry is None:
            holding_days = row[7]       # no open period in the ledger
        else:
            try:
                span = calendar.trading_days_between(entry, day)
                holding_days = sum(
                    1 for value in span
                    if isinstance(value, date) and value > entry)
            except Exception:
                holding_days = row[7]
                if holding_reason is None:
                    holding_reason = "calendar_error"

        avg_cost = _finite(row[3])
        if avg_cost is not None and avg_cost > 0:
            unrealized = round((close - avg_cost) * total_qty, 2)
        else:
            # Unknown cost basis: do not invent a P&L, keep the stored value.
            unrealized = row[6]

        existing_peak = _finite(row[8])
        peak_price = max(existing_peak if existing_peak is not None else 0.0,
                         peak_reference)

        updates.append((
            float(available),               # available_qty
            close,                          # current_price
            round(total_qty * close, 2),    # market_value
            unrealized,                     # unrealized_pnl
            peak_price,                     # peak_price
            holding_days,                   # holding_days
            portfolio_id,
            symbol,
        ))

    try:
        market_conn.execute(f"SAVEPOINT {_SAVEPOINT}")
        for values in updates:
            market_conn.execute(
                "UPDATE sim_positions SET available_qty=?, current_price=?,"
                " market_value=?, unrealized_pnl=?, peak_price=?,"
                " holding_days=? WHERE portfolio_id=? AND symbol=?",
                values)
        market_conn.execute(f"RELEASE SAVEPOINT {_SAVEPOINT}")
    except sqlite3.Error as exc:
        try:
            market_conn.execute(f"ROLLBACK TO SAVEPOINT {_SAVEPOINT}")
            market_conn.execute(f"RELEASE SAVEPOINT {_SAVEPOINT}")
        except sqlite3.Error:
            pass
        return {"error": f"sim_positions write failed: {exc}"}

    result = {
        "updated": len(updates),
        "unvalued": unvalued,
        "account": account,
        "trade_date": iso_day,
        "price_sources": dict(sources),
        "price_source": _overall_source(sources["stock_daily"], sources["qfq"]),
    }
    if holding_reason is not None:
        result["holding_days_unavailable"] = holding_reason
    if available_reason is not None:
        result["available_unavailable"] = available_reason
    return result
