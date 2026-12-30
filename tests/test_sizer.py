"""Deterministic sizer: spec §2.1 caps on a temp paper portfolio.

Every cap is asserted in both directions where it is the binding constraint
(one more lot would break it), so a sizer that ignores the cap cannot pass:

* 10% NAV per symbol, including an add to an existing holding;
* 20% NAV cash floor after a BUY (with the 0.1% fee buffer);
* at most 3 *new* positions per trade date (an add is not a new position);
* a SELL is the full available quantity, lots of 100 except a sub-lot odd-lot
  exit;
* no price / unknown account / unknown symbol return 0 with a reason.

``size_order`` itself is read-only; the tests also assert the tables are
byte-identical after sizing.
"""
from __future__ import annotations

import sqlite3

import pytest

from src.agent import sizer

DATE = "2026-12-01"


def _control() -> sqlite3.Connection:
    """The control DB is accepted for interface symmetry; the sizer never reads it."""
    return sqlite3.connect(":memory:")


def _market(*, cash: float = 100000.0, positions=(), trades=(), daily=(),
            bars=()) -> sqlite3.Connection:
    m = sqlite3.connect(":memory:")
    m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL,
      initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty REAL, available_qty REAL, avg_cost REAL,
      current_price REAL, market_value REAL);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, quantity REAL, price REAL, executed_at TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, cash REAL, positions_value REAL, daily_pnl REAL,
      cumulative_pnl REAL, daily_return REAL, cumulative_return REAL,
      num_positions INTEGER, num_trades_today INTEGER,
      PRIMARY KEY(portfolio_id, date));
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL, amount REAL);
    CREATE TABLE minute_bars(code TEXT, timestamp TEXT, close REAL);
    """)
    m.execute("INSERT INTO sim_portfolios VALUES(1,'agent_paper',?,100000.0)",
              (cash,))
    for i, p in enumerate(positions, start=1):
        m.execute(
            "INSERT INTO sim_positions VALUES(?,1,?,?,?,?,?,?)",
            (i, p["symbol"], p["total_qty"],
             p.get("available_qty", p["total_qty"]), p.get("avg_cost"),
             p.get("current_price"), p.get("market_value")))
    for i, t in enumerate(trades, start=1):
        m.execute(
            "INSERT INTO sim_trades VALUES(?,1,?,?,?,?,?)",
            (i, t["symbol"], t["direction"], t.get("quantity", 100),
             t.get("price", 10.0), t["executed_at"]))
    for row in daily:
        m.execute("INSERT INTO stock_daily VALUES(?,?,?,NULL)", row)
    for row in bars:
        m.execute("INSERT INTO minute_bars VALUES(?,?,?)", row)
    m.commit()
    return m


def _buy(m, *, symbol="600000", price=10.0, confidence=0.6,
         requested=None, trade_date=DATE):
    return sizer.size_order_with_reason(
        _control(), m, account="agent_paper", symbol=symbol, side="BUY",
        price=price, confidence=confidence, trade_date=trade_date,
        requested_qty=requested)


def _sell(m, *, symbol="600000", price=10.0, trade_date=DATE, requested=None):
    return sizer.size_order_with_reason(
        _control(), m, account="agent_paper", symbol=symbol, side="SELL",
        price=price, confidence=0.5, trade_date=trade_date,
        requested_qty=requested)


# ------------------------------------------------------------ BUY caps -----

def test_buy_caps_a_new_symbol_at_ten_percent_nav():
    m = _market()  # NAV 100k, price 10
    assert _buy(m) == (1000, "")
    # Bidirectional: the next lot (1100 sh = 11k) would breach the 10% cap.
    assert (1000 + 100) * 10.0 > 0.10 * 100000


def test_buy_keeps_twenty_percent_nav_in_cash():
    # cash 25k + a 75k position => NAV 100k; the cash floor binds, not the cap.
    m = _market(cash=25000.0,
                positions=[{"symbol": "600519", "total_qty": 1000,
                            "market_value": 75000.0}])
    qty, why = _buy(m, symbol="600000")
    assert (qty, why) == (400, "")
    assert 25000 - qty * 10.0 >= 0.20 * 100000          # floor respected
    # Bidirectional: one more lot breaches 20k even with fees ignored.
    assert 25000 - (qty + 100) * 10.0 * 1.001 < 0.20 * 100000


def test_existing_position_counts_toward_the_symbol_cap():
    # cash 94k + 600 sh * 10 = 6k => NAV 100k; cap 10k, room 4k => 400.
    m = _market(cash=94000.0,
                positions=[{"symbol": "600000", "total_qty": 600,
                            "market_value": 6000.0}])
    assert _buy(m, symbol="600000") == (400, "")


def test_three_new_positions_today_block_a_fourth():
    trades = [{"symbol": s, "direction": "BUY",
               "executed_at": f"{DATE} 09:35:00"}
              for s in ("600000", "600519", "600036")]
    m = _market(trades=trades)
    assert _buy(m, symbol="601318") == (0, "max_new_positions")


def test_two_new_positions_today_allow_a_third():
    """Positive control for the max-new-positions gate (not a constant 0)."""
    trades = [{"symbol": s, "direction": "BUY",
               "executed_at": f"{DATE} 09:35:00"}
              for s in ("600000", "600519")]
    m = _market(trades=trades)
    assert _buy(m, symbol="601318") == (1000, "")


def test_an_add_is_not_a_new_position():
    """The daily cap counts *new* symbols; adding to a held symbol is allowed."""
    trades = [{"symbol": s, "direction": "BUY",
               "executed_at": f"{DATE} 09:35:00"}
              for s in ("600000", "600519", "600036")]
    m = _market(trades=trades,
                positions=[{"symbol": "601318", "total_qty": 100,
                            "market_value": 1000.0}])
    assert _buy(m, symbol="601318") == (900, "")


def test_sell_trades_do_not_count_as_new_positions():
    trades = [{"symbol": s, "direction": "SELL",
               "executed_at": f"{DATE} 09:35:00"}
              for s in ("600000", "600519", "600036")]
    m = _market(trades=trades)
    assert _buy(m, symbol="601318") == (1000, "")


def test_trades_from_another_date_do_not_count():
    trades = [{"symbol": s, "direction": "BUY",
               "executed_at": "2026-11-30 09:35:00"}
              for s in ("600000", "600519", "600036")]
    m = _market(trades=trades)
    assert _buy(m, symbol="601318") == (1000, "")


def test_null_market_value_falls_back_to_price_times_qty():
    # NAV = 50k cash + 1000 * 50 = 100k => cap 10k => 1000 shares at 10.
    m = _market(cash=50000.0,
                positions=[{"symbol": "600519", "total_qty": 1000,
                            "current_price": 50.0}])  # market_value NULL
    assert _buy(m) == (1000, "")
    # If the NULL were read as 0, NAV would be 50k and the answer 500.
    assert _buy(m)[0] != 500


def test_confidence_does_not_scale_the_cap():
    m = _market()
    assert _buy(m, confidence=0.1)[0] == _buy(m, confidence=0.9)[0] == 1000


# ------------------------------------------- requested quantity as ceiling --

def test_requested_buy_is_capped_by_the_symbol_cap():
    """requested 5000 at price 10 / NAV 100k => the 10% cap, 1000, wins."""
    assert _buy(_market(), requested=5000) == (1000, "")


def test_requested_buy_below_the_cap_is_respected():
    assert _buy(_market(), requested=300) == (300, "")


def test_requested_buy_is_rounded_down_to_a_lot():
    assert _buy(_market(), requested=150) == (100, "")


def test_requested_buy_below_one_lot_returns_zero():
    assert _buy(_market(), requested=50) == (0, "below_lot")


def test_requested_buy_is_capped_by_the_cash_floor():
    # cash 25k / NAV 100k: the floor allows 400 even though 1000 is requested.
    m = _market(cash=25000.0,
                positions=[{"symbol": "600519", "total_qty": 1000,
                            "market_value": 75000.0}])
    assert _buy(m, requested=1000) == (400, "")


def test_requested_sell_is_capped_by_available():
    m = _market(positions=[{"symbol": "600000", "total_qty": 500,
                            "available_qty": 500, "market_value": 5000.0}])
    assert _sell(m, requested=5000) == (500, "")
    assert _sell(m, requested=200) == (200, "")


def test_requested_sell_is_rounded_and_odd_lot_only_on_full_exit():
    m = _market(positions=[{"symbol": "600000", "total_qty": 500,
                            "available_qty": 500, "market_value": 5000.0}])
    assert _sell(m, requested=50) == (0, "below_lot")   # partial odd lot
    sub_lot = _market(positions=[{"symbol": "600000", "total_qty": 50,
                                  "available_qty": 50, "market_value": 500.0}])
    assert _sell(sub_lot, requested=100) == (50, "")     # full odd-lot exit


@pytest.mark.parametrize("requested", [0, -100, "abc", True])
def test_bad_requested_quantity_returns_zero(requested):
    assert _buy(_market(), requested=requested) == (0, "bad_requested_qty")


@pytest.mark.parametrize("confidence", [1.5, -0.1, "abc", True])
def test_bad_confidence_returns_zero(confidence):
    assert _buy(_market(), confidence=confidence) == (0, "bad_confidence")


# ------------------------------------------------- unknown inputs ----------

def test_unknown_positions_schema_fails_closed():
    """No trades schema and no opened_at: the daily count is unknown, not 0."""
    m = _market()
    m.execute("ALTER TABLE sim_trades DROP COLUMN direction")
    m.execute("ALTER TABLE sim_trades DROP COLUMN symbol")
    m.commit()
    assert _buy(m, symbol="601318") == (0, "unknown_positions_schema")
    # Positive control: with the schema present, the same call sizes normally.
    assert _buy(_market(), symbol="601318") == (1000, "")


def test_unknown_nav_fails_closed_instead_of_understating():
    """A holding with NULL market_value and no price would understate NAV."""
    m = _market(cash=50000.0,
                positions=[{"symbol": "600519", "total_qty": 1000}])
    assert _buy(m) == (0, "unknown_nav")
    # With avg_cost the NAV is knowable again (100k => 1000 shares).
    valued = _market(cash=50000.0,
                     positions=[{"symbol": "600519", "total_qty": 1000,
                                 "avg_cost": 50.0}])
    assert _buy(valued) == (1000, "")


def test_zero_cash_reports_cash_floor_not_symbol_cap():
    """Both caps bind at 0; the cash floor is the one reported."""
    m = _market(cash=15000.0,
                positions=[{"symbol": "600519", "total_qty": 1000,
                            "market_value": 85000.0}])
    assert _buy(m) == (0, "cash_floor")


def test_symbol_cap_is_reported_when_cash_is_ample():
    m = _market(cash=100000.0,
                positions=[{"symbol": "600000", "total_qty": 1100,
                            "market_value": 11000.0}])
    assert _buy(m, symbol="600000") == (0, "symbol_cap")


# ------------------------------------------------------------- SELL path ---

@pytest.mark.parametrize("available,expected", [
    (800, 800),    # exact lots
    (850, 800),    # rounded down to a lot
    (50, 50),      # sub-lot => odd-lot full exit
    (1000, 1000),
])
def test_sell_uses_the_full_available_quantity(available, expected):
    m = _market(positions=[{"symbol": "600000", "total_qty": 1000,
                            "available_qty": available,
                            "market_value": 10000.0}])
    assert _sell(m) == (expected, "")


def test_sell_without_a_position_returns_zero():
    assert _sell(_market()) == (0, "no_position")


def test_sell_with_nothing_available_returns_zero():
    """T+1: shares bought today are not sellable, so the size is 0."""
    m = _market(positions=[{"symbol": "600000", "total_qty": 1000,
                            "available_qty": 0, "market_value": 10000.0}])
    assert _sell(m) == (0, "no_available")


# ------------------------------------------------------ zero-size reasons ---

@pytest.mark.parametrize("price", [None, 0, 0.0, -5, float("nan"),
                                   float("inf"), "abc", True])
def test_no_price_returns_zero(price):
    assert _buy(_market(), price=price) == (0, "no_price")


def test_unknown_account_returns_zero():
    m = _market()
    assert sizer.size_order_with_reason(
        _control(), m, account="no_such_account", symbol="600000", side="BUY",
        price=10.0, confidence=0.6, trade_date=DATE) == (0, "unknown_account")


@pytest.mark.parametrize("symbol,side,reason", [
    ("", "BUY", "no_symbol"),
    ("600000", "HOLD", "bad_side"),
])
def test_malformed_requests_return_zero(symbol, side, reason):
    assert sizer.size_order_with_reason(
        _control(), _market(), account="agent_paper", symbol=symbol, side=side,
        price=10.0, confidence=0.6, trade_date=DATE) == (0, reason)


def test_size_order_returns_the_int_contract():
    m = _market()
    qty = sizer.size_order(_control(), m, account="agent_paper",
                           symbol="600000", side="BUY", price=10.0,
                           confidence=0.6, trade_date=DATE)
    assert qty == 1000 and isinstance(qty, int)


# ------------------------------------------------------- read-only ---------

def test_sizing_is_deterministic_and_read_only():
    m = _market(cash=94000.0,
                positions=[{"symbol": "600000", "total_qty": 600,
                            "market_value": 6000.0}])
    snapshot = {
        "cash": m.execute("SELECT cash FROM sim_portfolios").fetchone()[0],
        "positions": m.execute("SELECT * FROM sim_positions").fetchall(),
        "trades": m.execute("SELECT * FROM sim_trades").fetchall(),
    }
    first = _buy(m, symbol="600000")
    second = _buy(m, symbol="600000")
    assert first == second == (400, "")
    assert m.execute("SELECT cash FROM sim_portfolios").fetchone()[0] == snapshot["cash"]
    assert m.execute("SELECT * FROM sim_positions").fetchall() == snapshot["positions"]
    assert m.execute("SELECT * FROM sim_trades").fetchall() == snapshot["trades"]


# ------------------------------------------------------- price discovery ---

def test_resolve_price_prefers_the_plan_price():
    m = _market(daily=[("600000", "2026-11-28", 10.0)])
    assert sizer.resolve_price(m, "600000", DATE, 12.5, None) == 12.5


def test_resolve_price_uses_the_latest_close_at_or_before_the_date():
    m = _market(daily=[("600000", "2026-11-27", 9.0),
                       ("600000", "2026-11-28", 10.0),
                       ("600000", "2026-12-02", 99.0)])  # future: excluded (PIT)
    assert sizer.resolve_price(m, "600000", DATE) == 10.0


def test_resolve_price_falls_back_to_minute_bars():
    m = _market(bars=[("600000", "2026-12-01T09:31:00", 11.0)])
    assert sizer.resolve_price(m, "600000", DATE) == 11.0


def test_resolve_price_returns_none_without_a_row():
    m = _market(daily=[("600519", "2026-11-28", 10.0)])
    assert sizer.resolve_price(m, "600000", DATE) is None
    assert sizer.resolve_price(m, "", DATE) is None
