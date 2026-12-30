# -*- coding: utf-8 -*-
"""TCA: fills from sim_trades, decision-date reference, mismatch/orphan flags."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.simulation import tca


def _db(tmp_path):
    p = tmp_path / "m.db"
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL, open REAL,
      volume REAL, amount REAL);
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, quantity INTEGER, limit_price REAL,
      status TEXT, reason TEXT, placed_at TEXT, decision_id TEXT);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, order_id INTEGER,
      portfolio_id INTEGER, symbol TEXT, direction TEXT, quantity INTEGER,
      price REAL, amount REAL, commission REAL, stamp_tax REAL,
      transfer_fee REAL, executed_at TEXT);
    INSERT INTO sim_portfolios VALUES(4,'basket_paper');
    INSERT INTO stock_daily VALUES('600000','2026-12-04',9.9,9.9,1e6,1e7);
    INSERT INTO stock_daily VALUES('600000','2026-12-06',10.0,9.8,1e6,1e7);
    INSERT INTO stock_daily VALUES('000001','2026-12-04',20.0,20.0,0,1e6);
    INSERT INTO stock_daily VALUES('000001','2026-12-06',20.0,20.0,0,1e6);
    INSERT INTO sim_orders VALUES(1,4,'600000','BUY',1000,10,'FILLED','',
      '2026-12-06 18:00','2026-12-04:basket:600000');
    INSERT INTO sim_orders VALUES(2,4,'000001','BUY',100,20,'REJECTED','x',
      '2026-12-06 18:00','legacy:2');
    INSERT INTO sim_orders VALUES(3,4,'600000','SELL',100,10,'FILLED','',
      '2026-12-06 18:00','2026-12-04:basket:600000');
    INSERT INTO sim_trades VALUES(1,1,4,'600000','BUY',1000,10,10000,5,0,0,
      '2026-12-06 18:07');
    INSERT INTO sim_trades VALUES(2,2,4,'000001','BUY',100,20,2000,5,0,0,
      '2026-12-06 18:07');
    INSERT INTO sim_trades VALUES(3,99,4,'000003','BUY',100,5,500,5,0,0,
      '2026-12-06 18:07');
    """)
    c.commit()
    c.close()
    return p


def test_tca_uses_trades_and_flags_mismatches(tmp_path):
    p = _db(tmp_path)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    try:
        out = tca.build_tca(c, "basket_paper")
    finally:
        c.close()
    assert out["ok"] is True
    s = out["summary"]
    assert s["orders"] == 3 and s["filled"] == 2 and s["rejected"] == 1
    assert s["fill_rate"] == 2 / 3
    assert s["trades"] == 2 and s["n_fills_from_trades"] == 2
    assert s["orphan_trades"] == 1
    assert s["fill_equals_limit"] is True
    assert s["slippage_modeled"] is False
    flags = s["flags"]
    assert any(f.startswith("trade_on_rejected_order:2") for f in flags)
    assert any(f.startswith("filled_order_without_trade:3") for f in flags)
    assert any(f.startswith("orphan_trade:3") for f in flags)
    # 000001 volume=0 ⇒ notional/amount proxy，不是 0
    t1 = next(t for t in out["trades"] if t["order_id"] == 2)
    assert t1["participation_unit"] == "notional/amount(proxy)"
    assert t1["participation"] == 2000 / 1e6
    # 600000 买入：fill 10 vs decision 12-04 close 9.9 ⇒ 正的不利滑点
    t0 = next(t for t in out["trades"] if t["order_id"] == 1)
    assert t0["decision_date"] == "2026-12-04"
    assert t0["adverse_bps"] > 0
    assert t0["participation"] == 1000 / 1e6
