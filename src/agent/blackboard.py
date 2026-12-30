"""Latest artifact per (trade_date, key). Artifacts themselves stay append-only."""
from __future__ import annotations

import sqlite3

from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_blackboard (
    trade_date TEXT NOT NULL,
    key        TEXT NOT NULL,
    artifact_id TEXT NOT NULL,
    version    INTEGER NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(trade_date, key)
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def put(conn: sqlite3.Connection, trade_date: str, key: str, artifact_id: str) -> None:
    with conn:
        conn.execute(
            "INSERT INTO agent_blackboard(trade_date,key,artifact_id,version,updated_at)"
            " VALUES(?,?,?,1,?) ON CONFLICT(trade_date,key) DO UPDATE SET"
            " artifact_id=excluded.artifact_id, version=version+1, updated_at=excluded.updated_at",
            (trade_date, key, artifact_id, utc_now()),
        )


def get(conn: sqlite3.Connection, trade_date: str, key: str) -> str | None:
    row = conn.execute(
        "SELECT artifact_id FROM agent_blackboard WHERE trade_date=? AND key=?",
        (trade_date, key),
    ).fetchone()
    return str(row[0]) if row else None
