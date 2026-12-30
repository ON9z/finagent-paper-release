import json
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from src.agent import agent_registry as reg
from src.agent import decision_ledger as dl
from src.agent import pit_snapshot as ps
from src.agent import risk_state
from src.agent.gateway_adapter import submit_signal
from src.agent.order_gateway import OrderGateway, OrderIntent


class FakeBroker:
    def place_order(self, **kwargs):
        return {"success": True, "status": "FILLED", "order_id": "o1"}


def _setup(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    dl.init_schema(c); ps.init_schema(c); reg.init_schema(c); risk_state.init_schema(c)
    reg.seed_defaults(c); reg.set_enabled(c, "agent_paper", True)
    m = sqlite3.connect(tmp_path / "m.db")
    m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER);
    INSERT INTO sim_portfolios VALUES(3,'agent_paper');
    INSERT INTO sim_positions VALUES(1,3,'600000',1000,800);
    """)
    m.commit()
    return c, m


def _intent(side="BUY", qty=100):
    now = datetime.now(timezone.utc)
    return OrderIntent(
        decision_id="d1", account="agent_paper", symbol="600000", side=side,
        quantity=qty, data_snapshot_id="s1",
        expires_at=(now + timedelta(minutes=5)).isoformat(timespec="seconds"),
        idempotency_key=f"k:{side}:{qty}",
    )


def _gw(c, m):
    return OrderGateway(c, lambda a: FakeBroker(),
                       risk_state_checker=lambda conn, intent: risk_state.check_order(conn, intent, m))


def test_reduce_only_blocks_buy_but_allows_sell(tmp_path):
    c, m = _setup(tmp_path)
    dl.append_event(c, "DecisionProposed", {"account": "agent_paper"}, decision_id="d1", actor="t")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY, "test", "test")
    buy = _gw(c, m).submit(OrderIntent(**{**_intent("BUY").__dict__, "data_snapshot_id": sid}))
    assert not buy.success and buy.reason == "risk_state_reduce_only"
    sell = _gw(c, m).submit(OrderIntent(**{**_intent("SELL").__dict__, "data_snapshot_id": sid}))
    assert sell.success


def test_sell_over_available_is_rejected(tmp_path):
    c, m = _setup(tmp_path)
    dl.append_event(c, "DecisionProposed", {"account": "agent_paper"}, decision_id="d1", actor="t")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY, "test", "test")
    r = _gw(c, m).submit(OrderIntent(**{**_intent("SELL", 900).__dict__, "data_snapshot_id": sid}))
    # An oversell is refused in every state, so the state-specific reason is
    # not the one reported: over_available names the real defect.
    assert not r.success and r.reason == "over_available"


def _fresh_snapshot(c):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)


def _proposed(c):
    dl.append_event(c, "DecisionProposed", {"account": "agent_paper"},
                    decision_id="d1", actor="t")


def test_absent_risk_state_row_is_normal_and_buy_succeeds(tmp_path):
    c, m = _setup(tmp_path)
    _proposed(c)
    sid = _fresh_snapshot(c)
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.NORMAL
    r = _gw(c, m).submit(OrderIntent(**{**_intent("BUY").__dict__,
                                        "data_snapshot_id": sid}))
    assert r.success, r
    gates = [json.loads(e["payload_json"])
             for e in dl.iter_events(c, decision_id="d1", event_type="GateEvaluated")]
    assert any(g["gate"] == "risk_state" and g["passed"] for g in gates), gates
    # the legacy risk checker still owns agent_decision_projection.risk_json
    risk_json = dl.project_decisions(c)["d1"]["risk_json"]
    assert json.loads(risk_json) == {"passed": True, "reason": ""}


def test_halt_all_blocks_buy_and_sell(tmp_path):
    c, m = _setup(tmp_path)
    _proposed(c)
    sid = _fresh_snapshot(c)
    risk_state.set_state(c, risk_state.RiskState.HALT_ALL, "break-glass", "human")
    buy = _gw(c, m).submit(OrderIntent(**{**_intent("BUY").__dict__,
                                          "data_snapshot_id": sid}))
    assert not buy.success and buy.reason == "risk_state_halt_all"
    sell = _gw(c, m).submit(OrderIntent(**{**_intent("SELL").__dict__,
                                           "data_snapshot_id": sid}))
    assert not sell.success and sell.reason == "risk_state_halt_all"


def test_sell_boundary_100_800_900(tmp_path):
    c, m = _setup(tmp_path)
    _proposed(c)
    sid = _fresh_snapshot(c)
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY, "test", "test")
    for qty, expected in ((100, True), (800, True), (900, False)):
        r = _gw(c, m).submit(OrderIntent(**{**_intent("SELL", qty).__dict__,
                                            "data_snapshot_id": sid}))
        assert r.success is expected, (qty, r)
        if not expected:
            assert r.reason == "over_available"


def test_submit_signal_with_market_conn_enforces_reduce_only(tmp_path):
    c, m = _setup(tmp_path)
    _proposed(c)
    sid = _fresh_snapshot(c)
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY, "test", "test")
    r = submit_signal(
        c,
        intent_kwargs=dict(decision_id="d1", account="agent_paper", symbol="600000",
                           side="BUY", quantity=100, snapshot_id=sid),
        shadow=True, portfolio_loader=lambda account: None, market_conn=m,
    )
    assert r.success is False and r.reason == "risk_state_reduce_only"


class _ExplodingChecker:
    def __call__(self, conn, intent):
        raise sqlite3.OperationalError("boom")


def test_normal_state_rejects_a_sell_above_available(tmp_path):
    """I7: NORMAL must not accept an oversell; the shadow path never catches it."""
    c, m = _setup(tmp_path)
    _proposed(c)
    sid = _fresh_snapshot(c)
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.NORMAL

    over = _gw(c, m).submit(OrderIntent(**{**_intent("SELL", 900).__dict__,
                                           "data_snapshot_id": sid}))
    assert not over.success and over.reason == "over_available"

    exact = _gw(c, m).submit(OrderIntent(**{**_intent("SELL", 800).__dict__,
                                            "data_snapshot_id": sid}))
    assert exact.success, exact


def test_raising_checker_rejects_and_does_not_escape(tmp_path):
    c, m = _setup(tmp_path)
    _proposed(c)
    sid = _fresh_snapshot(c)
    gw = OrderGateway(c, lambda a: FakeBroker(),
                      risk_state_checker=_ExplodingChecker())
    r = gw.submit(OrderIntent(**{**_intent("BUY").__dict__, "data_snapshot_id": sid}))
    assert r.success is False and r.reason == "risk_state_checker_error"
    rejected = list(dl.iter_events(c, decision_id="d1", event_type="OrderRejected"))
    assert len(rejected) == 1
    payload = json.loads(rejected[0]["payload_json"])
    assert payload["reason"] == "risk_state_checker_error"
    assert "OperationalError" in payload["detail"]
    assert "boom" in payload["detail"]


# ------------------------------------------------- state transitions (I17) ----

def _risk_events(c):
    return [json.loads(r["payload_json"]) for r in dl.iter_events(
        c, event_type="RiskStateChanged")]


def test_normal_to_reduce_only_needs_no_approval(tmp_path):
    c, m = _setup(tmp_path)
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY,
                         "agent_failed:data_steward", "org_chair")
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.REDUCE_ONLY
    # A second critical failure while already degraded is not a forbidden
    # transition: it re-records REDUCE_ONLY with the new reason.
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY,
                         "agent_failed:risk_officer", "worker_pool")
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.REDUCE_ONLY
    assert [e["reason"] for e in _risk_events(c)] == [
        "agent_failed:data_steward", "agent_failed:risk_officer"]


def test_halt_all_to_normal_requires_human_approver(tmp_path):
    c, m = _setup(tmp_path)
    risk_state.set_state(c, risk_state.RiskState.HALT_ALL, "break-glass", "human")
    before = _risk_events(c)

    # A non-human actor cannot even reach the approval check: the write is a
    # no-op (see test_halt_all_is_not_downgraded_by_a_non_human_actor).
    risk_state.set_state(c, risk_state.RiskState.NORMAL, "auto-recover",
                         "risk_officer", approver="risk_officer")
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.HALT_ALL
    assert _risk_events(c) == before

    # A human actor still needs the human approver token.
    with pytest.raises(ValueError):
        risk_state.set_state(c, risk_state.RiskState.NORMAL, "recover",
                             "human", approver="risk_officer")
    # No state change and no event on a refused transition.
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.HALT_ALL
    assert _risk_events(c) == before

    risk_state.set_state(c, risk_state.RiskState.NORMAL, "break-glass over",
                         "human", approver="human")
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.NORMAL


@pytest.mark.parametrize("actor", ["worker_pool", "org_chair", "risk_officer",
                                   "execution_trader"])
def test_halt_all_is_not_downgraded_by_a_non_human_actor(tmp_path, actor):
    """N1: an agent failure must not weaken a human break-glass HALT_ALL."""
    c, m = _setup(tmp_path)
    risk_state.set_state(c, risk_state.RiskState.HALT_ALL, "break-glass", "human")
    before = _risk_events(c)

    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY,
                         "agent_failed:data_steward", actor)

    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.HALT_ALL
    assert _risk_events(c) == before  # no downgrade event was appended


def test_human_may_still_downgrade_halt_all_to_reduce_only(tmp_path):
    """Negative control: the guard blocks non-human actors, not the human."""
    c, m = _setup(tmp_path)
    risk_state.set_state(c, risk_state.RiskState.HALT_ALL, "break-glass", "human")

    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY,
                         "partial resume approved", "human")

    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.REDUCE_ONLY
    assert _risk_events(c)[-1]["state"] == "REDUCE_ONLY"


def test_reduce_only_to_normal_requires_officer_and_two_health_checks(tmp_path):
    c, m = _setup(tmp_path)
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY,
                         "agent_failed:data_steward", "org_chair")
    before = _risk_events(c)

    for approver, checks in ((None, 2), ("risk_officer", 1), ("human", 5)):
        with pytest.raises(ValueError):
            risk_state.set_state(c, risk_state.RiskState.NORMAL, "recover", "ops",
                                 approver=approver, health_checks=checks)
        assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.REDUCE_ONLY
    assert _risk_events(c) == before

    risk_state.set_state(c, risk_state.RiskState.NORMAL, "recover", "risk_officer",
                         approver="risk_officer", health_checks=2)
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.NORMAL
