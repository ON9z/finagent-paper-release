# -*- coding: utf-8 -*-
"""Paper account snapshot job: maintain -> commit -> snapshot, stale source, isolation."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.portfolio import account_audit as audit


def _db(tmp_path, *, market_day="2026-12-04"):
    path = tmp_path / "m.db"
    c = sqlite3.connect(path)
    c.executescript("""
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL);
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL,
      initial_capital REAL);
    CREATE TABLE sim_positions(portfolio_id INTEGER, symbol TEXT,
      total_qty INTEGER, market_value REAL);
    CREATE TABLE sim_trades(portfolio_id INTEGER, executed_at TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, cash REAL, positions_value REAL, daily_pnl REAL,
      cumulative_pnl REAL, daily_return REAL, cumulative_return REAL,
      num_positions INTEGER, num_trades_today INTEGER, source TEXT,
      PRIMARY KEY(portfolio_id, date));
    INSERT INTO sim_portfolios VALUES(1,'main_paper',50000,50000);
    INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000,100000);
    INSERT INTO sim_portfolios VALUES(4,'basket_paper',50000,200000);
    INSERT INTO sim_positions VALUES(4,'600000',1000,12000);
    """)
    c.execute("INSERT INTO stock_daily VALUES('600000', ?, 10)", (market_day,))
    c.commit()
    c.close()
    return path


def test_snapshot_active_marks_and_writes_only_active_accounts(tmp_path, monkeypatch):
    db = _db(tmp_path)
    calls = []
    monkeypatch.setattr(audit.position_maintenance, "maintain",
                        lambda conn, day, account=None: calls.append(account) or {})
    out = audit.snapshot_active(str(db), "2026-12-06")
    assert out["ok"] is True
    assert set(calls) == {"agent_paper", "basket_paper"}
    assert out["accounts"]["main_paper"]["skipped"] == "legacy_readonly"
    assert out["accounts"]["basket_paper"]["snapshot"]["source"].startswith(
        "stale_market:")
    c = sqlite3.connect(db)
    try:
        rows = c.execute("SELECT portfolio_id, total_value, source"
                         " FROM sim_daily_snapshots ORDER BY portfolio_id").fetchall()
    finally:
        c.close()
    assert rows == [(3, 100000.0, "stale_market:2026-12-04"),
                    (4, 62000.0, "stale_market:2026-12-04")]
    # 同日重跑幂等
    audit.snapshot_active(str(db), "2026-12-06")
    c = sqlite3.connect(db)
    try:
        assert c.execute("SELECT COUNT(*) FROM sim_daily_snapshots").fetchone()[0] == 2
    finally:
        c.close()


def test_current_market_day_is_not_labelled_stale(tmp_path, monkeypatch):
    db = _db(tmp_path, market_day="2026-12-06")
    monkeypatch.setattr(audit.position_maintenance, "maintain",
                        lambda *a, **k: {})
    out = audit.snapshot_active(str(db), "2026-12-06")
    assert out["accounts"]["basket_paper"]["snapshot"]["source"] == "paper_audit"


def test_one_account_failure_does_not_block_the_other(tmp_path, monkeypatch):
    db = _db(tmp_path)
    def fake(conn, day, account=None):
        if account == "agent_paper":
            raise RuntimeError("boom")
        return {}
    monkeypatch.setattr(audit.position_maintenance, "maintain", fake)
    out = audit.snapshot_active(str(db), "2026-12-06")
    assert out["ok"] is False
    assert "error" in out["accounts"]["agent_paper"]
    assert out["accounts"]["basket_paper"]["snapshot"]["total_value"] == 62000.0


def test_dry_run_writes_nothing(tmp_path, monkeypatch):
    db = _db(tmp_path)
    monkeypatch.setattr(audit.position_maintenance, "maintain",
                        lambda *a, **k: pytest.fail("dry-run must not maintain"))
    out = audit.snapshot_active(str(db), "2026-12-06", dry_run=True)
    assert out["accounts"]["basket_paper"]["dry_run"] is True
    c = sqlite3.connect(db)
    try:
        assert c.execute("SELECT COUNT(*) FROM sim_daily_snapshots").fetchone()[0] == 0
    finally:
        c.close()
