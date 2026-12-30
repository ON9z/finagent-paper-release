"""Token budget reservations: pre-call reserve, post-call settle, hard stop.

Contract (spec §9 "成本与降级"):

* daily hard caps are 1,000,000 input / 200,000 output tokens;
* ``reserve`` is the **pre-call** gate: check-and-insert runs under one
  SQLite write lock (``BEGIN IMMEDIATE``), so two concurrent callers cannot
  both read the same total and both squeeze past the cap.  ``None`` means
  "refuse this LLM task" -- the scheduler must not call the model;
* ``settle`` records the **post-call** actual usage for a reservation;
* a reservation that is never settled keeps counting at its estimate.  That
  over-counts (a crashed caller looks like it used the whole reservation)
  instead of under-counting -- the safe direction for a hard cap.

The table lives wherever the caller's connection points (the control-plane
DB), so tests can use a temporary DB and production is never touched here.
"""
from __future__ import annotations

import sqlite3

from src.agent.decision_ledger import utc_now

DEFAULT_CAP_IN = 1_000_000
DEFAULT_CAP_OUT = 200_000
DEGRADED_NUMERATOR = 4  # 80% == 4/5, kept as integers to avoid float edges
DEGRADED_DENOMINATOR = 5

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_budget_reservations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    day        TEXT NOT NULL,
    agent_id   TEXT NOT NULL,
    est_in     INTEGER NOT NULL,
    est_out    INTEGER NOT NULL,
    actual_in  INTEGER,
    actual_out INTEGER,
    status     TEXT NOT NULL DEFAULT 'reserved',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_budget_day
    ON agent_budget_reservations(day, agent_id);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def usage(conn: sqlite3.Connection, day: str) -> dict[str, tuple[int, int]]:
    """Per-agent (input, output) totals for *day*.

    Settled rows count their actuals; still-reserved rows count their
    estimate, so pending calls are visible to the next ``reserve``.
    """
    rows = conn.execute(
        "SELECT agent_id,"
        " COALESCE(SUM(COALESCE(actual_in,est_in)),0) AS i,"
        " COALESCE(SUM(COALESCE(actual_out,est_out)),0) AS o"
        " FROM agent_budget_reservations WHERE day=? GROUP BY agent_id",
        (day,),
    ).fetchall()
    return {r[0]: (int(r[1]), int(r[2])) for r in rows}


def _total(conn: sqlite3.Connection, day: str) -> tuple[int, int]:
    u = usage(conn, day)
    return (sum(v[0] for v in u.values()), sum(v[1] for v in u.values()))


def _as_count(name: str, value: int) -> int:
    value = int(value)
    if value < 0:
        raise ValueError(f"{name} must be >= 0, got {value}")
    return value


def reserve(conn: sqlite3.Connection, day: str, agent_id: str,
            est_in: int, est_out: int,
            cap_in: int = DEFAULT_CAP_IN,
            cap_out: int = DEFAULT_CAP_OUT) -> int | None:
    """Atomically reserve budget.  Returns the reservation id, or None.

    None means the estimated call would push the day over a cap: the
    caller must refuse to start the LLM task.  A refused reservation
    leaves nothing behind in the table.
    """
    est_in = _as_count("est_in", est_in)
    est_out = _as_count("est_out", est_out)
    cap_in, cap_out = int(cap_in), int(cap_out)

    # BEGIN IMMEDIATE takes the write lock *before* the SELECT, so the
    # check-and-insert below is atomic across connections.  If the caller
    # already owns a transaction, stay inside it (they commit).
    own_txn = not conn.in_transaction
    if own_txn:
        conn.execute("BEGIN IMMEDIATE")
    try:
        total_in, total_out = _total(conn, day)
        if total_in + est_in > cap_in or total_out + est_out > cap_out:
            if own_txn:
                conn.rollback()
            return None
        cur = conn.execute(
            "INSERT INTO agent_budget_reservations(day,agent_id,est_in,est_out,created_at)"
            " VALUES(?,?,?,?,?)",
            (day, agent_id, est_in, est_out, utc_now()),
        )
        if own_txn:
            conn.commit()
        return int(cur.lastrowid)
    except BaseException:
        if own_txn and conn.in_transaction:
            conn.rollback()
        raise


def settle(conn: sqlite3.Connection, reservation_id: int,
           actual_in: int, actual_out: int) -> None:
    """Record actual usage for a reservation made by ``reserve``."""
    actual_in = _as_count("actual_in", actual_in)
    actual_out = _as_count("actual_out", actual_out)

    own_txn = not conn.in_transaction
    try:
        cur = conn.execute(
            "UPDATE agent_budget_reservations"
            " SET actual_in=?, actual_out=?, status='settled' WHERE id=?",
            (actual_in, actual_out, int(reservation_id)),
        )
        if cur.rowcount == 0:
            # A silent no-op here would leave the estimate in place and
            # look like a successful settlement.  Fail loudly instead.
            if own_txn and conn.in_transaction:
                conn.rollback()
            raise ValueError(f"unknown reservation id {reservation_id}")
        if own_txn:
            conn.commit()
    except BaseException:
        if own_txn and conn.in_transaction:
            conn.rollback()
        raise


def state(conn: sqlite3.Connection, day: str,
          cap_in: int = DEFAULT_CAP_IN,
          cap_out: int = DEFAULT_CAP_OUT) -> str:
    """``normal`` / ``degraded`` (>=80%) / ``hard_stop`` (>=100%)."""
    total_in, total_out = _total(conn, day)
    cap_in, cap_out = int(cap_in), int(cap_out)
    if total_in >= cap_in or total_out >= cap_out:
        return "hard_stop"
    if (total_in * DEGRADED_DENOMINATOR >= cap_in * DEGRADED_NUMERATOR
            or total_out * DEGRADED_DENOMINATOR >= cap_out * DEGRADED_NUMERATOR):
        return "degraded"
    return "normal"
