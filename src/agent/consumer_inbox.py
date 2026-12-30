"""Terminal duplicate-delivery guard keyed by the stable business ``message_id``.

This module is *not* the at-least-once engine. It records which message ids have
already been handled so a redelivered message cannot apply its effect twice.

Contract
--------
- ``claimed`` is the only non-terminal status. ``done`` and ``failed`` are both
  terminal: ``claim()`` returns ``False`` for a row in any of them, by design,
  and ``mark_done``/``mark_failed`` only transition a row that is still
  ``claimed`` (a ``done`` row cannot become ``failed`` and vice versa).
- In-flight liveness, attempts, lease expiry, reclaim and dead-letter are the
  ``message_bus`` module's job (Task 6; it does not exist yet). Do not encode
  those here, and do not add a failed-reclaim path to ``claim()``.
- Call ``claim()`` only after the effect is committed — and only if the effect
  is separately idempotent (``effect_keys.reserve_effect``) or the claim shares
  the effect's transaction. Otherwise a crash after the effect commits and
  before ``claim()`` leaves no inbox row, and redelivery applies the effect
  twice. Claim-then-act would record a duplicate guard for work that may never
  happen. Alternatively, use the message bus as the liveness gate.
- ``claim() == False`` means "this message_id already has a row". Callers must
  NOT read it as "drop silently": inspect ``status`` to decide what to do.
"""
from __future__ import annotations

import sqlite3

from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS consumer_inbox (
    message_id TEXT PRIMARY KEY,
    consumer   TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'claimed',
    error      TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def claim(conn: sqlite3.Connection, message_id: str, consumer: str) -> bool:
    """Claim a message once. True = claimed now; False = already claimed."""
    if not message_id:
        raise ValueError("message_id must be non-empty")
    cur = conn.execute(
        "INSERT OR IGNORE INTO consumer_inbox(message_id,consumer,status,created_at)"
        " VALUES(?,?,'claimed',?)",
        (message_id, consumer, utc_now()),
    )
    conn.commit()
    return cur.rowcount == 1


def mark_done(conn: sqlite3.Connection, message_id: str) -> None:
    """Transition claimed -> done. Terminal rows are never rewritten."""
    conn.execute(
        "UPDATE consumer_inbox SET status='done'"
        " WHERE message_id=? AND status='claimed'", (message_id,),
    )
    conn.commit()


def mark_failed(conn: sqlite3.Connection, message_id: str, error: str) -> None:
    """Transition claimed -> failed. Terminal rows are never rewritten."""
    conn.execute(
        "UPDATE consumer_inbox SET status='failed', error=?"
        " WHERE message_id=? AND status='claimed'",
        (error, message_id),
    )
    conn.commit()
