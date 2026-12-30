"""Durable daily-run state machine (checkpoint / resume).

The daily loop is a sequence of idempotent steps. A crash leaves the last
completed step in ``agent_runs``; the next process resumes from there instead
of re-running the whole day (and duplicating orders).
"""
from __future__ import annotations

import json
import sqlite3

from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_runs (
    run_id          TEXT PRIMARY KEY,
    trade_date      TEXT NOT NULL,
    step            TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('running','done','failed','halted')),
    checkpoint_json TEXT,
    updated_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_runs_date
    ON agent_runs(trade_date, updated_at);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def start_run(conn: sqlite3.Connection, run_id: str, trade_date: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO agent_runs(run_id, trade_date, step, status,"
        " checkpoint_json, updated_at) VALUES(?,?,?,?,?,?)",
        (run_id, trade_date, "start", "running", None, utc_now()),
    )
    conn.commit()


def get_run(conn: sqlite3.Connection, run_id: str) -> dict:
    row = conn.execute("SELECT * FROM agent_runs WHERE run_id=?", (run_id,)).fetchone()
    if row is None:
        raise KeyError(f"run not found: {run_id!r}")
    return dict(row)


def step_done(
    conn: sqlite3.Connection, run_id: str, step: str,
    checkpoint: dict | None = None,
) -> None:
    row = get_run(conn, run_id)
    if row["status"] != "running":
        raise ValueError(f"run {run_id!r} is {row['status']}, not running")
    conn.execute(
        "UPDATE agent_runs SET step=?, checkpoint_json=?, updated_at=? WHERE run_id=?",
        (step,
         json.dumps(checkpoint, ensure_ascii=False, sort_keys=True) if checkpoint else None,
         utc_now(), run_id),
    )
    conn.commit()


def mark_done(conn: sqlite3.Connection, run_id: str) -> None:
    get_run(conn, run_id)
    conn.execute(
        "UPDATE agent_runs SET status='done', updated_at=? WHERE run_id=?",
        (utc_now(), run_id),
    )
    conn.commit()


def mark_failed(conn: sqlite3.Connection, run_id: str, reason: str) -> None:
    _finish(conn, run_id, "failed", reason)


def mark_halted(conn: sqlite3.Connection, run_id: str, reason: str) -> None:
    _finish(conn, run_id, "halted", reason)


def _finish(conn: sqlite3.Connection, run_id: str, status: str, reason: str) -> None:
    get_run(conn, run_id)
    conn.execute(
        "UPDATE agent_runs SET status=?, checkpoint_json=?, updated_at=? WHERE run_id=?",
        (status, json.dumps({"reason": reason}, ensure_ascii=False), utc_now(), run_id),
    )
    conn.commit()


def resume_point(conn: sqlite3.Connection, run_id: str) -> str:
    row = get_run(conn, run_id)
    return str(row["step"]) if row["status"] == "running" else str(row["status"])
