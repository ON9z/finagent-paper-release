# -*- coding: utf-8 -*-
"""Thesis arms: one table, no hidden code paths.

``stages`` is the structural difference the ablation claims:

- ``staged``: a separate information-extraction LLM call, then a candidate
  generation call (the hierarchy the thesis calls "multi-agent");
- ``single``: one call, the model is asked to propose and self-check;
- ``flat``: one call with the four roles presented as peers (no chair, no
  staged extraction);
- ``direct``: one call, no role framing and no validation;
- ``none``: no LLM (quant reference).

Every arm is measured by the same deterministic validator, so ``validate``
means "the validator gates acceptance", never "the validator ran".
"""
from __future__ import annotations

ARMS = {
    "quant_only": {"llm": False, "validate": True, "feedback": False,
                   "stages": "none"},
    "multi_agent": {"llm": True, "validate": True, "feedback": True,
                    "stages": "staged"},
    "single_agent": {"llm": True, "validate": True, "feedback": False,
                     "stages": "single"},
    "unconstrained": {"llm": True, "validate": False, "feedback": False,
                      "stages": "direct"},
    "no_constraint": {"llm": True, "validate": False, "feedback": False,
                      "stages": "staged"},
    "no_feedback": {"llm": True, "validate": True, "feedback": False,
                    "stages": "staged"},
    "flat": {"llm": True, "validate": True, "feedback": False,
             "stages": "flat"},
}
MAX_ITERS = 3


def get(name: str) -> dict:
    if name not in ARMS:
        raise KeyError(name)
    return {**ARMS[name], "name": name}
