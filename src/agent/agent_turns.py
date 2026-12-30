"""Per-turn observability; no business logic."""
from __future__ import annotations

import sqlite3

from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_turns (
    turn_id    TEXT PRIMARY KEY,
    agent_id   TEXT NOT NULL,
    message_id TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at   TEXT,
    status     TEXT NOT NULL DEFAULT 'running'
               CHECK (status IN ('running','done','failed')),
    tokens_in  INTEGER NOT NULL DEFAULT 0,
    tokens_out INTEGER NOT NULL DEFAULT 0,
    tool_calls INTEGER NOT NULL DEFAULT 0,
    error      TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_agent_turns_date
    ON agent_turns(trade_date);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA); conn.commit()


def start_turn(conn: sqlite3.Connection, turn_id: str, agent_id: str,
               message_id: str, trade_date: str) -> None:
    """Record the start of a turn.

    `trade_date` is required and explicit (mirrors `agent_runs.start_run`):
    observing a turn must never stamp it with the wall clock, or a replay
    would be filed under the wrong day.

    Idempotent: an existing `turn_id` is left untouched (``INSERT OR IGNORE``),
    so the first insert's metadata wins.
    """
    with conn:
        conn.execute(
            "INSERT OR IGNORE INTO agent_turns(turn_id,agent_id,message_id,trade_date,started_at)"
            " VALUES(?,?,?,?,?)", (turn_id, agent_id, message_id, trade_date, utc_now()),
        )


def finish_turn(conn: sqlite3.Connection, turn_id: str, status: str,
                tokens_in: int, tokens_out: int, tool_calls: int, error: str = "") -> None:
    """Record the end of a turn.

    `status` must be one of ``running`` / ``done`` / ``failed`` (schema CHECK).

    Known limitation: an unknown `turn_id` is a silent no-op (the UPDATE
    matches zero rows). This is the contract per the brief; a future follow-up
    may raise ``KeyError`` instead — this function's behaviour will not change
    here.
    """
    with conn:
        conn.execute(
            "UPDATE agent_turns SET ended_at=?, status=?, tokens_in=?, tokens_out=?,"
            " tool_calls=?, error=? WHERE turn_id=?",
            (utc_now(), status, int(tokens_in), int(tokens_out), int(tool_calls), error, turn_id),
        )


def summary(conn: sqlite3.Connection, trade_date: str) -> dict:
    """Aggregate the turns recorded for one trade date.

    ``failed`` counts every row whose status is not ``'done'`` — including
    turns still in ``'running'`` (started but never finished). For a live
    same-day view this means in-flight turns appear as failures; for an
    end-of-day view they are genuinely incomplete turns.
    """
    row = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(tokens_in),0) AS ti,"
        " COALESCE(SUM(tokens_out),0) AS to_,"
        " COALESCE(SUM(CASE WHEN status!='done' THEN 1 ELSE 0 END),0) AS failed"
        " FROM agent_turns WHERE trade_date=?", (trade_date,),
    ).fetchone()
    return {"turns": int(row["n"]), "tokens_in": int(row["ti"]),
            "tokens_out": int(row["to_"]), "failed": int(row["failed"])}
