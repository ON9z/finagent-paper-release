# -*- coding: utf-8 -*-
"""Paper-account snapshot job: mark to market, then write the daily NAV.

Why this exists: `sim_daily_snapshots` is what the digest reads, but only
`agent_paper` had a writer. `basket_paper` had positions and **zero**
snapshots, and its `current_price/market_value` were still the fill prices.
This module marks active paper accounts to market and writes a dated snapshot.

Rules:
- active paper accounts only (`agent_paper`, `basket_paper`, `strategy_paper_*`);
  legacy `main_paper`/`portfolio_2` are read-only (their snapshots are historic);
- `position_maintenance.maintain` only opens a SAVEPOINT; we commit explicitly;
- use the **actual run date**, not the signal date (the basket fills on the
  run date even when the signal date is older);
- stale market data: `source="stale_market:<latest>"`, never a silent "current".
"""
from __future__ import annotations

import sqlite3
from datetime import date

from src.agent import position_maintenance

__all__ = ["ACTIVE_ACCOUNTS", "LEGACY_ACCOUNTS", "WATCHED_ACCOUNTS",
           "snapshot_active", "watched_accounts"]

ACTIVE_ACCOUNTS = ("agent_paper", "basket_paper")
LEGACY_ACCOUNTS = ("main_paper", "portfolio_2")
WATCHED_ACCOUNTS = LEGACY_ACCOUNTS + ACTIVE_ACCOUNTS
STRATEGY_PREFIX = "strategy_paper_"


def watched_accounts(conn: sqlite3.Connection) -> list[str]:
    names = {str(r[0]) for r in conn.execute(
        "SELECT name FROM sim_portfolios WHERE name IS NOT NULL")}
    out = [name for name in WATCHED_ACCOUNTS if name in names]
    out += sorted(n for n in names
                  if n.startswith(STRATEGY_PREFIX) and n not in out)
    return out


def _latest_market_day(conn: sqlite3.Connection, run_date: str) -> str | None:
    row = conn.execute("SELECT MAX(date) FROM stock_daily WHERE date<=?",
                       (run_date,)).fetchone()
    return str(row[0]) if row and row[0] else None


def snapshot_active(market_db: str, run_date: str, *,
                    accounts: list[str] | None = None,
                    dry_run: bool = False) -> dict:
    """Mark active paper accounts to market and write a snapshot per account."""
    conn = sqlite3.connect(market_db)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=30000")
    out: dict = {"ok": True, "run_date": run_date, "market_day": None,
                 "accounts": {}}
    try:
        out["market_day"] = _latest_market_day(conn, run_date)
        names = accounts or watched_accounts(conn)
        source = ("paper_audit" if out["market_day"] == run_date
                  else f"stale_market:{out['market_day']}")
        for name in names:
            if name in LEGACY_ACCOUNTS:
                out["accounts"][name] = {"skipped": "legacy_readonly"}
                continue
            if name not in ACTIVE_ACCOUNTS and not name.startswith(
                    STRATEGY_PREFIX):
                out["accounts"][name] = {"skipped": "not_a_paper_account"}
                continue
            if dry_run:
                out["accounts"][name] = {"dry_run": True, "source": source}
                continue
            try:
                maint = position_maintenance.maintain(
                    conn, run_date, account=name)
                if isinstance(maint, dict) and maint.get("error"):
                    out["accounts"][name] = {"error": maint["error"]}
                    out["ok"] = False
                    conn.rollback()
                    continue
                conn.commit()
                from scripts.agent_paper_snapshot import write_snapshot
                written = write_snapshot(conn, run_date, account=name,
                                         source=source)
                out["accounts"][name] = {"snapshot": written,
                                         "maintain": maint}
            except Exception as exc:  # noqa: BLE001 - one account must not block
                conn.rollback()
                out["accounts"][name] = {"error": f"{type(exc).__name__}: {exc}"}
                out["ok"] = False
    finally:
        conn.close()
    return out


def main(argv=None) -> int:
    import argparse
    import json
    parser = argparse.ArgumentParser(description="paper account snapshot job")
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--market-db",
                        default=r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    parser.add_argument("--account", action="append", default=[])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    out = snapshot_active(args.market_db, args.date,
                          accounts=args.account or None,
                          dry_run=args.dry_run)
    print(json.dumps(out, ensure_ascii=False, sort_keys=True, default=str))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
