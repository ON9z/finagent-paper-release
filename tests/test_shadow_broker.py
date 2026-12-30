from __future__ import annotations

import pytest

from src.agent.agent_registry import init_schema as init_accounts, register_account, seed_defaults
from src.agent.decision_ledger import append_event, connect, init_schema, iter_events
from src.agent.order_gateway import OrderGateway, OrderIntent
from src.agent.pit_snapshot import init_schema as init_snapshots, register_snapshot
from src.agent.shadow_broker import ShadowBroker


@pytest.fixture()
def env(tmp_path):
    conn = connect(tmp_path / "events.db")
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
    shadow = ShadowBroker()
    gw = OrderGateway(conn, lambda account: shadow,
                      now_fn=lambda: "2026-11-29T09:30:30+08:00")
    return conn, gw, shadow, sid


def test_shadow_never_fills(env):
    conn, gw, shadow, sid = env
    r = gw.submit(OrderIntent(
        decision_id="d1", account="agent_paper", symbol="000001", side="BUY",
        quantity=100, data_snapshot_id=sid,
        expires_at="2026-11-29T09:35:00+08:00", idempotency_key="k1",
    ))
    assert r.success is False
    assert r.status == "SHADOW"
    assert r.reason == "shadow_no_execution"
    assert len(shadow.calls) == 1

    types = [row["event_type"] for row in iter_events(conn, decision_id="d1")]
    assert "OrderSubmitted" in types
    assert "OrderRejected" in types
    assert "OrderFilled" not in types


def test_shadow_still_enforces_idempotency(env):
    conn, gw, shadow, sid = env
    intent = OrderIntent(
        decision_id="d1", account="agent_paper", symbol="000001", side="BUY",
        quantity=100, data_snapshot_id=sid,
        expires_at="2026-11-29T09:35:00+08:00", idempotency_key="k1",
    )
    gw.submit(intent)
    r2 = gw.submit(intent)
    assert r2.success is False
    assert "duplicate_key" in r2.reason
    assert len(shadow.calls) == 1
