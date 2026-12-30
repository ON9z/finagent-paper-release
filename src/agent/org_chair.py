"""Deterministic chair: builds the agenda, dispatches steps, never calls an LLM."""
from __future__ import annotations

import sqlite3

from src.agent import risk_state
from src.agent.decision_ledger import utc_now
from src.agent.org_roles import CRITICAL_AGENTS, SYNC_STEPS

_SCHEMA = """
CREATE TABLE IF NOT EXISTS org_agenda (
    trade_date TEXT NOT NULL,
    sync       TEXT NOT NULL,
    step_no    INTEGER NOT NULL,
    agent      TEXT NOT NULL,
    depends_on TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'pending',
    updated_at TEXT NOT NULL,
    PRIMARY KEY(trade_date, sync, step_no)
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    # run_sync may write REDUCE_ONLY on a critical-agent failure; its storage
    # must exist wherever the chair is usable. risk_state.init_schema is
    # idempotent (CREATE TABLE IF NOT EXISTS).
    risk_state.init_schema(conn)
    conn.commit()


def build_agenda(conn: sqlite3.Connection, trade_date: str, sync: str,
                 steps: list[dict] | None = None) -> list[dict]:
    """Insert missing agenda steps without disturbing stored statuses.

    Resumability: a second call for the same ``(trade_date, sync)`` keeps the
    existing rows (and therefore their ``done``/``failed`` statuses); only
    steps absent from the table are inserted as ``pending``. The returned
    entries carry the stored ``status`` so ``run_sync`` can skip finished work.

    ``steps`` defaults to the canonical ``SYNC_STEPS[sync]``; a caller may pass
    a filtered copy (e.g. the sidecar's ``--no-wave2`` mode) without mutating the
    shared table.

    A step keeps its **canonical** ``step_no``, looked up by agent in the
    *current* ``SYNC_STEPS[sync]``. Re-indexing by filtered position would
    alias a removed step's stored status onto its successor -- e.g. after a
    partial Wave 2 preopen, ``portfolio_manager`` would inherit
    ``macro_analyst``'s ``done`` row and be skipped.

    That invariant is relative to **one** list layout. Stored status is keyed
    by the canonical ``step_no`` of the current list, so changing the list
    (such as inserting ``quant_researcher`` mid-list) can alias statuses for a
    date that was partially run under an older layout: the old step 5 and the
    new step 5 may name different agents. Nothing is mis-read for a sync whose
    list did not change; production so far has only ``2026-12-01 midday``
    (three agents, unchanged list). After a layout change, replay only dates
    that never ran, or migrate ``org_agenda`` rows by **agent**, not position.
    """
    canonical = SYNC_STEPS[sync]
    steps = list(canonical) if steps is None else list(steps)
    canonical_no: dict[str, int] = {}
    for i, step in enumerate(canonical):
        canonical_no.setdefault(step["agent"], i)
    numbered = [(canonical_no.get(step["agent"], i), step)
                for i, step in enumerate(steps)]
    with conn:
        for step_no, step in numbered:
            conn.execute(
                "INSERT OR IGNORE INTO org_agenda"
                "(trade_date,sync,step_no,agent,depends_on,status,updated_at)"
                " VALUES(?,?,?,?,?,'pending',?)",
                (trade_date, sync, step_no, step["agent"],
                 ",".join(step["depends_on"]), utc_now()),
            )
    stored = {row["step_no"]: row["status"] for row in conn.execute(
        "SELECT step_no, status FROM org_agenda WHERE trade_date=? AND sync=?",
        (trade_date, sync),
    )}
    return [{"step_no": step_no, **step, "status": stored.get(step_no, "pending")}
            for step_no, step in numbered]


def run_sync(conn: sqlite3.Connection, trade_date: str, sync: str, dispatch,
             steps: list[dict] | None = None) -> dict:
    agenda = build_agenda(conn, trade_date, sync, steps)
    done: list[str] = []
    for step in agenda:
        if step["status"] == "done":
            # Already finished: count it as satisfied so dependants still run.
            done.append(step["agent"])
            continue
        missing = [d for d in step["depends_on"] if d not in done]
        if missing:
            return {"ok": False, "failed": step["agent"], "reason": f"deps:{missing}"}
        try:
            dispatch(step)
        except Exception as exc:
            with conn:
                conn.execute("UPDATE org_agenda SET status='failed', updated_at=?"
                             " WHERE trade_date=? AND sync=? AND step_no=?",
                             (utc_now(), trade_date, sync, step["step_no"]))
            if step["agent"] in CRITICAL_AGENTS:
                # Spec §4.7 / I17: a critical role failing takes the account to
                # REDUCE_ONLY. Only the risk_state recovery rule can undo it.
                risk_state.set_state(
                    conn, risk_state.RiskState.REDUCE_ONLY,
                    f"agent_failed:{step['agent']}", actor="org_chair")
            return {"ok": False, "failed": step["agent"], "reason": repr(exc)}
        with conn:
            conn.execute("UPDATE org_agenda SET status='done', updated_at=?"
                         " WHERE trade_date=? AND sync=? AND step_no=?",
                         (utc_now(), trade_date, sync, step["step_no"]))
        done.append(step["agent"])
    return {"ok": True, "done": done}
