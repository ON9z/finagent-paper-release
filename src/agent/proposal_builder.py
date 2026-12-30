"""Build decision proposals (events) from signals or LLM output.

This module never places an order. It writes ``DecisionProposed`` and
``EvidenceSnapshot`` events, and records gate outcomes. The OrderGateway is the
only module allowed to submit an order.

Stable keys (I4): callers that re-evaluate the same business decision (e.g. a
60-second tick, or a sidecar re-run) pass ``decision_key``. The first call uses
it as the ``decision_id``; later calls with the same key reuse that decision and
append nothing, so the order idempotency key derived from it does not change
between attempts.
"""
from __future__ import annotations

import json
import sqlite3
import uuid

from src.agent.decision_ledger import append_event

HORIZON_MIN = 1
HORIZON_MAX = 20


def _prediction_horizon(horizon_days: int | None) -> int:
    """Validate the prediction horizon. ``None`` means the 1-day default."""
    if horizon_days is None:
        return 1
    if (isinstance(horizon_days, bool) or not isinstance(horizon_days, int)
            or not HORIZON_MIN <= horizon_days <= HORIZON_MAX):
        raise ValueError(
            f"horizon_days must be an integer in {HORIZON_MIN}..{HORIZON_MAX},"
            f" got {horizon_days!r}")
    return horizon_days


def _has_proposal(conn: sqlite3.Connection, decision_id: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM agent_events WHERE decision_id=? AND event_type='DecisionProposed'"
        " ORDER BY event_id LIMIT 1",
        (decision_id,),
    ).fetchone()
    return row is not None


def _has_prediction(conn: sqlite3.Connection, decision_id: str,
                    horizon_days: int) -> bool:
    """True when this decision already carries a Prediction for the horizon."""
    rows = conn.execute(
        "SELECT payload_json FROM agent_events"
        " WHERE event_type='Prediction' AND decision_id=?",
        (decision_id,),
    ).fetchall()
    for row in rows:
        try:
            payload = json.loads(row[0])
        except (TypeError, ValueError):
            continue
        if isinstance(payload, dict) and payload.get("horizon_days") == horizon_days:
            return True
    return False


def _record_prediction(
    conn: sqlite3.Connection,
    *,
    decision_id: str,
    symbol: str,
    intent: str,
    hypothesis: str,
    confidence: float,
    trade_date: str | None,
    horizon_days: int,
    actor: str,
) -> None:
    """Append the decision's ``Prediction`` once (per decision + horizon).

    Only a directional decision (BUY/SELL) with a known trade date can be
    scored later; without a trade date there is no truthful entry close, so no
    prediction is invented from ``date.today()``. Both ``None`` and ``""`` mean
    "absent" -- an empty string must never become ``entry_date=""``.
    """
    if intent not in ("BUY", "SELL") or not trade_date:
        return
    if _has_prediction(conn, decision_id, horizon_days):
        return
    append_event(conn, "Prediction", {
        "decision_id": decision_id,
        "symbol": symbol,
        "entry_date": str(trade_date),
        "horizon_days": horizon_days,
        "direction": "up" if intent == "BUY" else "down",
        "confidence": float(confidence),
        "basis": str(hypothesis)[:200],
        # Spec §8.1: a prediction is scored on the close-to-close return.
        "scoring_rule": "close_to_close_return",
    }, decision_id=decision_id, actor=actor)


def propose(
    conn: sqlite3.Connection,
    *,
    account: str,
    stage: str,
    symbol: str,
    intent: str,
    hypothesis: str,
    confidence: float,
    confidence_source: str,
    snapshot_id: str,
    actor: str = "proposal_builder",
    applied_lessons: list[str] | None = None,
    base_confidence: float | None = None,
    decision_key: str | None = None,
    trade_date: str | None = None,
    horizon_days: int | None = None,
) -> str:
    horizon = _prediction_horizon(horizon_days)
    if decision_key is not None:
        if not decision_key:
            raise ValueError("decision_key must be non-empty when provided")
        decision_id = decision_key
        if _has_proposal(conn, decision_id):
            # Same business decision: reuse the id and write nothing new.
            # In particular do not write a Prediction here: the recorded
            # DecisionProposed already names its symbol/intent, and a replay
            # call may disagree (e.g. a different symbol or side). Appending
            # from the reuse call would leave a prediction that contradicts
            # the decision it claims to describe.
            return decision_id
    else:
        decision_id = f"dec-{uuid.uuid4().hex}"
    payload = {
        "account": account,
        "stage": stage,
        "symbol": symbol,
        "intent": intent,
        "hypothesis": hypothesis,
        "confidence": float(confidence),
        "confidence_source": confidence_source,
    }
    # The trade date the decision was made *for*, which is not necessarily the
    # event's wall-clock date (a replay/backfill runs later). The learning
    # officer uses it to pick the entry close.
    if trade_date is not None:
        payload["trade_date"] = str(trade_date)
    if base_confidence is not None:
        payload["base_confidence"] = float(base_confidence)
    if applied_lessons:
        payload["applied_lessons"] = list(applied_lessons)
    append_event(conn, "DecisionProposed", payload,
                 decision_id=decision_id, actor=actor)
    append_event(conn, "EvidenceSnapshot", {
        "snapshot_id": snapshot_id,
        "symbol": symbol,
    }, decision_id=decision_id, actor=actor)
    _record_prediction(
        conn, decision_id=decision_id, symbol=symbol, intent=intent,
        hypothesis=hypothesis, confidence=confidence,
        trade_date=trade_date, horizon_days=horizon, actor=actor)
    return decision_id


def add_gate(
    conn: sqlite3.Connection, decision_id: str, gate: str,
    passed: bool, reason: str,
) -> None:
    append_event(conn, "GateEvaluated", {
        "gate": gate,
        "passed": bool(passed),
        "reason": reason,
    }, decision_id=decision_id, actor="gate")
