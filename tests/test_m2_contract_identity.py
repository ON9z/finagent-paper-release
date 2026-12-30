import importlib.util
import os
import types

P = r"C:/Users/<USER>\finagent\logs\tmp\_fcup_M2_lead_trade_20261110.py"


def load():
    spec = importlib.util.spec_from_file_location("lead_live_contract_test", P)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_empty_symbol_fail_closed():
    m = load()
    ok, _ = m.check_signal_contract("", "I2701.DCE")
    assert ok is False


def test_flatten_per_contract(monkeypatch):
    m = load()
    pos = [
        {"product": "I", "contract": "I2701.DCE", "direction": "long", "lots": 1, "avg": 600.0, "last": 600.0},
        {"product": "I", "contract": "I2705.DCE", "direction": "long", "lots": 1, "avg": 600.0, "last": 600.0},
    ]
    calls = []

    def fake_order(prod, side, lots, offset, price=None, client_id=None, style="limit", symbol=None):
        calls.append(symbol)
        return {"ok": True, "filled": True, "symbol": symbol, "status": "filled"}

    m.positions = lambda: list(pos)
    m.order = fake_order
    m.record = lambda *a, **k: None
    m.notify = lambda *a, **k: None
    m.load_pos_meta = lambda: {}
    m.save_pos_meta = lambda d: None
    m.load_contract_meta = lambda: {}
    m.save_contract_meta = lambda d: None
    m._acquire_flatten_lock = lambda wait_s=45: True
    m._release_flatten_lock = lambda: None
    rc = m.cmd_flatten(types.SimpleNamespace(reason="test", product="I"))
    assert rc == 0
    assert calls == ["I2701.DCE", "I2705.DCE"]


def test_open_close_same_contract():
    """signal/request/fill/close 四码一致；全场 mock，不触真实订单。"""
    m = load()
    state = {"meta": {}, "cmeta": {}}
    calls = []

    def fake_order(prod, side, lots, offset, price=None, client_id=None, style="limit", symbol=None):
        calls.append({"side": side, "offset": offset, "symbol": symbol})
        return {"ok": True, "filled": True, "symbol": symbol, "status": "filled"}

    pos = []
    m.check_open = lambda *a, **k: (True, [], {"equity": 1, "gross": 0, "gross_pct": 0,
                                               "day_pnl_pct": 0, "orders_today": 0})
    m.check_contract_expiry = lambda *a, **k: (True, "test")
    m.rt_quotes = lambda: {"I": {"last": 600.0, "ask": 600.0, "bid": 600.0}}
    m.quote = lambda sym: {"symbol": sym, "last": 600.0, "ask": 600.0, "bid": 600.0}
    m.order = fake_order
    m.positions = lambda: list(pos)
    m.record = lambda *a, **k: None
    m.decision = lambda *a, **k: None
    m.notify = lambda *a, **k: None
    m.load_pos_meta = lambda: dict(state["meta"])
    m.save_pos_meta = lambda d: state.__setitem__("meta", dict(d))
    m.load_contract_meta = lambda: dict(state["cmeta"])
    m.save_contract_meta = lambda d: state.__setitem__("cmeta", dict(d))
    os.environ.setdefault("M2_GATE_PAPER", "1")
    a = types.SimpleNamespace(product="I", side="long", lots=1, stop=590.0, target=0.0,
                              signal="s1", symbol="I2701.DCE", reason="entry", manual=False)
    rc = m.cmd_open(a)
    assert rc == 0, rc
    assert state["meta"]["I"]["contract"] == "I2701.DCE"
    assert state["cmeta"]["I2701.DCE"]["contract"] == "I2701.DCE"
    pos.append({"product": "I", "contract": "I2701.DCE", "direction": "long", "lots": 1,
                "avg": 600.0, "last": 600.0})
    rc = m.cmd_close(types.SimpleNamespace(product="I", symbol="I2701.DCE", reason="exit"))
    assert rc == 0, rc
    assert calls[0]["symbol"] == "I2701.DCE" and calls[1]["symbol"] == "I2701.DCE"
    assert not state["meta"] and not state["cmeta"]
    print("OPEN_CLOSE_SAME_CONTRACT_OK", [c["symbol"] for c in calls])



def test_gate_rejects_product_symbol_mismatch(monkeypatch):
    m = load()
    monkeypatch.setenv("M2_GATE_PAPER", "1")
    a = types.SimpleNamespace(product="I", side="long", lots=1, stop=0.0, target=0.0,
                              manual=False, symbol="RU2701.DCE")
    assert m.cmd_open(a) == 2


def test_close_requires_symbol_or_all(monkeypatch):
    m = load()
    monkeypatch.setenv("M2_GATE_PAPER", "1")
    assert m.cmd_close(types.SimpleNamespace(product="I", symbol="", reason="test")) == 2
    assert m.cmd_close(types.SimpleNamespace(product="I", symbol="RU2701.DCE", reason="test")) == 2
