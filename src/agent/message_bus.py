"""Append-only messages + mutable state projection with leases.

Contract
--------
- ``agent_messages`` holds message content and is append-only: DB triggers
  reject UPDATE and DELETE. All mutable runtime state lives in the
  ``agent_message_state`` projection.
- Claiming is one short ``BEGIN IMMEDIATE`` transaction (milliseconds). LLM and
  tool work happens *outside* any transaction; the result is written in a new
  short transaction. Never hold a transaction open across that work.
- ``attempts`` is incremented by each claim (a lease re-queue followed by a
  re-claim counts as another attempt).
- Retry policy: a failure while ``attempts < max_attempts`` returns the row to
  ``pending`` so it can be claimed again; once the attempts are exhausted the
  row is dead-lettered (``failed``) and is never claimed again. This is applied
  by every path, so the live worker loop needs no separate sweep:
  ``mark_failed``, ``requeue_expired`` and ``claim_next`` (before selecting)
  all dead-letter exhausted rows.
- ``mark_done``/``mark_failed`` only transition rows still in ``claimed`` and
  accept a ``worker_id`` fence; pass it in production so a stale worker cannot
  finish or fail a claim that another worker has since stolen.
- ``source_event_ids`` is required on append (missing lineage must fail, not
  silently become ``[]``); an explicitly passed ``[]`` is stored as ``[]``.
- Timestamps are stored and compared in UTC, whole seconds. Caller-supplied
  ``now`` values may carry any offset; they are converted before comparison.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from src.agent.decision_ledger import utc_now

DEFAULT_MAX_ATTEMPTS = 2

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_messages (
    message_id TEXT PRIMARY KEY,
    trade_date TEXT NOT NULL,
    from_agent TEXT NOT NULL,
    to_agent   TEXT NOT NULL,
    kind       TEXT NOT NULL,
    correlation_id TEXT NOT NULL,
    deadline_ts TEXT NOT NULL,
    schema_version INTEGER NOT NULL DEFAULT 1,
    as_of      TEXT NOT NULL,
    source_event_ids TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    parent_message_id TEXT NOT NULL DEFAULT '',
    ttl INTEGER,
    assumptions_json TEXT NOT NULL DEFAULT '[]',
    confidence REAL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agent_message_state (
    message_id TEXT PRIMARY KEY REFERENCES agent_messages(message_id),
    status TEXT NOT NULL CHECK (status IN ('pending','claimed','done','failed')),
    claimed_by TEXT NOT NULL DEFAULT '',
    lease_expired_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_msg_state_status ON agent_message_state(status, lease_expired_at);
CREATE TRIGGER IF NOT EXISTS agent_messages_no_update
BEFORE UPDATE ON agent_messages
BEGIN
    SELECT RAISE(ABORT, 'agent_messages is append-only: UPDATE rejected');
END;
CREATE TRIGGER IF NOT EXISTS agent_messages_no_delete
BEFORE DELETE ON agent_messages
BEGIN
    SELECT RAISE(ABORT, 'agent_messages is append-only: DELETE rejected');
END;
"""

# The retry-vs-dead-letter decision, in one place so mark_failed,
# requeue_expired and claim_next cannot drift. Binds: (max_attempts, max_attempts).
# Rows with attempts left go back to 'pending' (owner cleared); exhausted rows
# are dead-lettered ('failed', claiming worker kept for diagnostics).
_ATTEMPTS_CASE_SQL = (
    " status = CASE WHEN attempts < ? THEN 'pending' ELSE 'failed' END,"
    " claimed_by = CASE WHEN attempts < ? THEN '' ELSE claimed_by END,"
    " lease_expired_at = NULL,"
)


def _check_max_attempts(max_attempts: int) -> None:
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")


def _norm_ts(value: str) -> str:
    """Normalise an offset-aware ISO timestamp to UTC, whole seconds."""
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("timestamp must carry a timezone offset, got %r" % (value,))
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def _fence(worker_id: str | None) -> tuple[str, tuple]:
    """Optional ``AND claimed_by=?`` guard. Production must pass worker_id."""
    if worker_id is None:
        return "", ()
    return " AND claimed_by = ?", (worker_id,)


def _agent_filter(agents: set[str] | None) -> tuple[str, tuple]:
    """Optional ``AND m.to_agent IN (...)`` claim filter.

    A worker that only serves a subset of roles (the sidecar's ``--no-wave2``
    mode) must not claim messages for agents it has no handler for: claiming
    then failing dead-letters a message a later full run could still serve. An
    empty set matches nothing (``AND 1=0``) rather than falling back to all.
    """
    if agents is None:
        return "", ()
    if not agents:
        return " AND 1=0", ()
    names = sorted(agents)
    return " AND m.to_agent IN (%s)" % ",".join("?" * len(names)), tuple(names)


def init_schema(conn: sqlite3.Connection) -> None:
    """Create tables and set the connection PRAGMAs. Idempotent.

    Call outside any open transaction. Other connections that write to the same
    DB should be opened through this function (or ``decision_ledger.connect``,
    which sets the same PRAGMAs).
    """
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=FULL")
    conn.executescript(_SCHEMA)
    conn.commit()


def append_message(conn: sqlite3.Connection, message: dict) -> str:
    """Append one message and seed its ``pending`` state row. Returns message_id.

    ``source_event_ids`` is required: a missing key raises ``KeyError`` so
    "no lineage" cannot be confused with "explicitly empty lineage". A duplicate
    ``message_id`` raises ``sqlite3.IntegrityError``; both the content and the
    state row are rolled back.
    """
    mid = str(message["message_id"])
    source_event_ids = message["source_event_ids"]  # required, no silent default
    with conn:
        conn.execute(
            "INSERT INTO agent_messages(message_id,trade_date,from_agent,to_agent,kind,"
            "correlation_id,deadline_ts,schema_version,as_of,source_event_ids,payload_json,"
            "parent_message_id,ttl,assumptions_json,confidence,created_at)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (mid, message["trade_date"], message["from_agent"], message["to_agent"],
             message["kind"], message["correlation_id"],
             _norm_ts(message["deadline_ts"]),
             int(message.get("schema_version", 1)),
             _norm_ts(message["as_of"]),
             json.dumps(source_event_ids),
             json.dumps(message.get("payload", {}), ensure_ascii=False),
             str(message.get("parent_message_id", "")),
             message.get("ttl"),
             json.dumps(message.get("assumptions", []), ensure_ascii=False),
             message.get("confidence"),
             utc_now()),
        )
        conn.execute(
            "INSERT INTO agent_message_state(message_id,status,updated_at) VALUES(?, 'pending', ?)",
            (mid, utc_now()),
        )
    return mid


def claim_next(conn: sqlite3.Connection, worker_id: str, *,
               now: str | None = None, lease_seconds: int = 120,
               max_attempts: int = DEFAULT_MAX_ATTEMPTS,
               agents: set[str] | None = None) -> dict | None:
    """Claim the oldest claimable message, or return None.

    Before selecting, expired leases and stale ``pending`` rows whose attempts
    are exhausted are dead-lettered (the same rule as ``mark_failed``), so the
    live worker loop does not depend on anyone calling ``requeue_expired``.
    Only rows with attempts left are claimable. The whole step is a single
    short ``BEGIN IMMEDIATE`` transaction.

    ``agents`` restricts the claim to messages addressed to that set of roles;
    ``None`` means all roles. The dead-letter sweep above stays global.
    """
    if lease_seconds <= 0:
        raise ValueError("lease_seconds must be > 0")
    _check_max_attempts(max_attempts)
    now = _norm_ts(now or utc_now())
    expiry = (datetime.fromisoformat(now) + timedelta(seconds=lease_seconds)).isoformat(
        timespec="seconds")
    conn.execute("BEGIN IMMEDIATE")
    try:
        # Dead-letter exhausted rows instead of letting them be reclaimed forever.
        # Binds follow _ATTEMPTS_CASE_SQL, then updated_at, then the WHERE.
        conn.execute(
            "UPDATE agent_message_state SET" + _ATTEMPTS_CASE_SQL +
            " updated_at=?"
            " WHERE (status='claimed' AND lease_expired_at IS NOT NULL"
            "        AND lease_expired_at<? AND attempts>=?)"
            "    OR (status='pending' AND attempts>=?)",
            (max_attempts, max_attempts, now, now, max_attempts, max_attempts),
        )
        agent_sql, agent_params = _agent_filter(agents)
        row = conn.execute(
            "SELECT m.* FROM agent_messages m JOIN agent_message_state s"
            " ON s.message_id=m.message_id"
            " WHERE s.attempts<?"
            "   AND (s.status='pending'"
            "        OR (s.status='claimed' AND s.lease_expired_at IS NOT NULL"
            "            AND s.lease_expired_at<?))"
            + agent_sql +
            " ORDER BY m.created_at, m.message_id LIMIT 1",
            (max_attempts, now, *agent_params),
        ).fetchone()
        if row is None:
            conn.commit()
            return None
        conn.execute(
            "UPDATE agent_message_state SET status='claimed', claimed_by=?,"
            " lease_expired_at=?, attempts=attempts+1, updated_at=? WHERE message_id=?",
            (worker_id, expiry, now, row["message_id"]),
        )
        conn.commit()
        return dict(row)
    except BaseException:
        conn.rollback()
        raise


def mark_done(conn: sqlite3.Connection, message_id: str,
              worker_id: str | None = None) -> None:
    """Transition claimed -> done and clear ``last_error``.

    Pass ``worker_id``: a stale worker's ``done`` must not land on a claim that
    another worker has since stolen (``claimed_by`` fence).
    """
    fence, fence_params = _fence(worker_id)
    with conn:
        conn.execute(
            "UPDATE agent_message_state SET status='done', lease_expired_at=NULL,"
            " last_error='', updated_at=?"
            " WHERE message_id=? AND status='claimed'" + fence,
            (utc_now(), message_id, *fence_params),
        )


def mark_failed(conn: sqlite3.Connection, message_id: str, error: str, *,
                max_attempts: int = DEFAULT_MAX_ATTEMPTS,
                worker_id: str | None = None) -> None:
    """Record a failure. Retry while attempts remain, else dead-letter.

    ``attempts < max_attempts`` => back to ``pending`` (lease cleared, error
    stored) so the message can be claimed again. Otherwise => ``failed``
    (dead-letter): the message is never claimed again. Rows that are
    ``done``/``failed``/``pending`` are left untouched.

    One atomic UPDATE decides the branch from the pre-update ``attempts``;
    there is no read-then-write race. Pass ``worker_id`` in production so a
    stale worker cannot fail a claim that another worker has stolen.
    """
    _check_max_attempts(max_attempts)
    fence, fence_params = _fence(worker_id)
    with conn:
        conn.execute(
            "UPDATE agent_message_state SET" + _ATTEMPTS_CASE_SQL +
            " last_error=?, updated_at=?"
            " WHERE message_id=? AND status='claimed'" + fence,
            (max_attempts, max_attempts, error, utc_now(), message_id, *fence_params),
        )


def requeue_expired(conn: sqlite3.Connection, *, now: str | None = None,
                    max_attempts: int = DEFAULT_MAX_ATTEMPTS) -> int:
    """Recover crashed claims: expired leases with attempts left go to ``pending``.

    Expired rows whose ``attempts`` are already exhausted are dead-lettered
    instead of requeued (same rule as ``mark_failed``). ``claim_next`` applies
    the same rule on its own, so this function is an explicit sweep, not a
    prerequisite. Returns the number of expired rows touched (requeued +
    dead-lettered).
    """
    _check_max_attempts(max_attempts)
    now = _norm_ts(now or utc_now())
    with conn:
        cur = conn.execute(
            "UPDATE agent_message_state SET" + _ATTEMPTS_CASE_SQL +
            " updated_at=?"
            " WHERE status='claimed' AND lease_expired_at IS NOT NULL"
            "   AND lease_expired_at<?",
            (max_attempts, max_attempts, now, now),
        )
    return cur.rowcount
