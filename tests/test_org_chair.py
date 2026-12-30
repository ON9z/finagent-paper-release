"""Org chair (agenda DAG) + single-worker loop.

Covers the two Task 6 carry obligations:

* ``worker_pool.run_once`` passes its ``worker_id`` to both ``mark_done`` and
  ``mark_failed`` (the bus default ``None`` is unfenced).
* ``run_once`` returns the state actually stored in ``agent_message_state``
  after a handler failure: ``pending`` after the first failure (retryable),
  ``failed`` after the second (dead-letter).
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from src.agent import decision_ledger as dl
from src.agent import (message_bus as mb, org_chair, org_roles, risk_state,
                       worker_pool)


def _c(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    dl.init_schema(c)  # risk_state writes RiskStateChanged events to this ledger
    mb.init_schema(c)
    org_chair.init_schema(c)
    return c


def _msg(mid="m1", to="challenger"):
    now = datetime.now(timezone.utc)
    return {
        "message_id": mid, "trade_date": "2026-12-01", "from_agent": "pm",
        "to_agent": to, "kind": "proposal", "correlation_id": "d1",
        "deadline_ts": (now + timedelta(minutes=10)).isoformat(timespec="seconds"),
        "as_of": now.isoformat(timespec="seconds"),
        "source_event_ids": ["e1"], "payload": {},
    }


def _state(c, mid="m1"):
    return c.execute(
        "SELECT status, claimed_by, lease_expired_at, attempts, last_error"
        " FROM agent_message_state WHERE message_id=?", (mid,),
    ).fetchone()


def _agenda_status(c, sync="preopen", trade_date="2026-12-01"):
    return [r["status"] for r in c.execute(
        "SELECT status FROM org_agenda WHERE trade_date=? AND sync=? ORDER BY step_no",
        (trade_date, sync),
    )]


def _risk_events(c):
    return [json.loads(r["payload_json"]) for r in c.execute(
        "SELECT payload_json FROM agent_events WHERE event_type='RiskStateChanged'"
        " ORDER BY event_id")]


# ---------------------------------------------------------------- agenda ----

def test_agenda_has_dependencies_and_runs_in_order(tmp_path):
    c = _c(tmp_path)
    expected = [s["agent"] for s in org_roles.SYNC_STEPS["preopen"]]
    agenda = org_chair.build_agenda(c, "2026-12-01", "preopen")
    assert [s["agent"] for s in agenda] == expected
    assert agenda[0]["agent"] == "data_steward" and agenda[0]["depends_on"] == []
    # The Wave 2 views sit directly after the data steward.
    assert agenda[1]["agent"] == "macro_analyst"
    assert agenda[1]["depends_on"] == ["data_steward"]

    seen = []

    def dispatch(step):
        seen.append(step["agent"])
        return {"artifacts": [], "messages": []}

    out = org_chair.run_sync(c, "2026-12-01", "preopen", dispatch)
    assert seen == expected
    assert out["ok"] is True
    assert out["done"] == expected
    assert _agenda_status(c) == ["done"] * len(expected)


def test_agenda_dependency_failure_dispatches_nothing(tmp_path, monkeypatch):
    # Only a dependency declared before its producer can miss; inject that shape.
    monkeypatch.setattr(org_chair, "SYNC_STEPS", {"bad": [
        {"agent": "challenger", "depends_on": ["portfolio_manager"]},
        {"agent": "portfolio_manager", "depends_on": []},
    ]})
    c = _c(tmp_path)
    agenda = org_chair.build_agenda(c, "2026-12-01", "bad")
    assert agenda[0]["agent"] == "challenger"

    called = []
    out = org_chair.run_sync(c, "2026-12-01", "bad",
                             lambda step: called.append(step["agent"]))
    assert out == {"ok": False, "failed": "challenger",
                   "reason": "deps:['portfolio_manager']"}
    assert called == []
    assert _agenda_status(c, sync="bad") == ["pending", "pending"]


def test_agenda_dispatch_failure_marks_only_that_step_failed(tmp_path):
    c = _c(tmp_path)
    seen = []

    def dispatch(step):
        seen.append(step["agent"])
        if step["agent"] == "portfolio_manager":
            raise RuntimeError("llm down")
        return {"artifacts": [], "messages": []}

    out = org_chair.run_sync(c, "2026-12-01", "preopen", dispatch)
    expected = [s["agent"] for s in org_roles.SYNC_STEPS["preopen"]]
    pm = expected.index("portfolio_manager")
    assert out["ok"] is False
    assert out["failed"] == "portfolio_manager"
    assert out["reason"] == "RuntimeError('llm down')"
    assert seen == expected[:pm + 1]
    assert _agenda_status(c) == (["done"] * pm + ["failed"]
                                 + ["pending"] * (len(expected) - pm - 1))


# ----------------------------------------------------------- worker loop ----

def test_worker_claims_and_marks_done(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    got = worker_pool.run_once(
        c, {"challenger": lambda msg: {"artifacts": [], "messages": []}})
    assert got and got["status"] == "done"
    assert _state(c)["status"] == "done"
    assert worker_pool.run_once(c, {}) is None


def test_first_failure_returns_pending_and_is_reclaimable(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    calls = []

    def flaky(msg):
        calls.append(msg["message_id"])
        if len(calls) == 1:
            raise RuntimeError("boom")
        return {"artifacts": [], "messages": []}

    first = worker_pool.run_once(c, {"challenger": flaky}, worker_id="w1")
    assert first["status"] == "pending"  # actual state, not a blanket "failed"
    assert first["reason"] == "RuntimeError('boom')"
    st = _state(c)
    assert st["status"] == "pending"
    assert st["attempts"] == 1
    assert st["claimed_by"] == ""
    assert st["last_error"] == "RuntimeError('boom')"

    again = worker_pool.run_once(c, {"challenger": flaky}, worker_id="w2")
    assert again["status"] == "done"
    st = _state(c)
    assert st["status"] == "done"
    assert st["attempts"] == 2
    assert st["claimed_by"] == "w2"


def test_second_failure_returns_failed(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())

    def boom(msg):
        raise ValueError("nope")

    first = worker_pool.run_once(c, {"challenger": boom}, worker_id="w1")
    assert first["status"] == "pending"
    second = worker_pool.run_once(c, {"challenger": boom}, worker_id="w2")
    assert second["status"] == "failed"
    st = _state(c)
    assert st["status"] == "failed"
    assert st["attempts"] == 2
    assert st["claimed_by"] == "w2"
    assert st["last_error"] == "ValueError('nope')"
    assert worker_pool.run_once(c, {"challenger": boom}, worker_id="w3") is None


def test_missing_handler_retries_then_dead_letters(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    first = worker_pool.run_once(c, {}, worker_id="w1")
    assert first["status"] == "pending"
    assert first["reason"] == "no_handler:challenger"
    second = worker_pool.run_once(c, {}, worker_id="w2")
    assert second["status"] == "failed"
    assert worker_pool.run_once(c, {}, worker_id="w3") is None


# ------------------------------------------------- worker_id fence pass ----

def test_run_once_passes_worker_id_on_success(tmp_path, monkeypatch):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    seen = {}
    real_done = mb.mark_done

    def spy_done(conn, message_id, worker_id=None):
        seen["done"] = worker_id
        return real_done(conn, message_id, worker_id=worker_id)

    monkeypatch.setattr(mb, "mark_done", spy_done)
    out = worker_pool.run_once(c, {"challenger": lambda msg: None}, worker_id="w7")
    assert out == {"message_id": "m1", "status": "done"}
    assert seen["done"] == "w7"  # the fence argument reached the bus


def test_run_once_passes_worker_id_on_failure(tmp_path, monkeypatch):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    seen = {}
    real_failed = mb.mark_failed

    def spy_failed(conn, message_id, error, *, max_attempts=2, worker_id=None):
        seen["failed"] = worker_id
        return real_failed(conn, message_id, error,
                           max_attempts=max_attempts, worker_id=worker_id)

    monkeypatch.setattr(mb, "mark_failed", spy_failed)

    def boom(msg):
        raise RuntimeError("boom")

    out = worker_pool.run_once(c, {"challenger": boom}, worker_id="w8")
    assert out["status"] == "pending"
    assert seen["failed"] == "w8"  # the fence argument reached the bus


def test_stale_worker_cannot_mark_a_stolen_claim_done(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    thief = sqlite3.connect(tmp_path / "c.db")

    def steal_then_succeed(msg):
        # w2 has since taken the claim; w1's late mark_done must not land.
        thief.execute("UPDATE agent_message_state SET claimed_by='w2'"
                      " WHERE message_id=?", (msg["message_id"],))
        thief.commit()
        return {"artifacts": [], "messages": []}

    out = worker_pool.run_once(c, {"challenger": steal_then_succeed}, worker_id="w1")
    assert out["status"] == "claimed"  # lock-step with the DB, not a guess
    st = _state(c)
    assert st["status"] == "claimed"
    assert st["claimed_by"] == "w2"
    thief.close()


def test_stale_worker_cannot_fail_a_stolen_claim(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    thief = sqlite3.connect(tmp_path / "c.db")

    def steal_then_boom(msg):
        thief.execute("UPDATE agent_message_state SET claimed_by='w2'"
                      " WHERE message_id=?", (msg["message_id"],))
        thief.commit()
        raise RuntimeError("late")

    out = worker_pool.run_once(c, {"challenger": steal_then_boom}, worker_id="w1")
    assert out["status"] == "claimed"
    st = _state(c)
    assert st["status"] == "claimed"
    assert st["claimed_by"] == "w2"
    assert st["attempts"] == 1
    assert st["last_error"] == ""
    thief.close()


# --------------------------------------------- resumability (fix round 1) ----

def test_second_run_sync_does_not_redispatch_done_steps(tmp_path):
    c = _c(tmp_path)
    first_seen = []

    def first_dispatch(step):
        first_seen.append(step["agent"])
        return {"artifacts": [], "messages": []}

    first = org_chair.run_sync(c, "2026-12-01", "decision", first_dispatch)
    assert first["ok"] is True
    assert "execution_trader" in first_seen

    second_seen = []

    def second_dispatch(step):
        second_seen.append(step["agent"])
        return {"artifacts": [], "messages": []}

    second = org_chair.run_sync(c, "2026-12-01", "decision", second_dispatch)
    assert second["ok"] is True
    assert second_seen == []
    assert second_seen.count("execution_trader") == 0
    # P1 inserted quant_researcher between the PM and the challenger.
    assert second["done"] == ["portfolio_manager", "quant_researcher",
                              "challenger", "risk_officer",
                              "compliance_officer", "execution_trader"]


def test_partially_done_agenda_resumes_at_first_non_done_step(tmp_path):
    c = _c(tmp_path)
    org_chair.build_agenda(c, "2026-12-01", "preopen")
    c.execute("UPDATE org_agenda SET status='done'"
              " WHERE trade_date='2026-12-01' AND sync='preopen' AND step_no=0")
    c.commit()

    expected = [s["agent"] for s in org_roles.SYNC_STEPS["preopen"]]
    # Rebuilding must preserve, not reset, the stored status.
    statuses = [s["status"] for s in org_chair.build_agenda(c, "2026-12-01", "preopen")]
    assert statuses == ["done"] + ["pending"] * (len(expected) - 1)

    seen = []

    def dispatch(step):
        seen.append(step["agent"])
        return {"artifacts": [], "messages": []}

    out = org_chair.run_sync(c, "2026-12-01", "preopen", dispatch)
    assert seen == expected[1:]
    assert out["ok"] is True
    assert out["done"] == expected


# -------------------------- critical-agent failure -> REDUCE_ONLY (I17) ----

def test_critical_dispatch_failure_sets_reduce_only(tmp_path):
    """Spec §4.7 / I17: a critical role failing takes the account to REDUCE_ONLY."""
    c = _c(tmp_path)

    def dispatch(step):
        if step["agent"] == "data_steward":
            raise RuntimeError("data feed down")
        return {"artifacts": [], "messages": []}

    out = org_chair.run_sync(c, "2026-12-01", "preopen", dispatch)
    assert out["ok"] is False and out["failed"] == "data_steward"
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.REDUCE_ONLY
    assert _risk_events(c) == [{
        "account": "agent_paper", "state": "REDUCE_ONLY",
        "reason": "agent_failed:data_steward", "actor": "org_chair",
    }]
    # The agenda still records the real cause, not just the state change.
    expected = [s["agent"] for s in org_roles.SYNC_STEPS["preopen"]]
    assert _agenda_status(c) == ["failed"] + ["pending"] * (len(expected) - 1)


def test_non_critical_dispatch_failure_leaves_risk_state_normal(tmp_path):
    """Negative control: the guard must not fire for a non-critical role."""
    c = _c(tmp_path)

    def dispatch(step):
        if step["agent"] == "portfolio_manager":
            raise RuntimeError("llm down")
        return {"artifacts": [], "messages": []}

    out = org_chair.run_sync(c, "2026-12-01", "preopen", dispatch)
    assert out["ok"] is False and out["failed"] == "portfolio_manager"
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.NORMAL
    assert _risk_events(c) == []


def test_worker_critical_handler_failure_sets_reduce_only(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg(to="risk_officer"))

    def boom(msg):
        raise RuntimeError("handler down")

    out = worker_pool.run_once(c, {"risk_officer": boom}, worker_id="w1")
    assert out["status"] == "pending"  # retryable at the bus level
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.REDUCE_ONLY
    assert _risk_events(c) == [{
        "account": "agent_paper", "state": "REDUCE_ONLY",
        "reason": "agent_failed:risk_officer", "actor": "worker_pool",
    }]


def test_critical_failure_cannot_downgrade_a_human_halt(tmp_path):
    """N1: break-glass HALT_ALL outranks the automatic REDUCE_ONLY path."""
    c = _c(tmp_path)
    risk_state.set_state(c, risk_state.RiskState.HALT_ALL, "break-glass", "human")
    before = _risk_events(c)

    # Chair: a critical step fails and tries to write REDUCE_ONLY.
    def dispatch(step):
        if step["agent"] == "data_steward":
            raise RuntimeError("data feed down")
        return {"artifacts": [], "messages": []}

    out = org_chair.run_sync(c, "2026-12-01", "preopen", dispatch)
    assert out["ok"] is False
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.HALT_ALL

    # Worker: a critical handler fails and tries the same write.
    mb.append_message(c, _msg(mid="m-crit", to="risk_officer"))

    def boom(msg):
        raise RuntimeError("handler down")

    worker_pool.run_once(c, {"risk_officer": boom}, worker_id="w1")
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.HALT_ALL

    # Neither failure appended a RiskStateChanged: only the human halt exists.
    assert _risk_events(c) == before
    assert [e["state"] for e in before] == ["HALT_ALL"]


def test_worker_missing_handler_for_critical_agent_sets_reduce_only(tmp_path):
    """No handler is also a critical-role failure: the org cannot serve it."""
    c = _c(tmp_path)
    mb.append_message(c, _msg(to="execution_trader"))

    out = worker_pool.run_once(c, {}, worker_id="w1")
    assert out["status"] == "pending"
    assert out["reason"] == "no_handler:execution_trader"
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.REDUCE_ONLY
    assert _risk_events(c) == [{
        "account": "agent_paper", "state": "REDUCE_ONLY",
        "reason": "no_handler:execution_trader", "actor": "worker_pool",
    }]


def test_worker_missing_handler_for_non_critical_agent_leaves_normal(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg(to="challenger"))

    out = worker_pool.run_once(c, {}, worker_id="w1")
    assert out["status"] == "pending"
    assert out["reason"] == "no_handler:challenger"
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.NORMAL
    assert _risk_events(c) == []


def test_worker_non_critical_handler_failure_leaves_risk_state_normal(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg(to="challenger"))

    def boom(msg):
        raise RuntimeError("handler down")

    out = worker_pool.run_once(c, {"challenger": boom}, worker_id="w1")
    assert out["status"] == "pending"
    assert risk_state.get_state(c, "agent_paper") == risk_state.RiskState.NORMAL
    assert _risk_events(c) == []


def test_failed_step_is_redispatched_on_next_run(tmp_path):
    c = _c(tmp_path)
    first_seen = []

    def failing_dispatch(step):
        first_seen.append(step["agent"])
        if step["agent"] == "challenger":
            raise RuntimeError("llm down")
        return {"artifacts": [], "messages": []}

    expected = [s["agent"] for s in org_roles.SYNC_STEPS["preopen"]]
    ch = expected.index("challenger")
    first = org_chair.run_sync(c, "2026-12-01", "preopen", failing_dispatch)
    assert first["ok"] is False
    assert first["failed"] == "challenger"
    assert first_seen == expected[:ch + 1]
    assert _agenda_status(c) == (["done"] * ch + ["failed"]
                                 + ["pending"] * (len(expected) - ch - 1))

    second_seen = []

    def second_dispatch(step):
        second_seen.append(step["agent"])
        return {"artifacts": [], "messages": []}

    second = org_chair.run_sync(c, "2026-12-01", "preopen", second_dispatch)
    assert second_seen == expected[ch:]
    assert second["ok"] is True
    assert _agenda_status(c) == ["done"] * len(expected)
