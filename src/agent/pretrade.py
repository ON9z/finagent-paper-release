"""Deterministic exchange-rule gate in front of an org-initiated order.

The paper-trading daemon validates price limits, ST, halts and limit locks only
on its *pending-order* path; the org's own submit path (``execution_trader`` ->
``gateway_adapter.submit_signal``) had no such check. The org knows the order
price before it sizes the order (``sizer.resolve_price``), so the same rules can
be applied here without touching the broker.

``check(market_conn, symbol, side, price, trade_date) -> (ok, code, detail)``
reads the market DB only (``stock_daily`` + ``stocks``); an empty ``code`` means
the order passes. Every unreadable input fails **closed** -- a missing table or
column returns ``no_market_data`` rather than silently skipping the gate.

Rules, in the order they are applied:

1. no readable ``stock_daily``/``stocks`` -> ``no_market_data``;
2. ST, point-in-time: ``stocks.is_st=1`` or ``st_filter.is_st_by_name(name,
   as_of=trade_date, today=today)``. A BUY into an ST name ->
   ``st_buy_forbidden``; an UNKNOWN verdict (the wall-clock default was used
   and the trade date is historical, or there is no name column) ->
   ``st_unknown``; a missing row or an unreadable ``stocks`` query ->
   ``st_check_error``. A SELL releases risk and passes all three;
3. latest quote row on/before ``trade_date``: none -> ``no_quote``;
   ``volume`` 0/NULL -> ``suspended`` (both sides); row older than
   ``MAX_QUOTE_AGE_DAYS`` calendar days -> ``stale_quote``. With
   ``require_today_quote`` (live) the latest same-day ``minute_bars`` row
   (``bars_conn``) is always consulted -- it is required when the daily row is
   not dated ``trade_date`` (no bar -> ``no_today_quote``) and optional when it
   is; a zero/unknown bar volume -> ``suspended``;
4. ``price`` <= 0 -> ``no_price``; outside the limit band ->
   ``price_limit``. **Reference day:** a same-day row uses its own
   ``limit_up``/``limit_down`` when both are positive, else its ``pre_close``;
   with no bar for the trade date (the latest row is T-1) the basis is that
   row's **close** -- today's previous close -- because its ``pre_close`` is
   T-2's close and its limit columns describe T-1. The band is
   reference x (1 +/- board amplitude); ST only narrows the **main board** to
   5%: ChiNext/STAR (300/301/688/689) keep 20% and BSE (8xx/4xx/92x) keeps
   30% even when ST. A missing same-day ``pre_close`` -> ``no_pre_close``; an
   unusable T-1 close -> ``no_close``;
5. the **newest same-day price** -- the same-day minute bar when there is one,
   else today's daily close -- blocks a BUY at ``>= lock_up - 1e-6``
   (``limit_up_locked``) and a SELL at ``<= lock_down + 1e-6``
   (``limit_down_locked``). ``lock_up``/``lock_down`` are the row's own
   ``limit_up``/``limit_down`` when both are set (exchange prices), otherwise
   ``round(reference x (1 +/- amplitude), 2)`` -- the rounded exchange limit
   (10.23 at 10% -> 11.25, not 11.253). A pass whose lock could not be judged
   returns ``detail = "skipped:no_today_quote"`` instead of ``"ok"`` (a
   yesterday limit-up must not block today after a gap).
"""
from __future__ import annotations

import math
import sqlite3
from datetime import date, datetime

from src.agent.decision_ledger import utc_now
from src.agent.kill_switch import SOURCE_MAX_AGE_SECONDS
from src.utils.st_filter import is_st_by_name

# A quote older than this (calendar days, measured from the trade date) is not
# a price anyone can trade at.
MAX_QUOTE_AGE_DAYS = 10

# A same-day minute bar older than this is *today's stale price*, not a quote:
# the PIT watermark is market-wide, so a fresh bar for another symbol would
# otherwise let an hours-old price for this one pass the live gate.
DEFAULT_MAX_BAR_AGE_SECONDS = SOURCE_MAX_AGE_SECONDS["minute_bars"]

# A-share new listings trade without a price-limit band for their first five
# trading days (effective rule). ``date - list_date`` is counted in trading
# days, inclusive, so the listing day itself is day 1.
NEW_LISTING_NO_BAND_TRADING_DAYS = 5

# Main-board ST amplitude widened from 5% to 10% on this date (exchange rule).
ST_MAIN_BOARD_WIDENED_ON = date(2026, 7, 6)

# Tolerance at the band edges: a real limit price is rounded to 0.01, so an
# exact-equality test would reject valid orders; 0.1% absorbs the rounding
# without accepting a price outside the band.
_BAND_TOLERANCE = 0.001

_STOCK_DAILY_REQUIRED = ("code", "date", "volume")
_STOCKS_REQUIRED = ("code",)
_OPTIONAL_QUOTE_COLUMNS = ("close", "pre_close", "limit_up", "limit_down")

# A minute price within one epsilon of the band edge is "at the limit".
_LOCK_EPS = 1e-6

# Bar tables and the column spellings each one uses. Measured on
# <EXCLUDED_DATA_ROOT>\minute_bars.db: ``minute_bars(code, timestamp, open, high,
# low, close, volume, amount)`` with ``'2026-12-01 14:33:00'`` stamps, and
# ``minute_bars_5m(code, ts, ..., vol, amount)``.
_BAR_TABLES = ("minute_bars", "minute_bars_5m")
_BAR_CODE_COLUMNS = ("symbol", "code")
_BAR_TIME_COLUMNS = ("ts", "time", "timestamp")
_BAR_PRICE_COLUMNS = ("price", "close")
_BAR_VOLUME_COLUMNS = ("volume", "vol")


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    try:
        return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    except sqlite3.Error:
        return set()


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


def _finite(value) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _positive(value) -> float | None:
    number = _finite(value)
    return number if number is not None and number > 0 else None


def _as_bool(value) -> bool:
    """``stocks.is_st`` as stored (0/1, NULL, or a numeric string)."""
    number = _finite(value)
    return number is not None and number != 0


def _is_fund_or_bond_symbol(symbol: str) -> bool:
    """Exchange-traded funds / bonds (``5``/``1`` prefixes), not a stock board."""
    return symbol.startswith(("5", "1"))


# The live order universe: A-share stocks only. Funds/bonds keep their shadow
# band (``limit_pct``) but are never offered to the live LLM arm.
STOCK_BOARD_PREFIXES = ("0", "3", "6", "8")


def is_stock_board_symbol(symbol: str) -> bool:
    """True for A-share stock boards (``0``/``3``/``6``/``8`` prefixes)."""
    return symbol.startswith(STOCK_BOARD_PREFIXES)


def limit_pct(symbol: str, is_st: bool, trade_date=None,
              list_date=None) -> float:
    """Daily price-limit amplitude for ``symbol`` on its board.

    * exchange funds / bonds (``5``/``1`` prefixes) are not stock boards: they
      keep the generic 10% and never inherit the ST narrow band;
    * ChiNext/STAR keep 20% and BSE keeps 30%, even when ST;
    * the main board narrows to 5% for ST **only before 2026-07-06**; from
      that date the exchange ST rule is 10%. Without a readable trade date the
      narrower (pre-reform) band is used — a band that cannot be dated must not
      fail open;
    * ``list_date`` is accepted for call-site clarity but the new-listing
      exemption (no band for five trading days) is decided in ``check``, which
      owns the trading calendar.
    """
    if _is_fund_or_bond_symbol(symbol):
        return 0.10
    if symbol.startswith(("688", "689", "300", "301")):
        return 0.20
    if symbol.startswith(("8", "4", "92")):
        return 0.30
    if is_st:
        day = _as_date(trade_date)
        if day is not None and day >= ST_MAIN_BOARD_WIDENED_ON:
            return 0.10
        return 0.05
    return 0.10


def _st_status(conn: sqlite3.Connection, symbol: str, columns: set[str],
               trade_date, today=None) -> tuple[str, str]:
    """``("st" | "not_st" | "unknown" | "error", detail)`` for ``symbol``.

    Fail closed: a missing row, an unreadable query, or a point-in-time verdict
    the name prefix cannot answer is ``error``/``unknown`` -- never silently
    "not ST". ``stocks.is_st=1`` is still honoured (a stored 1 can only make
    the gate stricter); a 0 is not evidence of anything, so the name verdict
    decides. ``today`` is the clock that makes ``as_of`` judgeable (see
    ``check``).
    """
    try:
        if {"is_st", "name"} <= columns:
            # ⚠ `stocks.is_st` is the dead column (总账 #201): read only to
            # TIGHTEN -- a stored 1 means ST; a stored 0 proves nothing and the
            # name/PIT verdict decides. Registered in
            # tests/test_dead_is_st_column_readers_are_allowlisted.py.
            row = conn.execute(
                "SELECT is_st, name FROM stocks WHERE code=? LIMIT 1",
                (symbol,)).fetchone()
            is_st_value, name = (row[0], row[1]) if row is not None else (None, None)
        elif "is_st" in columns:
            row = conn.execute(
                "SELECT is_st FROM stocks WHERE code=? LIMIT 1",
                (symbol,)).fetchone()
            is_st_value, name = (row[0] if row is not None else None), None
        else:
            row = conn.execute(
                "SELECT name FROM stocks WHERE code=? LIMIT 1",
                (symbol,)).fetchone()
            is_st_value, name = None, (row[0] if row is not None else None)
    except sqlite3.Error as exc:
        return "error", f"stocks unreadable: {exc}"
    if row is None:
        return "error", f"no stocks row for {symbol}"
    if _as_bool(is_st_value):
        return "st", "is_st=1"
    if "name" not in columns:
        return "unknown", "stocks has no name column"
    # ``st_filter`` compares dates, so a string clock must be parsed here.
    clock = None if today is None else _as_date(today)
    if today is not None and clock is None:
        return "unknown", f"unreadable today={today!r}"
    verdict = is_st_by_name(name, as_of=trade_date, today=clock)
    if verdict is None:
        return "unknown", f"name={name!r} as_of={trade_date}"
    return ("st" if verdict else "not_st"), f"name={name!r}"


def _listing_status(conn: sqlite3.Connection, symbol: str,
                    columns: set[str]) -> tuple[object, object, str]:
    """``(list_date_raw, delist_date_raw, note)`` for ``symbol`` from ``stocks``.

    * ``list_date`` NULL/``''`` -> ``note = "list_date=null"`` and the ordinary
      band applies (an undated listing must not be treated as a new listing);
    * the fixture has neither column -> ``(None, None, "")``: no listing data
      was ever available, so nothing is claimed and nothing changes.

    Whether ``delist_date_raw`` means "delisted *for this trade*" is decided in
    ``check``: the column is current state, so a future delisting date must not
    block a trade that still happens before it.
    """
    wanted = [c for c in ("list_date", "delist_date") if c in columns]
    if not wanted:
        return None, None, ""
    selected = [c if c in columns else "NULL" for c in ("list_date", "delist_date")]
    try:
        row = conn.execute(
            "SELECT %s FROM stocks WHERE code=? LIMIT 1" % ", ".join(selected),
            (symbol,)).fetchone()
    except sqlite3.Error:
        return None, None, ""
    if row is None:
        return None, None, ""
    list_raw, delist_raw = row[0], row[1]
    note = ""
    if "list_date" in columns and (list_raw is None or str(list_raw).strip() == ""):
        note = "list_date=null"
    return list_raw, delist_raw, note


def _is_delisted(delist_raw, trade_date) -> bool:
    """The delisting date is on/before the trade date (point-in-time).

    A future delisting date (announced, not yet effective) is not delisted
    yet. An unreadable delist date cannot be compared and fails closed for a
    BUY; ``check`` still lets a SELL through so an exit is never trapped.
    """
    if delist_raw is None or str(delist_raw).strip() == "":
        return False
    delist_day = _as_date(delist_raw)
    trade_day = _as_date(trade_date)
    if delist_day is None or trade_day is None:
        return True
    return delist_day <= trade_day


def _as_clock(value) -> datetime | None:
    """``datetime``/``date``/ISO text -> a *local naive* ``datetime``.

    An aware value is converted to the machine's local zone, because bar
    stamps are the collector's local wall clock (naive). ``None``/unreadable
    returns ``None`` so the caller can fail closed.
    """
    if isinstance(value, datetime):
        clock = value
    elif isinstance(value, date):
        clock = datetime(value.year, value.month, value.day)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            clock = datetime.fromisoformat(text)
        except ValueError:
            return None
    else:
        return None
    if clock.tzinfo is not None:
        clock = clock.astimezone().replace(tzinfo=None)
    return clock


# A bar stamped in the future beyond this small skew is invalid. Mirrors
# ``pit_snapshot.is_fresh(future_skew_seconds=60)``: sub-minute clock skew is
# tolerated, a genuinely future price is not.
_BAR_FUTURE_SKEW_SECONDS = 60


def _bar_is_stale(bar_ts, now, max_age_seconds: int) -> bool:
    """True when the bar is more than ``max_age_seconds`` away from ``now``.

    Past side: strictly ``now - bar > max_age_seconds``. Future side: a stamp
    more than ``_BAR_FUTURE_SKEW_SECONDS`` ahead is invalid outright (a future
    price cannot be traded, and a wrong collector clock must not pass as
    fresh), even when the absolute difference is still inside the budget. An
    unreadable stamp or clock is stale (fail closed).
    """
    bar_clock = _as_clock(bar_ts)
    now_clock = _as_clock(now)
    if bar_clock is None or now_clock is None:
        return True
    age = (now_clock - bar_clock).total_seconds()
    if age < -int(_BAR_FUTURE_SKEW_SECONDS):
        return True
    return age > max_age_seconds


def _with_band_note(detail: str, note: str) -> str:
    return f"{detail};{note}" if note else detail


def _latest_quote(conn: sqlite3.Connection, symbol: str, trade_date: str,
                  columns: set[str]) -> dict | None:
    """The latest ``stock_daily`` row with ``date <= trade_date``.

    Missing optional columns are selected as ``NULL`` so the result shape does
    not depend on the fixture's schema; ``volume`` is required and real.
    """
    selected = ["date"]
    for column in _OPTIONAL_QUOTE_COLUMNS:
        selected.append(column if column in columns else f"NULL AS {column}")
    selected.append("volume")
    try:
        row = conn.execute(
            "SELECT %s FROM stock_daily"
            " WHERE code=? AND substr(date, 1, 10) <= substr(?, 1, 10)"
            " ORDER BY date DESC LIMIT 1" % ", ".join(selected),
            (symbol, trade_date)).fetchone()
    except sqlite3.Error:
        return None
    if row is None:
        return None
    names = ["date"] + list(_OPTIONAL_QUOTE_COLUMNS) + ["volume"]
    return dict(zip(names, row))


def _bar_table_row(bars_conn: sqlite3.Connection, table: str, symbol: str,
                   day: str) -> dict | None:
    """The latest row of one bar table dated ``day``, or ``None``.

    Columns are detected per table (``minute_bars`` uses ``timestamp``/
    ``volume``; ``minute_bars_5m`` uses ``ts``/``vol``). A missing table or
    column set is ``None``, never a crash.
    """
    columns = _columns(bars_conn, table)
    code_col = next((c for c in _BAR_CODE_COLUMNS if c in columns), None)
    time_col = next((c for c in _BAR_TIME_COLUMNS if c in columns), None)
    price_col = next((c for c in _BAR_PRICE_COLUMNS if c in columns), None)
    if code_col is None or time_col is None or price_col is None:
        return None
    volume_col = next((c for c in _BAR_VOLUME_COLUMNS if c in columns), None)
    selected = [time_col, price_col, volume_col or "NULL"]
    try:
        row = bars_conn.execute(
            "SELECT %s FROM %s WHERE %s=? AND substr(%s, 1, 10)=?"
            " ORDER BY %s DESC LIMIT 1"
            % (", ".join(selected), table, code_col, time_col, time_col),
            (symbol, day)).fetchone()
    except sqlite3.Error:
        return None
    if row is None:
        return None
    return {"ts": row[0], "price": row[1],
            "volume": row[2] if volume_col is not None else None}


def _newest_same_day_bar(bars_conn: sqlite3.Connection | None, symbol: str,
                         trade_date) -> dict | None:
    """The latest same-day bar across ``minute_bars`` and ``minute_bars_5m``.

    The trade date is derived from the timestamp text itself (there is no date
    column: stamps are ``'YYYY-MM-DD HH:MM:SS'``). The newest stamp of the two
    tables wins; if neither has one, the caller denies ``no_today_quote``.
    """
    if bars_conn is None:
        return None
    day = str(trade_date or "")[:10]
    best = None
    for table in _BAR_TABLES:
        bar = _bar_table_row(bars_conn, table, symbol, day)
        if bar is not None and (best is None
                                or str(bar["ts"]) > str(best["ts"])):
            best = bar
    return best


def _latest_same_day_bar(bars_conn: sqlite3.Connection | None, symbol: str,
                         trade_date, *,
                         max_age_seconds: int = DEFAULT_MAX_BAR_AGE_SECONDS,
                         now=None) -> dict | None:
    """The newest same-day bar, or ``None`` when there is none **or it is stale**.

    ``now`` makes the age *per symbol*: the newest bar for **this** symbol is
    compared with the caller's clock, so a fresh bar for another symbol cannot
    make this one look current. Without ``now`` there is no clock to compare,
    so no age is claimed (the caller is responsible for passing one on the
    live path). ``check`` reads the raw bar as well so it can say
    ``stale_today_quote`` rather than ``no_today_quote``.
    """
    bar = _newest_same_day_bar(bars_conn, symbol, trade_date)
    if bar is None or now is None:
        return bar
    if _bar_is_stale(bar["ts"], now, int(max_age_seconds)):
        return None
    return bar


def _effective_now(now=None, now_fn=None) -> object:
    """The age clock for one evaluation: explicit ``now``, else the callable.

    A callable is invoked **at evaluation time** (never a value captured when
    a run started), falling back to the wall clock (``decision_ledger.utc_now``)
    so the live age rule can never silently switch off.
    """
    if now is not None:
        return now
    if now_fn is not None:
        return now_fn()
    return utc_now()


def live_price(bars_conn: sqlite3.Connection | None, symbol: str,
               trade_date, *, now=None, now_fn=None,
               max_age_seconds: int = DEFAULT_MAX_BAR_AGE_SECONDS) -> float | None:
    """The latest same-day bar's close, or ``None``.

    A live order fills at *today's* price; the band reference stays the T-1
    close (``check`` applies it). ``None`` means "no usable today quote" --
    no bar, or a bar more than ``max_age_seconds`` from the evaluation clock
    (past or future). ``now_fn`` is called per evaluation; with neither it nor
    ``now`` the wall clock is used, so the rule never fails open. The caller
    must let ``check`` deny ``stale_today_quote``/``no_today_quote`` rather
    than fill at a non-today price.
    """
    bar = _latest_same_day_bar(
        bars_conn, symbol, trade_date, max_age_seconds=max_age_seconds,
        now=_effective_now(now, now_fn))
    if bar is None:
        return None
    return _positive(bar["price"])


def _calendar_or_none(calendar=None):
    if calendar is not None:
        return calendar
    try:
        from src.utils.calendar import get_calendar
        return get_calendar()
    except Exception:
        return None


def _new_listing_status(list_date, trade_date, calendar=None) -> str:
    """``"new_listing" | "restricted" | "calendar_range_truncated"``.

    ``new_listing`` means ``list_date`` is at most five *trading* days before
    ``trade_date`` (inclusive; the listing day is day 1), from
    ``TradingCalendar`` rather than calendar-day arithmetic. If the calendar's
    loaded range does not cover ``[list_date, trade_date]``, the count is
    truncated: a small count would be an artifact of missing days, so the
    answer is ``calendar_range_truncated`` and the ordinary band applies (fail
    closed; the caller also notes it). Unreadable inputs / no calendar ->
    ``restricted``.
    """
    start = _as_date(list_date)
    end = _as_date(trade_date)
    if start is None or end is None or end < start:
        return "restricted"
    cal = _calendar_or_none(calendar)
    if cal is None:
        return "restricted"
    loaded = getattr(cal, "_trading_dates", None)
    try:
        loaded = sorted(loaded) if loaded else []
    except (TypeError, ValueError):
        loaded = []
    if loaded and (start < loaded[0] or end > loaded[-1]):
        return "calendar_range_truncated"
    try:
        count = int(cal.trading_days_count(start, end))
    except Exception:
        return "restricted"
    return "new_listing" if 0 < count <= NEW_LISTING_NO_BAND_TRADING_DAYS \
        else "restricted"


def check(market_conn: sqlite3.Connection | None, symbol, side, price,
          trade_date, *, today=None,
          require_today_quote: bool = False,
          bars_conn: sqlite3.Connection | None = None,
          now=None, now_fn=None,
          max_age_seconds: int = DEFAULT_MAX_BAR_AGE_SECONDS,
          calendar=None) -> tuple[bool, str, str]:
    """``(ok, code, detail)``; ``code == ""`` means the order passes.

    ``require_today_quote`` is the live-only gate: a same-day ``minute_bars``
    row (from ``bars_conn``) is today's quote when there is no ``stock_daily``
    row for the trade date; it can suspend the name and lock the side, but it
    never sets the band. The bar is fetched **even when a same-day daily row
    exists** (the post-close window): that row's limit columns are NULL on
    every production row, so the lock needs the bar price -- or the daily close
    when there is no bar. Without a same-day daily row and without a bar, both
    sides are refused with ``no_today_quote``. Shadow leaves the gate off.

    ``today`` is the clock the ST verdict is taken against (default: the wall
    clock). With the default, any historical ``trade_date`` has no ST source
    and a BUY is refused (``st_unknown``). ``execution_trader`` passes the
    trade date itself, so the stored name is treated as current *for that
    trade date*: a bounded lookahead for historical replays, chosen over
    denying every historical BUY. Supplying it also makes the verdict a
    function of the inputs alone -- tests pin it instead of the machine clock.
    It accepts a ``date``, a ``datetime`` or an ISO string; an unparseable
    value is refused as ``st_unknown`` for a BUY, never a wall-clock fallback.

    ``now``/``now_fn``/``max_age_seconds`` make the same-day minute quote
    **per symbol** (see ``_latest_same_day_bar``): a bar older than
    ``max_age_seconds`` or stamped in the future is refused as
    ``stale_today_quote`` instead of being treated as today's price. The clock
    is evaluated at this call (``now``, else ``now_fn()``, else the wall
    clock) -- under ``require_today_quote`` it is never skipped.
    ``calendar`` is the ``TradingCalendar`` used to count a new listing's first
    five trading days; without one the ordinary band applies (fail closed).

    ``stocks.delist_date`` on/before the trade date refuses a BUY
    (``delisted``); a SELL is still allowed so an existing position can be
    exited, with ``delisted_sell`` in the detail. ``stocks.list_date`` in its
    first five trading days skips only the **band and lock**
    (``skipped:new_listing``): the quote, suspension and price checks still
    apply.
    """
    if market_conn is None:
        return False, "no_market_data", "market_conn is None"

    # Normalise here as well as in ``_st_status``: ``st_filter`` compares
    # ``date`` objects, and a stray string used to reach it verbatim.
    if today is not None:
        today = _as_date(today) or today

    symbol = str(symbol or "").strip()
    daily_columns = _columns(market_conn, "stock_daily")
    stock_columns = _columns(market_conn, "stocks")
    if not set(_STOCK_DAILY_REQUIRED) <= daily_columns:
        missing = sorted(set(_STOCK_DAILY_REQUIRED) - daily_columns)
        return False, "no_market_data", f"stock_daily missing {missing}"
    if not set(_STOCKS_REQUIRED) <= stock_columns:
        return False, "no_market_data", "stocks missing ['code']"
    if not {"is_st", "name"} & stock_columns:
        # Without either column the ST rule cannot be answered; skipping it
        # would be a silent fail-open.
        return False, "no_market_data", "stocks missing ['is_st','name']"

    # 2. ST (point-in-time): a BUY into an ST or an ST-unknown name is
    # forbidden; a SELL only releases risk.
    st_status, st_detail = _st_status(market_conn, symbol, stock_columns,
                                      trade_date, today)
    if side == "BUY":
        if st_status == "st":
            return False, "st_buy_forbidden", f"symbol={symbol} {st_detail}"
        if st_status == "unknown":
            return False, "st_unknown", f"symbol={symbol} {st_detail}"
        if st_status == "error":
            return False, "st_check_error", f"symbol={symbol} {st_detail}"
    # Narrower band whenever the status is not a confident "not ST" -- an
    # unreadable lookup must not silently fall back to the 10% main-board band.
    is_st = st_status in ("st", "unknown", "error")

    # 2b. Listing status. A *currently* delisted name refuses a BUY; a SELL is
    # still let through (detail notes ``delisted_sell``) so a held position can
    # be exited. A stock in its first five trading days trades without a band,
    # but only the band/lock are skipped: the ordinary quote, suspension and
    # price checks below still apply. A listing date that is missing/unreadable
    # is *not* a new listing: the ordinary band applies and the detail says so.
    list_date_raw, delist_raw, listing_note = _listing_status(
        market_conn, symbol, stock_columns)
    delisted = _is_delisted(delist_raw, trade_date)
    if delisted:
        if side == "BUY":
            return False, "delisted", (
                _with_band_note(f"symbol={symbol} delisted", listing_note))
        listing_note = _with_band_note(listing_note, "delisted_sell")
    new_listing_status = "restricted"
    if not _is_fund_or_bond_symbol(symbol):
        new_listing_status = _new_listing_status(
            list_date_raw, trade_date, calendar)
        if new_listing_status == "calendar_range_truncated":
            listing_note = _with_band_note(
                listing_note, "calendar_range_truncated")
    new_listing = new_listing_status == "new_listing"

    # 3. Freshness / halt.
    quote = _latest_quote(market_conn, symbol, str(trade_date or ""),
                          daily_columns)
    if quote is None:
        return False, "no_quote", _with_band_note(
            f"no stock_daily row on/before {trade_date}", listing_note)
    quote_date = _as_date(quote["date"])
    if quote_date is None:
        return False, "no_quote", _with_band_note(
            f"unreadable date={quote['date']!r}", listing_note)
    volume = _finite(quote["volume"])
    if volume is None or volume <= 0:
        return False, "suspended", _with_band_note(
            f"volume={quote['volume']!r} on {quote['date']}", listing_note)
    trade_day = _as_date(trade_date)
    if trade_day is not None and (trade_day - quote_date).days > MAX_QUOTE_AGE_DAYS:
        return False, "stale_quote", _with_band_note(
            f"quote={quote_date} age={(trade_day - quote_date).days}d",
            listing_note)
    same_day = trade_day is not None and quote_date == trade_day

    # 3b. A live order must not fill on yesterday's quote: intraday the latest
    # daily row is T-1 (today's row lands only at post-market). A same-day
    # minute bar is today's quote; with neither, deny. The bar is fetched even
    # when a same-day daily row exists: the row's limit columns are NULL on
    # every production row, so the post-close lock needs the bar price (or the
    # daily close) against a computed, rounded edge below.
    today_bar = None
    bar_price = None
    if require_today_quote:
        clock_now = _effective_now(now, now_fn)
        today_bar = _newest_same_day_bar(bars_conn, symbol, trade_date)
        if today_bar is not None and \
                _bar_is_stale(today_bar["ts"], clock_now, int(max_age_seconds)):
            # Per-symbol age: the market-wide PIT watermark may be fresh (some
            # other symbol just printed) while this symbol's last price is
            # hours old. That is a stale price, not a quote. The clock is never
            # optional here: no ``now``/``now_fn`` means the wall clock.
            return False, "stale_today_quote", _with_band_note(
                f"minute bar {today_bar['ts']!r} older than "
                f"{int(max_age_seconds)}s at {clock_now!r}", listing_note)
        if today_bar is not None:
            bar_price = _positive(today_bar["price"])
            if bar_price is None:
                return False, "no_today_quote", _with_band_note(
                    f"unreadable minute price at {today_bar['ts']!r}",
                    listing_note)
            bar_volume = _finite(today_bar["volume"])
            if bar_volume is None or bar_volume <= 0:
                return False, "suspended", _with_band_note(
                    f"minute volume={today_bar['volume']!r} at {today_bar['ts']}",
                    listing_note)
        elif not same_day:
            return False, "no_today_quote", _with_band_note(
                f"quote={quote_date} is not the trade date {trade_date}"
                " and no minute bar for it", listing_note)

    # 4. Price band. The reference is the *previous close* for the trade date:
    # with no bar for today the latest row is T-1, whose own ``pre_close`` is
    # T-2's close and whose limit columns describe T-1 -- so that row's close
    # (today's pre-close) is the basis. On a same-day bar, use its own limit
    # columns, else its ``pre_close``.
    price_value = _positive(price)
    if price_value is None:
        return False, "no_price", _with_band_note(f"price={price!r}",
                                                 listing_note)
    if new_listing:
        # The first five trading days have no band and no lock, but the quote,
        # suspension and price checks above are still required.
        return True, "", _with_band_note("skipped:new_listing", listing_note)
    pct = limit_pct(symbol, is_st, trade_date, list_date_raw)
    computed_band = True
    if same_day:
        up = _positive(quote["limit_up"])
        down = _positive(quote["limit_down"])
        computed_band = up is None or down is None
        if computed_band:
            reference = _positive(quote["pre_close"])
            if reference is None:
                return False, "no_pre_close", _with_band_note(
                    f"symbol={symbol} date={quote['date']}", listing_note)
            up, down = reference * (1.0 + pct), reference * (1.0 - pct)
    else:
        reference = _positive(quote["close"])
        if reference is None:
            return False, "no_close", _with_band_note(
                f"symbol={symbol} date={quote['date']} "
                "(T-1 close is the band basis)", listing_note)
        up, down = reference * (1.0 + pct), reference * (1.0 - pct)
    if price_value > up * (1.0 + _BAND_TOLERANCE) or \
            price_value < down * (1.0 - _BAND_TOLERANCE):
        return False, "price_limit", _with_band_note(
            f"price={price_value} band=[{down},{up}]", listing_note)

    # 4b. Limit lock against the newest same-day price: the bar when there is
    # one, otherwise today's daily close. The exchange limit is the *rounded*
    # price (round(ref*(1+pct), 2): a 10.23 reference at 10% is 11.25, not
    # 11.253) whenever the row's own limit columns are NULL; stored columns
    # are already exchange prices.
    if same_day and not computed_band:
        lock_up, lock_down = up, down
    else:
        lock_up, lock_down = round(up, 2), round(down, 2)
    lock_skipped = not same_day and today_bar is None
    if today_bar is not None:
        lock_price, source, edge = bar_price, "minute price", "band"
    elif same_day:
        lock_price, source, edge = _finite(quote["close"]), "close", "limit"
    else:
        lock_price = None
    if lock_price is not None:
        if side == "BUY" and lock_price >= lock_up - _LOCK_EPS:
            return False, "limit_up_locked", _with_band_note(
                f"{source}={lock_price} {edge}_up={lock_up}", listing_note)
        if side == "SELL" and lock_price <= lock_down + _LOCK_EPS:
            return False, "limit_down_locked", _with_band_note(
                f"{source}={lock_price} {edge}_down={lock_down}", listing_note)

    return True, "", _with_band_note(
        "skipped:no_today_quote" if lock_skipped else "ok", listing_note)
