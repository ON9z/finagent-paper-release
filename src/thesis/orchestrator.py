# -*- coding: utf-8 -*-
"""Bounded generate -> validate -> feedback -> correct loop.

Arm structure is explicit.  ``staged`` arms make a separate extraction call
before generating a candidate; ``single`` / ``flat`` / ``direct`` arms make
one call.  Only ``validate`` arms let the validator gate acceptance; the
others still measure violations so the thesis can report them.
"""
from __future__ import annotations

import json
import time
from typing import Any, Callable

from src.thesis import arms as arm_table
from src.thesis import constraints_adapter, feedback
from src.thesis.fsm import ThesisFSM
from src.thesis.contracts import RunRecord, TaskSpec

_ROLE = {
    "single_agent": "single agent; propose and self-check before answering",
    "unconstrained": "direct LLM; no validator and no constraint checklist",
    "flat": ("four peer roles (extraction, generation, validation, "
             "scheduling) in one flat prompt; no chair and no retry"),
}


def _extract(task: TaskSpec) -> dict:
    facts = dict(task.facts or {})
    facts.setdefault("symbol", task.symbol)
    facts.setdefault("as_of", task.as_of)
    facts.setdefault("pre_close", task.stock_info.get("pre_close"))
    facts.setdefault("volume", task.stock_info.get("day_volume"))
    return facts


def _extract_prompt(task: TaskSpec, facts: dict) -> str:
    return (
        "role=information_extraction. Summarize the point-in-time facts for "
        f"symbol={task.symbol} as_of={task.as_of}. "
        f"pre_close={facts.get('pre_close')} volume={facts.get('volume')} "
        f"seed_candidate={json.dumps(task.candidate, ensure_ascii=False)} "
        "Return JSON facts only."
    )


def _prompt(task: TaskSpec, facts: dict, correction: str | None = None,
            arm: str = "") -> str:
    role = _ROLE.get(arm, "candidate generation in a bounded multi-agent loop")
    base = (f"role={role} symbol={task.symbol} as_of={task.as_of} "
            f"pre_close={facts.get('pre_close')} "
            f"volume={facts.get('volume')} "
            f"candidate={task.candidate}")
    extra = facts.get("extracted")
    if extra:
        base += f"\nfacts={json.dumps(extra, ensure_ascii=False)}"
    if correction:
        return base + f"\nFIX: {correction}"
    return base


def run_task(task: TaskSpec, arm: str, *,
             llm_fn: Callable[[str, dict], dict] | None = None,
             max_iters: int = arm_table.MAX_ITERS) -> RunRecord:
    cfg = arm_table.get(arm)
    start = time.monotonic()
    facts = _extract(task)
    fsm = ThesisFSM() if cfg["validate"] else None
    if fsm:
        fsm.fire("start")
    trace: list[dict] = []
    calls = tokens = 0
    final: dict | None = None
    violations: list[dict] = []
    iters = 0
    correction = None
    forced = None
    if cfg["llm"] and cfg["stages"] == "staged":
        if llm_fn is None:
            raise ValueError(f"arm {arm} requires llm_fn")
        ext = llm_fn(_extract_prompt(task, facts),
                     {**facts, "stage": "extract"}) or {}
        calls += int(ext.get("calls") or 1)
        tokens += int(ext.get("tokens") or 0)
        got = ext.get("facts")
        if isinstance(got, dict):
            facts["extracted"] = got
        trace.append({"iter": 0, "step": "extraction",
                      "facts": got if isinstance(got, dict) else None})
    if fsm:
        fsm.fire("extracted")
    for iters in range(1, max_iters + 1):
        if forced is not None:
            candidate = forced
            forced = None
        elif cfg["llm"]:
            if llm_fn is None:
                raise ValueError(f"arm {arm} requires llm_fn")
            result = llm_fn(_prompt(task, facts, correction, arm), facts) or {}
            calls += int(result.get("calls") or 1)
            tokens += int(result.get("tokens") or 0)
            candidate = result.get("candidate") or result
        else:
            candidate = dict(task.candidate)
        if not isinstance(candidate, dict):
            candidate = dict(task.candidate)
        final = candidate
        if fsm and fsm.state == "GENERATE":
            fsm.fire("generated")
        trace.append({"iter": iters, "step": "candidate",
                      "candidate": candidate, "correction": correction})
        got = constraints_adapter.validate(
            candidate, task.position, task.stock_info,
            ts=task.meta.get("ts"),
            day_volume=task.stock_info.get("day_volume"),
            calendar=task.meta.get("calendar"),
            participation_cap=float(task.meta.get("participation_cap") or 0.10))
        violations = got["violations"]
        if not cfg["validate"]:
            # Measurement only: this arm does not gate on violations, and the
            # trace step says so.  ``valid`` stays None.
            trace.append({"iter": iters, "step": "measure_only",
                          "violations": violations})
            break
        trace.append({"iter": iters, "step": "validation",
                      "ok": got["ok"], "violations": violations})
        if got["ok"]:
            if fsm:
                fsm.fire("ok")
            break
        if fsm:
            fsm.fire("violation")
        if not cfg["feedback"] or iters >= max_iters:
            if fsm:
                fsm.fire("give_up")
            break
        repaired = feedback.repair(candidate, violations, task.stock_info)
        if fsm:
            fsm.fire("retry")
            fsm.fire("repaired")
        if repaired != candidate:
            forced = repaired
            trace.append({"iter": iters, "step": "feedback_repair",
                          "candidate": repaired})
        correction = "; ".join(
            f"{v.get('gate_id')}: {v.get('message')}"
            + (f" ({v.get('fix_hint')})" if v.get("fix_hint") else "")
            for v in violations)
    ok = bool(final) and (not cfg["validate"] or not violations)
    if fsm and ok:
        if not fsm.accept_requires_validation():
            raise AssertionError("FSM accepted without validation")
    # ``valid`` is the pre-registered "final pass" (zero violations) for every
    # arm; ``ok`` is whether this arm's own gate accepted the candidate.
    valid = not violations
    return RunRecord(
        task_id=task.task_id, arm=arm, ok=ok, valid=valid, final=final,
        iterations=iters, violations=violations, trace=trace,
        calls=calls, tokens=tokens,
        latency_ms=int((time.monotonic() - start) * 1000),
        fsm_state=fsm.state if fsm else None)
