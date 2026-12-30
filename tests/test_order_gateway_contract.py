from __future__ import annotations

import json

import pytest

from src.agent.agent_registry import init_schema as init_accounts, register_account, seed_defaults
from src.agent.decision_ledger import (
    append_event, connect, init_schema, iter_events,
)
from src.agent.order_gateway import DECISION_MISMATCH, OrderGateway, OrderIntent
from src.agent.pit_snapshot import init_schema as init_snapshots, register_snapshot


class FakeBroker:
    def __init__(self):
        self.calls = []

    def place_order(self, **kwargs):
        self.calls.append(kwargs)
        return {"success": True, "order_id": 7, "status": "FILLED", "reason": ""}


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
    broker = FakeBroker()
    gw = OrderGateway(conn, lambda account: broker,
                      now_fn=lambda: "2026-11-29T09:30:30+08:00")
    return conn, gw, broker, sid


def make_intent(sid, **over):
    base = dict(
        decision_id="d1", account="agent_paper", symbol="000001", side="BUY",
        quantity=100, data_snapshot_id=sid,
        expires_at="2026-11-29T09:35:00+08:00", idempotency_key="k1",
    )
    base.update(over)
    return OrderIntent(**base)


def test_unknown_account_rejected(env):
    conn, gw, broker, sid = env
    r = gw.submit(make_intent(sid, account="nope"))
    assert r.success is False and "unknown_account" in r.reason
    assert broker.calls == []


def test_missing_decision_rejected(env):
    conn, gw, broker, sid = env
    r = gw.submit(make_intent(sid, decision_id="d-missing"))
    assert r.success is False and "decision_not_found" in r.reason


def test_stale_snapshot_rejected(env):
    conn, gw, broker, sid = env
    conn.execute("UPDATE data_snapshots SET event_time='2026-11-29T09:00:00+08:00'"
                 " WHERE snapshot_id=?", (sid,))
    conn.commit()
    r = gw.submit(make_intent(sid))
    assert r.success is False and "stale_snapshot" in r.reason


def test_expired_rejected(env):
    conn, gw, broker, sid = env
    r = gw.submit(make_intent(sid, expires_at="2026-11-29T09:29:00+08:00"))
    assert r.success is False and "expired" in r.reason


def test_duplicate_key_rejected_and_broker_called_once(env):
    conn, gw, broker, sid = env
    r1 = gw.submit(make_intent(sid))
    r2 = gw.submit(make_intent(sid))
    assert r1.success is True
    assert r2.success is False and "duplicate_key" in r2.reason
    assert len(broker.calls) == 1


def test_success_writes_submitted_and_filled(env):
    conn, gw, broker, sid = env
    r = gw.submit(make_intent(sid))
    assert r.success is True and r.status == "FILLED"
    types = [row["event_type"] for row in iter_events(conn, decision_id="d1")]
    assert "OrderSubmitted" in types and "OrderFilled" in types
    assert len(broker.calls) == 1


def test_paper_research_account_rejected(env):
    conn, gw, broker, sid = env
    r = gw.submit(make_intent(sid, account="main_paper", idempotency_key="k2"))
    assert r.success is False and "account_disabled" in r.reason


def test_real_mode_rejected(env):
    conn, gw, broker, sid = env
    register_account(conn, "real_acct", "real", 1.0, enabled=True)
    r = gw.submit(make_intent(sid, account="real_acct", idempotency_key="k3"))
    assert r.success is False and "real_trading_disabled" in r.reason


# ── I2: the submitted intent must agree with the decision it cites ──────────

def test_decision_for_another_account_is_rejected(env):
    """The reproduction from the review: a portfolio_2 SELL decision used to
    authorize an agent_paper BUY with no error."""
    conn, gw, broker, sid = env
    append_event(conn, "DecisionProposed",
                 {"account": "portfolio_2", "symbol": "600000", "intent": "SELL"},
                 decision_id="d-other")
    r = gw.submit(make_intent(sid, decision_id="d-other", account="agent_paper",
                              symbol="600000", side="BUY", idempotency_key="k-other"))
    assert r.success is False and r.reason == DECISION_MISMATCH == "decision_mismatch"
    assert broker.calls == []
    assert not any(e["event_type"] == "OrderSubmitted"
                   for e in iter_events(conn, decision_id="d-other"))


@pytest.mark.parametrize("payload,field", [
    ({"account": "portfolio_2", "symbol": "000001", "intent": "BUY"}, "account"),
    ({"account": "agent_paper", "symbol": "600000", "intent": "BUY"}, "symbol"),
    ({"account": "agent_paper", "symbol": "000001", "intent": "SELL"}, "intent"),
])
def test_decision_field_mismatch_is_rejected(env, payload, field):
    """Each of the three checked fields must bite on its own."""
    conn, gw, broker, sid = env
    append_event(conn, "DecisionProposed", payload, decision_id="d-mm")
    r = gw.submit(make_intent(sid, decision_id="d-mm", idempotency_key="k-mm"))
    assert r.success is False and r.reason == DECISION_MISMATCH
    assert broker.calls == []
    rejected = [json.loads(e["payload_json"])
                for e in iter_events(conn, decision_id="d-mm", event_type="OrderRejected")]
    assert len(rejected) == 1
    assert field in rejected[0]["detail"]
    assert not any(e["event_type"] == "OrderSubmitted"
                   for e in iter_events(conn, decision_id="d-mm"))


def test_decision_without_symbol_or_intent_fields_is_accepted(env):
    """Negative control: only a *present and different* value is a mismatch.

    Legacy/manual decisions may carry only ``account``; rejecting a missing
    symbol would make every such decision unusable.
    """
    conn, gw, broker, sid = env
    append_event(conn, "DecisionProposed", {"account": "agent_paper"},
                 decision_id="d-min")
    r = gw.submit(make_intent(sid, decision_id="d-min", idempotency_key="k-min"))
    assert r.success is True
    assert len(broker.calls) == 1


# ── I9: the gateway uses the source's budget, not one global 900 s ──────────

def test_gateway_uses_per_source_max_age(env):
    conn, gw, broker, sid = env
    # 3 h old but from a source with a 86400 s budget: the single 900 s budget
    # would reject it (the I9 bug). Per-source mapping must accept it.
    conn.execute(
        "UPDATE data_snapshots SET source='orchestrator_decide',"
        " event_time='2026-11-29T03:30:00+08:00' WHERE snapshot_id=?", (sid,))
    conn.commit()
    gw2 = OrderGateway(conn, lambda account: broker,
                       now_fn=lambda: "2026-11-29T06:30:30+08:00")
    r = gw2.submit(make_intent(sid, expires_at="2026-11-29T06:35:00+08:00"))
    assert r.success is True

    # Same age under an unmapped source falls back to the 900 s budget -> stale.
    conn.execute("UPDATE data_snapshots SET source='sina' WHERE snapshot_id=?", (sid,))
    conn.commit()
    r2 = gw2.submit(make_intent(
        sid, idempotency_key="k-sina", expires_at="2026-11-29T06:35:00+08:00"))
    assert r2.success is False and r2.reason == "stale_snapshot"


# ── I8: order events carry the PIT + account fields replay needs ────────────

def test_order_events_carry_snapshot_expiry_and_account_mode(env):
    conn, gw, broker, sid = env
    r = gw.submit(make_intent(sid))
    assert r.success is True
    payloads = {
        e["event_type"]: json.loads(e["payload_json"])
        for e in iter_events(conn, decision_id="d1")
        if e["event_type"] in ("OrderIntent", "OrderSubmitted")
    }
    assert set(payloads) == {"OrderIntent", "OrderSubmitted"}
    for name, p in payloads.items():
        assert p["data_snapshot_id"] == sid, name
        assert p["expires_at"] == "2026-11-29T09:35:00+08:00", name
        assert p["account_mode"] == "paper_agent", name
