from __future__ import annotations

import sqlite3

import pytest

from src.agent.decision_ledger import (
    append_event, connect, init_schema, project_decisions,
    rebuild_projections, reserve_order_key,
)


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    yield c
    c.close()


def test_update_event_is_rejected(conn):
    eid = append_event(
        conn, "DecisionProposed",
        {"account": "agent_paper", "symbol": "000001", "intent": "BUY"},
        decision_id="d1",
    )
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE agent_events SET event_type='X' WHERE event_id=?", (eid,))


def test_delete_event_is_rejected(conn):
    eid = append_event(conn, "DecisionProposed", {"symbol": "000001"}, decision_id="d1")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM agent_events WHERE event_id=?", (eid,))


def test_order_key_is_reserved_once(conn):
    assert reserve_order_key(conn, "k-1", "d1") is True
    assert reserve_order_key(conn, "k-1", "d1") is False


def test_unknown_event_type_is_rejected(conn):
    with pytest.raises(ValueError):
        append_event(conn, "NotAnEvent", {}, decision_id="d1")


def test_projection_folds_decision_and_gates(conn):
    append_event(
        conn, "DecisionProposed",
        {"account": "agent_paper", "stage": "postmarket", "symbol": "000001",
         "intent": "BUY", "hypothesis": "test", "confidence": 0.7,
         "confidence_source": "rule"},
        decision_id="d1",
    )
    append_event(conn, "GateEvaluated",
                 {"gate": "st", "passed": True, "reason": ""}, decision_id="d1")
    append_event(conn, "GateEvaluated",
                 {"gate": "chase", "passed": False, "reason": "too_hot"}, decision_id="d1")
    rebuild_projections(conn)
    p = project_decisions(conn)["d1"]
    assert p["intent"] == "BUY"
    assert p["confidence_source"] == "rule"
    assert [g["gate"] for g in p["gates"]] == ["st", "chase"]
    assert p["gates"][1]["passed"] is False
