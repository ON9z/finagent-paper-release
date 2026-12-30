# -*- coding: utf-8 -*-
"""Verify the news_articles.is_analyzed fix (P1 from CENSUS-SCHEMA-DRIFT).

Double-sided proof, in memory only (NEVER writes to the production DB):
  A) OLD insert (6 cols, no is_analyzed) -> OR IGNORE silently skips, rowcount 0,
     NO exception raised  => proves the old `stored += 1` was a lie.
  B) NEW insert (7 cols, is_analyzed=0) -> rowcount 1 => row really lands.
Real DDL is read from the production DB read-only so the fixture cannot drift
from reality (project rule: fixtures must use the real table definition).

ASCII-only stdout.

NOTE: all DB access is inside main(). The suite has `tests/test_no_import_time_db_writes.py`
which fails on any module-level DB connect -- this file originally tripped it (2026-09-25).
"""
import sqlite3
import sys

PROD = "file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"

COLS6 = "(source,title,summary,url,category,publish_time)"
COLS7 = "(source,title,summary,url,category,publish_time,is_analyzed)"
OLD = "INSERT OR IGNORE INTO news_articles%s VALUES(?,?,?,?,?,?)" % COLS6
NEW = "INSERT OR IGNORE INTO news_articles%s VALUES(?,?,?,?,?,?,?)" % COLS7
ROW = ("t", "title-a", "content", "u1", "market", "2026-09-25T12:00:00", 0)


def main() -> int:
    ro = sqlite3.connect(PROD, uri=True, timeout=30)
    ddl = ro.execute(
        "SELECT sql FROM sqlite_master WHERE name='news_articles'").fetchone()[0]
    ro.close()
    print("DDL_READ_OK len=%d" % len(ddl))

    mem = sqlite3.connect(":memory:")
    mem.execute(ddl)

    # --- A) the known-bad (old) shape ---------------------------------------
    raised = None
    try:
        cur = mem.execute(OLD, ROW[:6])
        rc_old = cur.rowcount
    except Exception as e:                      # noqa: BLE001
        raised = type(e).__name__
        rc_old = None
    n_after_old = mem.execute("SELECT COUNT(*) FROM news_articles").fetchone()[0]
    print("A_OLD rowcount=%r raised=%r rows_after=%d" % (rc_old, raised, n_after_old))

    # --- B) the fixed shape -------------------------------------------------
    cur = mem.execute(NEW, ROW)
    rc_new = cur.rowcount
    mem.commit()
    n_after_new = mem.execute("SELECT COUNT(*) FROM news_articles").fetchone()[0]
    print("B_NEW rowcount=%r rows_after=%d" % (rc_new, n_after_new))

    ok = (rc_old == 0 and raised is None and n_after_old == 0
          and rc_new == 1 and n_after_new == 1)
    print("VERDICT=%s" % ("PASS (both directions hold)" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
