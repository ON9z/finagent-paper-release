from __future__ import annotations

import sqlite3

from scripts.migrate_sim_orders_decision_id import migrate


def _make(tmp_path):
    c = sqlite3.connect(tmp_path / "m.db")
    c.execute("CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, symbol TEXT)")
    c.execute("INSERT INTO sim_orders VALUES(1,'000001')")
    c.execute("INSERT INTO sim_orders VALUES(2,'000002')")
    c.commit()
    return c


def test_adds_column_and_backfills(tmp_path):
    c = _make(tmp_path)
    out = migrate(c)
    assert out["added"] is True
    cols = [r[1] for r in c.execute("PRAGMA table_info(sim_orders)")]
    assert "decision_id" in cols
    rows = dict(c.execute("SELECT id, decision_id FROM sim_orders"))
    assert rows[1] == "legacy:1" and rows[2] == "legacy:2"


def test_idempotent(tmp_path):
    c = _make(tmp_path)
    migrate(c)
    out = migrate(c)
    assert out["added"] is False
    assert out["backfilled"] == 0


def test_dry_run_changes_nothing(tmp_path):
    c = _make(tmp_path)
    out = migrate(c, dry_run=True)
    assert out["added"] is False
    cols = [r[1] for r in c.execute("PRAGMA table_info(sim_orders)")]
    assert "decision_id" not in cols
