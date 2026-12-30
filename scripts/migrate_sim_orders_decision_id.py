"""Add nullable ``sim_orders.decision_id`` and backfill legacy rows.

Idempotent. Never sets NOT NULL (old rows and legacy writers must keep working).
Run with ``--dry-run`` first; apply to production only in an approved window.

Usage:
  python -X utf8 scripts/migrate_sim_orders_decision_id.py --dry-run
  python -X utf8 scripts/migrate_sim_orders_decision_id.py
"""
from __future__ import annotations

import argparse
import sqlite3
import sys

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def migrate(conn: sqlite3.Connection, *, dry_run: bool = False) -> dict:
    cols = [row[1] for row in conn.execute("PRAGMA table_info(sim_orders)")]
    if not cols:
        raise RuntimeError("sim_orders table not found")
    added = False
    if "decision_id" not in cols:
        if dry_run:
            return {"added": False, "backfilled": 0, "dry_run": True}
        conn.execute("ALTER TABLE sim_orders ADD COLUMN decision_id TEXT")
        added = True
    if dry_run:
        pending = conn.execute(
            "SELECT COUNT(*) FROM sim_orders WHERE decision_id IS NULL"
        ).fetchone()[0]
        return {"added": False, "backfilled": 0, "pending": int(pending), "dry_run": True}
    cur = conn.execute(
        "UPDATE sim_orders SET decision_id='legacy:'||id WHERE decision_id IS NULL"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_sim_orders_decision_id"
        " ON sim_orders(decision_id)"
    )
    conn.commit()
    return {"added": added, "backfilled": cur.rowcount, "dry_run": False}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    conn = sqlite3.connect(args.db, timeout=5)
    out = migrate(conn, dry_run=args.dry_run)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
