# -*- coding: utf-8 -*-
"""Tradability audit: six known-bad shapes must be red; a good flow stays green."""
from __future__ import annotations

import sqlite3

from src.research.tradability_audit import audit_trades


def _db(tmp_path):
    p = tmp_path / "m.db"
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE stocks(code TEXT, name TEXT, list_date TEXT);
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL, open REAL,
      pre_close REAL, volume REAL);
    INSERT INTO stocks VALUES('600000','浦发银行','2000-01-01');
    INSERT INTO stocks VALUES('000001','平安银行','2026-12-01');
    INSERT INTO stock_daily VALUES('600000','2026-12-04',10.0,10.0,10.0,1e6);
    INSERT INTO stock_daily VALUES('600000','2026-12-07',11.0,11.0,10.0,1e6);
    INSERT INTO stock_daily VALUES('000001','2026-12-04',10.0,10.0,10.0,1e6);
    INSERT INTO stock_daily VALUES('000001','2026-12-07',10.5,10.5,10.0,1e6);
    """)
    c.commit()
    c.close()
    return p


def _t(date, sym, side, qty, price):
    return {"date": date, "symbol": sym, "direction": side,
            "quantity": qty, "price": price, "amount": qty * price}


def test_known_bad_six_shapes_are_red(tmp_path):
    c = sqlite3.connect(_db(tmp_path))
    c.row_factory = sqlite3.Row
    trades = [
        _t("2026-12-07", "600000", "BUY", 1000, 11.0),   # limit-up buy
        _t("2026-12-07", "600000", "SELL", 1000, 9.0),   # limit-down sell
        _t("2026-12-07", "999999", "BUY", 100, 10.0),    # no bar
        _t("2026-12-04", "000001", "BUY", 1000, 10.0),   # new listing + same-day
        _t("2026-12-04", "000001", "SELL", 1000, 10.0),  # T+1/oversell
        _t("2026-12-07", "000001", "BUY", 200_000, 10.5),  # >5% of 1e6
    ]
    out = audit_trades(c, trades, max_participation=0.05)
    c.close()
    flags = out["flags"]
    assert out["status"] == "fail"
    assert flags.get("limit_up_buy") == 1
    assert flags.get("limit_down_sell") == 1
    assert flags.get("no_bar_or_suspended") == 1
    assert flags.get("t1_or_naked_short") >= 1
    assert flags.get("participation_gt_cap") == 1
    assert flags.get("new_listing_window") >= 1
    assert out["phantom_notional_share"] is not None


def test_good_flow_has_no_hard_flags(tmp_path):
    c = sqlite3.connect(_db(tmp_path))
    c.row_factory = sqlite3.Row
    trades = [
        _t("2026-12-04", "600000", "BUY", 1000, 10.0),
        _t("2026-12-07", "600000", "SELL", 1000, 10.5),
    ]
    out = audit_trades(c, trades, max_participation=0.05)
    c.close()
    assert out["status"] == "ok"
    assert out["ok"] is True
    assert out["flags"] == {}


def test_new_listing_is_informational_not_hard(tmp_path):
    c = sqlite3.connect(_db(tmp_path))
    c.row_factory = sqlite3.Row
    out = audit_trades(c, [_t("2026-12-04", "000001", "BUY", 1000, 10.0)])
    c.close()
    assert out["ok"] is True
    assert out["flags"].get("new_listing_window") == 1
