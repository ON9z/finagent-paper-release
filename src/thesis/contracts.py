# -*- coding: utf-8 -*-
"""Typed thesis artifacts.  No DB, no LLM, no order placement."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class TaskSpec:
    task_id: str
    as_of: str
    symbol: str
    candidate: dict
    stock_info: dict
    position: Any = None
    facts: dict = field(default_factory=dict)
    meta: dict = field(default_factory=dict)


@dataclass
class Validation:
    ok: bool
    violations: list[dict]
    adjusted_qty: int = 0
    st_source: str = "stock_info"


@dataclass
class RunRecord:
    task_id: str
    arm: str
    ok: bool
    valid: bool | None
    final: dict | None
    iterations: int
    violations: list[dict]
    trace: list[dict]
    calls: int = 0
    tokens: int = 0
    latency_ms: int = 0
    fsm_state: str | None = None

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id, "arm": self.arm, "ok": self.ok,
            "valid": self.valid, "final": self.final, "iterations": self.iterations,
            "violations": self.violations, "trace": self.trace,
            "calls": self.calls, "tokens": self.tokens,
            "latency_ms": self.latency_ms, "fsm_state": self.fsm_state,
        }
