# -*- coding: utf-8 -*-
"""Paper fill simulation over next-day A-share bars (no production writes)."""
from __future__ import annotations

import sqlite3
from typing import Iterable

from src.simulation.fee_calculator import calculate_roundtrip_cost


def _bars(conn, symbol: str, day: str):
    return conn.execute(
        "SELECT date, open, close, volume FROM stock_daily_qfq"
        " WHERE code=? AND date>? ORDER BY date LIMIT 2", (symbol, day)).fetchall()


def simulate(market_db: str, records: Iterable[dict]) -> dict:
    conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
    fills = []
    try:
        for rec in records:
            final = rec.get("final") or {}
            symbol = str(final.get("symbol") or "")
            day = str(rec.get("task_id", "")).split(":")[0]
            qty = int(final.get("quantity") or 0)
            bars = _bars(conn, symbol, day) if symbol and day else []
            if len(bars) < 2 or qty <= 0:
                fills.append({"task_id": rec.get("task_id"), "status": "rejected",
                              "reason": "no_next_bars"})
                continue
            entry_day, entry_px = bars[0][0], float(bars[0][1] or 0)
            exit_day, exit_px = bars[1][0], float(bars[1][2] or 0)
            if entry_px <= 0 or exit_px <= 0:
                fills.append({"task_id": rec.get("task_id"), "status": "rejected",
                              "reason": "bad_price"})
                continue
            fees = calculate_roundtrip_cost(entry_px, exit_px, qty, symbol)
            gross = (exit_px - entry_px) * qty
            fills.append({
                "task_id": rec.get("task_id"), "status": "filled",
                "symbol": symbol, "quantity": qty,
                "entry_day": entry_day, "entry": entry_px,
                "exit_day": exit_day, "exit": exit_px,
                "gross_pnl": round(gross, 2),
                "fees": round(float(fees.get("total_fees") or 0), 2),
                "net_pnl": round(gross - float(fees.get("total_fees") or 0), 2),
                "t1_ok": exit_day > entry_day,
            })
    finally:
        conn.close()
    filled = [f for f in fills if f["status"] == "filled"]
    n = len(fills)
    return {
        "tasks": n,
        "filled": len(filled),
        "rejected": n - len(filled),
        "fill_rate": (len(filled) / n) if n else 0.0,
        "t1_violations": sum(1 for f in filled if not f.get("t1_ok")),
        "net_pnl_sum": round(sum(float(f.get("net_pnl") or 0) for f in filled), 2),
        "fees_sum": round(sum(float(f.get("fees") or 0) for f in filled), 2),
        "records": fills,
    }
