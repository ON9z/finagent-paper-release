"""Wave 1 org handlers: eight deterministic services + injected LLM.

The prescribed test proves every role emits its artifact and that execution
stays in shadow mode. The guard tests below keep those assertions from being
vacuously true:

* ``handlers()`` must cover exactly the eight Wave 1 roles;
* execution must actually reach the OrderGateway (``OrderSubmitted`` == 1) and
  be rejected by the ShadowBroker, not silently skipped;
* settlement must actually write the daily snapshot row;
* the injected ``llm_fn`` output must land in the PM/challenger artifacts;
* every artifact must satisfy the turn contract (tz-aware ``as_of``, explicit
  ``source_event_ids``);
* a broker that *does* fill must produce ``OrderFilled`` == 1, proving that the
  prescribed ``== 0`` is a measurement rather than a constant.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime

import pytest

from src.agent import (agent_registry as reg, artifacts, blackboard,
                       decision_ledger as dl, org_handlers, org_roles,
                       pit_snapshot as ps, proposal_builder as pb, risk_state,
                       shadow_broker)


def _setup(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    # ``artifacts``/``blackboard`` are consumed by the handlers and each module
    # requires its caller to run ``init_schema`` (cf. tests/test_artifacts_contract.py).
    for m in (dl, ps, reg, risk_state, artifacts, blackboard):
        m.init_schema(c)
    reg.seed_defaults(c); reg.set_enabled(c, "agent_paper", True)
    m = sqlite3.connect(tmp_path / "m.db"); m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER, market_value REAL);
    -- symbol/direction are real columns of sim_trades and drive the
    -- new-positions-per-day gate; omitting them would make that gate
    -- unknowable (and now fail closed).
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, executed_at TEXT, quantity INTEGER);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT, total_value REAL,
      cash REAL, positions_value REAL, daily_pnl REAL, cumulative_pnl REAL,
      daily_return REAL, cumulative_return REAL, num_positions INTEGER,
      num_trades_today INTEGER, PRIMARY KEY(portfolio_id,date));
    -- PIT closes for the quantity-less sizing path. 600999 deliberately has no
    -- row (the no-quote case); the previous session's date is used so the
    -- point-in-time bound is exercised, not bypassed.
    -- P2/P3: the pretrade gate and the data-health report both read these
    -- tables, so the fixture carries the real column set (volume / pre_close /
    -- limit_up / limit_down) and a stocks reference row per traded symbol.
    CREATE TABLE stock_daily(code TEXT, date TEXT, open REAL, high REAL,
      low REAL, close REAL, pre_close REAL, volume INTEGER, amount REAL,
      limit_up REAL, limit_down REAL);
    INSERT INTO stock_daily VALUES
      ('000001','2026-11-30',10.0,10.5,9.8,10.0,10.0,1000000,1.0e7,11.0,9.0);
    INSERT INTO stock_daily VALUES
      ('600519','2026-11-30',10.0,10.5,9.8,10.0,10.0,1000000,1.0e7,11.0,9.0);
    CREATE TABLE stocks(code TEXT PRIMARY KEY, name TEXT, market TEXT,
      is_st INTEGER);
    INSERT INTO stocks VALUES('000001','PAYH','SZ',0);
    INSERT INTO stocks VALUES('600000','PFYH','SH',0);
    INSERT INTO stocks VALUES('600519','MT','SH',0);
    INSERT INTO stocks VALUES('600999','ZSZQ','SH',0);
    INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000.0,100000.0);
    INSERT INTO sim_positions VALUES(1,3,'600000',1000,800,0.0);
    -- The distinctive PM proposal sells 000001; a real A-share sell needs
    -- available holdings (risk_state.check_order rejects an oversell even in
    -- NORMAL), so give the account stock in that symbol too.
    INSERT INTO sim_positions VALUES(2,3,'000001',500,500,0.0);
    """)
    m.commit()
    return c, m


def _msg(mid, agent, did, now):
    return {"message_id": mid, "trade_date": "2026-12-01", "from_agent": "chair",
            "to_agent": agent, "kind": "request", "correlation_id": did,
            "deadline_ts": now, "as_of": now, "source_event_ids": [],
            "payload": {}}


def _seed_for(tmp_path, symbol, intent):
    """Prescribed setup plus a registered snapshot and a matching decision.

    The gateway cross-checks the submitted intent against the decision's
    payload, so the decision must name the same symbol/side the plan will.
    """
    c, m = _setup(tmp_path)
    now = dl.utc_now()
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    did = pb.propose(c, account="agent_paper", stage="decision", symbol=symbol,
                     intent=intent, hypothesis="test", confidence=0.6,
                     confidence_source="llm", snapshot_id=sid)
    return c, m, now, sid, did


def _seed(tmp_path):
    """Prescribed setup plus a registered snapshot and a 000001/SELL decision.

    The decision matches ``DISTINCTIVE_PROPOSAL`` (000001 / SELL): a
    600000/BUY decision under a 000001/SELL order would be (correctly)
    rejected by the gateway and the positive execution path could not run.
    """
    return _seed_for(tmp_path, "000001", "SELL")


def _run_all(c, m, now, sid, did, llm_fn=None):
    h = org_handlers.Wave1Handlers(
        c, m, llm_fn=llm_fn or (lambda task, ctx: ctx), snapshot_id=sid)
    for agent, fn in h.handlers().items():
        fn(_msg(f"m-{agent}", agent, did, now))
    return h


def _event_count(c, event_type):
    return c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type=?",
                     (event_type,)).fetchone()[0]


def _events(c, event_type):
    return [json.loads(r["payload_json"]) for r in c.execute(
        "SELECT payload_json FROM agent_events WHERE event_type=? ORDER BY event_id",
        (event_type,))]


# A complete proposal (symbol/side/quantity) that no default could produce.
# With this, "the order came from the PM plan" is observable rather than an
# identity assertion, and ``execution_trader`` has all three required fields.
DISTINCTIVE_PROPOSAL = {"symbol": "000001", "side": "SELL", "quantity": 200}


def _distinctive_llm(task, ctx):
    if task == "propose":
        return dict(DISTINCTIVE_PROPOSAL)
    return {"objection": "too confident", "marker": "from_llm"}


def test_wave1_handlers_emit_all_artifacts(tmp_path):
    c, m = _setup(tmp_path)
    now = dl.utc_now()
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    did = pb.propose(c, account="agent_paper", stage="decision", symbol="600000",
                     intent="BUY", hypothesis="test", confidence=0.6,
                     confidence_source="llm", snapshot_id=sid)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=lambda task, ctx: ctx, snapshot_id=sid)
    for agent, fn in h.handlers().items():
        fn(_msg(f"m-{agent}", agent, did, now))
    types = {r["type"] for r in c.execute("SELECT type FROM agent_artifacts")}
    assert {"DataHealthReport", "DecisionProposal", "Critique", "RiskVerdict",
            "ComplianceVerdict", "ExecutionReport", "Reconciliation",
            "DailyReport"} <= types
    assert c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type='OrderFilled'").fetchone()[0] == 0


# ------------------------------------------------------------------ guards ---

def test_handlers_cover_exactly_the_eight_wave1_roles(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=lambda task, ctx: ctx, snapshot_id=sid)
    handlers = h.handlers()
    assert set(handlers) == set(org_roles.WAVE1_ROLES)
    assert len(handlers) == 8
    assert all(callable(fn) for fn in handlers.values())


def test_execution_reaches_gateway_with_the_injected_pm_plan(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    _run_all(c, m, now, sid, did, llm_fn=_distinctive_llm)

    # Execution must actually walk the gateway, not just emit a report.
    assert _event_count(c, "OrderSubmitted") == 1
    assert _event_count(c, "OrderFilled") == 0
    assert _event_count(c, "OrderRejected") == 1

    rejected = _events(c, "OrderRejected")[0]
    assert rejected["reason"] == "shadow_no_execution"

    # The submitted order is the injected LLM proposal (000001/SELL/200), not
    # the hardcoded fallback (600000/BUY/100): if the blackboard merge never
    # ran, the fallback values would remain and this assertion would fail.
    for event_type in ("OrderIntent", "OrderSubmitted"):
        submitted = _events(c, event_type)[0]
        assert (submitted["symbol"], submitted["side"], submitted["quantity"]) == (
            "000001", "SELL", 200)


def test_blackboard_plan_artifact_is_the_llm_proposal(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))

    aid = blackboard.get(c, "2026-12-01", "portfolio_plan")
    assert aid
    plan = json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?", (aid,)
    ).fetchone()["payload_json"])
    assert plan == DISTINCTIVE_PROPOSAL


def test_execution_fails_closed_when_the_pm_plan_is_absent(tmp_path):
    """Fail closed: no plan means no order, not a default order.

    This is also the bidirectional control for the plan test above: reordering
    ``handlers()`` so execution runs before the PM makes the plan test red and
    lands here (no submit) instead of placing an unintended fallback order.
    """
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    assert blackboard.get(c, "2026-12-01", "portfolio_plan") is None
    # O4-A: both authorities deny a missing plan, so execution fails closed at
    # the (earlier) verdict gate. Still no order -- the plan gate itself is
    # exercised by the incomplete-plan tests below.
    h.risk_officer(_msg("m-risk", "risk_officer", did, now))
    h.compliance_officer(_msg("m-comp", "compliance_officer", did, now))

    # execution_trader before portfolio_manager: the plan does not exist yet.
    aid = h.execution_trader(_msg("m-execution_trader", "execution_trader", did, now))

    assert _event_count(c, "OrderIntent") == 0
    assert _event_count(c, "OrderSubmitted") == 0
    assert _event_count(c, "OrderRejected") == 0
    assert _event_count(c, "OrderFilled") == 0
    report = json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?", (aid,)
    ).fetchone()["payload_json"])
    assert report == {"success": False, "reason": "risk_veto",
                      "account": "agent_paper"}


def test_execution_fails_closed_when_the_plan_artifact_is_dangling(tmp_path):
    """A blackboard id with no artifact row is the same failure, same guard.

    ``blackboard.put`` accepts any id, so this shape is reachable; falling back
    to a default order here would reintroduce the fail-open path. O4-A: the
    authorities read it as an unreadable plan and deny ``missing_plan``, so
    execution reports ``risk_veto`` (still no order).
    """
    c, m, now, sid, did = _seed(tmp_path)
    blackboard.put(c, "2026-12-01", "portfolio_plan", "art-does-not-exist")
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    h.risk_officer(_msg("m-risk", "risk_officer", did, now))
    h.compliance_officer(_msg("m-comp", "compliance_officer", did, now))

    aid = h.execution_trader(_msg("m-execution_trader", "execution_trader", did, now))

    assert _event_count(c, "OrderIntent") == 0
    assert _event_count(c, "OrderSubmitted") == 0
    assert _event_count(c, "OrderFilled") == 0
    report = json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?", (aid,)
    ).fetchone()["payload_json"])
    assert report == {"success": False, "reason": "risk_veto",
                      "account": "agent_paper"}


@pytest.mark.parametrize("partial_proposal,expected_reason,risk_reason", [
    # O4-A: a missing/unreadable plan or side now stops at the (earlier) risk
    # verdict gate; a present-but-bad quantity still reaches the plan gate.
    ({"symbol": "000001"}, "risk_veto", "side_invalid"),   # side missing
    # An *absent* quantity is no longer partial: the deterministic sizer fills
    # it (see test_execution_sizes_a_quantity_less_plan_*). A present-but-bad
    # one still is: a typo'd size must not become a sizer-invented quantity.
    ({"symbol": "000001", "side": "HOLD", "quantity": 100},
     "risk_veto", "side_invalid"),                         # bad side
    ({"symbol": "000001", "side": "SELL", "quantity": 0},
     "incomplete_portfolio_plan", None),                   # non-positive qty
    ({"symbol": "000001", "side": "SELL", "quantity": "200"},
     "incomplete_portfolio_plan", None),                   # wrong qty type
    ({"side": "SELL", "quantity": 100},
     "risk_veto", "missing_plan"),                         # symbol missing
])
def test_execution_fails_closed_on_a_partial_portfolio_plan(
        tmp_path, partial_proposal, expected_reason, risk_reason):
    """No plan merged over defaults: a partial plan places no order at all.

    Before this guard the payload was merged over a hardcoded
    ``600000/BUY/100``, so a plan missing ``side`` became a BUY and a typo'd
    symbol became 600000 -- an unintended order from an incomplete plan.
    O4-A moves the first refusal earlier for a missing plan/side (``risk_veto``
    carrying the risk check's ``missing_plan``/``side_invalid``); the quantity
    cases still exercise the plan gate itself.
    """
    c, m, now, sid, did = _seed(tmp_path)

    def partial_llm(task, ctx):
        if task == "propose":
            return dict(partial_proposal)
        return {"objection": None}

    h = org_handlers.Wave1Handlers(c, m, llm_fn=partial_llm, snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    h.risk_officer(_msg("m-risk", "risk_officer", did, now))
    h.compliance_officer(_msg("m-comp", "compliance_officer", did, now))
    aid = h.execution_trader(_msg("m-execution_trader", "execution_trader", did, now))

    assert _event_count(c, "OrderIntent") == 0
    assert _event_count(c, "OrderSubmitted") == 0
    assert _event_count(c, "OrderRejected") == 0
    assert _event_count(c, "OrderFilled") == 0
    report = json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?", (aid,)
    ).fetchone()["payload_json"])
    assert report == {"success": False, "reason": expected_reason,
                      "account": "agent_paper"}
    if risk_reason:
        risk = _report(c, blackboard.get(c, "2026-12-01", "risk_verdict"))
        assert (risk["verdict"], risk["reason"]) == ("deny", risk_reason)
        assert risk["checks"][0] == {
            "name": "plan", "ok": False, "detail": risk_reason}


def _proposal_llm(proposal):
    def llm(task, ctx):
        if task == "propose":
            return dict(proposal)
        return {"objection": None}
    return llm


def _run_execution(c, m, now, sid, did, proposal):
    h = org_handlers.Wave1Handlers(
        c, m, llm_fn=_proposal_llm(proposal), snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    h.risk_officer(_msg("m-risk", "risk_officer", did, now))
    h.compliance_officer(_msg("m-comp", "compliance_officer", did, now))
    return h.execution_trader(_msg("m-exec", "execution_trader", did, now))


# The real LLM proposal shape: no quantity (see llm_proposal.PROPOSAL_SCHEMA).
QUANTITY_LESS_BUY = {"symbol": "600519", "side": "BUY", "confidence": 0.6,
                     "hypothesis": "test", "horizon": "T+1"}
QUANTITY_LESS_SELL = {"symbol": "000001", "side": "SELL", "confidence": 0.65,
                      "hypothesis": "test", "horizon": "T+1"}


def test_execution_sizes_a_quantity_less_buy_plan(tmp_path):
    """LLM BUY carries no quantity: the sizer supplies the 10% NAV lot size.

    NAV 100k, price 10 (stock_daily PIT close), no 600519 holding => 10% cap
    is 10k, so 1000 shares. The price comes from the DB, proving the handler
    resolves it rather than inventing one.
    """
    c, m, now, sid, did = _seed_for(tmp_path, "600519", "BUY")
    aid = _run_execution(c, m, now, sid, did, QUANTITY_LESS_BUY)

    assert _event_count(c, "OrderSubmitted") == 1
    assert _event_count(c, "OrderFilled") == 0
    submitted = _events(c, "OrderSubmitted")[0]
    assert (submitted["symbol"], submitted["side"],
            submitted["quantity"]) == ("600519", "BUY", 1000)
    assert _events(c, "OrderRejected")[0]["reason"] == "shadow_no_execution"
    assert _report(c, aid) == {"success": False, "reason": "shadow_no_execution",
                               "account": "agent_paper"}


def test_execution_sizes_a_quantity_less_sell_plan(tmp_path):
    """LLM SELL: the sizer sells the full available holding (500), not a default."""
    c, m, now, sid, did = _seed(tmp_path)  # 000001 holds 500 available
    aid = _run_execution(c, m, now, sid, did, QUANTITY_LESS_SELL)

    assert _event_count(c, "OrderSubmitted") == 1
    submitted = _events(c, "OrderSubmitted")[0]
    assert (submitted["symbol"], submitted["side"],
            submitted["quantity"]) == ("000001", "SELL", 500)
    assert _report(c, aid) == {"success": False, "reason": "shadow_no_execution",
                               "account": "agent_paper"}


def test_execution_caps_an_explicit_quantity(tmp_path):
    """A plan's own quantity is a ceiling: 5000 at price 10/NAV 100k => 1000."""
    c, m, now, sid, did = _seed_for(tmp_path, "600519", "BUY")
    proposal = {"symbol": "600519", "side": "BUY", "quantity": 5000,
                "confidence": 0.6, "hypothesis": "test", "horizon": "T+1"}
    aid = _run_execution(c, m, now, sid, did, proposal)

    assert _event_count(c, "OrderSubmitted") == 1
    submitted = _events(c, "OrderSubmitted")[0]
    assert (submitted["symbol"], submitted["side"],
            submitted["quantity"]) == ("600519", "BUY", 1000)
    assert _report(c, aid) == {"success": False, "reason": "shadow_no_execution",
                               "account": "agent_paper"}


@pytest.mark.parametrize("price_key", ["price", "limit_price"])
def test_execution_uses_the_plan_price_override(tmp_path, price_key):
    """A plan price of 9 must win over the stock_daily close of 10.

    P2: the override also has to sit inside the ±10% band (9.0 is the floor),
    so the fixture's close of 10 cannot be used. NAV 100k / 9 => 1100 shares;
    the DB close would give 1000.
    """
    c, m, now, sid, did = _seed_for(tmp_path, "600519", "BUY")
    proposal = dict(QUANTITY_LESS_BUY, **{price_key: 9.0})
    _run_execution(c, m, now, sid, did, proposal)

    assert _event_count(c, "OrderSubmitted") == 1
    assert _events(c, "OrderSubmitted")[0]["quantity"] == 1100


def test_execution_fails_closed_when_an_explicit_buy_has_no_quote(tmp_path):
    """The caps cannot be checked without a quote: explicit size fails closed.

    P2 moved the refusal earlier: with no price and no row the pretrade gate
    reports ``pretrade:no_quote`` before the sizer would have said
    ``zero_size:no_price``. Still no order.
    """
    c, m, now, sid, did = _seed_for(tmp_path, "600999", "BUY")
    proposal = {"symbol": "600999", "side": "BUY", "quantity": 100,
                "confidence": 0.6, "hypothesis": "test", "horizon": "T+1"}
    aid = _run_execution(c, m, now, sid, did, proposal)

    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid) == {"success": False, "reason": "pretrade:no_quote",
                               "detail": "no stock_daily row on/before 2026-12-01",
                               "account": "agent_paper"}


def test_execution_applies_the_new_positions_gate(tmp_path):
    """Three new symbols bought today block a fourth through execution_trader."""
    c, m, now, sid, did = _seed_for(tmp_path, "600519", "BUY")
    for i, symbol in enumerate(("600036", "601318", "000002"), start=1):
        m.execute(
            "INSERT INTO sim_trades(id,portfolio_id,symbol,direction,"
            "executed_at,quantity) VALUES(?,3,?,'BUY',?,100)",
            (i, symbol, "2026-12-01 09:35:00"))
    m.commit()

    aid = _run_execution(c, m, now, sid, did, QUANTITY_LESS_BUY)

    assert _event_count(c, "OrderIntent") == 0
    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid) == {"success": False,
                               "reason": "zero_size:max_new_positions",
                               "account": "agent_paper"}


def test_execution_fails_closed_when_the_positions_schema_is_unknown(tmp_path):
    c, m, now, sid, did = _seed_for(tmp_path, "600519", "BUY")
    m.execute("ALTER TABLE sim_trades DROP COLUMN direction")
    m.execute("ALTER TABLE sim_trades DROP COLUMN symbol")
    m.commit()

    aid = _run_execution(c, m, now, sid, did, QUANTITY_LESS_BUY)

    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid) == {"success": False,
                               "reason": "zero_size:unknown_positions_schema",
                               "account": "agent_paper"}


def _add_symbol(m, symbol, *, name="PFYH", is_st=0, close=10.0,
                pre_close=10.0, volume=1000000, limit_up=None,
                limit_down=None, date="2026-11-30"):
    m.execute("INSERT INTO stocks VALUES(?,?,'SH',?)", (symbol, name, is_st))
    m.execute(
        "INSERT INTO stock_daily(code,date,close,pre_close,volume,limit_up,"
        "limit_down) VALUES(?, ?, ?, ?, ?, ?, ?)",
        (symbol, date, close, pre_close, volume, limit_up, limit_down))
    m.commit()


def test_execution_refuses_an_st_buy_with_no_order(tmp_path):
    """P2: an ST target is refused deterministically, before the gateway."""
    c, m, now, sid, did = _seed_for(tmp_path, "600001", "BUY")
    _add_symbol(m, "600001", name="ST TEST", is_st=1)

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": "600001", "side": "BUY", "quantity": 100})

    assert _event_count(c, "OrderIntent") == 0
    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid)["reason"] == "pretrade:st_buy_forbidden"


def test_execution_refuses_a_limit_up_locked_buy_with_no_order(tmp_path):
    """The close is already at limit_up: a BUY cannot get filled there."""
    c, m, now, sid, did = _seed_for(tmp_path, "600002", "BUY")
    # The lock is judged against a quote dated the trade date itself.
    _add_symbol(m, "600002", close=11.0, pre_close=10.0, limit_up=11.0,
                limit_down=9.0, date="2026-12-01")

    aid = _run_execution(c, m, now, sid, did,
                         {"symbol": "600002", "side": "BUY", "quantity": 100,
                          "price": 11.0})

    assert _event_count(c, "OrderIntent") == 0
    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid)["reason"] == "pretrade:limit_up_locked"


def test_execution_reports_no_quote_without_a_price_row(tmp_path):
    """No plan price and no close for the symbol: fail closed, place nothing.

    This is the bidirectional control for the two sizing tests above: the
    fixture's price rows cover 000001/600519 only, so 600999 must stay
    unsized rather than borrow another symbol's close. P2 refuses it at the
    pretrade gate (``pretrade:no_quote``) before sizing is even attempted.
    """
    c, m, now, sid, did = _seed_for(tmp_path, "600999", "BUY")
    proposal = {"symbol": "600999", "side": "BUY", "confidence": 0.6,
                "hypothesis": "test", "horizon": "T+1"}
    aid = _run_execution(c, m, now, sid, did, proposal)

    assert _event_count(c, "OrderIntent") == 0
    assert _event_count(c, "OrderSubmitted") == 0
    assert _event_count(c, "OrderRejected") == 0
    assert _report(c, aid)["reason"] == "pretrade:no_quote"


def test_settlement_writes_the_daily_snapshot_row(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=lambda task, ctx: ctx, snapshot_id=sid)
    h.settlement_officer(_msg("m-settlement", "settlement_officer", did, now))

    row = m.execute(
        "SELECT total_value, cash, num_positions FROM sim_daily_snapshots"
        " WHERE portfolio_id=3 AND date='2026-12-01'").fetchone()
    assert row is not None
    assert row["total_value"] == 100000.0
    assert row["cash"] == 100000.0
    assert row["num_positions"] == 2  # 600000 + 000001 (see _setup)


def test_injected_llm_content_lands_in_artifacts(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    calls = []

    def fake_llm(task, ctx):
        calls.append(task)
        if task == "propose":
            return {"symbol": "000001", "side": "SELL", "marker": "from_llm"}
        return {"objection": "too confident", "marker": "from_llm"}

    h = org_handlers.Wave1Handlers(c, m, llm_fn=fake_llm, snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    h.challenger(_msg("m-ch", "challenger", did, now))

    assert calls == ["propose", "critique"]
    pm = json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE type='DecisionProposal'"
    ).fetchone()["payload_json"])
    ch = json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE type='Critique'"
    ).fetchone()["payload_json"])
    assert pm["marker"] == "from_llm" and pm["symbol"] == "000001"
    assert ch["marker"] == "from_llm" and ch["objection"] == "too confident"


def test_artifacts_satisfy_the_turn_contract(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    _run_all(c, m, now, sid, did)

    rows = c.execute(
        "SELECT agent_id, type, payload_json, evidence_refs_json, as_of,"
        " source_event_ids_json FROM agent_artifacts").fetchall()
    assert len(rows) == 8  # exactly one artifact per role, no silent extras
    for r in rows:
        assert isinstance(json.loads(r["payload_json"]), dict)
        assert json.loads(r["evidence_refs_json"]) == [sid]
        assert json.loads(r["source_event_ids_json"]) == [f"m-{r['agent_id']}"]
        assert datetime.fromisoformat(r["as_of"]).tzinfo is not None


# ------------------------------------------------------- verdict gate -------

def _report(c, aid):
    return json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?", (aid,)
    ).fetchone()["payload_json"])


def test_risk_and_compliance_verdicts_land_on_the_blackboard(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)

    # O4-A: the authorities deny a missing plan, so publish the valid plan
    # (000001/SELL/200) first; the deny-without-plan case lives in
    # tests/test_org_authority_checks.py.
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    h.risk_officer(_msg("m-risk", "risk_officer", did, now))
    h.compliance_officer(_msg("m-comp", "compliance_officer", did, now))

    for key, artifact_type in (("risk_verdict", "RiskVerdict"),
                               ("compliance_verdict", "ComplianceVerdict")):
        aid = blackboard.get(c, "2026-12-01", key)
        assert aid, f"{key} was not published to the blackboard"
        payload = _report(c, aid)
        assert payload["verdict"] == "approve"
        # Verdicts are decision-scoped, not just trade-date-scoped.
        assert payload["decision_id"] == did
        assert payload["snapshot_id"] == sid
        assert c.execute(
            "SELECT type FROM agent_artifacts WHERE artifact_id=?", (aid,)
        ).fetchone()["type"] == artifact_type


def test_verdicts_use_the_shared_message_payload_decision_id(tmp_path):
    """Sidecar shape: per-step correlation_id, one shared payload decision_id."""
    c, m, now, sid, did = _seed(tmp_path)

    def step_msg(mid, agent, correlation):
        msg = _msg(mid, agent, correlation, now)
        msg["payload"] = {"decision_id": did}
        return msg

    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    h.portfolio_manager(step_msg("m-pm", "portfolio_manager", "step-pm"))
    h.risk_officer(step_msg("m-risk", "risk_officer", "step-risk"))
    h.compliance_officer(step_msg("m-comp", "compliance_officer", "step-comp"))
    aid = h.execution_trader(step_msg("m-exec", "execution_trader", "step-exec"))

    assert _event_count(c, "OrderSubmitted") == 1
    risk = _report(c, blackboard.get(c, "2026-12-01", "risk_verdict"))
    assert risk["decision_id"] == did
    assert risk["symbol"] == "000001"  # read from the PM plan


def test_execution_rejects_a_risk_verdict_for_a_different_decision(tmp_path):
    """Same trade date, same approve verdict -- but a different decision id."""
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    h._emit(_msg("m-risk", "risk_officer", "other-decision", now), "risk_officer",
            "RiskVerdict",
            {"verdict": "approve", "decision_id": "other-decision"},
            "risk_verdict")
    h.compliance_officer(_msg("m-comp", "compliance_officer", did, now))

    aid = h.execution_trader(_msg("m-exec", "execution_trader", did, now))

    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid) == {"success": False, "reason": "risk_veto",
                               "account": "agent_paper"}


def test_execution_rejects_a_compliance_verdict_for_a_different_decision(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    h.risk_officer(_msg("m-risk", "risk_officer", did, now))
    h._emit(_msg("m-comp", "compliance_officer", "other-decision", now),
            "compliance_officer", "ComplianceVerdict",
            {"verdict": "approve", "decision_id": "other-decision"},
            "compliance_verdict")

    aid = h.execution_trader(_msg("m-exec", "execution_trader", did, now))

    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid) == {"success": False, "reason": "compliance_veto",
                               "account": "agent_paper"}


def test_a_wrong_type_artifact_does_not_count_as_a_verdict(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    # An approve-shaped Critique under the risk_verdict key must not authorise.
    h._emit(_msg("m-risk", "risk_officer", did, now), "risk_officer", "Critique",
            {"verdict": "approve", "decision_id": did}, "risk_verdict")
    h.compliance_officer(_msg("m-comp", "compliance_officer", did, now))

    aid = h.execution_trader(_msg("m-exec", "execution_trader", did, now))

    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid) == {"success": False, "reason": "missing_risk_verdict",
                               "account": "agent_paper"}


def test_execution_requires_both_approvals_before_submitting(tmp_path):
    """approve/approve is the positive control for the four veto cases below."""
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    h.risk_officer(_msg("m-risk", "risk_officer", did, now))
    h.compliance_officer(_msg("m-comp", "compliance_officer", did, now))

    aid = h.execution_trader(_msg("m-exec", "execution_trader", did, now))

    # Reaching the gateway is the proof both verdicts passed; the ShadowBroker
    # then rejects execution, so the report records that rejection.
    assert _event_count(c, "OrderSubmitted") == 1
    assert _report(c, aid) == {"success": False,
                               "reason": "shadow_no_execution",
                               "account": "agent_paper"}


def test_execution_fails_closed_without_a_risk_verdict(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    # compliance approves, but risk never ran
    h.compliance_officer(_msg("m-comp", "compliance_officer", did, now))

    aid = h.execution_trader(_msg("m-exec", "execution_trader", did, now))

    assert _event_count(c, "OrderIntent") == 0
    assert _event_count(c, "OrderSubmitted") == 0
    assert _event_count(c, "OrderRejected") == 0
    assert _report(c, aid) == {"success": False,
                               "reason": "missing_risk_verdict",
                               "account": "agent_paper"}


def test_execution_fails_closed_on_a_risk_veto(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    h._emit(_msg("m-risk", "risk_officer", did, now), "risk_officer",
            "RiskVerdict", {"verdict": "veto"}, "risk_verdict")
    h.compliance_officer(_msg("m-comp", "compliance_officer", did, now))

    aid = h.execution_trader(_msg("m-exec", "execution_trader", did, now))

    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid) == {"success": False, "reason": "risk_veto",
                               "account": "agent_paper"}


def test_execution_fails_closed_without_a_compliance_verdict(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    h.risk_officer(_msg("m-risk", "risk_officer", did, now))

    aid = h.execution_trader(_msg("m-exec", "execution_trader", did, now))

    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid) == {"success": False,
                               "reason": "missing_compliance_verdict",
                               "account": "agent_paper"}


def test_execution_fails_closed_on_a_compliance_veto(tmp_path):
    c, m, now, sid, did = _seed(tmp_path)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=_distinctive_llm, snapshot_id=sid)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager", did, now))
    h.risk_officer(_msg("m-risk", "risk_officer", did, now))
    h._emit(_msg("m-comp", "compliance_officer", did, now), "compliance_officer",
            "ComplianceVerdict", {"verdict": "veto"}, "compliance_verdict")

    aid = h.execution_trader(_msg("m-exec", "execution_trader", did, now))

    assert _event_count(c, "OrderSubmitted") == 0
    assert _report(c, aid) == {"success": False, "reason": "compliance_veto",
                               "account": "agent_paper"}


def test_order_filled_assertion_is_not_vacuous(tmp_path, monkeypatch):
    """Known-bad sample: a broker that fills must move OrderFilled off zero."""
    def fake_fill(self, **kwargs):
        # Integer id, like a real broker row: the adapter backfills sim_orders.
        return {"success": True, "order_id": "42", "status": "FILLED"}

    monkeypatch.setattr(shadow_broker.ShadowBroker, "place_order", fake_fill)
    c, m, now, sid, did = _seed(tmp_path)
    # A complete plan is required for the order to reach the broker at all.
    _run_all(c, m, now, sid, did, llm_fn=_distinctive_llm)
    assert _event_count(c, "OrderFilled") == 1
