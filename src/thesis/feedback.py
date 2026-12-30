# -*- coding: utf-8 -*-
"""Deterministic feedback agent: turn a violation into a corrected candidate."""
from __future__ import annotations

from src.simulation import constraints


def repair(candidate: dict, violations: list[dict], stock_info: dict) -> dict:
    out = dict(candidate or {})
    symbol = str(out.get("symbol") or "")
    gates = {str(v.get("gate_id")) for v in violations}
    if "board_lot" in gates:
        min_qty, inc = constraints.get_board_lot_rule(symbol)
        qty = int(out.get("quantity") or 0)
        if inc == 1:
            out["quantity"] = max(min_qty, qty)
        else:
            qty = max(min_qty, qty)
            out["quantity"] = int(round(qty / inc) * inc)
    if "tick_size" in gates:
        try:
            out["price"] = round(float(out.get("price") or 0), 2)
        except (TypeError, ValueError):
            pass
    if "price_limit" in gates:
        pre = float(stock_info.get("pre_close") or out.get("price") or 0)
        # Leave the exact exchange band to constraints; clamp to +-9.9%.
        price = float(out.get("price") or pre)
        out["price"] = round(min(max(price, pre * 0.901), pre * 1.099), 2)
    return out
