"""P2 pretrade gate + P3 real data health.

Two coupled changes live here because they share one fixture family:

* ``src.agent.pretrade.check`` -- price band, ST, halt, staleness and limit
  locks, applied inside ``execution_trader`` after the price is resolved and
  before sizing. A rejection must place no order and never call
  ``gateway_adapter.submit_signal``.
* ``Wave1Handlers.data_steward`` -- a real ``DataHealthReport`` instead of the
  constant ``{"ok": True}``, so the risk officer's ``data_health`` gate can
  actually deny.

Every reject case has a pass case in the same fixture (band inside/outside,
ST buy/sell, locked/open) and the wiring test pairs its zero-call assertion
with a positive control that does reach the gateway. All DBs are temporary;
no production DB, network or LLM is touched.
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from src.agent import (agent_registry as reg, artifacts, blackboard,
                       decision_ledger as dl, gateway_adapter, org_handlers,
                       pit_snapshot as ps, pretrade, proposal_builder as pb,
                       risk_state, sizer)

DATE = "2026-12-01"
NOW = "2026-12-01T00:00:00+00:00"
DID = "dec-p2p3"

# A tz-aware local clock for the live quote-age rule. Aware so the gateway's
# PIT freshness check (which requires a timezone) accepts it; the local wall
# time is 14:45, the default stamp for the live fixtures.
LIVE_CLOCK = datetime(2026, 12, 1, 14, 45).astimezone()


def _at(hour, minute):
    return datetime(2026, 12, 1, hour, minute).astimezone()


# ---------------------------------------------------------------- market ----

_QUOTE_DDL = """
CREATE TABLE stock_daily(code TEXT, date TEXT, open REAL, high REAL, low REAL,
  close REAL, pre_close REAL, volume INTEGER, amount REAL, limit_up REAL,
  limit_down REAL);
"""

_STOCK_DDL = """
CREATE TABLE stocks(code TEXT PRIMARY KEY, name TEXT, market TEXT, is_st INTEGER);
"""


def _row(code="600000", date=DATE, close=10.0, pre_close=10.0,
         volume=1000, limit_up=None, limit_down=None):
    return {"code": code, "date": date, "close": close,
            "pre_close": pre_close, "volume": volume,
            "limit_up": limit_up, "limit_down": limit_down}


def _market(tmp_path, quotes=(), stocks=(), *, with_daily=True,
            with_stocks=True, name="m.db"):
    conn = sqlite3.connect(tmp_path / name)
    conn.row_factory = sqlite3.Row
    if with_daily:
        conn.executescript(_QUOTE_DDL)
    if with_stocks:
        conn.executescript(_STOCK_DDL)
    for quote in quotes:
        conn.execute(
            "INSERT INTO stock_daily(code,date,close,pre_close,volume,"
            "limit_up,limit_down) VALUES(:code,:date,:close,:pre_close,"
            ":volume,:limit_up,:limit_down)", quote)
    for stock in stocks:
        conn.execute("INSERT INTO stocks VALUES(:code,:name,:market,:is_st)",
                     stock)
    conn.commit()
    return conn


def _check(conn, symbol, side, price, trade_date=DATE, **kwargs):
    """``pretrade.check`` with the clock pinned -- never the machine clock.

    ``today`` defaults to the suite's trade date, so a 2026-12-02 machine
    clock changes nothing; pass ``today=`` explicitly to simulate a later one.
    Live checks default ``now`` to the fixed local 14:45 clock (fresh for the
    fixture stamps); pass ``now=``/``now_fn=`` to exercise the age rule.
    """
    kwargs.setdefault("today", DATE)
    if "now" not in kwargs and "now_fn" not in kwargs:
        kwargs["now"] = LIVE_CLOCK
    return pretrade.check(conn, symbol, side, price, trade_date, **kwargs)


def _stock(code="600000", name="PFYH", is_st=0):
    return {"code": code, "name": name, "market": "SH", "is_st": is_st}


# --------------------------------------------------------------- the gate ---

def test_main_board_band_ten_percent(tmp_path):
    """10.9 is inside a 10% band off 10.0; 11.1 is outside."""
    conn = _market(tmp_path, quotes=[_row(close=10.0, pre_close=10.0)],
                   stocks=[_stock()])
    assert _check(conn, "600000", "BUY", 10.9, DATE) == (True, "", "ok")
    ok, code, detail = _check(conn, "600000", "BUY", 11.1, DATE)
    assert (ok, code) == (False, "price_limit")
    assert detail == "price=11.1 band=[9.0,11.0]"
    # Downside is symmetric: the floor itself passes, below it does not.
    assert _check(conn, "600000", "BUY", 9.0, DATE)[0] is True
    assert _check(conn, "600000", "BUY", 8.9, DATE)[1] == "price_limit"


def test_chinext_300_band_is_twenty_percent(tmp_path):
    conn = _market(tmp_path,
                   quotes=[_row(code="300001", pre_close=13.25, close=13.0)],
                   stocks=[_stock("300001")])
    assert _check(conn, "300001", "BUY", 15.9, DATE)[0] is True
    assert _check(conn, "300001", "BUY", 16.1, DATE)[1] == "price_limit"


@pytest.mark.parametrize("code,pct", [
    ("688001", 0.20),   # STAR
    ("301001", 0.20),   # ChiNext
    ("830001", 0.30),   # Beijing
    ("430001", 0.30),   # Beijing (4xx)
    ("920001", 0.30),   # Beijing (92x)
    ("000001", 0.10),   # Shenzhen main board
    ("510300", 0.10),   # SH ETF: a fund, not a stock board
    ("159915", 0.10),   # SZ ETF
    ("110001", 0.10),   # convertible bond
])
def test_board_amplitude_by_prefix(tmp_path, code, pct):
    assert pretrade.limit_pct(code, False) == pct
    if code.startswith(("5", "1")):
        # An ``is_st`` flag on a fund/bond code must not narrow it to 5%: the
        # ST band is a stock-board rule and these codes have no board.
        assert pretrade.limit_pct(code, True) == pct
        assert pretrade.limit_pct(code, True, DATE) == pct


PRE_REFORM = "2026-07-03"       # main-board ST is still 5% through 07-03
POST_REFORM = "2026-07-06"      # exchange ST rule widens the main board to 10%


def test_st_band_is_five_percent_on_the_main_board_before_2026_07_06(tmp_path):
    """ST narrowed the MAIN board to 5% before the 2026-07-06 exchange rule.

    The fixture is dated 2026-07-03 on purpose: from 07-06 the same name
    trades in a 10% band (``test_st_band_widens_to_ten_percent_on_2026_07_06``).
    """
    conn = _market(tmp_path,
                   quotes=[_row(code="600001", date="2026-07-02",
                                pre_close=10.0, close=10.0)],
                   stocks=[_stock("600001", is_st=1)])
    assert _check(conn, "600001", "SELL", 10.4, PRE_REFORM,
                  today=PRE_REFORM)[0] is True
    ok, code, detail = _check(conn, "600001", "SELL", 10.6, PRE_REFORM,
                              today=PRE_REFORM)
    assert (ok, code) == (False, "price_limit")
    assert detail == "price=10.6 band=[9.5,10.5]"
    assert pretrade.limit_pct("600001", True) == 0.05


def test_st_band_widens_to_ten_percent_on_2026_07_06(tmp_path):
    """Effective-dated rule, both directions of the boundary.

    * 07-03 (and 07-05) -> 5%: -9% is outside and refused;
    * 07-06 -> 10%: the same -9% price is inside and passes.

    The fixtures differ only in the trade date, so the crossing is the rule,
    not a different world.
    """
    assert pretrade.limit_pct("600001", True, "2026-07-03") == 0.05
    assert pretrade.limit_pct("600001", True, "2026-07-05") == 0.05
    assert pretrade.limit_pct("600001", True, "2026-07-06") == 0.10
    assert pretrade.limit_pct("600001", True, "2026-07-06", "2020-01-01") == 0.10

    pre = _market(tmp_path,
                  quotes=[_row(code="600001", date="2026-07-02",
                               pre_close=10.0, close=10.0)],
                  stocks=[_stock("600001", is_st=1)])
    ok, code, detail = _check(pre, "600001", "SELL", 9.1, PRE_REFORM,
                              today=PRE_REFORM)
    assert (ok, code) == (False, "price_limit")
    assert detail == "price=9.1 band=[9.5,10.5]"

    post = _market(tmp_path, name="post.db",
                   quotes=[_row(code="600001", date=POST_REFORM,
                                pre_close=10.0, close=10.0)],
                   stocks=[_stock("600001", is_st=1)])
    assert _check(post, "600001", "SELL", 9.1, POST_REFORM,
                  today=POST_REFORM) == (True, "", "ok")


def test_live_main_board_st_sell_at_minus_nine_passes_today(tmp_path):
    """On a current date the ST main board is 10%, so -9% is inside the band."""
    conn = _market(tmp_path,
                   quotes=[_row(code="600001", date=DATE, close=10.0,
                                pre_close=10.0)],
                   stocks=[_stock("600001", is_st=1)])
    assert _check(conn, "600001", "SELL", 9.1, DATE) == (True, "", "ok")
    assert _check(conn, "600001", "SELL", 9.0, DATE) == (True, "", "ok")
    assert _check(conn, "600001", "SELL", 8.99, DATE)[1] == "price_limit"


def test_st_keeps_twenty_percent_on_chinext_and_star(tmp_path):
    """GEM/STAR ST names still trade in a 20% band, not 5%."""
    conn = _market(tmp_path,
                   quotes=[_row(code="300001", pre_close=13.25, close=13.0)],
                   stocks=[_stock("300001", name="ST创业", is_st=1)])
    assert _check(conn, "300001", "SELL", 15.9, DATE)[0] is True
    assert _check(conn, "300001", "SELL", 16.1, DATE)[1] == "price_limit"
    assert pretrade.limit_pct("300001", True) == 0.20
    assert pretrade.limit_pct("688001", True) == 0.20


def test_st_keeps_thirty_percent_on_bse(tmp_path):
    conn = _market(tmp_path,
                   quotes=[_row(code="830001", pre_close=10.0, close=10.0)],
                   stocks=[_stock("830001", name="ST北交", is_st=1)])
    assert _check(conn, "830001", "SELL", 12.9, DATE)[0] is True
    assert _check(conn, "830001", "SELL", 13.1, DATE)[1] == "price_limit"
    assert pretrade.limit_pct("830001", True) == 0.30
    assert pretrade.limit_pct("430001", True) == 0.30
    assert pretrade.limit_pct("920001", True) == 0.30


_STOCK_LISTING_DDL = """
CREATE TABLE stocks(code TEXT PRIMARY KEY, name TEXT, market TEXT,
  is_st INTEGER, list_date TEXT, delist_date TEXT);
"""


def _listing_market(tmp_path, *, code="600009", name="NEWCO", is_st=0,
                    list_date=None, delist_date=None, close=10.0,
                    quote_date="2026-11-30", volume=1000, bars_conn=None):
    """Market DB whose ``stocks`` carries the listing columns.

    A T-1 quote at 10.0 makes the ordinary main-board band [9.0, 11.0], so an
    out-of-band price is unambiguous. ``quote_date=None`` writes no daily row;
    ``volume=0`` writes a suspended quote.
    """
    path = tmp_path / "listing.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(_QUOTE_DDL + _STOCK_LISTING_DDL)
    if quote_date is not None:
        conn.execute(
            "INSERT INTO stock_daily(code,date,close,pre_close,volume)"
            " VALUES(?,?,?,?,?)", (code, quote_date, close, close, volume))
    conn.execute(
        "INSERT INTO stocks VALUES(?,?,?,?,?,?)",
        (code, name, "SH", is_st, list_date, delist_date))
    conn.commit()
    return conn


def test_new_listing_has_no_band_for_its_first_five_trading_days(
        tmp_path, monkeypatch):
    """A day-3 listing: no band test and no lock judgement.

    2026-11-27 (Fri) -> 2026-12-01 (Tue) is 3 trading days (27, 30, 1), so a
    price far outside the 10% band still passes as ``skipped:new_listing`` --
    and a minute bar sitting on the old limit cannot lock it either.
    """
    calendar = _temp_calendar(tmp_path, monkeypatch)
    assert calendar.trading_days_count(date(2026, 11, 27),
                                       date(2026, 12, 1)) == 3
    conn = _listing_market(tmp_path, list_date="2026-11-27")
    bars = _bars_db(tmp_path, [("600009", "2026-12-01T14:45:00", 11.0, 1000)],
                    name="new-listing.db")
    assert _check(conn, "600009", "BUY", 12.0, DATE,
                  calendar=calendar) == (True, "", "skipped:new_listing")
    assert _check(conn, "600009", "BUY", 12.0, DATE, calendar=calendar,
                  require_today_quote=True, bars_conn=bars) == (
        True, "", "skipped:new_listing")


def test_new_listing_day_six_uses_the_ordinary_band(tmp_path, monkeypatch):
    """2026-11-24 -> 2026-12-01 is 6 trading days: the 10% band is back."""
    calendar = _temp_calendar(tmp_path, monkeypatch)
    assert calendar.trading_days_count(date(2026, 11, 24),
                                       date(2026, 12, 1)) == 6
    conn = _listing_market(tmp_path, list_date="2026-11-24")
    # No same-day row, so the lock is skipped rather than ``ok``; the band is
    # the ordinary 10% either way.
    assert _check(conn, "600009", "BUY", 10.9, DATE,
                  calendar=calendar) == (True, "", "skipped:no_today_quote")
    ok, code, detail = _check(conn, "600009", "BUY", 11.1, DATE,
                              calendar=calendar)
    assert (ok, code) == (False, "price_limit")
    assert detail == "price=11.1 band=[9.0,11.0]"


class _TruncatedCalendar:
    """Loaded range ends 2026-11-30; a count to 12-01 would be truncated."""

    _trading_dates = [date(2026, 11, 2), date(2026, 11, 30)]

    def trading_days_count(self, start, end):
        # Would look like a day-3 listing if the truncation were ignored.
        return 3


def test_new_listing_count_from_a_truncated_calendar_is_not_a_new_listing(
        tmp_path):
    """A count that misses loaded days must not grant the no-band exemption."""
    conn = _listing_market(tmp_path, list_date="2026-11-27")
    assert pretrade._new_listing_status(
        "2026-11-27", DATE, _TruncatedCalendar()) == "calendar_range_truncated"

    ok, code, detail = _check(conn, "600009", "BUY", 11.1, DATE,
                              calendar=_TruncatedCalendar())
    assert (ok, code) == (False, "price_limit")
    assert "calendar_range_truncated" in detail
    ok, code, detail = _check(conn, "600009", "BUY", 10.9, DATE,
                              calendar=_TruncatedCalendar())
    assert (ok, code) == (True, "")
    assert "calendar_range_truncated" in detail


def test_null_list_date_is_restricted_and_says_so(tmp_path):
    """NULL ``list_date`` is not a new listing: the band applies, detail says so."""
    conn = _listing_market(tmp_path, list_date=None)
    ok, code, detail = _check(conn, "600009", "BUY", 11.1, DATE)
    assert (ok, code) == (False, "price_limit")
    assert "list_date=null" in detail
    ok, code, detail = _check(conn, "600009", "BUY", 10.9, DATE)
    assert (ok, code) == (True, "")
    assert detail == "skipped:no_today_quote;list_date=null"


def test_new_listing_still_requires_a_usable_quote(tmp_path, monkeypatch):
    """Only the band/lock are exempt; quote and suspension checks still bind."""
    calendar = _temp_calendar(tmp_path, monkeypatch)
    no_quote = _listing_market(tmp_path, list_date="2026-11-27", quote_date=None)
    assert _check(no_quote, "600009", "BUY", 10.0, DATE,
                  calendar=calendar)[1] == "no_quote"
    suspended = _listing_market(tmp_path / "s", list_date="2026-11-27",
                                volume=0)
    ok, code, _ = _check(suspended, "600009", "BUY", 10.0, DATE,
                         calendar=calendar)
    assert (ok, code) == (False, "suspended")
    normal = _listing_market(tmp_path / "n", list_date="2026-11-27")
    assert _check(normal, "600009", "BUY", 10.0, DATE,
                  calendar=calendar) == (True, "", "skipped:new_listing")


def test_delisted_is_point_in_time_and_does_not_trap_exits(tmp_path):
    """A past delist date denies the BUY, allows the exit; a future one is live."""
    past = _listing_market(tmp_path, delist_date="2026-11-01")
    ok, code, detail = _check(past, "600009", "BUY", 10.0, DATE)
    assert (ok, code) == (False, "delisted")
    assert detail.startswith("symbol=600009 delisted")

    # The exit is allowed (the position is already held; denying it would trap
    # the investor in a dead name) and says why.
    ok, code, detail = _check(past, "600009", "SELL", 10.0, DATE)
    assert (ok, code) == (True, "")
    assert "delisted_sell" in detail

    # PIT: a delisting announced for later does not block today's trade.
    past.execute("UPDATE stocks SET delist_date='2026-12-15'")
    past.commit()
    assert _check(past, "600009", "BUY", 10.9, DATE)[0] is True
    # On the delisting date itself it is effective.
    past.execute("UPDATE stocks SET delist_date=?", (DATE,))
    past.commit()
    assert _check(past, "600009", "BUY", 10.0, DATE)[1] == "delisted"


def test_st_by_name_prefix_when_the_column_is_zero(tmp_path):
    """Production never populates ``is_st``; the name prefix is the truth."""
    conn = _market(tmp_path,
                   quotes=[_row(code="600002", pre_close=10.0)],
                   stocks=[_stock("600002", name="*ST TEST", is_st=0)])
    assert _check(conn, "600002", "BUY", 10.4, DATE)[1] == "st_buy_forbidden"


def test_s_star_st_is_an_st_name(tmp_path):
    """``S*ST`` is a real ST prefix that the tuple alone would miss."""
    conn = _market(tmp_path,
                   quotes=[_row(code="600003", pre_close=10.0)],
                   stocks=[_stock("600003", name="S*ST TEST", is_st=0)])
    assert _check(conn, "600003", "BUY", 10.0, DATE)[1] == "st_buy_forbidden"


def test_historical_trade_date_makes_st_unknown_and_blocks_the_buy(tmp_path):
    """No historical ST source -> UNKNOWN -> a BUY is refused, never assumed clean."""
    past = "2026-06-01"
    conn = _market(tmp_path,
                   quotes=[_row(date=past, pre_close=10.0)],
                   stocks=[_stock(name="PFYH")])
    ok, code, _ = _check(conn, "600000", "BUY", 10.0, past)  # today=DATE
    assert (ok, code) == (False, "st_unknown")
    # A SELL only releases risk and is allowed through the ST gate.
    assert _check(conn, "600000", "SELL", 10.0, past)[0] is True


def test_today_pins_the_st_verdict_to_the_inputs(tmp_path):
    """``today`` is the knob: the handler passes the trade date itself.

    * ``today == trade_date`` -> the stored name is treated as current for that
      date (bounded lookahead), so a historical replay can still buy;
    * a clock later than the trade date -> UNKNOWN -> BUY refused;
    * the handler's call is ``today=trade_date``, so the wall clock never enters
      the verdict (a 2026-12-02 machine clock cannot change a 2026-12-01 run).
    """
    past = "2026-06-01"
    conn = _market(tmp_path,
                   quotes=[_row(date=past, pre_close=10.0),
                           _row(date=DATE, pre_close=10.0)],
                   stocks=[_stock(name="PFYH")])
    assert _check(conn, "600000", "BUY", 10.0, past, today=past) == (True, "", "ok")
    assert _check(conn, "600000", "BUY", 10.0, past, today=DATE)[1] == "st_unknown"
    assert _check(conn, "600000", "BUY", 10.0, DATE, today=DATE) == (True, "", "ok")
    # A later clock (2026-12-02) with no explicit ``today`` would make the
    # 2026-12-01 trade historical -- which is exactly why the handler pins it.
    assert _check(conn, "600000", "BUY", 10.0, DATE, today="2026-12-02")[1] == (
        "st_unknown")


def test_today_accepts_a_string_or_a_date(tmp_path):
    """Regression: a str ``today`` must never reach st_filter's date compare.

    ``st_filter`` compares ``date`` objects; passing the raw trade-date string
    used to raise TypeError and dead-letter execution.
    """
    conn = _market(tmp_path, quotes=[_row()], stocks=[_stock()])
    assert _check(conn, "600000", "BUY", 10.0, DATE, today="2026-12-01") == (
        True, "", "ok")
    assert _check(conn, "600000", "BUY", 10.0, DATE,
                  today=date(2026, 12, 1)) == (True, "", "ok")
    # An unparseable clock fails closed for a BUY instead of raising.
    assert _check(conn, "600000", "BUY", 10.0, DATE, today="not-a-date")[1] == (
        "st_unknown")


def test_missing_stocks_row_fails_closed_for_buy(tmp_path):
    conn = _market(tmp_path,
                   quotes=[_row(), _row(code="600001")],
                   stocks=[_stock(code="600000")])
    ok, code, detail = _check(conn, "600001", "BUY", 10.0, DATE)
    assert (ok, code) == (False, "st_check_error")
    assert "no stocks row" in detail
    # The SELL only releases risk: it passes the ST gate (and the rest).
    assert _check(conn, "600001", "SELL", 10.0, DATE) == (True, "", "ok")


def test_unreadable_stocks_query_fails_closed_for_buy(tmp_path):
    class _BrokenStocks:
        def __init__(self, conn):
            self._conn = conn

        def execute(self, sql, params=()):
            if " STOCKS" in " " + sql.upper() and \
                    sql.lstrip().upper().startswith("SELECT"):
                raise sqlite3.Error("boom")
            return self._conn.execute(sql, params)

    conn = _market(tmp_path, quotes=[_row()], stocks=[_stock()])
    broken = _BrokenStocks(conn)
    ok, code, detail = _check(broken, "600000", "BUY", 10.0, DATE)
    assert (ok, code) == (False, "st_check_error")
    assert "unreadable" in detail
    assert _check(broken, "600000", "SELL", 10.0, DATE)[0] is True


def test_limit_columns_take_precedence_over_the_board_calculation(tmp_path):
    """A wider stored band (12/8) accepts 11.5, which the 10% rule would reject."""
    conn = _market(tmp_path,
                   quotes=[_row(pre_close=10.0, limit_up=12.0, limit_down=8.0)],
                   stocks=[_stock()])
    assert _check(conn, "600000", "BUY", 11.5, DATE)[0] is True
    assert _check(conn, "600000", "BUY", 12.1, DATE)[1] == "price_limit"
    assert _check(conn, "600000", "BUY", 7.9, DATE)[1] == "price_limit"


def test_st_buy_is_forbidden_and_st_sell_passes(tmp_path):
    conn = _market(tmp_path,
                   quotes=[_row(code="600001", pre_close=10.0)],
                   stocks=[_stock("600001", name="ST TEST", is_st=1)])
    ok, code, detail = _check(conn, "600001", "BUY", 10.0, DATE)
    assert (ok, code) == (False, "st_buy_forbidden")
    assert "is_st" in detail
    assert _check(conn, "600001", "SELL", 10.0, DATE) == (True, "", "ok")


@pytest.mark.parametrize("volume", [0, None])
@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_zero_or_null_volume_is_suspended_both_sides(tmp_path, volume, side):
    conn = _market(tmp_path, quotes=[_row(volume=volume)], stocks=[_stock()])
    ok, code, _ = _check(conn, "600000", side, 10.0, DATE)
    assert (ok, code) == (False, "suspended")


def test_missing_row_is_no_quote(tmp_path):
    conn = _market(tmp_path, quotes=[], stocks=[_stock()])
    ok, code, _ = _check(conn, "600000", "BUY", 10.0, DATE)
    assert (ok, code) == (False, "no_quote")


def test_quote_older_than_ten_days_is_stale(tmp_path):
    conn = _market(tmp_path, quotes=[_row(date="2026-11-21")], stocks=[_stock()])
    # Exactly 10 calendar days is still current (the lock is then skipped:
    # the quote is not from the trade date itself).
    assert _check(conn, "600000", "BUY", 10.0, DATE) == (
        True, "", "skipped:no_today_quote")
    conn.execute("UPDATE stock_daily SET date='2026-11-20'")
    ok, code, _ = _check(conn, "600000", "BUY", 10.0, DATE)
    assert (ok, code) == (False, "stale_quote")


def test_t1_close_is_the_band_reference(tmp_path):
    """No bar for today: the T-1 close is today's pre-close, not its ``pre_close``.

    Row: close 10.0, pre_close 10.55. The old (wrong) basis produced
    [9.495, 11.605]; the correct basis is [9.0, 11.0].
    """
    conn = _market(tmp_path,
                   quotes=[_row(date="2026-11-30", close=10.0, pre_close=10.55)],
                   stocks=[_stock()])
    ok, code, detail = _check(conn, "600000", "BUY", 11.5, DATE)
    assert (ok, code) == (False, "price_limit")
    assert detail == "price=11.5 band=[9.0,11.0]"
    assert "11.605" not in detail and "9.495" not in detail
    # The legal limit-down price of the T-1-close basis is accepted.
    assert _check(conn, "600000", "BUY", 9.207, DATE)[0] is True
    assert _check(conn, "600000", "BUY", 8.99, DATE)[1] == "price_limit"


def test_same_day_row_keeps_the_pre_close_basis(tmp_path):
    """With a bar for the trade date, its own ``pre_close`` is the basis."""
    conn = _market(tmp_path,
                   quotes=[_row(date=DATE, close=10.0, pre_close=10.55)],
                   stocks=[_stock()])
    assert _check(conn, "600000", "BUY", 11.5, DATE) == (True, "", "ok")
    ok, code, detail = _check(conn, "600000", "BUY", 11.7, DATE)
    assert (ok, code) == (False, "price_limit")
    # 10.55 x 0.9 / 1.1 in binary float: the anchor is the basis, not the text.
    assert detail.startswith("price=11.7 band=[9.495")
    assert "11.605" in detail


def test_t1_limit_columns_do_not_describe_today(tmp_path):
    """A T-1 row's limit columns are T-1's; today's band comes from its close."""
    conn = _market(tmp_path,
                   quotes=[_row(date="2026-11-30", close=10.0, pre_close=10.0,
                                limit_up=12.0, limit_down=8.0)],
                   stocks=[_stock()])
    ok, code, detail = _check(conn, "600000", "BUY", 11.5, DATE)
    assert (ok, code) == (False, "price_limit")
    assert detail == "price=11.5 band=[9.0,11.0]"


@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_live_requires_a_today_quote(tmp_path, side):
    """Live refuses either side when the latest daily row is yesterday's."""
    conn = _market(tmp_path,
                   quotes=[_row(date="2026-11-30", close=10.0, pre_close=10.0)],
                   stocks=[_stock()])
    ok, code, detail = _check(conn, "600000", side, 10.0, DATE,
                              require_today_quote=True)
    assert (ok, code) == (False, "no_today_quote")
    assert "2026-11-30" in detail
    # Shadow (require_today_quote=False) proceeds on the same data.
    assert _check(conn, "600000", side, 10.0, DATE,
                  require_today_quote=False)[0] is True
    # A same-day row satisfies the live gate.
    conn.execute("UPDATE stock_daily SET date=?", (DATE,))
    assert _check(conn, "600000", side, 10.0, DATE,
                  require_today_quote=True)[0] is True


def _bars_db(tmp_path, rows, *, schema="timestamp", name="bars.db",
             table="minute_bars"):
    """A temp bar DB; ``rows`` are ``(code, ts, price, volume)``.

    ``schema`` names the column spelling: ``timestamp`` (production
    ``minute_bars``), ``symbol`` (the ``symbol``/``ts``/``price`` variant) or
    ``5m`` (production ``minute_bars_5m``: ``ts``/``vol``).
    """
    conn = sqlite3.connect(tmp_path / name)
    conn.row_factory = sqlite3.Row
    if schema == "timestamp":
        ddl = (f"CREATE TABLE {table}(code TEXT, timestamp TEXT, close REAL,"
               " volume INTEGER)")
    elif schema == "symbol":
        ddl = (f"CREATE TABLE {table}(symbol TEXT, ts TEXT, price REAL,"
               " volume INTEGER)")
    else:
        ddl = f"CREATE TABLE {table}(code TEXT, ts TEXT, close REAL, vol REAL)"
    conn.execute(ddl)
    conn.executemany(f"INSERT INTO {table} VALUES(?,?,?,?)", rows)
    conn.commit()
    return conn


_A_1445_BAR = ("600000", "2026-12-01T14:45:00", 10.5, 1000)


def test_live_uses_a_same_day_minute_bar(tmp_path):
    """14:45 with only a T-1 daily row: today's bar is the live quote."""
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.0,
                                          pre_close=10.55)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [_A_1445_BAR])
    assert _check(daily, "600000", "BUY", 10.0, DATE,
                  require_today_quote=True, bars_conn=bars) == (True, "", "ok")
    # The band still comes from the T-1 close, never the minute price.
    ok, code, detail = _check(daily, "600000", "BUY", 11.5, DATE,
                              require_today_quote=True, bars_conn=bars)
    assert (ok, code) == (False, "price_limit")
    assert detail == "price=11.5 band=[9.0,11.0]"


def test_live_minute_bar_at_the_upper_limit_locks_a_buy(tmp_path):
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", "2026-12-01T14:45:00", 11.0, 1000)])
    ok, code, _ = _check(daily, "600000", "BUY", 10.0, DATE,
                         require_today_quote=True, bars_conn=bars)
    assert (ok, code) == (False, "limit_up_locked")
    # Selling into a limit-up board is still allowed.
    assert _check(daily, "600000", "SELL", 10.0, DATE,
                  require_today_quote=True, bars_conn=bars) == (True, "", "ok")


def test_live_minute_bar_at_the_lower_limit_locks_a_sell(tmp_path):
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", "2026-12-01T14:45:00", 9.0, 1000)])
    ok, code, _ = _check(daily, "600000", "SELL", 10.0, DATE,
                         require_today_quote=True, bars_conn=bars)
    assert (ok, code) == (False, "limit_down_locked")
    assert _check(daily, "600000", "BUY", 10.0, DATE,
                  require_today_quote=True, bars_conn=bars) == (True, "", "ok")


def test_lock_edge_is_the_rounded_exchange_limit(tmp_path):
    """ref 10.23 at 10%: the exchange limit is round(11.253, 2) = 11.25.

    A bar at 11.25 is locked up; 11.24 is not. The floor is round(9.207, 2) =
    9.21: a bar at 9.21 locks a SELL, a bar at 9.22 does not.
    """
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.23)],
                    stocks=[_stock()])

    def run(price):
        bars = _bars_db(tmp_path,
                        [("600000", "2026-12-01 14:36:00", price, 1000)],
                        name=f"bars-{price}.db")
        return _check(daily, "600000", "BUY", 10.0, DATE,
                      require_today_quote=True, bars_conn=bars)

    ok, code, detail = run(11.25)
    assert (ok, code) == (False, "limit_up_locked")
    assert "band_up=11.25" in detail
    assert run(11.24) == (True, "", "ok")

    def sell(price):
        bars = _bars_db(tmp_path,
                        [("600000", "2026-12-01 14:36:00", price, 1000)],
                        name=f"bars-s-{price}.db")
        return _check(daily, "600000", "SELL", 10.0, DATE,
                      require_today_quote=True, bars_conn=bars)

    ok, code, detail = sell(9.21)
    assert (ok, code) == (False, "limit_down_locked")
    assert "band_down=9.21" in detail
    assert sell(9.22) == (True, "", "ok")


def test_post_close_live_bar_at_the_limit_locks_with_null_daily_limits(tmp_path):
    """The 15:00-15:15 window: a same-day daily row, limits NULL, bar at the cap.

    close 11.25 (limit columns NULL), pre_close 10.23 -> rounded cap 11.25.
    """
    daily = _market(tmp_path, quotes=[_row(date=DATE, close=11.25,
                                          pre_close=10.23)],
                    stocks=[_stock()])
    locked = _bars_db(tmp_path,
                      [("600000", "2026-12-01 15:05:00", 11.25, 1000)],
                      name="bars-locked.db")
    ok, code, detail = _check(daily, "600000", "BUY", 11.0, DATE,
                              require_today_quote=True, bars_conn=locked,
                              now=_at(15, 5))
    assert (ok, code) == (False, "limit_up_locked")
    assert "band_up=11.25" in detail

    open_bar = _bars_db(tmp_path,
                        [("600000", "2026-12-01 15:05:00", 11.20, 1000)],
                        name="bars-open.db")
    assert _check(daily, "600000", "BUY", 11.0, DATE,
                  require_today_quote=True, bars_conn=open_bar,
                  now=_at(15, 5)) == (True, "", "ok")


def test_post_close_daily_close_at_the_limit_locks_without_a_bar(tmp_path):
    """No bar: today's daily close is the newest same-day price."""
    daily = _market(tmp_path, quotes=[_row(date=DATE, close=11.25,
                                          pre_close=10.23)],
                    stocks=[_stock()])
    ok, code, detail = _check(daily, "600000", "BUY", 11.0, DATE,
                              require_today_quote=True)
    assert (ok, code) == (False, "limit_up_locked")
    assert "limit_up=11.25" in detail


def test_live_minute_bar_zero_volume_is_suspended(tmp_path):
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", "2026-12-01T14:45:00", 10.0, 0)])
    ok, code, detail = _check(daily, "600000", "BUY", 10.0, DATE,
                              require_today_quote=True, bars_conn=bars)
    assert (ok, code) == (False, "suspended")
    assert "minute volume=0" in detail


def test_live_ignores_bars_from_other_days(tmp_path):
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", "2026-11-28T14:45:00", 10.0, 1000)])
    ok, code, _ = _check(daily, "600000", "BUY", 10.0, DATE,
                         require_today_quote=True, bars_conn=bars)
    assert (ok, code) == (False, "no_today_quote")


def test_live_minute_bar_alternative_column_names(tmp_path):
    """``symbol``/``ts``/``price`` is the other feed spelling."""
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [_A_1445_BAR], schema="symbol")
    assert _check(daily, "600000", "BUY", 10.0, DATE,
                  require_today_quote=True, bars_conn=bars) == (True, "", "ok")


def test_live_accepts_the_production_timestamp_format(tmp_path):
    """Production stamps are ``'2026-12-01 14:33:00'`` (space, no 'T')."""
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", "2026-12-01 14:33:00", 10.5, 1000)])
    assert _check(daily, "600000", "BUY", 10.0, DATE,
                  require_today_quote=True, bars_conn=bars) == (True, "", "ok")


def test_live_falls_back_to_five_minute_bars(tmp_path):
    """``minute_bars_5m`` uses ``ts``/``vol``; it is a valid same-day source."""
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", "2026-12-01 14:30:00", 10.5, 1000)],
                    schema="5m", table="minute_bars_5m")
    assert _check(daily, "600000", "BUY", 10.0, DATE,
                  require_today_quote=True, bars_conn=bars) == (True, "", "ok")


def test_live_uses_the_latest_bar_across_tables(tmp_path):
    """The newer stamp wins: a 14:30 5m bar at the limit beats a 10:00 1m bar."""
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", "2026-12-01 10:00:00", 10.0, 1000)])
    bars.execute("CREATE TABLE minute_bars_5m(code TEXT, ts TEXT, close REAL,"
                 " vol REAL)")
    bars.execute("INSERT INTO minute_bars_5m VALUES(?,?,?,?)",
                 ("600000", "2026-12-01 14:30:00", 11.0, 1000))
    bars.commit()
    ok, code, _ = _check(daily, "600000", "BUY", 10.0, DATE,
                         require_today_quote=True, bars_conn=bars)
    assert (ok, code) == (False, "limit_up_locked")


def test_stale_symbol_quote_is_not_hidden_by_a_fresh_market_watermark(tmp_path):
    """Per-symbol age: 11:00 is stale for A at 14:45 while B's 14:44 bar is fresh."""
    daily = _market(
        tmp_path,
        quotes=[_row(code="600000", date="2026-11-30", close=10.0),
                _row(code="600001", date="2026-11-30", close=10.0)],
        stocks=[_stock("600000"), _stock("600001")])
    bars = _bars_db(tmp_path, [
        ("600000", "2026-12-01T11:00:00", 10.5, 1000),
        ("600001", "2026-12-01T14:44:00", 10.5, 1000),
    ])
    clock = "2026-12-01T14:45:00"

    ok, code, detail = _check(daily, "600000", "BUY", 10.0, DATE,
                              require_today_quote=True, bars_conn=bars,
                              now=clock)
    assert (ok, code) == (False, "stale_today_quote")
    assert "older than 900s" in detail
    assert pretrade.live_price(bars, "600000", DATE, now=clock) is None

    assert pretrade.live_price(bars, "600001", DATE, now=clock) == 10.5
    assert _check(daily, "600001", "BUY", 10.0, DATE,
                  require_today_quote=True, bars_conn=bars,
                  now=clock) == (True, "", "ok")


def test_latest_same_day_bar_returns_none_when_stale(tmp_path):
    """The helper's contract: stale means ``None``; no clock means no age test."""
    bars = _bars_db(tmp_path, [("600000", "2026-12-01T11:00:00", 10.5, 1000)])
    assert pretrade._latest_same_day_bar(
        bars, "600000", DATE, now="2026-12-01T14:45:00") is None
    assert pretrade._latest_same_day_bar(bars, "600000", DATE) is not None
    assert pretrade._latest_same_day_bar(
        bars, "600000", DATE, now="2026-12-01T11:05:00") is not None


def test_bar_age_boundary_is_900_seconds(tmp_path):
    """Exactly 900 s is current; 901 s is stale (both directions of the line)."""
    daily = _market(tmp_path,
                    quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    clock = "2026-12-01T14:45:00"
    fresh = _bars_db(tmp_path, [("600000", "2026-12-01T14:30:00", 10.5, 1000)],
                     name="fresh.db")
    assert _check(daily, "600000", "BUY", 10.0, DATE,
                  require_today_quote=True, bars_conn=fresh,
                  now=clock) == (True, "", "ok")
    stale = _bars_db(tmp_path, [("600000", "2026-12-01T14:29:59", 10.5, 1000)],
                     name="stale.db")
    assert _check(daily, "600000", "BUY", 10.0, DATE,
                  require_today_quote=True, bars_conn=stale,
                  now=clock)[1] == "stale_today_quote"


def test_quote_age_is_evaluated_at_each_check_with_a_moving_clock(tmp_path):
    """Two check calls, same bar, a moving clock: fresh then stale.

    This is the mutation guard for "never capture the clock at run start".
    """
    daily = _market(tmp_path,
                    quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", "2026-12-01T14:00:00", 10.5, 1000)])
    readings = [_at(14, 5), _at(14, 20)]  # 5 min then 20 min after the bar

    def moving_clock():
        return readings.pop(0)

    assert _check(daily, "600000", "BUY", 10.0, DATE,
                  require_today_quote=True, bars_conn=bars,
                  now_fn=moving_clock) == (True, "", "ok")
    ok, code, _ = _check(daily, "600000", "BUY", 10.0, DATE,
                         require_today_quote=True, bars_conn=bars,
                         now_fn=moving_clock)
    assert (ok, code) == (False, "stale_today_quote")


def test_live_without_a_clock_still_applies_the_age_rule(tmp_path):
    """No ``now``/``now_fn`` must mean wall clock, never "skip the age rule"."""
    past = "2020-01-02"
    daily = _market(tmp_path,
                    quotes=[_row(date=past, close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", f"{past}T11:00:00", 10.5, 1000)])
    # Called directly (no ``_check`` default clock): only the wall clock can
    # judge this 2020 bar, so it must be stale, not accepted.
    ok, code, detail = pretrade.check(
        daily, "600000", "SELL", 10.0, past, today=past,
        require_today_quote=True, bars_conn=bars)
    assert (ok, code) == (False, "stale_today_quote")
    assert pretrade.live_price(bars, "600000", past) is None


def test_future_stamped_bar_is_stale(tmp_path):
    """A bar 10 minutes *after* the clock is invalid, not fresh."""
    daily = _market(tmp_path,
                    quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", "2026-12-01T14:55:00", 10.5, 1000)])
    clock = "2026-12-01T14:45:00"
    ok, code, detail = _check(daily, "600000", "BUY", 10.0, DATE,
                              require_today_quote=True, bars_conn=bars,
                              now=clock)
    assert (ok, code) == (False, "stale_today_quote")
    assert pretrade.live_price(bars, "600000", DATE, now=clock) is None


def test_live_five_minute_bar_zero_vol_is_suspended(tmp_path):
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", "2026-12-01 14:30:00", 10.5, 0)],
                    schema="5m", table="minute_bars_5m")
    ok, code, _ = _check(daily, "600000", "BUY", 10.0, DATE,
                         require_today_quote=True, bars_conn=bars)
    assert (ok, code) == (False, "suspended")


def test_shadow_ignores_the_minute_bar(tmp_path):
    """Shadow keeps the daily-only path: a locked bar does not block it."""
    daily = _market(tmp_path, quotes=[_row(date="2026-11-30", close=10.0)],
                    stocks=[_stock()])
    bars = _bars_db(tmp_path, [("600000", "2026-12-01T14:45:00", 11.0, 1000)])
    assert _check(daily, "600000", "BUY", 10.0, DATE,
                  require_today_quote=False, bars_conn=bars) == (
        True, "", "skipped:no_today_quote")


def test_future_rows_are_not_used(tmp_path):
    """Point-in-time: a later bar cannot price an earlier trade date."""
    conn = _market(tmp_path,
                   quotes=[_row(date="2026-12-02")], stocks=[_stock()])
    assert _check(conn, "600000", "BUY", 10.0, DATE)[1] == "no_quote"


@pytest.mark.parametrize("price", [None, 0, -1, "not-a-number"])
def test_price_must_be_positive(tmp_path, price):
    conn = _market(tmp_path, quotes=[_row()], stocks=[_stock()])
    ok, code, _ = _check(conn, "600000", "BUY", price, DATE)
    assert (ok, code) == (False, "no_price")


def test_no_pre_close_and_no_limits_is_unmeasurable(tmp_path):
    conn = _market(tmp_path, quotes=[_row(pre_close=None)], stocks=[_stock()])
    ok, code, _ = _check(conn, "600000", "BUY", 10.0, DATE)
    assert (ok, code) == (False, "no_pre_close")


def test_limit_up_locked_blocks_buy_but_not_sell(tmp_path):
    conn = _market(tmp_path,
                   quotes=[_row(date=DATE, close=11.0, pre_close=10.0,
                                limit_up=11.0)],
                   stocks=[_stock()])
    ok, code, _ = _check(conn, "600000", "BUY", 11.0, DATE)
    assert (ok, code) == (False, "limit_up_locked")
    assert _check(conn, "600000", "SELL", 11.0, DATE) == (True, "", "ok")


def test_limit_down_locked_blocks_sell_but_not_buy(tmp_path):
    conn = _market(tmp_path,
                   quotes=[_row(date=DATE, close=9.0, pre_close=10.0,
                                limit_down=9.0)],
                   stocks=[_stock()])
    ok, code, _ = _check(conn, "600000", "SELL", 9.0, DATE)
    assert (ok, code) == (False, "limit_down_locked")
    assert _check(conn, "600000", "BUY", 9.0, DATE) == (True, "", "ok")


def test_yesterday_limit_up_does_not_lock_today(tmp_path):
    """A gap: yesterday's limit-up close says nothing about today's lock."""
    conn = _market(tmp_path,
                   quotes=[_row(date="2026-11-30", close=11.0, pre_close=10.0,
                                limit_up=11.0)],
                   stocks=[_stock()])
    assert _check(conn, "600000", "BUY", 11.0, DATE) == (
        True, "", "skipped:no_today_quote")


def test_missing_tables_fail_closed_without_raising(tmp_path):
    empty = sqlite3.connect(tmp_path / "empty.db")
    assert _check(empty, "600000", "BUY", 10.0, DATE)[1] == "no_market_data"

    # stock_daily readable but stocks absent: the ST lookup cannot be answered.
    partial = _market(tmp_path, quotes=[_row()], with_stocks=False,
                      name="partial.db")
    assert _check(partial, "600000", "BUY", 10.0, DATE)[1] == "no_market_data"

    # stocks present but with neither ST column: still unanswerable.
    bare = sqlite3.connect(tmp_path / "bare.db")
    bare.executescript(_QUOTE_DDL + "CREATE TABLE stocks(code TEXT PRIMARY KEY);")
    bare.execute("INSERT INTO stock_daily(code,date,close,pre_close,volume)"
                 " VALUES('600000','2026-11-30',10.0,10.0,1000)")
    bare.commit()
    assert _check(bare, "600000", "BUY", 10.0, DATE)[1] == "no_market_data"


def test_no_connection_fails_closed():
    assert _check(None, "600000", "BUY", 10.0, DATE) == (
        False, "no_market_data", "market_conn is None")


# ------------------------------------------------ wiring into execution ------

def _setup_org(tmp_path, *, is_st=0, name="PFYH", close=10.0,
               limit_up=11.0, limit_down=9.0, symbol="600001",
               side="BUY", quote_date="2026-11-30", holding=0):
    """Control DB (schemas + snapshot + decision) and a market DB.

    The market fixture is complete enough for risk/compliance to approve a
    BUY, so the only thing that can stop execution is the pretrade gate.
    """
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    for module in (dl, ps, reg, risk_state, artifacts, blackboard):
        module.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)

    m = sqlite3.connect(tmp_path / "m.db")
    m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL,
      initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER, market_value REAL);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, executed_at TEXT, quantity INTEGER);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, cash REAL, positions_value REAL, daily_pnl REAL,
      cumulative_pnl REAL, daily_return REAL, cumulative_return REAL,
      num_positions INTEGER, num_trades_today INTEGER,
      PRIMARY KEY(portfolio_id, date));
    """ + _QUOTE_DDL + _STOCK_DDL + """
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 100000.0, 100000.0);
    """)
    m.execute(
        "INSERT INTO stock_daily(code,date,close,pre_close,volume,limit_up,"
        "limit_down) VALUES(?,?,?,?,?,?,?)",
        (symbol, quote_date, close, close, 1000000, limit_up, limit_down))
    m.execute("INSERT INTO stocks VALUES(?,?,?,?)", (symbol, name, "SH", is_st))
    if holding:
        m.execute("INSERT INTO sim_positions VALUES(1, 3, ?, ?, ?, 0.0)",
                  (symbol, holding, holding))
    m.commit()

    # Pin the PIT snapshot to the same clock the handlers receive: the gateway
    # compares it against the injected now_fn, and a real-now snapshot would
    # look hours in the future to a fixed test clock.
    now = LIVE_CLOCK.isoformat()
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    did = pb.propose(c, account="agent_paper", stage="decision", symbol=symbol,
                     intent=side, hypothesis="test", confidence=0.6,
                     confidence_source="llm", snapshot_id=sid)
    return c, m, now, sid, did, symbol


def _msg(mid, agent, did):
    return {"message_id": mid, "trade_date": DATE, "from_agent": "chair",
            "to_agent": agent, "kind": "request", "correlation_id": did,
            "deadline_ts": NOW, "as_of": NOW, "source_event_ids": [],
            "payload": {}}


def _clock_fn(value):
    """A now_fn returning an ISO string (the gateway parses strings, not dt)."""
    return lambda: value.isoformat() if isinstance(value, datetime) else value


def _run_execution(c, m, now, sid, did, proposal, *, shadow=True,
                   bars_conn=None, clock=LIVE_CLOCK):
    h = org_handlers.Wave1Handlers(
        c, m, llm_fn=lambda task, ctx: proposal, snapshot_id=sid,
        shadow=shadow, bars_conn=bars_conn, now_fn=_clock_fn(clock))
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did))
    h.risk_officer(_msg("m-risk", "risk_officer", did))
    h.compliance_officer(_msg("m-comp", "compliance_officer", did))
    return h.execution_trader(_msg("m-exec", "execution_trader", did))


def _report(c, aid):
    return json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?", (aid,)
    ).fetchone()["payload_json"])


def _event_count(c, event_type):
    return c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type=?",
                     (event_type,)).fetchone()[0]


def _events(c, event_type):
    return [json.loads(row["payload_json"]) for row in c.execute(
        "SELECT payload_json FROM agent_events WHERE event_type=?"
        " ORDER BY event_id", (event_type,))]


def _spy_on_gateway(monkeypatch):
    """Count ``submit_signal`` calls while still running the real gateway."""
    calls = []

    def spy(*args, **kwargs):
        calls.append(kwargs.get("intent_kwargs"))
        return real_submit(*args, **kwargs)

    real_submit = gateway_adapter.submit_signal
    monkeypatch.setattr(org_handlers.gateway_adapter, "submit_signal", spy)
    return calls


def test_st_buy_is_rejected_before_the_gateway_and_places_no_order(tmp_path,
                                                                   monkeypatch):
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, is_st=1, name="ST PFYH", close=10.0)
    calls = _spy_on_gateway(monkeypatch)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": symbol, "side": "BUY", "quantity": 100})

    assert calls == []                                   # gateway never called
    assert _event_count(c, "OrderIntent") == 0
    assert _event_count(c, "OrderSubmitted") == 0
    report = _report(c, aid)
    assert report["success"] is False
    assert report["reason"] == "pretrade:st_buy_forbidden"


def test_non_st_buy_reaches_the_gateway_as_the_positive_control(tmp_path,
                                                                monkeypatch):
    """Same fixture, same run: the gate is selective, not a blanket refusal."""
    c, m, now, sid, did, symbol = _setup_org(tmp_path, is_st=0)
    calls = _spy_on_gateway(monkeypatch)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": symbol, "side": "BUY", "quantity": 100})

    assert len(calls) == 1
    assert _event_count(c, "OrderSubmitted") == 1
    assert _event_count(c, "OrderFilled") == 0
    assert _report(c, aid) == {"success": False, "reason": "shadow_no_execution",
                               "account": "agent_paper"}


def test_limit_up_locked_buy_is_rejected_before_the_gateway(tmp_path,
                                                            monkeypatch):
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, close=11.0, limit_up=11.0, limit_down=9.0, quote_date=DATE)
    calls = _spy_on_gateway(monkeypatch)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": symbol, "side": "BUY", "quantity": 100})

    assert calls == []
    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid)["reason"] == "pretrade:limit_up_locked"


def test_intent_carries_the_band_checked_price_on_a_buy(tmp_path, monkeypatch):
    """The order bound to the gateway is LIMIT at the exact checked price."""
    c, m, now, sid, did, symbol = _setup_org(tmp_path, close=10.0)
    calls = _spy_on_gateway(monkeypatch)

    _run_execution(c, m, now, sid, did,
                   {"symbol": symbol, "side": "BUY", "quantity": 100})

    resolved = sizer.resolve_price(m, symbol, DATE, None, None)
    assert resolved == 10.0
    assert len(calls) == 1
    assert calls[0]["limit_price"] == resolved
    assert calls[0]["order_type"] == "LIMIT"
    # The gateway records the same bound price on its events, not just the spy.
    submitted = _events(c, "OrderSubmitted")[0]
    assert (submitted["order_type"], submitted["limit_price"]) == ("LIMIT", 10.0)


def test_intent_carries_the_band_checked_price_on_a_sell(tmp_path, monkeypatch):
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, close=10.0, side="SELL", holding=500)
    calls = _spy_on_gateway(monkeypatch)

    _run_execution(c, m, now, sid, did,
                   {"symbol": symbol, "side": "SELL", "quantity": 100})

    resolved = sizer.resolve_price(m, symbol, DATE, None, None)
    assert resolved == 10.0
    assert len(calls) == 1
    assert calls[0]["limit_price"] == resolved
    assert calls[0]["order_type"] == "LIMIT"
    assert _events(c, "OrderSubmitted")[0]["quantity"] == 100


def test_live_buy_is_denied_when_only_yesterdays_bar_exists(tmp_path,
                                                            monkeypatch):
    """Live must not fill off yesterday's daily row; the gateway is untouched."""
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, quote_date="2026-11-30")
    calls = _spy_on_gateway(monkeypatch)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": symbol, "side": "BUY", "quantity": 100},
                         shadow=False)

    assert calls == []
    assert _event_count(c, "OrderSubmitted") == 0
    report = _report(c, aid)
    assert report["reason"] == "pretrade:no_today_quote"
    assert "2026-11-30" in report["detail"]


def test_live_sell_is_denied_when_only_yesterdays_bar_exists(tmp_path,
                                                             monkeypatch):
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, side="SELL", holding=500, quote_date="2026-11-30")
    calls = _spy_on_gateway(monkeypatch)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": symbol, "side": "SELL", "quantity": 100},
                         shadow=False)

    assert calls == []
    assert _report(c, aid)["reason"] == "pretrade:no_today_quote"


def test_shadow_proceeds_on_the_same_t1_data(tmp_path, monkeypatch):
    """The live gate is live-only: shadow records the same T-1 order."""
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, quote_date="2026-11-30")
    calls = _spy_on_gateway(monkeypatch)

    _run_execution(c, m, now, sid, did,
                   {"symbol": symbol, "side": "BUY", "quantity": 100})

    assert len(calls) == 1
    assert _event_count(c, "OrderSubmitted") == 1


def test_live_buy_passes_with_a_same_day_bar(tmp_path, monkeypatch):
    """A same-day bar satisfies the live gate: pretrade is not the refusal.

    The broker is still built with the stub portfolio loader, so the gateway
    may reject later -- the assertions pin that it got *past* pretrade.
    """
    c, m, now, sid, did, symbol = _setup_org(tmp_path, quote_date=DATE)
    calls = _spy_on_gateway(monkeypatch)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": symbol, "side": "BUY", "quantity": 100},
                         shadow=False)

    report = _report(c, aid)
    assert not str(report.get("reason", "")).startswith("pretrade:")
    assert len(calls) == 1
    assert _event_count(c, "OrderSubmitted") == 1


def test_live_uses_the_minute_feed_when_the_daily_row_is_yesterdays(
        tmp_path, monkeypatch):
    """Live 14:45: the bar feed supplies today's quote, so the order proceeds."""
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, quote_date="2026-11-30")
    bars = _bars_db(tmp_path, [(symbol, "2026-12-01T14:45:00", 10.5, 1000)],
                    name="minute.db")
    calls = _spy_on_gateway(monkeypatch)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": symbol, "side": "BUY", "quantity": 100},
                         shadow=False, bars_conn=bars)

    report = _report(c, aid)
    assert not str(report.get("reason", "")).startswith("pretrade:")
    assert len(calls) == 1
    assert _event_count(c, "OrderSubmitted") == 1


def test_live_order_is_priced_at_the_minute_close_not_the_t1_close(
        tmp_path, monkeypatch):
    """Live intent carries the bar close (9.8); shadow keeps the T-1 close."""
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, close=10.23, quote_date="2026-11-30")
    bars = _bars_db(tmp_path, [(symbol, "2026-12-01 14:36:00", 9.8, 1000)],
                    name="minute.db")
    calls = _spy_on_gateway(monkeypatch)

    _run_execution(c, m, now, sid, did,
                   {"symbol": symbol, "side": "BUY", "quantity": 100},
                   shadow=False, bars_conn=bars)

    assert len(calls) == 1
    assert calls[0]["limit_price"] == 9.8
    assert _events(c, "OrderSubmitted")[0]["limit_price"] == 9.8


def test_shadow_order_keeps_the_t1_close_price(tmp_path, monkeypatch):
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, close=10.23, quote_date="2026-11-30")
    bars = _bars_db(tmp_path, [(symbol, "2026-12-01 14:36:00", 9.8, 1000)],
                    name="minute.db")
    calls = _spy_on_gateway(monkeypatch)

    _run_execution(c, m, now, sid, did,
                   {"symbol": symbol, "side": "BUY", "quantity": 100},
                   shadow=True, bars_conn=bars)

    assert len(calls) == 1
    assert calls[0]["limit_price"] == 10.23


def test_live_stale_symbol_quote_places_no_order(tmp_path, monkeypatch):
    """An 11:00 bar is refused at 14:45: stale price, no gateway call."""
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, quote_date="2026-11-30")
    bars = _bars_db(tmp_path, [(symbol, "2026-12-01T11:00:00", 10.5, 1000)],
                    name="minute.db")
    calls = _spy_on_gateway(monkeypatch)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": symbol, "side": "BUY", "quantity": 100},
                         shadow=False, bars_conn=bars,
                         clock=LIVE_CLOCK)

    assert calls == []
    assert _event_count(c, "OrderSubmitted") == 0
    report = _report(c, aid)
    assert report["reason"] == "pretrade:stale_today_quote"
    assert "older than 900s" in report["detail"]


def test_live_fresh_symbol_quote_still_reaches_the_gateway(tmp_path,
                                                           monkeypatch):
    """Positive control: 14:44 at 14:45 is current and is submitted."""
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, quote_date="2026-11-30")
    bars = _bars_db(tmp_path, [(symbol, "2026-12-01T14:44:00", 10.5, 1000)],
                    name="minute.db")
    calls = _spy_on_gateway(monkeypatch)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": symbol, "side": "BUY", "quantity": 100},
                         shadow=False, bars_conn=bars,
                         clock=LIVE_CLOCK)

    report = _report(c, aid)
    assert not str(report.get("reason", "")).startswith("pretrade:")
    assert len(calls) == 1
    assert _event_count(c, "OrderSubmitted") == 1


def test_live_denies_when_the_minute_bar_is_suspended(tmp_path, monkeypatch):
    c, m, now, sid, did, symbol = _setup_org(
        tmp_path, quote_date="2026-11-30")
    bars = _bars_db(tmp_path, [(symbol, "2026-12-01T14:45:00", 10.5, 0)],
                    name="minute.db")
    calls = _spy_on_gateway(monkeypatch)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": symbol, "side": "BUY", "quantity": 100},
                         shadow=False, bars_conn=bars)

    assert calls == []
    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid)["reason"] == "pretrade:suspended"


def test_price_outside_the_band_is_rejected_before_sizing(tmp_path,
                                                          monkeypatch):
    """An absurd plan price is a pretrade failure, not a sizing input."""
    c, m, now, sid, did, symbol = _setup_org(tmp_path, close=10.0)
    calls = _spy_on_gateway(monkeypatch)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": symbol, "side": "BUY", "quantity": 100,
                          "price": 50.0})

    assert calls == []
    assert _report(c, aid)["reason"] == "pretrade:price_limit"


# ------------------------------------------------------------ data health ----

class _Calendar:
    """Stand-in for ``TradingCalendar``: one answer, no cache, no clock."""

    def __init__(self, previous=None):
        self.previous = previous

    def prev_trading_day(self, day=None):
        return self.previous


def _control(tmp_path):
    c = sqlite3.connect(tmp_path / "control.db")
    c.row_factory = sqlite3.Row
    for module in (dl, ps, reg, risk_state, artifacts, blackboard):
        module.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)
    return c


def _health_market(tmp_path, *, latest="2026-11-30", rows=100, stocks=1000,
                   name="health.db"):
    m = sqlite3.connect(tmp_path / name)
    m.row_factory = sqlite3.Row
    m.executescript(
        "CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL);"
        "CREATE TABLE stocks(code TEXT PRIMARY KEY, name TEXT);")
    m.executemany("INSERT INTO stock_daily VALUES(?,?,10.0)",
                  [(f"H{i:05d}", latest) for i in range(rows)])
    m.executemany("INSERT INTO stocks VALUES(?,?)",
                  [(f"H{i:05d}", f"N{i}") for i in range(stocks)])
    m.commit()
    return m


def _health(market, calendar=None, trade_date=DATE):
    c = _control_beside(market)
    h = org_handlers.Wave1Handlers(c, market, calendar=calendar)
    message = _msg("m-data", "data_steward", "did")
    message["trade_date"] = trade_date
    aid = h.data_steward(message)
    return h, aid


def _temp_calendar(tmp_path, monkeypatch, *, start=date(2026, 11, 1),
                   end=date(2026, 12, 31)):
    """A real ``TradingCalendar`` over a temp cache (weekdays only).

    The real class is used on purpose: a fake that ignores its argument could
    not tell ``prev_trading_day(day)`` from ``prev_trading_day(day - 1)``.
    """
    import src.utils.calendar as calendar_module

    days, current = [], start
    while current <= end:
        if current.weekday() < 5:
            days.append(current)
        current += timedelta(days=1)
    path = tmp_path / "trading_calendar.json"
    path.write_text(json.dumps({"dates": [day.isoformat() for day in days]}),
                    encoding="utf-8")
    monkeypatch.setattr(calendar_module, "CALENDAR_CACHE_FILE", path)
    calendar = calendar_module.TradingCalendar()
    calendar.load()
    assert calendar.is_fallback is False
    return calendar


def _control_beside(market):
    """A control DB next to the market DB (health tests need both)."""
    path = market.execute("PRAGMA database_list").fetchone()[2]
    c = sqlite3.connect(str(pathlib.Path(path).with_name("control.db")))
    c.row_factory = sqlite3.Row
    for module in (dl, ps, reg, risk_state, artifacts, blackboard):
        module.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)
    return c


def _details(payload):
    return [check["detail"] for check in payload["checks"]]


def _payload(c, aid):
    return json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?", (aid,)
    ).fetchone()["payload_json"])


def test_healthy_feed_reports_ok(tmp_path):
    market = _health_market(tmp_path, latest="2026-11-30")
    h, aid = _health(market, calendar=_Calendar(date(2026, 11, 30)))
    payload = _payload(h.conn, aid)

    assert payload["ok"] is True
    assert payload["trade_date"] == DATE
    assert all(check["ok"] for check in payload["checks"])
    assert "latest=2026-11-30" in _details(payload)
    assert "rows=100" in _details(payload)
    assert "rows=1000" in _details(payload)


def test_lagging_day_fails_and_risk_denies_data_health(tmp_path):
    """The whole point of P3: a stale feed now denies a BUY."""
    market = _health_market(tmp_path, latest="2026-11-28")
    h, health_id = _health(market, calendar=_Calendar(date(2026, 11, 30)))
    payload = _payload(h.conn, health_id)
    assert payload["ok"] is False
    assert "stock_daily:lag:2026-11-28" in _details(payload)

    # Same handler pair, a BUY plan: risk reads the health artifact it published.
    h.llm_fn = lambda task, ctx: {"symbol": "600000", "side": "BUY",
                                  "quantity": 100}
    h.data_steward(_msg("m-data2", "data_steward", "did"))
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", "did"))
    risk_id = h.risk_officer(_msg("m-risk", "risk_officer", "did"))
    verdict = _payload(h.conn, risk_id)
    assert (verdict["verdict"], verdict["reason"]) == ("deny", "data_health")


def test_sparse_cross_section_fails_the_rows_check(tmp_path):
    market = _health_market(tmp_path, rows=50, stocks=1000)
    h, aid = _health(market, calendar=_Calendar(date(2026, 11, 30)))
    payload = _payload(h.conn, aid)
    assert payload["ok"] is False
    assert "stock_daily:sparse:50" in _details(payload)


def test_small_stocks_table_fails(tmp_path):
    market = _health_market(tmp_path, rows=100, stocks=999)
    h, aid = _health(market, calendar=_Calendar(date(2026, 11, 30)))
    payload = _payload(h.conn, aid)
    assert payload["ok"] is False
    assert "stocks:sparse:999" in _details(payload)


def test_missing_market_connection_fails(tmp_path):
    c = _control(tmp_path)
    h = org_handlers.Wave1Handlers(c, None)
    aid = h.data_steward(_msg("m-data", "data_steward", "did"))
    payload = _payload(c, aid)

    assert payload["ok"] is False
    assert payload["checks"] == [
        {"name": "market", "ok": False, "detail": "market:missing"}]


def test_missing_tables_fail_closed(tmp_path):
    empty = sqlite3.connect(tmp_path / "empty.db")
    h, aid = _health(empty, calendar=_Calendar(date(2026, 11, 30)))
    payload = _payload(h.conn, aid)

    assert payload["ok"] is False
    assert "stock_daily:missing" in _details(payload)
    assert "stocks:missing" in _details(payload)


def test_freshness_steps_back_from_the_trade_date(tmp_path, monkeypatch):
    """Monday preopen with Friday's data is fresh, not a lag.

    Mutation: ``prev_trading_day(trade_date)`` instead of
    ``prev_trading_day(trade_date - 1 day)`` returns Monday itself, and this
    test reports ``stock_daily:lag:2026-11-27`` (red).
    """
    calendar = _temp_calendar(tmp_path, monkeypatch)
    assert calendar.prev_trading_day(date(2026, 11, 30)) == date(2026, 11, 30)
    assert calendar.prev_trading_day(date(2026, 11, 29)) == date(2026, 11, 27)

    market = _health_market(tmp_path, latest="2026-11-27")
    h, aid = _health(market, calendar=calendar, trade_date="2026-11-30")
    payload = _payload(h.conn, aid)

    assert payload["ok"] is True
    assert "latest=2026-11-27" in _details(payload)
    assert not any(d.startswith("stock_daily:lag") for d in _details(payload))


def test_corrupt_latest_date_fails_closed(tmp_path):
    """A MAX(date) that is not a date must not be read as 'fresh'."""
    market = _health_market(tmp_path, latest="2026-11-3x", rows=100)
    h, aid = _health(market, calendar=_Calendar(date(2026, 11, 30)))
    payload = _payload(h.conn, aid)
    assert payload["ok"] is False
    assert "stock_daily:unreadable:2026-11-3x" in _details(payload)


def test_no_calendar_is_a_skip_not_a_failure(tmp_path):
    market = _health_market(tmp_path)

    class NoPrev:
        pass

    h, aid = _health(market, calendar=NoPrev())
    payload = _payload(h.conn, aid)
    assert payload["ok"] is True
    assert "skipped:no_calendar" in _details(payload)


def test_calendar_construction_failure_is_a_skip(tmp_path, monkeypatch):
    import src.utils.calendar as calendar_module

    def boom():
        raise RuntimeError("no calendar")

    monkeypatch.setattr(calendar_module, "get_calendar", boom)
    market = _health_market(tmp_path)
    h, aid = _health(market, calendar=None)
    payload = _payload(h.conn, aid)

    assert payload["ok"] is True
    assert "skipped:no_calendar" in _details(payload)
