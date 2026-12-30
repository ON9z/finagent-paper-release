from __future__ import annotations

import pytest

from src.agent.decision_ledger import append_event, connect, init_schema
from scripts.agent_day_report import build_report, reconcile


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    c.execute("CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL)")
    c.execute("CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,"
              " symbol TEXT, direction TEXT, quantity REAL, price REAL, executed_at TEXT)")
    c.execute("CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,"
              " symbol TEXT, total_qty REAL)")
    c.execute("INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000.0)")
    c.commit()
    yield c
    c.close()


def test_empty_day_report_is_zero_not_missing(conn):
    r = build_report(conn, "2026-11-29")
    assert r["trade_date"] == "2026-11-29"
    assert r["account"] == "agent_paper"
    assert r["decisions"] == 0
    assert r["orders_filled"] == 0


def test_filled_order_counted_and_reconciled(conn):
    append_event(conn, "DecisionProposed", {"account": "agent_paper", "symbol": "000001"},
                 decision_id="d1", ts="2026-11-29T09:30:00+08:00")
    append_event(conn, "OrderFilled", {
        "decision_id": "d1", "account": "agent_paper", "symbol": "000001",
        "order_id": "7", "idempotency_key": "k1", "quantity": 100,
    }, decision_id="d1", ts="2026-11-29T09:31:00+08:00")
    conn.execute("INSERT INTO sim_trades VALUES(1,3,'000001','BUY',100,10.0,"
                 "'2026-11-29T09:31:00+08:00')")
    conn.commit()
    r = build_report(conn, "2026-11-29")
    assert r["decisions"] == 1
    assert r["orders_filled"] == 1
    assert reconcile(conn, "2026-11-29") == []


def test_decisions_with_lessons_counted(conn):
    append_event(conn, "DecisionProposed", {
        "account": "agent_paper", "symbol": "000001",
        "applied_lessons": ["l1"],
    }, decision_id="d1", ts="2026-11-29T09:30:00+08:00")
    r = build_report(conn, "2026-11-29")
    assert r["decisions_with_lessons"] == 1


def test_reconcile_reports_mismatch(conn):
    append_event(conn, "DecisionProposed", {"account": "agent_paper", "symbol": "000001"},
                 decision_id="d1", ts="2026-11-29T09:30:00+08:00")
    append_event(conn, "OrderFilled", {
        "decision_id": "d1", "account": "agent_paper", "symbol": "000001",
        "order_id": "7", "idempotency_key": "k1", "quantity": 100,
    }, decision_id="d1", ts="2026-11-29T09:31:00+08:00")
    conn.commit()
    problems = reconcile(conn, "2026-11-29")
    assert any("sim_trades" in p for p in problems)
