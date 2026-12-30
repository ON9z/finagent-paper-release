"""Prediction ledger: write at decision time, score at expiry, calibrate nightly.

Guards kept in mind while writing these:

* the write side is checked *by count and by content* (direction, entry date,
  horizon, basis truncation), not merely "an event exists";
* the no-write cases (no trade date, non-directional intent) assert zero, so a
  later implementation cannot start inventing predictions from ``date.today()``;
* the score side is paired with the opposite outcome (up/up-hit, up/down-miss,
  down/down-hit, flat-miss), so ``hit`` is a measurement rather than a constant;
* "pending" is proven by the absence of a scored event *and* by the report;
* the same-table rule is proven with deliberately different closes in the two
  tables, so a mixed pair would produce a visibly different return;
* the calibration numbers are hand-computed (0.485) instead of read back from
  the implementation.
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from src.agent import (agent_lessons, artifacts, blackboard,
                       decision_ledger as dl, proposal_builder as pb,
                       wave2_agents)

DATE = "2026-12-01"


# ---------------------------------------------------------------- fixtures ---

def _conn(path):
    c = sqlite3.connect(str(path))
    c.row_factory = sqlite3.Row
    return c


def _control(tmp_path):
    c = _conn(tmp_path / "control.db")
    for module in (dl, artifacts, blackboard, agent_lessons):
        module.init_schema(c)
    return c


def _market(tmp_path):
    c = _conn(tmp_path / "market.db")
    c.row_factory = sqlite3.Row
    return c


def _msg(mid, agent="learning_officer", trade_date=DATE):
    as_of = "2026-12-01T00:00:00+00:00"
    return {"message_id": mid, "trade_date": trade_date, "from_agent": "org_chair",
            "to_agent": agent, "kind": "request", "correlation_id": "c-" + mid,
            "deadline_ts": as_of, "as_of": as_of, "source_event_ids": [],
            "payload": {}}


def _propose(control, *, intent="BUY", symbol="600000", confidence=0.6,
             hypothesis="hypothesis", trade_date=DATE, horizon_days=None,
             decision_key=None, actor="proposal_builder"):
    return pb.propose(
        control, account="agent_paper", stage="decision", symbol=symbol,
        intent=intent, hypothesis=hypothesis, confidence=confidence,
        confidence_source="rule", snapshot_id="snap-1", actor=actor,
        decision_key=decision_key, trade_date=trade_date,
        horizon_days=horizon_days)


def _daily(market, rows, table="stock_daily"):
    market.execute('CREATE TABLE IF NOT EXISTS "%s"'
                   "(code TEXT, date TEXT, close REAL)" % table)
    market.executemany('INSERT INTO "%s" VALUES(?,?,?)' % table, rows)
    market.commit()


def _events(conn, event_type):
    return [json.loads(r[0]) for r in conn.execute(
        "SELECT payload_json FROM agent_events WHERE event_type=? ORDER BY event_id",
        (event_type,)).fetchall()]


def _count(conn, event_type):
    return conn.execute("SELECT COUNT(*) FROM agent_events WHERE event_type=?",
                        (event_type,)).fetchone()[0]


def _report(conn):
    row = conn.execute(
        "SELECT payload_json FROM agent_artifacts WHERE type='LearningReport'"
        " ORDER BY rowid DESC LIMIT 1").fetchone()
    return json.loads(row[0])


def _run_learning(control, market, mid="learn-1"):
    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).learning_officer(
        _msg(mid))


# --------------------------------------------------------------- writing ----

def test_buy_with_trade_date_writes_exactly_one_up_prediction(tmp_path):
    control = _control(tmp_path)
    long_hypothesis = "h" * 250

    did = _propose(control, confidence=0.6, hypothesis=long_hypothesis,
                   actor="agent_org_daily")

    predictions = _events(control, "Prediction")
    assert len(predictions) == 1
    assert predictions[0] == {
        "decision_id": did,
        "symbol": "600000",
        "entry_date": DATE,
        "horizon_days": 1,
        "direction": "up",
        "confidence": 0.6,
        "basis": long_hypothesis[:200],
        # Spec §8.1: scored on the close-to-close return.
        "scoring_rule": "close_to_close_return",
    }
    assert len(predictions[0]["basis"]) == 200
    row = control.execute(
        "SELECT decision_id, actor FROM agent_events WHERE event_type='Prediction'"
    ).fetchone()
    assert tuple(row) == (did, "agent_org_daily")

    # It lands after the proposal and its evidence snapshot, not before.
    order = [r[0] for r in control.execute(
        "SELECT event_type FROM agent_events WHERE decision_id=? ORDER BY event_id",
        (did,))]
    assert order == ["DecisionProposed", "EvidenceSnapshot", "Prediction"]


def test_sell_with_trade_date_is_down(tmp_path):
    control = _control(tmp_path)
    _propose(control, intent="SELL")
    (prediction,) = _events(control, "Prediction")
    assert prediction["direction"] == "down"


def test_missing_trade_date_writes_no_prediction(tmp_path):
    control = _control(tmp_path)
    did = _propose(control, trade_date=None)
    assert did.startswith("dec-")
    assert _count(control, "Prediction") == 0
    # The proposal itself is untouched: only the prediction source was skipped.
    assert _count(control, "DecisionProposed") == 1


def test_non_directional_intent_writes_no_prediction(tmp_path):
    control = _control(tmp_path)
    _propose(control, intent="HOLD")
    assert _count(control, "Prediction") == 0


@pytest.mark.parametrize("horizon", [0, 21, -1])
def test_horizon_outside_1_to_20_is_a_value_error(tmp_path, horizon):
    control = _control(tmp_path)
    with pytest.raises(ValueError):
        _propose(control, horizon_days=horizon)
    assert _count(control, "Prediction") == 0


def test_horizon_bounds_are_inclusive(tmp_path):
    control = _control(tmp_path)
    _propose(control, horizon_days=1)
    _propose(control, horizon_days=20, symbol="000001")
    horizons = sorted(p["horizon_days"] for p in _events(control, "Prediction"))
    assert horizons == [1, 20]


def test_reused_decision_key_does_not_duplicate_the_prediction(tmp_path):
    control = _control(tmp_path)
    first = _propose(control, decision_key="dec-key")
    second = _propose(control, decision_key="dec-key")

    assert second == first
    assert _count(control, "DecisionProposed") == 1
    assert _count(control, "Prediction") == 1


def test_reuse_never_writes_a_prediction_that_contradicts_the_decision(tmp_path):
    """The reviewer's scenario: a replay may pass a different symbol/side/horizon
    under the same decision key. The recorded DecisionProposed wins, and the
    reuse path must write nothing that contradicts it."""
    control = _control(tmp_path)
    first = _propose(control, decision_key="dec-key", symbol="600000",
                     intent="BUY", trade_date=DATE)

    second = _propose(control, decision_key="dec-key", symbol="000001",
                      intent="SELL", trade_date="2026-12-02", horizon_days=2)

    assert second == first
    assert _count(control, "EvidenceSnapshot") == 1
    predictions = _events(control, "Prediction")
    assert len(predictions) == 1
    assert predictions[0]["decision_id"] == first
    assert (predictions[0]["symbol"], predictions[0]["direction"],
            predictions[0]["entry_date"], predictions[0]["horizon_days"]) == (
            "600000", "up", DATE, 1)


def test_reuse_path_does_not_backfill_a_prediction(tmp_path):
    """If the first proposal had no trade date, a replay that supplies one must
    not retroactively invent a prediction for the already-recorded decision."""
    control = _control(tmp_path)
    _propose(control, decision_key="dec-key", trade_date=None)

    _propose(control, decision_key="dec-key")

    assert _count(control, "Prediction") == 0


def test_empty_trade_date_is_treated_as_absent(tmp_path):
    control = _control(tmp_path)
    _propose(control, trade_date="")
    assert _count(control, "Prediction") == 0
    # The proposal itself is still recorded; only the prediction source is absent.
    assert _count(control, "DecisionProposed") == 1


# --------------------------------------------------------------- scoring ----

def test_up_prediction_that_rises_is_a_hit(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    did = _propose(control, confidence=0.6)
    _daily(market, [("600000", DATE, 10.0), ("600000", "2026-12-02", 11.0)])

    _run_learning(control, market)

    scored = _events(control, "PredictionScored")
    assert len(scored) == 1
    assert scored[0] == {
        "prediction_id": f"{did}:h1",
        "decision_id": did,
        "symbol": "600000",
        "horizon_days": 1,
        "direction": "up",
        "entry_date": DATE,
        "exit_date": "2026-12-02",
        "realized_return": pytest.approx(0.1),
        "hit": True,
        "confidence": 0.6,
        "simulated": True,
    }
    row = control.execute(
        "SELECT decision_id, actor FROM agent_events"
        " WHERE event_type='PredictionScored'").fetchone()
    assert tuple(row) == (did, "learning_officer")


def test_up_prediction_that_falls_is_a_miss(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control)
    _daily(market, [("600000", DATE, 10.0), ("600000", "2026-12-02", 9.0)])

    _run_learning(control, market)

    (scored,) = _events(control, "PredictionScored")
    assert scored["hit"] is False
    assert scored["realized_return"] == pytest.approx(-0.1)


def test_down_prediction_that_falls_is_a_hit(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control, intent="SELL")
    _daily(market, [("600000", DATE, 10.0), ("600000", "2026-12-02", 8.0)])

    _run_learning(control, market)

    (scored,) = _events(control, "PredictionScored")
    assert scored["direction"] == "down"
    assert scored["hit"] is True


def test_flat_close_is_a_miss(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control, intent="SELL")
    _daily(market, [("600000", DATE, 10.0), ("600000", "2026-12-02", 10.0)])

    _run_learning(control, market)

    (scored,) = _events(control, "PredictionScored")
    assert scored["realized_return"] == 0.0
    assert scored["hit"] is False


def test_horizon_uses_the_h_th_subsequent_close(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control, horizon_days=2)
    _daily(market, [("600000", DATE, 10.0),
                    ("600000", "2026-12-02", 11.0),
                    ("600000", "2026-12-03", 12.0)])

    _run_learning(control, market)

    (scored,) = _events(control, "PredictionScored")
    assert scored["exit_date"] == "2026-12-03"
    assert scored["realized_return"] == pytest.approx(0.2)   # 10 -> 12, not 10 -> 11


def test_entry_and_exit_come_from_the_same_table(tmp_path):
    """stock_daily has the entry close but no next close; qfq has both. The
    fallback must use qfq on *both* sides, never 10.0 -> 22.0 (which would read
    as +120% and look like a real hit)."""
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control)
    _daily(market, [("600000", DATE, 10.0)], table="stock_daily")
    _daily(market, [("600000", DATE, 20.0), ("600000", "2026-12-02", 22.0)],
           table="stock_daily_qfq")

    _run_learning(control, market)

    (scored,) = _events(control, "PredictionScored")
    assert scored["realized_return"] == pytest.approx(0.1)   # 20 -> 22


def test_unexpired_prediction_stays_pending_without_an_event(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control)
    _daily(market, [("600000", DATE, 10.0)])   # no later close yet

    _run_learning(control, market)

    assert _count(control, "PredictionScored") == 0
    predictions = _report(control)["predictions"]
    assert predictions["events"] == 1
    assert predictions["scored"] == 0
    assert predictions["pending"] == 1
    assert predictions["brier"] is None
    assert all(b["n"] == 0 and b["hit_rate"] is None
               for b in predictions["buckets"])


def test_learning_officer_scores_idempotently_across_retries(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control)
    _daily(market, [("600000", DATE, 10.0), ("600000", "2026-12-02", 11.0)])

    _run_learning(control, market, mid="learn-1")
    _run_learning(control, market, mid="learn-2")

    assert _count(control, "PredictionScored") == 1


def test_same_message_retry_does_not_rescore_but_a_later_message_does(tmp_path):
    """The report artifact is immutable per message id. A same-message retry
    returns the old report and scores nothing; a later message does the work."""
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control)
    _daily(market, [("600000", DATE, 10.0)])          # entry close only

    _run_learning(control, market, mid="learn-same")
    assert _count(control, "PredictionScored") == 0
    first = _report(control)["predictions"]
    assert (first["scored"], first["pending"], first["unscorable"]) == (0, 1, 0)

    # The next-day close arrives only after the report was emitted.
    _daily(market, [("600000", "2026-12-02", 11.0)])

    _run_learning(control, market, mid="learn-same")
    assert _count(control, "PredictionScored") == 0
    assert _report(control)["predictions"] == first

    _run_learning(control, market, mid="learn-later")
    assert _count(control, "PredictionScored") == 1
    assert _report(control)["predictions"]["scored"] == 1


# --------------------------------------------------------- unscorable -------

def test_no_data_at_all_is_pending_not_unscorable(tmp_path):
    """A symbol with no rows on or after the entry date may still get data."""
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control)
    _daily(market, [("999999", DATE, 10.0)])          # table exists; symbol absent

    _run_learning(control, market)

    assert _count(control, "PredictionScored") == 0
    predictions = _report(control)["predictions"]
    assert (predictions["scored"], predictions["pending"],
            predictions["unscorable"]) == (0, 1, 0)


def test_missing_entry_with_later_data_is_unscorable(tmp_path):
    """The price region after the entry date is loaded but the entry date has no
    close: waiting can never score it."""
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control)                                  # entry_date = DATE
    _daily(market, [("600000", "2026-12-02", 11.0)])  # later data, no entry day

    _run_learning(control, market)

    assert _count(control, "PredictionScored") == 0
    predictions = _report(control)["predictions"]
    assert (predictions["scored"], predictions["pending"],
            predictions["unscorable"]) == (0, 0, 1)
    assert predictions["events"] == (predictions["scored"]
                                     + predictions["pending"]
                                     + predictions["unscorable"])


def test_empty_entry_date_prediction_is_unscorable(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    dl.append_event(control, "Prediction", {
        "decision_id": "dec-manual", "symbol": "600000", "entry_date": "",
        "horizon_days": 1, "direction": "up", "confidence": 0.6, "basis": "",
    }, decision_id="dec-manual", actor="manual")
    _daily(market, [("600000", DATE, 10.0), ("600000", "2026-12-02", 11.0)])

    _run_learning(control, market)

    predictions = _report(control)["predictions"]
    assert (predictions["scored"], predictions["pending"],
            predictions["unscorable"]) == (0, 0, 1)


def test_out_of_range_confidence_is_unscorable_not_scored(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control, confidence=1.5)
    _daily(market, [("600000", DATE, 10.0), ("600000", "2026-12-02", 11.0)])

    _run_learning(control, market)

    # It was scored in the ledger, but a 1.5 confidence cannot be bucketed.
    assert _count(control, "PredictionScored") == 1
    predictions = _report(control)["predictions"]
    assert (predictions["scored"], predictions["pending"],
            predictions["unscorable"]) == (0, 0, 1)
    assert predictions["brier"] is None
    assert sum(b["n"] for b in predictions["buckets"]) == predictions["scored"]


def test_events_split_across_scored_pending_and_unscorable(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control, symbol="600000", confidence=0.6)  # entry + next close
    _propose(control, symbol="000001", confidence=0.6)  # entry only -> pending
    _propose(control, symbol="000002", confidence=0.6)  # later data, no entry
    _daily(market, [
        ("600000", DATE, 10.0), ("600000", "2026-12-02", 11.0),
        ("000001", DATE, 10.0),
        ("000002", "2026-12-02", 10.0),
    ])

    _run_learning(control, market)

    predictions = _report(control)["predictions"]
    assert (predictions["scored"], predictions["pending"],
            predictions["unscorable"]) == (1, 1, 1)
    assert predictions["events"] == (predictions["scored"]
                                     + predictions["pending"]
                                     + predictions["unscorable"])
    assert sum(b["n"] for b in predictions["buckets"]) == predictions["scored"]


# ----------------------------------------------------------- calibration ----

def test_calibration_brier_and_buckets_are_hand_computed(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _propose(control, symbol="600000", confidence=0.6)   # 10 -> 11, hit
    _propose(control, symbol="000001", confidence=0.9)   # 10 -> 9,  miss
    _daily(market, [("600000", DATE, 10.0), ("600000", "2026-12-02", 11.0),
                    ("000001", DATE, 10.0), ("000001", "2026-12-02", 9.0)])

    _run_learning(control, market)

    predictions = _report(control)["predictions"]
    assert predictions["events"] == 2
    assert predictions["scored"] == 2
    assert predictions["pending"] == 0
    # ((0.6-1)^2 + (0.9-0)^2) / 2 = (0.16 + 0.81) / 2
    assert predictions["brier"] == pytest.approx(0.485)

    buckets = predictions["buckets"]
    assert [(b["lo"], b["hi"]) for b in buckets] == [
        (0.0, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.0001)]
    by_lo = {b["lo"]: b for b in buckets}
    assert by_lo[0.6] == {"lo": 0.6, "hi": 0.7, "n": 1, "hits": 1,
                          "hit_rate": 1.0}
    assert by_lo[0.9] == {"lo": 0.9, "hi": 1.0001, "n": 1, "hits": 0,
                          "hit_rate": 0.0}
    assert sum(b["n"] for b in buckets) == predictions["scored"]
    assert sum(b["hits"] for b in buckets) == 1
    assert predictions["scored"] == 2
    assert predictions["events"] == (predictions["scored"]
                                     + predictions["pending"]
                                     + predictions["unscorable"])


def test_bucket_edges_are_left_closed_and_1_0_is_counted(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    for symbol, confidence in (("600000", 0.0), ("000001", 0.5),
                               ("000002", 1.0)):
        _propose(control, symbol=symbol, confidence=confidence)
    _daily(market, [
        ("600000", DATE, 10.0), ("600000", "2026-12-02", 11.0),
        ("000001", DATE, 10.0), ("000001", "2026-12-02", 11.0),
        ("000002", DATE, 10.0), ("000002", "2026-12-02", 11.0),
    ])

    _run_learning(control, market)

    buckets = {b["lo"]: b for b in _report(control)["predictions"]["buckets"]}
    assert buckets[0.0]["n"] == 1          # 0.0 is in [0.0, 0.5)
    assert buckets[0.5]["n"] == 1          # 0.5 is in [0.5, 0.6), not [0.0, 0.5)
    assert buckets[0.9]["n"] == 1          # 1.0 is in [0.9, 1.0001)
    assert buckets[0.9]["hits"] == 1


# ------------------------------------------------------------- contract -----

def test_prediction_event_types_are_registered(tmp_path):
    control = _control(tmp_path)
    dl.append_event(control, "Prediction", {"decision_id": "d1"},
                    decision_id="d1", actor="t")
    dl.append_event(control, "PredictionScored", {"prediction_id": "d1:h1"},
                    decision_id="d1", actor="t")
    assert _count(control, "Prediction") == 1
    assert _count(control, "PredictionScored") == 1
