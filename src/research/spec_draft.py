# -*- coding: utf-8 -*-
"""Declarative strategy **draft** builder (stdlib only).

The output follows the shape of ``src.research.spec`` (spec v2) so a human can
review or download it, but this module is **not** that validator: it only does
range checks. Callers must keep calling the result a draft — not validated,
not backtested, not an alpha claim.

No file writes, no imports of pandas, no execution of user code.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

MAX_TERMS = 8
MAX_WEIGHT = 3.0
WEIGHTINGS = ("equal", "score", "vol_inv", "risk_parity")
BENCHMARKS = ("000300", "equal_weight_all")
UNIVERSES = ("all", "main")
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def default_weight(direction: Any) -> float:
    """Factor direction → sign; unknown directions default to long."""
    value = str(direction or "").lower()
    return -1.0 if value == "low" else 1.0


def build_draft(terms: Iterable[dict], *, universe: str = "main",
                start: str = "2023-03-01", end: str = "2024-06-28",
                benchmark: str = "000300", top_k: int = 20,
                rebalance_days: int = 5, weighting: str = "score",
                max_weight: float = 0.1, industry_cap: float = 0.3,
                cov_window: int = 60) -> dict:
    """Assemble a spec-v2-shaped draft from factor terms."""
    out_terms = []
    for item in terms:
        name = str(item.get("name") or item.get("factor") or "").strip()
        weight = item.get("weight")
        if weight is None:
            weight = default_weight(item.get("direction"))
        out_terms.append({
            "factor": name,
            "params": {},
            "transform": "z",
            "weight": weight,
        })
    return {
        "spec_version": 2,
        "universe": universe,
        "start": start,
        "end": end,
        "score": {
            "terms": out_terms,
            "winsor": [0.01, 0.99],
            "nan_policy": "drop",
        },
        "portfolio": {
            "top_k": top_k,
            "weighting": weighting,
            "rebalance_days": rebalance_days,
            "max_weight": max_weight,
            "industry_cap": industry_cap,
            "cov_window": cov_window,
        },
        "regime": None,
        "risk": {
            "stop_loss_pct": None,
            "trailing_pct": None,
            "time_stop_days": None,
            "cash_floor": 0.0,
        },
        "execution": {
            "signal_lag_days": 1,
            "fill": "next_open",
            "lot": 100,
            "max_participation": 0.05,
        },
        "benchmark": benchmark,
    }


def _is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def check_draft(spec: dict, *, allowed_factors: Iterable[str]) -> list[str]:
    """Range checks only. Empty list means "no objection", not "validated"."""
    errors: list[str] = []
    if not isinstance(spec, dict):
        return ["spec_not_object"]
    score = spec.get("score") or {}
    terms = score.get("terms") or []
    if not isinstance(terms, list) or not 1 <= len(terms) <= MAX_TERMS:
        errors.append(f"terms_count:{len(terms) if isinstance(terms, list) else 0}")
        terms = terms if isinstance(terms, list) else []
    allowed = set(allowed_factors)
    total = 0.0
    for item in terms:
        name = str(item.get("factor") or "")
        if name not in allowed:
            errors.append(f"unknown_factor:{name}")
        weight = item.get("weight")
        if not _is_num(weight) or weight == 0 or abs(float(weight)) > MAX_WEIGHT:
            errors.append(f"weight_range:{name}")
        else:
            total += abs(float(weight))
        if item.get("transform") not in ("z", "rank"):
            errors.append(f"transform:{name}")
    if not total:
        errors.append("weights_sum_zero")
    portfolio = spec.get("portfolio") or {}
    top_k = portfolio.get("top_k")
    if not _is_int(top_k) or not 1 <= top_k <= 200:
        errors.append("top_k")
    rebalance = portfolio.get("rebalance_days")
    if not _is_int(rebalance) or not 1 <= rebalance <= 60:
        errors.append("rebalance_days")
    if portfolio.get("weighting") not in WEIGHTINGS:
        errors.append("weighting")
    max_weight = portfolio.get("max_weight")
    if not _is_num(max_weight) or not 0.01 <= float(max_weight) <= 1.0:
        errors.append("max_weight")
    cap = portfolio.get("industry_cap")
    if not _is_num(cap) or not 0.1 <= float(cap) <= 1.0:
        errors.append("industry_cap")
    if spec.get("benchmark") not in BENCHMARKS:
        errors.append("benchmark")
    universe = str(spec.get("universe") or "")
    if universe not in UNIVERSES and not universe.startswith("index:"):
        errors.append("universe")
    for key in ("start", "end"):
        value = str(spec.get(key) or "")
        if not _ISO.match(value):
            errors.append(f"date:{key}")
    if _ISO.match(str(spec.get("start") or "")) and _ISO.match(
            str(spec.get("end") or "")) and str(spec["start"]) > str(spec["end"]):
        errors.append("date:start_after_end")
    return errors
