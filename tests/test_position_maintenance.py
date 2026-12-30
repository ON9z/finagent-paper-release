"""D1: end-of-day position maintenance for ``agent_paper``.

``paper_broker``/``PaperPortfolio(use_sqlite3=True)`` (the agent's fill path)
opens a position with ``available_qty=0`` and never maintains ``peak_price`` /
``holding_days``; ``web_server``'s T+1 settlement only covers the two legacy
accounts.  Without the close-of-day step added here, the deterministic exits can
never fire and NAV reads the fill price forever.

Every expected number below is hand-computed from the fixture; the negative
controls keep the assertions from being vacuous:

* a stale close newer than ``trade_date`` must not price the row (PIT), and
  the *latest* close on/before it wins,
* a row without a close is left byte-identical (not zeroed),
* ``stock_daily`` wins per row, ``stock_daily_qfq`` is a per-symbol fallback
  (sources may mix across symbols, never within one row),
* a same-day BUY stays T+1 locked; unreadable trades never unlock,
* a truncated or weekday-fallback calendar never computes a shortened
  holding span,
* an unknown schema writes nothing.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date

from src.agent import (agent_registry as reg, artifacts, blackboard,
                       decision_ledger as dl, org_handlers, pit_snapshot as ps,
                       position_maintenance, risk_state)
from src.agent.org_handlers import exit_candidate

DATE = "2026-12-01"
NOW = "2026-12-01T14:45:00+00:00"


class FakeCalendar:
    """Explicit trading days; ``trading_days_between`` is inclusive."""

    is_fallback = False

    def __init__(self, days):
        self._days = sorted(days)
        self._trading_dates = list(self._days)

    def trading_days_between(self, start, end):
        return [day for day in self._days if start <= day <= end]


# November 2026: 20=Fri, 23=Mon ... 30=Mon; 2026-12-01 is Tuesday.
CALENDAR = FakeCalendar([
    date(2026, 11, 20), date(2026, 11, 23), date(2026, 11, 24),
    date(2026, 11, 25), date(2026, 11, 26), date(2026, 11, 27),
    date(2026, 11, 30), date(2026, 12, 1),
])


def _position(symbol, **overrides):
    position = {
        "symbol": symbol,
        "total_qty": 1000.0,
        "available_qty": 0.0,       # the agent fill path opens T+1 locked
        "avg_cost": 10.0,
        "current_price": 9.0,       # stale fill-time price
        "market_value": 9000.0,     # stale fill-time value
        "unrealized_pnl": 0.0,
        "holding_days": 0,
        "peak_price": 0.0,
    }
    position.update(overrides)
    return position


def _setup(tmp_path, positions=(), quotes=None, trades=(),
           price_tables=("stock_daily",)):
    """One ``agent_paper`` portfolio (id 3) plus price/trade fixtures.

    ``quotes`` maps symbol -> list of ``(date, close)`` or
    ``(date, close, high)``; symbols without an entry get one flat
    2026-11-30 close at 10.0 with no high.
    """
    m = sqlite3.connect(tmp_path / "m.db")
    m.row_factory = sqlite3.Row
    script = """
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT,
      cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty REAL, available_qty REAL, avg_cost REAL,
      current_price REAL, market_value REAL, unrealized_pnl REAL,
      realized_pnl REAL, total_dividend REAL, holding_days INTEGER,
      peak_price REAL);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, executed_at TEXT, quantity INTEGER);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, cash REAL, positions_value REAL, daily_pnl REAL,
      cumulative_pnl REAL, daily_return REAL, cumulative_return REAL,
      num_positions INTEGER, num_trades_today INTEGER,
      PRIMARY KEY(portfolio_id, date));
    """
    if "stock_daily" in price_tables:
        script += """
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL, high REAL);
        """
    if "stock_daily_qfq" in price_tables:
        script += """
    CREATE TABLE stock_daily_qfq(code TEXT, date TEXT, close REAL, high REAL);
        """
    script += "INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 100000.0, 100000.0);"
    m.executescript(script)

    quote_map = dict(quotes or {})
    for symbol, bars in quote_map.items():
        table = ("stock_daily" if "stock_daily" in price_tables
                 else "stock_daily_qfq")
        for bar in bars:
            when, close = bar[0], bar[1]
            high = bar[2] if len(bar) > 2 else None
            m.execute(f"INSERT INTO {table} VALUES(?, ?, ?, ?)",
                      (symbol, when, close, high))
    for index, position in enumerate(positions, start=1):
        symbol = position["symbol"]
        if symbol not in quote_map and "stock_daily" in price_tables:
            m.execute("INSERT INTO stock_daily VALUES(?, '2026-11-30', 10.0,"
                      " NULL)", (symbol,))
        m.execute(
            "INSERT INTO sim_positions VALUES(?, 3, ?, ?, ?, ?, ?, ?, ?, 0.0,"
            " 0.0, ?, ?)",
            (index, symbol, position["total_qty"], position["available_qty"],
             position["avg_cost"], position["current_price"],
             position["market_value"], position["unrealized_pnl"],
             position["holding_days"], position["peak_price"]))
    for index, trade in enumerate(trades, start=1):
        direction, symbol, executed_at, quantity = trade
        m.execute("INSERT INTO sim_trades VALUES(?, 3, ?, ?, ?, ?)",
                  (index, symbol, direction, executed_at, quantity))
    m.commit()
    return m


def _dump(conn):
    """Every writable column of every position, ordered, for equality checks."""
    return [tuple(row) for row in conn.execute(
        "SELECT portfolio_id, symbol, total_qty, available_qty, avg_cost,"
        " current_price, market_value, unrealized_pnl, holding_days,"
        " peak_price FROM sim_positions ORDER BY id")]


def _row(db_path, symbol):
    fresh = sqlite3.connect(db_path)
    fresh.row_factory = sqlite3.Row
    try:
        return fresh.execute(
            "SELECT * FROM sim_positions WHERE symbol=?", (symbol,)).fetchone()
    finally:
        fresh.close()


def _counts(result, *, updated, unvalued, stock_daily=0, qfq=0):
    """The stable part of the counts dict (unavailability notes checked apart)."""
    assert result["updated"] == updated
    assert result["unvalued"] == unvalued
    assert result["account"] == "agent_paper"
    assert result["trade_date"] == DATE
    assert result["price_sources"] == {"stock_daily": stock_daily, "qfq": qfq}
    if stock_daily and qfq:
        assert result["price_source"] == "mixed"
    elif stock_daily:
        assert result["price_source"] == "stock_daily"
    elif qfq:
        assert result["price_source"] == "qfq"
    else:
        assert result["price_source"] == "none"


# ---------------------------------------------------------- mark to market ---

def test_marks_to_market_and_unlocks_t_plus_one(tmp_path):
    m = _setup(tmp_path, [_position("600519")],
               quotes={"600519": [("2026-11-30", 12.0)]})
    result = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    m.commit()

    _counts(result, updated=1, unvalued=0, stock_daily=1)
    assert "holding_days_unavailable" not in result
    assert "available_unavailable" not in result
    row = _row(tmp_path / "m.db", "600519")
    assert row["available_qty"] == 1000.0          # T+1 settled at close
    assert row["current_price"] == 12.0            # fill-time 9.0 replaced
    assert row["market_value"] == 12000.0          # 1000 * 12.0
    assert row["unrealized_pnl"] == 2000.0         # (12.0 - 10.0) * 1000
    assert row["peak_price"] == 12.0
    assert row["holding_days"] == 0                # no BUY fill recorded


def test_peak_price_only_rises(tmp_path):
    m = _setup(tmp_path, [_position("600519", peak_price=13.5)],
               quotes={"600519": [("2026-11-30", 12.0)]})
    assert position_maintenance.maintain(m, DATE, calendar=CALENDAR)["updated"] == 1
    row = _row(tmp_path / "m.db", "600519")
    assert row["peak_price"] == 13.5               # max(13.5, 12.0)
    assert row["market_value"] == 12000.0


def test_peak_uses_the_daily_high_and_arms_trailing_stop(tmp_path):
    """Close 10.0, intraday high 11.5, cost 9.0: ret +11.1% (not take-profit),
    drawdown 10/11.5 - 1 = -13.0% <= -8% => trailing stop."""
    m = _setup(tmp_path, [_position("600519", avg_cost=9.0,
                                    current_price=9.0)],
               quotes={"600519": [("2026-11-30", 10.0, 11.5)]})
    assert position_maintenance.maintain(m, DATE, calendar=CALENDAR)["updated"] == 1
    m.commit()

    row = _row(tmp_path / "m.db", "600519")
    assert row["current_price"] == 10.0
    assert row["peak_price"] == 11.5               # the day's high, not the close
    candidate = exit_candidate(m, "agent_paper", DATE)
    assert candidate is not None
    assert candidate["rule"] == "trailing_stop"
    assert candidate["hypothesis"].startswith("exit:trailing_stop:600519:")
    assert "drawdown=-13.04%" in candidate["hypothesis"]


def test_ignores_a_close_after_the_trade_date(tmp_path):
    """PIT: a later bar must not price today's settlement."""
    m = _setup(tmp_path, [_position("600519")],
               quotes={"600519": [("2026-11-30", 10.0),
                                  ("2026-12-02", 99.0)]})
    assert position_maintenance.maintain(m, DATE, calendar=CALENDAR)["updated"] == 1
    row = _row(tmp_path / "m.db", "600519")
    assert row["current_price"] == 10.0
    assert row["market_value"] == 10000.0


def test_latest_close_on_or_before_the_trade_date_wins(tmp_path):
    """Two usable bars: DISTINCT/DESC picking the older one would fail here."""
    m = _setup(tmp_path, [_position("600519")],
               quotes={"600519": [("2026-11-28", 10.0),
                                  ("2026-11-30", 12.0)]})
    assert position_maintenance.maintain(m, DATE, calendar=CALENDAR)["updated"] == 1
    row = _row(tmp_path / "m.db", "600519")
    assert row["current_price"] == 12.0            # 11-30, not 11-28
    assert row["market_value"] == 12000.0


def test_non_positive_avg_cost_keeps_stored_unrealized_pnl(tmp_path):
    m = _setup(tmp_path, [_position("600519", avg_cost=0.0,
                                    unrealized_pnl=-77.0)],
               quotes={"600519": [("2026-11-30", 12.0)]})
    assert position_maintenance.maintain(m, DATE, calendar=CALENDAR)["updated"] == 1
    row = _row(tmp_path / "m.db", "600519")
    assert row["unrealized_pnl"] == -77.0          # unknown basis: untouched
    assert row["market_value"] == 12000.0          # the rest still marked


# ------------------------------------------------------------ holding days ---

def test_holding_days_count_trading_days_of_the_current_period(tmp_path):
    """Buy Mon 11-23 -> settle Tue 12-01: 24,25,26,27,30,01 = 6 trading days."""
    m = _setup(tmp_path, [_position("600519")],
               quotes={"600519": [("2026-11-30", 10.0)]},
               trades=[("SELL", "600519", "2026-11-20T10:00:00", 100),
                       ("BUY", "600519", "2026-11-27T10:00:00", 100),
                       ("BUY", "600519", "2026-11-23T10:00:00", 900)])
    result = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    assert result["updated"] == 1
    assert _row(tmp_path / "m.db", "600519")["holding_days"] == 6


def test_holding_days_restart_after_a_full_exit(tmp_path):
    """BUY 11-20 / SELL 11-25 / BUY 12-01 => 0 on 12-01, not 11 days.

    The first-ever BUY is 11-20, so a MIN(BUY) implementation reads 7+; the
    current holding period starts at the re-entry on 12-01.
    """
    m = _setup(tmp_path, [_position("600519")],
               quotes={"600519": [("2026-11-30", 10.0)]},
               trades=[("BUY", "600519", "2026-11-20T10:00:00", 1000),
                       ("SELL", "600519", "2026-11-25T10:00:00", 1000),
                       ("BUY", "600519", "2026-12-01T10:00:00", 1000)])
    result = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    assert result["updated"] == 1
    row = _row(tmp_path / "m.db", "600519")
    assert row["holding_days"] == 0
    assert row["available_qty"] == 0.0             # bought today: T+1 locked


def test_holding_days_bought_on_settlement_day_is_zero(tmp_path):
    m = _setup(tmp_path, [_position("600519", holding_days=4)],
               quotes={"600519": [("2026-11-30", 10.0)]},
               trades=[("BUY", "600519", "2026-12-01T09:35:00", 1000)])
    assert position_maintenance.maintain(m, DATE, calendar=CALENDAR)["updated"] == 1
    row = _row(tmp_path / "m.db", "600519")
    assert row["holding_days"] == 0
    assert row["available_qty"] == 0.0             # same-day buy is not sellable


def test_holding_days_falls_back_when_trades_are_unreadable(tmp_path):
    """No ``sim_trades`` table: keep the stored holding_days (4) untouched."""
    m = _setup(tmp_path, [_position("600519", available_qty=200.0,
                                    holding_days=4)],
               quotes={"600519": [("2026-11-30", 10.0)]})
    m.execute("DROP TABLE sim_trades")
    m.commit()
    result = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    assert result["updated"] == 1
    assert result["holding_days_unavailable"] == "trades_unreadable"
    assert result["available_unavailable"] == "trades_unreadable"
    row = _row(tmp_path / "m.db", "600519")
    assert row["holding_days"] == 4
    assert row["available_qty"] == 200.0           # never unlock on no evidence


def test_holding_days_falls_back_when_calendar_raises(tmp_path):
    class BrokenCalendar:
        def trading_days_between(self, start, end):
            raise RuntimeError("calendar unreadable")

    m = _setup(tmp_path, [_position("600519", holding_days=3)],
               quotes={"600519": [("2026-11-30", 10.0)]},
               trades=[("BUY", "600519", "2026-11-23T10:00:00", 1000)])
    result = position_maintenance.maintain(
        m, DATE, calendar=BrokenCalendar())
    assert result["updated"] == 1
    assert "holding_days_unavailable" in result
    assert _row(tmp_path / "m.db", "600519")["holding_days"] == 3


def test_truncated_calendar_keeps_stored_holding_days(tmp_path):
    """Calendar ends 2026-12-31; trade_date 2027-01-06 would be truncated."""
    truncated = FakeCalendar([
        date(2026, 12, 18), date(2026, 12, 21), date(2026, 12, 22),
        date(2026, 12, 23), date(2026, 12, 24), date(2026, 12, 25),
        date(2026, 12, 28), date(2026, 12, 29), date(2026, 12, 30),
        date(2026, 12, 31),
    ])
    m = _setup(tmp_path, [_position("600519", holding_days=5)],
               quotes={"600519": [("2026-12-31", 10.0)]},
               trades=[("BUY", "600519", "2026-12-20T10:00:00", 1000)])
    result = position_maintenance.maintain(m, "2027-01-06", calendar=truncated)
    assert result["updated"] == 1
    assert result["holding_days_unavailable"] == "calendar_truncated"
    assert _row(tmp_path / "m.db", "600519")["holding_days"] == 5


def test_fallback_calendar_keeps_stored_holding_days(tmp_path):
    """A weekday-only fallback must not be used as a real session calendar."""
    fallback = FakeCalendar([
        date(2026, 11, 23), date(2026, 11, 24), date(2026, 11, 25),
        date(2026, 11, 26), date(2026, 11, 27), date(2026, 11, 30),
        date(2026, 12, 1),
    ])
    fallback.is_fallback = True
    m = _setup(tmp_path, [_position("600519", holding_days=5)],
               quotes={"600519": [("2026-11-30", 10.0)]},
               trades=[("BUY", "600519", "2026-11-23T10:00:00", 1000)])
    result = position_maintenance.maintain(m, DATE, calendar=fallback)
    assert result["updated"] == 1
    assert result["holding_days_unavailable"] == "calendar_fallback"
    assert _row(tmp_path / "m.db", "600519")["holding_days"] == 5


# ------------------------------------------------------------ availability ---

def test_same_day_buy_is_not_sellable_but_yesterdays_is(tmp_path):
    m = _setup(tmp_path, [
        _position("600519"),                    # bought today
        _position("000001", total_qty=700.0),   # bought yesterday
    ], quotes={"600519": [("2026-11-30", 10.0)],
               "000001": [("2026-11-30", 10.0)]},
       trades=[("BUY", "600519", "2026-12-01T09:35:00", 1000),
               ("BUY", "000001", "2026-11-30T10:00:00", 700)])
    result = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    assert result["updated"] == 2
    assert "available_unavailable" not in result
    assert _row(tmp_path / "m.db", "600519")["available_qty"] == 0.0
    assert _row(tmp_path / "m.db", "000001")["available_qty"] == 700.0


def test_inconsistent_same_day_buys_do_not_go_negative(tmp_path):
    """total 100 < today's BUY 150 (data anomaly): clamp at 0, never < 0."""
    m = _setup(tmp_path, [_position("600519", total_qty=100.0)],
               quotes={"600519": [("2026-11-30", 10.0)]},
               trades=[("BUY", "600519", "2026-12-01T09:35:00", 150)])
    assert position_maintenance.maintain(m, DATE, calendar=CALENDAR)["updated"] == 1
    assert _row(tmp_path / "m.db", "600519")["available_qty"] == 0.0


# ------------------------------------------------------------- unvalued row ---

def test_row_without_a_close_is_left_untouched(tmp_path):
    m = _setup(tmp_path, [
        _position("600519"),
        _position("600000", available_qty=25.0, current_price=7.5,
                  market_value=7500.0, unrealized_pnl=-2500.0,
                  holding_days=7, peak_price=9.0),
    ], quotes={"600519": [("2026-11-30", 12.0)],
               "600000": []})          # no price row for 600000 at all
    result = position_maintenance.maintain(m, DATE, calendar=CALENDAR)

    _counts(result, updated=1, unvalued=1, stock_daily=1)
    row = _row(tmp_path / "m.db", "600000")
    # Byte-identical to the fixture: not zeroed, not unlocked, not re-peaked.
    assert (row["available_qty"], row["current_price"], row["market_value"],
            row["unrealized_pnl"], row["holding_days"],
            row["peak_price"]) == (25.0, 7.5, 7500.0, -2500.0, 7, 9.0)


# --------------------------------------------------------- table preference ---

def test_qfq_is_used_when_stock_daily_is_absent(tmp_path):
    m = _setup(tmp_path, [_position("600519")],
               quotes={"600519": [("2026-11-30", 11.0)]},
               price_tables=("stock_daily_qfq",))
    result = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    _counts(result, updated=1, unvalued=0, qfq=1)
    assert _row(tmp_path / "m.db", "600519")["market_value"] == 11000.0


def test_qfq_falls_back_per_symbol_and_stock_daily_wins(tmp_path):
    """Per-row fallback: 600519 stock_daily 12.0 beats qfq 8.0; 000001 has
    only a qfq row and is valued (and unlocked) from it."""
    m = _setup(tmp_path, [_position("600519")],
               quotes={"600519": [("2026-11-30", 12.0)]})
    m.execute("CREATE TABLE stock_daily_qfq(code TEXT, date TEXT, close REAL,"
              " high REAL)")
    m.execute("INSERT INTO stock_daily_qfq VALUES('600519', '2026-11-30', 8.0,"
              " NULL)")
    m.execute("INSERT INTO stock_daily_qfq VALUES('000001', '2026-11-30', 9.0,"
              " NULL)")
    m.execute(
        "INSERT INTO sim_positions VALUES(9, 3, '000001', 500, 0, 10.0, 9.0,"
        " 4500.0, 0.0, 0.0, 0.0, 0, 0.0)")
    m.commit()

    result = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    _counts(result, updated=2, unvalued=0, stock_daily=1, qfq=1)
    row_600519 = _row(tmp_path / "m.db", "600519")
    assert row_600519["current_price"] == 12.0     # stock_daily wins
    row_000001 = _row(tmp_path / "m.db", "000001")
    assert row_000001["current_price"] == 9.0      # qfq fallback
    assert row_000001["available_qty"] == 500.0    # valued rows unlock


# ----------------------------------------------------------- fail closed ---

def test_unknown_schema_returns_error_and_writes_nothing(tmp_path):
    m = sqlite3.connect(tmp_path / "bad.db")
    m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT);
    -- peak_price deliberately missing (the pre-add_peak_price schema).
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty REAL, available_qty REAL, avg_cost REAL,
      current_price REAL, market_value REAL, unrealized_pnl REAL,
      holding_days INTEGER);
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL);
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper');
    INSERT INTO sim_positions VALUES(1, 3, '600519', 1000, 0, 10.0, 9.0,
      9000.0, 0.0, 0);
    INSERT INTO stock_daily VALUES('600519', '2026-11-30', 12.0);
    """)
    m.commit()
    before = [tuple(row) for row in m.execute("SELECT * FROM sim_positions")]

    result = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    m.commit()

    assert "error" in result
    assert "peak_price" in result["error"]
    assert [tuple(row) for row in m.execute("SELECT * FROM sim_positions")] == before


def test_missing_portfolio_is_an_error(tmp_path):
    m = _setup(tmp_path, [], quotes={})
    m.execute("DELETE FROM sim_portfolios")
    m.commit()
    result = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    assert "error" in result
    assert "agent_paper" in result["error"]


def test_no_price_table_is_an_error(tmp_path):
    m = _setup(tmp_path, [_position("600519")], price_tables=())
    result = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    assert "error" in result
    assert "price table" in result["error"]


def test_invalid_trade_date_is_an_error(tmp_path):
    m = _setup(tmp_path, [_position("600519")])
    assert "error" in position_maintenance.maintain(m, "not-a-date")
    assert "error" in position_maintenance.maintain(m, None)


# ------------------------------------------------------------ idempotency ---

def test_running_twice_changes_nothing(tmp_path):
    m = _setup(tmp_path, [
        _position("600519", peak_price=13.5),
        _position("000001", available_qty=300.0, holding_days=9,
                  peak_price=9.5),
    ], quotes={"600519": [("2026-11-30", 12.0)],
               "000001": [("2026-11-30", 10.5)]},
       trades=[("BUY", "600519", "2026-11-23T10:00:00", 1000)])

    first = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    m.commit()
    after_first = _dump(m)
    second = position_maintenance.maintain(m, DATE, calendar=CALENDAR)
    m.commit()

    assert first["updated"] == second["updated"] == 2
    assert _dump(m) == after_first


# ------------------------------------------------- settlement handler wiring ---

def _control_db(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    for module in (dl, ps, reg, risk_state, artifacts, blackboard):
        module.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)
    return c


def _settlement_msg(message_id, decision_id):
    return {"message_id": message_id, "trade_date": DATE,
            "from_agent": "chair", "to_agent": "settlement_officer",
            "kind": "request", "correlation_id": decision_id,
            "deadline_ts": NOW, "as_of": NOW, "source_event_ids": [],
            "payload": {}}


def test_settlement_maintains_before_the_snapshot_and_reports_counts(
        tmp_path, monkeypatch):
    c = _control_db(tmp_path)
    m = _setup(tmp_path, [_position("600519")])
    calls = []

    def spy_maintain(conn, trade_date, *, account="agent_paper", calendar=None):
        calls.append(("maintain", account))
        return {"updated": 1, "unvalued": 0, "account": account,
                "trade_date": str(trade_date),
                "price_sources": {"stock_daily": 1, "qfq": 0},
                "price_source": "stock_daily"}

    def spy_snapshot(conn, trade_date, account="agent_paper"):
        calls.append(("write_snapshot", account))
        return {"total_value": 123456.0}

    monkeypatch.setattr(position_maintenance, "maintain", spy_maintain)
    monkeypatch.setattr(org_handlers, "write_snapshot", spy_snapshot)
    # A non-default account proves the handler *passes* it on: if either call
    # fell back to write_snapshot's own default it would read "agent_paper".
    handler = org_handlers.Wave1Handlers(c, m, llm_fn=lambda task, ctx: ctx,
                                         snapshot_id="", account="audit_paper")

    aid = handler.settlement_officer(_settlement_msg("m-settlement", "dec-1"))

    # Order matters: NAV is computed from SUM(market_value), so the marked
    # positions must be written first.  Both calls see the handler account.
    assert calls == [("maintain", "audit_paper"),
                     ("write_snapshot", "audit_paper")]
    payload = json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?",
        (aid,)).fetchone()["payload_json"])
    assert payload["ok"] is True
    assert payload["nav"] == 123456.0
    assert payload["maintenance"]["updated"] == 1
    assert payload["maintenance"]["account"] == "audit_paper"
    assert payload["maintenance"]["price_source"] == "stock_daily"
    assert payload["maintenance_ok"] is True
    assert payload["maintenance_flags"] == []


def test_settlement_error_makes_reconciliation_not_ok(tmp_path, monkeypatch):
    """A missing schema is surfaced as ok=false; the snapshot still writes."""
    c = _control_db(tmp_path)
    m = _setup(tmp_path, [_position("600519")])
    monkeypatch.setattr(
        position_maintenance, "maintain",
        lambda *a, **k: {"error": "sim_positions missing columns: ['peak_price']"})
    handler = org_handlers.Wave1Handlers(c, m, llm_fn=lambda task, ctx: ctx,
                                         snapshot_id="")

    aid = handler.settlement_officer(
        _settlement_msg("m-settlement-2", "dec-2"))

    payload = json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?",
        (aid,)).fetchone()["payload_json"])
    assert payload["ok"] is False
    assert payload["maintenance_error"] == (
        "sim_positions missing columns: ['peak_price']")
    assert payload["maintenance"] == {"error": payload["maintenance_error"]}
    assert payload["maintenance_ok"] is False
    # NAV is still recorded (from stale values) so the day is not dropped.
    assert m.execute(
        "SELECT COUNT(*) FROM sim_daily_snapshots WHERE portfolio_id=3"
        " AND date=?", (DATE,)).fetchone()[0] == 1


# ----------------------------------------------- the exit the fix unblocks ---

def test_minus_20pct_position_becomes_a_stop_loss_candidate_after_maintain(
        tmp_path):
    m = _setup(tmp_path, [_position("600519", avg_cost=10.0)],
               quotes={"600519": [("2026-11-30", 8.0)]})

    # Negative control: the fill path leaves available_qty=0, so the exit scan
    # sees no sellable row -- this is exactly the measured bug.
    assert exit_candidate(m, "agent_paper", DATE) is None

    assert position_maintenance.maintain(m, DATE, calendar=CALENDAR)["updated"] == 1
    m.commit()

    candidate = exit_candidate(m, "agent_paper", DATE)
    assert candidate is not None
    assert candidate["symbol"] == "600519"
    assert candidate["rule"] == "stop_loss"    # 8.0 / 10.0 - 1 = -20%
    assert candidate["available_qty"] == 1000
    assert candidate["price"] == 8.0
