from __future__ import annotations

from src.agent.decision_ledger import connect, init_schema, iter_events, project_decisions
from src.agent.proposal_builder import add_gate, propose


def test_proposal_and_gate(tmp_path):
    c = connect(tmp_path / "e.db")
    init_schema(c)
    did = propose(
        c, account="agent_paper", stage="postmarket", symbol="000001",
        intent="BUY", hypothesis="h", confidence=0.6,
        confidence_source="rule", snapshot_id="s1",
    )
    add_gate(c, did, "st", True, "")
    add_gate(c, did, "chase", False, "too_hot")

    p = project_decisions(c)[did]
    assert p["intent"] == "BUY"
    assert p["account"] == "agent_paper"
    assert p["confidence_source"] == "rule"
    assert [g["gate"] for g in p["gates"]] == ["st", "chase"]

    types = [r["event_type"] for r in iter_events(c, decision_id=did)]
    assert "DecisionProposed" in types
    assert "EvidenceSnapshot" in types


def test_decision_ids_are_unique(tmp_path):
    c = connect(tmp_path / "e.db")
    init_schema(c)
    a = propose(c, account="agent_paper", stage="postmarket", symbol="000001",
                intent="BUY", hypothesis="", confidence=0.5,
                confidence_source="fallback_no_llm_score", snapshot_id="s1")
    b = propose(c, account="agent_paper", stage="postmarket", symbol="000001",
                intent="BUY", hypothesis="", confidence=0.5,
                confidence_source="fallback_no_llm_score", snapshot_id="s1")
    assert a != b
