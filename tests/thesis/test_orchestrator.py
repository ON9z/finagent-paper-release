# -*- coding: utf-8 -*-
from types import SimpleNamespace

from src.thesis.contracts import TaskSpec
from src.thesis import orchestrator


def _task():
    return TaskSpec(task_id="t1", as_of="2026-12-09", symbol="600000",
                    candidate={"symbol": "600000", "direction": "BUY",
                               "price": 10.0, "quantity": 100},
                    stock_info={"pre_close": 10.0, "is_st": 0,
                                "day_volume": 1_000_000},
                    position=SimpleNamespace(total_qty=1000,
                                             available_qty=1000),
                    meta={"ts": "2026-12-09T10:00:00"})


def _llm(prompt, facts):
    # First call: illegal lot; after FIX: legal.
    qty = 50 if "FIX:" not in prompt else 100
    return {"candidate": {"symbol": "600000", "direction": "BUY",
                          "price": 10.0, "quantity": qty},
            "calls": 1, "tokens": 10}


def test_multi_agent_feedback_converges():
    rec = orchestrator.run_task(_task(), "multi_agent", llm_fn=_llm)
    assert rec.ok is True and rec.iterations == 2 and rec.calls == 2
    assert rec.final["quantity"] == 100
    assert any(s["step"] == "extraction" for s in rec.trace)


def test_no_feedback_stops_after_first_rejection():
    rec = orchestrator.run_task(_task(), "no_feedback", llm_fn=_llm)
    assert rec.ok is False and rec.iterations == 1 and rec.calls == 2


def test_unconstrained_accepts_invalid_candidate():
    rec = orchestrator.run_task(_task(), "unconstrained", llm_fn=_llm)
    assert rec.ok is True and rec.valid is False and rec.violations


def test_single_agent_and_flat_are_single_call():
    for arm in ("single_agent", "flat"):
        rec = orchestrator.run_task(_task(), arm, llm_fn=_llm)
        assert rec.calls == 1, arm
        assert not any(s["step"] == "extraction" for s in rec.trace), arm


def test_staged_arms_make_extraction_call():
    for arm in ("multi_agent", "no_constraint", "no_feedback"):
        rec = orchestrator.run_task(_task(), arm, llm_fn=_llm)
        assert any(s["step"] == "extraction" for s in rec.trace), arm
        assert rec.calls >= 2, arm


def test_measure_only_arm_reports_violations_without_gating():
    rec = orchestrator.run_task(_task(), "no_constraint", llm_fn=_llm)
    assert rec.ok is True and rec.valid is False
    assert rec.violations


def test_quant_only_uses_seed_candidate():
    rec = orchestrator.run_task(_task(), "quant_only")
    assert rec.ok is True and rec.calls == 0


def test_multi_agent_fsm_reaches_accept():
    rec = orchestrator.run_task(_task(), "multi_agent", llm_fn=_llm)
    assert rec.fsm_state == "ACCEPT"
