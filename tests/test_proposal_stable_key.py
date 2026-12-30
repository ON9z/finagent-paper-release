"""Stable decision keys (I4): a retried proposal must not mint a new decision_id.

``proposal_builder.propose`` used to derive a fresh ``dec-<uuid>`` on every
call, so a 60-second tick produced a new decision (and therefore a new order
idempotency key) for the same symbol. With shadow off that becomes duplicate
paper orders. ``decision_key`` makes the business key caller-controlled: the
same key reuses the existing decision and appends nothing.

The reuse path deliberately keeps the *first* proposal's content (the brief's
semantics). That is observable below; the gateway's decision->intent
consistency check is the downstream guard against a mismatched reuse.
"""
from __future__ import annotations

from src.agent.decision_ledger import connect, init_schema, iter_events
from src.agent.proposal_builder import propose


def _conn(tmp_path):
    c = connect(tmp_path / "e.db")
    init_schema(c)
    return c


def _propose(c, *, key, symbol="600000", side="BUY"):
    return propose(
        c, account="agent_paper", stage="decision", symbol=symbol, intent=side,
        hypothesis="stable-key test", confidence=0.6, confidence_source="llm",
        snapshot_id="snap-1", decision_key=key,
    )


def _count(c, event_type: str) -> int:
    return c.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type=?", (event_type,),
    ).fetchone()[0]


def test_same_key_reuses_one_decision_and_appends_nothing(tmp_path):
    c = _conn(tmp_path)
    first = _propose(c, key="2026-12-01:decision:execution_trader")
    second = _propose(c, key="2026-12-01:decision:execution_trader")

    assert first == second == "2026-12-01:decision:execution_trader"
    # Both the DecisionProposed and its EvidenceSnapshot are written once.
    assert _count(c, "DecisionProposed") == 1
    assert _count(c, "EvidenceSnapshot") == 1
    rows = iter_events(c, decision_id=first)
    assert [r["event_type"] for r in rows] == ["DecisionProposed", "EvidenceSnapshot"]


def test_reuse_keeps_the_first_proposal_content(tmp_path):
    """The reused decision is not rewritten by a later call with new content."""
    c = _conn(tmp_path)
    key = "2026-12-01:decision:execution_trader"
    _propose(c, key=key, symbol="600000", side="BUY")
    _propose(c, key=key, symbol="000001", side="SELL")

    assert _count(c, "DecisionProposed") == 1
    payload = iter_events(c, decision_id=key, event_type="DecisionProposed")[0]
    assert '"symbol": "600000"' in payload["payload_json"]
    assert '"intent": "BUY"' in payload["payload_json"]


def test_different_keys_create_two_decisions(tmp_path):
    c = _conn(tmp_path)
    a = _propose(c, key="2026-12-01:decision:execution_trader")
    b = _propose(c, key="2026-12-01:midday:execution_trader")

    assert a != b
    assert _count(c, "DecisionProposed") == 2
    assert _count(c, "EvidenceSnapshot") == 2


def test_absent_key_keeps_the_uuid_behaviour(tmp_path):
    """Backward compatibility: no key => the legacy per-call uuid."""
    c = _conn(tmp_path)
    a = _propose(c, key=None)
    b = _propose(c, key=None)
    assert a != b
    assert a.startswith("dec-") and b.startswith("dec-")
    assert _count(c, "DecisionProposed") == 2


def test_empty_key_is_rejected(tmp_path):
    """An empty business key is a caller bug, not a licence to mint a uuid."""
    import pytest

    c = _conn(tmp_path)
    with pytest.raises(ValueError):
        _propose(c, key="")
    assert _count(c, "DecisionProposed") == 0
