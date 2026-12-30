"""Tests for ``scripts/agent_minute_collect.py`` (the standalone sweep).

Temp market/minute-bars DBs only, an injected fake client, an injected
calendar and injected clocks: no network, no production DB, no web_server.
"""
from __future__ import annotations

import io
import json
import sqlite3
from datetime import datetime, time as _time, timedelta
from pathlib import Path

import pandas as pd
import pytest

from scripts import agent_minute_collect as sweep

BASE = datetime(2026, 12, 1, 10, 0, 0)


class FakeCalendar:
    def __init__(self, trading_days):
        self._days = set(trading_days)
        self.is_fallback = False

    def is_trading_day(self, d):
        return d in self._days


class FakeClient:
    def __init__(self):
        self.calls = []

    def get_stock_quotes(self, codes):
        self.calls.append(list(codes))
        return pd.DataFrame({
            "code": list(codes),
            "price": [10.0] * len(codes),
            "volume": [100.0] * len(codes),
            "amount": [1000.0] * len(codes),
            "change_pct": [0.5] * len(codes),
        })


class SteppingClock:
    """A monotonic source that advances a fixed amount on every read."""

    def __init__(self, step: float):
        self.step = step
        self.value = 0.0

    def __call__(self):
        self.value += self.step
        return self.value


class CountingNow:
    """A fixed trading-time clock that advances one second per read."""

    def __init__(self, start: datetime = BASE):
        self._next = start

    def __call__(self):
        value = self._next
        self._next = value + timedelta(seconds=1)
        return value


def _market_db(path: Path, n: int = 120) -> Path:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE stocks (code TEXT, delist_date TEXT)")
    conn.executemany("INSERT INTO stocks VALUES (?,NULL)",
                     [(f"{i:06d}",) for i in range(1, n + 1)])
    conn.commit()
    conn.close()
    return path


def _rows(db: Path):
    conn = sqlite3.connect(db)
    try:
        return conn.execute(
            "SELECT date, run_ts, expected_codes, returned_codes, batches_ok, "
            "batches_failed, last_cursor FROM minute_coverage_daily "
            "ORDER BY run_ts").fetchall()
    finally:
        conn.close()


def _config(tmp_path, *, sweep_seconds=150.0):
    return sweep.SweepConfig(
        minute_bars_db=str(tmp_path / "bars.db"),
        market_db=str(_market_db(tmp_path / "market.db")),
        control_db=str(tmp_path / "control.db"),
        sweep_seconds=sweep_seconds,
        until=(_time(11, 35), _time(15, 5)),
        interround_seconds=0,
    )


# ------------------------------------------------------------------ parsing ---

def test_parse_until_accepts_a_list_and_sorts_it():
    assert sweep.parse_until("15:05,11:35") == (_time(11, 35), _time(15, 5))
    assert sweep.parse_until("11:35") == (_time(11, 35),)
    with pytest.raises(ValueError):
        sweep.parse_until("")
    with pytest.raises(ValueError):
        sweep.parse_until("25:00")


def test_next_boundary_picks_the_first_one_at_or_after_now():
    boundaries = (_time(11, 35), _time(15, 5))
    assert sweep.next_boundary(boundaries, datetime(2026, 12, 1, 9, 25)) \
        == _time(11, 35)
    assert sweep.next_boundary(boundaries, datetime(2026, 12, 1, 12, 55)) \
        == _time(15, 5)
    assert sweep.next_boundary(boundaries, datetime(2026, 12, 1, 15, 6)) is None


def test_sessions_cover_the_two_windows_and_not_the_lunch_break():
    assert sweep.in_session(_time(9, 25))
    assert sweep.in_session(_time(11, 35))
    assert sweep.in_session(_time(12, 55))
    assert sweep.in_session(_time(15, 5))
    assert not sweep.in_session(_time(11, 40))
    assert not sweep.in_session(_time(9, 0))
    assert not sweep.in_session(_time(15, 6))


# --------------------------------------------------------------------- run ----

def test_two_rounds_advance_the_cursor_and_write_two_coverage_rows(tmp_path):
    config = _config(tmp_path)
    fake = FakeClient()
    out = io.StringIO()

    summary = sweep.run(
        config, client=fake, calendar=FakeCalendar({BASE.date()}),
        now_fn=CountingNow(), monotonic=SteppingClock(40.0),
        sleep=lambda _s: None, max_rounds=2, out=out)

    assert summary["status"] == "completed"
    assert summary["rounds"] == 2

    rows = _rows(Path(config.minute_bars_db))
    assert len(rows) == 2
    # 120 codes / 50 = 3 batches; a 150s budget at 40s per read allows two.
    assert [row[6] for row in rows] == [2, 1]   # last_cursor advances
    assert all(row[2] == 120 for row in rows)   # expected_codes
    assert all(row[4] == 2 for row in rows)     # batches_ok
    # Round 1 requests batches 0+1 (50+50); round 2 resumes at 2 (20) then 0.
    assert [row[3] for row in rows] == [100, 70]  # returned_codes

    events = [json.loads(line) for line in out.getvalue().splitlines()]
    assert [event["event"] for event in events] == ["sweep", "sweep"]
    assert events[0]["last_cursor"] == 2 and events[1]["last_cursor"] == 1


def test_rounds_are_bounded_by_sweep_seconds(tmp_path):
    config = _config(tmp_path)
    summary = sweep.run(
        config, client=FakeClient(), calendar=FakeCalendar({BASE.date()}),
        now_fn=CountingNow(), monotonic=SteppingClock(40.0),
        sleep=lambda _s: None, max_rounds=1, out=io.StringIO())

    # Two of three batches fit in a 150s budget at 40s per clock read.
    assert summary["batches_ok"] == 2
    assert summary["last_cursor"] == 2


def test_non_trading_day_exits_zero_with_a_note(tmp_path, capsys):
    config = _config(tmp_path)
    out = io.StringIO()
    summary = sweep.run(config, client=FakeClient(),
                        calendar=FakeCalendar(set()), now_fn=CountingNow(),
                        monotonic=SteppingClock(1.0), sleep=lambda _s: None,
                        out=out)
    assert summary["status"] == "skipped"
    assert summary["reason"] == "non_trading_day"
    assert summary["rounds"] == 0
    # The collector (and its DB) is constructed only after the calendar gate.
    assert not Path(config.minute_bars_db).exists()


def test_main_returns_zero_on_a_non_trading_day(tmp_path, capsys):
    market = _market_db(tmp_path / "market.db")
    rc = sweep.main(
        ["--minute-bars-db", str(tmp_path / "bars.db"),
         "--market-db", str(market),
         "--control-db", str(tmp_path / "control.db")],
        client=FakeClient(), calendar=FakeCalendar(set()), now_fn=CountingNow(),
        monotonic=SteppingClock(1.0), sleep=lambda _s: None)
    assert rc == 0
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["status"] == "skipped"
    assert payload["reason"] == "non_trading_day"


def test_outside_the_session_exits_zero_without_sweeping(tmp_path):
    early = datetime(2026, 12, 1, 9, 0, 0)
    config = _config(tmp_path)
    summary = sweep.run(config, client=FakeClient(),
                        calendar=FakeCalendar({early.date()}),
                        now_fn=lambda: early, monotonic=SteppingClock(1.0),
                        sleep=lambda _s: None, out=io.StringIO())
    assert summary["status"] == "skipped"
    assert summary["reason"] == "outside_session"
    # A skipped launch must not create/open the minute-bars DB.
    assert not Path(config.minute_bars_db).exists()


def test_after_the_last_boundary_exits_zero(tmp_path):
    late = datetime(2026, 12, 1, 15, 30, 0)
    config = _config(tmp_path)
    summary = sweep.run(config, client=FakeClient(),
                        calendar=FakeCalendar({late.date()}),
                        now_fn=lambda: late, monotonic=SteppingClock(1.0),
                        sleep=lambda _s: None, out=io.StringIO())
    assert summary["status"] == "skipped"
    assert summary["reason"] == "past_until"
    assert not Path(config.minute_bars_db).exists()


def test_a_transient_cursor_error_is_retried_within_the_round(
        tmp_path, monkeypatch):
    """First read raises (lock), the immediate retry succeeds -> sweep proceeds."""
    from src.ml.minute_collector import MinuteBarCollector as _Real

    class FlakyCursor(_Real):
        calls = 0

        def get_last_cursor(self, day):
            type(self).calls += 1
            if type(self).calls == 1:
                raise sqlite3.OperationalError("database is locked")
            return super().get_last_cursor(day)

    FlakyCursor.calls = 0
    monkeypatch.setattr(sweep, "MinuteBarCollector", FlakyCursor)

    config = _config(tmp_path)
    out = io.StringIO()
    summary = sweep.run(
        config, client=FakeClient(), calendar=FakeCalendar({BASE.date()}),
        now_fn=CountingNow(), monotonic=SteppingClock(40.0),
        sleep=lambda _s: None, max_rounds=1, out=out)

    assert FlakyCursor.calls == 2          # first raised, retry succeeded
    assert summary["status"] == "completed"
    assert summary["rounds"] == 1
    assert len(_rows(Path(config.minute_bars_db))) == 1
    events = [json.loads(line)["event"] for line in out.getvalue().splitlines()]
    assert events == ["cursor_error", "sweep"]


def test_a_persistently_unreadable_cursor_exits_two(tmp_path, monkeypatch):
    """Both attempts fail: exit 2 with cursor_unreadable, not a healthy 0."""
    from src.ml.minute_collector import MinuteBarCollector as _Real

    class AlwaysLocked(_Real):
        calls = 0

        def get_last_cursor(self, day):
            type(self).calls += 1
            raise sqlite3.OperationalError("database is locked")

    AlwaysLocked.calls = 0
    monkeypatch.setattr(sweep, "MinuteBarCollector", AlwaysLocked)

    config = _config(tmp_path)
    out = io.StringIO()
    summary = sweep.run(
        config, client=FakeClient(), calendar=FakeCalendar({BASE.date()}),
        now_fn=CountingNow(), monotonic=SteppingClock(40.0),
        sleep=lambda _s: None, max_rounds=2, out=out)

    assert AlwaysLocked.calls == 2         # one attempt + one retry, then stop
    assert summary["status"] == "error"
    assert summary["reason"] == "cursor_unreadable"
    assert summary["rounds"] == 0          # no sweep was counted
    assert _rows(Path(config.minute_bars_db)) == []
    events = [json.loads(line)["event"] for line in out.getvalue().splitlines()]
    assert events == ["cursor_error", "cursor_unreadable"]


def test_main_returns_two_when_the_cursor_stays_unreadable(
        tmp_path, monkeypatch, capsys):
    from src.ml.minute_collector import MinuteBarCollector as _Real

    class AlwaysLocked(_Real):
        def get_last_cursor(self, day):
            raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(sweep, "MinuteBarCollector", AlwaysLocked)
    market = _market_db(tmp_path / "market.db")

    rc = sweep.main(
        ["--minute-bars-db", str(tmp_path / "bars.db"),
         "--market-db", str(market)],
        client=FakeClient(), calendar=FakeCalendar({BASE.date()}),
        now_fn=CountingNow(), monotonic=SteppingClock(40.0),
        sleep=lambda _s: None, max_rounds=1)

    assert rc == 2
    lines = capsys.readouterr().out.strip().splitlines()
    events = [json.loads(line)["event"] for line in lines]
    assert events == ["cursor_error", "cursor_unreadable", "summary"]
    assert json.loads(lines[-1])["reason"] == "cursor_unreadable"


def test_request_timeout_must_be_at_least_five_seconds(tmp_path, capsys):
    for bad in ("0", "4"):
        rc = sweep.main(["--request-timeout", bad,
                         "--minute-bars-db", str(tmp_path / "bars.db")])
        assert rc == 2
        payload = json.loads(capsys.readouterr().out.strip())
        assert payload["reason"] == "bad_request_timeout"
        assert not Path(tmp_path / "bars.db").exists()


def test_request_timeout_of_five_is_accepted(tmp_path):
    market = _market_db(tmp_path / "market.db")
    rc = sweep.main(
        ["--request-timeout", "5",
         "--minute-bars-db", str(tmp_path / "bars.db"),
         "--market-db", str(market)],
        client=FakeClient(), calendar=FakeCalendar(set()), now_fn=CountingNow(),
        monotonic=SteppingClock(1.0), sleep=lambda _s: None)
    assert rc == 0


def test_unreadable_market_db_is_an_error_not_a_silent_skip(tmp_path):
    config = sweep.SweepConfig(
        minute_bars_db=str(tmp_path / "bars.db"),
        market_db=str(tmp_path / "missing.db"),
        until=(_time(11, 35),))
    summary = sweep.run(config, client=FakeClient(),
                        calendar=FakeCalendar({BASE.date()}),
                        now_fn=CountingNow(), monotonic=SteppingClock(1.0),
                        sleep=lambda _s: None, out=io.StringIO())
    assert summary["status"] == "error"
    assert summary["reason"] == "universe_unavailable"


def test_main_reports_a_bad_until_as_exit_two(tmp_path):
    rc = sweep.main(["--until", "nope",
                     "--minute-bars-db", str(tmp_path / "bars.db")])
    assert rc == 2


def test_control_db_is_accepted_and_never_opened(tmp_path):
    """The flag exists for sidecar symmetry; the collector must not need it."""
    control = tmp_path / "does-not-exist.db"
    config = sweep.SweepConfig(
        minute_bars_db=str(tmp_path / "bars.db"),
        market_db=str(_market_db(tmp_path / "market.db")),
        control_db=str(control),
        interround_seconds=0,
        until=(_time(11, 35),))
    summary = sweep.run(config, client=FakeClient(),
                        calendar=FakeCalendar({BASE.date()}),
                        now_fn=CountingNow(), monotonic=SteppingClock(60.0),
                        sleep=lambda _s: None, max_rounds=1,
                        out=io.StringIO())
    assert summary["status"] == "completed"
    assert not control.exists()


def test_rss_cap_aborts_the_session_with_a_visible_reason(tmp_path):
    """A growing collector stops at the cap instead of being OOM-killed."""
    config = sweep.SweepConfig(
        minute_bars_db=str(tmp_path / "bars.db"),
        market_db=str(_market_db(tmp_path / "market.db")),
        until=(_time(11, 35),),
        interround_seconds=0,
        max_rss_mb=0.001,  # any real process is above this
    )
    out = io.StringIO()
    summary = sweep.run(config, client=FakeClient(),
                        calendar=FakeCalendar({BASE.date()}),
                        now_fn=CountingNow(), monotonic=SteppingClock(1.0),
                        sleep=lambda _s: None, out=out)
    assert summary["status"] == "aborted"
    assert summary["reason"] == "rss_cap"
    assert summary["rounds"] == 0
    assert '"event": "aborted_rss"' in out.getvalue()
