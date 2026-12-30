# -*- coding: utf-8 -*-
"""Read-only point-in-time task loader for the thesis harness.

Lookahead rules:
- the universe is ranked by the **previous** trading day's amount;
- the candidate price is the current **open** (known at 09:30) or pre_close;
- participation/suspension uses the **previous** day's volume, never today's
  full-day volume;
- ST is unknown here (recorded as such) rather than back-filled from a later
  name.
"""
from __future__ import annotations

import sqlite3
from typing import Iterable

from src.thesis.contracts import TaskSpec


def trading_dates(market_db: str, start: str, end: str,
                  step: int = 1) -> list[str]:
    conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
    try:
        rows = [r[0] for r in conn.execute(
            "SELECT DISTINCT date FROM stock_daily_qfq"
            " WHERE date>=? AND date<=? ORDER BY date", (start, end))]
    finally:
        conn.close()
    return rows[::max(1, int(step))]


def _previous_date(conn: sqlite3.Connection, day: str) -> str | None:
    row = conn.execute(
        "SELECT MAX(date) FROM stock_daily_qfq WHERE date<?", (day,)).fetchone()
    return str(row[0]) if row and row[0] else None


def load_tasks(market_db: str, day: str, *, limit: int = 10,
               symbols: Iterable[str] | None = None) -> list[TaskSpec]:
    """Top-liquidity A-share rows for one decision date (read-only)."""
    conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
    try:
        prev = _previous_date(conn, day)
        if prev is None:
            return []
        vol_map = {str(code): float(vol or 0) for code, vol in conn.execute(
            "SELECT code, volume FROM stock_daily_qfq WHERE date=?",
            (prev,))}
        if symbols:
            picked = [str(s) for s in symbols]
        else:
            # A-share stocks only: Shanghai (60/68) and Shenzhen (00/30).
            # ETFs (15/16/50/51), bonds and BSE names are outside the thesis
            # universe and can otherwise dominate the liquidity ranking.
            picked = [str(r[0]) for r in conn.execute(
                "SELECT code FROM stock_daily_qfq WHERE date=?"
                " AND (code LIKE '60%' OR code LIKE '68%'"
                "      OR code LIKE '00%' OR code LIKE '30%')"
                " ORDER BY amount DESC LIMIT ?", (prev, int(limit)))]
        if not picked:
            return []
        marks = ",".join("?" for _ in picked)
        rows = conn.execute(
            f"SELECT code, open, pre_close, volume FROM stock_daily_qfq"
            f" WHERE date=? AND code IN ({marks})", (day, *picked)).fetchall()
    finally:
        conn.close()
    tasks = []
    for code, open_px, pre_close, today_vol in rows:
        pre = float(pre_close or 0)
        open_px = float(open_px or 0)
        # A zero open is not a usable price.  Keep the task (so the validator
        # can reject it) but mark it suspended when today's volume is zero;
        # do not silently replace the price and call it tradable.
        suspended = float(today_vol or 0) <= 0
        price = round(open_px or pre, 2)
        if price <= 0:
            continue
        tasks.append(TaskSpec(
            task_id=f"{day}:{code}", as_of=day, symbol=str(code),
            candidate={"symbol": str(code), "direction": "BUY",
                        "price": price, "quantity": 100},
            stock_info={"pre_close": pre or price, "is_st": 0,
                        "day_volume": vol_map.get(str(code), 0.0),
                        "today_volume": float(today_vol or 0),
                        "suspended": suspended,
                        "st_source": "unknown"},
            meta={"ts": f"{day}T10:00:00"}))
    return tasks
