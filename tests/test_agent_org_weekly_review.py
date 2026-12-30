"""Weekly read-only review of the agent org (C8).

Every test builds temp control/market DBs and a temp log dir; nothing touches
the production paths. The calendar is injected so no test can reach the
network through ``TradingCalendar``.

Contract under test (task C8):

* the whole shadow scorecard is nested under ``shadow`` (reused, not
  re-scored);
* one ``MetaAuditReport`` (``ok``/``findings``) and one ``LearningReport``
  (``predictions``) entry per window day, ``null`` when absent;
* ``nav`` = start/end/cumulative return/max drawdown for ``agent_paper``,
  bounded to the window;
* missing tables => ``null`` + note, never a crash;
* exit 0 only when the scorecard window is ok, 1 otherwise, 2 for bad args;
* every connection is read-only: an INSERT through the script's own
  connection must raise.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date

import pytest

from scripts import agent_org_weekly_review as weekly
from scripts import agent_org_shadow_report as shadow

# 2026-11-24 Tue .. 2026-11-30 Mon (11-28/29 is a weekend).
DATES = ["2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27", "2026-11-30"]
END = "2026-11-30"
ACCOUNT = "agent_paper"

# 100000 -> 101000 -> 100000 -> 99000 -> 102000
NAV_VALUES = [100000.0, 101000.0, 100000.0, 99000.0, 102000.0]
# peak 101000, trough 99000 => 2000 / 101000
EXPECTED_DRAWDOWN = 2000.0 / 101000.0
EXPECTED_RETURN = 102000.0 / 100000.0 - 1.0


class WeekdayCal:
    """Weekdays are trading days; optional holidays are removed."""

    is_fallback = False

    def __init__(self, holidays=()):
        self.holidays = {h.isoformat() if isinstance(h, date) else h
                         for h in holidays}

    def is_trading_day(self, d):
        return d.weekday() < 5 and d.isoformat() not in self.holidays


# ----------------------------------------------------------------- setup ----

CONTROL_SCHEMA = """
CREATE TABLE org_agenda (
    trade_date TEXT NOT NULL, sync TEXT NOT NULL, step_no INTEGER NOT NULL,
    agent TEXT NOT NULL, depends_on TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending', updated_at TEXT NOT NULL,
    PRIMARY KEY(trade_date, sync, step_no));
CREATE TABLE agent_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL,
    decision_id TEXT, event_type TEXT NOT NULL, payload_json TEXT NOT NULL,
    actor TEXT NOT NULL, schema_version INTEGER NOT NULL DEFAULT 1);
CREATE TABLE agent_messages (
    message_id TEXT PRIMARY KEY, trade_date TEXT NOT NULL);
CREATE TABLE agent_message_state (
    message_id TEXT PRIMARY KEY, status TEXT NOT NULL);
CREATE TABLE agent_risk_state (
    account TEXT PRIMARY KEY, state TEXT NOT NULL, changed_at TEXT NOT NULL);
CREATE TABLE agent_alerts_sent (
    trade_date TEXT NOT NULL, reason TEXT NOT NULL, sent_at TEXT NOT NULL,
    PRIMARY KEY(trade_date, reason));
"""

ARTIFACT_SCHEMA = """
CREATE TABLE agent_artifacts (
    artifact_id TEXT PRIMARY KEY,
    effect_id   TEXT NOT NULL,
    agent_id    TEXT NOT NULL,
    type        TEXT NOT NULL,
    ordinal     INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL,
    evidence_refs_json TEXT NOT NULL,
    source_event_ids_json TEXT NOT NULL,
    as_of       TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    UNIQUE(effect_id, type, ordinal));
"""

MARKET_SCHEMA = """
CREATE TABLE sim_portfolios (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, cash REAL NOT NULL);
CREATE TABLE sim_daily_snapshots (
    portfolio_id INTEGER NOT NULL, date TEXT NOT NULL,
    total_value REAL NOT NULL, daily_return REAL,
    UNIQUE(portfolio_id, date));
"""


def _make_control_db(path, *, with_artifacts=True):
    c = sqlite3.connect(str(path))
    c.executescript(CONTROL_SCHEMA)
    if with_artifacts:
        c.executescript(ARTIFACT_SCHEMA)
    for d in DATES:
        for sync in shadow.SYNCS:
            for step_no in (1, 2):
                c.execute(
                    "INSERT INTO org_agenda"
                    "(trade_date,sync,step_no,agent,depends_on,status,updated_at)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (d, sync, step_no, f"agent{step_no}", "", "done",
                     f"{d}T00:00:00Z"))
    c.commit()
    c.close()


def _make_market_db(path, values=NAV_VALUES):
    c = sqlite3.connect(str(path))
    c.executescript(MARKET_SCHEMA)
    # A decoy portfolio with a tempting NAV series: resolution must be by name.
    c.execute("INSERT INTO sim_portfolios(id,name,cash) VALUES(1,'main_paper',1.0)")
    c.execute("INSERT INTO sim_portfolios(id,name,cash) VALUES(7,?,0.0)",
              (ACCOUNT,))
    # Out-of-window rows must not move start/end.
    c.execute("INSERT INTO sim_daily_snapshots(portfolio_id,date,total_value,"
              "daily_return) VALUES(7,'2026-11-20',1.0,0.0)")
    c.execute("INSERT INTO sim_daily_snapshots(portfolio_id,date,total_value,"
              "daily_return) VALUES(7,'2026-12-02',9.0,0.0)")
    c.execute("INSERT INTO sim_daily_snapshots(portfolio_id,date,total_value,"
              "daily_return) VALUES(1,'2026-11-24',123.0,0.0)")
    for d, value in zip(DATES, values):
        c.execute("INSERT INTO sim_daily_snapshots(portfolio_id,date,total_value,"
                  "daily_return) VALUES(7,?,?,0.0)", (d, value))
    c.commit()
    c.close()


def _artifact(db, *, artifact_type, trade_date, payload, as_of=None,
              effect_id=None, artifact_id=None):
    effect_id = effect_id or f"{trade_date}:night:0:{artifact_type}"
    payload_json = payload if isinstance(payload, str) else json.dumps(payload)
    c = sqlite3.connect(str(db))
    c.execute(
        "INSERT INTO agent_artifacts(artifact_id,effect_id,agent_id,type,"
        "payload_json,evidence_refs_json,source_event_ids_json,as_of,"
        "content_hash,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (artifact_id or f"art-{artifact_type}-{trade_date}", effect_id,
         "meta_auditor", artifact_type, payload_json, "[]", "[]",
         as_of or f"{trade_date}T12:05:02+00:00", "hash",
         as_of or f"{trade_date}T12:05:02+00:00"))
    c.commit()
    c.close()


def _write_artifacts(db, *, skip_learning=(), override_meta=None):
    override_meta = override_meta or {}
    for d in DATES:
        meta = override_meta.get(d, {"ok": True, "findings": [],
                                     "counts": {"dead_letters": 0}})
        _artifact(db, artifact_type="MetaAuditReport", trade_date=d,
                  payload=meta, effect_id=f"{d}:night:2:meta_auditor")
        if d in skip_learning:
            continue
        _artifact(db, artifact_type="LearningReport", trade_date=d,
                  payload={"trade_date": d,
                           "predictions": {"events": 2, "scored": 1,
                                           "pending": 1, "brier": 0.25},
                           "note": "ok"},
                  effect_id=f"{d}:night:0:learning_officer")


def _append_log(log_dir, d, sync, clean):
    path = log_dir / f"{shadow.TASK_BY_SYNC[sync]}.log"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ok": clean, "clean": clean, "date": d,
                             "sync": sync}) + "\n")


def _write_logs(log_dir):
    for d in DATES:
        for sync in shadow.SYNCS:
            _append_log(log_dir, d, sync, True)


def _exec(db, sql, params=()):
    c = sqlite3.connect(str(db))
    c.execute(sql, params)
    c.commit()
    c.close()


@pytest.fixture()
def scene(tmp_path):
    control = tmp_path / "control.db"
    market = tmp_path / "market.db"
    logs = tmp_path / "logs"
    logs.mkdir()
    _make_control_db(control)
    _write_artifacts(control)
    _make_market_db(market)
    _write_logs(logs)
    return control, market, logs


def _run(control, market, logs, extra=(), cal=None, end=END):
    argv = ["--control-db", str(control), "--market-db", str(market),
            "--log-dir", str(logs)]
    if end is not None:
        argv += ["--end-date", end]
    argv += list(extra)
    return weekly.main(argv, calendar=cal or WeekdayCal())


def _json_run(capsys, control, market, logs, extra=(), cal=None, end=END):
    rc = _run(control, market, logs, extra=("--json", *extra), cal=cal,
              end=end)
    return rc, json.loads(capsys.readouterr().out)


# ----------------------------------------------------------------- tests ----

def test_five_clean_days_with_artifacts_and_nav_exit_zero(scene, capsys):
    control, market, logs = scene
    rc, out = _json_run(capsys, control, market, logs)

    assert rc == 0
    assert out["window"] == DATES
    assert out["shadow"]["ok"] is True
    assert out["shadow"]["clean_days"] == 5
    assert out["notes"] == []

    # One entry per window day, in window order.
    assert [entry["date"] for entry in out["meta_audit"]] == DATES
    assert [entry["date"] for entry in out["learning"]] == DATES
    for entry in out["meta_audit"]:
        assert entry["ok"] is True and entry["findings"] == []
    for entry in out["learning"]:
        assert entry["predictions"]["events"] == 2
        assert entry["predictions"]["brier"] == 0.25

    # NAV is the agent_paper series, bounded to the window: the out-of-window
    # 100000 -> 1.0 row and the decoy main_paper row are excluded.
    nav = out["nav"]
    assert nav["start"] == 100000.0
    assert nav["end"] == 102000.0
    assert nav["ret"] == pytest.approx(EXPECTED_RETURN)
    assert nav["max_drawdown"] == pytest.approx(EXPECTED_DRAWDOWN)


def test_max_drawdown_hand_check_is_peak_to_trough(scene):
    """peak 101000 -> trough 99000 = 2000/101000; the later peak is ignored."""
    control, market, logs = scene
    review = weekly.build_review(
        control_db=control, market_db=market, log_dir=logs, days=5,
        end_date=END, calendar=WeekdayCal())

    assert review["nav"]["max_drawdown"] == pytest.approx(2000.0 / 101000.0)
    # 2000/100000 would be a different (first-value) denominator; pin it.
    assert review["nav"]["max_drawdown"] != pytest.approx(2000.0 / 100000.0)
    assert weekly._max_drawdown([100.0, 90.0, 95.0]) == pytest.approx(0.10)
    assert weekly._max_drawdown([90.0, 100.0, 110.0]) == 0.0
    assert weekly._max_drawdown([100.0]) == 0.0


def test_one_unclean_day_exits_one(scene, capsys):
    control, market, logs = scene
    _exec(control, "UPDATE org_agenda SET status='pending'"
                   " WHERE trade_date=? AND sync='decision' AND step_no=1",
          (DATES[2],))
    rc, out = _json_run(capsys, control, market, logs)

    assert rc == 1
    assert out["shadow"]["clean_days"] == 4
    assert out["shadow"]["ok"] is False
    # The artifact/NAV side still reports; only the scorecard gate changed.
    assert [entry["date"] for entry in out["meta_audit"]] == DATES
    assert out["nav"]["max_drawdown"] == pytest.approx(EXPECTED_DRAWDOWN)


def test_meta_audit_findings_are_reported_but_do_not_change_the_gate(scene, capsys):
    control, market, logs = scene
    _exec(control,
          "UPDATE agent_artifacts SET payload_json=? WHERE type='MetaAuditReport'"
          " AND effect_id LIKE ?",
          (json.dumps({"ok": False,
                       "findings": [{"code": "dead_letters", "severity": "high",
                                     "detail": "failed_messages=1"}]}),
           f"{DATES[1]}:%"))
    rc, out = _json_run(capsys, control, market, logs)

    entry = out["meta_audit"][1]
    assert entry["ok"] is False
    assert entry["findings"] == [{"code": "dead_letters", "severity": "high",
                                  "detail": "failed_messages=1"}]
    # Informational: the exit code is the scorecard's.
    assert rc == 0


def test_artifact_date_prefers_effect_id_over_a_cross_midnight_as_of(scene, capsys):
    """A night run's as_of can be the next UTC day; the trade date wins."""
    control, market, logs = scene
    _exec(control, "DELETE FROM agent_artifacts WHERE type='MetaAuditReport'"
                   " AND effect_id LIKE ?", (f"{DATES[4]}:%",))
    _artifact(control, artifact_type="MetaAuditReport", trade_date=DATES[4],
              payload={"ok": True, "findings": []},
              effect_id=f"{DATES[4]}:night:2:meta_auditor",
              as_of="2026-12-01T00:05:00+00:00")
    rc, out = _json_run(capsys, control, market, logs)

    assert out["meta_audit"][-1]["date"] == DATES[4]
    assert out["meta_audit"][-1]["ok"] is True
    assert rc == 0


def test_missing_agent_artifacts_table_is_null_plus_note(tmp_path, capsys):
    control = tmp_path / "control.db"
    market = tmp_path / "market.db"
    logs = tmp_path / "logs"
    logs.mkdir()
    _make_control_db(control, with_artifacts=False)
    _make_market_db(market)
    _write_logs(logs)
    rc, out = _json_run(capsys, control, market, logs)

    assert out["meta_audit"] is None
    assert out["learning"] is None
    assert "agent_artifacts_missing" in out["notes"]
    assert rc == 0  # the shadow side is still complete
    assert out["nav"]["max_drawdown"] == pytest.approx(EXPECTED_DRAWDOWN)


def test_missing_artifact_day_is_explicit_null_and_noted(scene, capsys):
    control, market, logs = scene
    _exec(control, "DELETE FROM agent_artifacts WHERE type='LearningReport'"
                   " AND effect_id LIKE ?", (f"{DATES[3]}:%",))
    rc, out = _json_run(capsys, control, market, logs)

    assert out["learning"][3] == {"date": DATES[3], "predictions": None}
    assert f"learning_missing:{DATES[3]}" in out["notes"]
    assert out["meta_audit"][3]["ok"] is True
    assert rc == 0


def test_missing_market_db_is_null_plus_note(scene, tmp_path, capsys):
    control, _market, logs = scene
    absent = tmp_path / "absent_market.db"
    rc, out = _json_run(capsys, control, absent, logs)

    assert out["nav"] is None
    assert "market_db_missing" in out["notes"]
    assert not absent.exists(), "the review must never create the market DB"
    assert rc == 0  # a missing NAV does not make the scorecard unclean


def test_missing_market_tables_are_null_plus_note(scene, tmp_path, capsys):
    control, _market, logs = scene
    market = tmp_path / "empty_market.db"
    sqlite3.connect(str(market)).close()
    rc, out = _json_run(capsys, control, market, logs)

    assert out["nav"] is None
    assert "sim_portfolios_missing" in out["notes"]
    assert rc == 0


def test_missing_agent_paper_portfolio_is_null_plus_note(scene, tmp_path, capsys):
    control, _market, logs = scene
    market = tmp_path / "other_market.db"
    c = sqlite3.connect(str(market))
    c.executescript(MARKET_SCHEMA)
    c.execute("INSERT INTO sim_portfolios(id,name,cash)"
              " VALUES(1,'main_paper',1.0)")
    c.commit()
    c.close()
    rc, out = _json_run(capsys, control, market, logs)

    assert out["nav"] is None
    assert "agent_paper_portfolio_missing" in out["notes"]
    assert rc == 0


def test_single_nav_point_is_zero_return_not_null(scene, tmp_path, capsys):
    control, _market, logs = scene
    market = tmp_path / "short_market.db"
    _make_market_db(market, values=[100000.0])
    # Only DATES[0] is inserted by _make_market_db's zip when values has one
    # element, so the rest of the window has no snapshot.
    rc, out = _json_run(capsys, control, market, logs)

    assert out["nav"] == {"start": 100000.0, "end": 100000.0, "ret": 0.0,
                          "max_drawdown": 0.0}
    assert "nav_single_point" in out["notes"]
    assert rc == 0


def test_allow_live_fills_defaults_on_but_can_be_turned_off(scene, capsys):
    control, market, logs = scene
    decision_id = f"{DATES[1]}:decision:execution_trader"
    _exec(control,
          "INSERT INTO agent_events(ts,decision_id,event_type,payload_json,actor)"
          " VALUES(?,?,?,?,?)",
          (f"{DATES[1]}T06:46:00Z", decision_id, "OrderFilled", "{}", "tester"))

    rc, out = _json_run(capsys, control, market, logs)
    # Default: the live fill is expected paper execution and does not block.
    assert out["shadow"]["days"][1]["orders_filled"] == 1
    assert out["shadow"]["days"][1]["status"] == "clean"
    assert rc == 0

    rc, out = _json_run(capsys, control, market, logs,
                        extra=("--no-allow-live-fills",))
    assert out["shadow"]["days"][1]["status"] == "unclean"
    assert "orders_filled" in out["shadow"]["days"][1]["reasons"]
    assert rc == 1


def test_readonly_connection_rejects_writes(scene):
    control, market, _logs = scene
    # Each INSERT targets a table that *does* exist in that DB, so the
    # rejection is the read-only mode, not "no such table".
    attempts = [
        (control, "INSERT INTO org_agenda(trade_date,sync,step_no,agent,"
                  "status,updated_at) VALUES('2026-11-24','preopen',99,"
                  "'evil','done','x')"),
        (market, "INSERT INTO sim_portfolios(id,name,cash)"
                 " VALUES(99,'evil',1.0)"),
    ]
    for path, sql in attempts:
        conn, status = weekly._open_readonly(path)
        assert status is None and conn is not None
        try:
            assert conn.execute("PRAGMA query_only").fetchone()[0] == 1
            with pytest.raises(sqlite3.OperationalError):
                conn.execute(sql)
        finally:
            conn.close()
    # The failed writes left no trace.
    assert sqlite3.connect(str(market)).execute(
        "SELECT COUNT(*) FROM sim_portfolios WHERE id=99").fetchone()[0] == 0


def test_writes_through_the_mode_ro_uri_fail(tmp_path):
    db = tmp_path / "ro.db"
    sqlite3.connect(str(db)).execute(
        "CREATE TABLE t(x INTEGER)").connection.commit()
    conn = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("INSERT INTO t(x) VALUES(1)")
    finally:
        conn.close()


def test_bad_arguments_exit_two(scene):
    control, market, logs = scene
    assert _run(control, market, logs, extra=("--days", "0")) == 2
    assert _run(control, market, logs, extra=("--days", "-3")) == 2
    assert _run(control, market, logs, end="2026-13-01") == 2
    assert _run(control, market, logs, end="not-a-date") == 2


def test_json_shape_matches_the_contract(scene, capsys):
    control, market, logs = scene
    rc, out = _json_run(capsys, control, market, logs)

    assert rc == 0
    assert set(out) == {"window", "shadow", "meta_audit", "learning", "nav",
                        "notes"}
    assert set(out["shadow"]) >= {"window", "days", "clean_days", "required",
                                  "ok", "notes"}
    for entry in out["meta_audit"]:
        assert set(entry) == {"date", "ok", "findings"}
    for entry in out["learning"]:
        assert set(entry) == {"date", "predictions"}
    assert set(out["nav"]) == {"start", "end", "ret", "max_drawdown"}


def test_human_output_has_nav_and_clean_days(scene, capsys):
    control, market, logs = scene
    rc = _run(control, market, logs)
    text = capsys.readouterr().out

    assert rc == 0
    assert "clean_days=5/5" in text
    assert "max_drawdown=0.019802" in text
    assert "nav: start=100000.00 end=102000.00" in text
    assert "MetaAuditReport" not in text  # only rendered values, not types
