from __future__ import annotations

from datetime import date

import pytest

from src.agent import agent_flags
from src.agent import decision_ledger as dl
from src.agent.orchestrator import AgentOrchestrator


@pytest.fixture()
def ctrl(tmp_path, monkeypatch):
    path = str(tmp_path / "events.db")
    monkeypatch.setattr(dl, "DEFAULT_DB", path)
    c = dl.connect(path)
    dl.init_schema(c)
    c.close()
    return path


RECS = [{"symbol": "000001", "direction": "BUY", "confidence": 0.6,
         "reason": "test", "confidence_source": "rule"}]


def test_flag_off_writes_nothing(ctrl, monkeypatch):
    monkeypatch.setattr(agent_flags, "AGENT_LEDGER_ENABLED", False)
    AgentOrchestrator._emit_decision_proposals(object(), date(2026, 11, 29), RECS)
    c = dl.connect(ctrl)
    assert c.execute("SELECT COUNT(*) FROM agent_events").fetchone()[0] == 0


def test_flag_on_writes_proposals(ctrl, monkeypatch):
    monkeypatch.setattr(agent_flags, "AGENT_LEDGER_ENABLED", True)
    AgentOrchestrator._emit_decision_proposals(object(), date(2026, 11, 29), RECS)
    c = dl.connect(ctrl)
    types = [r[0] for r in c.execute(
        "SELECT event_type FROM agent_events ORDER BY event_id")]
    assert "DecisionProposed" in types
    assert "EvidenceSnapshot" in types
