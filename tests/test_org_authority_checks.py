"""O4-A authority checks: challenger, risk and compliance can actually say no.

Every deny rule is tested with a positive control in the same file, so a check
that fires on everything (or nothing) cannot pass:

* challenger objections (macro regime, negative events, risk state) and the
  rule that an LLM's free-text objection is preserved but never a veto;
* risk: missing/abstain plan, side, risk state, deterministic challenge, data
  health, concentration and yesterday's daily return;
* compliance: missing/abstain plan, side, account, six-digit symbol and T+1
  availability;
* ``sizer.account_metrics`` as the single NAV implementation (cash + valued
  holdings, with an unvalued holding failing closed to ``nav=None``).

All fixtures are temp DBs. No production DB, network, LLM or real order is
touched.
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from src.agent import (agent_registry as reg, artifacts, blackboard,
                       decision_ledger as dl, org_handlers, pit_snapshot as ps,
                       risk_state, sizer)

DATE = "2026-12-01"
NOW = "2026-12-01T00:00:00+00:00"
DID = "dec-o4a"


# ------------------------------------------------------------------ setup ---

def _setup(tmp_path, *, cash=100000.0, positions=(), snapshots=()):
    """Control + market DBs with one agent_paper portfolio (id 3)."""
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    for module in (dl, ps, reg, risk_state, artifacts, blackboard):
        module.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)

    m = sqlite3.connect(tmp_path / "m.db")
    m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL,
      initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER, avg_cost REAL,
      current_price REAL, market_value REAL);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, executed_at TEXT, quantity INTEGER);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, cash REAL, positions_value REAL, daily_pnl REAL,
      cumulative_pnl REAL, daily_return REAL, cumulative_return REAL,
      num_positions INTEGER, num_trades_today INTEGER,
      PRIMARY KEY(portfolio_id, date));
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL);
    INSERT INTO stock_daily VALUES('600000', '2026-11-28', 10.0);
    """)
    m.execute("INSERT INTO sim_portfolios VALUES(3,'agent_paper',?,100000.0)",
              (cash,))
    for i, p in enumerate(positions, start=1):
        m.execute(
            "INSERT INTO sim_positions VALUES(?,3,?,?,?,?,?,?)",
            (i, p["symbol"], p["total_qty"],
             p.get("available_qty", p["total_qty"]), p.get("avg_cost"),
             p.get("current_price"), p.get("market_value")))
    for date, daily_return in snapshots:
        m.execute(
            "INSERT INTO sim_daily_snapshots(portfolio_id,date,daily_return)"
            " VALUES(3,?,?)", (date, daily_return))
    m.commit()
    return c, m


def _msg(mid, agent):
    return {"message_id": mid, "trade_date": DATE, "from_agent": "chair",
            "to_agent": agent, "kind": "request", "correlation_id": DID,
            "deadline_ts": NOW, "as_of": NOW, "source_event_ids": [],
            "payload": {}}


def _handlers(c, m, *, proposal, critique=None, account="agent_paper"):
    def llm(task, ctx):
        if task == "propose":
            return dict(proposal)
        if task == "critique":
            return dict(critique) if critique is not None else {"objection": None}
        return {}

    return org_handlers.Wave1Handlers(c, m, llm_fn=llm, account=account)


def _payload(c, aid):
    return json.loads(c.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?", (aid,)
    ).fetchone()["payload_json"])


def _details(payload):
    return [check["detail"] for check in payload.get("checks", [])]


def _event_count(c, event_type):
    return c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type=?",
                     (event_type,)).fetchone()[0]


def _run(c, m, *, proposal, critique=None, account="agent_paper",
         regime=None, sentiment=None):
    """PM -> (optional regime/event artifacts) -> challenger -> risk -> compliance."""
    h = _handlers(c, m, proposal=proposal, critique=critique, account=account)
    h.portfolio_manager(_msg("m-pm", "portfolio_manager"))
    if regime is not None:
        h._emit(_msg("m-regime", "macro_analyst"), "macro_analyst", "RegimeState",
                {"regime": regime, "confidence": 0.8}, "regime")
    if sentiment is not None:
        h._emit(_msg("m-event", "event_analyst"), "event_analyst", "EventDigest",
                {"sentiment": sentiment, "events": []}, "event_digest")
    critique_id = h.challenger(_msg("m-ch", "challenger"))
    risk_id = h.risk_officer(_msg("m-risk", "risk_officer"))
    compliance_id = h.compliance_officer(_msg("m-comp", "compliance_officer"))
    return h, critique_id, risk_id, compliance_id


HOLDING = {"symbol": "600000", "total_qty": 1000, "available_qty": 800,
           "market_value": 0.0}


def _install_unreadable_risk_state(c):
    """Store a value that is not a valid ``RiskState``.

    The real schema's CHECK constraint rejects it, so recreate the table
    without the CHECK -- the point is ``RiskState("BOGUS")`` raising
    ``ValueError`` inside ``get_state`` on an otherwise-readable row.
    """
    c.execute("DROP TABLE agent_risk_state")
    c.execute(
        "CREATE TABLE agent_risk_state(account TEXT PRIMARY KEY,"
        " state TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',"
        " changed_by TEXT NOT NULL DEFAULT '', changed_at TEXT NOT NULL)")
    c.execute("INSERT INTO agent_risk_state(account,state,changed_at) VALUES(?,?,?)",
              ("agent_paper", "BOGUS", NOW))
    c.commit()


# --------------------------------------------------------- positive control --

def test_positive_control_approves_and_records_every_skip(tmp_path):
    c, m = _setup(tmp_path, positions=[HOLDING])
    _, critique_id, risk_id, compliance_id = _run(
        c, m, proposal={"symbol": "600000", "side": "BUY"})

    critique = _payload(c, critique_id)
    assert critique["deterministic_objections"] == []
    assert "skipped:no_regime" in _details(critique)
    assert "skipped:no_event_digest" in _details(critique)

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "approve"
    assert risk["decision_id"] == DID
    assert "skipped:no_data_health" in _details(risk)
    assert "skipped:no_history" in _details(risk)
    assert "weight=0.0000" in _details(risk)

    compliance = _payload(c, compliance_id)
    assert compliance["verdict"] == "approve"


def test_llm_free_text_objection_is_preserved_but_never_a_veto(tmp_path):
    c, m = _setup(tmp_path, positions=[HOLDING])
    _, critique_id, risk_id, _ = _run(
        c, m, proposal={"symbol": "600000", "side": "BUY"},
        critique={"objection": "too confident", "marker": "from_llm"})

    critique = _payload(c, critique_id)
    # The LLM's own keys survive ...
    assert critique["objection"] == "too confident"
    assert critique["marker"] == "from_llm"
    # ... but a free-text objection is not a deterministic one.
    assert critique["deterministic_objections"] == []
    assert _payload(c, risk_id)["verdict"] == "approve"


# ------------------------------------------------------------- plan shape ---

def test_missing_plan_denies_both_authorities(tmp_path):
    c, m = _setup(tmp_path)
    h = _handlers(c, m, proposal={})

    risk = _payload(c, h.risk_officer(_msg("m-risk", "risk_officer")))
    compliance = _payload(c, h.compliance_officer(_msg("m-comp", "compliance_officer")))

    assert (risk["verdict"], risk["reason"]) == ("deny", "missing_plan")
    assert (compliance["verdict"], compliance["reason"]) == ("deny", "missing_plan")


def test_abstain_approves_both_authorities(tmp_path):
    c, m = _setup(tmp_path)
    h = _handlers(c, m, proposal={"abstain": True, "reason": "no_proposal"})
    h.portfolio_manager(_msg("m-pm", "portfolio_manager"))

    risk = _payload(c, h.risk_officer(_msg("m-risk", "risk_officer")))
    compliance = _payload(c, h.compliance_officer(_msg("m-comp", "compliance_officer")))

    assert risk["verdict"] == "approve" and "plan:abstain" in _details(risk)
    assert compliance["verdict"] == "approve"
    assert "plan:abstain" in _details(compliance)


@pytest.mark.parametrize("proposal", [
    {"symbol": "600000"},                       # side missing
    {"symbol": "600000", "side": "HOLD"},       # side invalid
])
def test_invalid_side_denies_both_authorities(tmp_path, proposal):
    c, m = _setup(tmp_path, positions=[HOLDING])
    _, _, risk_id, compliance_id = _run(c, m, proposal=proposal)

    assert _payload(c, risk_id)["reason"] == "side_invalid"
    assert _payload(c, compliance_id)["reason"] == "side_invalid"


# --------------------------------------------------------------- challenger --

def test_risk_off_regime_objection_denies_the_buy_and_blocks_execution(tmp_path):
    c, m = _setup(tmp_path, positions=[HOLDING])
    h, critique_id, risk_id, _ = _run(
        c, m, proposal={"symbol": "600000", "side": "BUY"}, regime="risk_off")

    critique = _payload(c, critique_id)
    assert critique["deterministic_objections"] == ["buy_against_risk_off"]
    assert critique["objection"] == "buy_against_risk_off"

    risk = _payload(c, risk_id)
    assert (risk["verdict"], risk["reason"]) == (
        "deny", "challenger:buy_against_risk_off")

    report = _payload(c, h.execution_trader(_msg("m-exec", "execution_trader")))
    assert report == {"success": False, "reason": "risk_veto",
                      "account": "agent_paper"}
    assert _event_count(c, "OrderSubmitted") == 0


def test_negative_event_sentiment_objection_denies_the_buy(tmp_path):
    c, m = _setup(tmp_path, positions=[HOLDING])
    _, critique_id, risk_id, _ = _run(
        c, m, proposal={"symbol": "600000", "side": "BUY"}, sentiment=-0.8)

    assert _payload(c, critique_id)["deterministic_objections"] == [
        "buy_into_negative_events"]
    assert _payload(c, risk_id)["reason"] == "challenger:buy_into_negative_events"


@pytest.mark.parametrize("sentiment", [-0.4, 0.0, 0.6])
def test_sentiment_above_the_line_does_not_object(tmp_path, sentiment):
    c, m = _setup(tmp_path, positions=[HOLDING])
    _, critique_id, risk_id, _ = _run(
        c, m, proposal={"symbol": "600000", "side": "BUY"}, sentiment=sentiment)

    assert _payload(c, critique_id)["deterministic_objections"] == []
    assert _payload(c, risk_id)["verdict"] == "approve"


def test_challenger_does_not_object_to_a_sell_against_a_bad_macro(tmp_path):
    """The veto is a BUY-only gate; a de-risking SELL must pass."""
    c, m = _setup(tmp_path, positions=[
        {"symbol": "000001", "total_qty": 500, "available_qty": 500,
         "market_value": 0.0}])
    _, critique_id, risk_id, compliance_id = _run(
        c, m, proposal={"symbol": "000001", "side": "SELL"},
        regime="risk_off", sentiment=-0.8)

    critique = _payload(c, critique_id)
    assert critique["deterministic_objections"] == []
    assert _payload(c, risk_id)["verdict"] == "approve"
    assert _payload(c, compliance_id)["verdict"] == "approve"


def test_unknown_regime_is_skipped_not_an_objection(tmp_path):
    c, m = _setup(tmp_path, positions=[HOLDING])
    _, critique_id, risk_id, _ = _run(
        c, m, proposal={"symbol": "600000", "side": "BUY"}, regime="unknown")

    critique = _payload(c, critique_id)
    assert critique["deterministic_objections"] == []
    assert "skipped:no_regime" in _details(critique)
    assert _payload(c, risk_id)["verdict"] == "approve"


@pytest.mark.parametrize("critique_payload", [
    None,                              # challenger died before writing anything
    {"objection": "too confident"},    # readable but old-shaped (no codes)
])
def test_risk_recomputes_objections_when_the_critique_is_missing(
        tmp_path, critique_payload):
    """A dead-lettered/stale challenger must not hide a deterministic veto."""
    c, m = _setup(tmp_path, positions=[HOLDING])
    h = _handlers(c, m, proposal={"symbol": "600000", "side": "BUY"})
    h.portfolio_manager(_msg("m-pm", "portfolio_manager"))
    h._emit(_msg("m-regime", "macro_analyst"), "macro_analyst", "RegimeState",
            {"regime": "risk_off", "confidence": 0.8}, "regime")
    if critique_payload is not None:
        h._emit(_msg("m-ch", "challenger"), "challenger", "Critique",
                dict(critique_payload), "critique")
        assert blackboard.get(c, DATE, "critique")  # stale but present
    else:
        assert blackboard.get(c, DATE, "critique") is None

    risk = _payload(c, h.risk_officer(_msg("m-risk", "risk_officer")))

    assert (risk["verdict"], risk["reason"]) == (
        "deny", "challenger:buy_against_risk_off")
    challenger_check = next(
        chk for chk in risk["checks"] if chk["name"] == "challenger")
    assert challenger_check["detail"].startswith("recomputed;")


# -------------------------------------------------------------- risk state ---

def test_reduce_only_objection_and_veto(tmp_path):
    c, m = _setup(tmp_path, positions=[HOLDING])
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY, "test", "test")

    _, critique_id, risk_id, _ = _run(
        c, m, proposal={"symbol": "600000", "side": "BUY"})

    assert _payload(c, critique_id)["deterministic_objections"] == [
        "buy_under_risk_restriction"]
    risk = _payload(c, risk_id)
    assert (risk["verdict"], risk["reason"]) == ("deny", "risk_state:reduce_only")


def test_unreadable_risk_state_denies_a_buy(tmp_path):
    """An invalid stored enum is unknown exposure risk: fail closed on a BUY."""
    c, m = _setup(tmp_path, positions=[HOLDING])
    _install_unreadable_risk_state(c)

    _, critique_id, risk_id, _ = _run(
        c, m, proposal={"symbol": "600000", "side": "BUY"})

    critique = _payload(c, critique_id)
    assert critique["deterministic_objections"] == ["buy_under_risk_restriction"]
    check = next(chk for chk in critique["checks"] if chk["name"] == "risk_state")
    assert check["detail"] == "unreadable"

    risk = _payload(c, risk_id)
    assert (risk["verdict"], risk["reason"]) == (
        "deny", "risk_state:unreadable")


def test_unreadable_risk_state_is_a_gap_for_a_sell(tmp_path):
    """A de-risking SELL is never blocked; the unreadable state is recorded."""
    c, m = _setup(tmp_path, positions=[
        {"symbol": "000001", "total_qty": 500, "available_qty": 500,
         "market_value": 0.0}])
    _install_unreadable_risk_state(c)

    _, critique_id, risk_id, compliance_id = _run(
        c, m, proposal={"symbol": "000001", "side": "SELL"})

    critique = _payload(c, critique_id)
    assert critique["deterministic_objections"] == []
    check = next(chk for chk in critique["checks"] if chk["name"] == "risk_state")
    assert check["detail"] == "unreadable"

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "approve"
    assert "skipped:unreadable" in _details(risk)
    assert _payload(c, compliance_id)["verdict"] == "approve"


# ------------------------------------------------------------ data health ----

@pytest.mark.parametrize("payload,expected,detail", [
    ({"ok": True}, "approve", "ok=true"),
    ({"ok": False}, "deny", "ok=False"),
    ({}, "approve", "skipped:no_data_health"),   # no boolean ``ok`` at all
])
def test_data_health_requires_a_boolean_ok(tmp_path, payload, expected, detail):
    """Only a real boolean decides; a malformed report is an honest gap."""
    c, m = _setup(tmp_path, positions=[HOLDING])
    h = _handlers(c, m, proposal={"symbol": "600000", "side": "BUY"})
    h._emit(_msg("m-data", "data_steward"), "data_steward",
            "DataHealthReport", dict(payload), "data_health")
    h.portfolio_manager(_msg("m-pm", "portfolio_manager"))
    h.challenger(_msg("m-ch", "challenger"))
    risk = _payload(c, h.risk_officer(_msg("m-risk", "risk_officer")))

    assert risk["verdict"] == expected
    assert detail in _details(risk)
    if expected == "deny":
        assert risk["reason"] == "data_health"


# ----------------------------------------------------------- concentration ---

@pytest.mark.parametrize("cash,market_value,expected", [
    (90000.0, 10000.0, "approve"),   # weight 0.10
    (75000.0, 25000.0, "deny"),      # weight 0.25 -- the boundary is inclusive
    (70000.0, 30000.0, "deny"),      # weight 0.30
])
def test_concentration_limit(tmp_path, cash, market_value, expected):
    c, m = _setup(tmp_path, cash=cash, positions=[
        {"symbol": "600000", "total_qty": 1000, "available_qty": 800,
         "market_value": market_value}])
    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == expected
    if expected == "deny":
        assert risk["reason"].startswith("concentration:")


# ---------------------------------------------------- industry concentration --

def _industries(m, mapping: dict[str, str]) -> None:
    m.execute("CREATE TABLE stocks(code TEXT PRIMARY KEY, industry_sw_l1 TEXT)")
    m.executemany("INSERT INTO stocks VALUES(?,?)", sorted(mapping.items()))
    m.commit()


def _three_banks():
    """60% of NAV in one industry, each name below the 25% single-name gate."""
    return [{"symbol": code, "total_qty": 2000, "market_value": 20000.0}
            for code in ("000001", "000002", "000003")]


def test_industry_concentration_denies_a_new_name_in_a_crowded_sector(tmp_path):
    """Three 20% bank names + a 10% bank buy = 70% -> deny.

    The single-name gate is blind here: the *target* is unheld (weight 0.0),
    so only the projected industry sum can catch it.
    """
    c, m = _setup(tmp_path, cash=40000.0, positions=_three_banks())
    _industries(m, {"000001": "银行", "000002": "银行", "000003": "银行",
                    "600000": "银行"})

    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "deny"
    assert risk["reason"] == "industry_concentration:银行:70.0%"
    check = next(chk for chk in risk["checks"]
                 if chk["name"] == "industry_concentration")
    assert "projected_weight=0.7000" in check["detail"]


def test_industry_concentration_does_not_deny_another_sector(tmp_path):
    """Same crowded book, but the buy is in 电子: projected 10% -> approve.

    Without this control a gate that simply denied whenever any sector was
    crowded would pass the deny test above.
    """
    c, m = _setup(tmp_path, cash=40000.0, positions=_three_banks())
    _industries(m, {"000001": "银行", "000002": "银行", "000003": "银行",
                    "600000": "电子"})

    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "approve"
    check = next(chk for chk in risk["checks"]
                 if chk["name"] == "industry_concentration")
    assert "industry=电子" in check["detail"]
    assert "projected_weight=0.1000" in check["detail"]


@pytest.mark.parametrize("cash,market_value,expected", [
    (80100.0, 19900.0, "approve"),   # projected 29.9%
    (80000.0, 20000.0, "deny"),      # projected 30.0% -- inclusive boundary
])
def test_industry_boundary_is_inclusive(tmp_path, cash, market_value, expected):
    c, m = _setup(tmp_path, cash=cash, positions=[
        {"symbol": "000001", "total_qty": 1000, "market_value": market_value}])
    _industries(m, {"000001": "银行", "600000": "银行"})

    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == expected
    if expected == "deny":
        assert risk["reason"] == "industry_concentration:银行:30.0%"


def test_industry_gate_skips_an_unmapped_target_visibly(tmp_path):
    """No sector for the target: exempt, but the check says so."""
    c, m = _setup(tmp_path, cash=40000.0, positions=_three_banks())
    _industries(m, {"000001": "银行", "000002": "银行", "000003": "银行"})

    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "approve"
    assert "skipped:industry_unknown_for_target" in _details(risk)


def test_industry_gate_skips_without_a_stocks_sector_column(tmp_path):
    """No ``stocks.industry_sw_l1``: the gate cannot judge and records it."""
    c, m = _setup(tmp_path, cash=40000.0, positions=_three_banks())

    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "approve"
    assert "skipped:unknown_industry_schema" in _details(risk)


def test_industry_gate_never_denies_when_the_sizer_would_not_buy(tmp_path):
    """A crowded sector plus no spendable cash is not a risk deny.

    The gate projects the order the sizer would place; when the sizer sizes
    zero (here the 20% cash floor binds), there is no exposure to add.
    """
    c, m = _setup(tmp_path, cash=10000.0, positions=_three_banks())
    _industries(m, {"000001": "银行", "000002": "银行", "000003": "银行",
                    "600000": "银行"})

    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "approve"
    assert "skipped:size=cash_floor" in _details(risk)


# -------------------------------------------------------------- daily loss ---

@pytest.mark.parametrize("daily_return,expected", [
    (-0.01, "approve"),
    (-0.03, "deny"),                 # the boundary is inclusive
    (-0.05, "deny"),
])
def test_daily_loss_limit(tmp_path, daily_return, expected):
    c, m = _setup(tmp_path, positions=[HOLDING],
                  snapshots=[("2026-11-30", daily_return)])
    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == expected
    if expected == "deny":
        assert risk["reason"].startswith("daily_loss:")


def test_daily_loss_ignores_today_and_future_snapshots(tmp_path):
    """Only ``date < trade_date`` counts: today's row is not "yesterday"."""
    c, m = _setup(tmp_path, positions=[HOLDING],
                  snapshots=[("2026-12-01", -0.09), ("2026-12-02", -0.09)])
    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "approve"
    assert "skipped:no_history" in _details(risk)


def test_daily_loss_null_latest_row_does_not_fall_back(tmp_path):
    """A NULL newest day is a data gap, not yesterday's older losing return."""
    c, m = _setup(tmp_path, positions=[HOLDING],
                  snapshots=[("2026-11-28", -0.05), ("2026-11-30", None)])
    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "approve"          # -5% was not used
    assert "skipped:no_history" in _details(risk)


def test_daily_loss_latest_valid_row_wins_over_older_null(tmp_path):
    c, m = _setup(tmp_path, positions=[HOLDING],
                  snapshots=[("2026-11-28", None), ("2026-11-30", -0.05)])
    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "deny"
    assert risk["reason"].startswith("daily_loss:")


@pytest.mark.parametrize("market_value,detail,expected", [
    # The snapshot writer values a NULL market_value as 0, so its -5% is not
    # trustworthy: skip the gate instead of reading an understated loss.
    (None, "skipped:unpriced_snapshot", "approve"),
    # Positive control: the same -5% snapshot with every holding priced denies.
    (5000.0, "daily_return=-0.0500", "deny"),
])
def test_daily_loss_skips_an_unpriced_snapshot(
        tmp_path, market_value, detail, expected):
    c, m = _setup(tmp_path, positions=[
        {"symbol": "600000", "total_qty": 1000, "available_qty": 800,
         "current_price": 10.0, "avg_cost": 10.0,
         "market_value": market_value}],
        snapshots=[("2026-11-30", -0.05)])
    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == expected
    if expected == "deny":
        assert risk["reason"].startswith("daily_loss:")
    assert detail in _details(risk)


# ------------------------------------------------------- compliance: T+1 ----

@pytest.mark.parametrize("available_qty,expected", [
    (0, "deny"),
    (500, "approve"),
])
def test_sell_requires_t_plus_one_available_shares(tmp_path, available_qty, expected):
    c, m = _setup(tmp_path, positions=[
        {"symbol": "000001", "total_qty": 500, "available_qty": available_qty,
         "market_value": 0.0}])
    _, _, risk_id, compliance_id = _run(
        c, m, proposal={"symbol": "000001", "side": "SELL"})

    assert _payload(c, risk_id)["verdict"] == "approve"  # risk never blocks a SELL
    compliance = _payload(c, compliance_id)
    assert compliance["verdict"] == expected
    if expected == "deny":
        assert compliance["reason"] == "t1_unavailable"


def test_compliance_labels_a_none_metrics_as_skipped_no_nav(tmp_path):
    """An unvaluable holding is a NAV gap for T+1 too, not a schema gap."""
    c, m = _setup(tmp_path, positions=[
        {"symbol": "000001", "total_qty": 500, "available_qty": 500,
         "market_value": 0.0},
        {"symbol": "600519", "total_qty": 1000},  # no value, no price
    ])
    _, _, risk_id, compliance_id = _run(
        c, m, proposal={"symbol": "000001", "side": "SELL"})

    assert _payload(c, risk_id)["verdict"] == "approve"
    compliance = _payload(c, compliance_id)
    assert compliance["verdict"] == "approve"       # a gap is never a deny
    assert "skipped:no_nav" in _details(compliance)
    assert "skipped:unknown_schema" not in _details(compliance)


def test_compliance_labels_an_unreadable_portfolio_schema(tmp_path):
    c, m = _setup(tmp_path, positions=[
        {"symbol": "000001", "total_qty": 500, "available_qty": 500,
         "market_value": 0.0}])
    m.execute("ALTER TABLE sim_portfolios DROP COLUMN cash")
    m.commit()
    _, _, _, compliance_id = _run(
        c, m, proposal={"symbol": "000001", "side": "SELL"})

    compliance = _payload(c, compliance_id)
    assert compliance["verdict"] == "approve"
    assert "skipped:unknown_schema" in _details(compliance)
    assert "skipped:no_nav" not in _details(compliance)


# --------------------------------------------------- compliance: account ----

@pytest.mark.parametrize("account,expected", [
    ("agent_paper", "approve"),
    ("portfolio_2", "deny"),
])
def test_only_the_paper_account_is_authorized(tmp_path, account, expected):
    c, m = _setup(tmp_path, positions=[HOLDING])
    _, _, _, compliance_id = _run(
        c, m, proposal={"symbol": "600000", "side": "BUY"}, account=account)

    compliance = _payload(c, compliance_id)
    assert compliance["verdict"] == expected
    if expected == "deny":
        assert compliance["reason"] == "account_not_authorized"


# ---------------------------------------------------- compliance: symbol ----

@pytest.mark.parametrize("symbol", ["60000", "6000000", "ABCDEF", "60000A"])
def test_compliance_rejects_a_malformed_symbol(tmp_path, symbol):
    c, m = _setup(tmp_path, positions=[HOLDING])
    _, _, risk_id, compliance_id = _run(
        c, m, proposal={"symbol": symbol, "side": "BUY"})

    # Risk does not own the symbol format; compliance does.
    assert _payload(c, risk_id)["verdict"] == "approve"
    compliance = _payload(c, compliance_id)
    assert (compliance["verdict"], compliance["reason"]) == ("deny", "symbol_invalid")


# ------------------------------------------------------------- account_metrics

def test_account_metrics_is_the_single_nav_source(tmp_path):
    c, m = _setup(tmp_path, cash=70000.0, positions=[
        {"symbol": "600000", "total_qty": 1000, "available_qty": 800,
         "market_value": 30000.0}])

    metrics = sizer.account_metrics(c, m, "agent_paper")

    # Independently computed from the fixture: NAV = cash + valued holding.
    assert metrics["portfolio_id"] == 3
    assert metrics["cash"] == 70000.0
    assert metrics["nav"] == 100000.0
    assert metrics["unvalued"] == 0
    position = metrics["positions"][0]
    assert (position["symbol"], position["qty"], position["available_qty"]) == (
        "600000", 1000, 800)
    assert position["market_value"] == 30000.0
    assert position["weight"] == 0.30
    assert position["price"] is None  # neither current_price nor avg_cost


def test_account_metrics_unvalued_holding_returns_none_like_nav(tmp_path):
    """Same fail-closed answer as ``_nav``: never a NAV that omits a holding."""
    c, m = _setup(tmp_path, cash=50000.0, positions=[
        {"symbol": "600519", "total_qty": 1000}])  # no value, no price

    assert sizer.account_metrics(c, m, "agent_paper") is None
    assert sizer._nav(m, 3, 50000.0) is None


def test_risk_labels_a_none_metrics_as_skipped_no_nav(tmp_path):
    """An unvaluable holding is a NAV gap, not an unknown schema."""
    c, m = _setup(tmp_path, cash=50000.0, positions=[
        {"symbol": "600519", "total_qty": 1000}])  # no value, no price
    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "approve"          # a gap is never a deny
    assert "skipped:no_nav" in _details(risk)
    assert "skipped:unknown_schema" not in _details(risk)


def test_risk_labels_an_unreadable_portfolio_schema_as_unknown_schema(tmp_path):
    c, m = _setup(tmp_path, positions=[HOLDING])
    m.execute("ALTER TABLE sim_portfolios DROP COLUMN cash")
    m.commit()
    _, _, risk_id, _ = _run(c, m, proposal={"symbol": "600000", "side": "BUY"})

    risk = _payload(c, risk_id)
    assert risk["verdict"] == "approve"
    assert "skipped:unknown_schema" in _details(risk)
    assert "skipped:no_nav" not in _details(risk)
