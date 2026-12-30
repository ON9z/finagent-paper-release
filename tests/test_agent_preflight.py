from __future__ import annotations

import sqlite3

import pytest

from src.agent.decision_ledger import connect, init_schema
from scripts.agent_preflight import run_preflight

DAY = "2026-11-29"


@pytest.fixture()
def dbs(tmp_path):
    ctrl = connect(tmp_path / "events.db")
    init_schema(ctrl)
    ctrl.execute(
        "CREATE TABLE data_snapshots(snapshot_id TEXT PRIMARY KEY, source TEXT,"
        " event_time TEXT, ingest_time TEXT, content_hash TEXT, payload_ref TEXT,"
        " created_at TEXT)"
    )
    ctrl.execute("INSERT INTO data_snapshots VALUES('s1','sina',?,?,'','x','')",
                 (f"{DAY}T09:30:00+00:00", f"{DAY}T09:30:00+00:00"))
    ctrl.commit()
    mkt = sqlite3.connect(tmp_path / "market.db")
    mkt.row_factory = sqlite3.Row
    mkt.execute("CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT)")
    mkt.execute("CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,"
                " total_value REAL, daily_return REAL)")
    mkt.execute("INSERT INTO sim_portfolios VALUES(3,'agent_paper')")
    mkt.execute("INSERT INTO sim_daily_snapshots VALUES(3,'2026-11-28',100000,0.0)")
    mkt.commit()
    yield ctrl, mkt
    ctrl.close()
    mkt.close()


def _state(ok=True):
    events = ("pre_market", "auction_collect", "mid_day", "post_market", "evening")
    last = {e: DAY for e in events}
    status = {e: {"date": DAY, "status": "ok"} for e in events}
    if not ok:
        last.pop("post_market")
    return {"_last_run": last, "_status": status}


def test_green_preflight(dbs):
    ctrl, mkt = dbs
    out = run_preflight(_state(True), DAY, control_conn=ctrl, market_conn=mkt,
                        now=f"{DAY}T09:30:30+00:00")
    assert out["ok"] is True
    assert out["reasons"] == []


def test_red_preflight_writes_halt(dbs):
    ctrl, mkt = dbs
    out = run_preflight(_state(False), DAY, control_conn=ctrl, market_conn=mkt,
                        now=f"{DAY}T09:30:30+00:00", halt_on_red=True)
    assert out["ok"] is False
    assert any("post_market" in r for r in out["reasons"])
    n = ctrl.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type='HaltTriggered'"
    ).fetchone()[0]
    assert n == 1


def test_red_preflight_without_halt_does_not_write(dbs):
    ctrl, mkt = dbs
    run_preflight(_state(False), DAY, control_conn=ctrl, market_conn=mkt,
                  now=f"{DAY}T09:30:30+00:00", halt_on_red=False)
    n = ctrl.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type='HaltTriggered'"
    ).fetchone()[0]
    assert n == 0
