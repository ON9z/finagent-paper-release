"""Write agent_paper's daily NAV snapshot WITHOUT touching is_active.

is_active=1 would enroll the account in cash_manager/corporate_action paths
that mutate cash outside the event ledger. This writer computes NAV directly
from sim_portfolios + sim_positions and writes sim_daily_snapshots.
"""
from __future__ import annotations

import sqlite3


def write_snapshot(conn: sqlite3.Connection, trade_date: str,
                   account: str = "agent_paper", *,
                   source: str | None = None) -> dict:
    pf = conn.execute(
        "SELECT id, cash, initial_capital FROM sim_portfolios WHERE name=?",
        (account,),
    ).fetchone()
    if pf is None:
        raise LookupError(f"portfolio not found: {account}")
    pid = int(pf["id"])
    pos = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(market_value),0) AS v"
        " FROM sim_positions WHERE portfolio_id=? AND total_qty>0", (pid,),
    ).fetchone()
    cash = float(pf["cash"] or 0.0)
    positions_value = float(pos["v"] or 0.0)
    total = cash + positions_value
    prev = conn.execute(
        "SELECT total_value FROM sim_daily_snapshots WHERE portfolio_id=?"
        " AND date<? ORDER BY date DESC LIMIT 1", (pid, trade_date),
    ).fetchone()
    prev_value = float(prev["total_value"]) if prev else float(pf["initial_capital"] or total)
    daily_pnl = total - prev_value
    daily_ret = daily_pnl / prev_value if prev_value else 0.0
    initial = float(pf["initial_capital"] or 0.0)
    cumulative_pnl = total - initial
    cumulative_ret = total / initial - 1.0 if initial else 0.0
    trades = conn.execute(
        "SELECT COUNT(*) FROM sim_trades WHERE portfolio_id=? AND date(executed_at)=?",
        (pid, trade_date),
    ).fetchone()[0]
    cols = {r[1] for r in conn.execute("PRAGMA table_info(sim_daily_snapshots)")}
    base = (pid, trade_date, round(total, 2), round(cash, 2),
            round(positions_value, 2), round(daily_pnl, 2),
            round(cumulative_pnl, 2), round(daily_ret, 6),
            round(cumulative_ret, 6), int(pos["n"] or 0), int(trades))
    if "source" in cols:
        conn.execute(
            "INSERT OR REPLACE INTO sim_daily_snapshots(portfolio_id,date,"
            "total_value,cash,positions_value,daily_pnl,cumulative_pnl,"
            "daily_return,cumulative_return,num_positions,num_trades_today,"
            "source) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (*base, source))
    else:
        conn.execute(
            "INSERT OR REPLACE INTO sim_daily_snapshots(portfolio_id,date,"
            "total_value,cash,positions_value,daily_pnl,cumulative_pnl,"
            "daily_return,cumulative_return,num_positions,num_trades_today)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?)", base)
    conn.commit()
    return {"account": account, "date": trade_date,
            "total_value": round(total, 2), "source": source}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--market-db", default=r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    args = ap.parse_args()
    _conn = sqlite3.connect(args.market_db)
    _conn.row_factory = sqlite3.Row
    print(write_snapshot(_conn, args.date))
