"""Durable daily step runner.

Steps are idempotent by contract. A crash leaves ``agent_runs.step`` at the last
completed step; the next call resumes there (the checkpoint step is re-run, so
the caller must make it idempotent). A ``should_halt`` callback can stop before
a step and mark the run halted.
"""
from __future__ import annotations

import sqlite3
from collections.abc import Callable

from src.agent.agent_runs import (
    get_run, init_schema, mark_done, mark_failed, mark_halted, start_run,
    step_done,
)

STEPS = (
    "premarket_data", "premarket_plan", "intraday_scan", "midday",
    "postmarket_settle", "reflect", "learn", "report",
)


def run_steps(
    conn: sqlite3.Connection, run_id: str, trade_date: str,
    steps: dict[str, Callable[[], None]], *,
    should_halt: Callable[[str], bool] | None = None,
) -> dict:
    init_schema(conn)
    start_run(conn, run_id, trade_date)
    run = get_run(conn, run_id)
    if run["status"] == "done":
        return run
    if run["status"] in ("failed", "halted"):
        raise RuntimeError(f"run {run_id!r} is {run['status']}; start a new run_id")

    start_at = str(run["step"])
    started = start_at == "start"
    for name in STEPS:
        if name not in steps:
            if name == start_at:
                started = True
            continue
        if not started and name != start_at:
            continue
        started = True
        if should_halt and should_halt(name):
            mark_halted(conn, run_id, f"halt_before:{name}")
            return get_run(conn, run_id)
        try:
            steps[name]()
        except Exception as exc:
            mark_failed(conn, run_id, repr(exc))
            raise
        step_done(conn, run_id, name, {"ok": True})

    mark_done(conn, run_id)
    return get_run(conn, run_id)
