# -*- coding: utf-8 -*-
from types import SimpleNamespace

from src.thesis import constraints_adapter as ca


def _pos(qty=1000, available=1000):
    return SimpleNamespace(total_qty=qty, available_qty=available)


def _cand(**kw):
    base = {"symbol": "600000", "direction": "BUY", "price": 10.0,
            "quantity": 100}
    base.update(kw)
    return base


def test_valid_order_passes():
    got = ca.validate(_cand(), _pos(), {"pre_close": 10.0, "is_st": 0},
                      ts="2026-12-09T10:00:00", day_volume=1_000_000)
    assert got["ok"] is True and got["violations"] == []


def test_board_lot_and_price_limit():
    got = ca.validate(_cand(quantity=50), _pos(), {"pre_close": 10.0})
    assert got["ok"] is False and any(
        v["gate_id"] == "board_lot" for v in got["violations"])
    got = ca.validate(_cand(price=11.0), _pos(), {"pre_close": 10.0})
    assert got["ok"] is False


def test_t_plus_one_and_sell_lot():
    got = ca.validate(_cand(direction="SELL", price=10.0),
                      _pos(qty=1000, available=0), {"pre_close": 10.0})
    assert got["ok"] is False


def test_st_buy_blocked():
    got = ca.validate(_cand(), _pos(), {"pre_close": 10.0, "is_st": 1})
    assert got["ok"] is False


def test_session_tick_suspension_participation():
    got = ca.validate(_cand(), _pos(), {"pre_close": 10.0},
                      ts="2026-12-09T12:00:00", day_volume=1_000_000)
    assert any(v["gate_id"] == "outside_session" for v in got["violations"])
    got = ca.validate(_cand(price=10.005), _pos(), {"pre_close": 10.0},
                      day_volume=1_000_000)
    assert any(v["gate_id"] == "tick_size" for v in got["violations"])
    got = ca.validate(_cand(), _pos(), {"pre_close": 10.0},
                      day_volume=0)
    assert any(v["gate_id"] == "suspended" for v in got["violations"])
    got = ca.validate(_cand(quantity=200_000), _pos(qty=300_000,
                                                    available=300_000),
                      {"pre_close": 10.0}, day_volume=1_000_000)
    assert any(v["gate_id"] == "participation_cap"
               for v in got["violations"])


def test_board_lot_failure_is_counted_once():
    got = ca.validate(_cand(quantity=50), _pos(), {"pre_close": 10.0})
    gates = [v["gate_id"] for v in got["violations"]]
    assert gates.count("board_lot") == 1
    assert "legacy_validate" not in gates


def test_etf_tick_is_0_001():
    got = ca.validate(_cand(symbol="510300", price=4.123, quantity=100),
                      _pos(), {"pre_close": 4.12})
    assert not any(v["gate_id"] == "tick_size" for v in got["violations"])
