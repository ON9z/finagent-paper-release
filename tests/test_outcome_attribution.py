from __future__ import annotations

import sqlite3

import pytest

from src.agent.agent_lessons import init_schema as init_lessons
from src.agent.decision_ledger import (
    append_event, connect, init_schema, iter_events,
)
from src.agent.lesson_builder import build_lesson_from_outcome
from src.agent.outcome_attribution import attribute_outcome, lookup_close_price


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    init_lessons(c)
    append_event(c, "DecisionProposed", {"symbol": "000001", "intent": "BUY"},
                 decision_id="d1")
    yield c
    c.close()


def test_buy_outcome(conn):
    out = attribute_outcome(
        conn, decision_id="d1", symbol="000001", side="BUY", quantity=100,
        entry_price=10.0, exit_price=11.0, exit_date="2026-11-30",
    )
    assert out["pnl"] == pytest.approx(100.0)
    assert out["return_pct"] == pytest.approx(0.1)
    types = [r["event_type"] for r in iter_events(conn, decision_id="d1")]
    assert "OutcomeAttributed" in types


def test_sell_outcome(conn):
    out = attribute_outcome(
        conn, decision_id="d1", symbol="000001", side="SELL", quantity=100,
        entry_price=11.0, exit_price=10.0, exit_date="2026-11-30",
    )
    assert out["pnl"] == pytest.approx(100.0)
    assert out["return_pct"] == pytest.approx(100.0 / 1100.0)


def test_invalid_side(conn):
    with pytest.raises(ValueError):
        attribute_outcome(conn, decision_id="d1", symbol="000001", side="HOLD",
                          quantity=100, entry_price=10.0, exit_price=11.0,
                          exit_date="2026-11-30")


def test_lookup_close_price(tmp_path):
    m = sqlite3.connect(tmp_path / "m.db")
    m.execute("CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL)")
    m.execute("INSERT INTO stock_daily VALUES('000001','2026-11-30',11.0)")
    m.commit()
    assert lookup_close_price(m, "000001", "2026-11-30") == pytest.approx(11.0)
    assert lookup_close_price(m, "000001", "2026-12-01") is None


def test_build_lesson_from_win(conn):
    out = attribute_outcome(
        conn, decision_id="d1", symbol="000001", side="BUY", quantity=100,
        entry_price=10.0, exit_price=11.0, exit_date="2026-11-30",
    )
    lid = build_lesson_from_outcome(
        conn, out, feature="chase_pct", applies_to="entry_confidence",
        confidence=0.8,
    )
    assert lid is not None
    row = conn.execute("SELECT * FROM agent_lessons WHERE lesson_id=?", (lid,)).fetchone()
    assert row["decision_id"] == "d1"
    assert row["symbol"] == "000001"
    assert row["feature"] == "chase_pct"
    assert row["status"] == "candidate"


def test_tiny_move_builds_no_lesson(conn):
    out = attribute_outcome(
        conn, decision_id="d1", symbol="000001", side="BUY", quantity=100,
        entry_price=10.0, exit_price=10.05, exit_date="2026-11-30",
    )
    assert build_lesson_from_outcome(
        conn, out, feature="chase_pct", applies_to="entry_confidence",
    ) is None
