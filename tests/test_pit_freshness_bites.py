import sqlite3
from datetime import datetime, timedelta, timezone

from src.agent import pit_snapshot as ps
from src.agent.kill_switch import check_snapshot_freshness


def _conn(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    ps.init_schema(c)
    return c


def _iso(dt):
    return dt.isoformat(timespec="seconds")


def test_data_time_not_ingest_time_drives_freshness(tmp_path):
    c = _conn(tmp_path)
    now = datetime.now(timezone.utc)
    old = now - timedelta(minutes=30)
    sid = ps.register_data_snapshot(
        c, "daemon_signal", _iso(old), "ref:old", now=_iso(now),
    )
    snap = ps.get_snapshot(c, sid)
    assert snap["event_time"] == _iso(old)
    assert snap["ingest_time"] == _iso(now)
    assert ps.is_fresh(snap, 900, now=_iso(now)) is False
    assert ps.is_fresh(snap, 3600, now=_iso(now)) is True


def test_stale_snapshot_is_reported_per_source(tmp_path):
    c = _conn(tmp_path)
    now = datetime.now(timezone.utc)
    stale = ps.register_data_snapshot(
        c, "minute_bars", _iso(now - timedelta(minutes=30)), "ref:1", now=_iso(now),
    )
    fresh = ps.register_data_snapshot(
        c, "index_daily", _iso(now - timedelta(minutes=1)), "ref:2", now=_iso(now),
    )
    reasons = check_snapshot_freshness(
        c, [stale, fresh], 900, now=_iso(now),
    )
    assert any("minute_bars" in r for r in reasons)
    assert not any("index_daily" in r for r in reasons)


def test_future_snapshot_is_rejected(tmp_path):
    c = _conn(tmp_path)
    now = datetime.now(timezone.utc)
    future = ps.register_data_snapshot(
        c, "minute_bars", _iso(now + timedelta(minutes=10)), "ref:f", now=_iso(now),
    )
    assert ps.is_fresh(ps.get_snapshot(c, future), 900, now=_iso(now)) is False
