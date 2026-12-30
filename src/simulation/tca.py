# -*- coding: utf-8 -*-
"""Account-level transaction-cost audit (read-only).

The truth for fills is `sim_trades`, not `sim_orders`: `fill_price/filled_qty`
are NULL on most orders. The audit joins trades to orders, reconstructs the
decision date from `decision_id`, and compares the fill with the raw
(unadjusted) close on the decision date, the next open, and the same-day VWAP.

It is an **audit**, not an execution-quality claim: the basket fills at the
limit price it was given (`fill_equals_limit=True`, `slippage_modeled=False`),
so a 0 bps basket number is mechanical. Participation is reported with its
unit and an explicit unmeasurable state.
"""
from __future__ import annotations

import re
import sqlite3
import statistics

__all__ = ["build_tca"]

_ISO_PREFIX = re.compile(r"^(\d{4}-\d{2}-\d{2})[:T ]")
MAX_REF_STALE_DAYS = 5


def _trade_day(value: str | None) -> str | None:
    if not value:
        return None
    text = str(value)
    return text[:10] if len(text) >= 10 else None


def _decision_date(order: dict) -> tuple[str | None, bool]:
    did = str(order.get("decision_id") or "")
    match = _ISO_PREFIX.match(did)
    if match:
        return match.group(1), False
    return _trade_day(order.get("placed_at")), True


def _close_on(conn: sqlite3.Connection, symbol: str,
              day: str) -> tuple[str | None, float | None]:
    row = conn.execute(
        "SELECT date, close FROM stock_daily WHERE code=? AND date<=?"
        " AND close>0 ORDER BY date DESC LIMIT 1", (symbol, day)).fetchone()
    return (str(row[0]), float(row[1])) if row else (None, None)


def _trading_gap(conn: sqlite3.Connection, start: str, end: str) -> int:
    return int(conn.execute(
        "SELECT COUNT(DISTINCT date) FROM stock_daily WHERE date>? AND date<=?",
        (start, end)).fetchone()[0])


def _bar(conn: sqlite3.Connection, symbol: str, day: str) -> dict | None:
    row = conn.execute(
        "SELECT close, open, volume, amount FROM stock_daily"
        " WHERE code=? AND date=?", (symbol, day)).fetchone()
    if not row:
        return None
    return {"close": row[0], "open": row[1], "volume": row[2],
            "amount": row[3]}


def build_tca(market_conn: sqlite3.Connection, account: str,
              start: str | None = None, end: str | None = None) -> dict:
    """``{summary, trades:[...]}``; read-only."""
    pf = market_conn.execute(
        "SELECT id FROM sim_portfolios WHERE name=?", (account,)).fetchone()
    if pf is None:
        return {"ok": False, "reason": "unknown_account", "account": account}
    pid = int(pf[0])
    where = ["o.portfolio_id=?"]
    params: list = [pid]
    if start:
        where.append("date(o.placed_at)>=?")
        params.append(start)
    if end:
        where.append("date(o.placed_at)<=?")
        params.append(end)
    rows = market_conn.execute(
        "SELECT o.id, o.symbol, o.direction, o.quantity, o.limit_price,"
        " o.status, o.reason, o.placed_at, o.decision_id,"
        " t.id AS trade_id, t.quantity AS tq, t.price AS tp, t.amount AS ta,"
        " t.commission, t.stamp_tax, t.transfer_fee, t.executed_at"
        " FROM sim_orders o LEFT JOIN sim_trades t ON t.order_id=o.id"
        f" WHERE {' AND '.join(where)} ORDER BY o.id", params).fetchall()
    orders = [dict(r) for r in rows]
    statuses: dict[str, int] = {}
    for order in orders:
        statuses[order["status"]] = statuses.get(order["status"], 0) + 1
    filled = int(statuses.get("FILLED", 0))
    rejected = int(statuses.get("REJECTED", 0))
    trades: list[dict] = []
    flags: list[str] = []
    adverse: list[float] = []
    participation: list[float] = []
    n_no_ref = n_stale = n_unmeasurable = 0
    for order in orders:
        if order.get("trade_id") is None:
            if order["status"] == "FILLED":
                flags.append(f"filled_order_without_trade:{order['id']}")
            continue
        if order["status"] == "REJECTED":
            flags.append(f"trade_on_rejected_order:{order['id']}")
        symbol = str(order["symbol"])
        qty = float(order.get("tq") or 0)
        amount = float(order.get("ta") or 0)
        fill = float(order.get("tp") or 0)
        if qty <= 0 or fill <= 0:
            continue
        decision_day, inferred = _decision_date(order)
        if not decision_day:
            n_no_ref += 1
            flags.append(f"decision_date_missing:{order['id']}")
            continue
        ref_day, ref_close = _close_on(market_conn, symbol, decision_day)
        ref_stale = 0
        if ref_day:
            ref_stale = _trading_gap(market_conn, ref_day, decision_day)
        if not ref_close or ref_stale > MAX_REF_STALE_DAYS:
            n_stale += 1
            flags.append(f"reference_stale:{order['id']}:{ref_stale}")
            ref_close = None
        trade_day = _trade_day(order.get("executed_at"))
        bar = _bar(market_conn, symbol, trade_day) if trade_day else None
        vwap = None
        if bar and bar.get("volume") and float(bar["volume"]) > 0:
            vwap = float(bar["amount"]) / float(bar["volume"])
        side = str(order["direction"]).upper()
        adverse_bps = None
        if ref_close:
            raw = ((fill / ref_close - 1.0) if side == "BUY"
                   else (1.0 - fill / ref_close)) * 1e4
            if abs(raw) < 5000:
                adverse_bps = raw
                adverse.append(raw)
            else:
                flags.append(
                    f"corporate_action_suspect:{order['id']}:{raw:.0f}bps")
        part = None
        part_unit = None
        if bar and bar.get("volume") and float(bar["volume"]) > 0:
            part = qty / float(bar["volume"])
            part_unit = "qty/volume"
        elif bar and bar.get("amount") and float(bar["amount"]) > 0:
            part = amount / float(bar["amount"])
            part_unit = "notional/amount(proxy)"
        if part is None:
            n_unmeasurable += 1
            flags.append(f"participation_unmeasurable:{order['id']}")
        else:
            participation.append(part)
            if part > 0.10:
                flags.append(
                    f"participation_gt_10pct:{order['id']}:{part:.3f}")
            elif part > 0.05:
                flags.append(
                    f"participation_gt_5pct:{order['id']}:{part:.3f}")
        limit_price = order.get("limit_price")
        equal_limit = (limit_price is not None
                       and abs(fill - float(limit_price)) < 1e-9)
        trades.append({
            "order_id": order["id"], "symbol": symbol, "side": side,
            "qty": qty, "fill": fill, "amount": amount,
            "decision_date": decision_day, "decision_date_inferred": inferred,
            "ref_date": ref_day, "ref_close": ref_close,
            "ref_stale_days": ref_stale,
            "next_open": bar.get("open") if bar else None,
            "vwap": vwap, "adverse_bps": adverse_bps,
            "participation": part, "participation_unit": part_unit,
            "fees": {"commission": order.get("commission"),
                     "stamp_tax": order.get("stamp_tax"),
                     "transfer_fee": order.get("transfer_fee")},
            "fill_equals_limit": equal_limit,
        })
    orphans = market_conn.execute(
        "SELECT t.id FROM sim_trades t LEFT JOIN sim_orders o ON o.id=t.order_id"
        " WHERE t.portfolio_id=? AND o.id IS NULL", (pid,)).fetchall()
    for (trade_id,) in orphans:
        flags.append(f"orphan_trade:{trade_id}")
    summary = {
        "account": account, "orders": len(orders),
        "filled": filled, "rejected": rejected,
        "fill_rate": (filled / (filled + rejected))
        if (filled + rejected) else None,
        "trades": len(trades), "n_fills_from_trades": len(trades),
        "orphan_trades": len(orphans),
        "n_with_reference": len(adverse),
        "n_reference_stale": n_stale,
        "n_participation_unmeasurable": n_unmeasurable,
        "adverse_bps_mean": (statistics.mean(adverse) if adverse else None),
        "adverse_bps_median": (statistics.median(adverse) if adverse else None),
        "participation_median": (statistics.median(participation)
                                 if participation else None),
        "slippage_modeled": False,
        "fill_equals_limit": all(t["fill_equals_limit"] for t in trades)
        if trades else None,
        "status_counts": statuses,
        "flags": flags,
    }
    return {"ok": True, "account": account, "summary": summary,
            "trades": trades}
