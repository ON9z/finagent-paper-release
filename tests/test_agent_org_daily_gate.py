"""Daily gate (C4): one-day verdict, alert-only-on-failure, auto-demotion.

Every test builds temp control / market DBs and a temp log dir, and injects a
one-day calendar, so nothing touches production or the network.

Contract under test:

* clean day -> rc 0, no alert, ``Notifier`` never constructed, one JSONL line;
* unclean day -> rc 1, exactly one alert, one JSONL line;
* armed window + halt -> window revoked + ``sim_portfolios.is_active=0``, rc 1;
* armed window + clean day -> no demotion;
* failed day without an armed window -> no demotion (the safety action is
  gated on the operator window);
* missing sync -> failed;
* unreadable control DB -> rc 2;
* a fill is expected only while the window is armed (both directions).
"""
from __future__ import annotations

import json
import sqlite3
import sys
import types
from datetime import date, datetime

from scripts import agent_org_daily_gate as gate
from scripts import agent_org_shadow_report as shadow
from src.agent import live_window

TODAY = "2026-12-01"  # Tuesday
ACCOUNT = "agent_paper"
SYNCS = ("preopen", "midday", "decision", "close", "night")
RESULT_KEYS = {"date", "status", "reasons", "clean_days", "demoted", "notes",
               "alert"}


class SetCal:
    """Only ``TODAY`` is a trading day."""

    is_fallback = False

    def __init__(self, days=(TODAY,)):
        self._days = {date.fromisoformat(d) for d in days}
        self._trading_dates = sorted(self._days)

    def is_trading_day(self, d):
        return d in self._days

    def most_recent_trading_day(self):
        return self._trading_dates[-1]


SCHEMA = """
CREATE TABLE org_agenda (
    trade_date TEXT NOT NULL, sync TEXT NOT NULL, step_no INTEGER NOT NULL,
    agent TEXT NOT NULL, depends_on TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending', updated_at TEXT NOT NULL,
    PRIMARY KEY(trade_date, sync, step_no));
CREATE TABLE agent_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL,
    decision_id TEXT, event_type TEXT NOT NULL, payload_json TEXT NOT NULL,
    actor TEXT NOT NULL, schema_version INTEGER NOT NULL DEFAULT 1);
CREATE TABLE agent_risk_state (
    account TEXT PRIMARY KEY, state TEXT NOT NULL, changed_at TEXT NOT NULL);
"""


# --------------------------------------------------------------- builders ----

def _make_control(path, *, day=TODAY, agenda_missing=(), decision=True,
                  halt=False, fill=False, risk=None, rejects=()):
    conn = sqlite3.connect(str(path))
    conn.executescript(SCHEMA)
    for sync in SYNCS:
        if sync in agenda_missing:
            continue
        conn.execute(
            "INSERT INTO org_agenda VALUES(?,?,?,?,?,?,?)",
            (day, sync, 1, "agent", "", "done", f"{day}T00:00:00Z"))
    payload = json.dumps({"account": ACCOUNT})
    if decision:
        conn.execute(
            "INSERT INTO agent_events(ts, decision_id, event_type,"
            " payload_json, actor) VALUES(?,?,?,?,?)",
            (f"{day}T14:00:00+08:00", f"{day}:decision:dec-1",
             "DecisionProposed", payload, "test"))
    if fill:
        conn.execute(
            "INSERT INTO agent_events(ts, decision_id, event_type,"
            " payload_json, actor) VALUES(?,?,?,?,?)",
            (f"{day}T14:05:00+08:00", f"{day}:decision:ord-1",
             "OrderFilled", payload, "test"))
    if halt:
        conn.execute(
            "INSERT INTO agent_events(ts, decision_id, event_type,"
            " payload_json, actor) VALUES(?,?,?,?,?)",
            (f"{day}T10:00:00+08:00", None, "HaltTriggered",
             json.dumps({"reason": "test", "scope": ACCOUNT}), "test"))
    if risk is not None:
        conn.execute(
            "INSERT INTO agent_risk_state(account, state, changed_at)"
            " VALUES(?,?,?)", (ACCOUNT, risk, f"{day}T01:00:00Z"))
    for index, reason in enumerate(rejects):
        conn.execute(
            "INSERT INTO agent_events(ts, decision_id, event_type,"
            " payload_json, actor) VALUES(?,?,?,?,?)",
            (f"{day}T14:10:{index:02d}+08:00", f"{day}:decision:rej-{index}",
             "OrderRejected",
             json.dumps({"account": ACCOUNT, "reason": reason,
                         "symbol": "600000"}), "test"))
    conn.commit()
    conn.close()


def _write_logs(log_dir, *, day=TODAY, unclean=(), missing=()):
    log_dir.mkdir(parents=True, exist_ok=True)
    for sync in SYNCS:
        if sync in missing:
            continue
        # Use the scorecard's own task names (FinAgent_Org_PreOpen, not
        # Preopen): the reader looks those up, so a wrong name silently reads
        # as "log missing".
        path = log_dir / f"{shadow.TASK_BY_SYNC[sync]}.log"
        clean = sync not in unclean
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ok": clean, "clean": clean, "date": day,
                                 "sync": sync}) + "\n")


def _make_market(path, *, is_active=1, row=True):
    conn = sqlite3.connect(str(path))
    conn.execute(
        "CREATE TABLE sim_portfolios (id INTEGER PRIMARY KEY, name TEXT UNIQUE,"
        " cash REAL, initial_capital REAL, is_active INTEGER DEFAULT 0)")
    if row:
        conn.execute(
            "INSERT INTO sim_portfolios(name, cash, initial_capital, is_active)"
            " VALUES(?,?,?,?)", (ACCOUNT, 100000.0, 100000.0, is_active))
    conn.commit()
    conn.close()


def _scene(tmp_path, name="scene", *, day=TODAY, agenda_missing=(),
           decision=True, halt=False, fill=False, risk=None, unclean=(),
           missing=(), is_active=1, market_row=True, rejects=()):
    """Build a self-contained (control, logs, market) triple under ``name``."""
    control = tmp_path / f"{name}.db"
    logs = tmp_path / f"{name}_logs"
    market = tmp_path / f"{name}_market.db"
    _make_control(control, day=day, agenda_missing=agenda_missing,
                  decision=decision, halt=halt, fill=fill, risk=risk,
                  rejects=rejects)
    _write_logs(logs, day=day, unclean=unclean, missing=missing)
    _make_market(market, is_active=is_active, row=market_row)
    return control, logs, market


def _arm(control_db, until=TODAY):
    conn = sqlite3.connect(str(control_db))
    conn.row_factory = sqlite3.Row
    live_window.init_schema(conn)
    live_window.arm(conn, ACCOUNT, until, activated_by="test",
                    confirm_token=f"ARM:{ACCOUNT}:{until}",
                    now=f"{TODAY}T09:00:00+08:00")
    conn.close()


def _window(control_db):
    conn = sqlite3.connect(str(control_db))
    conn.row_factory = sqlite3.Row
    try:
        return live_window.read_window(conn, ACCOUNT)
    finally:
        conn.close()


def _is_active(market_db):
    conn = sqlite3.connect(str(market_db))
    try:
        return int(conn.execute(
            "SELECT is_active FROM sim_portfolios WHERE name=?",
            (ACCOUNT,)).fetchone()[0])
    finally:
        conn.close()


def _jsonl(log_dir):
    path = log_dir / "daily_gate.jsonl"
    assert path.is_file(), "the gate must always append a JSONL row"
    text = path.read_text(encoding="utf-8")
    assert text.endswith("\n")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _run(control, logs, market, **kwargs):
    kwargs.setdefault("trade_date", TODAY)
    kwargs.setdefault("now", f"{TODAY}T21:30:00+08:00")
    return gate.run_gate(control_db=control, log_dir=logs, market_db=market,
                         calendar=SetCal(), **kwargs)


def _main(control, logs, market, *extra,
          now=f"{TODAY}T21:30:00+08:00"):
    return gate.main([
        "--control-db", str(control), "--log-dir", str(logs),
        "--market-db", str(market), "--date", TODAY,
        "--now", now, *extra,
    ], calendar=SetCal())


class Recorder:
    def __init__(self):
        self.calls = []

    def send(self, title, text):
        self.calls.append((title, text))
        return True


# ------------------------------------------------------------------ clean ----

def test_clean_day_never_constructs_a_notifier_and_writes_one_jsonl(
        tmp_path, monkeypatch):
    control, logs, market = _scene(tmp_path, "clean")
    constructed = []
    send_calls = []

    class BombNotifier:
        def __init__(self, *args, **kwargs):
            constructed.append(True)
            raise AssertionError("Notifier constructed on a clean day")

    # If the clean path ever reached org_alerts.send it would import this
    # bomb; org_alerts catches the exception, so record the attempt instead of
    # relying on it propagating.
    monkeypatch.setitem(sys.modules, "src.utils.notify",
                        types.SimpleNamespace(Notifier=BombNotifier))
    real_send = gate.org_alerts.send

    def spy(summary, notifier=None, already_sent=()):
        send_calls.append(summary)
        return real_send(summary, notifier=notifier, already_sent=already_sent)

    monkeypatch.setattr(gate.org_alerts, "send", spy)

    result = _run(control, logs, market)

    assert set(result) == RESULT_KEYS
    assert result["status"] == "clean"
    assert result["demoted"] is False
    assert result["alert"] is None
    assert send_calls == []
    assert constructed == []
    rows = _jsonl(logs)
    assert len(rows) == 1
    assert rows[0]["status"] == "clean"


def test_clean_day_main_returns_rc_0_and_does_not_alert(tmp_path, monkeypatch):
    control, logs, market = _scene(tmp_path, "rc0")
    constructed = []
    monkeypatch.setitem(sys.modules, "src.utils.notify", types.SimpleNamespace(
        Notifier=lambda *a, **k: constructed.append(True)))

    rc = _main(control, logs, market)

    assert rc == 0
    assert constructed == []
    assert len(_jsonl(logs)) == 1
    assert _is_active(market) == 1


# ------------------------------------------------------------- failed day ----

def test_unclean_day_alerts_once_through_org_alerts(tmp_path):
    control, logs, market = _scene(tmp_path, "unclean", unclean=("decision",))
    recorder = Recorder()

    result = _run(control, logs, market, notifier=recorder)

    assert result["status"] == "failed"
    assert "log_unclean" in result["reasons"]
    assert len(recorder.calls) == 1
    assert result["alert"]["sent"] is True
    assert result["alert"]["ok"] is True
    assert len(_jsonl(logs)) == 1


def test_unclean_day_main_returns_rc_1(tmp_path, monkeypatch):
    control, logs, market = _scene(tmp_path, "rc1", unclean=("decision",))
    sends = []

    def fake_send(summary, notifier=None, already_sent=()):
        sends.append(summary)
        return {"sent": True, "ok": True, "reasons": ["clean_false"],
                "title": "t", "error": ""}

    monkeypatch.setattr(gate.org_alerts, "send", fake_send)

    rc = _main(control, logs, market)

    assert rc == 1
    assert len(sends) == 1


# --------------------------------------------------------------- demotion ----

def test_armed_window_and_halt_revokes_and_clears_is_active(
        tmp_path, monkeypatch):
    control, logs, market = _scene(tmp_path, "halt", halt=True)
    _arm(control)
    sends = []

    def fake_send(summary, notifier=None, already_sent=()):
        sends.append(summary)
        return {"sent": True, "ok": True, "reasons": ["clean_false", "halt"],
                "title": "t", "error": ""}

    monkeypatch.setattr(gate.org_alerts, "send", fake_send)

    rc = _main(control, logs, market)

    assert rc == 1
    assert len(sends) == 1
    window = _window(control)
    assert window["revoked_at"], "the armed window must be revoked"
    assert _is_active(market) == 0
    row = _jsonl(logs)[0]
    assert row["status"] == "failed"
    assert row["demoted"] is True
    assert "halt_triggered" in row["reasons"]


def test_armed_window_and_clean_day_does_not_demote(tmp_path, monkeypatch):
    control, logs, market = _scene(tmp_path, "armed_clean")
    _arm(control, until="2026-12-31")  # armed, comfortably outside the band
    constructed = []
    monkeypatch.setitem(sys.modules, "src.utils.notify", types.SimpleNamespace(
        Notifier=lambda *a, **k: constructed.append(True)))

    result = _run(control, logs, market)

    assert result["status"] == "clean"
    assert result["demoted"] is False
    assert result["alert"] is None
    assert constructed == []
    assert _is_active(market) == 1
    assert _window(control)["revoked_at"] is None


def test_alert_failure_does_not_block_demotion(tmp_path, monkeypatch):
    control, logs, market = _scene(tmp_path, "alertfail", halt=True)
    _arm(control)

    def boom(*args, **kwargs):
        raise RuntimeError("notifier channel down")

    monkeypatch.setattr(gate.org_alerts, "send", boom)

    result = _run(control, logs, market)

    assert result["status"] == "failed"
    assert result["demoted"] is True
    assert _is_active(market) == 0
    assert result["alert"]["error"].startswith("AlertFailed:")
    assert any(note.startswith("alert_error:")
               for note in result["notes"])


def test_clean_expiring_window_alerts_once_without_demoting(tmp_path):
    control, logs, market = _scene(tmp_path, "expiry")
    _arm(control, until="2026-12-02")  # one day out: inside the 5-day band
    recorder = Recorder()

    result = _run(control, logs, market, notifier=recorder)

    assert result["status"] == "clean"
    assert result["demoted"] is False
    assert len(recorder.calls) == 1
    assert result["alert"]["reasons"] == ["window_expiring:2026-12-02"]
    assert result["alert"]["sent"] is True
    assert result["alert"]["ok"] is True
    assert any(note == "window_expiring:2026-12-02"
               for note in result["notes"])
    assert _is_active(market) == 1          # no demotion
    assert _window(control)["revoked_at"] is None
    assert _jsonl(logs)[0]["status"] == "clean"


def test_clean_expiring_window_main_returns_rc_0_with_one_alert(
        tmp_path, monkeypatch):
    control, logs, market = _scene(tmp_path, "expiry_rc0")
    _arm(control, until="2026-12-02")
    calls = []

    class FakeNotifier:
        def send(self, title, text):
            calls.append((title, text))
            return True

    monkeypatch.setitem(sys.modules, "src.utils.notify",
                        types.SimpleNamespace(Notifier=FakeNotifier))

    rc = _main(control, logs, market)

    assert rc == 0
    assert len(calls) == 1
    assert "window_expiring:2026-12-02" in calls[0][0]
    assert _is_active(market) == 1
    assert _window(control)["revoked_at"] is None


def test_expired_window_is_not_armed_so_no_expiry_alert(tmp_path):
    # ``until`` is yesterday: is_armed is false, so the expiry band cannot fire.
    control, logs, market = _scene(tmp_path, "expired")
    _arm(control, until="2026-11-30")
    recorder = Recorder()

    result = _run(control, logs, market, notifier=recorder)

    assert result["status"] == "clean"
    assert result["demoted"] is False
    assert result["alert"] is None
    assert recorder.calls == []
    assert not any(note.startswith("window_expiring:")
                   for note in result["notes"])


def test_window_far_from_expiry_is_not_flagged(tmp_path):
    control, logs, market = _scene(tmp_path, "far")
    _arm(control, until="2026-12-31")

    result = _run(control, logs, market)

    assert any(note == "window_until=2026-12-31" for note in result["notes"])
    assert not any(note.startswith("window_expiring:")
                   for note in result["notes"])


def test_failed_day_without_armed_window_does_not_demote(tmp_path):
    control, logs, market = _scene(tmp_path, "unarmed", halt=True)

    result = _run(control, logs, market, notifier=Recorder())

    assert result["status"] == "failed"
    assert result["demoted"] is False
    assert any(note.startswith("demotion_skipped:not_armed")
               for note in result["notes"])
    assert _is_active(market) == 1  # untouched


# ------------------------------------------------------------ missing sync ---

def test_missing_sync_fails_and_names_the_sync(tmp_path):
    control, logs, market = _scene(tmp_path, "missing", agenda_missing=("night",))

    result = _run(control, logs, market, notifier=Recorder())

    assert result["status"] == "failed"
    assert "missing_sync:night" in result["reasons"]
    assert _jsonl(logs)[0]["status"] == "failed"


# --------------------------------------------------------------- live fills --

def test_fill_is_expected_only_while_the_window_is_armed(tmp_path):
    # Armed: a fill is the expected live paper execution -> clean, no demotion.
    control, logs, market = _scene(tmp_path, "armed_fill", fill=True)
    _arm(control)
    armed = _run(control, logs, market)
    assert armed["status"] == "clean"
    assert armed["demoted"] is False

    # Unarmed (shadow): a fill is anomalous -> failed.
    control_s, logs_s, market_s = _scene(tmp_path, "shadow_fill", fill=True)
    shadow = _run(control_s, logs_s, market_s, notifier=Recorder())
    assert shadow["status"] == "failed"
    assert "orders_filled" in shadow["reasons"]


# ---------------------------------------------------------- config errors ----

def test_unreadable_control_db_returns_rc_2_and_still_writes_jsonl(
        tmp_path, monkeypatch):
    control = tmp_path / "control.db"
    control.write_bytes(b"this is not a sqlite database" * 32)
    logs = tmp_path / "logs"
    market = tmp_path / "market.db"
    _make_market(market)
    recorder = Recorder()

    result = gate.run_gate(control_db=control, log_dir=logs, market_db=market,
                           trade_date=TODAY, now=f"{TODAY}T21:30:00+08:00",
                           calendar=SetCal(), notifier=recorder)

    assert result["status"] == "error"
    assert any("control_db_unreadable" in reason
               for reason in result["reasons"])
    assert len(recorder.calls) == 1  # rc-2 path alerts (best effort)
    assert any(note.startswith("revoke_skipped:control_db_unreadable")
               for note in result["notes"])
    rows = _jsonl(logs)
    assert len(rows) == 1
    assert rows[0]["status"] == "error"

    sends = []
    monkeypatch.setattr(
        gate.org_alerts, "send",
        lambda *a, **k: sends.append(1) or {
            "sent": True, "ok": True, "reasons": ["clean_false"],
            "title": "t", "error": ""})
    rc = gate.main(["--control-db", str(control), "--log-dir", str(logs),
                    "--market-db", str(market), "--date", TODAY,
                    "--now", f"{TODAY}T21:30:00+08:00"],
                   calendar=SetCal())
    assert rc == 2
    assert len(sends) == 1


def test_missing_control_db_is_not_created_and_returns_rc_2(tmp_path):
    control = tmp_path / "absent.db"
    logs = tmp_path / "logs"
    market = tmp_path / "market.db"
    _make_market(market)
    recorder = Recorder()

    result = gate.run_gate(control_db=control, log_dir=logs, market_db=market,
                           trade_date=TODAY, now=f"{TODAY}T21:30:00+08:00",
                           calendar=SetCal(), notifier=recorder)

    assert result["status"] == "error"
    assert not control.exists(), "the gate must never create the control DB"
    assert len(recorder.calls) == 1
    assert len(_jsonl(logs)) == 1


# ------------------------------------------------- fix round 2 regressions ---

def test_fixture_logs_are_named_for_all_five_tasks(tmp_path):
    """The fixture must write the exact task log names the reader looks up."""
    control, logs, market = _scene(tmp_path, "lognames")
    # Compare the exact strings (case-sensitive even on Windows, where the
    # filesystem would otherwise hide a Preopen/PreOpen mistake).
    assert {p.name for p in logs.glob("*.log")} == {
        f"{shadow.TASK_BY_SYNC[sync]}.log" for sync in SYNCS}
    report = shadow.build_report(control_db=control, log_dir=logs, days=1,
                                 end_date=TODAY, calendar=SetCal())
    rows = report["days"][0]["syncs"]
    assert [row["log_clean"] for row in rows] == [True] * 5


def test_logs_missing_fails(tmp_path):
    control, logs, market = _scene(tmp_path, "nologs", missing=SYNCS)
    result = _run(control, logs, market, notifier=Recorder())
    assert result["status"] == "failed"
    assert "logs_missing" in result["reasons"]


def test_shadow_gate_exception_fails_closed(tmp_path, monkeypatch):
    # Zero decisions on the day + one malformed payload_json row elsewhere:
    # check_shadow_days raises, and that must fail the day (not skip it).
    control, logs, market = _scene(tmp_path, "malformed", decision=False)
    conn = sqlite3.connect(str(control))
    conn.execute(
        "INSERT INTO agent_events(ts, decision_id, event_type, payload_json,"
        " actor) VALUES(?,?,?,?,?)",
        ("2026-11-30T10:00:00Z", None, "DecisionProposed", "not-json", "test"))
    conn.commit()
    conn.close()
    recorder = Recorder()

    result = _run(control, logs, market, notifier=recorder)

    assert result["status"] == "failed"
    assert any(reason.startswith("shadow_gate_error:")
               for reason in result["reasons"])
    assert len(recorder.calls) == 1

    sends = []
    monkeypatch.setattr(
        gate.org_alerts, "send",
        lambda *a, **k: sends.append(1) or {
            "sent": True, "ok": True, "reasons": ["clean_false"],
            "title": "t", "error": ""})
    rc = _main(control, logs, market)
    assert rc == 1
    assert len(sends) == 1


def test_demote_failed_when_portfolio_row_missing(tmp_path):
    control, logs, market = _scene(tmp_path, "norow", halt=True,
                                   market_row=False)
    _arm(control)
    recorder = Recorder()

    result = _run(control, logs, market, notifier=recorder)

    assert result["status"] == "failed"
    assert result["demoted"] is False
    assert "demote_failed:is_active" in result["reasons"]
    assert len(recorder.calls) == 1
    assert _window(control)["revoked_at"]  # the window was revoked first
    assert _jsonl(logs)[0]["demoted"] is False


def test_non_trading_date_snaps_and_arms_on_judged_day(tmp_path):
    friday = "2026-11-27"

    class SnapCal(SetCal):
        def __init__(self):
            super().__init__((friday,))

    control, logs, market = _scene(tmp_path, "snap", day=friday, halt=True)
    _arm(control, until=friday)

    result = gate.run_gate(
        control_db=control, log_dir=logs, market_db=market,
        trade_date="2026-11-28", now="2026-11-28T21:30:00+08:00",
        calendar=SnapCal(), notifier=Recorder())

    assert result["date"] == friday
    assert result["status"] == "failed"
    assert result["demoted"] is True
    assert _is_active(market) == 0
    assert _window(control)["revoked_at"]


def test_config_error_alerts_and_revokes_armed_window(tmp_path, monkeypatch):
    control, logs, market = _scene(tmp_path, "err_armed")
    _arm(control)
    sends = []

    def boom(*args, **kwargs):
        raise RuntimeError("report exploded")

    def fake_send(summary, notifier=None, already_sent=()):
        sends.append(summary)
        return {"sent": True, "ok": True, "reasons": ["clean_false"],
                "title": "t", "error": ""}

    monkeypatch.setattr(gate.shadow, "build_report", boom)
    monkeypatch.setattr(gate.org_alerts, "send", fake_send)

    rc = _main(control, logs, market)

    assert rc == 2
    assert len(sends) == 1
    assert _window(control)["revoked_at"]
    assert _is_active(market) == 0
    assert _jsonl(logs)[0]["status"] == "error"


def test_halt_check_missing_events_table_fails_closed(tmp_path):
    db = tmp_path / "noevents.db"
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE org_agenda (trade_date TEXT, sync TEXT)")
    conn.commit()

    halted, label = gate._halt_triggered_for_date(conn, TODAY)
    conn.close()

    assert halted is True
    assert label == "halt_check_error:no_agent_events"


def test_gate_fails_when_events_table_missing(tmp_path):
    control = tmp_path / "noevents_gate.db"
    conn = sqlite3.connect(str(control))
    conn.execute(
        "CREATE TABLE org_agenda (trade_date TEXT, sync TEXT, step_no INTEGER,"
        " agent TEXT, depends_on TEXT, status TEXT, updated_at TEXT)")
    for sync in SYNCS:
        conn.execute("INSERT INTO org_agenda VALUES(?,?,?,?,?,?,?)",
                     (TODAY, sync, 1, "agent", "", "done",
                      f"{TODAY}T00:00:00Z"))
    conn.commit()
    conn.close()
    logs = tmp_path / "noevents_logs"
    _write_logs(logs)
    market = tmp_path / "noevents_market.db"
    _make_market(market)

    result = gate.run_gate(control_db=control, log_dir=logs, market_db=market,
                           trade_date=TODAY, now=f"{TODAY}T21:30:00+08:00",
                           calendar=SetCal(), notifier=Recorder())

    assert result["status"] == "failed"
    assert any(note == "halt_check_error:no_agent_events"
               for note in result["notes"])


# ------------------------------------------------- fix round 3 regressions ---

def test_gate_window_boundaries():
    inside = {"20:29": False, "20:30": True, "21:30": True,
              "23:30": True, "23:31": False}
    for clock, expected in inside.items():
        moment = datetime.fromisoformat(f"{TODAY}T{clock}:00+08:00")
        assert gate._in_gate_window(moment) is expected, clock


def test_verdict_paths_are_clock_injected_not_wall_clock(tmp_path):
    """The same fixture yields a verdict at 21:30 and skips at a fake 02:00."""
    control, logs, market = _scene(tmp_path, "clockinject")

    in_window = _run(control, logs, market)  # explicit 21:30
    assert in_window["status"] == "clean"

    out = gate.run_gate(control_db=control, log_dir=logs, market_db=market,
                        trade_date=TODAY, now=f"{TODAY}T02:00:00+08:00",
                        calendar=SetCal())
    assert out["status"] == "skipped_outside_window"
    assert out["demoted"] is False


def test_missed_gate_catch_up_outside_window_skips_without_demoting(
        tmp_path, monkeypatch):
    # A day that would fail if judged; the 09:00 catch-up must not judge it.
    control, logs, market = _scene(tmp_path, "catchup", halt=True)
    _arm(control)
    constructed = []
    monkeypatch.setitem(sys.modules, "src.utils.notify", types.SimpleNamespace(
        Notifier=lambda *a, **k: constructed.append(True)))

    rc = _main(control, logs, market, now=f"{TODAY}T09:00:00+08:00")

    assert rc == 0
    assert constructed == []
    rows = _jsonl(logs)
    assert len(rows) == 1
    assert rows[0]["status"] == "skipped_outside_window"
    assert rows[0]["demoted"] is False
    assert rows[0]["alert"] is None
    assert _is_active(market) == 1
    assert _window(control)["revoked_at"] is None


def test_armed_rejection_outside_allowlist_fails_and_demotes(tmp_path):
    control, logs, market = _scene(
        tmp_path, "rejarmed", rejects=("pretrade:no_today_quote",))
    _arm(control)
    recorder = Recorder()

    result = _run(control, logs, market, notifier=recorder)

    assert result["status"] == "failed"
    assert "rejected:pretrade:no_today_quote" in result["reasons"]
    assert result["demoted"] is True
    assert _is_active(market) == 0
    assert _window(control)["revoked_at"]
    assert len(recorder.calls) == 1


def test_armed_shadow_no_execution_rejection_is_allowed(tmp_path):
    control, logs, market = _scene(
        tmp_path, "allowedrej", rejects=("shadow_no_execution",))
    _arm(control)

    result = _run(control, logs, market)

    assert result["status"] == "clean"
    assert not any(reason.startswith("rejected:")
                   for reason in result["reasons"])
    assert result["demoted"] is False


def test_armed_clean_fill_day_is_clean(tmp_path):
    control, logs, market = _scene(tmp_path, "cleanfill", fill=True)
    _arm(control)

    result = _run(control, logs, market)

    assert result["status"] == "clean"
    assert result["demoted"] is False
    assert not any(reason.startswith("rejected:")
                   for reason in result["reasons"])


def test_shadow_rejections_are_ignored(tmp_path):
    control, logs, market = _scene(
        tmp_path, "rejshadow", rejects=("pretrade:no_today_quote",))

    result = _run(control, logs, market)

    assert result["status"] == "clean"
    assert not any(reason.startswith("rejected:")
                   for reason in result["reasons"])
    assert _is_active(market) == 1
