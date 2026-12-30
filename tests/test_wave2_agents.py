"""Wave 2 agents: deterministic macro / event / learning, on temp DBs only.

Each assertion is paired with a guard that keeps it from being vacuously true:

* the macro regime is computed from a 21-close series whose returns are chosen
  so risk_on / risk_off / neutral are distinguishable by the rule's own inputs;
* an absent market table yields ``regime="unknown"`` (not a fabricated trend);
* the event digest reads rows that are actually present and a completely empty
  source set yields ``events == []`` with ``note="no_event_source"``;
* the learning officer writes one ``OutcomeAttributed(simulated=true)`` from a
  real entry / next-day close pair, a second invocation writes neither a second
  outcome nor a second lesson, a missing next-day close yields no outcome, and
  no order event is ever appended.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from src.agent import (agent_lessons, artifacts, blackboard,
                       decision_ledger as dl, message_bus as mb, org_roles,
                       proposal_builder as pb, wave2_agents)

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
    c = sqlite3.connect(str(tmp_path / "market.db"))
    c.row_factory = sqlite3.Row
    return c


def _prices(values):
    """21 trading dates ending at DATE, one close per value."""
    start = date(2026, 12, 1) - timedelta(days=len(values) - 1)
    return [((start + timedelta(days=i)).isoformat(), float(v))
            for i, v in enumerate(values)]


def _series(rate, n=21):
    return [round(100.0 * (rate ** i), 6) for i in range(n)]


def _add_index(market, values, code="000300"):
    market.execute("CREATE TABLE index_daily(code TEXT, date TEXT, close REAL)")
    market.executemany("INSERT INTO index_daily VALUES(?,?,?)",
                       [(code, d, c) for d, c in _prices(values)])
    market.commit()


def _msg(mid, agent, trade_date=DATE):
    as_of = "2026-12-01T00:00:00+00:00"
    return {"message_id": mid, "trade_date": trade_date, "from_agent": "org_chair",
            "to_agent": agent, "kind": "request", "correlation_id": "c-" + mid,
            "deadline_ts": as_of, "as_of": as_of, "source_event_ids": [],
            "payload": {}}


def _artifact(conn, artifact_type):
    row = conn.execute(
        "SELECT payload_json FROM agent_artifacts WHERE type=? ORDER BY rowid DESC LIMIT 1",
        (artifact_type,)).fetchone()
    return json.loads(row[0]) if row else None


def _count(conn, event_type):
    return conn.execute("SELECT COUNT(*) FROM agent_events WHERE event_type=?",
                        (event_type,)).fetchone()[0]


# ------------------------------------------------------------- macro --------

def test_macro_risk_on_from_a_rising_low_vol_series(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _add_index(market, _series(1.005))
    analysis = wave2_agents.Wave2Handlers(control, market, trade_date=DATE)

    analysis.macro_analyst(_msg("m1", "macro_analyst"))

    state = _artifact(control, "RegimeState")
    assert state["regime"] == "risk_on"
    assert state["confidence"] > 0
    assert state["evidence"]["index"] == "000300"
    assert state["evidence"]["ret20"] == pytest.approx(1.005 ** 20 - 1, rel=1e-6)
    assert state["evidence"]["vol20"] < 0.015
    brief = _artifact(control, "MacroBrief")
    assert "000300" in brief["summary"] and "risk_on" in brief["summary"]
    assert brief["indicators"]["index"] == "000300"
    # The chair reads these keys; a missing projection would silently hide the view.
    assert blackboard.get(control, DATE, "regime")
    assert blackboard.get(control, DATE, "macro_brief")


def test_macro_risk_off_and_neutral_follow_the_rule(tmp_path):
    for values, expected in (
        (_series(0.995), "risk_off"),
        (_series(1.0), "neutral"),
    ):
        sub = tmp_path / expected
        sub.mkdir()
        control, market = _control(sub), _market(sub)
        _add_index(market, values)
        wave2_agents.Wave2Handlers(control, market, trade_date=DATE).macro_analyst(
            _msg("m2", "macro_analyst"))
        assert _artifact(control, "RegimeState")["regime"] == expected


def test_macro_with_a_short_window_is_unknown(tmp_path):
    """Two or three closes have ~0 vol; they must not fire a 0.7 risk_on."""
    control, market = _control(tmp_path), _market(tmp_path)
    _add_index(market, _series(1.005, n=3))

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).macro_analyst(
        _msg("m-short", "macro_analyst"))

    state = _artifact(control, "RegimeState")
    assert state["regime"] == "unknown" and state["confidence"] == 0
    assert state["evidence"]["ret20"] is None and state["evidence"]["vol20"] is None
    assert state["evidence"]["n_closes"] == 3
    brief = _artifact(control, "MacroBrief")
    assert brief["indicators"]["insufficient_window"] is True
    assert brief["indicators"]["n_closes"] == 3


def test_macro_falls_back_to_the_first_index_with_data(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    market.execute("CREATE TABLE index_daily(code TEXT, date TEXT, close REAL)")
    market.executemany("INSERT INTO index_daily VALUES(?,?,?)",
                       [("399006", d, c) for d, c in _prices(_series(1.005))])
    market.commit()

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).macro_analyst(
        _msg("m4", "macro_analyst"))

    state = _artifact(control, "RegimeState")
    assert state["evidence"]["index"] == "399006"
    assert state["regime"] == "risk_on"


def test_macro_without_index_data_is_unknown_not_fabricated(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    market.execute("CREATE TABLE index_daily(code TEXT, date TEXT, close REAL)")
    market.commit()

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).macro_analyst(
        _msg("m3", "macro_analyst"))

    state = _artifact(control, "RegimeState")
    assert state["regime"] == "unknown"
    assert state["confidence"] == 0
    assert state["evidence"]["ret20"] is None and state["evidence"]["vol20"] is None
    brief = _artifact(control, "MacroBrief")
    assert brief["summary"] == "no_index_data"
    assert brief["indicators"] == {}


# ------------------------------------------------------------- event --------

def _announcements(market):
    market.execute(
        "CREATE TABLE apocdata_announcements(symbol TEXT, ann_date TEXT,"
        " category TEXT, title TEXT, sentiment TEXT, importance REAL)")
    market.executemany("INSERT INTO apocdata_announcements VALUES(?,?,?,?,?,?)", [
        ("600000", DATE, "buyback", "回购公告", "positive", 0.9),
        ("000001", DATE, "warning", "业绩预亏", "negative", 0.4),
    ])
    market.commit()


def test_event_digest_reads_present_sources(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _announcements(market)
    market.execute("CREATE TABLE limitup_pool_mairui(trade_date TEXT, dm TEXT,"
                   " mc TEXT, lbc INTEGER, zf REAL)")
    market.execute("INSERT INTO limitup_pool_mairui VALUES(?,?,?,?,?)",
                   (DATE, "300750", "宁德时代", 2, 10.0))
    market.commit()

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).event_analyst(
        _msg("e1", "event_analyst"))

    digest = _artifact(control, "EventDigest")
    by_symbol = {e["symbol"]: e for e in digest["events"]}
    assert set(by_symbol) == {"600000", "000001", "300750"}
    assert by_symbol["600000"]["polarity"] == "positive"
    assert by_symbol["000001"]["polarity"] == "negative"
    assert by_symbol["300750"]["type"] == "limit_up"
    assert by_symbol["300750"]["polarity"] == "positive"
    # Weighted by importance: +0.9 announcement, -0.4 announcement, and the
    # 2-board limit-up at 0.6 + 0.08*2 = 0.76.
    assert digest["sentiment"] == pytest.approx(
        (0.9 - 0.4 + 0.76) / (0.9 + 0.4 + 0.76), abs=1e-4)
    assert digest["watchlist"][0] == "600000"
    assert digest["note"].startswith("sources:")
    assert blackboard.get(control, DATE, "event_digest")


def test_event_digest_supports_the_alias_and_zzshare_tables(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    market.execute("CREATE TABLE announcements(symbol TEXT, ann_date TEXT,"
                   " title TEXT, sentiment TEXT, importance REAL)")
    market.execute("INSERT INTO announcements VALUES('601318', ?, '增持', 'pos', 0.7)",
                   (DATE,))
    market.execute("CREATE TABLE zzshare_semantic(trade_date TEXT, symbol TEXT,"
                   " reason TEXT, sentiment REAL)")
    market.execute("INSERT INTO zzshare_semantic VALUES(?, '600519', 'hot', 0.8)",
                   (DATE,))
    market.commit()

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).event_analyst(
        _msg("e2", "event_analyst"))

    digest = _artifact(control, "EventDigest")
    by_symbol = {e["symbol"]: e for e in digest["events"]}
    assert set(by_symbol) == {"601318", "600519"}
    assert by_symbol["600519"]["type"] == "hot"
    assert all(e["polarity"] == "positive" for e in digest["events"])


def test_event_reads_the_production_announcement_shape(tmp_path):
    """Production rows carry ``sentiment='True'`` (a flag, not a polarity),
    ``sentiment_ai='利空'`` (the real polarity) and an importance on a 1-5 scale."""
    control, market = _control(tmp_path), _market(tmp_path)
    market.execute(
        "CREATE TABLE apocdata_announcements(symbol TEXT, ann_date TEXT,"
        " title TEXT, sentiment TEXT, sentiment_ai TEXT, importance INTEGER)")
    market.execute("INSERT INTO apocdata_announcements VALUES(?,?,?,?,?,?)",
                   ("600000", DATE, "公告", "True", "利空", 4))
    market.commit()

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).event_analyst(
        _msg("e5", "event_analyst"))

    digest = _artifact(control, "EventDigest")
    event = digest["events"][0]
    assert event["polarity"] == "negative"          # sentiment_ai wins
    assert event["importance"] == pytest.approx(0.8)  # 4 on a 1-5 scale
    assert digest["sentiment"] == pytest.approx(-1.0)


def test_event_blank_sentiment_ai_uses_title_keywords(tmp_path):
    """NULL/blank is "no label", not neutral; an explicit 中性 stays neutral."""
    control, market = _control(tmp_path), _market(tmp_path)
    market.execute(
        "CREATE TABLE apocdata_announcements(symbol TEXT, ann_date TEXT,"
        " title TEXT, sentiment_ai TEXT, importance INTEGER)")
    market.executemany("INSERT INTO apocdata_announcements VALUES(?,?,?,?,?)", [
        ("600000", DATE, "回购公告", None, 3),
        ("000001", DATE, "股东减持公告", "中性", 3),
    ])
    market.commit()

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).event_analyst(
        _msg("e6", "event_analyst"))

    by_symbol = {e["symbol"]: e for e in _artifact(control, "EventDigest")["events"]}
    assert by_symbol["600000"]["polarity"] == "positive"  # keyword 回购
    assert by_symbol["000001"]["polarity"] == "neutral"   # explicit 中性 wins


def test_event_digest_notes_a_present_but_unreadable_table(tmp_path):
    """A present table with an unrecognised schema is skipped with a reason,
    so "cannot read" is never reported as "nothing happened"."""
    control, market = _control(tmp_path), _market(tmp_path)
    market.execute("CREATE TABLE zzshare_semantic(foo TEXT)")
    market.commit()

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).event_analyst(
        _msg("e4", "event_analyst"))

    digest = _artifact(control, "EventDigest")
    assert digest["events"] == []
    assert "skipped:zzshare_semantic:missing_date_or_symbol" in digest["note"]


def test_event_digest_with_no_source_invents_nothing(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    market.execute("CREATE TABLE unrelated(x INTEGER)")
    market.commit()

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).event_analyst(
        _msg("e3", "event_analyst"))

    digest = _artifact(control, "EventDigest")
    assert digest["events"] == []
    assert digest["sentiment"] == 0.0
    assert digest["watchlist"] == []
    assert digest["note"] == "no_event_source"


# ----------------------------------------------------------- learning -------

def _seed_decision(control, decision_id, symbol, intent, ts, source="rule"):
    dl.append_event(control, "DecisionProposed", {
        "account": "agent_paper", "stage": "decision", "symbol": symbol,
        "intent": intent, "hypothesis": "test", "confidence": 0.7,
        "confidence_source": source,
    }, decision_id=decision_id, ts=ts)


def _daily(market, rows):
    market.execute("CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL)")
    market.executemany("INSERT INTO stock_daily VALUES(?,?,?)", rows)
    market.commit()


def test_learning_officer_writes_one_simulated_outcome_and_candidate_lesson(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _seed_decision(control, "dec-buy", "600000", "BUY", "2026-11-27T06:45:00+00:00")
    _daily(market, [("600000", "2026-11-27", 10.0),
                    ("600000", "2026-11-30", 11.0)])
    officer = wave2_agents.Wave2Handlers(control, market, trade_date=DATE)

    officer.learning_officer(_msg("l1", "learning_officer"))

    outcome = _artifact(control, "LearningReport")
    assert outcome["outcomes_total"] == 1
    assert outcome["lessons_total"] == 1
    row = control.execute(
        "SELECT payload_json FROM agent_events WHERE event_type='OutcomeAttributed'"
    ).fetchone()
    payload = json.loads(row[0])
    assert payload["simulated"] is True
    assert payload["decision_id"] == "dec-buy"
    assert payload["entry_price"] == 10.0 and payload["exit_price"] == 11.0
    assert payload["return_pct"] == pytest.approx(0.1)
    lesson = control.execute("SELECT * FROM agent_lessons").fetchone()
    assert (lesson["symbol"], lesson["feature"], lesson["applies_to"]) == (
        "600000", "rule", "entry_confidence")
    assert lesson["status"] == "candidate"
    assert lesson["ttl_days"] == 20
    # Read/write on the control DB only: no order is ever placed.
    for event_type in ("OrderIntent", "OrderSubmitted", "OrderFilled", "OrderRejected"):
        assert _count(control, event_type) == 0

    # A second run is idempotent: no duplicate outcome, lesson or event.
    officer.learning_officer(_msg("l1", "learning_officer"))
    assert _count(control, "OutcomeAttributed") == 1
    assert _count(control, "LessonEmitted") == 1
    assert control.execute("SELECT COUNT(*) FROM agent_lessons").fetchone()[0] == 1


def test_learning_officer_sell_return_uses_entry_minus_exit(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _seed_decision(control, "dec-sell", "000001", "SELL",
                   "2026-11-27T06:45:00+00:00")
    _daily(market, [("000001", "2026-11-27", 10.0),
                    ("000001", "2026-11-30", 8.0)])

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).learning_officer(
        _msg("l2", "learning_officer"))

    payload = json.loads(control.execute(
        "SELECT payload_json FROM agent_events WHERE event_type='OutcomeAttributed'"
    ).fetchone()[0])
    assert payload["side"] == "SELL"
    assert payload["return_pct"] == pytest.approx(0.2)


def test_learning_officer_skips_without_a_next_day_close(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _seed_decision(control, "dec-late", "600000", "BUY",
                   "2026-11-30T06:45:00+00:00")
    # Only the decision-date close exists: there is no next trading day yet.
    _daily(market, [("600000", "2026-11-30", 10.0)])

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).learning_officer(
        _msg("l3", "learning_officer"))

    assert _count(control, "OutcomeAttributed") == 0
    assert _count(control, "LessonEmitted") == 0
    report = _artifact(control, "LearningReport")
    assert report["outcomes_total"] == 0
    assert report["note"] == "no_outcomes"


def test_learning_prefers_payload_trade_date_over_event_ts(tmp_path):
    """A replay run on a later wall clock must value the intended trade date."""
    control, market = _control(tmp_path), _market(tmp_path)
    dl.append_event(control, "DecisionProposed", {
        "account": "agent_paper", "stage": "decision", "symbol": "600000",
        "intent": "BUY", "hypothesis": "replay", "confidence": 0.7,
        "confidence_source": "rule", "trade_date": DATE,
    }, decision_id="dec-replay", ts="2026-12-05T06:45:00+00:00")
    _daily(market, [("600000", DATE, 10.0),
                    ("600000", "2026-12-02", 11.0)])

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).learning_officer(
        _msg("l-replay", "learning_officer"))

    payload = json.loads(control.execute(
        "SELECT payload_json FROM agent_events WHERE event_type='OutcomeAttributed'"
    ).fetchone()[0])
    assert payload["entry_date"] == DATE
    assert payload["exit_date"] == "2026-12-02"
    assert payload["return_pct"] == pytest.approx(0.1)


def test_proposal_builder_records_the_target_trade_date(tmp_path):
    control = _control(tmp_path)
    pb.propose(control, account="agent_paper", stage="decision", symbol="600000",
               intent="BUY", hypothesis="x", confidence=0.6,
               confidence_source="rule", snapshot_id="snap-x",
               decision_key="dec-key", trade_date=DATE)
    payload = json.loads(control.execute(
        "SELECT payload_json FROM agent_events"
        " WHERE event_type='DecisionProposed'").fetchone()[0])
    assert payload["trade_date"] == DATE


def test_learning_ignores_decisions_without_a_matching_account(tmp_path):
    """Fail closed: no account or a foreign account is not learned."""
    control, market = _control(tmp_path), _market(tmp_path)
    ts = "2026-11-27T06:45:00+00:00"
    dl.append_event(control, "DecisionProposed", {
        "stage": "decision", "symbol": "600000", "intent": "BUY",
        "confidence": 0.7, "confidence_source": "rule",
    }, decision_id="dec-noacct", ts=ts)
    dl.append_event(control, "DecisionProposed", {
        "account": "portfolio_2", "stage": "decision", "symbol": "600000",
        "intent": "BUY", "confidence": 0.7, "confidence_source": "rule",
    }, decision_id="dec-other", ts=ts)
    _daily(market, [("600000", "2026-11-27", 10.0),
                    ("600000", "2026-11-30", 11.0)])

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).learning_officer(
        _msg("l-acct", "learning_officer"))

    assert _count(control, "OutcomeAttributed") == 0
    report = _artifact(control, "LearningReport")
    assert report["decisions_seen"] == 2
    assert report["eligible_decisions"] == 0
    assert report["note"] == "no_decisions"


def test_learning_report_retry_does_not_re_emit_after_ledger_change(tmp_path):
    """The report payload carries DB totals; a retry must return the first artifact."""
    control, market = _control(tmp_path), _market(tmp_path)
    _seed_decision(control, "dec-buy", "600000", "BUY",
                   "2026-11-27T06:45:00+00:00")
    _daily(market, [("600000", "2026-11-27", 10.0),
                    ("600000", "2026-11-30", 11.0)])
    officer = wave2_agents.Wave2Handlers(control, market, trade_date=DATE)
    msg = _msg("l-retry", "learning_officer")

    first = officer.learning_officer(msg)
    # Move the ledger so a recomputed report would have different totals.
    _seed_decision(control, "dec-late", "000001", "BUY",
                   "2026-11-30T06:45:00+00:00")
    second = officer.learning_officer(msg)

    assert second == first
    assert control.execute(
        "SELECT COUNT(*) FROM agent_artifacts WHERE type='LearningReport'"
    ).fetchone()[0] == 1
    assert blackboard.get(control, DATE, "learning_digest") == first


def test_claim_next_can_be_restricted_to_served_agents(tmp_path):
    """A partial-role drain must not claim (and dead-letter) other roles' mail."""
    c = _conn(tmp_path / "bus.db")
    mb.init_schema(c)
    now = "2026-12-01T00:00:00+00:00"

    def message(mid, agent):
        return {"message_id": mid, "trade_date": DATE, "from_agent": "chair",
                "to_agent": agent, "kind": "request", "correlation_id": "c",
                "deadline_ts": now, "as_of": now, "source_event_ids": [],
                "payload": {}}

    mb.append_message(c, message("m-macro", "macro_analyst"))
    mb.append_message(c, message("m-pm", "portfolio_manager"))

    claimed = mb.claim_next(c, "w1", agents={"portfolio_manager"})
    assert claimed["message_id"] == "m-pm"
    assert mb.claim_next(c, "w1", agents={"portfolio_manager"}) is None
    state = c.execute(
        "SELECT status, attempts FROM agent_message_state WHERE message_id='m-macro'"
    ).fetchone()
    assert tuple(state) == ("pending", 0)
    # The message was not consumed by the partial-role worker.
    assert mb.claim_next(c, "w1")["message_id"] == "m-macro"


def test_learning_officer_reports_partial_coverage(tmp_path):
    """One decision has a next-day close, another does not: say so explicitly."""
    control, market = _control(tmp_path), _market(tmp_path)
    _seed_decision(control, "dec-a", "600000", "BUY", "2026-11-27T06:45:00+00:00")
    _seed_decision(control, "dec-b", "000001", "BUY", "2026-11-30T06:45:00+00:00")
    _daily(market, [("600000", "2026-11-27", 10.0),
                    ("600000", "2026-11-30", 11.0)])

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).learning_officer(
        _msg("l5", "learning_officer"))

    report = _artifact(control, "LearningReport")
    assert report["eligible_decisions"] == 2
    assert report["covered_decisions"] == 1
    assert report["note"] == "partial_outcomes"
    assert _count(control, "OutcomeAttributed") == 1


def test_learning_officer_without_decisions_is_a_clean_noop(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    _daily(market, [("600000", "2026-11-27", 10.0)])

    wave2_agents.Wave2Handlers(control, market, trade_date=DATE).learning_officer(
        _msg("l4", "learning_officer"))

    assert _artifact(control, "LearningReport")["note"] == "no_decisions"
    assert _count(control, "OutcomeAttributed") == 0


# ------------------------------------------------------------- wiring -------

def test_roles_and_sync_steps_include_wave2():
    assert {"macro_analyst", "event_analyst", "learning_officer"} <= set(
        org_roles.WAVE2_ROLES)
    preopen = [s["agent"] for s in org_roles.SYNC_STEPS["preopen"]]
    assert preopen.index("data_steward") < preopen.index("macro_analyst")
    assert preopen.index("macro_analyst") < preopen.index("portfolio_manager")
    assert preopen.index("event_analyst") < preopen.index("portfolio_manager")
    night = [s["agent"] for s in org_roles.SYNC_STEPS["night"]]
    assert "learning_officer" in night and "ops_governor" in night
    # Wave 2 roles are non-critical: their failure must not change risk state.
    assert not ({"macro_analyst", "event_analyst", "learning_officer"}
                & org_roles.CRITICAL_AGENTS)
    assert wave2_agents.Wave2Handlers.__name__ == "Wave2Handlers"


def test_event_digest_prefers_the_freshest_limitup_table(tmp_path):
    """A stale legacy table must not shadow today's live one."""
    c = sqlite3.connect(tmp_path / "m.db")
    c.executescript("""
    CREATE TABLE limitup_pool_mairui(trade_date TEXT, dm TEXT, lbc INTEGER);
    CREATE TABLE limitup_pool_daily(trade_date TEXT, dm TEXT, lbc INTEGER);
    INSERT INTO limitup_pool_mairui VALUES('2026-12-01','600000',2);
    INSERT INTO limitup_pool_daily VALUES('2026-12-02','000001',3);
    """)
    digest = wave2_agents._event_digest(c, "2026-12-02")
    assert "limitup_pool_daily" in digest["note"]
    assert {e["symbol"] for e in digest["events"]} == {"000001"}

    # With only the legacy table it is still used (fallback, not silence).
    c.execute("DROP TABLE limitup_pool_daily")
    digest = wave2_agents._event_digest(c, "2026-12-02")
    # The stale table is the only source left; it has no row for today, so the
    # digest says so instead of inventing events.
    assert digest["note"].startswith("no_events_on_date")
    assert digest["events"] == []
