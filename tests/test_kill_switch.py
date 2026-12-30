from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from src.agent.decision_ledger import connect, init_schema, iter_events
from src.agent.kill_switch import (
    check_kill_switch, halt, is_halted,
)


@pytest.fixture()
def dbs(tmp_path):
    ctrl = connect(tmp_path / "events.db")
    init_schema(ctrl)
    mkt = sqlite3.connect(tmp_path / "market.db")
    mkt.row_factory = sqlite3.Row
    mkt.execute("CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT)")
    mkt.execute("CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,"
                " total_value REAL, daily_return REAL)")
    mkt.execute("INSERT INTO sim_portfolios VALUES(3,'agent_paper')")
    mkt.execute("INSERT INTO sim_daily_snapshots VALUES(3,'2026-11-27',100000,0.0)")
    mkt.execute("INSERT INTO sim_daily_snapshots VALUES(3,'2026-11-28',100000,0.0)")
    mkt.commit()
    yield ctrl, mkt
    ctrl.close()
    mkt.close()


def _snapshot(ctrl, event_time, sid="s1"):
    ctrl.execute("CREATE TABLE IF NOT EXISTS data_snapshots(snapshot_id TEXT PRIMARY KEY,"
                 " source TEXT, event_time TEXT, ingest_time TEXT, content_hash TEXT,"
                 " payload_ref TEXT, created_at TEXT)")
    ctrl.execute("INSERT INTO data_snapshots VALUES(?,?,?,?,?,?,?)",
                 (sid, "sina", event_time, event_time, "", "x", event_time))
    ctrl.commit()


def test_no_breach(dbs):
    ctrl, mkt = dbs
    now = "2026-11-29T09:30:00+00:00"
    _snapshot(ctrl, now)
    reasons = check_kill_switch(ctrl, market_conn=mkt, now=now,
                                require_fresh_snapshot=True)
    assert reasons == []


def test_drawdown_breach(dbs):
    ctrl, mkt = dbs
    now = "2026-11-29T09:30:00+00:00"
    _snapshot(ctrl, now)
    mkt.execute("INSERT INTO sim_daily_snapshots VALUES(3,'2026-11-29',70000,-0.02)")
    mkt.commit()
    reasons = check_kill_switch(ctrl, market_conn=mkt, now=now,
                                require_fresh_snapshot=True)
    assert any("drawdown" in r for r in reasons)


def test_daily_loss_breach(dbs):
    ctrl, mkt = dbs
    now = "2026-11-29T09:30:00+00:00"
    _snapshot(ctrl, now)
    mkt.execute("INSERT INTO sim_daily_snapshots VALUES(3,'2026-11-29',96000,-0.04)")
    mkt.commit()
    reasons = check_kill_switch(ctrl, market_conn=mkt, now=now,
                                require_fresh_snapshot=True)
    assert any("daily_loss" in r for r in reasons)


def test_stale_snapshot_breach(dbs):
    ctrl, mkt = dbs
    now = "2026-11-29T09:30:00+00:00"
    old = (datetime.fromisoformat(now) - timedelta(hours=1)).isoformat()
    _snapshot(ctrl, old)
    reasons = check_kill_switch(ctrl, market_conn=mkt, now=now,
                                require_fresh_snapshot=True)
    assert any("stale_snapshot" in r for r in reasons)


def test_halt_event_and_query(dbs):
    ctrl, mkt = dbs
    halt(ctrl, "drawdown", scope="agent_paper")
    types = [r["event_type"] for r in iter_events(ctrl)]
    assert "HaltTriggered" in types
    assert is_halted(ctrl, scope="agent_paper", since="2000-01-01T00:00:00+00:00")
    assert not is_halted(ctrl, scope="other", since="2000-01-01T00:00:00+00:00")
