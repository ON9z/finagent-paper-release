from __future__ import annotations

import pytest

from src.agent.agent_runs import get_run, init_schema, start_run, step_done
from src.agent.daily_runner import STEPS, run_steps
from src.agent.decision_ledger import connect


def _conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    return c


def _steps(calls):
    return {name: (lambda n=name: calls.append(n)) for name in STEPS}


def test_runs_all_steps(tmp_path):
    c = _conn(tmp_path)
    calls: list[str] = []
    run = run_steps(c, "r1", "2026-11-29", _steps(calls))
    assert run["status"] == "done"
    assert calls == list(STEPS)


def test_resume_from_checkpoint(tmp_path):
    c = _conn(tmp_path)
    start_run(c, "r1", "2026-11-29")
    step_done(c, "r1", "premarket_data")
    step_done(c, "r1", "premarket_plan")
    calls: list[str] = []
    run = run_steps(c, "r1", "2026-11-29", _steps(calls))
    assert run["status"] == "done"
    # the last completed step is re-run (idempotent by contract), then the rest
    assert calls[0] == "premarket_plan"
    assert "premarket_data" not in calls
    assert calls[-1] == "report"


def test_halt_before_step(tmp_path):
    c = _conn(tmp_path)
    calls: list[str] = []
    run = run_steps(c, "r1", "2026-11-29", _steps(calls),
                    should_halt=lambda n: n == "midday")
    assert run["status"] == "halted"
    assert "midday" not in calls
    assert "premarket_plan" in calls


def test_failure_marks_failed(tmp_path):
    c = _conn(tmp_path)

    def boom():
        raise RuntimeError("boom")

    steps = {name: (lambda: None) for name in STEPS}
    steps["midday"] = boom
    with pytest.raises(RuntimeError):
        run_steps(c, "r1", "2026-11-29", steps)
    assert get_run(c, "r1")["status"] == "failed"
