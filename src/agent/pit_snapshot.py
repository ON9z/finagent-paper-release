"""Point-in-time data snapshots.

A decision may only cite a snapshot registered here; replay uses the snapshot
reference, never today's live tables. All timestamps must carry a timezone and
are stored normalized to UTC, so a text ``ORDER BY event_time`` is chronological.
"""
from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone

from src.agent.decision_ledger import utc_now


class SnapshotNotFound(LookupError):
    pass


_SCHEMA = """
CREATE TABLE IF NOT EXISTS data_snapshots (
    snapshot_id  TEXT PRIMARY KEY,
    source       TEXT NOT NULL,
    event_time   TEXT NOT NULL,
    ingest_time  TEXT NOT NULL,
    content_hash TEXT NOT NULL DEFAULT '',
    payload_ref  TEXT NOT NULL,
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_data_snapshots_source_time
    ON data_snapshots(source, event_time);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def _require_tz(value: str, field: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError(f"{field} must include a timezone: {value!r}")
    return dt


def _normalize_utc(value: str, field: str) -> str:
    """Validate a tz-aware timestamp, then rewrite it in UTC.

    Every stored timestamp must carry the same offset: callers use
    ``ORDER BY event_time`` (a text sort), and mixed offsets (+08:00 vs +00:00)
    make that sort non-chronological.
    """
    return _require_tz(value, field).astimezone(timezone.utc).isoformat(
        timespec="seconds")


def register_snapshot(
    conn: sqlite3.Connection, source: str, event_time: str, ingest_time: str,
    payload_ref: str, *, content_hash: str = "", snapshot_id: str | None = None,
) -> str:
    event_time = _normalize_utc(event_time, "event_time")
    ingest_time = _normalize_utc(ingest_time, "ingest_time")
    sid = snapshot_id or f"snap-{uuid.uuid4().hex}"
    conn.execute(
        "INSERT INTO data_snapshots(snapshot_id, source, event_time, ingest_time,"
        " content_hash, payload_ref, created_at) VALUES(?,?,?,?,?,?,?)",
        (sid, source, event_time, ingest_time, content_hash, payload_ref, utc_now()),
    )
    conn.commit()
    return sid


def register_data_snapshot(
    conn: sqlite3.Connection, source: str, data_time: str, payload_ref: str,
    *, now: str | None = None, content_hash: str = "",
) -> str:
    """Register a snapshot whose ``event_time`` is the DATA's own time.

    ``ingest_time`` is when we stored it. Passing ``now`` for both is the bug
    this helper exists to prevent.
    """
    return register_snapshot(
        conn, source, data_time, now or utc_now(), payload_ref,
        content_hash=content_hash,
    )


def get_snapshot(conn: sqlite3.Connection, snapshot_id: str) -> dict:
    row = conn.execute("SELECT * FROM data_snapshots WHERE snapshot_id=?",
                       (snapshot_id,)).fetchone()
    if row is None:
        raise SnapshotNotFound(f"snapshot not found: {snapshot_id!r}")
    return dict(row)


def is_fresh(snapshot: dict, max_age_seconds: int, *,
             now: str | None = None, future_skew_seconds: int = 60) -> bool:
    if max_age_seconds < 0:
        raise ValueError("max_age_seconds must be >= 0")
    event_dt = _require_tz(str(snapshot["event_time"]), "event_time")
    now_dt = _require_tz(now, "now") if now else datetime.now(event_dt.tzinfo)
    age = (now_dt - event_dt).total_seconds()
    if age < -int(future_skew_seconds):
        return False
    return age <= max_age_seconds
