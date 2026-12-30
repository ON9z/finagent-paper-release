# -*- coding: utf-8 -*-
"""Sanitized agent-org panel: counts, trail, and no payload leakage."""
from __future__ import annotations

import json
import sqlite3

from scripts import build_agent_org_panel as panel


def _db(path):
    conn = sqlite3.connect(path)
    conn.executescript("""
    CREATE TABLE agent_accounts (name TEXT, mode TEXT, enabled INT);
    CREATE TABLE org_agenda (
        trade_date TEXT, sync TEXT, step_no INT, agent TEXT, status TEXT,
        updated_at TEXT);
    CREATE TABLE agent_decision_projection (
        decision_id TEXT, account TEXT, stage TEXT, symbol TEXT, intent TEXT,
        confidence REAL, confidence_source TEXT);
    CREATE TABLE agent_artifacts (
        effect_id TEXT, agent_id TEXT, type TEXT, as_of TEXT,
        payload_json TEXT);
    CREATE TABLE agent_lessons (
        symbol TEXT, feature TEXT, magnitude REAL, status TEXT,
        created_at TEXT);
    CREATE TABLE agent_order_projection (status TEXT);
    """)
    conn.execute("INSERT INTO agent_accounts VALUES"
                 " ('agent_paper','paper_agent',1)")
    conn.executemany(
        "INSERT INTO org_agenda VALUES (?,?,?,?,?,?)",
        [("2026-12-09", "midday", 1, "portfolio_manager", "done", "t1"),
         ("2026-12-09", "midday", 2, "risk_officer", "done", "t2")])
    conn.execute(
        "INSERT INTO agent_decision_projection VALUES"
        " ('d1','agent_paper','decide','600000','BUY',0.58,'model')")
    conn.executemany(
        "INSERT INTO agent_artifacts VALUES (?,?,?,?,?)",
        [("2026-12-09:midday:1", "portfolio_manager", "DecisionProposal",
          "2026-12-09", json.dumps({
              "side": "BUY", "symbol": "600000", "quantity": 100,
              "secret": "sk-do-not-leak"})),
         ("2026-12-09:midday:2", "risk_officer", "RiskVerdict",
          "2026-12-09", json.dumps({
              "verdict": "approve",
              "checks": [{"name": "lot", "ok": True},
                         {"name": "limit", "ok": False}],
              "path": r"<EXCLUDED_DATA_ROOT>\private.db"}))])
    conn.executemany(
        "INSERT INTO agent_lessons VALUES (?,?,?,?,?)",
        [("600000", "vol", 0.1, "candidate", "t1"),
         ("600001", "mom", 0.2, "candidate", "t2")])
    conn.executemany("INSERT INTO agent_order_projection VALUES (?)",
                     [("REJECTED",), ("REJECTED",), ("FILLED",)])
    conn.commit()
    conn.close()


def test_panel_counts_trail_and_sanitization(tmp_path):
    db = tmp_path / "agent_events.db"
    _db(db)
    data = panel.build(str(db))
    assert data["as_of"] == "2026-12-09"
    assert data["accounts"] == [{"name": "agent_paper",
                                 "mode": "paper_agent", "enabled": True}]
    assert len(data["teams"]) == 15
    assert data["sync"][0]["done"] == 2 and data["sync"][0]["total"] == 2
    steps = data["trail"]["steps"]
    assert [s["step"] for s in steps] == [1, 2]
    assert steps[0]["summary"] == "BUY 600000 x100"
    assert steps[1]["summary"] == "approve (2 checks, 1 failed)"
    assert steps[0]["summary_parts"] == {
        "kind": "decision", "side": "BUY", "symbol": "600000",
        "quantity": 100}
    assert steps[1]["summary_parts"] == {
        "kind": "verdict", "verdict": "approve", "checks": 2, "failed": 1}
    assert data["artifacts"]["counts"] == {"DecisionProposal": 1,
                                           "RiskVerdict": 1}
    assert data["decisions"][0]["confidence"] == 0.58
    assert data["lessons"]["count"] == 2
    assert data["orders"]["status_counts"] == {"REJECTED": 2, "FILLED": 1}
    blob = json.dumps(data, ensure_ascii=False)
    for banned in ("sk-do-not-leak", "FinAgentData", "payload_json",
                   "private.db", r"C:\\"):
        assert banned not in blob, banned


def test_missing_db_reports_error(tmp_path):
    try:
        panel.build(str(tmp_path / "absent.db"))
    except sqlite3.Error:
        return
    raise AssertionError("missing database did not raise")


def test_summary_parts_for_all_kinds_and_clipping():
    text, parts = panel._summary("Critique", {
        "deterministic_objections": [{"name": "x"}], "objection": True})
    assert text == "objections=1;objection"
    assert parts == {"kind": "critique", "objections": 1, "objection": True}
    text, parts = panel._summary("ExecutionReport", {
        "success": False, "reason": "risk_veto"})
    assert text == "success=False reason=risk_veto"
    assert parts == {"kind": "execution", "success": False,
                     "reason": "risk_veto"}
    text, parts = panel._summary("DataHealthReport", {
        "ok": True, "note": "x" * 80})
    assert len(parts["note"]) == 60
    assert text.endswith("note=" + "x" * 60)
    text, parts = panel._summary("StrategyCandidate", {
        "active": False, "kind": "candidate"})
    assert text == "active=False kind=candidate"
    assert parts == {"kind": "strategy", "active": False,
                     "strategy_kind": "candidate"}
    text, parts = panel._summary("UnknownType", {})
    assert text == "" and parts == {}
