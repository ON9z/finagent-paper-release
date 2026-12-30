"""P5: the org sidecar's explicit live switch (`--live` + `--confirm-live`).

The sidecar stays **shadow by default**. `--live` closes the shadow path for
exactly one run and only when:

* `--confirm-live <trade_date>` equals the run's *resolved* trade date, and
* the account's risk state is `NORMAL`.

A refusal exits 2 and dispatches nothing. A live summary carries `"live": true`
(and, with `--notify`, so does the alert); no new event type is written and
`clean` keeps its shadow meaning.

Every test here uses temporary DBs. The gateway is monkeypatched only where the
assertion is *what the handler passed it*; the real `submit_signal` guard for a
missing `market_conn` is exercised separately.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime

import pytest

from scripts import agent_org_daily as sidecar
from src.agent import (agent_registry as reg, decision_ledger as dl,
                       gateway_adapter, kill_switch, org_handlers,
                       pit_snapshot as ps, risk_state)

DATE = "2026-12-01"
# In-window local clock for the decision sync (13:30-15:30). The sidecar
# refuses to start outside its sync window, so the suite pins its clock.
NOW = "2026-12-01T14:45:00"
# The same instant as a tz-aware ISO string: the gateway's PIT freshness check
# requires a timezone, and the quote-age rule compares it to the bar stamps.
FIXED_CLOCK = datetime(2026, 12, 1, 14, 45).astimezone().isoformat()
# The fixture bar stamp (local naive, the collector's spelling).
BAR_STAMP = "2026-12-01T14:45:00"


@pytest.fixture(autouse=True)
def _frozen_sidecar_clock(monkeypatch):
    """Every test reads one fixed local 14:45 clock (deterministic on any day).

    The CLI cannot pin a live clock (``--live`` + ``--now`` is refused), so the
    suite replaces the sidecar's clock source instead. Bars are stamped with
    the same instant (``BAR_STAMP``).
    """
    monkeypatch.setattr(sidecar, "_now_clock", lambda: FIXED_CLOCK)


# ----------------------------------------------------------------- setup ----

def _conn(path):
    c = sqlite3.connect(str(path))
    c.row_factory = sqlite3.Row
    return c


def _make_market_db(path):
    """Paper portfolio + the rows P2's pretrade/data-health gates require."""
    c = sqlite3.connect(str(path))
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT,
      cash REAL, initial_capital REAL);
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
    CREATE TABLE stock_daily(code TEXT, date TEXT, open REAL, high REAL,
      low REAL, close REAL, pre_close REAL, volume INTEGER, amount REAL,
      limit_up REAL, limit_down REAL);
    INSERT INTO stock_daily VALUES('600000', '2026-12-01', 9.0, 9.2, 8.8, 9.0,
      9.0, 1000000, 9.0e6, 9.9, 8.1);
    CREATE TABLE stocks(code TEXT PRIMARY KEY, name TEXT, market TEXT,
      is_st INTEGER);
    INSERT INTO stocks VALUES('600000', 'PFYH', 'SH', 0);
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 100000.0, 100000.0);
    INSERT INTO sim_positions VALUES(1, 3, '600000', 1000, 800, 0.0);
    """)
    c.executemany(
        "INSERT INTO stock_daily VALUES(?, '2026-12-01', 10, 10, 10, 10, 10,"
        " 1000, 1.0e4, 11, 9)",
        [(f"S{i:05d}",) for i in range(1, 121)])
    c.executemany("INSERT INTO stocks VALUES(?, ?, 'SH', 0)",
                  [(f"S{i:05d}", f"S{i}") for i in range(1, 1101)])
    c.commit()
    c.close()


def _make_minute_bars_db(path, stamp=BAR_STAMP):
    """A bar on the frozen clock: gateway freshness and quote age both hold.

    The stamp is fixed (not ``datetime.now()``) so the suite passes on any
    calendar day; it is the same instant as ``FIXED_CLOCK`` (local 14:45).
    """
    c = sqlite3.connect(str(path))
    c.execute("CREATE TABLE minute_bars(code TEXT, timestamp TEXT, close REAL,"
              " volume REAL, PRIMARY KEY(code, timestamp))")
    # The bar must sit inside the day's limit band (daily close 9.0, limits
    # 9.9/8.1): live now fills at the bar price, not the daily close.
    c.execute("INSERT INTO minute_bars VALUES('600000', ?, 9.0, 1000000)",
              (stamp,))
    c.commit()
    c.close()


def _make_live_market_db(path):
    """Full paper-portfolio schema: the sqlite ``PaperBroker`` fills and writes.

    The minimal fixture in ``_make_market_db`` has only the columns the shadow
    path reads; a real fill INSERTs into ``sim_orders``/``sim_trades`` and
    UPDATEs ``sim_positions.avg_cost``/``current_price``, so the live end-to-end
    test needs the production column set.
    """
    c = sqlite3.connect(str(path))
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL,
      initial_capital REAL, commission_rate REAL, min_commission REAL,
      stamp_tax_rate REAL, is_active INTEGER);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER, avg_cost REAL,
      current_price REAL, market_value REAL, unrealized_pnl REAL,
      realized_pnl REAL, total_dividend REAL, holding_days INTEGER);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, order_id INTEGER,
      portfolio_id INTEGER, symbol TEXT, direction TEXT, quantity INTEGER,
      price REAL, amount REAL, commission REAL, stamp_tax REAL,
      transfer_fee REAL, total_cost REAL, executed_at TEXT);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, order_type TEXT, quantity INTEGER,
      limit_price REAL, status TEXT, reason TEXT, notes TEXT, signal_id INTEGER,
      strategy_id INTEGER, placed_at TEXT, decision_id TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, cash REAL, positions_value REAL, daily_pnl REAL,
      cumulative_pnl REAL, daily_return REAL, cumulative_return REAL,
      num_positions INTEGER, num_trades_today INTEGER,
      PRIMARY KEY(portfolio_id, date));
    CREATE TABLE stock_daily(code TEXT, date TEXT, open REAL, high REAL,
      low REAL, close REAL, pre_close REAL, volume INTEGER, amount REAL,
      limit_up REAL, limit_down REAL);
    INSERT INTO stock_daily VALUES('600000', '2026-12-01', 9.0, 9.2, 8.8, 9.0,
      9.0, 1000000, 9.0e6, 9.9, 8.1);
    CREATE TABLE stocks(code TEXT PRIMARY KEY, name TEXT, market TEXT,
      is_st INTEGER);
    INSERT INTO stocks VALUES('600000', 'PFYH', 'SH', 0);
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 100000.0, 100000.0,
      0.00025, 5.0, 0.0005, 1);
    INSERT INTO sim_positions VALUES(1, 3, '600000', 1000, 1000, 8.5, 9.0,
      9000.0, 500.0, 0.0, 0.0, 3);
    """)
    c.executemany(
        "INSERT INTO stock_daily VALUES(?, '2026-12-01', 10, 10, 10, 10, 10,"
        " 1000, 1.0e4, 11, 9)",
        [(f"S{i:05d}",) for i in range(1, 121)])
    c.executemany("INSERT INTO stocks VALUES(?, ?, 'SH', 0)",
                  [(f"S{i:05d}", f"S{i}") for i in range(1, 1101)])
    c.commit()
    c.close()


def _make_control_db(path):
    c = _conn(path)
    reg.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)
    # The live-start kill switch reads both feed watermarks before any schema
    # init, so the fixture pre-registers them fresh at the frozen 14:45 clock;
    # stale-source tests age one of them.
    ps.init_schema(c)
    ps.register_data_snapshot(
        c, "minute_bars", FIXED_CLOCK, "ref:bars", now=FIXED_CLOCK)
    ps.register_data_snapshot(
        c, "daemon_signal", FIXED_CLOCK, "ref:daemon", now=FIXED_CLOCK)
    c.close()


@pytest.fixture
def dbs(tmp_path):
    control = tmp_path / "control.db"
    market = tmp_path / "market.db"
    bars = tmp_path / "minute_bars.db"
    _make_control_db(control)
    _make_market_db(market)
    _make_minute_bars_db(bars)
    return control, market, bars


def _argv(control, market, bars, *extra):
    # No ``--now``: the frozen clock fixture supplies it, and the CLI refuses
    # ``--now`` together with ``--live``.
    return ["--sync", "decision", "--date", DATE,
            "--control-db", str(control), "--market-db", str(market),
            "--minute-bars-db", str(bars), *extra]


def _run(control, market, bars, **kwargs):
    kwargs.setdefault("now", NOW)
    trade_date = kwargs.pop("trade_date", DATE)
    return sidecar.run(
        sync="decision", trade_date=trade_date, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), **kwargs)


def _spy_gateway(monkeypatch, seen):
    """Record what execution_trader passes to the gateway; never submit."""
    def fake_submit(conn, **kwargs):
        seen.append(kwargs)
        return gateway_adapter.OrderResult(False, "REJECTED", "", "live_spy")
    monkeypatch.setattr(gateway_adapter, "submit_signal", fake_submit)
    return fake_submit


def _event_types(control):
    c = _conn(control)
    try:
        return {r[0] for r in c.execute("SELECT DISTINCT event_type FROM agent_events")}
    finally:
        c.close()


def _event_count(control, event_type):
    c = _conn(control)
    try:
        return c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type=?",
                         (event_type,)).fetchone()[0]
    finally:
        c.close()


def _event_count_or_zero(control, event_type):
    """A pre-schema refusal never created ``agent_events``; that is 0 events."""
    try:
        return _event_count(control, event_type)
    except sqlite3.OperationalError:
        return 0


def _agenda_rows(control):
    """Rows in ``org_agenda`` for DATE; 0 when the schema was never created."""
    c = _conn(control)
    try:
        try:
            return c.execute(
                "SELECT COUNT(*) FROM org_agenda WHERE trade_date=?",
                (DATE,)).fetchone()[0]
        except sqlite3.OperationalError:
            return 0
    finally:
        c.close()


def _db_state(path):
    """Every table and its row count; used to prove a refusal wrote nothing."""
    c = _conn(path)
    try:
        tables = [r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        return {name: c.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
                for name in tables}
    finally:
        c.close()


# ---------------------------------------------------------- default path ----

def test_default_run_stays_shadow_and_has_no_live_key(dbs, monkeypatch):
    """Without --live the call is byte-for-byte the old one: shadow=True."""
    control, market, bars = dbs
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    summary = _run(control, market, bars)

    assert summary["ok"] is True and summary["clean"] is True
    assert "live" not in summary
    assert len(seen) == 1
    assert seen[0]["shadow"] is True
    assert seen[0]["market_conn"] is not None


def test_parser_defaults_live_off():
    args = sidecar._build_parser().parse_args(["--sync", "decision"])
    assert args.live is False and args.confirm_live is None
    args = sidecar._build_parser().parse_args(
        ["--sync", "decision", "--live", "--confirm-live", DATE])
    assert args.live is True and args.confirm_live == DATE


def test_wave1_handlers_default_to_shadow():
    handler = org_handlers.Wave1Handlers(sqlite3.connect(":memory:"), None)
    assert handler.shadow is True
    assert org_handlers.Wave1Handlers(
        sqlite3.connect(":memory:"), None, shadow=False).shadow is False


# ------------------------------------------------------------- refusals ----

def test_live_without_confirm_exits_2_and_dispatches_nothing(
        dbs, monkeypatch, capsys):
    control, market, bars = dbs
    calls: list[dict] = []
    monkeypatch.setattr(sidecar, "run", lambda **kw: calls.append(kw) or {})

    rc = sidecar.main(_argv(control, market, bars, "--live"))

    assert rc == 2
    assert calls == []  # run() was never reached
    captured = capsys.readouterr()
    assert "confirm-live" in captured.err
    payload = json.loads(captured.out.strip().splitlines()[-1])
    assert payload["ok"] is False and "confirm-live" in payload["error"]
    # Not even a control schema was created.
    c = _conn(control)
    try:
        tables = {r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        c.close()
    assert "org_agenda" not in tables


def test_live_with_now_is_refused(dbs, capsys, monkeypatch):
    """Live guards must read the wall clock; --now is shadow/diagnostic only."""
    control, market, bars = dbs
    calls: list[dict] = []
    monkeypatch.setattr(sidecar, "run", lambda **kw: calls.append(kw) or {})

    rc = sidecar.main(_argv(control, market, bars, "--now", NOW,
                            "--live", "--confirm-live", DATE))

    assert rc == 2
    assert calls == []  # run() was never reached
    captured = capsys.readouterr()
    assert "now_not_allowed_live" in captured.err
    payload = json.loads(captured.out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert payload["note"] == "now_not_allowed_live"
    assert "now_not_allowed_live" in payload["error"]
    assert _agenda_rows(control) == 0


def test_live_with_a_mismatched_confirm_date_exits_2(dbs, capsys):
    control, market, bars = dbs
    rc = sidecar.main(_argv(control, market, bars,
                            "--live", "--confirm-live", "2026-11-30"))

    assert rc == 2
    captured = capsys.readouterr()
    assert "does not match the run trade date" in captured.err
    assert json.loads(captured.out.strip().splitlines()[-1])["ok"] is False
    assert _agenda_rows(control) == 0


def test_run_directly_refuses_live_without_confirm(dbs):
    control, market, bars = dbs
    with pytest.raises(sidecar.SidecarError, match="confirm-live"):
        _run(control, market, bars, live=True)
    with pytest.raises(sidecar.SidecarError, match="does not match"):
        _run(control, market, bars, live=True, confirm_live="2026-11-30")


def test_live_on_a_degraded_account_exits_2_before_any_side_effect(dbs, capsys):
    control, market, bars = dbs
    c = _conn(control)
    try:
        dl.init_schema(c)
        risk_state.init_schema(c)
        risk_state.set_state(
            c, risk_state.RiskState.REDUCE_ONLY, "drill", "human")
    finally:
        c.close()
    before = _db_state(control)

    rc = sidecar.main(_argv(control, market, bars,
                            "--live", "--confirm-live", DATE))

    assert rc == 2
    captured = capsys.readouterr()
    payload = json.loads(captured.out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert "risk state" in payload["error"] and "REDUCE_ONLY" in payload["error"]
    # The refusal is on stderr too, and it happened before _init_schemas:
    # no table was created and no row (event/agenda/turn) was written.
    assert "risk state" in captured.err and "REDUCE_ONLY" in captured.err
    assert _db_state(control) == before
    assert "org_agenda" not in before


def test_live_on_a_completed_shadow_sync_exits_2(live_dbs, capsys):
    """A finished (shadow) sync must not be re-labelled as a live day."""
    control, market, bars = live_dbs
    first = _run(control, market, bars)  # shadow run: the sync completes
    assert first["ok"] is True
    assert _event_count(control, "OrderSubmitted") == 1
    assert _event_count(control, "OrderFilled") == 0
    before = _db_state(control)

    rc = sidecar.main(_argv(control, market, bars, "--live",
                            "--confirm-live", DATE))

    assert rc == 2
    captured = capsys.readouterr()
    payload = json.loads(captured.out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert "already completed (shadow)" in payload["error"]
    assert "already completed (shadow)" in captured.err
    # The refusal wrote nothing and did not submit a live order.
    assert _db_state(control) == before
    assert _event_count(control, "OrderFilled") == 0


def test_live_completed_sync_refuses_before_creating_any_schema(tmp_path, capsys):
    """A fresh DB with only a recorded done sync: refuse with zero schema writes."""
    control = tmp_path / "control.db"
    market = tmp_path / "market.db"
    bars = tmp_path / "minute_bars.db"
    _make_live_market_db(market)
    _make_minute_bars_db(bars)
    c = sqlite3.connect(str(control))
    c.execute(
        "CREATE TABLE org_agenda (trade_date TEXT NOT NULL, sync TEXT NOT NULL,"
        " step_no INTEGER NOT NULL, agent TEXT NOT NULL,"
        " depends_on TEXT NOT NULL DEFAULT '',"
        " status TEXT NOT NULL DEFAULT 'pending', updated_at TEXT NOT NULL,"
        " PRIMARY KEY(trade_date, sync, step_no))")
    for step_no, step in enumerate(sidecar._sync_steps("decision", True)):
        c.execute("INSERT INTO org_agenda VALUES(?,?,?,?,?,'done',?)",
                  (DATE, "decision", step_no, step["agent"], "",
                   f"{DATE}T00:00:00Z"))
    c.commit()
    c.close()
    before = _db_state(control)
    assert set(before) == {"org_agenda"}

    rc = sidecar.main(_argv(control, market, bars, "--live",
                            "--confirm-live", DATE))

    assert rc == 2
    captured = capsys.readouterr()
    assert "already completed (shadow)" in captured.err
    # The refusal preceded _init_schemas: only the pre-existing org_agenda
    # table exists, and it was not touched.
    assert _db_state(control) == before


def test_live_still_refuses_any_other_account(dbs, capsys):
    control, market, bars = dbs
    rc = sidecar.main(_argv(control, market, bars,
                            "--live", "--confirm-live", DATE,
                            "--account", "portfolio_2"))

    assert rc == 2
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert "only 'agent_paper' is routed" in payload["error"]


def test_confirm_without_live_is_ignored_with_a_warning(dbs, capsys):
    control, market, bars = dbs
    rc = sidecar.main(_argv(control, market, bars,
                            "--confirm-live", DATE))

    assert rc == 0
    captured = capsys.readouterr()
    assert "ignored without --live" in captured.err
    payload = json.loads(captured.out.strip().splitlines()[-1])
    assert payload["ok"] is True
    assert "live" not in payload


def test_gateway_still_requires_market_conn_when_shadow_is_off(tmp_path):
    """The existing fail-closed guard is not bypassed by the new switch."""
    c = sqlite3.connect(tmp_path / "c.db")
    try:
        with pytest.raises(ValueError, match="market_conn is required"):
            gateway_adapter.submit_signal(
                c,
                intent_kwargs={"decision_id": "d", "account": "agent_paper",
                               "symbol": "600000", "side": "BUY",
                               "quantity": 100, "snapshot_id": "s"},
                shadow=False, portfolio_loader=lambda account: None,
                market_conn=None)
    finally:
        c.close()


# -------------------------------------------------------- live positive ----

def test_live_run_reports_live_and_passes_shadow_false(dbs, monkeypatch):
    """Positive control: temp DBs + a spy at the gateway boundary."""
    control, market, bars = dbs
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    summary = _run(control, market, bars, live=True, confirm_live=DATE)

    assert summary["ok"] is True
    # clean's meaning is unchanged: it is about the org/LLM, not the broker.
    assert summary["clean"] is True
    assert summary["live"] is True and summary["executed"] is True
    assert len(seen) == 1
    assert seen[0]["shadow"] is False
    assert seen[0]["market_conn"] is not None
    # No new event type: the switch lives in the summary, not in the ledger.
    assert "RiskStateChanged" not in _event_types(control)


def test_live_notify_alert_carries_live_true(dbs, monkeypatch):
    control, market, bars = dbs
    _spy_gateway(monkeypatch, [])
    alerted: list[dict] = []
    marker = {"sent": True, "ok": True, "title": "T", "reasons": [], "error": ""}

    def fake_send(summary, already_sent=()):
        alerted.append(dict(summary))
        return dict(marker)

    monkeypatch.setattr(sidecar.org_alerts, "send", fake_send)

    summary = _run(control, market, bars, live=True, confirm_live=DATE,
                   notify=True)

    assert alerted and alerted[0]["live"] is True
    assert summary["alert"]["live"] is True


class _ClosedCalendar:
    """No trading day, no cache, no network; the range is wide enough to judge.

    ``_trading_dates`` matters for live: a calendar whose loaded range is
    unknown would make the live range guard refuse as ``calendar_out_of_range``
    instead of reaching the (legitimate) not-a-trading-day skip.
    """

    is_fallback = False
    _trading_dates = [date(2000, 1, 1), date(2100, 12, 31)]

    def is_trading_day(self, day):
        return False


def test_live_summary_still_marks_a_skipped_day(dbs):
    control, market, bars = dbs
    summary = _run(control, market, bars, live=True, confirm_live=DATE,
                   calendar=_ClosedCalendar())

    assert summary["ok"] is True
    assert summary["clean"] is False
    assert summary["note"] == "not_a_trading_day"
    # The switch was on, but nothing executed: a consumer must not read this
    # skipped day as a live run.
    assert summary["live"] is True
    assert summary["executed"] is False
    assert summary["steps"]["total"] == 0


class _RangeCalendar:
    """A loaded calendar range; dates outside it are unknown, not holidays."""

    is_fallback = False

    def __init__(self, start, end):
        self._trading_dates = [start, end]

    def is_trading_day(self, day):
        return self._trading_dates[0] <= day <= self._trading_dates[1]


class _FallbackCalendar(_RangeCalendar):
    """Weekday-only fallback: it cannot judge a holiday."""

    is_fallback = True


def test_live_refuses_a_trade_date_that_is_not_today(dbs, capsys):
    """Live is same-day only; shadow may still replay yesterday's date."""
    control, market, bars = dbs
    yesterday = "2026-11-30"

    with pytest.raises(sidecar.SidecarError,
                       match="live_trade_date_not_today"):
        _run(control, market, bars, live=True, confirm_live=yesterday,
             trade_date=yesterday)

    rc = sidecar.main([
        "--sync", "decision", "--date", yesterday,
        "--control-db", str(control), "--market-db", str(market),
        "--minute-bars-db", str(bars),
        "--live", "--confirm-live", yesterday])
    assert rc == 2
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert "live_trade_date_not_today" in payload["error"]
    assert _agenda_rows(control) == 0

    # Shadow is unaffected: the same trade date runs and dispatches steps.
    summary = _run(control, market, bars, trade_date=yesterday)
    assert summary["ok"] is True
    assert summary["steps"]["dispatched"]


def test_live_refuses_a_date_outside_the_calendar_range(dbs, capsys,
                                                        monkeypatch):
    """2027 is past the loaded cache end: live must not guess, shadow may note."""
    control, market, bars = dbs
    calendar = _RangeCalendar(date(2026, 1, 1), date(2026, 12, 31))

    with pytest.raises(sidecar.SidecarError, match="calendar_out_of_range"):
        _run(control, market, bars, live=True, confirm_live="2027-03-01",
             trade_date="2027-03-01", calendar=calendar,
             now="2027-03-01T14:45:00")

    # CLI live cannot pin --now; move the frozen clock to the 2027 run date.
    monkeypatch.setattr(
        sidecar, "_now_clock",
        lambda: datetime(2027, 3, 1, 14, 45).astimezone().isoformat())
    rc = sidecar.main([
        "--sync", "decision", "--date", "2027-03-01",
        "--control-db", str(control), "--market-db", str(market),
        "--minute-bars-db", str(bars),
        "--live", "--confirm-live", "2027-03-01"])
    assert rc == 2
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert "calendar_out_of_range" in payload["error"]
    assert _agenda_rows(control) == 0


def test_live_refuses_a_fallback_calendar(dbs):
    """A weekday-only fallback cannot rule out a holiday; live is refused."""
    control, market, bars = dbs
    calendar = _FallbackCalendar(date(2026, 1, 1), date(2026, 12, 31))
    with pytest.raises(sidecar.SidecarError, match="calendar_out_of_range"):
        _run(control, market, bars, live=True, confirm_live=DATE,
             calendar=calendar)


# --------------------------------------------------------- live halts ------

def _halt(control, reason="drawdown drill", scope="agent_paper"):
    c = _conn(control)
    try:
        dl.init_schema(c)
        risk_state.init_schema(c)
        kill_switch.halt(c, reason, scope=scope)
    finally:
        c.close()


def _human_normal(control, *, approver="human", actor="human",
                  account="agent_paper"):
    c = _conn(control)
    try:
        risk_state.set_state(
            c, risk_state.RiskState.NORMAL, "human break-glass",
            actor=actor, approver=approver, account=account)
    finally:
        c.close()


def test_clearable_halt_requires_a_human_normal_after_the_halt(tmp_path):
    """The ledger's append order decides; only approver='human' clears."""
    c = _conn(tmp_path / "halt.db")
    try:
        dl.init_schema(c)
        risk_state.init_schema(c)
        scope = "agent_paper"
        assert kill_switch.clearable_halt(c, scope=scope) is False

        kill_switch.halt(c, "drill", scope=scope)
        assert kill_switch.clearable_halt(c, scope=scope) is True

        # A non-human NORMAL does not clear it (approver is not 'human').
        risk_state.set_state(c, risk_state.RiskState.NORMAL, "auto", actor="worker_pool")
        assert kill_switch.clearable_halt(c, scope=scope) is True

        # A human NORMAL written later does.
        risk_state.set_state(c, risk_state.RiskState.NORMAL, "break-glass",
                             actor="human", approver="human")
        assert kill_switch.clearable_halt(c, scope=scope) is False

        # A second halt is not cleared by the older human NORMAL.
        kill_switch.halt(c, "again", scope=scope)
        assert kill_switch.clearable_halt(c, scope=scope) is True

        # A halt recorded for a different scope neither clears nor adds one
        # for this scope.
        kill_switch.halt(c, "other", scope="portfolio_2")
        assert kill_switch.clearable_halt(c, scope=scope) is True
        assert kill_switch.clearable_halt(c, scope="portfolio_2") is True
    finally:
        c.close()
    # Fail closed: no readable ledger -> treat the halt as still active.
    empty = sqlite3.connect(":memory:")
    try:
        assert kill_switch.clearable_halt(empty, scope="agent_paper") is True
    finally:
        empty.close()


def test_clearable_halt_recovery_is_per_account(tmp_path):
    """A human NORMAL on another account cannot clear this account's halt."""
    c = _conn(tmp_path / "halt.db")
    try:
        dl.init_schema(c)
        risk_state.init_schema(c)
        kill_switch.halt(c, "drill", scope="agent_paper")

        _human_normal_on(c, account="portfolio_2")
        assert kill_switch.clearable_halt(c, scope="agent_paper") is True

        _human_normal_on(c, account="agent_paper")
        assert kill_switch.clearable_halt(c, scope="agent_paper") is False
    finally:
        c.close()


def _human_normal_on(conn, *, account):
    risk_state.set_state(
        conn, risk_state.RiskState.NORMAL, "human break-glass",
        actor="human", approver="human", account=account)


def test_live_on_another_accounts_recovery_still_refuses(dbs, monkeypatch):
    """Startup uses the same per-account rule: portfolio_2 recovery is not it."""
    control, market, bars = dbs
    _halt(control)
    _human_normal(control, account="portfolio_2")
    with pytest.raises(sidecar.SidecarError, match="halt"):
        _run(control, market, bars, live=True, confirm_live=DATE)

    # Paired positive: the same recovery on agent_paper does clear it.
    _human_normal(control, account="agent_paper")
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)
    summary = _run(control, market, bars, live=True, confirm_live=DATE)
    assert summary["ok"] is True and summary["live"] is True
    assert seen and seen[0]["shadow"] is False


def test_live_on_an_uncleared_halt_exits_2(dbs, capsys):
    control, market, bars = dbs
    _halt(control)
    before = _db_state(control)

    rc = sidecar.main(_argv(control, market, bars, "--live",
                            "--confirm-live", DATE))

    assert rc == 2
    captured = capsys.readouterr()
    payload = json.loads(captured.out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert "halt" in payload["error"]
    assert "halt" in captured.err
    # The refusal happened before _init_schemas: nothing new was written.
    assert _db_state(control) == before
    assert _agenda_rows(control) == 0


def test_live_after_a_human_normal_clears_the_halt(dbs, monkeypatch):
    """A later halt still blocks; a human NORMAL after it lets live start."""
    control, market, bars = dbs
    _halt(control)
    with pytest.raises(sidecar.SidecarError, match="halt"):
        _run(control, market, bars, live=True, confirm_live=DATE)

    _human_normal(control)
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)
    summary = _run(control, market, bars, live=True, confirm_live=DATE)
    assert summary["ok"] is True and summary["live"] is True
    assert seen and seen[0]["shadow"] is False

    # The account can be halted again; the old recovery must not clear it.
    _halt(control, reason="second drill")
    with pytest.raises(sidecar.SidecarError, match="halt"):
        _run(control, market, bars, live=True, confirm_live=DATE)


def test_a_non_human_normal_does_not_clear_a_halt(dbs):
    control, market, bars = dbs
    _halt(control)
    _human_normal(control, approver=None, actor="risk_officer")
    with pytest.raises(sidecar.SidecarError, match="halt"):
        _run(control, market, bars, live=True, confirm_live=DATE)


def test_live_refuses_a_stale_same_day_bar_end_to_end(live_dbs, capsys):
    """The sidecar's run clock reaches the gate: an 11:00 bar at 14:45 is stale.

    The startup kill switch reads the *control ledger's* feed watermark (the
    fixture registers it fresh); this test ages the bar itself, so the run
    proceeds and the per-symbol pretrade quote-age rule refuses the order.
    Paired with ``test_live_cli_fills_the_agent_paper_order`` (same fixture, a
    bar stamped now): only the bar's age differs, so the refusal is the rule.
    """
    control, market, bars = live_dbs
    c = _conn(bars)
    try:
        c.execute("UPDATE minute_bars SET timestamp='2026-12-01T11:00:00'")
        c.commit()
    finally:
        c.close()

    rc = sidecar.main(_argv(control, market, bars, "--live",
                            "--confirm-live", DATE))

    assert rc == 0  # the org completed; the gate refused the order
    summary = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert summary["orders"] == {"submitted": 0, "filled": 0,
                                 "rejected_by_reason": {}}
    assert _event_count(control, "OrderSubmitted") == 0
    c = _conn(control)
    try:
        report = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='ExecutionReport'").fetchone()[0])
    finally:
        c.close()
    assert report["reason"] == "pretrade:stale_today_quote"
    assert "older than 900s" in report["detail"]


def test_live_refuses_a_stale_daemon_signal_at_startup(dbs):
    """The daemon feed has its own 900s budget; a fresh bar cannot mask it."""
    control, market, bars = dbs
    c = _conn(control)
    try:
        c.execute("UPDATE data_snapshots SET event_time=?"
                  " WHERE source='daemon_signal'",
                  ("2026-11-01T14:45:00+00:00",))
        c.commit()
    finally:
        c.close()

    with pytest.raises(sidecar.SidecarError, match="kill_switch") as excinfo:
        _run(control, market, bars, live=True, confirm_live=DATE)

    assert "stale_snapshot:daemon_signal" in str(excinfo.value)
    assert _event_count_or_zero(control, "OrderSubmitted") == 0
    assert _agenda_rows(control) == 0


# ---------------------------------------------- P5b: a real paper fill ----

@pytest.fixture
def live_dbs(tmp_path):
    """Control + minute bars + a full-schema paper market DB."""
    control = tmp_path / "control.db"
    market = tmp_path / "market.db"
    bars = tmp_path / "minute_bars.db"
    _make_control_db(control)
    _make_live_market_db(market)
    _make_minute_bars_db(bars)  # 2026-12-01T10:00:00, fresh enough for the PIT gate
    return control, market, bars


def _stub_llm(monkeypatch, symbol="600000", side="BUY", confidence=0.6,
              seen=None, probe=()):
    """No network: one directional proposal, replayed into the PM handler.

    ``probe`` codes are evaluated through the same filter *while the run's bar
    connection is open* and recorded as ``covers_<code>``.
    """
    def fake_propose(conn, market_conn, *, trade_date, account,
                     llm_client=None, day=None, max_proposals=5,
                     universe_filter=None, screened=None,
                     allowed_symbols=None):
        if seen is not None:
            entry = {
                "universe_filter": universe_filter,
                "covers_symbol": (None if universe_filter is None
                                  else universe_filter(symbol)),
            }
            for code in probe:
                entry[f"covers_{code}"] = (
                    None if universe_filter is None
                    else universe_filter(code))
            seen.append(entry)
        return {"abstain": False, "reason": "", "proposals": [{
            "symbol": symbol, "side": side, "confidence": confidence,
            "hypothesis": "p5b live stub", "horizon": "T+1"}]}
    monkeypatch.setattr(sidecar.llm_proposal, "propose_from_llm", fake_propose)


def _cash(path):
    c = _conn(path)
    try:
        return c.execute("SELECT cash FROM sim_portfolios WHERE name='agent_paper'"
                         ).fetchone()[0]
    finally:
        c.close()


def _order_submitted_payload(control):
    c = _conn(control)
    try:
        return json.loads(c.execute(
            "SELECT payload_json FROM agent_events WHERE event_type='OrderSubmitted'"
        ).fetchone()[0])
    finally:
        c.close()


def test_live_llm_candidates_are_filtered_to_same_day_bars(live_dbs,
                                                           monkeypatch):
    """Live hands the model only stock-board codes with a fresh same-day bar."""
    control, market, bars = live_dbs
    # Fresh same-day bars for a fund, a bond and a SZ main-board stock, so the
    # only reason to exclude the first two is the stock-board rule.
    c = _conn(bars)
    try:
        c.executemany(
            "INSERT OR REPLACE INTO minute_bars VALUES(?, ?, 9.0, 1000000)",
            [("510300", BAR_STAMP), ("159915", BAR_STAMP),
             ("110001", BAR_STAMP), ("000001", BAR_STAMP)])
        c.commit()
    finally:
        c.close()
    seen = []
    _stub_llm(monkeypatch, seen=seen,
              probe=("600000", "000001", "510300", "159915", "110001"))

    summary = _run(control, market, bars, live=True, confirm_live=DATE,
                   llm=True)

    assert summary["ok"] is True
    assert len(seen) == 1
    assert seen[0]["universe_filter"] is not None
    assert seen[0]["covers_symbol"] is True          # 600000: stock + bar
    assert seen[0]["covers_000001"] is True          # SZ main board + bar
    assert seen[0]["covers_510300"] is False         # SH ETF, despite a bar
    assert seen[0]["covers_159915"] is False         # SZ ETF
    assert seen[0]["covers_110001"] is False         # convertible bond


def test_shadow_llm_candidates_are_not_filtered(live_dbs, monkeypatch):
    control, market, bars = live_dbs
    seen = []
    _stub_llm(monkeypatch, seen=seen)

    summary = _run(control, market, bars, llm=True)

    assert summary["ok"] is True
    assert len(seen) == 1
    assert seen[0]["universe_filter"] is None


def test_live_cli_fills_the_agent_paper_order(live_dbs, monkeypatch, capsys):
    """P5b positive control: --live really fills, on paper, via main()."""
    control, market, bars = live_dbs
    _stub_llm(monkeypatch)
    cash_before = _cash(market)

    rc = sidecar.main(_argv(control, market, bars, "--live",
                            "--confirm-live", DATE, "--llm"))

    assert rc == 0
    summary = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert summary["ok"] is True and summary["clean"] is True
    assert summary["live"] is True and summary["executed"] is True
    assert summary["orders"] == {"submitted": 1, "filled": 1,
                                 "rejected_by_reason": {}}
    assert _event_count(control, "OrderSubmitted") == 1
    assert _event_count(control, "OrderFilled") == 1

    # The paper portfolio was mutated by exactly this order.
    c = _conn(market)
    try:
        order = c.execute(
            "SELECT portfolio_id, symbol, direction, quantity, limit_price,"
            " status, decision_id FROM sim_orders").fetchone()
        assert order is not None
        assert (order["portfolio_id"], order["symbol"], order["direction"],
                order["status"]) == (3, "600000", "BUY", "FILLED")
        assert order["quantity"] == 200  # caps fill the size; no plan quantity
        assert order["limit_price"] == pytest.approx(9.0)
        assert order["decision_id"] == f"{DATE}:decision:execution_trader"
        pos = c.execute("SELECT total_qty FROM sim_positions"
                        " WHERE portfolio_id=3 AND symbol='600000'").fetchone()
        assert pos["total_qty"] == 1200
        assert c.execute("SELECT COUNT(*) FROM sim_trades").fetchone()[0] == 1
    finally:
        c.close()
    assert _cash(market) < cash_before
    # The live order carried the resolved price into the gateway.
    assert _order_submitted_payload(control)["limit_price"] == pytest.approx(9.0)


def test_shadow_cli_submits_but_never_fills(live_dbs, monkeypatch, capsys):
    """Paired negative: the same plan without --live mutates nothing."""
    control, market, bars = live_dbs
    _stub_llm(monkeypatch)
    cash_before = _cash(market)

    rc = sidecar.main(_argv(control, market, bars, "--llm"))

    assert rc == 0
    summary = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert summary["ok"] is True
    assert "live" not in summary
    assert summary["orders"] == {"submitted": 1, "filled": 0,
                                 "rejected_by_reason": {"shadow_no_execution": 1}}
    assert _event_count(control, "OrderSubmitted") == 1
    assert _event_count(control, "OrderFilled") == 0
    c = _conn(market)
    try:
        assert c.execute("SELECT COUNT(*) FROM sim_orders").fetchone()[0] == 0
        assert c.execute("SELECT COUNT(*) FROM sim_trades").fetchone()[0] == 0
    finally:
        c.close()
    assert _cash(market) == cash_before
    # P2 binds the pretrade-approved price into the intent for every mode
    # (LIMIT), so the shadow payload records the bound price too; what stays
    # shadow-specific is that the broker never fills and nothing is mutated.
    submitted = _order_submitted_payload(control)
    assert submitted["order_type"] == "LIMIT"
    assert submitted["limit_price"] == pytest.approx(9.0)


def test_live_refuses_a_market_db_without_the_order_table(tmp_path, capsys):
    control = tmp_path / "control.db"
    market = tmp_path / "market.db"
    bars = tmp_path / "minute_bars.db"
    _make_control_db(control)
    _make_live_market_db(market)
    _make_minute_bars_db(bars)
    c = sqlite3.connect(str(market))
    c.execute("DROP TABLE sim_orders")
    c.commit()
    c.close()

    rc = sidecar.main(_argv(control, market, bars, "--live",
                            "--confirm-live", DATE))

    assert rc == 2
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["ok"] is False and "sim_orders" in payload["error"]
    assert _agenda_rows(control) == 0


def test_live_loader_never_provisions_a_missing_portfolio(dbs):
    """The broker loader refuses an unregistered account; it never inserts one."""
    _control, market, _bars = dbs
    market_conn = _conn(market)
    try:
        loader = sidecar._live_portfolio_loader(market_conn, str(market))
        with pytest.raises(LookupError, match="not provisioned"):
            loader("portfolio_2")
        assert market_conn.execute(
            "SELECT COUNT(*) FROM sim_portfolios WHERE name='portfolio_2'"
        ).fetchone()[0] == 0

        portfolio = loader("agent_paper")
        try:
            assert portfolio._pf_name == "agent_paper"
            # One connection per broker construction, not the sidecar's own.
            assert portfolio._conn is not market_conn
        finally:
            portfolio.close()
    finally:
        market_conn.close()


def test_live_refuses_when_the_kill_switch_cannot_be_evaluated(dbs):
    """Fail closed: an unreadable portfolio value is a refusal, not a pass."""
    control, market, bars = dbs
    c = sqlite3.connect(str(market))
    try:
        # SQLite's MAX() prefers TEXT over numbers, so the peak becomes
        # 'oops' and the drawdown arithmetic raises TypeError.
        c.execute(
            "INSERT INTO sim_daily_snapshots(portfolio_id,date,total_value)"
            " VALUES(3,'2026-11-27',100000.0)")
        c.execute(
            "INSERT INTO sim_daily_snapshots(portfolio_id,date,total_value)"
            " VALUES(3,'2026-11-28','oops')")
        c.commit()
    finally:
        c.close()

    with pytest.raises(sidecar.SidecarError, match="kill_switch") as excinfo:
        _run(control, market, bars, live=True, confirm_live=DATE)

    assert "error:" in str(excinfo.value)
    assert _event_count_or_zero(control, "OrderSubmitted") == 0
    assert _agenda_rows(control) == 0
