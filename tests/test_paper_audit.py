# -*- coding: utf-8 -*-
"""Paper audit CLI: per-account TCA + risk reports, one error isolated."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts import run_paper_audit as audit


def _db(tmp_path):
    p = tmp_path / "m.db"
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL, open REAL,
      volume REAL, amount REAL);
    CREATE TABLE stocks(code TEXT, industry_sw_l1 TEXT);
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL);
    CREATE TABLE sim_positions(portfolio_id INTEGER, symbol TEXT,
      total_qty INTEGER, available_qty INTEGER, avg_cost REAL,
      current_price REAL, market_value REAL);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, quantity INTEGER, limit_price REAL,
      status TEXT, reason TEXT, placed_at TEXT, decision_id TEXT);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, order_id INTEGER,
      portfolio_id INTEGER, symbol TEXT, direction TEXT, quantity INTEGER,
      price REAL, amount REAL, commission REAL, stamp_tax REAL,
      transfer_fee REAL, executed_at TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, daily_return REAL);
    INSERT INTO sim_portfolios VALUES(1,'main_paper',50000);
    INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000);
    INSERT INTO sim_portfolios VALUES(4,'basket_paper',50000);
    INSERT INTO sim_positions VALUES(4,'600000',1000,1000,10,10,12000);
    INSERT INTO stocks VALUES('600000','银行');
    INSERT INTO stock_daily VALUES('600000','2026-12-04',9.9,9.9,1e6,1e7);
    INSERT INTO stock_daily VALUES('600000','2026-12-06',10.0,9.8,1e6,1e7);
    INSERT INTO sim_orders VALUES(1,4,'600000','BUY',1000,10,'FILLED','',
      '2026-12-06 18:00','2026-12-04:basket:600000');
    INSERT INTO sim_trades VALUES(1,1,4,'600000','BUY',1000,10,10000,5,0,0,
      '2026-12-06 18:07');
    INSERT INTO sim_daily_snapshots VALUES(3,'2026-12-04',100000,0.0);
    """)
    c.commit()
    c.close()
    return p


def test_audit_writes_each_account_and_panel(tmp_path):
    p = _db(tmp_path)
    out = audit.build_audit(str(p), "2026-12-06", snapshot=False,
                            out_root=tmp_path / "logs")
    assert set(out["accounts"]) >= {"main_paper", "agent_paper", "basket_paper"}
    basket = out["accounts"]["basket_paper"]
    assert basket["tca"]["summary"]["fill_rate"] == 1.0
    assert basket["risk"]["ok"] is True
    root = tmp_path / "logs" / "audit" / "2026-12-06"
    assert (root / "basket_paper.json").is_file()
    assert (tmp_path / "logs" / "research" / "panel"
            / "paper_accounts.json").is_file()
    # agent_paper 无订单/无持仓：tca 明确无成交，risk 明确 no_positions
    agent = out["accounts"]["agent_paper"]
    assert agent["tca"]["summary"]["orders"] == 0
    assert "no_positions" in agent["risk"]["flags"]


def test_unknown_account_does_not_abort_the_rest(tmp_path):
    p = _db(tmp_path)
    out = audit.build_audit(str(p), "2026-12-06", snapshot=False,
                            accounts=["nope", "basket_paper"],
                            out_root=tmp_path / "logs")
    assert out["accounts"]["nope"]["tca"]["ok"] is False
    assert out["accounts"]["nope"]["tca"]["reason"] == "unknown_account"
    assert out["accounts"]["basket_paper"]["tca"]["ok"] is True
    assert "nope" in out["unknowns"]
