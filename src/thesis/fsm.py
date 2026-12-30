# -*- coding: utf-8 -*-
"""Deterministic FSM for the thesis orchestration loop.

The FSM is intentionally small: it encodes the safety invariants that the
orchestrator must not bypass.  It does not call an LLM or touch a DB.
"""
from __future__ import annotations

from dataclasses import dataclass, field

STATES = ("IDLE", "EXTRACT", "GENERATE", "VALIDATE", "FEEDBACK",
          "REPAIR", "ACCEPT", "REJECT", "HALT")

TRANSITIONS = {
    "IDLE": {"start": "EXTRACT"},
    "EXTRACT": {"extracted": "GENERATE", "halt": "HALT"},
    "GENERATE": {"generated": "VALIDATE", "halt": "HALT"},
    "VALIDATE": {"ok": "ACCEPT", "violation": "FEEDBACK",
                 "halt": "HALT"},
    "FEEDBACK": {"retry": "REPAIR", "give_up": "REJECT"},
    "REPAIR": {"repaired": "VALIDATE", "halt": "HALT"},
    "ACCEPT": {}, "REJECT": {}, "HALT": {},
}


@dataclass
class ThesisFSM:
    state: str = "IDLE"
    history: list[tuple[str, str, str]] = field(default_factory=list)

    def fire(self, event: str) -> str:
        nxt = TRANSITIONS.get(self.state, {}).get(event)
        if nxt is None:
            raise ValueError(f"illegal transition {self.state} --{event}-->")
        self.history.append((self.state, event, nxt))
        self.state = nxt
        return nxt

    def accept_requires_validation(self) -> bool:
        """Safety invariant: no ACCEPT without a prior VALIDATE(ok)."""
        if self.state != "ACCEPT":
            return True
        return any(prev == "VALIDATE" and event == "ok"
                   for prev, event, _ in self.history)
