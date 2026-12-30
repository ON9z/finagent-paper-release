"""Structured lessons: concrete, consumable, expirable.

A lesson is only useful if it names a concrete symbol/feature and can change a
future decision. Prose-only reflections are rejected at the door
(``NarrativeOnlyLesson``) so they cannot leak into the confidence consumer.

Lifecycle: candidate -> active -> retired (TTL or counter-evidence).
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone

from src.agent.decision_ledger import append_event


class NarrativeOnlyLesson(ValueError):
    pass


_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_lessons (
    lesson_id    TEXT PRIMARY KEY,
    decision_id  TEXT NOT NULL,
    symbol       TEXT,
    feature      TEXT,
    applies_to   TEXT NOT NULL,
    magnitude    REAL NOT NULL,
    confidence   REAL NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('candidate','active','retired')),
    ttl_days     INTEGER,
    evidence_json TEXT NOT NULL,
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_lessons_status
    ON agent_lessons(status, applies_to);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def emit_lesson(
    conn: sqlite3.Connection, *, decision_id: str, symbol: str, feature: str,
    applies_to: str, magnitude: float, confidence: float,
    evidence: dict, ttl_days: int | None = 90, status: str = "candidate",
) -> str:
    if not symbol or not feature:
        raise NarrativeOnlyLesson(
            "lesson must name a concrete symbol and feature; prose-only is not consumable"
        )
    if status not in ("candidate", "active", "retired"):
        raise ValueError(f"invalid lesson status: {status!r}")
    lesson_id = f"les-{uuid.uuid4().hex}"
    conn.execute(
        "INSERT INTO agent_lessons(lesson_id, decision_id, symbol, feature,"
        " applies_to, magnitude, confidence, status, ttl_days, evidence_json,"
        " created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (lesson_id, decision_id, symbol, feature, applies_to, float(magnitude),
         float(confidence), status, ttl_days,
         json.dumps(evidence, ensure_ascii=False, sort_keys=True),
         _utcnow().isoformat(timespec="seconds")),
    )
    conn.commit()
    append_event(conn, "LessonEmitted", {
        "lesson_id": lesson_id, "symbol": symbol, "feature": feature,
        "applies_to": applies_to, "magnitude": float(magnitude),
        "confidence": float(confidence), "status": status,
    }, decision_id=decision_id, actor="lesson_builder")
    return lesson_id


def activate(conn: sqlite3.Connection, lesson_id: str) -> None:
    row = conn.execute("SELECT * FROM agent_lessons WHERE lesson_id=?",
                       (lesson_id,)).fetchone()
    if row is None:
        raise KeyError(f"lesson not found: {lesson_id!r}")
    if float(row["confidence"]) < 0.6:
        raise ValueError("lesson confidence < 0.6; not enough evidence to consume")
    if abs(float(row["magnitude"])) < 0.01:
        raise ValueError("lesson magnitude < 0.01; too small to change a decision")
    conn.execute("UPDATE agent_lessons SET status='active' WHERE lesson_id=?",
                 (lesson_id,))
    conn.commit()
    append_event(conn, "LessonActivated", {"lesson_id": lesson_id},
                 decision_id=row["decision_id"], actor="lesson_builder")


def retire(conn: sqlite3.Connection, lesson_id: str, reason: str) -> None:
    row = conn.execute("SELECT * FROM agent_lessons WHERE lesson_id=?",
                       (lesson_id,)).fetchone()
    if row is None:
        raise KeyError(f"lesson not found: {lesson_id!r}")
    conn.execute("UPDATE agent_lessons SET status='retired' WHERE lesson_id=?",
                 (lesson_id,))
    conn.commit()
    append_event(conn, "LessonRetired", {"lesson_id": lesson_id, "reason": reason},
                 decision_id=row["decision_id"], actor="lesson_builder")


def _expired(row: sqlite3.Row, now: datetime) -> bool:
    ttl = row["ttl_days"]
    if ttl is None:
        return False
    created = datetime.fromisoformat(str(row["created_at"]))
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return now > created + timedelta(days=int(ttl))


def active_lessons(
    conn: sqlite3.Connection, *, applies_to: str | None = None,
    now: datetime | None = None,
) -> list[dict]:
    now = now or _utcnow()
    sql = "SELECT * FROM agent_lessons WHERE status='active'"
    args: list = []
    if applies_to:
        sql += " AND applies_to=?"
        args.append(applies_to)
    out: list[dict] = []
    for row in conn.execute(sql, args):
        if not _expired(row, now):
            out.append(dict(row))
    return out


def apply_lessons(
    conn: sqlite3.Connection, *, base_confidence: float, symbol: str,
    feature: str, applies_to: str, max_delta: float = 0.2,
    now: datetime | None = None,
) -> tuple[float, list[str]]:
    delta = 0.0
    applied: list[str] = []
    for row in active_lessons(conn, applies_to=applies_to, now=now):
        if row["symbol"] and row["symbol"] != symbol:
            continue
        if row["feature"] and row["feature"] != feature:
            continue
        delta += float(row["magnitude"])
        applied.append(str(row["lesson_id"]))
    delta = max(-float(max_delta), min(float(max_delta), delta))
    new_conf = min(0.95, max(0.05, float(base_confidence) + delta))
    return new_conf, applied
