"""Wave 3 agents: deterministic stress test, self-audit, candidate strategy.

Every assertion is paired with a guard against a vacuous pass:

* the stress percentages are hand-computed (100k cash + 50k equity, -10% =>
  5k of 150k) and the ``worst`` scenario is the one with the largest loss;
* an unvaluable holding is disclosed (``unvalued_positions:<k>``) rather than
  silently valued at 0; a missing account or an unvaluable holding is
  ``unknown_nav`` while only an unreadable schema is ``unknown_schema`` -- all
  without raising, and both null in ``positions_valued``/``unvalued``;
* the meta audit is checked twice: once with every problem present (four
  findings, ``ok`` false) and once as a **positive control** where the same
  tables are clean (``findings == []``, ``ok`` true), so "no findings" is a
  measurement and not a constant;
* a missing table is ``unavailable:<table>``, never an all-clear;
* execution reconciliation is checked in both directions (a success report
  with no fill, and a fill with no report, both fire ``orders_unreconciled``),
  with ``success:false`` reports, another account's fill and another trade
  date as negative controls;
* the evolver is checked with a change-producing fixture (one overconfident
  bucket, then ``brier`` over the line) and with ``n = 19`` (no change), so the
  sample floor is exercised in both directions;
* the sidecar flag test proves both directions: ``--no-wave2`` dispatches no
  Wave 3 step and mounts no Wave 3 handler.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime

import pytest

from scripts import agent_org_daily as sidecar
from src.agent import (agent_lessons, agent_registry, artifacts, blackboard,
                       cost_governor, decision_ledger as dl, message_bus as mb,
                       order_gateway, org_chair, org_roles, pit_snapshot,
                       risk_state, wave3_agents)
from src.agent.turn_contract import validate_output

DATE = "2026-12-01"
AS_OF = "2026-12-01T00:00:00+00:00"


# ---------------------------------------------------------------- fixtures ---

def _conn(path):
    c = sqlite3.connect(str(path))
    c.row_factory = sqlite3.Row
    return c


def _control(tmp_path):
    c = _conn(tmp_path / "control.db")
    for module in (dl, artifacts, blackboard, mb, org_chair, cost_governor,
                   agent_lessons):
        module.init_schema(c)
    return c


def _market(tmp_path, *, cash=100000.0, account="agent_paper",
            position_rows=()):
    """Paper portfolio. ``position_rows``: (symbol, qty, price, avg_cost, mv)."""
    c = _conn(tmp_path / "market.db")
    c.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT,
      cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER,
      current_price REAL, avg_cost REAL, market_value REAL);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, executed_at TEXT, quantity INTEGER);
    """)
    if account is not None:
        c.execute("INSERT INTO sim_portfolios VALUES(1,?,?,?)",
                  (account, cash, cash))
    for i, (symbol, qty, price, avg_cost, market_value) in enumerate(
            position_rows, start=1):
        c.execute(
            "INSERT INTO sim_positions(id,portfolio_id,symbol,total_qty,"
            "available_qty,current_price,avg_cost,market_value)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (i, 1, symbol, qty, qty, price, avg_cost, market_value))
    c.commit()
    return c


def _msg(mid, agent, trade_date=DATE):
    return {"message_id": mid, "trade_date": trade_date, "from_agent": "org_chair",
            "to_agent": agent, "kind": "request", "correlation_id": "c-" + mid,
            "deadline_ts": AS_OF, "as_of": AS_OF, "source_event_ids": [],
            "payload": {}}


def _artifact(conn, artifact_type):
    row = conn.execute(
        "SELECT payload_json FROM agent_artifacts WHERE type=?"
        " ORDER BY rowid DESC LIMIT 1", (artifact_type,)).fetchone()
    return json.loads(row[0]) if row else None


def _event_count(conn):
    return conn.execute("SELECT COUNT(*) FROM agent_events").fetchone()[0]


def _agenda_row(c, sync, step_no, agent, status):
    c.execute(
        "INSERT INTO org_agenda(trade_date,sync,step_no,agent,depends_on,status,"
        "updated_at) VALUES(?,?,?,?,?,?,?)",
        (DATE, sync, step_no, agent, "", status, AS_OF))


def _dead_letter(c, message_id):
    now = "2026-12-01T00:00:00+00:00"
    mb.append_message(c, {
        "message_id": message_id, "trade_date": DATE, "from_agent": "org_chair",
        "to_agent": "risk_officer", "kind": "request", "correlation_id": "c",
        "deadline_ts": "2026-12-01T00:10:00+00:00", "as_of": now,
        "source_event_ids": [], "payload": {},
    })
    # Direct projection write: the bus itself dead-letters only after two
    # failed claims, which is the same terminal status this count reads.
    c.execute("UPDATE agent_message_state SET status='failed' WHERE message_id=?",
              (message_id,))
    c.commit()


def _put_learning_report(control, predictions, message_id="learn-1"):
    out = validate_output({
        "agent_id": "learning_officer", "trade_date": DATE,
        "turn_id": message_id,
        "artifacts": [{
            "type": "LearningReport",
            "payload": {"predictions": predictions},
            "evidence_refs": [], "as_of": AS_OF,
            "source_event_ids": [message_id],
        }],
        "messages": [], "abstain": False, "reason": "",
    })
    aid = artifacts.append_artifact(control, message_id, "learning_officer",
                                    out.artifacts[0])
    blackboard.put(control, DATE, "learning_digest", aid)
    return aid


# ----------------------------------------------------------- stress test -----

def test_scenario_stress_prices_three_shocks_off_the_equity_book(tmp_path):
    control = _control(tmp_path)
    market = _market(tmp_path, cash=100000.0,
                     position_rows=[("600000", 5000, 10.0, 10.0, 50000.0)])

    wave3_agents.Wave3Handlers(control, market, trade_date=DATE).scenario_stress(
        _msg("s1", "scenario_stress"))

    report = _artifact(control, "StressReport")
    assert report["ok"] is True
    assert report["positions_valued"] == 1 and report["unvalued"] == 0
    assert report["note"] == ""
    scenarios = {s["name"]: s for s in report["scenarios"]}
    assert set(scenarios) == {"equity_-3pct", "equity_-5pct", "equity_-10pct"}
    # Hand-computed: NAV 150k, a -10% equity shock moves 50k -> -5k.
    assert scenarios["equity_-10pct"]["nav_before"] == pytest.approx(150000.0)
    assert scenarios["equity_-10pct"]["nav_after"] == pytest.approx(145000.0)
    assert scenarios["equity_-10pct"]["loss_pct"] == pytest.approx(5000 / 150000)
    assert scenarios["equity_-3pct"]["loss_pct"] == pytest.approx(1500 / 150000)
    assert scenarios["equity_-5pct"]["loss_pct"] == pytest.approx(2500 / 150000)
    assert report["worst"] == {
        "name": "equity_-10pct", "loss_pct": pytest.approx(5000 / 150000)}
    assert blackboard.get(control, DATE, "stress_report")


def test_scenario_stress_with_zero_equity_is_all_zero_and_deterministic(tmp_path):
    control = _control(tmp_path)
    market = _market(tmp_path, cash=100000.0)  # no holdings

    wave3_agents.Wave3Handlers(control, market, trade_date=DATE).scenario_stress(
        _msg("s1b", "scenario_stress"))

    report = _artifact(control, "StressReport")
    assert report["positions_valued"] == 0
    assert [s["loss_pct"] for s in report["scenarios"]] == [0.0, 0.0, 0.0]
    # Equal losses: the largest shock wins the tie-break, so ``worst`` is
    # stable rather than "whichever scenario happened to be first".
    assert report["worst"]["name"] == "equity_-10pct"


def test_scenario_stress_flags_unvalued_positions(tmp_path, monkeypatch):
    """O4-A returns ``None`` when a holding cannot be valued; the handler must
    still handle the disclosed ``unvalued > 0`` shape the O4-C contract names."""
    control = _control(tmp_path)
    market = _market(tmp_path)

    def fake_metrics(conn, market_conn, account):
        return {"portfolio_id": 1, "nav": 150000.0, "cash": 100000.0,
                "positions": [
                    {"symbol": "600000", "market_value": 50000.0},
                    {"symbol": "000001", "market_value": None},
                ],
                "unvalued": 2}

    monkeypatch.setattr(wave3_agents.sizer, "account_metrics", fake_metrics)

    wave3_agents.Wave3Handlers(control, market, trade_date=DATE).scenario_stress(
        _msg("s2", "scenario_stress"))

    report = _artifact(control, "StressReport")
    assert report["ok"] is False
    assert report["note"] == "unvalued_positions:2"
    assert report["unvalued"] == 2 and report["positions_valued"] == 1
    assert len(report["scenarios"]) == 3


def test_scenario_stress_without_an_account_is_unknown_nav(tmp_path):
    """A readable schema with no account row has no NAV, not a schema gap."""
    control = _control(tmp_path)
    market = _market(tmp_path, account=None)  # no sim_portfolios row

    # Must report, not raise.
    wave3_agents.Wave3Handlers(control, market, trade_date=DATE).scenario_stress(
        _msg("s3", "scenario_stress"))

    report = _artifact(control, "StressReport")
    assert report == {"ok": False, "note": "unknown_nav", "scenarios": [],
                      "positions_valued": None, "unvalued": None}
    assert blackboard.get(control, DATE, "stress_report")


def test_scenario_stress_with_an_unvaluable_holding_is_unknown_nav(tmp_path):
    """O4-A fails closed on an unvaluable holding (never a 0-valued NAV)."""
    control = _control(tmp_path)
    market = _market(tmp_path, position_rows=[
        ("600000", 5000, None, None, None)])

    wave3_agents.Wave3Handlers(control, market, trade_date=DATE).scenario_stress(
        _msg("s4", "scenario_stress"))

    assert _artifact(control, "StressReport") == {
        "ok": False, "note": "unknown_nav", "scenarios": [],
        "positions_valued": None, "unvalued": None}


def test_scenario_stress_with_an_unreadable_schema_is_unknown_schema(tmp_path):
    """Only a schema that cannot be read at all is ``unknown_schema``."""
    control = _control(tmp_path)
    market = _conn(tmp_path / "market.db")
    market.executescript("CREATE TABLE unrelated(id INTEGER)")
    market.commit()

    wave3_agents.Wave3Handlers(control, market, trade_date=DATE).scenario_stress(
        _msg("s5", "scenario_stress"))

    assert _artifact(control, "StressReport") == {
        "ok": False, "note": "unknown_schema", "scenarios": [],
        "positions_valued": None, "unvalued": None}


def test_scenario_stress_without_a_cash_column_is_unknown_schema(tmp_path):
    """NAV needs ``{id, name, cash}`` (same columns as ``sizer._portfolio``)."""
    control = _control(tmp_path)
    market = _conn(tmp_path / "market.db")
    market.executescript(
        "CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT);"
        "INSERT INTO sim_portfolios VALUES(1, 'agent_paper');")
    market.commit()

    wave3_agents.Wave3Handlers(control, market, trade_date=DATE).scenario_stress(
        _msg("s6", "scenario_stress"))

    assert _artifact(control, "StressReport") == {
        "ok": False, "note": "unknown_schema", "scenarios": [],
        "positions_valued": None, "unvalued": None}


def test_scenario_stress_with_non_positive_nav_is_unknown_nav(tmp_path):
    """loss_pct divides by NAV: a 0-NAV account must report, not raise."""
    control = _control(tmp_path)
    market = _market(tmp_path, cash=0.0)  # NAV 0, no holdings

    wave3_agents.Wave3Handlers(control, market, trade_date=DATE).scenario_stress(
        _msg("s-zero", "scenario_stress"))

    # Reaching this assertion at all proves there was no ZeroDivisionError.
    assert _artifact(control, "StressReport") == {
        "ok": False, "note": "unknown_nav", "scenarios": []}


# ------------------------------------------------------------ meta audit -----

def test_meta_audit_reports_all_four_conditions(tmp_path):
    control = _control(tmp_path)
    _agenda_row(control, "preopen", 0, "data_steward", "done")
    _agenda_row(control, "preopen", 1, "macro_analyst", "failed")
    _agenda_row(control, "preopen", 2, "event_analyst", "pending")
    _dead_letter(control, "m-dead")
    risk_state.set_state(control, risk_state.RiskState.REDUCE_ONLY,
                         "test_degrade", actor="test")
    control.commit()

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).meta_auditor(
        _msg("a1", "meta_auditor"))

    report = _artifact(control, "MetaAuditReport")
    assert report["ok"] is False
    assert [f["code"] for f in report["findings"]] == [
        "agenda_failed", "agenda_pending", "dead_letters",
        "risk_state:reduce_only"]
    assert [f["severity"] for f in report["findings"]] == [
        "high", "medium", "high", "high"]
    assert "preopen:macro_analyst" in report["findings"][0]["detail"]
    assert report["counts"] == {
        "agenda_done": 1, "agenda_failed": 1, "agenda_pending": 1,
        "dead_letters": 1, "execution_reports_ok": 0, "order_fills": 0,
        "risk_state": "reduce_only", "cost": "normal"}
    assert blackboard.get(control, DATE, "meta_audit")


def test_meta_audit_clean_day_is_ok_positive_control(tmp_path):
    """Same tables, all clear: findings must actually be empty."""
    control = _control(tmp_path)
    _agenda_row(control, "preopen", 0, "data_steward", "done")
    _agenda_row(control, "night", 0, "learning_officer", "done")
    control.commit()

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).meta_auditor(
        _msg("a2", "meta_auditor"))

    report = _artifact(control, "MetaAuditReport")
    assert report["ok"] is True
    assert report["findings"] == []
    assert report["counts"] == {
        "agenda_done": 2, "agenda_failed": 0, "agenda_pending": 0,
        "dead_letters": 0, "execution_reports_ok": 0, "order_fills": 0,
        "risk_state": "normal", "cost": "normal"}


def test_meta_audit_ignores_its_own_syncs_trailing_steps(tmp_path):
    """A mid-run audit must not report work the night has not reached yet."""
    control = _control(tmp_path)
    _agenda_row(control, "preopen", 0, "data_steward", "done")
    # Pending in an EARLIER sync is real unfinished work and must count.
    _agenda_row(control, "preopen", 1, "macro_analyst", "pending")
    _agenda_row(control, "night", 0, "learning_officer", "done")
    # A failure BEFORE the auditor's own step counts too.
    _agenda_row(control, "night", 1, "ops_governor", "failed")
    # The auditor itself and anything after it (>= own step_no) are not
    # findings: they are just the rest of the night.
    _agenda_row(control, "night", 2, "meta_auditor", "pending")
    _agenda_row(control, "night", 3, "strategy_evolver", "pending")
    _agenda_row(control, "night", 4, "future_step", "pending")
    control.commit()

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).meta_auditor(
        _msg("a-mid", "meta_auditor"))

    report = _artifact(control, "MetaAuditReport")
    assert [f["code"] for f in report["findings"]] == [
        "agenda_failed", "agenda_pending"]
    assert report["findings"][0]["detail"] == "night:ops_governor"
    # Only the preopen pending row counts; steps 2, 3 and 4 are excluded.
    assert report["findings"][1]["detail"] == "pending=1"
    assert report["counts"] == {
        "agenda_done": 2, "agenda_failed": 1, "agenda_pending": 1,
        "dead_letters": 0, "execution_reports_ok": 0, "order_fills": 0,
        "risk_state": "normal", "cost": "normal"}


def test_meta_audit_retry_returns_the_first_report_and_heals_the_pointer(tmp_path):
    """The payload is a DB snapshot: a retry must not re-emit a moved one."""
    control = _control(tmp_path)
    _agenda_row(control, "preopen", 0, "data_steward", "done")
    control.commit()
    auditor = wave3_agents.Wave3Handlers(control, control, trade_date=DATE)
    msg = _msg("a-retry", "meta_auditor")

    first = auditor.meta_auditor(msg)
    # Move the agenda so a recomputed snapshot would differ.
    _agenda_row(control, "preopen", 1, "macro_analyst", "failed")
    control.commit()
    # Drop the pointer so the retry's heal path is actually exercised.
    control.execute(
        "DELETE FROM agent_blackboard WHERE trade_date=? AND key='meta_audit'",
        (DATE,))
    control.commit()

    second = auditor.meta_auditor(msg)

    assert second == first
    assert control.execute(
        "SELECT COUNT(*) FROM agent_artifacts WHERE type='MetaAuditReport'"
    ).fetchone()[0] == 1
    assert blackboard.get(control, DATE, "meta_audit") == first
    # The stored payload is the first turn's snapshot, not the moved agenda.
    payload = _artifact(control, "MetaAuditReport")
    assert payload["counts"]["agenda_failed"] == 0
    assert payload["ok"] is True


def test_meta_audit_flags_a_degraded_cost_governor(tmp_path):
    """The normal fixture would leave the cost branch untested: drive it to
    the documented 80% line (4/5 of the input cap) and require the finding."""
    control = _control(tmp_path)
    cost_governor.reserve(control, DATE, "macro_analyst",
                          est_in=800000, est_out=0)
    assert cost_governor.state(control, DATE) == "degraded"  # guard: the input

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).meta_auditor(
        _msg("a-cost", "meta_auditor"))

    report = _artifact(control, "MetaAuditReport")
    assert [f["code"] for f in report["findings"]] == ["cost:degraded"]
    assert report["findings"][0]["severity"] == "medium"
    assert report["counts"]["cost"] == "degraded"
    assert report["ok"] is False


def test_meta_audit_reads_the_handlers_account_risk_state(tmp_path):
    """``get_state`` takes an account; the audit must read the org's own."""
    control = _control(tmp_path)
    risk_state.set_state(control, risk_state.RiskState.REDUCE_ONLY,
                         "test_degrade", actor="test", account="portfolio_2")
    control.commit()
    assert risk_state.get_state(control, "agent_paper") == \
        risk_state.RiskState.NORMAL

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE,
                               account="portfolio_2").meta_auditor(
        _msg("a-acct", "meta_auditor"))

    report = _artifact(control, "MetaAuditReport")
    assert [f["code"] for f in report["findings"]] == ["risk_state:reduce_only"]
    assert report["counts"]["risk_state"] == "reduce_only"


def _put_execution_report(control, message_id, *, success=True,
                          trade_date=DATE, account=None):
    """An org ``ExecutionReport`` artifact attached to its own message."""
    mb.append_message(control, {
        "message_id": message_id, "trade_date": trade_date,
        "from_agent": "org_chair", "to_agent": "execution_trader",
        "kind": "request", "correlation_id": "c-" + message_id,
        "deadline_ts": "2026-12-01T00:10:00+00:00", "as_of": AS_OF,
        "source_event_ids": [], "payload": {},
    })
    payload = {"success": success,
               "reason": "filled" if success else "risk_veto"}
    if account is not None:
        payload["account"] = account
    out = validate_output({
        "agent_id": "execution_trader", "trade_date": trade_date,
        "turn_id": message_id,
        "artifacts": [{
            "type": "ExecutionReport", "payload": payload,
            "evidence_refs": [], "as_of": AS_OF,
            "source_event_ids": [message_id],
        }],
        "messages": [], "abstain": False, "reason": "",
    })
    return artifacts.append_artifact(control, message_id, "execution_trader",
                                     out.artifacts[0])


def _put_fill(control, key, *, account="agent_paper", trade_date=DATE):
    dl.append_event(control, "OrderFilled", {
        "decision_id": "d-" + key, "account": account, "symbol": "600000",
        "order_id": key, "status": "FILLED", "idempotency_key": key,
    }, decision_id="d-" + key, ts=f"{trade_date}T05:30:00+00:00")


def test_meta_audit_flags_a_success_report_without_a_fill(tmp_path):
    """A success ``ExecutionReport`` promises an execution; the ledger must
    carry the matching ``OrderFilled``."""
    control = _control(tmp_path)
    _put_execution_report(control, "exec-1", success=True)

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).meta_auditor(
        _msg("a-unreconciled", "meta_auditor"))

    report = _artifact(control, "MetaAuditReport")
    assert [f["code"] for f in report["findings"]] == ["orders_unreconciled"]
    assert report["findings"][0]["severity"] == "high"
    assert report["findings"][0]["detail"] == "success_reports=1;fills=0"
    assert report["counts"]["execution_reports_ok"] == 1
    assert report["counts"]["order_fills"] == 0
    assert report["ok"] is False


def test_meta_audit_reconciled_reports_and_fills_are_clean(tmp_path):
    """Two reports and two fills: the same table must produce no finding."""
    control = _control(tmp_path)
    for n in (1, 2):
        _put_execution_report(control, f"exec-{n}", success=True)
        _put_fill(control, f"fill-{n}")

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).meta_auditor(
        _msg("a-reconciled", "meta_auditor"))

    report = _artifact(control, "MetaAuditReport")
    assert report["findings"] == []
    assert report["ok"] is True
    assert report["counts"]["execution_reports_ok"] == 2
    assert report["counts"]["order_fills"] == 2


def test_meta_audit_flags_a_fill_without_a_success_report(tmp_path):
    """The mismatch is symmetric: a fill nobody reported is also a finding."""
    control = _control(tmp_path)
    _put_fill(control, "fill-orphan")

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).meta_auditor(
        _msg("a-orphan", "meta_auditor"))

    report = _artifact(control, "MetaAuditReport")
    assert [f["code"] for f in report["findings"]] == ["orders_unreconciled"]
    assert report["findings"][0]["detail"] == "success_reports=0;fills=1"
    assert report["counts"]["order_fills"] == 1


def test_meta_audit_does_not_count_failed_reports_or_other_accounts(tmp_path):
    """``success:false`` is not an execution, and another account's fill is
    not this org's fill -- neither may create a phantom mismatch."""
    control = _control(tmp_path)
    _put_execution_report(control, "exec-veto", success=False)
    _put_fill(control, "fill-elsewhere", account="main_paper")

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).meta_auditor(
        _msg("a-scope", "meta_auditor"))

    report = _artifact(control, "MetaAuditReport")
    assert report["findings"] == []
    assert report["counts"]["execution_reports_ok"] == 0
    assert report["counts"]["order_fills"] == 0


def test_meta_audit_scopes_both_sides_to_the_audited_account(tmp_path):
    """A portfolio_2 success report must not count against agent_paper; the
    same artifact becomes visible when portfolio_2 is the audited account."""
    control = _control(tmp_path)
    _put_execution_report(control, "exec-p2", success=True,
                          account="portfolio_2")

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).meta_auditor(
        _msg("a-scope-one", "meta_auditor"))
    report = _artifact(control, "MetaAuditReport")
    # Without the report-side account filter this would be 1 report / 0 fills.
    assert report["findings"] == []
    assert report["counts"]["execution_reports_ok"] == 0
    assert report["counts"]["order_fills"] == 0

    _put_fill(control, "fill-p2", account="portfolio_2")
    wave3_agents.Wave3Handlers(control, control, trade_date=DATE,
                               account="portfolio_2").meta_auditor(
        _msg("a-scope-two", "meta_auditor"))
    report = _artifact(control, "MetaAuditReport")
    assert report["findings"] == []
    assert report["counts"]["execution_reports_ok"] == 1
    assert report["counts"]["order_fills"] == 1


def test_order_gateway_fill_payload_pins_the_reconcile_predicate(tmp_path):
    """Contract: ``OrderFilled.account`` is the intent's account and the
    auditor's (account, trade-date) predicate finds a real gateway fill.

    A synthetic fill on a temp DB -- if ``order_gateway`` ever renamed
    ``account``, every live fill would silently vanish from the audit.
    """
    c = _conn(tmp_path / "gateway.db")
    for module in (dl, agent_registry, pit_snapshot):
        module.init_schema(c)
    agent_registry.seed_defaults(c)
    agent_registry.set_enabled(c, "agent_paper", True)
    pit_snapshot.register_snapshot(
        c, "orchestrator_decide", "2026-12-01T05:30:00+00:00",
        "2026-12-01T05:30:00+00:00", "ref", snapshot_id="snap-gw")
    dl.append_event(c, "DecisionProposed",
                    {"account": "agent_paper", "symbol": "600000",
                     "intent": "BUY"}, decision_id="d-gw",
                    ts="2026-12-01T05:30:00+00:00")

    class FillBroker:
        def place_order(self, **kwargs):
            return {"success": True, "order_id": "gw-1", "status": "FILLED"}

    gateway = order_gateway.OrderGateway(
        c, lambda account: FillBroker(),
        now_fn=lambda: "2026-12-01T05:30:10+00:00")
    result = gateway.submit(order_gateway.OrderIntent(
        decision_id="d-gw", account="agent_paper", symbol="600000",
        side="BUY", quantity=100, data_snapshot_id="snap-gw",
        expires_at="2026-12-01T05:35:00+00:00", idempotency_key="gw-key",
        order_type="LIMIT", limit_price=10.0))

    assert result.success is True
    row = c.execute("SELECT ts, payload_json FROM agent_events"
                    " WHERE event_type='OrderFilled'").fetchone()
    payload = json.loads(row["payload_json"])
    assert payload["account"] == "agent_paper"  # what the auditor filters on
    assert payload["idempotency_key"] == "gw-key"
    day = str(row["ts"])[:10]
    found = c.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type='OrderFilled'"
        " AND ts LIKE ? AND json_extract(payload_json,'$.account')=?",
        (f"{day}%", "agent_paper")).fetchone()[0]
    assert found == 1


def test_meta_audit_reconciliation_is_scoped_to_the_trade_date(tmp_path):
    """Yesterday's report must not be compared against today's fill count."""
    control = _control(tmp_path)
    _put_execution_report(control, "exec-yesterday", success=True,
                          trade_date="2026-11-30")

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).meta_auditor(
        _msg("a-date", "meta_auditor"))

    report = _artifact(control, "MetaAuditReport")
    assert report["findings"] == []
    assert report["counts"]["execution_reports_ok"] == 0


def test_meta_audit_missing_tables_are_unavailable_not_clean(tmp_path):
    """No org tables at all: counts are 0 but the report says why."""
    c = _conn(tmp_path / "bare.db")
    for module in (dl, artifacts, blackboard):
        module.init_schema(c)

    wave3_agents.Wave3Handlers(c, c, trade_date=DATE).meta_auditor(
        _msg("a3", "meta_auditor"))

    report = _artifact(c, "MetaAuditReport")
    assert report["ok"] is False
    codes = {f["code"] for f in report["findings"]}
    assert codes == {
        "unavailable:org_agenda", "unavailable:agent_messages",
        "unavailable:agent_risk_state", "unavailable:agent_budget_reservations"}
    assert all(f["severity"] == "medium" for f in report["findings"])
    assert report["counts"]["agenda_done"] == 0
    assert report["counts"]["dead_letters"] == 0
    assert report["counts"]["risk_state"] == "unavailable"
    assert report["counts"]["cost"] == "unavailable"


# ------------------------------------------------------- strategy evolver ----

def test_evolver_without_a_learning_digest_says_no_calibration(tmp_path):
    control = _control(tmp_path)
    before = _event_count(control)

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).strategy_evolver(
        _msg("e1", "strategy_evolver"))

    report = _artifact(control, "StrategyCandidate")
    assert report == {"active": False, "changes": [],
                      "evidence": {}, "note": "no_calibration"}
    assert _event_count(control) == before
    assert blackboard.get(control, DATE, "strategy_candidate")


def test_evolver_proposes_one_confidence_cap_for_an_overconfident_bucket(tmp_path):
    control = _control(tmp_path)
    predictions = {
        "events": 60, "scored": 50, "pending": 10, "brier": 0.20,
        "buckets": [
            # Calibrated: 0.56 inside [0.5, 0.6) +- 0.1.
            {"lo": 0.5, "hi": 0.6, "n": 25, "hits": 14, "hit_rate": 0.56},
            # Overconfident: 0.20 < 0.9 - 0.1.
            {"lo": 0.9, "hi": 1.0, "n": 25, "hits": 5, "hit_rate": 0.20},
        ],
    }
    _put_learning_report(control, predictions)
    before = _event_count(control)

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).strategy_evolver(
        _msg("e2", "strategy_evolver"))

    report = _artifact(control, "StrategyCandidate")
    assert report["active"] is False
    assert report["changes"] == [{
        "param": "confidence_cap", "from": 1.0, "to": 0.9,
        "code": "overconfident_bucket", "n": 25, "hit_rate": 0.20}]
    assert report["note"] == ""
    assert report["evidence"]["n_scored"] == 50
    assert report["evidence"]["brier"] == pytest.approx(0.20)
    assert report["evidence"]["buckets"] == predictions["buckets"]
    # Candidate only: no lesson, no event, no order.
    assert control.execute("SELECT COUNT(*) FROM agent_lessons").fetchone()[0] == 0
    assert _event_count(control) == before
    for event_type in ("OrderIntent", "OrderSubmitted", "OrderFilled"):
        assert control.execute(
            "SELECT COUNT(*) FROM agent_events WHERE event_type=?",
            (event_type,)).fetchone()[0] == 0


def test_evolver_proposes_a_confidence_floor_for_an_underconfident_bucket(tmp_path):
    control = _control(tmp_path)
    _put_learning_report(control, {
        "scored": 25, "brier": 0.10,
        "buckets": [{"lo": 0.5, "hi": 0.6, "n": 25, "hit_rate": 0.95}],
    })

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).strategy_evolver(
        _msg("e3", "strategy_evolver"))

    assert _artifact(control, "StrategyCandidate")["changes"] == [{
        "param": "confidence_floor", "from": 0.5, "to": 0.6,
        "code": "underconfident_bucket", "n": 25, "hit_rate": 0.95}]


def test_evolver_proposes_a_shrink_when_brier_is_high(tmp_path):
    control = _control(tmp_path)
    _put_learning_report(control, {
        "scored": 30, "brier": 0.30,
        # A calibrated bucket: the Brier rule alone must fire.
        "buckets": [{"lo": 0.5, "hi": 0.6, "n": 30, "hit_rate": 0.55}],
    })

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).strategy_evolver(
        _msg("e4", "strategy_evolver"))

    report = _artifact(control, "StrategyCandidate")
    assert report["changes"] == [{
        "param": "confidence_shrink", "from": 1.0, "to": 0.8,
        "code": "high_brier", "brier": 0.30}]
    assert report["active"] is False


def test_evolver_below_the_sample_floor_proposes_nothing(tmp_path):
    control = _control(tmp_path)
    _put_learning_report(control, {
        "scored": 19, "brier": 0.90,
        "buckets": [{"lo": 0.9, "hi": 1.0, "n": 19, "hit_rate": 0.0}],
    })

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).strategy_evolver(
        _msg("e5", "strategy_evolver"))

    report = _artifact(control, "StrategyCandidate")
    assert report["changes"] == []
    assert report["note"] == "no_change"
    assert report["active"] is False


def test_evolver_sample_floor_is_exactly_twenty(tmp_path):
    """n=20 must fire and n=19 must not: the boundary is pinned both ways."""
    for n, expected_changes in ((20, 1), (19, 0)):
        sub = tmp_path / f"n{n}"
        sub.mkdir()
        control = _control(sub)
        _put_learning_report(control, {
            "scored": n, "brier": 0.10,
            "buckets": [{"lo": 0.9, "hi": 1.0, "n": n, "hit_rate": 0.0}],
        })

        wave3_agents.Wave3Handlers(control, control, trade_date=DATE
                                   ).strategy_evolver(_msg(f"e-n{n}",
                                                           "strategy_evolver"))

        changes = _artifact(control, "StrategyCandidate")["changes"]
        assert len(changes) == expected_changes
        if n == 20:
            assert changes[0]["code"] == "overconfident_bucket"
            assert changes[0]["n"] == 20


def test_evolver_ignores_a_dangling_or_wrong_type_digest(tmp_path):
    control = _control(tmp_path)
    out = validate_output({
        "agent_id": "event_analyst", "trade_date": DATE, "turn_id": "x",
        "artifacts": [{"type": "EventDigest", "payload": {"events": []},
                       "evidence_refs": [], "as_of": AS_OF,
                       "source_event_ids": ["x"]}],
        "messages": [], "abstain": False, "reason": "",
    })
    aid = artifacts.append_artifact(control, "x", "event_analyst",
                                    out.artifacts[0])
    blackboard.put(control, DATE, "learning_digest", aid)

    wave3_agents.Wave3Handlers(control, control, trade_date=DATE).strategy_evolver(
        _msg("e6", "strategy_evolver"))

    assert _artifact(control, "StrategyCandidate")["note"] == "no_calibration"


# ---------------------------------------------------------------- wiring -----

def test_wave3_steps_are_appended_at_the_end_never_inserted():
    preopen = [s["agent"] for s in org_roles.SYNC_STEPS["preopen"]]
    assert preopen[-1] == "scenario_stress"
    # The declared pre-Wave-3 prefix, in order (P1 inserts quant_researcher
    # between the PM and the challenger, so that step is part of the prefix).
    assert preopen[:7] == ["data_steward", "macro_analyst", "event_analyst",
                           "portfolio_manager", "quant_researcher", "challenger",
                           "risk_officer"]
    assert preopen[7] == "compliance_officer"

    night = [s["agent"] for s in org_roles.SYNC_STEPS["night"]]
    # The auditor runs first of the two Wave 3 steps (a failing evolver still
    # leaves an audit); self-exclusion keeps its own not-yet-run rows out of
    # the findings on a clean night.
    assert night[-2:] == ["meta_auditor", "strategy_evolver"]
    assert night == ["learning_officer", "ops_governor",
                     "meta_auditor", "strategy_evolver"]
    assert night[:2] == ["learning_officer", "ops_governor"]

    assert set(org_roles.WAVE3_ROLES) == {
        "scenario_stress", "meta_auditor", "strategy_evolver"}
    # Non-critical: a Wave 3 failure must not degrade the account risk state.
    assert not (set(org_roles.WAVE3_ROLES) & org_roles.CRITICAL_AGENTS)


def test_canonical_step_numbers_follow_the_declared_order(tmp_path):
    control = _control(tmp_path)

    # P1 inserted quant_researcher between the PM and the challenger, so the
    # stored step numbers shift by one; assert the order, not stale literals.
    preopen = {row["agent"]: row["step_no"] for row in
               org_chair.build_agenda(control, DATE, "preopen")}
    assert [preopen[agent] for agent in (
        "data_steward", "macro_analyst", "event_analyst", "portfolio_manager",
        "quant_researcher", "challenger", "risk_officer",
        "compliance_officer")] == list(range(8))
    assert preopen["scenario_stress"] == 8

    night = {row["agent"]: row["step_no"] for row in
             org_chair.build_agenda(control, DATE, "night")}
    assert night["learning_officer"] == 0 and night["ops_governor"] == 1
    assert night["meta_auditor"] == 2 and night["strategy_evolver"] == 3


# --------------------------------------------------------------- sidecar -----

def _make_market_db(path):
    """Same shape as tests/test_org_daily_sidecar.py (paper portfolio only)."""
    c = sqlite3.connect(str(path))
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT,
      cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER, market_value REAL);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, executed_at TEXT, quantity INTEGER);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, cash REAL, positions_value REAL, daily_pnl REAL,
      cumulative_pnl REAL, daily_return REAL, cumulative_return REAL,
      num_positions INTEGER, num_trades_today INTEGER,
      PRIMARY KEY(portfolio_id, date));
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL);
    INSERT INTO stock_daily VALUES('600000', '2026-11-28', 9.0);
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 100000.0, 100000.0);
    INSERT INTO sim_positions VALUES(1, 3, '600000', 1000, 800, 0.0);
    """)
    c.commit()
    c.close()


def _make_minute_bars_db(path):
    c = sqlite3.connect(str(path))
    c.execute("CREATE TABLE minute_bars(code TEXT, timestamp TEXT, close REAL,"
              " PRIMARY KEY(code, timestamp))")
    ts = datetime.now().isoformat(timespec="seconds")
    c.execute("INSERT INTO minute_bars VALUES('600000', ?, 10.0)", (ts,))
    c.commit()
    c.close()


def _make_control_db(path):
    from src.agent import agent_registry as reg
    c = _conn(path)
    reg.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)
    c.close()


@pytest.fixture
def dbs(tmp_path):
    control = tmp_path / "control.db"
    market = tmp_path / "market.db"
    bars = tmp_path / "minute_bars.db"
    _make_control_db(control)
    _make_market_db(market)
    _make_minute_bars_db(bars)
    return control, market, bars


def _run(control, market, bars, sync, *, wave2=True):
    # Pin the scheduling clock inside the sync's run window: the sidecar
    # refuses a sync outside it, and a wall-clock default would make these
    # tests pass or fail by the hour the suite happens to run.
    clock = "2026-12-01T08:00:00" if sync == "preopen" else "2026-12-01T20:00:00"
    return sidecar.run(
        sync=sync, trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), wave2=wave2,
        now=clock)


def _keys(control):
    c = _conn(control)
    try:
        return {row["key"] for row in c.execute(
            "SELECT key FROM agent_blackboard WHERE trade_date=?", (DATE,))}
    finally:
        c.close()


def _key_payload(control, key):
    c = _conn(control)
    try:
        row = c.execute(
            "SELECT a.payload_json FROM agent_blackboard b"
            " JOIN agent_artifacts a ON a.artifact_id=b.artifact_id"
            " WHERE b.trade_date=? AND b.key=?", (DATE, key)).fetchone()
    finally:
        c.close()
    return json.loads(row[0]) if row else None


def test_no_wave2_mounts_no_wave3_step_or_handler(dbs):
    control, market, bars = dbs

    preopen = _run(control, market, bars, "preopen", wave2=False)
    assert preopen["ok"] is True
    assert preopen["steps"]["total"] == 5
    assert [d["agent"] for d in preopen["steps"]["dispatched"]] == [
        "data_steward", "portfolio_manager", "challenger", "risk_officer",
        "compliance_officer"]
    assert "StressReport" not in preopen["artifacts_by_type"]

    # Wave 2's learning_officer is filtered too, so night keeps only the
    # Wave 1 ops_governor; Wave 3 must not reappear on top of that.
    night = _run(control, market, bars, "night", wave2=False)
    assert night["ok"] is True
    assert night["steps"]["total"] == 1
    assert [d["agent"] for d in night["steps"]["dispatched"]] == ["ops_governor"]
    assert not ({"LearningReport", "MetaAuditReport", "StrategyCandidate"}
                & set(night["artifacts_by_type"]))
    # No Wave 3 artifact or blackboard key leaked into the day.
    assert not ({"stress_report", "meta_audit", "strategy_candidate"}
                & _keys(control))


def test_wave2_mounts_wave3_in_preopen_and_night(dbs):
    control, market, bars = dbs

    preopen = _run(control, market, bars, "preopen")
    assert preopen["ok"] is True
    assert "StressReport" in preopen["artifacts_by_type"]
    assert preopen["steps"]["dispatched"][-1] == {
        "step_no": 8, "agent": "scenario_stress"}
    stress = _key_payload(control, "stress_report")
    assert stress["ok"] is True
    assert len(stress["scenarios"]) == 3

    night = _run(control, market, bars, "night")
    assert night["ok"] is True
    assert [d["agent"] for d in night["steps"]["dispatched"]][-2:] == [
        "meta_auditor", "strategy_evolver"]
    assert [d["step_no"] for d in night["steps"]["dispatched"]][-2:] == [2, 3]
    assert {"MetaAuditReport", "StrategyCandidate"} <= set(
        night["artifacts_by_type"])

    # The auditor ignores its own row and the evolver that follows: a clean
    # night must report ok=true, otherwise the check is structurally vacuous.
    audit = _key_payload(control, "meta_audit")
    assert audit["ok"] is True
    assert audit["findings"] == []
    # 9 done preopen steps (P1 added quant_researcher) + learning_officer and
    # ops_governor; the auditor and evolver have not run yet.
    assert audit["counts"] == {
        "agenda_done": 11, "agenda_failed": 0, "agenda_pending": 0,
        "dead_letters": 0, "execution_reports_ok": 0, "order_fills": 0,
        "risk_state": "normal", "cost": "normal"}

    # The learning officer ran earlier in the same night sync: the evolver
    # reads that digest and finds no scored predictions (a readable "no
    # change", not "no calibration").
    candidate = _key_payload(control, "strategy_candidate")
    assert candidate["active"] is False
    assert candidate["changes"] == []
    assert candidate["note"] == "no_change"
    assert candidate["evidence"]["n_scored"] == 0
