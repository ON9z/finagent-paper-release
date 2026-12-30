"""C3: the sidecar consumes the operator-armed live window.

`--live` is authorised either by `--confirm-live <trade_date>` (manual,
per-run) or by an operator-armed window (`live_window.is_armed == (True, "ok")`
for this account and trade date). While the window is armed, every live run
also evaluates the C2 demotion preconditions **inside the run**:

* a `HaltTriggered` / `RiskStateChanged(HALT_ALL)` since `activated_at`;
* an unclean previous trading day (`agent_org_shadow_report`).

Either one revokes the window, clears `sim_portfolios.is_active` and refuses.
Shadow never reads the window: the negative-control test below pins that.

Every test uses temporary DBs and a frozen local 14:45 clock.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from scripts import agent_org_daily as sidecar
from scripts import agent_org_shadow_report as shadow
from src.agent import (agent_registry as reg, decision_ledger as dl,
                       gateway_adapter, kill_switch, live_window, org_chair,
                       pit_snapshot as ps, risk_state)

ACCOUNT = "agent_paper"
DATE = "2026-12-01"
PREV = "2026-11-30"
UNTIL = "2026-12-05"
ACTIVATED_AT = "2026-11-28T09:00:00+00:00"

NOW = "2026-12-01T14:45:00"
FIXED_CLOCK = datetime(2026, 12, 1, 14, 45).astimezone().isoformat()
BAR_STAMP = "2026-12-01T14:45:00"

LOG_DIR_NAME = "logs"


class _Cal:
    """A loaded, non-fallback calendar (Mon-Fri) wide enough for the suite."""

    is_fallback = False
    _trading_dates = [date(2026, 1, 1), date(2026, 12, 31)]

    def is_trading_day(self, day):
        return (self._trading_dates[0] <= day <= self._trading_dates[1]
                and day.weekday() < 5)


@pytest.fixture(autouse=True)
def _frozen_clock(monkeypatch):
    monkeypatch.setattr(sidecar, "_now_clock", lambda: FIXED_CLOCK)
    # main() would load the production calendar; pin it for determinism.
    monkeypatch.setattr(sidecar, "_trading_calendar", lambda: _Cal())


# ----------------------------------------------------------------- setup ----

class _Fixture:
    def __init__(self, root):
        self.root = root
        self.control = root / "control.db"
        self.market = root / "market.db"
        self.bars = root / "minute_bars.db"
        self.logs = root / LOG_DIR_NAME


def _conn(path):
    c = sqlite3.connect(str(path))
    c.row_factory = sqlite3.Row
    return c


def _make_control(path):
    c = _conn(path)
    try:
        reg.init_schema(c)
        reg.seed_defaults(c)
        reg.set_enabled(c, ACCOUNT, True)
        dl.init_schema(c)
        risk_state.init_schema(c)
        org_chair.init_schema(c)
        # The live-start kill switch reads both feed watermarks before schema
        # init, so the fixture pre-registers them fresh at the frozen clock.
        ps.init_schema(c)
        ps.register_data_snapshot(
            c, "minute_bars", FIXED_CLOCK, "ref:bars", now=FIXED_CLOCK)
        ps.register_data_snapshot(
            c, "daemon_signal", FIXED_CLOCK, "ref:daemon", now=FIXED_CLOCK)
        c.commit()
    finally:
        c.close()


def _make_market(path):
    """Paper portfolio (with ``is_active``) + the rows the pretrade gate reads."""
    c = _conn(path)
    c.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL,
      initial_capital REAL, is_active INTEGER);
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
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 100000.0, 100000.0, 1);
    INSERT INTO sim_positions VALUES(1, 3, '600000', 1000, 800, 0.0);
    """)
    c.executemany(
        "INSERT INTO stock_daily VALUES(?, '2026-12-01', 10, 10, 10, 10, 10,"
        " 1000, 1.0e4, 11, 9)",
        [(f"S{i:05d}",) for i in range(1, 21)])
    c.executemany("INSERT INTO stocks VALUES(?, ?, 'SH', 0)",
                  [(f"S{i:05d}", f"S{i}") for i in range(1, 21)])
    c.commit()
    c.close()


def _make_bars(path):
    c = _conn(path)
    c.execute("CREATE TABLE minute_bars(code TEXT, timestamp TEXT, close REAL,"
              " volume REAL, PRIMARY KEY(code, timestamp))")
    c.execute("INSERT INTO minute_bars VALUES('600000', ?, 9.0, 1000000)",
              (BAR_STAMP,))
    c.commit()
    c.close()


def _fixture(root) -> _Fixture:
    root.mkdir(parents=True, exist_ok=True)
    fx = _Fixture(root)
    _make_control(fx.control)
    _make_market(fx.market)
    _make_bars(fx.bars)
    fx.logs.mkdir(parents=True, exist_ok=True)
    return fx


@pytest.fixture
def fx(tmp_path):
    return _fixture(tmp_path / "tree")


# ------------------------------------------------------------- helpers ----

def _arm(control, *, until=UNTIL, activated=ACTIVATED_AT):
    c = _conn(control)
    try:
        live_window.init_schema(c)
        live_window.arm(c, ACCOUNT, until, activated_by="test",
                        confirm_token=f"ARM:{ACCOUNT}:{until}", now=activated)
    finally:
        c.close()


def _seed_clean_day(control, logs, day=PREV):
    """A day the scorecard calls clean: done agenda rows + one clean log line.

    ``log_missing`` is non-blocking per sync, so a single parseable clean line
    is enough to keep the day from being ``logs_missing``.
    """
    c = _conn(control)
    try:
        for step_no, sync in enumerate(shadow.SYNCS):
            c.execute(
                "INSERT INTO org_agenda"
                " (trade_date, sync, step_no, agent, depends_on, status,"
                "  updated_at) VALUES(?,?,?,?,?,'done',?)",
                (day, sync, step_no, f"{sync}_agent", "",
                 f"{day}T00:00:00+00:00"))
        c.commit()
    finally:
        c.close()
    (logs / "FinAgent_Org_PreOpen.log").write_text(
        json.dumps({"date": day, "sync": "preopen", "clean": True}) + "\n",
        encoding="utf-8")


def _window(control):
    c = _conn(control)
    try:
        return live_window.read_window(c, ACCOUNT)
    finally:
        c.close()


def _is_active(market):
    c = _conn(market)
    try:
        return int(c.execute(
            "SELECT is_active FROM sim_portfolios WHERE name=?",
            (ACCOUNT,)).fetchone()[0])
    finally:
        c.close()


def _event_count(control, event_type):
    c = _conn(control)
    try:
        return c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type=?",
                         (event_type,)).fetchone()[0]
    finally:
        c.close()


def _agenda_rows(control, day=DATE):
    c = _conn(control)
    try:
        try:
            return c.execute(
                "SELECT COUNT(*) FROM org_agenda"
                " WHERE trade_date=? AND sync='decision'", (day,)).fetchone()[0]
        except sqlite3.OperationalError:
            return 0
    finally:
        c.close()


def _argv(fx, *extra):
    return ["--sync", "decision", "--date", DATE,
            "--control-db", str(fx.control), "--market-db", str(fx.market),
            "--minute-bars-db", str(fx.bars), "--log-dir", str(fx.logs),
            *extra]


def _run(fx, **kwargs):
    kwargs.setdefault("now", NOW)
    kwargs.setdefault("calendar", _Cal())
    kwargs.setdefault("log_dir", str(fx.logs))
    kwargs.setdefault("trade_date", DATE)
    return sidecar.run(
        sync="decision", control_db=str(fx.control),
        market_db=str(fx.market), minute_bars_db=str(fx.bars), **kwargs)


def _spy_gateway(monkeypatch, seen):
    def fake_submit(conn, **kwargs):
        seen.append(kwargs)
        return gateway_adapter.OrderResult(False, "REJECTED", "", "c3_spy")
    monkeypatch.setattr(gateway_adapter, "submit_signal", fake_submit)


# ------------------------------------------------------- 1. window auth ----

def test_armed_window_authorises_a_live_run(fx, monkeypatch):
    """No --confirm-live: the armed window is the authorisation."""
    _arm(fx.control)
    _seed_clean_day(fx.control, fx.logs)
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    summary = _run(fx, live=True)  # no confirm_live: the window authorises

    assert summary["ok"] is True and summary["clean"] is True
    assert summary["live"] is True and summary["executed"] is True
    assert len(seen) == 1
    assert seen[0]["shadow"] is False  # live reached execution
    assert seen[0]["market_conn"] is not None


def test_no_window_exits_2_with_no_window_reason(fx, monkeypatch, capsys):
    calls: list[dict] = []
    monkeypatch.setattr(sidecar, "run", lambda **kw: calls.append(kw) or {})

    rc = sidecar.main(_argv(fx, "--live"))

    assert rc == 2
    assert calls == []  # run() was never reached
    captured = capsys.readouterr()
    payload = json.loads(captured.out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert payload["live_window"] == "no_window"
    # Backwards-compatible wording: an operator without a window is told the
    # manual flag exists. It still names the stable reason.
    assert "no_window" in payload["error"]
    assert "confirm-live" in payload["error"]
    assert "no_window" in captured.err
    assert _agenda_rows(fx.control) == 0
    assert _event_count(fx.control, "OrderSubmitted") == 0


def test_expired_window_exits_2(fx, monkeypatch, capsys):
    _arm(fx.control, until=PREV)  # expires the day before DATE
    calls: list[dict] = []
    monkeypatch.setattr(sidecar, "run", lambda **kw: calls.append(kw) or {})

    rc = sidecar.main(_argv(fx, "--live"))

    assert rc == 2 and calls == []
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["live_window"] == f"expired:{PREV}"
    assert f"expired:{PREV}" in payload["error"]
    assert _agenda_rows(fx.control) == 0


def test_revoked_window_exits_2(fx, capsys):
    _arm(fx.control)
    c = _conn(fx.control)
    try:
        live_window.revoke(c, ACCOUNT)
    finally:
        c.close()

    rc = sidecar.main(_argv(fx, "--live"))

    assert rc == 2
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["live_window"] == "revoked"
    assert _agenda_rows(fx.control) == 0


def test_manual_confirm_live_still_works_without_a_window(fx, monkeypatch,
                                                         capsys):
    """The manual per-run acknowledgement path is unchanged."""
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    rc = sidecar.main(_argv(fx, "--live", "--confirm-live", DATE))

    assert rc == 0
    summary = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert summary["ok"] is True
    assert summary["live"] is True and summary["executed"] is True
    assert len(seen) == 1 and seen[0]["shadow"] is False


def test_unreadable_window_table_exits_2_and_never_runs(fx, monkeypatch,
                                                        capsys):
    """A window table this sidecar cannot read is an error, not no_window."""
    c = _conn(fx.control)
    try:
        # Missing the ``until`` column: read_window raises OperationalError.
        c.execute("CREATE TABLE agent_org_live_window"
                  " (account TEXT PRIMARY KEY, activated_at TEXT)")
        c.commit()
    finally:
        c.close()
    calls: list[dict] = []
    monkeypatch.setattr(sidecar, "run", lambda **kw: calls.append(kw) or {})

    rc = sidecar.main(_argv(fx, "--live"))

    assert rc == 2 and calls == []
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["live_window"].startswith("error:")
    assert "error:" in payload["error"]
    assert _agenda_rows(fx.control) == 0


# -------------------------------------------- 2. in-run demotion gates ----

def test_unclean_previous_day_demotes_and_refuses(fx, monkeypatch, capsys):
    """No seeded clean PREV: the scorecard calls it unclean -> demote."""
    _arm(fx.control)  # no _seed_clean_day
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    rc = sidecar.main(_argv(fx, "--live"))

    assert rc == 2
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert "demotion:prev_unclean" in payload["error"]
    assert seen == []  # nothing dispatched
    assert _event_count(fx.control, "OrderSubmitted") == 0
    # Revoked and the market-side flag cleared.
    assert _window(fx.control)["revoked_at"]
    assert _is_active(fx.market) == 0
    assert _agenda_rows(fx.control) == 0


def test_halt_since_activation_demotes_even_after_human_recovery(
        fx, monkeypatch, capsys):
    """A human NORMAL clears the startup halt, not the in-window one.

    The window must not survive a halt that happened inside it: the run
    refuses with `demotion:halt`, revokes the window and clears is_active.
    """
    _arm(fx.control)
    _seed_clean_day(fx.control, fx.logs)  # isolate the halt as the cause
    c = _conn(fx.control)
    try:
        dl.init_schema(c)
        risk_state.init_schema(c)
        kill_switch.halt(c, "drawdown drill", scope=ACCOUNT)
        # Later human recovery: the startup `clearable_halt` check passes.
        risk_state.set_state(c, risk_state.RiskState.NORMAL, "break-glass",
                             actor="human", approver="human")
        assert kill_switch.clearable_halt(c, scope=ACCOUNT) is False
    finally:
        c.close()
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    rc = sidecar.main(_argv(fx, "--live"))

    assert rc == 2
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert "demotion:halt" in payload["error"]
    assert seen == []
    assert _window(fx.control)["revoked_at"]
    assert _is_active(fx.market) == 0
    assert _agenda_rows(fx.control) == 0


def test_halt_before_activation_is_not_a_demotion(fx, monkeypatch):
    """Paired negative: the halt must be *since* the window was activated.

    It is cleared by a human NORMAL anyway (so startup passes); written before
    `activated_at`, it must not trip the in-run demotion.
    """
    _arm(fx.control)
    _seed_clean_day(fx.control, fx.logs)
    c = _conn(fx.control)
    try:
        dl.append_event(
            c, "HaltTriggered",
            {"reason": "old drill", "scope": ACCOUNT, "run_id": None},
            actor="kill_switch", ts="2026-11-01T10:00:00+00:00")
        risk_state.set_state(c, risk_state.RiskState.NORMAL, "break-glass",
                             actor="human", approver="human")
    finally:
        c.close()
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    summary = _run(fx, live=True)  # window authorises; no confirm_live

    assert summary["ok"] is True and summary["live"] is True
    assert seen and seen[0]["shadow"] is False
    # No demotion: the window is still armed and the market flag untouched.
    assert _window(fx.control)["revoked_at"] is None
    assert _is_active(fx.market) == 1


def test_previous_trading_day_skips_the_weekend():
    """Monday trade date ⇒ previous Friday, not the Sunday ``-1 day``.

    Mutating the helper to a naive ``date - 1 day`` makes this red: the Sunday
    is not a trading day.
    """
    monday = date(2026, 11, 30)
    assert monday.weekday() == 0
    prev = sidecar._previous_trading_day(_Cal(), monday.isoformat())
    assert prev == date(2026, 11, 27)  # Friday
    assert prev != monday - timedelta(days=1)  # the naive subtraction


def test_uncleared_halt_on_an_armed_window_demotes_before_the_normal_check(
        fx, monkeypatch, capsys):
    """A halt still in force must revoke, not just say "not NORMAL".

    The halt precondition is evaluated before `_require_normal_risk_state`, so
    the armed window is revoked instead of being pre-empted by the generic
    risk-state refusal.
    """
    _arm(fx.control)
    _seed_clean_day(fx.control, fx.logs)  # isolate the halt as the cause
    c = _conn(fx.control)
    try:
        kill_switch.halt(c, "drawdown drill", scope=ACCOUNT)
        assert kill_switch.clearable_halt(c, scope=ACCOUNT) is True
    finally:
        c.close()
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    rc = sidecar.main(_argv(fx, "--live"))

    assert rc == 2
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert "demotion:halt" in payload["error"]
    assert "risk state" not in payload["error"]  # not the generic message
    assert "has not been cleared" not in payload["error"]
    assert seen == []
    assert _window(fx.control)["revoked_at"]
    assert _is_active(fx.market) == 0
    assert _agenda_rows(fx.control) == 0


def test_unarmed_manual_run_keeps_the_standalone_normal_refusal(fx, monkeypatch):
    """Paired negative: no window ⇒ the old startup refusal, no demotion."""
    c = _conn(fx.control)
    try:
        kill_switch.halt(c, "drill", scope=ACCOUNT)
    finally:
        c.close()
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    with pytest.raises(sidecar.SidecarError, match="has not been cleared"):
        _run(fx, live=True, confirm_live=DATE)

    assert seen == []
    assert _is_active(fx.market) == 1  # no armed window -> nothing to demote


def test_window_closed_between_peek_and_dispatch_refuses(fx, monkeypatch):
    """TOCTOU: the window that authorised the run closes before dispatch."""
    _arm(fx.control)
    _seed_clean_day(fx.control, fx.logs)
    # Pretend the early peek saw an armed window...
    monkeypatch.setattr(sidecar, "_peek_live_window",
                        lambda *args, **kwargs: (True, "ok"))
    # ...but the row is revoked before run() re-reads it on its own connection.
    c = _conn(fx.control)
    try:
        live_window.revoke(c, ACCOUNT)
    finally:
        c.close()
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    with pytest.raises(sidecar.SidecarError, match="window_closed:revoked"):
        _run(fx, live=True)

    assert seen == []  # nothing reached the gateway
    assert _agenda_rows(fx.control) == 0


def test_demotion_is_inert_without_a_window(fx, monkeypatch):
    """Manual confirm + unclean PREV: no window, nothing to demote."""
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    summary = _run(fx, live=True, confirm_live=DATE)

    assert summary["ok"] is True and summary["live"] is True
    assert seen and seen[0]["shadow"] is False
    assert _is_active(fx.market) == 1  # untouched: no armed window


# ------------------------------------------------------ 3. negative control ----

def test_shadow_output_is_identical_with_and_without_a_window(tmp_path):
    """Shadow never reads the window: an armed window changes nothing."""
    left = _fixture(tmp_path / "left")
    right = _fixture(tmp_path / "right")
    _arm(right.control)  # only the right tree is armed

    out_left = _run(left)
    out_right = _run(right)

    def _scrub(value, root):
        if isinstance(value, str):
            return value.replace(str(root), "<ROOT>")
        if isinstance(value, dict):
            return {key: _scrub(item, root) for key, item in value.items()}
        if isinstance(value, list):
            return [_scrub(item, root) for item in value]
        return value

    def normalise(summary, root):
        return json.dumps(_scrub(summary, root), sort_keys=True, default=str)

    assert normalise(out_left, left.root) == normalise(out_right, right.root)
    assert "live" not in out_left and "live" not in out_right
    assert out_left["ok"] is True


def test_shadow_cli_exit_is_unchanged_by_an_expired_window(fx, capsys):
    """An expired window also leaves the shadow rc/summary untouched."""
    _arm(fx.control, until=PREV)  # expired for DATE

    rc = sidecar.main(_argv(fx))  # no --live

    assert rc == 0
    summary = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert summary["ok"] is True
    assert "live" not in summary


# ---------------------------------- 4. live-start kill switch (drawdown) ----

def _seed_drawdown(market):
    """Peak 100k then 80k: a 20% drawdown, above the 15% limit."""
    c = _conn(market)
    try:
        c.executemany(
            "INSERT OR REPLACE INTO sim_daily_snapshots"
            "(portfolio_id,date,total_value,daily_return) VALUES(3,?,?,?)",
            [("2026-11-27", 100000.0, 0.0),
             ("2026-11-28", 80000.0, 0.0)])
        c.commit()
    finally:
        c.close()


def test_armed_live_refuses_and_demotes_on_a_drawdown_breach(fx, monkeypatch):
    """A breached account must not start live: refuse, revoke, is_active=0."""
    _arm(fx.control)
    _seed_clean_day(fx.control, fx.logs)
    _seed_drawdown(fx.market)
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    with pytest.raises(sidecar.SidecarError) as excinfo:
        _run(fx, live=True)

    assert "kill_switch" in str(excinfo.value)
    assert "drawdown:" in str(excinfo.value)
    assert seen == []                      # nothing reached the gateway
    assert _is_active(fx.market) == 0      # demoted
    assert _agenda_rows(fx.control) == 0
    assert (_window(fx.control) or {}).get("revoked_at")


def test_manual_live_refuses_on_drawdown_without_demoting(fx, monkeypatch):
    """Manual confirm: refuse, but no armed window exists to demote."""
    _seed_drawdown(fx.market)
    seen: list[dict] = []
    _spy_gateway(monkeypatch, seen)

    with pytest.raises(sidecar.SidecarError) as excinfo:
        _run(fx, live=True, confirm_live=DATE)

    assert "kill_switch" in str(excinfo.value)
    assert "drawdown:" in str(excinfo.value)
    assert "no armed window to demote" in str(excinfo.value)
    assert seen == []
    assert _is_active(fx.market) == 1      # untouched
    assert _agenda_rows(fx.control) == 0
