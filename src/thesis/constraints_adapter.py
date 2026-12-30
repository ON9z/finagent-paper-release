# -*- coding: utf-8 -*-
"""One normalized validation result for the thesis harness.

Reuses ``src.simulation.constraints.validate_order``; never reimplements
T+1, price limits, ST, board lots, or sell lots.  New pure gates are added
only for session / tick / suspension / participation.
"""
from __future__ import annotations

from typing import Any

from src.simulation import constraints
from src.thesis import hard_gates


def _norm(item: dict, source: str) -> dict:
    gate = str(item.get("gate_id") or item.get("code") or "unknown")
    return {"gate_id": gate, "code": gate,
            "severity": str(item.get("severity") or "hard"),
            "message": str(item.get("message") or ""),
            "fix_hint": str(item.get("fix_hint") or ""),
            "source": source}


def validate(candidate: dict, position: Any, stock_info: dict, *,
             ts: Any = None, day_volume: float | None = None,
             calendar: Any = None, participation_cap: float = 0.10) -> dict:
    """Return ``{ok, violations, adjusted_qty, st_source}``.

    ``candidate`` keys: symbol, direction, price, quantity, market(optional).
    ``stock_info`` keys: pre_close, is_st, exclude_st, board_lot.
    """
    info = dict(stock_info or {})
    if "is_st" not in info and "is_st_pit" in info:
        info["is_st"] = info["is_st_pit"]
    result = constraints.validate_order(candidate, position, info)
    violations = []
    if not result.get("valid"):
        reason = str(result.get("reason") or "constraint_error")
        details = result.get("check_details") or {}
        detail_violations = []
        for key, value in details.items():
            if (isinstance(value, dict)
                    and (value.get("ok") is False
                         or value.get("valid") is False)):
                detail_violations.append(_norm(
                    {"gate_id": str(key),
                     "message": str(value.get("reason") or key)},
                    "constraints"))
        # Only fall back to the opaque legacy reason when no specific gate
        # fired; otherwise a board-lot failure would be counted twice.
        violations.extend(detail_violations or [
            _norm({"gate_id": "legacy_validate", "message": reason},
                  "constraints")])
    if info.get("suspended"):
        # Today's full-day volume is zero; this is monotone (a stock cannot
        # have volume at 10:00 if the whole day has none), so it is PIT-safe.
        violations.append(_norm(
            {"gate_id": "suspended", "message": "当日无成交（停牌）",
             "fix_hint": "停牌股票不可下单"}, "hard_gates"))
    if ts is not None:
        violations += [_norm(v, "hard_gates")
                       for v in hard_gates.check_session(ts, calendar=calendar)]
    price = candidate.get("price")
    if price is not None:
        violations += [_norm(v, "hard_gates")
                       for v in hard_gates.check_tick(
                           float(price), symbol=str(candidate.get("symbol") or ""))]
    if day_volume is not None:
        violations += [_norm(v, "hard_gates")
                       for v in hard_gates.check_suspension(day_volume)]
        qty = int(candidate.get("quantity") or 0)
        violations += [_norm(v, "hard_gates")
                       for v in hard_gates.check_participation(
                           qty, day_volume, cap=participation_cap)]
    # Concrete board-lot fix hint (STAR 688: min 200, then +1).
    symbol = str(candidate.get("symbol") or "")
    try:
        min_qty, inc = constraints.get_board_lot_rule(symbol)
    except Exception:
        min_qty, inc = 100, 100
    for item in violations:
        if item.get("gate_id") == "board_lot":
            item["fix_hint"] = (f"最小 {min_qty} 股，递增 {inc} 股"
                                if inc == 1 else f"100 股整数倍（最小 {min_qty}）")
    # Dedupe by gate_id; merge sources.
    merged: dict[str, dict] = {}
    for item in violations:
        key = item["gate_id"]
        if key not in merged:
            merged[key] = item
        else:
            src = set(str(merged[key].get("source", "")).split("+"))
            src.add(str(item.get("source", "")))
            merged[key]["source"] = "+".join(sorted(s for s in src if s))
    out = list(merged.values())
    return {"ok": not out,
            "violations": out,
            "adjusted_qty": int(result.get("adjusted_qty") or 0),
            "st_source": info.get("st_source") or "stock_info"}
