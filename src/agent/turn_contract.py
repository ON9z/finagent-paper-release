"""Structured agent output. Free text is not a decision input.

An agent turn may only emit an :class:`AgentOutput`; anything the orchestrator
acts on must come from ``artifacts`` (hash-addressed, immutable) or
``messages`` (typed, deadlined), never from prose.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

MessageKind = Literal["request", "inform", "proposal", "critique", "rebuttal",
                      "verdict", "decision", "escalate", "approval", "ack"]


def _tz(v: str) -> str:
    """Reject naive timestamps: an ``as_of`` without a zone is not auditable."""
    if not v or datetime.fromisoformat(v).tzinfo is None:
        raise ValueError("timestamp must include timezone")
    return v


class ArtifactOut(BaseModel):
    type: str
    payload: dict
    evidence_refs: list[str] = Field(default_factory=list)
    as_of: str
    # Required (no default): every artifact must name the events it came from.
    # An explicit empty list is legal (there may be no upstream event).
    source_event_ids: list[str]
    confidence: float | None = None

    @field_validator("as_of")
    @classmethod
    def _validate_as_of(cls, v: str) -> str:
        return _tz(v)


class MessageOut(BaseModel):
    to: str
    kind: MessageKind
    payload: dict
    deadline_ts: str

    @field_validator("deadline_ts")
    @classmethod
    def _validate_deadline(cls, v: str) -> str:
        return _tz(v)


class AgentOutput(BaseModel):
    agent_id: str
    trade_date: str
    turn_id: str
    artifacts: list[ArtifactOut]
    messages: list[MessageOut] = Field(default_factory=list)
    abstain: bool = False
    reason: str = ""


def validate_output(raw: dict) -> AgentOutput:
    return AgentOutput.model_validate(raw)
