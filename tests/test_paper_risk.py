# -*- coding: utf-8 -*-
"""Paper risk: HHI/top5/industry, VaR/CVaR only with >=20 daily returns."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.agent import paper_risk


def _db(tmp_path, *, positions=True, n_snaps=25):
    p = tmp_path / "m.db"
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE stocks(code TEXT, industry_sw_l1 TEXT);
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL);
    CREATE TABLE sim_positions(portfolio_id INTEGER, symbol TEXT,
      total_qty INTEGER, available_qty INTEGER, avg_cost REAL,
      current_price REAL, market_value REAL);
    CREATE TABLE stock_daily(date TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, daily_return REAL);
    INSERT INTO sim_portfolios VALUES(4,'basket_paper',0);
    INSERT INTO stocks VALUES('600000','银行');
    INSERT INTO stocks VALUES('000001','银行');
    """)
    if positions:
        c.execute("INSERT INTO sim_positions VALUES(4,'600000',1000,1000,10,10,50000)")
        c.execute("INSERT INTO sim_positions VALUES(4,'000001',1000,1000,10,10,50000)")
    days = [d.strftime("%Y-%m-%d") for d in pd.bdate_range(
        "2026-11-02", periods=n_snaps)]
    for i, day in enumerate(days):
        c.execute("INSERT INTO stock_daily VALUES(?)", (day,))
        ret = -0.02 if i % 5 == 0 else 0.002
        c.execute("INSERT INTO sim_daily_snapshots VALUES(4,?,?,?)",
                  (day, 100000.0 + i * 10, ret))
    c.commit()
    c.close()
    return p


def test_concentration_and_tail_risk(tmp_path):
    p = _db(tmp_path)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    try:
        out = paper_risk.build_risk(c, "basket_paper", "2026-12-04")
    finally:
        c.close()
    assert out["ok"] is True
    assert out["nav"] == 100000.0
    assert out["hhi_nav"] == 0.5 and out["top5_weight"] == 1.0
    assert out["max_single"] == 0.5
    assert out["industry_top"][0]["industry"] == "银行"
    assert out["industry_top"][0]["weight"] == 1.0
    assert out["n_returns"] == 24
    assert out["var95"] is not None and out["var95"] > 0
    assert out["cvar95"] is not None and out["cvar95"] >= out["var95"]
    assert out["max_drawdown"] is not None
    assert "insufficient_history" not in out["flags"]


def test_short_history_is_null_not_zero(tmp_path):
    p = _db(tmp_path, n_snaps=5)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    try:
        out = paper_risk.build_risk(c, "basket_paper", "2026-12-04")
    finally:
        c.close()
    assert out["var95"] is None and out["cvar95"] is None
    assert "insufficient_history" in out["flags"]


def test_cash_only_account_is_explicit(tmp_path):
    p = _db(tmp_path, positions=False)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    try:
        out = paper_risk.build_risk(c, "basket_paper", "2026-12-04")
    finally:
        c.close()
    assert out["ok"] is True and out["positions"] == 0
    assert out["hhi_nav"] == 0.0 and out["gross_exposure"] == 0.0
    assert "no_positions" in out["flags"]
