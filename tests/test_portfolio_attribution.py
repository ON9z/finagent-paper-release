# -*- coding: utf-8 -*-
"""Account attribution: PnL decomposition reconciles, no-data is explicit."""
from __future__ import annotations

import sqlite3

from src.portfolio.attribution import build_attribution


def _db(tmp_path):
    p = tmp_path / "m.db"
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE stocks(code TEXT, industry_sw_l1 TEXT);
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL);
    CREATE TABLE index_daily(code TEXT, date TEXT, close REAL);
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT,
      cash REAL, initial_capital REAL);
    -- attribution 用 initial_capital；placed after cash is fine (named insert)
    CREATE TABLE sim_positions(portfolio_id INTEGER, symbol TEXT,
      total_qty INTEGER, avg_cost REAL, market_value REAL);
    CREATE TABLE sim_trades(portfolio_id INTEGER, symbol TEXT, direction TEXT,
      quantity INTEGER, price REAL, amount REAL, commission REAL,
      stamp_tax REAL, transfer_fee REAL, realized_pnl REAL, executed_at TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, daily_return REAL);
    INSERT INTO stocks VALUES('600000','银行');
    INSERT INTO stock_daily VALUES('600000','2026-12-04',10.0);
    INSERT INTO stock_daily VALUES('600000','2026-12-07',11.0);
    INSERT INTO index_daily VALUES('000300','2026-12-04',4000.0);
    INSERT INTO index_daily VALUES('000300','2026-12-07',4040.0);
    INSERT INTO sim_portfolios VALUES(1,'main_paper',89995,100000);
    INSERT INTO sim_positions VALUES(1,'600000',1000,10.005,11000);
    INSERT INTO sim_trades VALUES(1,'600000','BUY',1000,10,10000,5,0,0,0,
      '2026-12-06 18:07');
    INSERT INTO sim_daily_snapshots VALUES(1,'2026-12-04',100000,0.0);
    INSERT INTO sim_daily_snapshots VALUES(1,'2026-12-07',100995,0.01);
    """)
    c.commit()
    c.close()
    return p


def test_pnl_decomposition_reconciles_and_names_limitations(tmp_path):
    c = sqlite3.connect(_db(tmp_path))
    c.row_factory = sqlite3.Row
    out = build_attribution(c, "main_paper")
    c.close()
    assert out["ok"] is True
    assert out["method"] == "realized_unrealized_by_industry"
    assert "no Brinson" in " ".join(out["limitations"])
    assert out["total_pnl"] == 995.0
    assert out["attributed_pnl"] == 995.0
    assert abs(out["residual_pnl"]) < 1e-9
    assert out["by_industry"]["银行"] == 995.0
    assert out["contributors"][0]["symbol"] == "600000"
    assert abs(out["benchmark_return"] - 0.01) < 1e-12
    assert "no_positions" not in out["flags"]


def test_unknown_account_and_no_snapshot_are_explicit(tmp_path):
    c = sqlite3.connect(_db(tmp_path))
    c.row_factory = sqlite3.Row
    assert build_attribution(c, "nope")["reason"] == "unknown_account"
    c.execute("DELETE FROM sim_daily_snapshots")
    c.commit()
    out = build_attribution(c, "main_paper")
    assert out["ok"] is False
    assert out["reason"] == "no_snapshot"
    c.close()
