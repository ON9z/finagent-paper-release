"""Minimal DB-derived daily report + event-vs-broker reconciliation.

Reads only the DB (events + sim_*), never logs. Exit 2 when reconciliation
fails, so the scheduler/watchdog can turn it red.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent.decision_ledger import (
    connect, init_schema, project_decisions,
)

DEFAULT_ACCOUNT = "agent_paper"
MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def _tokens_for_day(market_conn: sqlite3.Connection, trade_date: str) -> dict:
    """Sum ``llm_calls`` usage for the day; zeros when the table is absent.

    ``llm_calls`` lives in the market DB, but ``build_report`` falls back to
    the event DB as its market conn (tests, ad-hoc callers).  A missing table
    means "no token ledger here", not "the report is broken" -- return zeros
    so the field is always present.
    """
    if market_conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='llm_calls'"
    ).fetchone() is None:
        return {"input": 0, "output": 0}
    row = market_conn.execute(
        "SELECT COALESCE(SUM(CAST(json_extract(usage_json,'$.prompt_tokens') AS INTEGER)),0) AS i,"
        " COALESCE(SUM(CAST(json_extract(usage_json,'$.completion_tokens') AS INTEGER)),0) AS o"
        " FROM llm_calls WHERE ts LIKE ?", (f"{trade_date}%",),
    ).fetchone()
    return {"input": int(row["i"] or 0), "output": int(row["o"] or 0)}


def build_report(conn: sqlite3.Connection, trade_date: str,
                 account: str = DEFAULT_ACCOUNT,
                 market_conn: sqlite3.Connection | None = None) -> dict:
    mc = market_conn or conn
    decisions = project_decisions(conn)
    day_ids = {row["decision_id"] for row in conn.execute(
        "SELECT DISTINCT decision_id FROM agent_events"
        " WHERE decision_id IS NOT NULL AND ts LIKE ?", (f"{trade_date}%",)
    )}
    day_decisions = {
        k: v for k, v in decisions.items()
        if v.get("account") == account and k in day_ids
    }

    filled = conn.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type='OrderFilled'"
        " AND ts LIKE ? AND json_extract(payload_json,'$.account')=?",
        (f"{trade_date}%", account),
    ).fetchone()[0]
    rejected = conn.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type='OrderRejected'"
        " AND ts LIKE ? AND json_extract(payload_json,'$.account')=?",
        (f"{trade_date}%", account),
    ).fetchone()[0]
    lessons = conn.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type='LessonEmitted'"
        " AND ts LIKE ?", (f"{trade_date}%",),
    ).fetchone()[0]
    with_lessons = conn.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type='DecisionProposed'"
        " AND ts LIKE ?"
        " AND json_array_length(json_extract(payload_json,'$.applied_lessons'))>0",
        (f"{trade_date}%",),
    ).fetchone()[0]

    portfolio = mc.execute("SELECT id, cash FROM sim_portfolios WHERE name=?",
                           (account,)).fetchone()
    cash = float(portfolio["cash"]) if portfolio else None
    positions = mc.execute(
        "SELECT COUNT(*) FROM sim_positions WHERE portfolio_id=? AND total_qty>0",
        (portfolio["id"],),
    ).fetchone()[0] if portfolio else 0

    return {
        "trade_date": trade_date,
        "account": account,
        "decisions": len(day_decisions),
        "orders_filled": int(filled),
        "orders_rejected": int(rejected),
        "lessons": int(lessons),
        "decisions_with_lessons": int(with_lessons),
        "cash": cash,
        "positions": int(positions),
        "tokens": _tokens_for_day(mc, trade_date),
        "reconcile": reconcile(conn, trade_date, account, market_conn=mc),
    }


def reconcile(conn: sqlite3.Connection, trade_date: str,
              account: str = DEFAULT_ACCOUNT,
              market_conn: sqlite3.Connection | None = None) -> list[str]:
    """Compare event-derived fills against sim_trades for the account/day."""
    mc = market_conn or conn
    portfolio = mc.execute("SELECT id FROM sim_portfolios WHERE name=?",
                           (account,)).fetchone()
    if portfolio is None:
        return [f"sim_portfolios missing account={account}"]
    pid = portfolio["id"]
    problems: list[str] = []
    ev = conn.execute(
        "SELECT json_extract(payload_json,'$.symbol') AS symbol,"
        "       SUM(CAST(json_extract(payload_json,'$.quantity') AS INTEGER)) AS qty"
        " FROM agent_events WHERE event_type='OrderFilled' AND ts LIKE ?"
        "   AND json_extract(payload_json,'$.account')=?"
        " GROUP BY symbol", (f"{trade_date}%", account),
    ).fetchall()
    tr = mc.execute(
        "SELECT symbol, SUM(quantity) AS qty FROM sim_trades"
        " WHERE portfolio_id=? AND executed_at LIKE ? GROUP BY symbol",
        (pid, f"{trade_date}%"),
    ).fetchall()
    ev_map = {r["symbol"]: int(r["qty"] or 0) for r in ev}
    tr_map = {r["symbol"]: int(r["qty"] or 0) for r in tr}
    for symbol in sorted(set(ev_map) | set(tr_map)):
        if ev_map.get(symbol, 0) != tr_map.get(symbol, 0):
            problems.append(
                f"sim_trades mismatch {symbol}: events={ev_map.get(symbol,0)}"
                f" sim={tr_map.get(symbol,0)}"
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--account", default=DEFAULT_ACCOUNT)
    ap.add_argument("--db", default=None)
    ap.add_argument("--market-db", default=MARKET_DB)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    conn = connect(args.db) if args.db else connect()
    init_schema(conn)
    market = sqlite3.connect(args.market_db, timeout=5)
    market.row_factory = sqlite3.Row
    report = build_report(conn, args.date, args.account, market_conn=market)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 2 if report["reconcile"] else 0


if __name__ == "__main__":
    sys.exit(main())
