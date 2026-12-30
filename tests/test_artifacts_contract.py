"""Task 7: immutable artifacts + blackboard + structured turn contract."""
import sqlite3

import pytest
from pydantic import ValidationError

from src.agent import artifacts, blackboard
from src.agent.turn_contract import AgentOutput, validate_output


def _c(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    artifacts.init_schema(c)
    blackboard.init_schema(c)
    return c


def _raw(**over):
    base = {
        "agent_id": "portfolio_manager", "trade_date": "2026-12-01",
        "turn_id": "t1", "artifacts": [{
            "type": "DecisionProposal",
            "payload": {"symbol": "600000", "side": "BUY"},
            "evidence_refs": ["snap-1"], "as_of": "2026-12-01T14:40:00+08:00",
            "source_event_ids": ["e1"],
        }], "messages": [], "abstain": False, "reason": "",
    }
    base.update(over)
    return base


def _artifact(**over):
    a = {
        "type": "DecisionProposal",
        "payload": {"symbol": "600000", "side": "BUY"},
        "evidence_refs": ["snap-1"], "as_of": "2026-12-01T14:40:00+08:00",
        "source_event_ids": ["e1"],
    }
    a.update(over)
    return validate_output(_raw(artifacts=[a])).artifacts[0]


def test_missing_as_of_is_rejected():
    # source_event_ids is supplied so this test can only fail for the stated reason
    with pytest.raises(ValidationError):
        validate_output(_raw(artifacts=[{
            "type": "DecisionProposal", "payload": {}, "evidence_refs": [],
            "source_event_ids": [],
        }]))


def test_naive_as_of_is_rejected():
    with pytest.raises(ValidationError):
        validate_output(_raw(artifacts=[{
            "type": "DecisionProposal", "payload": {}, "as_of": "2026-12-01T14:40:00",
            "source_event_ids": [],
        }]))


def test_missing_source_event_ids_is_rejected():
    with pytest.raises(ValidationError):
        validate_output(_raw(artifacts=[{
            "type": "DecisionProposal", "payload": {},
            "as_of": "2026-12-01T14:40:00+08:00",
        }]))


def test_empty_source_event_ids_is_legal():
    out = validate_output(_raw(artifacts=[{
        "type": "DecisionProposal", "payload": {},
        "as_of": "2026-12-01T14:40:00+08:00", "source_event_ids": [],
    }]))
    assert out.artifacts[0].source_event_ids == []


def test_artifact_is_idempotent_and_blackboard_latest(tmp_path):
    c = _c(tmp_path)
    out = validate_output(_raw())
    a1 = artifacts.append_artifact(c, "eff-1", "pm", out.artifacts[0])
    a2 = artifacts.append_artifact(c, "eff-1", "pm", out.artifacts[0])
    assert a1 == a2
    blackboard.put(c, "2026-12-01", "portfolio_plan", a1)
    blackboard.put(c, "2026-12-01", "portfolio_plan", a1)
    assert blackboard.get(c, "2026-12-01", "portfolio_plan") == a1


def test_artifact_hash_is_stable_for_the_same_payload(tmp_path):
    c = _c(tmp_path)
    out = validate_output(_raw())
    a1 = artifacts.append_artifact(c, "eff-1", "pm", out.artifacts[0])
    a2 = artifacts.append_artifact(c, "eff-1", "pm", out.artifacts[0])
    assert a1 == a2
    rows = c.execute(
        "SELECT content_hash FROM agent_artifacts WHERE artifact_id=?", (a1,)
    ).fetchall()
    assert len(rows) == 1  # second append must not create a second row
    # key order in the payload dict must not change the hash
    reordered = validate_output(_raw(artifacts=[{
        "type": "DecisionProposal",
        "payload": {"side": "BUY", "symbol": "600000"},
        "evidence_refs": ["snap-1"], "as_of": "2026-12-01T14:40:00+08:00",
        "source_event_ids": ["e1"],
    }]))
    a3 = artifacts.append_artifact(c, "eff-2", "pm", reordered.artifacts[0])
    h1 = c.execute("SELECT content_hash FROM agent_artifacts WHERE artifact_id=?", (a1,)).fetchone()[0]
    h3 = c.execute("SELECT content_hash FROM agent_artifacts WHERE artifact_id=?", (a3,)).fetchone()[0]
    assert h1 == h3


def test_conflicting_payload_for_same_key_is_rejected(tmp_path):
    c = _c(tmp_path)
    out = validate_output(_raw())
    artifacts.append_artifact(c, "eff-1", "pm", out.artifacts[0])
    changed = validate_output(_raw(artifacts=[{
        "type": "DecisionProposal",
        "payload": {"symbol": "600000", "side": "SELL"},
        "evidence_refs": ["snap-1"], "as_of": "2026-12-01T14:40:00+08:00",
        "source_event_ids": ["e1"],
    }]))
    with pytest.raises(ValueError, match="immutable"):
        artifacts.append_artifact(c, "eff-1", "pm", changed.artifacts[0])


def test_conflicting_as_of_is_rejected(tmp_path):
    c = _c(tmp_path)
    artifacts.append_artifact(c, "eff-1", "pm", _artifact())
    with pytest.raises(ValueError, match="immutable"):
        artifacts.append_artifact(
            c, "eff-1", "pm", _artifact(as_of="2026-12-01T14:41:00+08:00"))


def test_conflicting_evidence_refs_is_rejected(tmp_path):
    c = _c(tmp_path)
    artifacts.append_artifact(c, "eff-1", "pm", _artifact())
    with pytest.raises(ValueError, match="immutable"):
        artifacts.append_artifact(
            c, "eff-1", "pm", _artifact(evidence_refs=["snap-2"]))


def test_conflicting_source_event_ids_is_rejected(tmp_path):
    c = _c(tmp_path)
    artifacts.append_artifact(c, "eff-1", "pm", _artifact())
    with pytest.raises(ValueError, match="immutable"):
        artifacts.append_artifact(
            c, "eff-1", "pm", _artifact(source_event_ids=["e2"]))


def test_zero_row_insert_is_not_reported_as_success(tmp_path):
    c = _c(tmp_path)
    # effect_id=None violates NOT NULL; INSERT OR IGNORE swallows the error and
    # writes nothing, so append_artifact must not hand back a phantom id.
    with pytest.raises(RuntimeError, match="wrote no row"):
        artifacts.append_artifact(c, None, "pm", _artifact())
    assert c.execute("SELECT COUNT(*) FROM agent_artifacts").fetchone()[0] == 0


def test_blackboard_latest_wins(tmp_path):
    c = _c(tmp_path)
    out = validate_output(_raw())
    a1 = artifacts.append_artifact(c, "eff-1", "pm", out.artifacts[0])
    a2 = artifacts.append_artifact(c, "eff-2", "pm", out.artifacts[0])
    assert a1 != a2
    blackboard.put(c, "2026-12-01", "portfolio_plan", a1)
    blackboard.put(c, "2026-12-01", "portfolio_plan", a2)
    assert blackboard.get(c, "2026-12-01", "portfolio_plan") == a2
    assert blackboard.get(c, "2026-12-02", "portfolio_plan") is None


def test_messages_require_tz_deadline():
    raw = _raw(messages=[{"to": "risk", "kind": "request", "payload": {},
                          "deadline_ts": "2026-12-01T15:00:00"}])
    with pytest.raises(ValidationError):
        validate_output(raw)
    raw["messages"][0]["deadline_ts"] = "2026-12-01T15:00:00+08:00"
    out: AgentOutput = validate_output(raw)
    assert out.messages[0].kind == "request"
