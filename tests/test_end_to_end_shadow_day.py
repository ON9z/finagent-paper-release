"""Wave 1 end-to-end shadow path: decision -> proposal -> gateway checks.

Proves the whole control-plane chain on a temporary DB pair:

* decision proposal + PIT snapshot registration (``proposal_builder``),
* the gateway's fixed validation chain (account -> decision -> snapshot ->
  expiry -> idempotency -> risk state -> submit),
* the shadow broker records ``OrderSubmitted`` and ``OrderRejected`` but
  **never** an ``OrderFilled`` (no phantom fills),
* REDUCE_ONLY blocks a BUY through that same path.
"""
import json
import sqlite3

from src.agent import (agent_registry as reg, decision_ledger as dl,
                       pit_snapshot as ps, risk_state, proposal_builder as pb,
                       gateway_adapter as ga)


def _setup(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    for m in (dl, ps, reg, risk_state):
        m.init_schema(c)
    reg.seed_defaults(c); reg.set_enabled(c, "agent_paper", True)
    m = sqlite3.connect(tmp_path / "m.db"); m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT);
    INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000.0,100000.0);
    INSERT INTO sim_positions VALUES(1,3,'600000',1000,800);
    """)
    m.commit()
    return c, m


def _propose(c, sid):
    return pb.propose(
        c, account="agent_paper", stage="decision", symbol="600000",
        intent="BUY", hypothesis="test", confidence=0.6,
        confidence_source="llm", snapshot_id=sid,
    )


def _submit(c, m, sid, did):
    return ga.submit_signal(
        c,
        intent_kwargs={"decision_id": did, "account": "agent_paper",
                       "symbol": "600000", "side": "BUY", "quantity": 100,
                       "snapshot_id": sid},
        shadow=True, portfolio_loader=lambda account: None, market_conn=m,
    )


def test_shadow_order_is_rejected_not_filled(tmp_path):
    c, m = _setup(tmp_path)
    now = dl.utc_now()
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    did = _propose(c, sid)
    res = _submit(c, m, sid, did)
    assert res.success is False
    assert res.reason == "shadow_no_execution"
    # The order reached the broker: submitted, then rejected by the shadow.
    assert c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type='OrderSubmitted'").fetchone()[0] == 1
    assert c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type='OrderFilled'").fetchone()[0] == 0
    rejected = c.execute("SELECT payload_json FROM agent_events WHERE event_type='OrderRejected'").fetchall()
    assert len(rejected) == 1
    assert json.loads(rejected[0]["payload_json"])["reason"] == "shadow_no_execution"


def test_reduce_only_blocks_buy_through_gateway(tmp_path):
    c, m = _setup(tmp_path)
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY, "test", "test")
    now = dl.utc_now()
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    did = _propose(c, sid)
    res = _submit(c, m, sid, did)
    assert res.success is False
    assert res.reason == "risk_state_reduce_only"
    # Blocked at the risk-state gate, before any order was submitted.
    assert c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type='OrderSubmitted'").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type='OrderRejected'").fetchone()[0] == 1
