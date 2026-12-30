# -*- coding: utf-8 -*-
"""账户归因 / tearsheet（只读）。

口径是 **已实现 + 未实现 PnL 按行业/标的分解**，不是 Brinson：本库没有历史
行业基准权重，硬造一份会把「配置 vs 选股」变成不可核的叙事。报告显式写
``method`` 与 ``limitations``。

数据：
- 已实现 PnL 来自 ``sim_trades.realized_pnl``；
- 未实现 PnL = 当前持仓 ``market_value - avg_cost*qty``；
- 总收益来自 ``sim_daily_snapshots`` 的 NAV（缺失则用初始资金/当前 NAV）；
- 基准 = 000300 在同一快照区间的收盘收益；
- 成本拖累 = 成交费用合计。
"""
from __future__ import annotations

import sqlite3
import statistics
from typing import Any

__all__ = ["build_attribution"]


def _ro(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _close_map(conn: sqlite3.Connection, day: str) -> dict[str, float]:
    try:
        rows = conn.execute(
            "SELECT code, close FROM stock_daily WHERE date=? AND close>0",
            (day,)).fetchall()
    except sqlite3.Error:
        return {}
    return {str(r["code"]): float(r["close"]) for r in rows}


def _bench_return(conn: sqlite3.Connection, start: str, end: str) -> float | None:
    try:
        r0 = conn.execute(
            "SELECT close FROM index_daily WHERE code='000300' AND date>=?"
            " AND close>0 ORDER BY date LIMIT 1", (start,)).fetchone()
        r1 = conn.execute(
            "SELECT close FROM index_daily WHERE code='000300' AND date<=?"
            " AND close>0 ORDER BY date DESC LIMIT 1", (end,)).fetchone()
    except sqlite3.Error:
        return None
    if not r0 or not r1 or float(r0["close"]) <= 0:
        return None
    return float(r1["close"]) / float(r0["close"]) - 1.0


def build_attribution(market_conn: sqlite3.Connection, account: str,
                      start: str | None = None,
                      end: str | None = None) -> dict:
    """返回该账户的 tearsheet；未知账户/无数据 ⇒ 明确 reason，不伪造 0。"""
    try:
        pf = market_conn.execute(
            "SELECT id, initial_capital FROM sim_portfolios WHERE name=?",
            (account,)).fetchone()
    except sqlite3.Error:
        pf = market_conn.execute(
            "SELECT id, NULL AS initial_capital FROM sim_portfolios WHERE name=?",
            (account,)).fetchone()
    if pf is None:
        return {"ok": False, "reason": "unknown_account", "account": account}
    pid = int(pf["id"])
    initial = float(pf["initial_capital"] or 0.0)

    where, params = ["portfolio_id=?"], [pid]
    if start:
        where.append("date(substr(executed_at,1,10))>=?")
        params.append(start)
    if end:
        where.append("date(substr(executed_at,1,10))<=?")
        params.append(end)
    trades = market_conn.execute(
        "SELECT symbol, direction, quantity, price, amount, commission,"
        " stamp_tax, transfer_fee, executed_at"
        f" FROM sim_trades WHERE {' AND '.join(where)} ORDER BY executed_at",
        params).fetchall()

    snap_where, snap_params = ["portfolio_id=?"], [pid]
    if start:
        snap_where.append("date>=?")
        snap_params.append(start)
    if end:
        snap_where.append("date<=?")
        snap_params.append(end)
    snap_cols = {r[1] for r in market_conn.execute(
        "PRAGMA table_info(sim_daily_snapshots)").fetchall()}
    daily_expr = "daily_return" if "daily_return" in snap_cols else "NULL AS daily_return"
    snaps = market_conn.execute(
        f"SELECT date, total_value, {daily_expr} FROM sim_daily_snapshots"
        f" WHERE {' AND '.join(snap_where)} ORDER BY date", snap_params).fetchall()
    if not snaps:
        return {"ok": False, "reason": "no_snapshot", "account": account,
                "method": "realized_unrealized_by_industry"}

    first_day, last_day = str(snaps[0]["date"]), str(snaps[-1]["date"])
    nav0 = float(snaps[0]["total_value"] or 0.0)
    nav1 = float(snaps[-1]["total_value"] or 0.0)
    total_return = (nav1 / nav0 - 1.0) if nav0 > 0 else None
    bench = _bench_return(market_conn, first_day, last_day)
    excess = (total_return - bench) if (total_return is not None
                                       and bench is not None) else None

    try:
        industries = {str(r["code"]): str(r["industry_sw_l1"] or "unknown")
                      for r in market_conn.execute(
                          "SELECT code, industry_sw_l1 FROM stocks")}
    except sqlite3.Error:
        industries = {}
    close = _close_map(market_conn, last_day)
    by_symbol: dict[str, dict] = {}
    realized_total = 0.0
    fees_total = 0.0
    book: dict[str, dict] = {}  # 重建 avg cost：sim_trades 没有 realized_pnl 列
    for t in trades:
        sym = str(t["symbol"])
        qty = float(t["quantity"] or 0.0)
        amount = float(t["amount"] or 0.0)
        fee = sum(float(t[k] or 0.0) for k in
                  ("commission", "stamp_tax", "transfer_fee"))
        rec = by_symbol.setdefault(sym, {"symbol": sym, "realized": 0.0,
                                         "unrealized": 0.0,
                                         "industry": industries.get(sym, "unknown"),
                                         "fees": 0.0})
        rec["fees"] += fee
        fees_total += fee
        pos = book.setdefault(sym, {"qty": 0.0, "avg": 0.0})
        if str(t["direction"]).upper() == "BUY":
            new_qty = pos["qty"] + qty
            if new_qty > 0:
                pos["avg"] = (pos["qty"] * pos["avg"] + amount + fee) / new_qty
            pos["qty"] = new_qty
        elif pos["qty"] > 0:
            sold = min(qty, pos["qty"])
            realized = amount - fee - pos["avg"] * sold
            rec["realized"] += realized
            realized_total += realized
            pos["qty"] -= sold
            if pos["qty"] <= 1e-9:
                pos["qty"] = 0.0
                pos["avg"] = 0.0

    positions = market_conn.execute(
        "SELECT symbol, total_qty, avg_cost, market_value FROM sim_positions"
        " WHERE portfolio_id=? AND total_qty>0", (pid,)).fetchall()
    unrealized_total = 0.0
    for p in positions:
        sym = str(p["symbol"])
        qty = float(p["total_qty"] or 0.0)
        px = close.get(sym)
        mv = float(p["market_value"] or 0.0)
        if px is not None and px > 0:
            mv = qty * px
        unreal = mv - float(p["avg_cost"] or 0.0) * qty
        rec = by_symbol.setdefault(sym, {"symbol": sym, "realized": 0.0,
                                         "unrealized": 0.0,
                                         "industry": industries.get(sym, "unknown"),
                                         "fees": 0.0})
        rec["unrealized"] += unreal
        unrealized_total += unreal

    for rec in by_symbol.values():
        rec["total"] = rec["realized"] + rec["unrealized"]
    contributors = sorted(by_symbol.values(), key=lambda r: -r["total"])
    by_industry: dict[str, float] = {}
    for rec in by_symbol.values():
        by_industry[rec["industry"]] = by_industry.get(rec["industry"], 0.0) + rec["total"]
    total_pnl = (nav1 - initial) if initial > 0 else (nav1 - nav0)
    attributed = realized_total + unrealized_total
    daily_returns = [float(r["daily_return"]) for r in snaps
                     if r["daily_return"] is not None]
    flags: list[str] = []
    if not trades:
        flags.append("no_trades")
    if not positions:
        flags.append("no_positions")
    if len(daily_returns) < 20:
        flags.append("insufficient_history")
    return {
        "ok": True, "account": account, "method": "realized_unrealized_by_industry",
        "limitations": ["no historical industry benchmark weights => no Brinson",
                        "industry is the current stocks.industry_sw_l1 snapshot"],
        "period": [first_day, last_day], "n_snapshots": len(snaps),
        "initial_capital": initial, "start_nav": nav0, "end_nav": nav1,
        "total_return": total_return, "benchmark_return": bench,
        "excess_return": excess,
        "total_pnl": total_pnl, "realized_pnl": realized_total,
        "unrealized_pnl": unrealized_total,
        "attributed_pnl": attributed,
        "residual_pnl": (total_pnl - attributed) if total_pnl is not None else None,
        "fees_total": fees_total,
        "daily_return_mean": (statistics.mean(daily_returns)
                              if daily_returns else None),
        "contributors": contributors[:10],
        "detractors": sorted(by_symbol.values(), key=lambda r: r["total"])[:10],
        "by_industry": by_industry,
        "flags": flags,
    }
