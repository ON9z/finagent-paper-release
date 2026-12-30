import sqlite3

import pytest

from src.agent import agent_turns as at


def _c(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    at.init_schema(c); return c


def test_turn_lifecycle_and_summary(tmp_path):
    c = _c(tmp_path)
    at.start_turn(c, "t1", "pm", "m1", "2026-12-01")
    at.finish_turn(c, "t1", "done", 1000, 200, 3)
    s = at.summary(c, "2026-12-01")
    assert s["turns"] == 1
    assert s["tokens_in"] == 1000
    assert s["failed"] == 0


def test_summary_counts_failures_and_isolates_dates(tmp_path):
    # Asymmetric on purpose: 2 failed vs 1 done, so an inverted predicate
    # (CASE WHEN status='done') would read failed=1 and go red.
    c = _c(tmp_path)
    at.start_turn(c, "t1", "pm", "m1", "2026-12-01")
    at.finish_turn(c, "t1", "done", 1000, 200, 3)
    at.start_turn(c, "t2", "pm", "m2", "2026-12-01")
    at.finish_turn(c, "t2", "failed", 100, 0, 0, "llm timeout")
    at.start_turn(c, "t3", "pm", "m3", "2026-12-01")
    at.finish_turn(c, "t3", "failed", 50, 0, 0, "tool error")
    at.start_turn(c, "t4", "pm", "m4", "2026-12-02")
    at.finish_turn(c, "t4", "done", 7, 7, 7)

    assert at.summary(c, "2026-12-01") == {
        "turns": 3, "tokens_in": 1150, "tokens_out": 200, "failed": 2,
    }


def test_summary_excludes_turns_from_other_dates(tmp_path):
    c = _c(tmp_path)
    at.start_turn(c, "t1", "pm", "m1", "2026-12-02")
    at.finish_turn(c, "t1", "done", 1000, 200, 3)

    assert at.summary(c, "2026-12-01") == {
        "turns": 0, "tokens_in": 0, "tokens_out": 0, "failed": 0,
    }
    assert at.summary(c, "2026-12-02")["turns"] == 1


def test_finish_turn_persists_tool_calls_error_and_ended_at(tmp_path):
    c = _c(tmp_path)
    at.start_turn(c, "t1", "pm", "m1", "2026-12-01")
    at.finish_turn(c, "t1", "failed", 12, 34, 5, "boom")

    row = c.execute(
        "SELECT * FROM agent_turns WHERE turn_id='t1'").fetchone()
    assert row["status"] == "failed"
    assert row["tokens_in"] == 12
    assert row["tokens_out"] == 34
    assert row["tool_calls"] == 5
    assert row["error"] == "boom"
    assert row["ended_at"] is not None


def test_summary_empty_date_returns_zeros(tmp_path):
    c = _c(tmp_path)
    assert at.summary(c, "2099-01-01") == {
        "turns": 0, "tokens_in": 0, "tokens_out": 0, "failed": 0,
    }


def test_start_turn_is_idempotent_first_row_wins(tmp_path):
    c = _c(tmp_path)
    at.start_turn(c, "t1", "pm", "m1", "2026-12-01")
    at.start_turn(c, "t1", "reviewer", "m2", "2026-12-02")

    row = c.execute(
        "SELECT * FROM agent_turns WHERE turn_id='t1'").fetchone()
    assert row["agent_id"] == "pm"
    assert row["message_id"] == "m1"
    assert row["trade_date"] == "2026-12-01"
    assert at.summary(c, "2026-12-01")["turns"] == 1
    assert at.summary(c, "2026-12-02")["turns"] == 0


def test_running_turn_counts_as_failed(tmp_path):
    # Documented contract: `failed` counts every row whose status is not 'done',
    # so a turn that started but never finished is visible as not-succeeded.
    c = _c(tmp_path)
    at.start_turn(c, "t1", "pm", "m1", "2026-12-01")

    s = at.summary(c, "2026-12-01")
    assert s["turns"] == 1
    assert s["failed"] == 1


def test_schema_enforces_status_check_and_date_index(tmp_path):
    c = _c(tmp_path)
    with pytest.raises(sqlite3.IntegrityError):
        at.start_turn(c, "t1", "pm", "m1", "2026-12-01")
        at.finish_turn(c, "t1", "halted", 0, 0, 0)

    idx = c.execute(
        "SELECT name FROM sqlite_master WHERE type='index'"
        " AND tbl_name='agent_turns' AND name='idx_agent_turns_date'").fetchone()
    assert idx is not None


def test_start_turn_requires_explicit_trade_date(tmp_path):
    c = _c(tmp_path)
    with pytest.raises(TypeError):
        at.start_turn(c, "t1", "pm", "m1")
