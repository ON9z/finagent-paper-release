"""Read-only five-day shadow scorecard for the agent org.

Every test builds a temp control DB and a temp log dir; nothing touches the
production paths. The calendar is injected (never loaded) so no test can reach
the network through ``TradingCalendar``.

Contract under test (task P4):

* row per ``(date, sync)`` with agenda / orders / predictions / risk_state /
  dead_letters / alerts_sent / log_clean / reasons;
* ``missing`` (no agenda rows), ``unclean`` (failed/pending, filled, non-normal
  risk, dead letters, ``log_clean is False``), else ``clean``;
* ``log_clean is None`` (no log) is reported as ``log_missing`` but does not
  block, and is counted in ``days_with_missing_log``;
* day clean = all five syncs clean and zero fills;
* ``clean_days=N/M``; exit 0 only when the whole window (>= 5 trading days) is
  clean, 1 otherwise, 2 for ``--days < 1``.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date

import pytest

from scripts import agent_org_shadow_report as report

# 2026-11-24 Tue .. 2026-11-30 Mon (11-28/29 is a weekend).
DATES = ["2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27", "2026-11-30"]
END = "2026-11-30"

ROW_KEYS = {"date", "sync", "status", "agenda", "orders", "predictions",
            "risk_state", "dead_letters", "alerts_sent", "log_clean", "reasons"}


class WeekdayCal:
    """Weekdays are trading days; optional holidays are removed."""

    is_fallback = False

    def __init__(self, holidays=()):
        self.holidays = {h.isoformat() if isinstance(h, date) else h
                         for h in holidays}

    def is_trading_day(self, d):
        return d.weekday() < 5 and d.isoformat() not in self.holidays


class SetCal(WeekdayCal):
    """Only the listed dates are trading days."""

    def __init__(self, days):
        super().__init__()
        self.days = {d.isoformat() if isinstance(d, date) else d for d in days}

    def is_trading_day(self, d):
        return d.isoformat() in self.days


# ----------------------------------------------------------------- setup ----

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


def _make_db(path):
    c = sqlite3.connect(str(path))
    c.executescript(SCHEMA)
    for d in DATES:
        for sync in report.SYNCS:
            for step_no in (1, 2):
                c.execute(
                    "INSERT INTO org_agenda"
                    "(trade_date,sync,step_no,agent,depends_on,status,updated_at)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (d, sync, step_no, f"agent{step_no}", "", "done",
                     f"{d}T00:00:00Z"))
    c.commit()
    c.close()


def _append_log(log_dir, d, sync, clean, extra_lines=()):
    path = log_dir / f"{report.TASK_BY_SYNC[sync]}.log"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ok": clean, "clean": clean, "date": d,
                             "sync": sync}) + "\n")
        for line in extra_lines:
            fh.write(line + "\n")


def _append_raw(log_dir, sync, lines):
    path = log_dir / f"{report.TASK_BY_SYNC[sync]}.log"
    with path.open("a", encoding="utf-8") as fh:
        for line in lines:
            fh.write(line + "\n")


def _write_logs(log_dir, *, skip=(), overrides=None):
    overrides = overrides or {}
    for d in DATES:
        for sync in report.SYNCS:
            if (d, sync) in skip:
                continue
            _append_log(log_dir, d, sync, overrides.get((d, sync), True))


def _exec(db, sql, params=()):
    c = sqlite3.connect(str(db))
    c.execute(sql, params)
    c.commit()
    c.close()


def _event(db, *, ts, event_type, decision_id=None, payload=None,
           actor="tester"):
    _exec(db,
          "INSERT INTO agent_events(ts,decision_id,event_type,payload_json,actor)"
          " VALUES(?,?,?,?,?)",
          (ts, decision_id, event_type, json.dumps(payload or {}), actor))


@pytest.fixture()
def scene(tmp_path):
    db = tmp_path / "control.db"
    logs = tmp_path / "logs"
    logs.mkdir()
    _make_db(db)
    _write_logs(logs)
    return db, logs


def _run(db, logs, extra=(), cal=None, today=None, end=END):
    argv = ["--control-db", str(db), "--log-dir", str(logs)]
    if end is not None:
        argv += ["--end-date", end]
    argv += list(extra)
    return report.main(argv, calendar=cal or WeekdayCal(), today=today)


def _json_run(capsys, db, logs, extra=(), cal=None, today=None, end=END):
    rc = _run(db, logs, extra=("--json", *extra), cal=cal, today=today, end=end)
    return rc, json.loads(capsys.readouterr().out)


# ----------------------------------------------------------------- tests ----

def test_five_clean_days_exit_zero(scene, capsys):
    db, logs = scene
    rc, out = _json_run(capsys, db, logs)

    assert rc == 0
    assert out["ok"] is True
    assert out["clean_days"] == 5
    assert out["required"] == 5
    assert out["window"] == DATES
    assert out["notes"] == []
    assert out["days_with_missing_log"] == 0
    assert [d["status"] for d in out["days"]] == ["clean"] * 5
    for day in out["days"]:
        assert [r["sync"] for r in day["syncs"]] == list(report.SYNCS)
        for row in day["syncs"]:
            assert row["status"] == "clean"
            assert row["log_clean"] is True
            assert row["agenda"] == {"done": 2, "failed": 0, "pending": 0}
            assert row["orders"] == {"submitted": 0, "filled": 0}
            assert row["risk_state"] == "normal"
            assert row["reasons"] == []


def test_pending_sync_makes_that_day_unclean(scene, capsys):
    db, logs = scene
    _exec(db, "UPDATE org_agenda SET status='pending'"
              " WHERE trade_date=? AND sync='decision' AND step_no=1",
          (DATES[2],))
    rc, out = _json_run(capsys, db, logs)

    assert rc == 1
    assert out["clean_days"] == 4
    day = out["days"][2]
    assert day["status"] == "unclean"
    assert "agenda_pending" in day["reasons"]
    row = next(r for r in day["syncs"] if r["sync"] == "decision")
    assert row["status"] == "unclean"
    assert row["agenda"] == {"done": 1, "failed": 0, "pending": 1}
    assert "agenda_pending" in row["reasons"]
    # The other four syncs on that date are still clean.
    assert [r["status"] for r in day["syncs"]] == \
        ["clean", "clean", "unclean", "clean", "clean"]


def test_failed_agenda_step_blocks(scene, capsys):
    db, logs = scene
    _exec(db, "UPDATE org_agenda SET status='failed'"
              " WHERE trade_date=? AND sync='night' AND step_no=2", (DATES[0],))
    rc, out = _json_run(capsys, db, logs)

    row = out["days"][0]["syncs"][-1]
    assert row["agenda"]["failed"] == 1
    assert row["status"] == "unclean"
    assert "agenda_failed" in row["reasons"]
    assert out["clean_days"] == 4 and rc == 1


def test_any_fill_blocks_even_a_shadow_day(scene, capsys):
    db, logs = scene
    decision_id = f"{DATES[1]}:decision:execution_trader"
    _event(db, ts=f"{DATES[1]}T06:45:00Z", event_type="OrderSubmitted",
           decision_id=decision_id, payload={"symbol": "600000"})
    _event(db, ts=f"{DATES[1]}T06:46:00Z", event_type="OrderFilled",
           decision_id=decision_id, payload={"symbol": "600000"})
    rc, out = _json_run(capsys, db, logs)

    day = out["days"][1]
    row = next(r for r in day["syncs"] if r["sync"] == "decision")
    assert row["orders"] == {"submitted": 1, "filled": 1}
    assert row["status"] == "unclean"
    assert "orders_filled" in row["reasons"]
    assert day["orders_filled"] == 1 and day["status"] == "unclean"
    # Another sync of the same date sees none of those events.
    assert next(r for r in day["syncs"] if r["sync"] == "close")["orders"] == \
        {"submitted": 0, "filled": 0}
    assert out["clean_days"] == 4 and rc == 1


def test_allow_live_fills_keeps_the_fill_visible_but_clean(scene, capsys):
    """A live window may fill on purpose; the fill is still reported."""
    db, logs = scene
    decision_id = f"{DATES[1]}:decision:execution_trader"
    _event(db, ts=f"{DATES[1]}T06:45:00Z", event_type="OrderSubmitted",
           decision_id=decision_id, payload={"symbol": "600000"})
    _event(db, ts=f"{DATES[1]}T06:46:00Z", event_type="OrderFilled",
           decision_id=decision_id, payload={"symbol": "600000"})

    rc, out = _json_run(capsys, db, logs, extra=("--allow-live-fills",))

    day = out["days"][1]
    row = next(r for r in day["syncs"] if r["sync"] == "decision")
    assert row["orders"] == {"submitted": 1, "filled": 1}
    assert row["status"] == "clean"
    # The evidence is not erased: the reason and the count are still present.
    assert "orders_filled" in row["reasons"]
    assert day["orders_filled"] == 1 and day["status"] == "clean"
    assert out["clean_days"] == 5 and rc == 0


def test_allow_live_fills_does_not_hide_other_blockers(scene, capsys):
    db, logs = scene
    decision_id = f"{DATES[1]}:decision:execution_trader"
    _event(db, ts=f"{DATES[1]}T06:46:00Z", event_type="OrderFilled",
           decision_id=decision_id, payload={"symbol": "600000"})
    _exec(db, "UPDATE org_agenda SET status='pending'"
              " WHERE trade_date=? AND sync='decision' AND step_no=1",
          (DATES[1],))

    rc, out = _json_run(capsys, db, logs, extra=("--allow-live-fills",))

    day = out["days"][1]
    row = next(r for r in day["syncs"] if r["sync"] == "decision")
    assert row["status"] == "unclean"
    assert "agenda_pending" in row["reasons"]
    assert day["status"] == "unclean"
    assert rc == 1


def test_predictions_are_counted_per_date_and_scored_on_the_entry_date(scene, capsys):
    db, logs = scene
    decision_id = f"{DATES[2]}:decision:execution_trader"
    prediction_id = f"{decision_id}:h1"
    _event(db, ts=f"{DATES[2]}T06:45:00Z", event_type="Prediction",
           decision_id=decision_id,
           payload={"direction": "up", "entry_date": DATES[2],
                    "horizon_days": 1})
    _event(db, ts=f"{DATES[3]}T20:05:00Z", event_type="PredictionScored",
           decision_id=decision_id,
           payload={"prediction_id": prediction_id, "decision_id": decision_id,
                    "entry_date": DATES[2], "horizon_days": 1, "hit": True})
    rc, out = _json_run(capsys, db, logs)

    # Date-level (all syncs of the emission date), like dead_letters.
    assert all(r["predictions"] == {"emitted": 1, "scored": 1}
               for r in out["days"][2]["syncs"])
    # Scored on DATES[3]'s night, but attributed to the emission date.
    assert all(r["predictions"] == {"emitted": 0, "scored": 0}
               for r in out["days"][3]["syncs"])
    # Predictions are reported, not part of the clean verdict.
    assert all(r["status"] == "clean" for r in out["days"][2]["syncs"])
    assert rc == 0


def test_preopen_dec_prediction_scored_at_night_is_counted_once(scene, capsys):
    """A ``dec-<uuid>`` proposal has no sync; it must still be counted."""
    db, logs = scene
    decision_id = "dec-0123456789abcdef"
    prediction_id = f"{decision_id}:h1"
    _event(db, ts=f"{DATES[1]}T08:00:00Z", event_type="Prediction",
           decision_id=decision_id,
           payload={"entry_date": DATES[1], "horizon_days": 1,
                    "direction": "up", "confidence": 0.6})
    _event(db, ts=f"{DATES[4]}T20:05:00Z", event_type="PredictionScored",
           decision_id=decision_id,
           payload={"prediction_id": prediction_id, "decision_id": decision_id,
                    "entry_date": DATES[1], "horizon_days": 1, "hit": True})
    rc, out = _json_run(capsys, db, logs)

    assert all(r["predictions"] == {"emitted": 1, "scored": 1}
               for r in out["days"][1]["syncs"])
    for other in (0, 2, 3, 4):
        assert all(r["predictions"] == {"emitted": 0, "scored": 0}
                   for r in out["days"][other]["syncs"])
    assert rc == 0


def test_log_clean_false_blocks_and_newest_line_wins(scene, capsys):
    db, logs = scene
    # A later re-run of the same (date, sync) records clean:false.
    _append_log(logs, DATES[0], "night", False)
    rc, out = _json_run(capsys, db, logs)

    row = out["days"][0]["syncs"][-1]
    assert row["log_clean"] is False
    assert row["status"] == "unclean"
    assert "log_unclean" in row["reasons"]
    assert out["days"][0]["status"] == "unclean"
    assert out["clean_days"] == 4 and rc == 1


def test_fatal_trailing_line_makes_the_same_dated_verdict_false(scene, capsys):
    """A failed re-run's one-liner is not noise; it invalidates the old verdict."""
    db, logs = scene
    _append_raw(logs, "night", ['{"ok": false, "error": "boom"}'])
    rc, out = _json_run(capsys, db, logs)

    row = out["days"][-1]["syncs"][-1]  # night of the window end date
    assert row["log_clean"] is False
    assert row["status"] == "unclean"
    assert "log_unclean" in row["reasons"]
    assert out["days"][-1]["status"] == "unclean"
    assert out["clean_days"] == 4 and rc == 1
    # Earlier dates are unaffected by a later run's fatal line.
    assert all(r["log_clean"] is True for r in out["days"][0]["syncs"])


def test_missing_log_does_not_block_but_is_counted(scene, capsys):
    db, logs = scene
    # Rebuild the logs without one (date, sync): no line at all for it.
    for path in logs.glob("*.log"):
        path.unlink()
    _write_logs(logs, skip={(DATES[3], "close")})
    rc, out = _json_run(capsys, db, logs)

    row = next(r for r in out["days"][3]["syncs"] if r["sync"] == "close")
    assert row["log_clean"] is None
    assert "log_missing" in row["reasons"]
    assert row["status"] == "clean"  # a missing log never blocks by itself
    assert out["days"][3]["status"] == "clean"
    assert out["clean_days"] == 5
    assert out["days_with_missing_log"] == 1
    assert rc == 0


def test_trailing_garbage_does_not_shadow_an_older_dated_verdict(scene, capsys):
    db, logs = scene
    # Wrapper stderr and a fatal one-liner (no date) land after the summaries.
    # The tail is unparseable, so the *newest* dated verdict is untrusted, but
    # an older date's complete line is not attributed to that crash.
    for sync in report.SYNCS:
        _append_raw(logs, sync, ["WARNING: using default DB",
                                 '{"ok": false, "error": "boom"}',
                                 "Traceback (most recent call last):"])
    rc, out = _json_run(capsys, db, logs)

    assert all(r["log_clean"] is True for r in out["days"][0]["syncs"])
    assert all(r["log_clean"] is None for r in out["days"][-1]["syncs"])
    assert out["days"][-1]["status"] == "unclean"
    assert "logs_missing" in out["days"][-1]["reasons"]
    assert "logs_missing" in out["notes"]
    assert out["clean_days"] == 4
    assert rc == 1


def test_date_without_agenda_rows_is_missing(scene, capsys):
    db, logs = scene
    _exec(db, "DELETE FROM org_agenda WHERE trade_date=?", (DATES[2],))
    rc, out = _json_run(capsys, db, logs)

    day = out["days"][2]
    assert day["status"] == "unclean"
    assert "agenda_missing" in day["reasons"]
    for row in day["syncs"]:
        assert row["status"] == "missing"
        assert row["reasons"][0] == "agenda_missing"
    assert out["clean_days"] == 4 and rc == 1


def test_dead_letter_marks_the_whole_date_unclean(scene, capsys):
    db, logs = scene
    _exec(db, "INSERT INTO agent_messages(message_id,trade_date) VALUES(?,?)",
          ("m1", DATES[1]))
    _exec(db, "INSERT INTO agent_message_state(message_id,status) VALUES(?,?)",
          ("m1", "failed"))
    rc, out = _json_run(capsys, db, logs)

    day = out["days"][1]
    assert day["status"] == "unclean"
    for row in day["syncs"]:
        assert row["dead_letters"] == 1
        assert row["status"] == "unclean"
        assert "dead_letters" in row["reasons"]
    # dead_letters is a per-trade-date total (the table has no sync column).
    assert all(r["dead_letters"] == 0 for r in out["days"][0]["syncs"])
    assert out["clean_days"] == 4 and rc == 1


def test_risk_state_is_replayed_as_of_the_trade_date(scene, capsys):
    db, logs = scene
    _event(db, ts=f"{DATES[3]}T02:00:00Z", event_type="RiskStateChanged",
           payload={"account": "agent_paper", "state": "REDUCE_ONLY",
                    "reason": "agent_failed:risk_officer", "actor": "org_chair"})
    rc, out = _json_run(capsys, db, logs)

    assert all(r["risk_state"] == "normal" for r in out["days"][2]["syncs"])
    # A transition sticks: 11-27 and the following day are both reduced.
    for day in out["days"][3:]:
        for row in day["syncs"]:
            assert row["risk_state"] == "reduce_only"
            assert row["status"] == "unclean"
            assert "risk_state_reduce_only" in row["reasons"]
    assert out["clean_days"] == 3 and rc == 1


def test_risk_state_row_does_not_leak_backwards(scene, capsys):
    db, logs = scene
    # The stored (current) row was changed after the earliest window day.
    _exec(db, "INSERT INTO agent_risk_state(account,state,changed_at)"
              " VALUES(?,?,?)", ("agent_paper", "HALT_ALL", f"{DATES[4]}T01:00:00Z"))
    rc, out = _json_run(capsys, db, logs)

    assert out["days"][0]["syncs"][0]["risk_state"] == "normal"
    assert out["days"][4]["syncs"][0]["risk_state"] == "halt_all"
    assert out["clean_days"] == 4 and rc == 1


def test_alerts_sent_are_reported_date_wide(scene, capsys):
    db, logs = scene
    _exec(db, "INSERT INTO agent_alerts_sent(trade_date,reason,sent_at)"
              " VALUES(?,?,?)", (DATES[2], "dead_letters", f"{DATES[2]}T03:00:00Z"))
    rc, out = _json_run(capsys, db, logs)

    assert all(r["alerts_sent"] == 1 for r in out["days"][2]["syncs"])
    assert all(r["alerts_sent"] == 0 for r in out["days"][3]["syncs"])
    # An alert is an observation, not a blocker.
    assert out["days"][2]["status"] == "clean" and rc == 0


def test_window_skips_weekends_and_holidays(scene, capsys):
    db, logs = scene
    cal = WeekdayCal(holidays={date(2026, 11, 26)})  # Thursday holiday
    rc, out = _json_run(capsys, db, logs, cal=cal)

    assert out["window"] == ["2026-11-23", "2026-11-24", "2026-11-25",
                             "2026-11-27", "2026-11-30"]
    assert "2026-11-26" not in out["window"]
    assert "2026-11-28" not in out["window"]
    assert "2026-11-29" not in out["window"]
    # 2026-11-23 has no agenda rows in this fixture -> window is not all clean.
    assert out["days"][0]["status"] == "unclean"
    assert rc == 1


def test_short_window_is_explicitly_noted(tmp_path, capsys):
    db = tmp_path / "control.db"
    logs = tmp_path / "logs"
    logs.mkdir()
    _make_db(db)
    _write_logs(logs)
    # Only two of the five requested trading days exist on this calendar.
    cal = SetCal(DATES[3:])
    rc, out = _json_run(capsys, db, logs, cal=cal)

    assert out["window"] == DATES[3:]
    assert out["clean_days"] == 2
    assert out["ok"] is False
    assert any(n.startswith("window_short") for n in out["notes"])
    assert rc == 1


def test_days_below_one_exits_2(scene):
    db, logs = scene
    assert _run(db, logs, extra=("--days", "0")) == 2
    assert _run(db, logs, extra=("--days", "-3")) == 2


def test_json_shape_matches_the_contract(scene, capsys):
    db, logs = scene
    rc, out = _json_run(capsys, db, logs)

    assert rc == 0
    assert set(out) >= {"window", "days", "clean_days", "required", "ok",
                        "notes", "days_with_missing_log"}
    assert out["window"] == DATES
    assert len(out["days"]) == 5
    for day in out["days"]:
        assert set(day) >= {"date", "status", "syncs", "reasons"}
        assert len(day["syncs"]) == 5
        for row in day["syncs"]:
            assert set(row) == ROW_KEYS
            assert set(row["agenda"]) == {"done", "failed", "pending"}
            assert set(row["orders"]) == {"submitted", "filled"}
            assert set(row["predictions"]) == {"emitted", "scored"}
            assert row["status"] in {"clean", "unclean", "missing"}
            assert row["risk_state"] in {"normal", "reduce_only", "halt_all",
                                         "unknown"}


def test_missing_control_db_is_not_created(tmp_path, capsys):
    db = tmp_path / "absent.db"
    logs = tmp_path / "logs"
    logs.mkdir()
    rc, out = _json_run(capsys, db, logs)

    assert not db.exists(), "the report must never create the control DB"
    assert rc == 1
    assert "control_db_missing" in out["notes"]
    assert out["clean_days"] == 0
    for day in out["days"]:
        assert day["status"] == "unclean"
        assert all(r["status"] == "missing" for r in day["syncs"])


def test_unreadable_control_db_is_noted(tmp_path, capsys):
    db = tmp_path / "broken.db"
    db.write_bytes(b"this is not a sqlite database")
    logs = tmp_path / "logs"
    logs.mkdir()
    _write_logs(logs)
    rc, out = _json_run(capsys, db, logs)

    assert "control_db_unreadable" in out["notes"]
    assert rc == 1
    assert out["clean_days"] == 0


def test_no_log_evidence_at_all_is_never_green(tmp_path, capsys):
    # Five agenda-clean days, but the log directory does not exist (absent /
    # misdirected / rotated). Missing logs must not certify a green day.
    db = tmp_path / "control.db"
    _make_db(db)
    missing_logs = tmp_path / "no_such_log_dir"
    rc, out = _json_run(capsys, db, missing_logs)

    assert rc == 1
    assert out["clean_days"] == 0
    assert out["days_with_missing_log"] == 5
    assert "logs_missing" in out["notes"]
    for day in out["days"]:
        assert day["status"] == "unclean"
        assert "logs_missing" in day["reasons"]
        assert all(r["log_clean"] is None for r in day["syncs"])
        assert all(r["status"] == "clean" for r in day["syncs"])


def test_unrecognized_risk_state_is_unknown_not_normal(scene, capsys):
    db, logs = scene
    _event(db, ts=f"{DATES[3]}T02:00:00Z", event_type="RiskStateChanged",
           payload={"account": "agent_paper", "state": "PAUSED",
                    "reason": "external", "actor": "operator"})
    rc, out = _json_run(capsys, db, logs)

    assert all(r["risk_state"] == "normal" for r in out["days"][2]["syncs"])
    for day in out["days"][3:]:
        for row in day["syncs"]:
            assert row["risk_state"] == "unknown"
            assert row["status"] == "unclean"
            assert "risk_state" in row["reasons"]
    assert out["clean_days"] == 3 and rc == 1


def test_short_window_is_never_ok_even_if_clean(tmp_path, capsys):
    # Five clean days exist, but seven were requested: missing evidence is
    # not a pass.
    db = tmp_path / "control.db"
    logs = tmp_path / "logs"
    logs.mkdir()
    _make_db(db)
    _write_logs(logs)
    cal = SetCal(DATES)
    rc, out = _json_run(capsys, db, logs, extra=("--days", "7"), cal=cal)

    assert out["window"] == DATES
    assert out["clean_days"] == 5
    assert out["ok"] is False
    assert any(n.startswith("window_short") for n in out["notes"])
    assert rc == 1


def test_human_output_has_the_clean_days_line(scene, capsys):
    db, logs = scene
    rc = _run(db, logs)
    text = capsys.readouterr().out

    assert rc == 0
    assert "clean_days=5/5" in text
    for sync in report.SYNCS:
        assert text.count(f" {sync} ") >= 5  # one row per day
    assert "DAY" in text


def test_calendar_fallback_note_and_today_default(scene, capsys):
    db, logs = scene
    cal = WeekdayCal()
    cal.is_fallback = True
    # No --end-date: the fallback calendar forces "today" per the contract.
    rc, out = _json_run(capsys, db, logs, cal=cal, today=date(2026, 11, 30),
                        end=None)

    assert "calendar_fallback" in out["notes"]
    assert out["window"] == DATES
    assert rc == 0


def test_default_end_date_uses_most_recent_trading_day(scene, capsys):
    db, logs = scene

    class Cal(WeekdayCal):
        def most_recent_trading_day(self):
            return date(2026, 11, 30)

    rc, out = _json_run(capsys, db, logs, cal=Cal(), today=date(2026, 12, 1),
                        end=None)
    assert out["window"] == DATES
    assert rc == 0


def test_truncated_final_line_nulls_the_same_dated_verdict(scene, capsys):
    db, logs = scene
    # A crash mid-write: the last physical line is a partial JSON summary for
    # the newest date. The complete line for that date before it must not win.
    _append_raw(logs, "night",
                ['{"date": "2026-11-30", "sync": "night", "clean": tru'])
    assert report.read_log_clean(logs, "night", DATES[4]) is None
    # An older date keeps its own complete verdict: the broken tail belongs to
    # a later run, not to it.
    assert report.read_log_clean(logs, "night", DATES[0]) is True

    rc, out = _json_run(capsys, db, logs)
    row = out["days"][4]["syncs"][-1]
    assert row["log_clean"] is None
    assert "log_missing" in row["reasons"]
    assert out["days"][4]["status"] == "clean"  # one null log does not block
    assert out["days_with_missing_log"] == 1
    assert rc == 0


def test_missing_calendar_cache_uses_weekday_fallback_without_loading(
        tmp_path, monkeypatch):
    import src.utils.calendar as calmod

    monkeypatch.setattr(report, "_calendar_cache_path",
                        lambda: tmp_path / "absent_calendar.json")

    class MustNotConstruct:
        def __init__(self):
            raise AssertionError("TradingCalendar must not be constructed")

    monkeypatch.setattr(calmod, "TradingCalendar", MustNotConstruct)
    cal, notes = report._load_calendar()

    assert isinstance(cal, report.WeekdayCalendar)
    assert cal.is_fallback is True
    assert "calendar_fallback" in notes


def test_exit_decision_fill_blocks_the_decision_sync(scene, capsys):
    """C7b: an order citing ``{date}:exit:{symbol}`` belongs to that date's
    decision sync. A fill there must be visible and block the day (with
    ``--allow-live-fills`` off), not vanish because the prefix differs."""
    db, logs = scene
    decision_id = f"{DATES[1]}:exit:600000"
    _event(db, ts=f"{DATES[1]}T06:45:00Z", event_type="OrderSubmitted",
           decision_id=decision_id, payload={"symbol": "600000"})
    _event(db, ts=f"{DATES[1]}T06:46:00Z", event_type="OrderFilled",
           decision_id=decision_id, payload={"symbol": "600000"})

    rc, out = _json_run(capsys, db, logs)

    day = out["days"][1]
    row = next(r for r in day["syncs"] if r["sync"] == "decision")
    assert row["orders"] == {"submitted": 1, "filled": 1}
    assert "orders_filled" in row["reasons"]
    assert row["status"] == "unclean"
    assert day["status"] == "unclean" and out["clean_days"] == 4 and rc == 1
    # Another sync of the same date still sees none of those events.
    assert next(r for r in day["syncs"] if r["sync"] == "close")["orders"] == \
        {"submitted": 0, "filled": 0}
