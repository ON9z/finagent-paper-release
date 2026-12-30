"""One worker: claim -> handler -> mark done/failed. Write path stays short.

Carries two Task 6 obligations:

1. ``worker_id`` is passed to **both** ``mark_done`` and ``mark_failed`` so the
   bus ``claimed_by`` fence is live; the bus default ``None`` is unfenced.
2. The returned ``status`` is the state actually stored in
   ``agent_message_state`` after the transition, never a blanket guess. After
   the first handler failure the bus keeps the row ``pending`` (retryable);
   only the second failure dead-letters it as ``failed``.

Delivery is not gated here via ``consumer_inbox``: effect idempotency lives in
``effect_keys`` plus immutable artifacts.

A handler failure for a **critical** role also takes the account to
REDUCE_ONLY (spec §4.7 / I17); non-critical roles only degrade themselves. The
bus-level status is unchanged by that: the first failure stays retryable.
"""
from __future__ import annotations

import sqlite3

from src.agent import message_bus as mb, risk_state
from src.agent.org_roles import CRITICAL_AGENTS


def _actual_status(conn: sqlite3.Connection, message_id: str) -> str:
    """Read the stored state. ``row[0]`` works for both Row and tuple factories."""
    row = conn.execute(
        "SELECT status FROM agent_message_state WHERE message_id=?", (message_id,),
    ).fetchone()
    if row is None:
        raise RuntimeError(f"no agent_message_state row for claimed message {message_id!r}")
    return row[0]


def run_once(conn: sqlite3.Connection, handlers: dict,
             worker_id: str = "w1", *,
             agents: set[str] | None = None) -> dict | None:
    """Claim one message and run its handler.

    ``agents`` is forwarded to ``message_bus.claim_next`` so a worker serving a
    subset of roles does not claim (and then dead-letter) messages it cannot
    serve. ``None`` keeps the default "any role" behavior.
    """
    msg = mb.claim_next(conn, worker_id, agents=agents)
    if msg is None:
        return None
    message_id = msg["message_id"]
    handler = handlers.get(msg["to_agent"])
    if handler is None:
        reason = f"no_handler:{msg['to_agent']}"
        if msg["to_agent"] in CRITICAL_AGENTS:
            # Spec §4.7 / I17: a critical role with no handler is just as
            # unavailable as one whose handler raised.
            risk_state.set_state(
                conn, risk_state.RiskState.REDUCE_ONLY,
                f"no_handler:{msg['to_agent']}", actor="worker_pool")
        mb.mark_failed(conn, message_id, reason, worker_id=worker_id)
        return {"message_id": message_id,
                "status": _actual_status(conn, message_id), "reason": reason}
    try:
        handler(msg)
    except Exception as exc:
        reason = repr(exc)
        mb.mark_failed(conn, message_id, reason, worker_id=worker_id)
        if msg["to_agent"] in CRITICAL_AGENTS:
            # Spec §4.7 / I17: a critical role failing takes the account to
            # REDUCE_ONLY, independently of the bus retry state.
            risk_state.set_state(
                conn, risk_state.RiskState.REDUCE_ONLY,
                f"agent_failed:{msg['to_agent']}", actor="worker_pool")
        return {"message_id": message_id,
                "status": _actual_status(conn, message_id), "reason": reason}
    mb.mark_done(conn, message_id, worker_id=worker_id)
    return {"message_id": message_id, "status": _actual_status(conn, message_id)}
