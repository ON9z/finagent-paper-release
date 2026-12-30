"""Business-effect idempotency. One row per effect, independent of attempts."""
from __future__ import annotations

import sqlite3

from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS effect_keys (
    effect_id  TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,
    ref        TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def reserve_effect(conn: sqlite3.Connection, effect_id: str, kind: str, ref: str) -> bool:
    """Reserve an effect once. True = reserved now; False = already reserved."""
    if not effect_id:
        raise ValueError("effect_id must be non-empty")
    cur = conn.execute(
        "INSERT OR IGNORE INTO effect_keys(effect_id,kind,ref,created_at) VALUES(?,?,?,?)",
        (effect_id, kind, ref, utc_now()),
    )
    conn.commit()
    return cur.rowcount == 1
