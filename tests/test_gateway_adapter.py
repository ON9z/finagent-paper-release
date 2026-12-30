from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

import pytest

from src.agent.agent_registry import init_schema as init_accounts, register_account, seed_defaults
from src.agent import risk_state
from src.agent.decision_ledger import append_event, connect, init_schema, iter_events
from src.agent.gateway_adapter import (
    backfill_decision_id, broker_factory, build_intent, submit_signal,
)
from src.agent.pit_snapshot import init_schema as init_snapshots, register_snapshot
from src.agent.shadow_broker import ShadowBroker


class FakePortfolio:
    def __init__(self, name="agent_paper"):
        self._pf_name = name
        self._use_sqlite3 = True


def test_build_intent_is_stable_and_has_timezone():
    now = datetime(2026, 11, 29, 1, 30, tzinfo=timezone.utc)
    a = build_intent(decision_id="d1", account="agent_paper", symbol="000001",
                     side="BUY", quantity=100, snapshot_id="s1", now=now)
    b = build_intent(decision_id="d1", account="agent_paper", symbol="000001",
                     side="BUY", quantity=100, snapshot_id="s1", now=now)
    assert a.idempotency_key == b.idempotency_key
    assert a.expires_at.endswith("+00:00")
    c = build_intent(decision_id="d1", account="agent_paper", symbol="000001",
                     side="BUY", quantity=200, snapshot_id="s1", now=now)
    assert c.idempotency_key != a.idempotency_key


def test_shadow_factory():
    assert isinstance(broker_factory("agent_paper", shadow=True,
                                     portfolio_loader=lambda a: FakePortfolio()), ShadowBroker)


def test_research_account_refused_when_not_shadow():
    with pytest.raises(ValueError):
        broker_factory("main_paper", shadow=False,
                       portfolio_loader=lambda a: FakePortfolio("main_paper"))


def test_agent_paper_factory():
    from src.agent.agent_paper_broker import AgentPaperBroker
    b = broker_factory("agent_paper", shadow=False,
                       portfolio_loader=lambda a: FakePortfolio("agent_paper"))
    assert isinstance(b, AgentPaperBroker)


def test_backfill_updates_sim_orders(tmp_path):
    c = sqlite3.connect(tmp_path / "m.db")
    c.execute("CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, decision_id TEXT)")
    c.execute("INSERT INTO sim_orders VALUES(7, NULL)")
    c.commit()
    assert backfill_decision_id(c, 7, "d1") is True
    assert c.execute("SELECT decision_id FROM sim_orders WHERE id=7").fetchone()[0] == "d1"


def test_backfill_without_column_is_noop(tmp_path):
    c = sqlite3.connect(tmp_path / "m.db")
    c.execute("CREATE TABLE sim_orders(id INTEGER PRIMARY KEY)")
    c.execute("INSERT INTO sim_orders VALUES(7)")
    c.commit()
    assert backfill_decision_id(c, 7, "d1") is False


def test_submit_signal_shadow(tmp_path):
    conn = connect(tmp_path / "e.db")
    init_schema(conn)
    init_accounts(conn)
    init_snapshots(conn)
    seed_defaults(conn)
    register_account(conn, "agent_paper", "paper_agent", 100_000.0, enabled=True)
    sid = register_snapshot(
        conn, "sina", "2026-11-29T09:30:00+08:00", "2026-11-29T09:30:00+08:00",
        "quotes:1",
    )
    append_event(conn, "DecisionProposed",
                 {"account": "agent_paper", "symbol": "000001", "intent": "BUY"},
                 decision_id="d1")
    r = submit_signal(
        conn,
        intent_kwargs=dict(decision_id="d1", account="agent_paper", symbol="000001",
                           side="BUY", quantity=100, snapshot_id=sid),
        shadow=True,
        portfolio_loader=lambda a: FakePortfolio(),
        now_fn=lambda: "2026-11-29T09:30:30+08:00",
    )
    assert r.success is False and r.status == "SHADOW"
    types = [row["event_type"] for row in iter_events(conn, decision_id="d1")]
    assert "OrderSubmitted" in types and "OrderFilled" not in types


# ── I5: a broker-factory failure must not leave a phantom OrderSubmitted ─────

def _ledger_env(tmp_path, path="e.db"):
    conn = connect(tmp_path / path)
    init_schema(conn)
    init_accounts(conn)
    init_snapshots(conn)
    risk_state.init_schema(conn)
    seed_defaults(conn)
    register_account(conn, "agent_paper", "paper_agent", 100_000.0, enabled=True)
    sid = register_snapshot(
        conn, "sina", "2026-11-29T09:30:00+08:00", "2026-11-29T09:30:00+08:00",
        "quotes:1",
    )
    append_event(conn, "DecisionProposed",
                 {"account": "agent_paper", "symbol": "000001", "intent": "BUY"},
                 decision_id="d1")
    return conn, sid


def _intent(sid):
    return dict(decision_id="d1", account="agent_paper", symbol="000001",
                side="BUY", quantity=100, snapshot_id=sid)


def _market_conn(tmp_path, path="m.db"):
    m = sqlite3.connect(tmp_path / path)
    m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER, market_value REAL);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT, total_value REAL,
      daily_return REAL, PRIMARY KEY(portfolio_id,date));
    INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000.0,100000.0);
    """)
    m.commit()
    return m


def test_broker_factory_failure_writes_order_rejected(tmp_path):
    conn, sid = _ledger_env(tmp_path)
    m = _market_conn(tmp_path)

    def boom(account):
        raise RuntimeError("factory boom")

    r = submit_signal(
        conn, intent_kwargs=_intent(sid),
        shadow=False, portfolio_loader=boom, market_conn=m,
        now_fn=lambda: "2026-11-29T09:30:30+08:00",
    )
    assert r.success is False and r.reason == "broker_factory_exception"

    types = [e["event_type"] for e in iter_events(conn, decision_id="d1")]
    assert types.count("OrderSubmitted") == 1
    assert "OrderFilled" not in types
    rejects = list(iter_events(
        conn, decision_id="d1", event_type="OrderRejected"))
    assert len(rejects) == 1
    payload = json.loads(rejects[0]["payload_json"])
    assert payload["reason"] == "broker_factory_exception"
    assert "factory boom" in payload["detail"]


# ── I6: market_conn omission must fail closed when shadow=False ─────────────

def test_submit_signal_requires_market_conn_when_not_shadow(tmp_path):
    conn, sid = _ledger_env(tmp_path)
    with pytest.raises(ValueError, match="market_conn is required when shadow=False"):
        submit_signal(
            conn, intent_kwargs=_intent(sid),
            shadow=False, portfolio_loader=lambda account: None,
            now_fn=lambda: "2026-11-29T09:30:30+08:00",
        )


def test_submit_signal_shadow_may_omit_market_conn(tmp_path):
    conn, sid = _ledger_env(tmp_path)
    r = submit_signal(
        conn, intent_kwargs=_intent(sid),
        shadow=True, portfolio_loader=lambda account: FakePortfolio(),
        now_fn=lambda: "2026-11-29T09:30:30+08:00",
    )
    assert r.status == "SHADOW" and r.reason == "shadow_no_execution"
