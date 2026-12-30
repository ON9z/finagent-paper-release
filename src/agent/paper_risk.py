# -*- coding: utf-8 -*-
"""Account-level paper risk report (read-only).

Concentration (HHI/top-5/max single/industry), gross exposure, and historical
tail risk from `sim_daily_snapshots`. It reuses `sizer.account_metrics` as the
single NAV source; positions with an unvaluable holding make the whole report
`no_nav` (fail closed), never a NAV that silently omits them.

Historical VaR/CVaR use daily returns with a **1-trading-day period only**;
snapshots separated by a gap (e.g. 12-04 -> 12-07) are excluded and counted,
so a multi-day return is not labelled daily.
"""
from __future__ import annotations

import sqlite3
import statistics

from src.agent import sizer

__all__ = ["build_risk"]

MIN_RETURNS = 20


def _quantile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
    return ordered[idx]


def _trading_days(conn: sqlite3.Connection, start: str, end: str) -> int:
    return int(conn.execute(
        "SELECT COUNT(DISTINCT date) FROM stock_daily WHERE date>? AND date<=?",
        (start, end)).fetchone()[0])


def _industry_map(conn: sqlite3.Connection) -> dict[str, str]:
    try:
        return {str(r[0]): (str(r[1]).strip() if r[1] else "unknown")
                for r in conn.execute(
                    "SELECT code, industry_sw_l1 FROM stocks")}
    except sqlite3.Error:
        return {}


def build_risk(market_conn: sqlite3.Connection, account: str,
               trade_date: str, lookback: int = 100) -> dict:
    metrics = sizer.account_metrics(None, market_conn, account)
    if metrics is None:
        return {"ok": False, "account": account, "reason": "no_nav",
                "as_of": trade_date}
    nav = float(metrics["nav"])
    cash = float(metrics["cash"])
    positions = [p for p in metrics.get("positions", [])
                 if int(p.get("qty") or 0) > 0]
    weights = []
    for p in positions:
        mv = p.get("market_value")
        weights.append((str(p["symbol"]), float(mv) / nav
                        if nav > 0 and mv is not None else None))
    known = [(s, w) for s, w in weights if w is not None]
    invested = sum(w for _, w in known)
    hhi_nav = sum(w * w for _, w in known) if known else 0.0
    hhi_inv = (sum((w / invested) ** 2 for _, w in known)
               if invested > 0 else 0.0)
    ordered = sorted(known, key=lambda item: -item[1])
    top5 = sum(w for _, w in ordered[:5])
    max_single = ordered[0][1] if ordered else 0.0
    industries = _industry_map(market_conn)
    by_industry: dict[str, float] = {}
    for symbol, w in known:
        name = industries.get(symbol, "unknown")
        by_industry[name] = by_industry.get(name, 0.0) + w
    industry_top = sorted(by_industry.items(), key=lambda kv: -kv[1])[:3]

    try:
        cols = {r[1] for r in market_conn.execute(
            "PRAGMA table_info(sim_daily_snapshots)")}
    except sqlite3.Error:
        cols = set()
    ret_col = "daily_return" if "daily_return" in cols else "NULL"
    rows = market_conn.execute(
        f"SELECT date, total_value, {ret_col} FROM sim_daily_snapshots"
        " WHERE portfolio_id=? AND date<=? ORDER BY date DESC LIMIT ?",
        (int(metrics["portfolio_id"]), trade_date, int(lookback))).fetchall()
    snaps = [{"date": str(r[0]), "total": float(r[1] or 0),
              "ret": r[2]} for r in rows]
    snaps_asc = list(reversed(snaps))
    returns = []
    gaps = 0
    for prev, cur in zip(snaps_asc, snaps_asc[1:]):
        gap = _trading_days(market_conn, prev["date"], cur["date"])
        if gap == 1 and cur["ret"] is not None:
            returns.append(float(cur["ret"]))
        elif gap > 1:
            gaps += 1
    var95 = cvar95 = None
    if len(returns) >= MIN_RETURNS:
        q = _quantile(returns, 0.05)
        if q is not None:
            var95 = max(0.0, -q)
            tail = [r for r in returns if r <= q]
            cvar95 = max(0.0, -statistics.mean(tail)) if tail else None
    max_dd = current_dd = None
    if len(snaps_asc) >= 2:
        peak = None
        worst = 0.0
        for row in snaps_asc:
            peak = row["total"] if peak is None else max(peak, row["total"])
            if peak and peak > 0:
                worst = min(worst, row["total"] / peak - 1.0)
        max_dd = worst
        last = snaps_asc[-1]["total"]
        if peak and peak > 0:
            current_dd = last / peak - 1.0
    flags = []
    if not positions:
        flags.append("no_positions")
    if not snaps:
        flags.append("no_snapshot")
    elif len(returns) < MIN_RETURNS:
        flags.append("insufficient_history")
    if gaps:
        flags.append(f"gap_returns_excluded:{gaps}")
    if any(w is None for _, w in weights):
        flags.append("unvalued_position")
    return {
        "ok": True, "account": account, "as_of": trade_date,
        "nav": round(nav, 2), "cash": round(cash, 2),
        "positions": len(positions),
        "gross_exposure": round(invested, 6),
        "cash_weight": round(cash / nav, 6) if nav > 0 else None,
        "hhi_nav": round(hhi_nav, 6), "hhi_invested": round(hhi_inv, 6),
        "top5_weight": round(top5, 6), "max_single": round(max_single, 6),
        "industry_top": [{"industry": name, "weight": round(w, 6)}
                         for name, w in industry_top],
        "n_snapshots": len(snaps),
        "latest_snapshot": snaps[0]["date"] if snaps else None,
        "n_returns": len(returns),
        "var95": round(var95, 6) if var95 is not None else None,
        "cvar95": round(cvar95, 6) if cvar95 is not None else None,
        "max_drawdown": round(max_dd, 6) if max_dd is not None else None,
        "current_drawdown": round(current_dd, 6) if current_dd is not None else None,
        "flags": flags,
    }
