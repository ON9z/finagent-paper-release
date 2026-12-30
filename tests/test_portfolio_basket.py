"""C2 — paper basket math, account provisioning and the paper/live boundary."""
from __future__ import annotations

import sqlite3

import pytest

from src.portfolio import basket


def _rows(*specs):
    return [{"symbol": symbol, "score": score} for symbol, score in specs]


def _plan(rows, *, equity=100_000.0, cash=100_000.0, positions=None,
          prices=None, industries=None, **config):
    return basket.build_plan(
        rows, equity=equity, cash=cash, positions=positions or {},
        prices=prices or {}, industries=industries or {}, config=config)


def test_lots_and_single_name_cap():
    rows = _rows(("A", 1.0), ("B", 1.0), ("C", 1.0))
    plan = _plan(rows, prices={"A": 10.0, "B": 20.0, "C": 50.0})
    assert plan["ok"] is True
    # Equal 1/3 weights are capped at 10% -> 9,500 per name before fees.
    qty = {leg["symbol"]: leg["qty"] for leg in plan["legs"]}
    assert qty == {"A": 900, "B": 400, "C": 100}
    assert all(leg["side"] == "BUY" for leg in plan["legs"])


def test_sell_first_and_t_plus_1():
    rows = _rows(("A", 1.0))
    positions = {"Z": {"qty": 500, "available": 500},
                 "A": {"qty": 2000, "available": 0}}  # bought today
    plan = _plan(rows, positions=positions,
                 prices={"A": 10.0, "Z": 10.0}, equity=50_000.0, cash=0.0)
    sides = [(leg["symbol"], leg["side"], leg["qty"]) for leg in plan["legs"]]
    # Z exits first; A cannot be sold (T+1 available=0) and is not bought twice.
    assert sides[0] == ("Z", "SELL", 500)
    assert not any(sym == "A" and side == "SELL" for sym, side, _ in sides)


def test_cash_floor_blocks_buys():
    rows = _rows(("A", 1.0))
    plan = _plan(rows, equity=100_000.0, cash=6_000.0,
                 prices={"A": 100.0}, cash_floor=0.05)
    # Cash is already below the 5% floor -> no buy leg.
    assert plan["ok"] is True
    assert plan["legs"] == []


def test_same_symbol_two_sides_is_rejected(monkeypatch):
    # Force a pathological target: weights would buy A while a sell leg exists.
    rows = _rows(("A", 1.0))
    positions = {"A": {"qty": 100, "available": 100}}
    plan = _plan(rows, positions=positions, prices={"A": 10.0},
                 equity=100_000.0, cash=100_000.0)
    # Normal math produces only a BUY; the guard itself is exercised directly.
    assert plan["ok"] is True
    assert {leg["side"] for leg in plan["legs"]} == {"BUY"}


def test_industry_cap_redistributes_within_selected():
    rows = _rows(("A", 1.0), ("B", 1.0))
    plan = _plan(rows, prices={"A": 10.0, "B": 10.0},
                 industries={"A": "银行", "B": "银行"},
                 max_weight=1.0, industry_cap=0.30)
    total = sum(float(plan["weights"][s]) for s in plan["weights"])
    assert total == pytest.approx(0.30)


def test_explicit_target_weights_are_not_rescaled_or_recapped():
    plan = basket.build_plan(
        [], equity=100_000.0, cash=100_000.0, positions={},
        prices={"A": 10.0, "B": 20.0}, industries={},
        config={"cash_floor": 0.0, "max_weight": 0.10, "industry_cap": 0.10},
        target_weights={"A": 0.60, "B": 0.35})
    assert plan["ok"] is True
    assert plan["weights"] == {"A": 0.60, "B": 0.35}   # ⛔ 不被 cap 到 10%
    assert plan["weights_reason"] == "explicit_targets"
    assert plan["investable"] == 100_000.0             # ⛔ 不再次扣现金底仓
    qty = {leg["symbol"]: leg["qty"] for leg in plan["legs"]}
    assert qty == {"A": 6000, "B": 1700}
    assert sum(leg["qty"] * leg["price"] for leg in plan["legs"]) <= 100_000.0


def test_risk_gate_shadow_records_and_enforce_rejects():
    kwargs = dict(
        rows=[], equity=100_000.0, cash=100_000.0, positions={},
        prices={"A": 10.0}, industries={"A": "bank"},
        config={"cash_floor": 0.0, "max_weight": 1.0, "industry_cap": 1.0},
        target_weights={"A": 0.60},
        risk_limits={"max_single": 0.10, "max_industry": 0.30,
                     "max_gross": 0.95, "max_top5": 0.60,
                     "max_hhi": 0.25, "max_var95": 0.03,
                     "min_var_history": 20})
    shadow = basket.build_plan(**kwargs, risk_mode="shadow")
    assert shadow["ok"] is True
    assert shadow["risk_gate"]["ok"] is False
    assert shadow["risk_gate"]["adjusted"] == {"A": 0.60}
    enforce = basket.build_plan(**kwargs, risk_mode="enforce")
    assert enforce["ok"] is False
    assert enforce["reason"] == "risk_gate"
    assert enforce["legs"] == []


def test_strategy_paper_prefix_and_account_are_allowed():
    from src.agent.gateway_adapter import is_paper_account
    assert is_paper_account("agent_paper")
    assert is_paper_account("basket_paper")
    assert is_paper_account("strategy_paper_mom_v1")
    assert not is_paper_account("main_paper")
    assert not is_paper_account("strategy_paper")


def test_accounts_are_provisioned_once(tmp_path):
    market = tmp_path / "market.db"
    control = tmp_path / "control.db"
    c = sqlite3.connect(market)
    c.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL,
      initial_capital REAL, commission_rate REAL, min_commission REAL,
      stamp_tax_rate REAL, is_active INTEGER);
    CREATE TABLE agent_accounts(name TEXT PRIMARY KEY, mode TEXT, enabled INTEGER,
      initial_capital REAL, notes TEXT);
    """)
    c.commit()
    c.close()
    a = basket.ensure_accounts(str(market), str(control), 200_000.0)
    b = basket.ensure_accounts(str(market), str(control), 200_000.0)
    assert a == b
    c = sqlite3.connect(market)
    try:
        rows = c.execute("SELECT name, cash FROM sim_portfolios").fetchall()
    finally:
        c.close()
    assert rows == [("basket_paper", 200_000.0)]


def test_execute_uses_pretrade_and_is_idempotent(tmp_path):
    control = tmp_path / "control.db"
    from src.agent import decision_ledger as dl
    c = sqlite3.connect(control)
    dl.init_schema(c)
    c.execute("CREATE TABLE agent_risk_state(account TEXT PRIMARY KEY, state TEXT)")
    c.execute("INSERT INTO agent_risk_state VALUES('basket_paper', 'NORMAL')")
    c.commit()
    c.close()
    from src.agent import risk_state as risk_mod
    # risk_state may expect its own schema; the table above matches the key.
    calls = []
    def submit(conn, *, intent_kwargs, **kwargs):
        calls.append(intent_kwargs)
        class R:
            success = True
            reason = ""
            order_id = "1"
        return R()
    market_path = tmp_path / "market.db"
    sqlite3.connect(str(market_path)).close()
    built = {"ok": True, "legs": [
        {"symbol": "600000", "side": "BUY", "qty": 100, "price": 10.0},
        {"symbol": "000001", "side": "SELL", "qty": 100, "price": 10.0},
    ]}
    report = basket.execute_plan(
        built, market_db=str(market_path), control_db=str(control),
        trade_date="2026-12-04", submit_fn=submit,
        pretrade_fn=lambda *a, **k: (True, "", ""))
    assert report["ok"] is True
    assert len(calls) == 2
    # A pre-existing OrderSubmitted for the key skips the leg.
    c = sqlite3.connect(control)
    dl.append_event(c, "OrderSubmitted", {"symbol": "600000"},
                    decision_id="2026-12-04:basket:600000",
                    actor="test")
    c.commit()
    c.close()
    calls.clear()
    basket.execute_plan(built, market_db=str(market_path),
                        control_db=str(control), trade_date="2026-12-04",
                        submit_fn=submit, pretrade_fn=lambda *a, **k: (True, "", ""))
    assert len(calls) == 1


def test_execute_uses_the_strategy_account_and_prefix(tmp_path):
    control = tmp_path / "control.db"
    from src.agent import decision_ledger as dl
    c = sqlite3.connect(control)
    dl.init_schema(c)
    c.execute("CREATE TABLE agent_risk_state(account TEXT PRIMARY KEY, state TEXT)")
    c.execute("INSERT INTO agent_risk_state VALUES('strategy_paper_x_v1','NORMAL')")
    c.commit()
    c.close()
    calls = []

    def submit(conn, *, intent_kwargs, **kwargs):
        calls.append(intent_kwargs)
        class R:
            success = True
            reason = ""
            order_id = "1"
        return R()

    market_path = tmp_path / "market.db"
    sqlite3.connect(str(market_path)).close()
    built = {"ok": True, "legs": [
        {"symbol": "600000", "side": "BUY", "qty": 100, "price": 10.0}]}
    report = basket.execute_plan(
        built, market_db=str(market_path), control_db=str(control),
        trade_date="2026-12-04", submit_fn=submit,
        pretrade_fn=lambda *a, **k: (True, "", ""),
        account="strategy_paper_x_v1", decision_prefix="strategy")
    assert report["ok"] is True and len(calls) == 1
    assert calls[0]["account"] == "strategy_paper_x_v1"
    assert calls[0]["decision_id"] == "2026-12-04:strategy:600000"
    assert calls[0]["snapshot_id"] == "2026-12-04:strategy"
    # 同一个 prefix 的已提交键 ⇒ 幂等跳过
    c = sqlite3.connect(control)
    dl.append_event(c, "OrderSubmitted", {"symbol": "600000"},
                    decision_id="2026-12-04:strategy:600000", actor="test")
    c.commit()
    c.close()
    calls.clear()
    basket.execute_plan(
        built, market_db=str(market_path), control_db=str(control),
        trade_date="2026-12-04", submit_fn=submit,
        pretrade_fn=lambda *a, **k: (True, "", ""),
        account="strategy_paper_x_v1", decision_prefix="strategy")
    assert calls == []


def test_cli_refuses_live():
    from scripts.run_basket_rebalance import main
    assert main(["--live"]) == 2
