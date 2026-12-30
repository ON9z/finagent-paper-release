from __future__ import annotations

import pytest

from src.agent.agent_runs import (
    get_run, init_schema, mark_done, mark_failed, mark_halted, resume_point,
    start_run, step_done,
)
from src.agent.decision_ledger import connect


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    yield c
    c.close()


def test_lifecycle_and_resume(conn):
    start_run(conn, "r1", "2026-11-29")
    assert get_run(conn, "r1")["status"] == "running"
    step_done(conn, "r1", "premarket_data")
    step_done(conn, "r1", "premarket_plan", {"note": "ok"})
    assert resume_point(conn, "r1") == "premarket_plan"
    mark_failed(conn, "r1", "boom")
    assert get_run(conn, "r1")["status"] == "failed"
    assert resume_point(conn, "r1") == "failed"


def test_start_is_idempotent(conn):
    start_run(conn, "r1", "2026-11-29")
    step_done(conn, "r1", "midday")
    start_run(conn, "r1", "2026-11-29")
    assert get_run(conn, "r1")["step"] == "midday"


def test_halt(conn):
    start_run(conn, "r1", "2026-11-29")
    mark_halted(conn, "r1", "stale_data")
    assert get_run(conn, "r1")["status"] == "halted"
    assert resume_point(conn, "r1") == "halted"


def test_unknown_run(conn):
    with pytest.raises(KeyError):
        get_run(conn, "nope")


def test_mark_done(conn):
    start_run(conn, "r1", "2026-11-29")
    mark_done(conn, "r1")
    assert get_run(conn, "r1")["status"] == "done"
    assert resume_point(conn, "r1") == "done"
