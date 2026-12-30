"""C7: deterministic exits run before the LLM in the portfolio manager.

The agent must actually sell. ``portfolio_manager`` scans the account's
``sim_positions`` for T+1-sellable holdings and, when a rule fires, proposes a
full-available SELL instead of calling ``llm_fn``. Each rule is pinned with a
hand-computed case, and the guards keep the assertions from being vacuous:

* each rule fires only on the correct side of its line (just-above/just-below
  cases must fall back to the LLM, so a rule that fires on everything fails);
* priority (stop > trailing > take > time) and the tie-break (most negative
  return, then symbol) are observable in the chosen symbol;
* ``available_qty == 0`` (T+1 locked) is never sold and a missing/non-positive
  price is skipped rather than treated as a return;
* the PM artifact is an ordinary ``DecisionProposal`` -- the whole Wave 1
  decision chain (PM -> challenger -> risk -> compliance -> execution) reaches
  the gateway, submits the SELL and is rejected by the ShadowBroker
  (``shadow_no_execution``), with 0 orders when no rule fires;
* the exit decision uses the stable ``{date}:exit:{symbol}`` key, so a retry
  appends exactly one ``DecisionProposed``.

All fixtures are temp DBs with pinned clocks. No production DB, network, LLM
or real order is touched.
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from src.agent import (agent_registry as reg, artifacts, blackboard,
                       decision_ledger as dl, org_handlers, pit_snapshot as ps,
                       risk_state)

DATE = "2026-12-01"
NOW = "2026-12-01T14:45:00+00:00"


# ------------------------------------------------------------------ setup ---

def _position(symbol, **overrides):
    position = {
        "symbol": symbol,
        "total_qty": 1000,
        "available_qty": 437,   # deliberately not a round lot
        "avg_cost": 10.0,
        "current_price": 10.2,
        "holding_days": 2,
        "peak_price": 10.2,
    }
    position.update(overrides)
    return position


def _setup(tmp_path, positions=(), quotes=None):
    """Control + market DBs with one ``agent_paper`` portfolio (id 3).

    The market schema is the production column set so the exit scan, the
    compliance T+1 read and execution's pretrade/valuation reads all see real
    columns. ``quotes`` maps symbol -> ``(close, pre_close, limit_up,
    limit_down)``; symbols without an entry get a flat 10.0 quote.
    """
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    for module in (dl, ps, reg, risk_state, artifacts, blackboard):
        module.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)

    m = sqlite3.connect(tmp_path / "m.db")
    m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT,
      cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty REAL, available_qty REAL, avg_cost REAL,
      current_price REAL, market_value REAL, unrealized_pnl REAL,
      realized_pnl REAL, total_dividend REAL, holding_days INTEGER,
      peak_price REAL);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, executed_at TEXT, quantity INTEGER);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, cash REAL, positions_value REAL, daily_pnl REAL,
      cumulative_pnl REAL, daily_return REAL, cumulative_return REAL,
      num_positions INTEGER, num_trades_today INTEGER,
      PRIMARY KEY(portfolio_id, date));
    CREATE TABLE stock_daily(code TEXT, date TEXT, open REAL, high REAL,
      low REAL, close REAL, pre_close REAL, volume INTEGER, amount REAL,
      limit_up REAL, limit_down REAL);
    CREATE TABLE stocks(code TEXT PRIMARY KEY, name TEXT, market TEXT,
      is_st INTEGER);
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 100000.0, 100000.0);
    """)
    quote_map = dict(quotes or {})
    for index, position in enumerate(positions, start=1):
        symbol = position["symbol"]
        # Default the daily close to the position's own price so the rule cases
        # stay hand-computable; a test that wants to prove the daily close wins
        # over a stale stored price passes an explicit ``quotes`` entry.
        default_close = position["current_price"]
        close, pre_close, limit_up, limit_down = quote_map.get(
            symbol, (default_close, 10.0, 11.0, 9.0))
        m.execute(
            "INSERT INTO stock_daily VALUES(?, '2026-11-30', ?, ?, ?, ?, ?,"
            " 1000000, 1.0e7, ?, ?)",
            (symbol, close, close, close, close, pre_close, limit_up,
             limit_down))
        m.execute("INSERT OR IGNORE INTO stocks VALUES(?, ?, 'SH', 0)",
                  (symbol, f"NAME{symbol}"))
        qty = float(position["total_qty"])
        price = position["current_price"]
        value = qty * price if price is not None else None
        m.execute(
            "INSERT INTO sim_positions VALUES(?, 3, ?, ?, ?, ?, ?, ?, 0.0,"
            " 0.0, 0.0, ?, ?)",
            (index, symbol, qty, float(position["available_qty"]),
             position["avg_cost"], price, value,
             position["holding_days"], position["peak_price"]))
    m.commit()
    now = dl.utc_now()
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    return c, m, sid


def _msg(mid, agent, did):
    return {"message_id": mid, "trade_date": DATE, "from_agent": "chair",
            "to_agent": agent, "kind": "request", "correlation_id": did,
            "deadline_ts": NOW, "as_of": NOW, "source_event_ids": [],
            "payload": {}}


def _llm(proposal=None):
    calls = []

    def fn(task, ctx):
        calls.append(task)
        if task == "propose":
            return dict(proposal) if proposal is not None else {"abstain": True,
                                                                "reason": "flat"}
        return {"objection": None}
    fn.calls = calls
    return fn


def _boom_llm(task, ctx):
    raise AssertionError("the LLM must not be called when an exit fires")


def _no_propose_llm(task, ctx):
    """The PM's LLM must not run; the challenger's critique may."""
    if task == "propose":
        raise AssertionError("the LLM proposal must not run when an exit fires")
    return {"objection": None}


def _plan(c):
    aid = blackboard.get(c, DATE, "portfolio_plan")
    assert aid
    return json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?",
        (aid,)).fetchone()["payload_json"])


def _events(c, event_type):
    return [json.loads(row["payload_json"]) for row in c.execute(
        "SELECT payload_json FROM agent_events WHERE event_type=?"
        " ORDER BY event_id", (event_type,))]


def _decisions(c, decision_id):
    return [row for row in c.execute(
        "SELECT payload_json FROM agent_events WHERE event_type="
        "'DecisionProposed' AND decision_id=?", (decision_id,))]


def _run_pm(tmp_path, positions, quotes=None, proposal=None):
    c, m, sid = _setup(tmp_path, positions, quotes)
    llm = _llm(proposal)
    handler = org_handlers.Wave1Handlers(c, m, llm_fn=llm, snapshot_id=sid)
    handler.portfolio_manager(_msg("m-pm", "portfolio_manager", "dec-x"))
    return c, m, sid, llm


# ------------------------------------------------------------ rule cases ----

@pytest.mark.parametrize("current_price,holding_days,peak_price,rule,confidence", [
    # ret = 9.4/10 - 1 = -6.0%  => stop-loss
    (9.4, 2, 10.2, "stop_loss", 0.9),
    # ret = +10%; peak 12 => drawdown 11/12 - 1 = -8.33% => trailing stop
    (11.0, 2, 12.0, "trailing_stop", 0.85),
    # ret = +16% => take-profit (peak == price: no drawdown)
    (11.6, 2, 11.6, "take_profit", 0.8),
    # ret = +2%, no drawdown, held 10 days => time stop
    (10.2, 10, 10.2, "time_stop", 0.7),
])
def test_each_rule_fires_with_a_hand_computed_case(
        tmp_path, current_price, holding_days, peak_price, rule, confidence):
    symbol = "600519"
    c, _, _, llm = _run_pm(
        tmp_path,
        [_position(symbol, current_price=current_price,
                   holding_days=holding_days, peak_price=peak_price)])

    plan = _plan(c)
    assert plan["symbol"] == symbol
    assert plan["side"] == "SELL"
    assert plan["quantity"] == 437          # full available, not a round lot
    assert plan["exit_rule"] == rule
    assert plan["confidence"] == confidence
    assert plan["hypothesis"].startswith(f"exit:{rule}:")
    assert plan["reason"].startswith(f"exit:{rule}:")
    assert llm.calls == [], "a firing rule must pre-empt the LLM"

    decision_id = f"{DATE}:exit:{symbol}"
    rows = _decisions(c, decision_id)
    assert len(rows) == 1
    decision = json.loads(rows[0]["payload_json"])
    assert (decision["account"], decision["symbol"], decision["intent"]) == (
        "agent_paper", symbol, "SELL")
    assert decision["confidence"] == confidence
    assert decision["confidence_source"] == "rule"
    assert decision["trade_date"] == DATE
    assert decision["hypothesis"] == plan["hypothesis"]


@pytest.mark.parametrize("avg_cost,current_price,holding_days,peak_price", [
    (10.0, 9.51, 2, 10.2),   # ret -4.9%: just above the -5% stop line
    (9.0, 9.21, 2, 10.0),    # ret +2.33%; drawdown -7.9% (above -8%)
    (10.0, 11.49, 2, 11.49),  # ret +14.9%: just below the +15% take line
    (10.0, 10.2, 9, 10.2),   # held 9 days: below the 10-day time line
])
def test_no_rule_fires_just_short_of_its_line(
        tmp_path, avg_cost, current_price, holding_days, peak_price):
    """The negative control for the rule cases: no exit, LLM fallback runs."""
    proposal = {"symbol": "600519", "side": "BUY", "confidence": 0.6}
    c, _, _, llm = _run_pm(
        tmp_path,
        [_position("600519", avg_cost=avg_cost, current_price=current_price,
                   holding_days=holding_days, peak_price=peak_price)],
        proposal=proposal)

    assert _plan(c) == proposal
    assert llm.calls == ["propose"]
    assert _decisions(c, f"{DATE}:exit:600519") == []


# ------------------------------------------------------- priority / order ---

def test_stop_loss_beats_trailing_on_the_same_holding(tmp_path):
    """avg 9.4 / cost 10 = -6%; peak 10.3 => drawdown -8.74%: two rules fire."""
    c, _, _, _ = _run_pm(
        tmp_path, [_position("600519", current_price=9.4, peak_price=10.3)])
    assert _plan(c)["exit_rule"] == "stop_loss"


def test_trailing_stop_beats_take_profit_on_the_same_holding(tmp_path):
    """avg 8 => ret +16.25% (take), peak 10.2 => drawdown -8.82% (trailing)."""
    c, _, _, _ = _run_pm(
        tmp_path, [_position("600519", avg_cost=8.0, current_price=9.3,
                             peak_price=10.2)])
    assert _plan(c)["exit_rule"] == "trailing_stop"


def test_stop_loss_outranks_a_larger_take_profit_on_another_holding(tmp_path):
    """Priority beats magnitude: a -6% stop exits before a +16% take-profit."""
    c, _, _, _ = _run_pm(tmp_path, [
        _position("600001", current_price=11.6, peak_price=11.6),  # take
        _position("600002", current_price=9.4, peak_price=9.4),    # stop
    ])
    plan = _plan(c)
    assert (plan["symbol"], plan["exit_rule"]) == ("600002", "stop_loss")


def test_take_profit_outranks_a_time_stop_on_another_holding(tmp_path):
    c, _, _, _ = _run_pm(tmp_path, [
        _position("600001", current_price=10.2, holding_days=12),  # time
        _position("600002", current_price=11.6, holding_days=2),   # take
    ])
    plan = _plan(c)
    assert (plan["symbol"], plan["exit_rule"]) == ("600002", "take_profit")


def test_tie_break_prefers_the_most_negative_return(tmp_path):
    c, _, _, _ = _run_pm(tmp_path, [
        _position("600001", current_price=9.4, peak_price=9.4),   # -6.0%
        _position("600002", current_price=9.1, peak_price=9.1),   # -9.0%
    ])
    plan = _plan(c)
    assert (plan["symbol"], plan["exit_rule"]) == ("600002", "stop_loss")


def test_tie_break_is_the_symbol_when_returns_are_equal(tmp_path):
    c, _, _, _ = _run_pm(tmp_path, [
        _position("600009", current_price=9.4, peak_price=9.4),
        _position("600001", current_price=9.4, peak_price=9.4),
    ])
    assert _plan(c)["symbol"] == "600001"


# ------------------------------------------------------- skips / fallbacks ---

def test_t_plus_one_locked_holding_is_not_sold(tmp_path):
    """available_qty 0 means today's buy cannot be sold; the LLM runs."""
    proposal = {"symbol": "600519", "side": "BUY", "confidence": 0.6}
    c, _, _, llm = _run_pm(
        tmp_path,
        [_position("600519", current_price=9.0, peak_price=9.0,
                   available_qty=0)],
        proposal=proposal)
    assert _plan(c) == proposal
    assert llm.calls == ["propose"]
    assert _decisions(c, f"{DATE}:exit:600519") == []


@pytest.mark.parametrize("avg_cost,current_price", [
    (0.0, 9.0),      # unmeasurable cost
    (-1.0, 9.0),     # negative cost
    (10.0, 0.0),     # unmeasurable current price
    (10.0, -9.0),    # negative current price
    (10.0, None),    # NULL current price
    (None, 9.0),     # NULL cost
])
def test_unmeasurable_price_is_skipped(tmp_path, avg_cost, current_price):
    proposal = {"symbol": "600519", "side": "BUY", "confidence": 0.6}
    c, m, _, llm = _run_pm(
        tmp_path,
        [_position("600519", avg_cost=avg_cost, current_price=current_price,
                   peak_price=9.0)],
        proposal=proposal)
    assert _plan(c) == proposal
    assert llm.calls == ["propose"]
    assert _decisions(c, f"{DATE}:exit:600519") == []


def test_a_symbol_without_an_exit_schema_column_falls_back_to_the_llm(tmp_path):
    """A minimal ``sim_positions`` cannot measure a return: no exit, no crash."""
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    for module in (dl, ps, reg, risk_state, artifacts, blackboard):
        module.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)
    m = sqlite3.connect(tmp_path / "m.db")
    m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty REAL, available_qty REAL, market_value REAL);
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 100000.0);
    INSERT INTO sim_positions VALUES(1, 3, '600519', 1000, 437, 0.0);
    """)
    m.commit()
    proposal = {"symbol": "600519", "side": "BUY", "confidence": 0.6}
    llm = _llm(proposal)
    handler = org_handlers.Wave1Handlers(c, m, llm_fn=llm)
    handler.portfolio_manager(_msg("m-pm", "portfolio_manager", "dec-x"))
    assert _plan(c) == proposal
    assert llm.calls == ["propose"]


def test_an_absent_holding_column_disables_only_its_own_rule(tmp_path):
    """Without ``peak_price``/``holding_days`` the price rules still fire."""
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    for module in (dl, ps, reg, risk_state, artifacts, blackboard):
        module.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)
    m = sqlite3.connect(tmp_path / "m.db")
    m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty REAL, available_qty REAL, avg_cost REAL,
      current_price REAL, market_value REAL);
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 100000.0);
    INSERT INTO sim_positions VALUES(1, 3, '600519', 1000, 437, 10.0, 9.4, 9400.0);
    """)
    m.commit()
    handler = org_handlers.Wave1Handlers(c, m, llm_fn=_boom_llm)
    handler.portfolio_manager(_msg("m-pm", "portfolio_manager", "dec-x"))
    plan = _plan(c)
    assert (plan["symbol"], plan["exit_rule"], plan["quantity"]) == (
        "600519", "stop_loss", 437)


# -------------------------------------------------- shared helper / price ---

def test_exit_candidate_shape_and_pm_agreement(tmp_path):
    """The public helper returns exactly what the PM turns into its plan."""
    c, m, sid = _setup(
        tmp_path, [_position("600519", current_price=9.4, peak_price=10.2)])
    candidate = org_handlers.exit_candidate(m, "agent_paper", DATE)

    assert {"symbol", "available_qty", "ret", "rule", "confidence",
            "hypothesis"} <= set(candidate)
    assert (candidate["symbol"], candidate["available_qty"],
            candidate["rule"], candidate["confidence"]) == (
        "600519", 437, "stop_loss", 0.9)
    assert candidate["ret"] == pytest.approx(-0.06)
    assert candidate["hypothesis"].startswith("exit:stop_loss:600519:")

    handler = org_handlers.Wave1Handlers(c, m, llm_fn=_boom_llm, snapshot_id=sid)
    handler.portfolio_manager(_msg("m-pm", "portfolio_manager", "dec-x"))
    plan = _plan(c)
    assert (plan["symbol"], plan["exit_rule"], plan["quantity"]) == (
        candidate["symbol"], candidate["rule"], candidate["available_qty"])
    assert plan["hypothesis"] == candidate["hypothesis"]


def test_exit_candidate_schema_and_account_gaps_are_none(tmp_path):
    _, m, _ = _setup(tmp_path, [_position("600519", current_price=9.4)])
    assert org_handlers.exit_candidate(None, "agent_paper", DATE) is None
    assert org_handlers.exit_candidate(m, "not_an_account", DATE) is None


def test_daily_close_supersedes_a_stale_stored_price(tmp_path):
    """A daily close is PIT truth: a stale 11.0 stored price must not hide a
    -6% loss when the day's close is 9.4."""
    _, m, _ = _setup(
        tmp_path,
        [_position("600519", current_price=11.0, peak_price=11.0)],
        quotes={"600519": (9.4, 10.0, 11.0, 9.0)})
    candidate = org_handlers.exit_candidate(m, "agent_paper", DATE)
    assert candidate is not None
    assert (candidate["rule"], candidate["price_source"]) == (
        "stop_loss", "stock_daily")
    assert candidate["price"] == pytest.approx(9.4)
    assert "price=stock_daily@" in candidate["hypothesis"]


def test_daily_close_can_prevent_a_stale_stop(tmp_path):
    """The reverse direction: a stale 9.4 would stop, the fresh 11.6 is a +16%
    take-profit -- the stored price must not decide the rule."""
    _, m, _ = _setup(
        tmp_path,
        [_position("600519", current_price=9.4, peak_price=9.4)],
        quotes={"600519": (11.6, 10.0, 12.7, 9.0)})
    candidate = org_handlers.exit_candidate(m, "agent_paper", DATE)
    assert candidate is not None
    assert (candidate["rule"], candidate["price_source"]) == (
        "take_profit", "stock_daily")
    assert candidate["price"] == pytest.approx(11.6)


def test_stored_price_is_the_fallback_when_no_daily_row_exists(tmp_path):
    _, m, _ = _setup(
        tmp_path, [_position("600519", current_price=9.4, peak_price=9.4)])
    m.execute("DELETE FROM stock_daily WHERE code='600519'")
    m.commit()
    candidate = org_handlers.exit_candidate(m, "agent_paper", DATE)
    assert candidate is not None
    assert (candidate["rule"], candidate["price_source"]) == (
        "stop_loss", "position")
    assert "price=position@" in candidate["hypothesis"]


# ---------------------------------------------------------------- e2e -------

def _run_decision_chain(c, m, sid, decision_id, llm_fn):
    handler = org_handlers.Wave1Handlers(c, m, llm_fn=llm_fn, snapshot_id=sid)
    for agent in ("portfolio_manager", "challenger", "risk_officer",
                  "compliance_officer", "execution_trader"):
        handler.handlers()[agent](_msg(f"m-{agent}", agent, decision_id))
    return handler


def _count(c, event_type):
    return c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type=?",
                     (event_type,)).fetchone()[0]


def test_full_decision_chain_submits_the_stop_loss_sell(tmp_path):
    """The exit plan is a normal plan: it reaches the gateway and is rejected
    by the ShadowBroker (submitted, not filled). The LLM raising proves the
    order is the exit's, not an LLM proposal."""
    symbol = "600519"
    c, m, sid = _setup(
        tmp_path,
        [_position(symbol, current_price=9.4, peak_price=10.2)],
        quotes={symbol: (9.4, 10.0, 11.0, 9.0)})
    decision_id = f"{DATE}:exit:{symbol}"
    _run_decision_chain(c, m, sid, decision_id, _no_propose_llm)

    assert _count(c, "OrderSubmitted") == 1
    assert _count(c, "OrderFilled") == 0
    assert _count(c, "OrderRejected") == 1
    assert _events(c, "OrderRejected")[0]["reason"] == "shadow_no_execution"
    submitted = _events(c, "OrderSubmitted")[0]
    assert (submitted["symbol"], submitted["side"],
            submitted["quantity"]) == (symbol, "SELL", 437)
    assert _events(c, "OrderIntent")[0]["decision_id"] == decision_id
    assert _count(c, "DecisionProposed") == 1

    plan = _plan(c)
    assert (plan["symbol"], plan["side"], plan["exit_rule"]) == (
        symbol, "SELL", "stop_loss")


def test_full_decision_chain_places_no_order_without_an_exit(tmp_path):
    """The bidirectional control: no rule fires => the abstaining LLM yields 0
    orders, so the submitted SELL above is a measurement, not a constant."""
    c, m, sid = _setup(
        tmp_path,
        [_position("600519", current_price=10.2, peak_price=10.2,
                   holding_days=2)],
        quotes={"600519": (10.2, 10.0, 11.0, 9.0)})
    llm = _llm()  # abstains
    _run_decision_chain(c, m, sid, "2026-12-01:decision:execution_trader", llm)

    assert llm.calls == ["propose", "critique"]
    assert _count(c, "DecisionProposed") == 0
    assert _count(c, "OrderSubmitted") == 0
    assert _count(c, "OrderRejected") == 0
    assert _count(c, "OrderFilled") == 0
    assert _plan(c) == {"abstain": True, "reason": "flat"}


# ---------------------------------------------------------- idempotency -----

def test_exit_decision_key_is_stable_across_a_rerun(tmp_path):
    """A retry reuses the artifact and the decision: one DecisionProposed."""
    symbol = "600519"
    c, m, sid = _setup(
        tmp_path, [_position(symbol, current_price=9.4, peak_price=10.2)])
    handler = org_handlers.Wave1Handlers(c, m, llm_fn=_boom_llm,
                                         snapshot_id=sid)
    msg = _msg("m-pm", "portfolio_manager", "dec-x")

    first = handler.portfolio_manager(msg)
    plan_first = _plan(c)
    second = handler.portfolio_manager(msg)

    assert first == second
    assert _plan(c) == plan_first
    assert len(_decisions(c, f"{DATE}:exit:{symbol}")) == 1
    assert _count(c, "EvidenceSnapshot") == 1
    assert _count(c, "Prediction") == 1
