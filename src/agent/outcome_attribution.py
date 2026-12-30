"""Turn a filled trade into an ``OutcomeAttributed`` event.

The event is the bridge from action to learning: it records entry/exit, P&L and
return, and is referenced by every lesson generated from this decision.
"""
from __future__ import annotations

import sqlite3

from src.agent.decision_ledger import append_event


def attribute_outcome(
    conn: sqlite3.Connection, *, decision_id: str, symbol: str, side: str,
    quantity: float, entry_price: float, exit_price: float, exit_date: str,
    fees: float = 0.0, evidence: dict | None = None,
) -> dict:
    if side not in ("BUY", "SELL"):
        raise ValueError(f"invalid side: {side!r}")
    if quantity <= 0 or entry_price <= 0 or exit_price <= 0:
        raise ValueError("quantity/entry_price/exit_price must be > 0")

    qty = float(quantity)
    if side == "BUY":
        gross = (float(exit_price) - float(entry_price)) * qty
    else:
        gross = (float(entry_price) - float(exit_price)) * qty
    pnl = gross - float(fees)
    notional = float(entry_price) * qty
    ret = pnl / notional if notional else 0.0

    payload = {
        "decision_id": decision_id,
        "symbol": symbol,
        "side": side,
        "quantity": qty,
        "entry_price": float(entry_price),
        "exit_price": float(exit_price),
        "exit_date": str(exit_date),
        "fees": float(fees),
        "pnl": pnl,
        "return_pct": ret,
        "evidence": evidence or {},
    }
    append_event(conn, "OutcomeAttributed", payload,
                 decision_id=decision_id, actor="outcome_attribution")
    return payload


def lookup_close_price(
    market_conn: sqlite3.Connection, symbol: str, date_str: str,
) -> float | None:
    row = market_conn.execute(
        "SELECT close FROM stock_daily WHERE code=? AND date=? AND close>0",
        (symbol, date_str),
    ).fetchone()
    return float(row[0]) if row else None
