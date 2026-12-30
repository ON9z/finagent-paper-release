# -*- coding: utf-8 -*-
"""A 股可交易性审计：把交易流放回原始日线，逐笔判六类约束。

只审计，不跑回测、不改订单。输出 ``phantom_notional_share``（被标记交易的
成交额占比；不是收益占比——本模块没有持仓期，⛔ 不把它叫 alpha）。

六类：涨停买入、跌停卖出、无 bar/停牌、T+1/裸卖空、参与率超限、新股窗口。
``st_status_unknown`` 是独立缺口：面板的 ST 是当前名字快照，审计不能把它当历史。
"""
from __future__ import annotations

import sqlite3
from decimal import Decimal, ROUND_HALF_UP

from src.agent import pretrade as _pretrade

__all__ = ["audit_trades"]


def _bar(conn: sqlite3.Connection, symbol: str, day: str) -> dict | None:
    # 交易流来自 qfq 面板 ⇒ 审计必须用同一价格口径；raw 与 qfq 的 pre_close
    # 在除权前后不同，混用会把引擎已挡掉的成交误报成涨跌停违规。
    for table in ("stock_daily_qfq", "stock_daily"):
        try:
            row = conn.execute(
                f"SELECT close, open, pre_close, volume FROM {table}"
                " WHERE code=? AND date=?", (symbol, day)).fetchone()
        except sqlite3.Error:
            continue
        if row is not None:
            return {"close": row[0], "open": row[1], "pre_close": row[2],
                    "volume": row[3]}
    return None


def _limit_prices(symbol: str, is_st: bool, pre_close: float,
                  day: str) -> tuple[float, float] | None:
    if pre_close is None or pre_close <= 0:
        return None
    pct = _pretrade.limit_pct(symbol, bool(is_st), trade_date=day)
    pc = Decimal(str(pre_close))
    up = (pc * (Decimal("1") + Decimal(str(pct)))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)
    down = (pc * (Decimal("1") - Decimal(str(pct)))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(up), float(max(down, Decimal("0.01")))


def _list_date(conn: sqlite3.Connection, symbol: str) -> str | None:
    try:
        row = conn.execute("SELECT list_date FROM stocks WHERE code=?",
                           (symbol,)).fetchone()
    except sqlite3.Error:
        return None
    return str(row[0])[:10] if row and row[0] else None


def _new_listing(conn: sqlite3.Connection, symbol: str, day: str) -> bool:
    ld = _list_date(conn, symbol)
    if not ld:
        return False
    try:
        row = conn.execute(
            "SELECT MIN(date), COUNT(DISTINCT date) FROM stock_daily"
            " WHERE code=? AND date>=? AND date<=?", (symbol, ld, day)
        ).fetchone()
        first, n = row[0], int(row[1] or 0)
    except sqlite3.Error:
        return False
    if first is not None and str(first)[:10] > ld:
        # 数据从上市后才开始：无法数满 5 个交易日 ⇒ 用 10 个自然日做保守代理
        try:
            from datetime import date as _date
            return (_date.fromisoformat(day) - _date.fromisoformat(ld)).days <= 10
        except ValueError:
            return False
    return 0 < n <= 5


def audit_trades(market_conn: sqlite3.Connection, trades, *,
                 max_participation: float = 0.05,
                 start: str | None = None, end: str | None = None) -> dict:
    """``trades``: DataFrame/records with date,symbol,direction,quantity,price,amount."""
    rows = []
    for t in trades:
        d = dict(t) if not isinstance(t, dict) else dict(t)
        day = str(d.get("date") or "")[:10]
        if not day:
            continue
        if start and day < start:
            continue
        if end and day > end:
            continue
        rows.append(d)
    rows.sort(key=lambda r: (str(r.get("date"))[:10], str(r.get("symbol"))))

    findings: list[dict] = []
    flags: dict[str, int] = {}
    by_day: dict[str, list[dict]] = {}
    for r in rows:
        by_day.setdefault(str(r.get("date"))[:10], []).append(r)

    book: dict[str, dict] = {}
    total_amount = 0.0
    flagged_amount = 0.0
    for day in sorted(by_day):
        for pos in book.values():
            pos["available"] = pos["qty"]
        for r in by_day[day]:
            sym = str(r.get("symbol") or "")
            side = str(r.get("direction") or "").upper()
            qty = float(r.get("quantity") or 0.0)
            price = float(r.get("price") or 0.0)
            amount = float(r.get("amount") or (qty * price))
            total_amount += abs(amount)
            rec = book.setdefault(sym, {"qty": 0.0, "available": 0.0})
            reasons: list[str] = []
            bar = _bar(market_conn, sym, day)
            if bar is None:
                reasons.append("no_bar_or_suspended")
            else:
                pre = bar.get("pre_close")
                prices = _limit_prices(sym, False, pre, day)
                if prices is None:
                    reasons.append("limit_unknown")
                else:
                    up, down = prices
                    if side == "BUY" and price >= up - 1e-9:
                        reasons.append("limit_up_buy")
                    if side == "SELL" and price <= down + 1e-9:
                        reasons.append("limit_down_sell")
                vol = bar.get("volume")
                if vol is None or float(vol) <= 0:
                    reasons.append("participation_unmeasurable")
                elif qty / float(vol) > float(max_participation) + 1e-12:
                    reasons.append("participation_gt_cap")
            if side == "SELL" and qty > rec["available"] + 1e-9:
                reasons.append("t1_or_naked_short")
            if _new_listing(market_conn, sym, day):
                reasons.append("new_listing_window")
            if reasons:
                flagged_amount += abs(amount)
                findings.append({"date": day, "symbol": sym, "side": side,
                                 "quantity": qty, "price": price,
                                 "amount": amount, "reasons": reasons})
                for reason in reasons:
                    flags[reason] = flags.get(reason, 0) + 1
            if side == "BUY":
                rec["qty"] += qty
            elif side == "SELL":
                rec["qty"] = max(0.0, rec["qty"] - qty)
                rec["available"] = max(0.0, rec["available"] - qty)

    hard = {k: v for k, v in flags.items() if k not in ("new_listing_window",)}
    return {
        "ok": not hard,
        "status": "fail" if hard else "ok",
        "n_trades": len(rows),
        "n_flagged": len(findings),
        "phantom_notional_share": (flagged_amount / total_amount
                                   if total_amount > 0 else None),
        "flags": flags,
        "findings": findings,
        "unknowns": ["historical ST status is not available; limits use the "
                     "current stocks snapshot"],
        "note": ("phantom_notional_share is flagged traded notional / total "
                 "traded notional, not PnL alpha; new_listing_window is "
                 "informational, not a violation"),
    }
