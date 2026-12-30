"""Build a concrete lesson from an ``OutcomeAttributed`` payload.

Only meaningful moves (|return| >= 1%) produce a lesson; the rest are noise.
The lesson must name a concrete feature; prose-only is rejected upstream by
``agent_lessons.emit_lesson``.
"""
from __future__ import annotations

import sqlite3

from src.agent.agent_lessons import emit_lesson

MIN_ABS_RETURN = 0.01
MAX_ABS_MAGNITUDE = 0.1


def build_lesson_from_outcome(
    conn: sqlite3.Connection, outcome: dict, *, feature: str,
    applies_to: str, magnitude: float | None = None, confidence: float = 0.7,
    ttl_days: int | None = 90,
) -> str | None:
    ret = float(outcome.get("return_pct", 0.0))
    if abs(ret) < MIN_ABS_RETURN:
        return None
    mag = (float(magnitude) if magnitude is not None
           else max(-MAX_ABS_MAGNITUDE, min(MAX_ABS_MAGNITUDE, ret * 0.5)))
    return emit_lesson(
        conn,
        decision_id=str(outcome["decision_id"]),
        symbol=str(outcome["symbol"]),
        feature=str(feature),
        applies_to=str(applies_to),
        magnitude=mag,
        confidence=float(confidence),
        evidence=outcome,
        ttl_days=ttl_days,
    )
