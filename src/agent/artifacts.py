"""Immutable, hash-addressed artifacts. One row per (effect_id, type, ordinal).

Immutability is enforced two ways:
  * the artifact id is derived from ``(effect_id, type, ordinal)`` so retries
    address the same row (``INSERT OR IGNORE``);
  * the payload hash is stored and re-checked, so a *different* payload under
    an existing key raises instead of being silently dropped.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3

from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_artifacts (
    artifact_id TEXT PRIMARY KEY,
    effect_id   TEXT NOT NULL,
    agent_id    TEXT NOT NULL,
    type        TEXT NOT NULL,
    ordinal     INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL,
    evidence_refs_json TEXT NOT NULL,
    as_of       TEXT NOT NULL,
    source_event_ids_json TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    UNIQUE(effect_id, type, ordinal)
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def content_hash(artifact) -> str:
    """Stable hash of the payload: dict key order must not matter."""
    payload = json.dumps(artifact.payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def append_artifact(conn: sqlite3.Connection, effect_id: str, agent_id: str,
                    artifact, ordinal: int = 0) -> str:
    payload = json.dumps(artifact.payload, ensure_ascii=False, sort_keys=True)
    evidence_json = json.dumps(artifact.evidence_refs)
    source_ids_json = json.dumps(artifact.source_event_ids)
    h = content_hash(artifact)
    aid = "art-" + hashlib.sha256(
        f"{effect_id}|{artifact.type}|{ordinal}".encode()
    ).hexdigest()[:16]
    conn.execute(
        "INSERT OR IGNORE INTO agent_artifacts(artifact_id,effect_id,agent_id,type,ordinal,"
        "payload_json,evidence_refs_json,as_of,source_event_ids_json,content_hash,created_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (aid, effect_id, agent_id, artifact.type, ordinal,
         payload, evidence_json, artifact.as_of, source_ids_json, h, utc_now()),
    )
    conn.commit()
    # Re-read the whole row: INSERT OR IGNORE also swallows NOT NULL violations,
    # so a zero-row insert must not be reported as a successful write.
    row = conn.execute(
        "SELECT payload_json,evidence_refs_json,as_of,source_event_ids_json,content_hash"
        " FROM agent_artifacts WHERE artifact_id=?", (aid,)
    ).fetchone()
    if row is None:
        raise RuntimeError("artifact insert wrote no row")
    expected = (payload, evidence_json, artifact.as_of, source_ids_json, h)
    if tuple(row) != expected:
        raise ValueError(
            f"artifact {aid} is immutable: (effect_id={effect_id!r}, "
            f"type={artifact.type!r}, ordinal={ordinal}) already exists with "
            f"different content"
        )
    return aid
