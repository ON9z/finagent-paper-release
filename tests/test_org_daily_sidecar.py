"""Daily org sidecar: one sync point, driven end to end in shadow.

The sidecar creates every control-plane schema, registers a PIT
``minute_bars`` watermark from the *bar DB's* own bar time (production keeps
``market_data.db`` and ``minute_bars.db`` split), dispatches
``org_roles.SYNC_STEPS`` through the message bus + one worker, and prints a
JSON summary. These tests run against temp DBs only.

Guards that keep the assertions from being vacuous:

* the submitted order is the PM's plan (symbol/side/quantity), so execution
  really consumed the blackboard plan rather than a default;
* ``OrderFilled == 0`` is paired with ``OrderSubmitted == 1`` and the
  ``shadow_no_execution`` reason, so "no fill" is a measurement, not a constant;
* a second run of the same sync dispatches no steps, appends no order, mints no
  decision and registers no second snapshot;
* a pre-provisioned but disabled account is *not* silently re-enabled, and the
  gateway rejects with ``account_disabled``;
* unsupported accounts, a missing market/bar DB, a missing control directory
  and a malformed bar timestamp all fail closed (non-zero, JSON);
* using the default production DB paths emits an explicit warning, and a
  missing default control DB is never silently bootstrapped.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import date, datetime

import pytest

from scripts import agent_org_daily as sidecar
from scripts import agent_org_shadow_report as shadow
from src.agent import (agent_registry as reg, decision_ledger as dl,
                       gateway_adapter, live_window, message_bus as mb,
                       org_chair, org_roles, pit_snapshot as ps,
                       proposal_builder as pb, risk_state)

DATE = "2026-12-01"

# One in-window clock per sync (local wall time). The sidecar refuses to start
# outside its window, so every fixture pins the clock instead of the machine's.
SYNC_NOW = {
    "preopen": "2026-12-01T08:00:00",
    "midday": "2026-12-01T12:05:00",
    "decision": "2026-12-01T14:45:00",
    "close": "2026-12-01T18:05:00",
    "night": "2026-12-01T20:05:00",
}
OUTSIDE_WINDOW_NOW = "2026-12-02T09:00:00"  # next morning, decision window gone

# The sidecar's non-window clock (gateway snapshot freshness via the handlers'
# now_fn). Freezing it with the bar stamp keeps this module independent of the
# wall clock; the scheduling clock stays per-sync in ``SYNC_NOW``.
BAR_STAMP = "2026-12-01T21:30:00"
FIXED_CLOCK = datetime(2026, 12, 1, 21, 30).astimezone().isoformat()


@pytest.fixture(autouse=True)
def _frozen_sidecar_clock(monkeypatch):
    monkeypatch.setattr(sidecar, "_now_clock", lambda: FIXED_CLOCK)

DECISION_TYPES = {
    "DecisionProposal", "Critique", "RiskVerdict", "ComplianceVerdict",
    "ExecutionReport",
}
ALL_EIGHT = DECISION_TYPES | {"DataHealthReport", "Reconciliation", "DailyReport"}
WAVE2_TYPES = {"RegimeState", "MacroBrief", "EventDigest"}


# ----------------------------------------------------------------- setup ----

def _conn(path):
    c = sqlite3.connect(str(path))
    c.row_factory = sqlite3.Row
    return c


def _make_market_db(path):
    """Paper portfolio only: production market_data.db has no minute_bars."""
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
    -- PIT close for the rule arm's BUY. Chosen below 10 on purpose: the
    -- fixture holds 1000 sh, so a 10.0 close would already consume the whole
    -- 10% NAV cap and the 100-share add would (correctly) be refused; 9.0
    -- leaves room for exactly the rule arm's 100 shares.
    -- P2/P3: ``execution_trader`` now runs a pretrade gate (price band / halt /
    -- limit lock) and ``data_steward`` reports real health, so the fixture
    -- carries the real column set, a full cross-section on the latest day and
    -- the full ``stocks`` universe. 000001 deliberately has no row -- the
    -- no-price sizing test depends on that.
    CREATE TABLE stock_daily(code TEXT, date TEXT, open REAL, high REAL,
      low REAL, close REAL, pre_close REAL, volume INTEGER, amount REAL,
      limit_up REAL, limit_down REAL);
    INSERT INTO stock_daily VALUES('600000', '2026-11-30', 9.0, 9.2, 8.8, 9.0,
      9.0, 1000000, 9.0e6, 9.9, 8.1);
    CREATE TABLE stocks(code TEXT PRIMARY KEY, name TEXT, market TEXT,
      is_st INTEGER);
    INSERT INTO stocks VALUES('600000', 'PFYH', 'SH', 0);
    -- Reference row only (no stock_daily row): the no-price test's symbol must
    -- pass the ST lookup so it fails at the missing quote, not at ST.
    INSERT INTO stocks VALUES('000001', 'PAYH', 'SZ', 0);
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 100000.0, 100000.0);
    INSERT INTO sim_positions VALUES(1, 3, '600000', 1000, 800, 0.0);
    """)
    c.executemany(
        "INSERT INTO stock_daily VALUES(?, '2026-11-30', 10, 10, 10, 10, 10,"
        " 1000, 1.0e4, 11, 9)",
        [(f"S{i:05d}",) for i in range(1, 121)])
    c.executemany("INSERT INTO stocks VALUES(?, ?, 'SH', 0)",
                  [(f"S{i:05d}", f"S{i}") for i in range(1, 1101)])
    c.commit()
    c.close()


def _make_minute_bars_db(path, timestamp=None):
    """Bar feed only: production minute_bars.db has no sim_* tables."""
    c = sqlite3.connect(str(path))
    c.execute("CREATE TABLE minute_bars(code TEXT, timestamp TEXT, close REAL,"
              " PRIMARY KEY(code, timestamp))")
    # Production stores the collector's local wall clock (naive). The default
    # stamp matches the frozen sidecar clock, so the gateway's PIT freshness
    # check holds at any real wall-clock time.
    ts = timestamp or BAR_STAMP
    c.execute("INSERT INTO minute_bars VALUES('600000', ?, 10.0)", (ts,))
    c.commit()
    c.close()


def _make_control_db(path):
    """Pre-provision the registry the way an operator would (agent_paper on).

    The sidecar must not run ``seed_defaults`` over an existing registry: that
    would upsert ``enabled=0`` and disable the account.
    """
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


def _run(control, market, bars, sync, account="agent_paper"):
    return sidecar.run(
        sync=sync, trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), account=account,
        now=SYNC_NOW[sync],
    )


def _agenda(control, sync):
    c = _conn(control)
    try:
        return [r["status"] for r in c.execute(
            "SELECT status FROM org_agenda WHERE trade_date=? AND sync=?"
            " ORDER BY step_no", (DATE, sync))]
    finally:
        c.close()


def _count(control, event_type):
    c = _conn(control)
    try:
        return c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type=?",
                         (event_type,)).fetchone()[0]
    finally:
        c.close()


def _snapshot_count(control):
    c = _conn(control)
    try:
        return c.execute("SELECT COUNT(*) FROM data_snapshots"
                         " WHERE source='minute_bars'").fetchone()[0]
    finally:
        c.close()


# ------------------------------------------------------------ core path ----

def test_decision_sync_is_a_shadow_day_and_is_resumable(dbs):
    control, market, bars = dbs
    first = _run(control, market, bars, "decision")

    assert first["ok"] is True
    assert first["sync"] == "decision" and first["date"] == DATE
    assert first["messages_processed"] == 6
    assert DECISION_TYPES <= set(first["artifacts_by_type"])
    assert first["orders"] == {
        "submitted": 1, "filled": 0,
        "rejected_by_reason": {"shadow_no_execution": 1},
    }
    assert first["risk_state"] == "NORMAL"
    assert first["steps"]["failed"] is None
    assert first["snapshot_id"]
    assert _agenda(control, "decision") == ["done"] * 6

    c = _conn(control)
    try:
        # I4: one stable decision id, not one per run.
        assert c.execute(
            "SELECT COUNT(*) FROM agent_events WHERE event_type='DecisionProposed'"
        ).fetchone()[0] == 1
        submitted = json.loads(c.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='OrderSubmitted'").fetchone()[0])
        # The order is the PM's plan, not a default.
        assert (submitted["symbol"], submitted["side"], submitted["quantity"]) == (
            "600000", "BUY", 100)
        # Nothing force-enabled or disabled the provisioned account.
        assert c.execute("SELECT enabled FROM agent_accounts WHERE name='agent_paper'"
                         ).fetchone()[0] == 1
    finally:
        c.close()
    assert _count(control, "OrderFilled") == 0
    assert _snapshot_count(control) == 1

    # Resumable: a re-run of a finished sync dispatches nothing and orders nothing.
    second = _run(control, market, bars, "decision")
    assert second["ok"] is True
    assert second["steps"]["dispatched"] == []
    assert second["messages_processed"] == 0
    assert second["worker_runs"] == 0
    assert _agenda(control, "decision") == ["done"] * 6
    assert _count(control, "OrderSubmitted") == 1
    # The re-run also seeds the decision; the stable key must keep it at one.
    assert _count(control, "DecisionProposed") == 1
    # And the PIT watermark is stable per (date, bar time): no second row.
    assert second["snapshot_id"] == first["snapshot_id"]
    assert _snapshot_count(control) == 1


def test_preopen_decision_close_cover_all_eight_artifact_types(dbs):
    control, market, bars = dbs
    totals = {}
    for sync in ("preopen", "decision", "close"):
        summary = _run(control, market, bars, sync)
        assert summary["ok"] is True
        assert _agenda(control, sync) == ["done"] * summary["steps"]["total"]
        for artifact_type, n in summary["artifacts_by_type"].items():
            totals[artifact_type] = totals.get(artifact_type, 0) + n

    # Wave 1's eight types plus the Wave 2 preopen views (macro/event).
    assert ALL_EIGHT <= set(totals)
    assert WAVE2_TYPES <= set(totals)
    assert totals["Reconciliation"] == 1 and totals["DailyReport"] == 1
    assert totals["RegimeState"] == 1 and totals["MacroBrief"] == 1
    assert totals["EventDigest"] == 1
    assert _count(control, "OrderSubmitted") == 1
    assert _count(control, "OrderFilled") == 0

    # Settlement really wrote the NAV row (not just an artifact).
    c = _conn(market)
    try:
        assert c.execute(
            "SELECT COUNT(*) FROM sim_daily_snapshots WHERE date=?", (DATE,)
        ).fetchone()[0] == 1
    finally:
        c.close()


def test_midday_is_canonical_in_org_roles(dbs):
    """The midday agenda lives in org_roles.SYNC_STEPS; the sidecar must not mutate it."""
    control, market, bars = dbs
    assert "midday" in org_roles.SYNC_STEPS
    before = {key: list(value) for key, value in org_roles.SYNC_STEPS.items()}

    summary = _run(control, market, bars, "midday")

    assert summary["ok"] is True
    assert summary["steps"]["total"] == len(org_roles.SYNC_STEPS["midday"]) == 3
    assert set(summary["artifacts_by_type"]) == {
        "DataHealthReport", "DecisionProposal", "RiskVerdict"}
    assert summary["orders"]["submitted"] == 0
    # No runtime registration / mutation of the canonical table.
    assert org_roles.SYNC_STEPS == before


def test_preopen_wave2_publishes_regime_and_event_digest(dbs):
    """Wave 2 is on by default; missing optional sources are noted, not fatal."""
    control, market, bars = dbs
    summary = _run(control, market, bars, "preopen")

    assert summary["ok"] is True
    assert summary["wave2"] is True
    assert WAVE2_TYPES <= set(summary["artifacts_by_type"])

    c = _conn(control)
    try:
        keys = {r["key"]: r["artifact_id"] for r in c.execute(
            "SELECT key, artifact_id FROM agent_blackboard WHERE trade_date=?",
            (DATE,))}
        assert {"regime", "macro_brief", "event_digest"} <= set(keys)
        state = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?",
            (keys["regime"],)).fetchone()[0])
        digest = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?",
            (keys["event_digest"],)).fetchone()[0])
    finally:
        c.close()

    # The fixture has no index_daily and no event source: say so, invent nothing.
    assert state["regime"] == "unknown" and state["confidence"] == 0
    assert digest["events"] == [] and digest["note"] == "no_event_source"


def test_night_learning_officer_closes_the_outcome_loop(dbs):
    control, market, bars = dbs
    c = _conn(market)
    try:
        c.executemany("INSERT INTO stock_daily(code,date,close) VALUES(?,?,?)", [
            ("000001", "2026-11-27", 10.0),
            ("000001", "2026-11-30", 11.0),
        ])
        c.commit()
    finally:
        c.close()
    c = _conn(control)
    try:
        dl.init_schema(c)
        dl.append_event(c, "DecisionProposed", {
            "account": "agent_paper", "stage": "decision", "symbol": "000001",
            "intent": "BUY", "hypothesis": "night test", "confidence": 0.7,
            "confidence_source": "rule",
        }, decision_id="dec-night", ts="2026-11-27T06:45:00+00:00")
    finally:
        c.close()

    summary = _run(control, market, bars, "night")

    assert summary["ok"] is True
    # O4-C appended meta_auditor + strategy_evolver to the night sync.
    assert summary["steps"]["total"] == 4
    assert {"LearningReport", "DailyReport"} <= set(summary["artifacts_by_type"])
    assert _count(control, "OutcomeAttributed") == 1
    assert _count(control, "LessonEmitted") == 1
    # The learning officer never trades.
    for event_type in ("OrderIntent", "OrderSubmitted", "OrderFilled", "OrderRejected"):
        assert _count(control, event_type) == 0

    c = _conn(control)
    try:
        payload = json.loads(c.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='OutcomeAttributed'").fetchone()[0])
        assert payload["simulated"] is True
        assert payload["return_pct"] == pytest.approx(0.1)
        lesson = c.execute(
            "SELECT symbol, feature, applies_to, status, ttl_days"
            " FROM agent_lessons").fetchone()
        assert tuple(lesson) == ("000001", "rule", "entry_confidence",
                                 "candidate", 20)
    finally:
        c.close()

    # A re-run of the finished night sync dispatches nothing and duplicates nothing.
    second = _run(control, market, bars, "night")
    assert second["steps"]["dispatched"] == []
    assert _count(control, "OutcomeAttributed") == 1
    assert _count(control, "LessonEmitted") == 1


def test_no_wave2_rerun_does_not_inherit_wave2_step_statuses(dbs, monkeypatch):
    """Filtered steps keep canonical step_no, so a removed step's status cannot
    alias onto its successor and silently skip the PM."""
    from src.agent import wave2_agents

    control, market, bars = dbs

    def boom(self, msg):
        raise RuntimeError("event down")

    monkeypatch.setattr(wave2_agents.Wave2Handlers, "event_analyst", boom)
    first = _run(control, market, bars, "preopen")
    assert first["ok"] is False
    assert first["steps"]["failed"] == "event_analyst"
    monkeypatch.undo()

    second = sidecar.run(
        sync="preopen", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), wave2=False,
        now=SYNC_NOW["preopen"])

    assert second["ok"] is True
    assert [d["agent"] for d in second["steps"]["dispatched"]] == [
        "portfolio_manager", "challenger", "risk_officer", "compliance_officer"]

    c = _conn(control)
    try:
        statuses = {r["agent"]: r["status"] for r in c.execute(
            "SELECT agent, status FROM org_agenda"
            " WHERE trade_date=? AND sync='preopen'", (DATE,))}
    finally:
        c.close()
    assert statuses["macro_analyst"] == "done"
    assert statuses["event_analyst"] == "failed"
    assert statuses["portfolio_manager"] == "done"


def test_no_wave2_drain_leaves_wave2_messages_pending(dbs):
    """A --no-wave2 drain must not claim mail for a role it cannot serve."""
    control, market, bars = dbs
    now = "2026-12-01T00:00:00+00:00"
    c = _conn(control)
    try:
        mb.init_schema(c)
        mb.append_message(c, {
            "message_id": "left-macro", "trade_date": DATE,
            "from_agent": "org_chair", "to_agent": "macro_analyst",
            "kind": "request", "correlation_id": "left",
            "deadline_ts": "2026-12-01T00:10:00+00:00", "as_of": now,
            "source_event_ids": [], "payload": {},
        })
    finally:
        c.close()

    summary = sidecar.run(
        sync="preopen", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), wave2=False,
        now=SYNC_NOW["preopen"])

    assert summary["ok"] is True
    c = _conn(control)
    try:
        row = c.execute(
            "SELECT status, attempts FROM agent_message_state"
            " WHERE message_id='left-macro'").fetchone()
    finally:
        c.close()
    assert tuple(row) == ("pending", 0)


def test_wave2_flag_defaults_on_and_can_be_disabled():
    parser = sidecar._build_parser()
    assert parser.parse_args(["--sync", "preopen"]).wave2 is True
    assert parser.parse_args(["--sync", "preopen", "--wave2"]).wave2 is True
    assert parser.parse_args(["--sync", "preopen", "--no-wave2"]).wave2 is False


def test_wave2_can_be_disabled(dbs):
    control, market, bars = dbs
    summary = sidecar.run(
        sync="preopen", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), wave2=False,
        now=SYNC_NOW["preopen"])

    assert summary["ok"] is True
    assert summary["wave2"] is False
    assert summary["steps"]["total"] == 5
    assert not (WAVE2_TYPES & set(summary["artifacts_by_type"]))


def test_production_split_db_layout_is_supported(dbs):
    """sim_* lives in --market-db; minute_bars lives in --minute-bars-db."""
    control, market, bars = dbs
    c = _conn(market)
    try:
        assert "minute_bars" not in {r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        c.close()
    c = _conn(bars)
    try:
        assert "sim_portfolios" not in {r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        c.close()
    assert _run(control, market, bars, "decision")["ok"] is True


# ------------------------------------------------------------- guards ------

def test_a_critical_handler_failure_is_not_reported_as_success(dbs, monkeypatch):
    """The dispatch check must surface a dead-lettered step, not swallow it.

    ``risk_officer`` is a critical role: its failure both fails the agenda step
    and (via org_chair) degrades the account to REDUCE_ONLY. Execution must not
    run afterwards, so no order is submitted.
    """
    from src.agent import org_handlers

    control, market, bars = dbs

    def boom(self, msg):
        raise RuntimeError("verdict unavailable")

    monkeypatch.setattr(org_handlers.Wave1Handlers, "risk_officer", boom)
    summary = _run(control, market, bars, "decision")

    assert summary["ok"] is False
    assert summary["steps"]["failed"] == "risk_officer"
    assert summary["risk_state"] == "REDUCE_ONLY"
    assert summary["orders"]["submitted"] == 0
    # The worker's retry and the chair may each write the degradation; what
    # matters is that every write names the real cause and the state sticks.
    c = _conn(control)
    try:
        reasons = {json.loads(r[0])["reason"] for r in c.execute(
            "SELECT payload_json FROM agent_events WHERE event_type='RiskStateChanged'")}
    finally:
        c.close()
    assert reasons == {"agent_failed:risk_officer"}
    # Agenda records the real cause; later steps never ran (P1 added the
    # quant_researcher step after the PM).
    assert _agenda(control, "decision") == [
        "done", "done", "done", "failed", "pending", "pending"]


def test_disabled_account_is_not_silently_reenabled(tmp_path):
    control = tmp_path / "control.db"
    market = tmp_path / "market.db"
    bars = tmp_path / "minute_bars.db"
    _make_control_db(control)
    _make_market_db(market)
    _make_minute_bars_db(bars)
    c = _conn(control)
    reg.set_enabled(c, "agent_paper", False)
    c.close()

    summary = _run(control, market, bars, "decision")

    assert summary["ok"] is True  # the org completed; no order was authorised
    assert summary["orders"]["submitted"] == 0
    assert summary["orders"]["rejected_by_reason"] == {"account_disabled": 1}
    c = _conn(control)
    try:
        assert c.execute("SELECT enabled FROM agent_accounts WHERE name='agent_paper'"
                         ).fetchone()[0] == 0
    finally:
        c.close()


def test_unsupported_account_is_rejected(dbs, capsys):
    control, market, bars = dbs
    with pytest.raises(sidecar.SidecarError, match="only 'agent_paper' is routed"):
        _run(control, market, bars, "decision", account="portfolio_2")

    rc = sidecar.main(["--sync", "decision", "--date", DATE,
                       "--control-db", str(control), "--market-db", str(market),
                       "--minute-bars-db", str(bars), "--account", "portfolio_2",
                       "--now", SYNC_NOW["decision"]])
    assert rc != 0
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert "only 'agent_paper' is routed" in payload["error"]


def test_missing_market_db_fails_closed(dbs, capsys):
    control, _market, bars = dbs
    missing = control.parent / "absent_market.db"

    with pytest.raises(sidecar.SidecarError, match="market DB not found"):
        sidecar.run(sync="decision", trade_date=DATE, control_db=str(control),
                    market_db=str(missing), minute_bars_db=str(bars),
                    now=SYNC_NOW["decision"])

    rc = sidecar.main(["--sync", "decision", "--date", DATE,
                       "--control-db", str(control), "--market-db", str(missing),
                       "--minute-bars-db", str(bars),
                       "--now", SYNC_NOW["decision"]])
    assert rc != 0
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert "market DB not found" in payload["error"]


def test_missing_minute_bars_db_fails_closed(dbs):
    control, market, _bars = dbs
    missing = control.parent / "absent_bars.db"
    with pytest.raises(sidecar.SidecarError, match="minute-bars DB not found"):
        sidecar.run(sync="decision", trade_date=DATE, control_db=str(control),
                    market_db=str(market), minute_bars_db=str(missing),
                    now=SYNC_NOW["decision"])


def test_market_db_missing_required_tables_fails_closed(tmp_path):
    market = tmp_path / "market.db"
    sqlite3.connect(str(market)).close()  # exists, but empty
    bars = tmp_path / "minute_bars.db"
    _make_minute_bars_db(bars)
    with pytest.raises(sidecar.SidecarError, match="sim_portfolios"):
        sidecar.run(sync="decision", trade_date=DATE,
                    control_db=str(tmp_path / "control.db"),
                    market_db=str(market), minute_bars_db=str(bars),
                    now=SYNC_NOW["decision"])


def test_missing_control_dir_fails_closed(dbs):
    control, market, bars = dbs
    bad = control.parent / "no_such_dir" / "control.db"
    with pytest.raises(sidecar.SidecarError, match="control DB directory not found"):
        sidecar.run(sync="decision", trade_date=DATE, control_db=str(bad),
                    market_db=str(market), minute_bars_db=str(bars),
                    now=SYNC_NOW["decision"])


def test_malformed_bar_timestamp_is_reported_as_json(tmp_path, capsys):
    market = tmp_path / "market.db"
    bars = tmp_path / "minute_bars.db"
    control = tmp_path / "control.db"
    _make_market_db(market)
    _make_minute_bars_db(bars, timestamp="not-a-date")

    rc = sidecar.main(["--sync", "decision", "--date", DATE,
                       "--control-db", str(control), "--market-db", str(market),
                       "--minute-bars-db", str(bars),
                       "--now", SYNC_NOW["decision"]])
    assert rc != 0
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert "Invalid isoformat" in payload["error"]


def test_default_dbs_emit_a_warning_and_still_run(dbs, monkeypatch, capsys):
    control, market, bars = dbs
    monkeypatch.setattr(sidecar, "DEFAULT_CONTROL_DB", str(control))
    monkeypatch.setattr(sidecar, "DEFAULT_MARKET_DB", str(market))
    monkeypatch.setattr(sidecar, "DEFAULT_MINUTE_BARS_DB", str(bars))

    rc = sidecar.main(["--sync", "preopen", "--date", DATE,
                       "--now", SYNC_NOW["preopen"]])

    captured = capsys.readouterr()
    assert rc == 0
    assert "WARNING" in captured.err and "default production DB" in captured.err
    assert json.loads(captured.out.strip().splitlines()[-1])["ok"] is True


def test_missing_default_control_db_is_not_bootstrapped(dbs, monkeypatch, capsys):
    _control, market, bars = dbs
    absent = market.parent / "absent_control.db"
    monkeypatch.setattr(sidecar, "DEFAULT_CONTROL_DB", str(absent))

    rc = sidecar.main(["--sync", "preopen", "--date", DATE,
                       "--market-db", str(market), "--minute-bars-db", str(bars),
                       "--now", SYNC_NOW["preopen"]])

    captured = capsys.readouterr()
    assert rc != 0
    assert not absent.exists()
    payload = json.loads(captured.out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert "refusing to create the default control DB" in payload["error"]


def test_cli_prints_a_json_summary(dbs, capsys):
    control, market, bars = dbs
    rc = sidecar.main(["--sync", "preopen", "--date", DATE,
                       "--control-db", str(control), "--market-db", str(market),
                       "--minute-bars-db", str(bars), "--account", "agent_paper",
                       "--now", SYNC_NOW["preopen"]])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["ok"] is True
    assert payload["sync"] == "preopen" and payload["date"] == DATE
    assert payload["artifacts_by_type"]


# --------------------------------------------------------------- --llm -------

class _FakeLLM:
    def __init__(self, proposals=None, ok=True, usage=None):
        self.proposals = proposals or []
        self.ok = ok
        self.last_usage = usage or {}
        self.calls = 0

    def chat_structured(self, prompt, schema, **kwargs):
        self.calls += 1
        if not self.ok:
            return {"ok": False, "parsed": None, "errors": ["invalid"]}
        return {"ok": True, "parsed": {"proposals": self.proposals}}


# O4-A: a BUY keeps compliance's T+1 check out of the way (a SELL of a symbol
# the fixture does not hold would be denied as t1_unavailable before sizing).
LLM_PROPOSAL = {"symbol": "000001", "side": "BUY", "confidence": 0.65,
                "hypothesis": "oversold", "horizon": "T+1"}


def test_llm_flag_defaults_off():
    args = sidecar._build_parser().parse_args(["--sync", "decision"])
    assert args.llm is False


def test_llm_proposal_without_a_price_fails_closed_on_sizing(dbs):
    """The LLM proposes symbol/side only; with no reachable price, sizing is 0.

    The proposal is a BUY (O4-A: a SELL of a symbol the fixture does not hold
    would stop at compliance's ``t1_unavailable`` before sizing). O2-A added a
    deterministic sizer, but this fixture's market DB has no
    ``stock_daily``/``minute_bars`` rows for 000001 (bars live in a separate DB
    the handlers do not receive). P2's pretrade gate now refuses that missing
    quote first (``pretrade:no_quote``) instead of the sizer's
    ``zero_size:no_price`` -- still no order and no gateway call.
    """
    control, market, bars = dbs
    client = _FakeLLM([LLM_PROPOSAL],
                      usage={"prompt_tokens": 800, "completion_tokens": 90})

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=client, now=SYNC_NOW["decision"])

    assert summary["ok"] is True
    assert summary["clean"] is True
    assert summary["llm"] == {"called": 1, "abstain": False, "reason": "",
                              "proposals": 1}
    assert client.calls == 1
    assert summary["orders"] == {"submitted": 0, "filled": 0,
                                 "rejected_by_reason": {}}

    c = _conn(control)
    try:
        pm = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='DecisionProposal'").fetchone()[0])
        assert (pm["symbol"], pm["side"]) == ("000001", "BUY")
        decision = json.loads(c.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='DecisionProposed'").fetchone()[0])
        assert c.execute("SELECT COUNT(*) FROM agent_events"
                         " WHERE event_type='DecisionProposed'").fetchone()[0] == 1
        assert decision["confidence_source"] == "llm"
        row = c.execute("SELECT status, actual_in, actual_out"
                        " FROM agent_budget_reservations").fetchone()
        assert tuple(row) == ("settled", 800, 90)
    finally:
        c.close()

    # Execution failed closed at the P2 pretrade gate (no quote for 000001),
    # before the sizer was asked for a quantity -- not on a gateway rejection.
    c = _conn(control)
    try:
        report = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='ExecutionReport'").fetchone()[0])
    finally:
        c.close()
    assert report["reason"] == "pretrade:no_quote"


def test_llm_abstain_is_recorded_and_places_no_order(dbs):
    control, market, bars = dbs
    client = _FakeLLM(ok=False)

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=client, now=SYNC_NOW["decision"])

    assert summary["ok"] is True
    # An abstain-only run is not a clean day: the org finished, but the LLM arm
    # never produced a usable proposal.
    assert summary["clean"] is False
    assert summary["llm"] == {"called": 1, "abstain": True,
                              "reason": "llm_schema_invalid", "proposals": 0}
    assert summary["orders"]["submitted"] == 0
    c = _conn(control)
    try:
        pm = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='DecisionProposal'").fetchone()[0])
        assert pm["abstain"] is True and "symbol" not in pm
        assert c.execute("SELECT COUNT(*) FROM agent_events"
                         " WHERE event_type='DecisionProposed'").fetchone()[0] == 0
        # No decision was seeded, but every message still carries the shared
        # execution key, so the verdict gate passes and execution fails on the
        # plan -- not with a spurious risk_veto from mismatched ids.
        shared = f"{DATE}:decision:execution_trader"
        for row in c.execute("SELECT payload_json FROM agent_messages"
                             " WHERE trade_date=?", (DATE,)):
            assert json.loads(row["payload_json"]) == {"decision_id": shared}
        report = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='ExecutionReport'").fetchone()[0])
        assert report == {"success": False, "reason": "incomplete_portfolio_plan",
                          "account": "agent_paper"}
        assert c.execute("SELECT COUNT(*) FROM agent_events"
                         " WHERE event_type='OrderSubmitted'").fetchone()[0] == 0
    finally:
        c.close()


def test_llm_rerun_after_a_complete_sync_does_not_pay_again(dbs):
    control, market, bars = dbs
    first_client = _FakeLLM([LLM_PROPOSAL])
    first = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=first_client, now=SYNC_NOW["decision"])
    assert first_client.calls == 1

    second_client = _FakeLLM([LLM_PROPOSAL])
    second = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=second_client, now=SYNC_NOW["decision"])

    assert second_client.calls == 0
    assert second["steps"]["dispatched"] == []
    assert second["llm"] == {"called": 0, "abstain": False, "reason": "",
                             "proposals": 0}
    c = _conn(control)
    try:
        assert c.execute("SELECT COUNT(*) FROM agent_budget_reservations"
                         ).fetchone()[0] == 1
        assert c.execute("SELECT COUNT(*) FROM agent_events"
                         " WHERE event_type='DecisionProposed'").fetchone()[0] == 1
    finally:
        c.close()


def test_every_step_message_and_verdict_carries_the_shared_decision_id(dbs):
    control, market, bars = dbs
    summary = _run(control, market, bars, "decision")
    expected = f"{DATE}:decision:execution_trader"
    assert summary["decision_id"] == expected

    c = _conn(control)
    try:
        messages = c.execute(
            "SELECT payload_json FROM agent_messages WHERE trade_date=?",
            (DATE,)).fetchall()
        assert len(messages) == 6
        for row in messages:
            assert json.loads(row["payload_json"]) == {"decision_id": expected}
        for artifact_type in ("RiskVerdict", "ComplianceVerdict"):
            payload = json.loads(c.execute(
                "SELECT payload_json FROM agent_artifacts WHERE type=?",
                (artifact_type,)).fetchone()[0])
            assert payload["decision_id"] == expected
            assert payload["snapshot_id"] == summary["snapshot_id"]
    finally:
        c.close()


def test_fake_proposal_is_audited_as_rule_not_llm(dbs):
    control, market, bars = dbs
    _run(control, market, bars, "decision")
    c = _conn(control)
    try:
        payload = json.loads(c.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='DecisionProposed'").fetchone()[0])
    finally:
        c.close()
    assert payload["confidence_source"] == "rule"



# --------------------------------------------------------------- alerts ----

def test_notify_off_reports_an_explicit_no_alert(dbs):
    """Default is off, and "not asked" is an explicit result, not a missing key."""
    control, market, bars = dbs
    summary = _run(control, market, bars, "decision")

    assert summary["alert"] == {"sent": False, "reasons": [], "title": "",
                                "error": ""}
    # The bookkeeping fields the alert consumes are always present.
    assert summary["risk_state"] == "NORMAL"
    assert summary["dead_letters"] == 0
    assert summary["cost"] == "normal"


def test_notify_on_hands_the_finished_summary_to_the_alert(dbs, monkeypatch):
    """Wiring check: --notify must reach org_alerts.send with the real summary."""
    control, market, bars = dbs
    seen: dict = {}
    marker = {"sent": True, "ok": True, "title": "T", "reasons": [], "error": ""}

    def fake_send(summary, already_sent=()):
        seen.update(summary)
        seen["_already_sent"] = set(already_sent)
        return dict(marker)

    monkeypatch.setattr(sidecar.org_alerts, "send", fake_send)
    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), notify=True,
        now=SYNC_NOW["decision"])

    assert summary["alert"] == marker
    # The alert is composed from the completed summary, not a stub.
    assert seen["clean"] is True
    assert seen["steps"]["total"] == 6
    assert seen["risk_state"] == "NORMAL"
    assert seen["dead_letters"] == 0
    assert seen["cost"] == "normal"


def test_alert_bookkeeping_fails_soft_without_its_tables():
    """A missing table must read as 0/"unknown", never fail the sync."""
    c = sqlite3.connect(":memory:")
    try:
        assert sidecar._dead_letter_count(c, DATE) == 0
        assert sidecar._risk_state_value(c, "agent_paper") == "unknown"
        assert sidecar._cost_state_value(c, DATE) == "unknown"
    finally:
        c.close()


def test_summary_counts_this_days_dead_lettered_messages(dbs):
    control, market, bars = dbs
    _run(control, market, bars, "preopen")
    c = _conn(control)
    try:
        mb.append_message(c, {
            "message_id": "dead-1", "trade_date": DATE,
            "from_agent": "org_chair", "to_agent": "ops_governor",
            "kind": "request", "correlation_id": "dead",
            "deadline_ts": "2026-12-01T00:10:00+00:00",
            "as_of": "2026-12-01T00:00:00+00:00",
            "source_event_ids": [], "payload": {},
        })
        c.execute("UPDATE agent_message_state SET status='failed'"
                  " WHERE message_id='dead-1'")
        c.commit()
    finally:
        c.close()

    summary = _run(control, market, bars, "night")
    assert summary["dead_letters"] == 1


def test_cli_notify_flag_sends_the_finished_summary(dbs, monkeypatch, capsys):
    """Real argparse/main path: --notify reaches org_alerts.send and lands in JSON."""
    control, market, bars = dbs
    calls: list[dict] = []
    marker = {"sent": True, "ok": True, "title": "T",
              "reasons": ["clean_false"], "error": ""}

    def fake_send(summary, already_sent=()):
        calls.append(summary)
        return dict(marker)

    monkeypatch.setattr(sidecar.org_alerts, "send", fake_send)
    rc = sidecar.main([
        "--sync", "decision", "--date", DATE,
        "--control-db", str(control), "--market-db", str(market),
        "--minute-bars-db", str(bars), "--notify",
        "--now", SYNC_NOW["decision"]])

    assert rc == 0
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["alert"] == marker
    assert len(calls) == 1
    # The alert saw the completed summary, not a stub.
    assert calls[0]["clean"] is True
    assert calls[0]["steps"]["total"] == 6
    assert calls[0]["risk_state"] == "NORMAL"
    assert calls[0]["dead_letters"] == 0
    assert calls[0]["cost"] == "normal"


def test_cli_without_notify_never_calls_the_alert(dbs, monkeypatch, capsys):
    control, market, bars = dbs

    def unchecked(summary):
        raise AssertionError(
            "org_alerts.send must not be called without --notify")

    monkeypatch.setattr(sidecar.org_alerts, "send", unchecked)
    rc = sidecar.main([
        "--sync", "decision", "--date", DATE,
        "--control-db", str(control), "--market-db", str(market),
        "--minute-bars-db", str(bars),
        "--now", SYNC_NOW["decision"]])

    assert rc == 0
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["alert"] == {"sent": False, "reasons": [], "title": "",
                                "error": ""}


# ------------------------------------------------------- sync windows ------

def test_sync_windows_are_the_documented_local_ranges():
    expected = {
        "preopen": ("07:00-09:30", "2026-12-01T07:00:00", "2026-12-01T06:59:00"),
        "midday": ("11:00-13:30", "2026-12-01T13:30:00", "2026-12-01T13:31:00"),
        "decision": ("13:30-15:30", "2026-12-01T14:45:00", "2026-12-01T09:00:00"),
        "close": ("17:00-19:30", "2026-12-01T18:05:00", "2026-12-01T16:59:00"),
        "night": ("19:30-23:30", "2026-12-01T23:30:00", "2026-12-01T23:31:00"),
    }
    for sync, (text, inside, outside) in expected.items():
        assert sidecar._window_text(sync) == text
        assert sidecar._sync_window_ok(sync, inside) is True
        assert sidecar._sync_window_ok(sync, outside) is False
    # The bounds are second-precise: the closing minute itself (09:30:00) is
    # inside; any later second in that minute is outside.
    assert sidecar._sync_window_ok("preopen", "2026-12-01T09:30:00") is True
    assert sidecar._sync_window_ok("preopen", "2026-12-01T09:30:01") is False
    assert sidecar._sync_window_ok("preopen", "2026-12-01T09:30:59") is False
    assert sidecar._sync_window_ok("night", "2026-12-01T23:30:00") is True
    assert sidecar._sync_window_ok("night", "2026-12-01T23:30:01") is False
    # An unreadable clock is fail-closed; so is an unknown sync.
    assert sidecar._sync_window_ok("decision", "not-a-clock") is False
    assert sidecar._sync_window_ok("bogus", "2026-12-01T14:45:00") is False


def test_outside_sync_window_refuses_with_no_steps(dbs, capsys):
    """The 14:45 decision run at 09:00 the next morning: rc 2, zero writes."""
    control, market, bars = dbs
    rc = sidecar.main([
        "--sync", "decision", "--date", DATE,
        "--control-db", str(control), "--market-db", str(market),
        "--minute-bars-db", str(bars), "--now", OUTSIDE_WINDOW_NOW])

    assert rc == 2
    captured = capsys.readouterr()
    assert "outside_sync_window" in captured.err
    payload = json.loads(captured.out.strip().splitlines()[-1])
    assert payload["ok"] is False
    assert payload["note"] == "outside_sync_window"
    assert "decision" in payload["error"]

    c = _conn(control)
    try:
        tables = {r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        events = 0
        if "agent_events" in tables:
            events = c.execute(
                "SELECT COUNT(*) FROM agent_events WHERE event_type='RunStarted'"
            ).fetchone()[0]
    finally:
        c.close()
    assert "org_agenda" not in tables
    assert events == 0


def test_outside_sync_window_raises_for_direct_callers(dbs):
    control, market, bars = dbs
    with pytest.raises(sidecar.OutsideSyncWindow, match="outside_sync_window"):
        sidecar.run(sync="decision", trade_date=DATE, control_db=str(control),
                    market_db=str(market), minute_bars_db=str(bars),
                    now=OUTSIDE_WINDOW_NOW)


def test_inside_sync_window_still_runs(dbs):
    """Paired positive: the same run at 14:45 dispatches all six steps."""
    control, market, bars = dbs
    summary = _run(control, market, bars, "decision")
    assert summary["ok"] is True
    assert _agenda(control, "decision") == ["done"] * 6


# ------------------------------------------------------ holiday guard ------

class _FakeCalendar:
    """Stand-in for ``TradingCalendar``: no cache, no akshare, no clock."""

    def __init__(self, *, fallback=False, trading=None, start=None, end=None):
        self.is_fallback = fallback
        self._trading = None if trading is None else set(trading)
        # ``TradingCalendar`` keeps its loaded dates here; the guard reads the
        # min/max to tell "not a trading day" from "outside the loaded range".
        self._trading_dates = [
            start or date(2000, 1, 1),
            end or date(2100, 12, 31),
        ]

    def is_trading_day(self, day):
        if not (self._trading_dates[0] <= day <= self._trading_dates[1]):
            return False
        return True if self._trading is None else day in self._trading


def test_non_trading_day_runs_no_steps_unless_forced(dbs):
    control, market, bars = dbs
    calendar = _FakeCalendar(trading=())  # DATE is not a trading day

    blocked = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), calendar=calendar,
        now=SYNC_NOW["decision"])

    assert blocked["ok"] is True
    assert blocked["clean"] is False  # explicit: no steps ran, not a clean day
    assert blocked["note"] == "not_a_trading_day"
    assert blocked["steps"]["total"] == 0
    assert blocked["alert"]["sent"] is False
    # No control-plane schema was even created: the run returned at the door.
    c = _conn(control)
    try:
        tables = {r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        c.close()
    assert "org_agenda" not in tables

    forced = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), calendar=calendar,
        force=True, now=SYNC_NOW["decision"])

    assert forced["ok"] is True
    assert forced["note"] == ""
    assert forced["steps"]["total"] == 6
    assert _agenda(control, "decision") == ["done"] * 6


def test_fallback_calendar_proceeds_and_records_the_note(dbs):
    control, market, bars = dbs
    calendar = _FakeCalendar(fallback=True, trading=())  # cannot judge a holiday

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), calendar=calendar,
        now=SYNC_NOW["decision"])

    assert summary["ok"] is True
    assert summary["note"] == "calendar_fallback"
    assert summary["steps"]["total"] == 6


def test_date_past_the_calendar_range_proceeds_as_unknown(dbs):
    """Outside the loaded range is unknown, never "not a trading day".

    ``TradingCalendar.is_trading_day`` is a dict lookup, so a date past the
    cache end (here 2026-12-31) is absent, not a holiday. No-op'ing there would
    silently stop every 2027 sync.
    """
    control, market, bars = dbs
    calendar = _FakeCalendar(
        trading=None, start=date(2026, 1, 1), end=date(2026, 12, 31))

    summary = sidecar.run(
        sync="decision", trade_date="2027-03-01", control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), calendar=calendar,
        now=SYNC_NOW["decision"])

    assert summary["ok"] is True
    assert summary["note"] == "calendar_out_of_range"
    assert summary["steps"]["total"] == 6
    assert len(summary["steps"]["done"]) == 6


# ------------------------------------------------------- fatal alert ------

def test_fatal_sync_error_with_notify_sends_a_redacted_alert(
        tmp_path, monkeypatch, capsys):
    import src.utils.notify as notify_mod

    sent: list[tuple[str, str]] = []

    class Recorder:
        def send(self, title, text):
            sent.append((title, text))
            return True

    monkeypatch.setattr(notify_mod, "Notifier", Recorder)

    def boom(**kwargs):
        raise sidecar.SidecarError("market DB not found: D:/x?key=LEAKED")

    monkeypatch.setattr(sidecar, "run", boom)
    rc = sidecar.main([
        "--sync", "decision", "--date", DATE,
        "--control-db", str(tmp_path / "c.db"),
        "--market-db", str(tmp_path / "m.db"),
        "--minute-bars-db", str(tmp_path / "b.db"), "--notify"])

    assert rc == 2
    assert sent and sent[0][0] == f"FinAgent[decision] {DATE} fatal"
    assert "SidecarError" in sent[0][1]
    assert "LEAKED" not in sent[0][1]


def test_fatal_sync_error_without_notify_builds_no_notifier(
        tmp_path, monkeypatch, capsys):
    import src.utils.notify as notify_mod

    def fail(*args, **kwargs):
        raise AssertionError("Notifier must not be built without --notify")

    monkeypatch.setattr(notify_mod, "Notifier", fail)

    def boom(**kwargs):
        raise sidecar.SidecarError("boom")

    monkeypatch.setattr(sidecar, "run", boom)
    rc = sidecar.main([
        "--sync", "decision", "--date", DATE,
        "--control-db", str(tmp_path / "c.db"),
        "--market-db", str(tmp_path / "m.db"),
        "--minute-bars-db", str(tmp_path / "b.db")])

    assert rc == 2


# ------------------------------------------------ alert dedup (control) ----

def test_notify_records_the_attempted_reasons_and_a_rerun_is_quiet(
        dbs, monkeypatch):
    from src.agent import org_handlers
    import src.utils.notify as notify_mod

    control, market, bars = dbs
    calendar = _FakeCalendar()

    def boom(self, msg):
        raise RuntimeError("verdict unavailable")

    monkeypatch.setattr(org_handlers.Wave1Handlers, "risk_officer", boom)
    titles: list[str] = []

    class Recorder:
        def send(self, title, text):
            titles.append(title)
            return True

    monkeypatch.setattr(notify_mod, "Notifier", Recorder)

    first = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), notify=True,
        calendar=calendar, now=SYNC_NOW["decision"])

    assert first["clean"] is False
    assert first["alert"]["sent"] is True
    assert set(first["alert"]["reasons"]) == {
        "clean_false", "risk_state:reduce_only", "dead_letters"}
    c = _conn(control)
    try:
        stored = {r[0] for r in c.execute(
            "SELECT reason FROM agent_alerts_sent WHERE trade_date=?", (DATE,))}
    finally:
        c.close()
    assert stored == {"clean_false", "risk_state:reduce_only", "dead_letters"}

    second = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), notify=True,
        calendar=calendar, now=SYNC_NOW["decision"])

    assert second["clean"] is False
    assert second["alert"]["sent"] is False
    assert second["alert"]["reasons"] == []
    assert len(titles) == 1


# ------------------------------------------------- end-to-end seam test ----

class _StubLLM:
    """``chat_structured`` stand-in: one directional proposal, no network."""

    last_usage = {}

    def chat_structured(self, prompt, schema, **kwargs):
        return {"ok": True, "parsed": {"proposals": [{
            "symbol": "600000", "side": "BUY", "confidence": 0.6,
            "hypothesis": "seam", "horizon": "T+1"}]}}


def test_decision_then_night_scores_the_prediction_end_to_end(dbs):
    control, market, bars = dbs
    c = _conn(market)
    try:
        c.executemany("INSERT INTO stock_daily(code,date,close) VALUES(?,?,?)", [
            ("600000", "2026-12-01", 10.0),
            ("600000", "2026-12-02", 11.0),
        ])
        c.commit()
    finally:
        c.close()
    calendar = _FakeCalendar()

    decision = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=_StubLLM(), calendar=calendar,
        now=SYNC_NOW["decision"])

    assert decision["ok"] is True and decision["clean"] is True
    assert decision["llm"]["called"] == 1
    assert decision["llm"]["proposals"] == 1
    assert decision["decision_id"] == f"{DATE}:decision:execution_trader"

    night = sidecar.run(
        sync="night", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), calendar=calendar,
        now=SYNC_NOW["night"])

    assert night["ok"] is True
    c = _conn(control)
    try:
        row = c.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='PredictionScored'").fetchone()
        assert row is not None
        scored = json.loads(row[0])
        report = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='LearningReport' ORDER BY rowid DESC LIMIT 1"
        ).fetchone()[0])
    finally:
        c.close()

    assert scored["decision_id"] == decision["decision_id"]
    assert scored["hit"] is True
    assert scored["realized_return"] == pytest.approx(0.1)
    assert scored["entry_date"] == DATE
    assert scored["exit_date"] == "2026-12-02"

    predictions = report["predictions"]
    assert predictions["events"] == 1
    assert predictions["scored"] == 1
    assert predictions["pending"] == 0
    assert predictions["unscorable"] == 0
    # Hand-computed: confidence 0.6 on a hit => (0.6 - 1.0)^2.
    assert predictions["brier"] == pytest.approx(0.16)
    bucket = next(b for b in predictions["buckets"] if b["lo"] == 0.6)
    assert (bucket["n"], bucket["hits"], bucket["hit_rate"]) == (1, 1, 1.0)


def test_risk_state_value_reads_a_bogus_enum_as_unknown(tmp_path):
    """A stored non-enum row must not wedge summary assembly on every re-run."""
    c = _conn(tmp_path / "c.db")
    try:
        # The real schema's CHECK forbids this, so recreate it without the CHECK.
        c.execute(
            "CREATE TABLE agent_risk_state(account TEXT PRIMARY KEY,"
            " state TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',"
            " changed_by TEXT NOT NULL DEFAULT '', changed_at TEXT NOT NULL)")
        c.execute(
            "INSERT INTO agent_risk_state(account,state,changed_at)"
            " VALUES('agent_paper','BOGUS','2026-12-01T00:00:00+00:00')")
        c.commit()

        assert sidecar._risk_state_value(c, "agent_paper") == "unknown"
    finally:
        c.close()


# ------------------------------------------- C7b: exit-seeded decision id ---

def _add_exit_columns(market, *, avg_cost, current_price, holding_days=2,
                      peak_price=None):
    """Upgrade the fixture to the production position schema for 600000.

    The default ``dbs`` fixture keeps a 6-column ``sim_positions`` so every
    pre-existing test stays a no-exit day; this helper adds the exit columns
    only where a test wants a deterministic exit. The daily close for 600000
    is 9.0 (``_make_market_db``), which is what the exit rule must measure.
    """
    c = _conn(market)
    try:
        for ddl in ("avg_cost REAL", "current_price REAL",
                    "holding_days INTEGER", "peak_price REAL"):
            c.execute(f"ALTER TABLE sim_positions ADD COLUMN {ddl}")
        c.execute(
            "UPDATE sim_positions SET avg_cost=?, current_price=?,"
            " holding_days=?, peak_price=? WHERE portfolio_id=3"
            " AND symbol='600000'",
            (avg_cost, current_price, holding_days, peak_price))
        c.commit()
    finally:
        c.close()


def _exit_scenario(dbs, **overrides):
    control, market, bars = dbs
    params = {"avg_cost": 10.0, "current_price": 11.0, "holding_days": 2,
              "peak_price": 11.0}
    params.update(overrides)
    _add_exit_columns(market, **params)
    return control, market, bars


def test_exit_seed_binds_every_message_to_the_exit_key_and_executes(dbs):
    """Daily close 9.0 vs cost 10.0 = -10%: the seeded decision is the exit.

    The fake LLM proposes 600000 BUY, so a BUY decision/submit would mean the
    exit did not win. Every step message, both verdicts and the order must
    cite ``{date}:exit:600000`` or the gateway would reject decision_mismatch.
    """
    control, market, bars = _exit_scenario(dbs)
    summary = _run(control, market, bars, "decision")
    exit_key = f"{DATE}:exit:600000"

    assert summary["ok"] is True
    assert summary["decision_id"] == exit_key
    assert summary["orders"] == {
        "submitted": 1, "filled": 0,
        "rejected_by_reason": {"shadow_no_execution": 1},
    }

    c = _conn(control)
    try:
        messages = c.execute(
            "SELECT payload_json FROM agent_messages WHERE trade_date=?",
            (DATE,)).fetchall()
        assert len(messages) == 6
        for row in messages:
            assert json.loads(row["payload_json"]) == {"decision_id": exit_key}
        for artifact_type in ("RiskVerdict", "ComplianceVerdict"):
            payload = json.loads(c.execute(
                "SELECT payload_json FROM agent_artifacts WHERE type=?",
                (artifact_type,)).fetchone()[0])
            assert payload["decision_id"] == exit_key

        decisions = c.execute(
            "SELECT decision_id, payload_json FROM agent_events"
            " WHERE event_type='DecisionProposed'").fetchall()
        assert len(decisions) == 1
        assert decisions[0]["decision_id"] == exit_key
        decision = json.loads(decisions[0]["payload_json"])
        assert (decision["symbol"], decision["intent"]) == ("600000", "SELL")
        assert decision["confidence"] == 0.9
        assert decision["confidence_source"] == "rule"
        assert decision["hypothesis"].startswith("exit:stop_loss:600000:")
        # Stored current_price is a stale 11.0; the decision must record that
        # the daily close 9.0 is what fired the rule.
        assert "price=stock_daily@" in decision["hypothesis"]

        submitted = json.loads(c.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='OrderSubmitted'").fetchone()[0])
        assert (submitted["symbol"], submitted["side"],
                submitted["quantity"]) == ("600000", "SELL", 800)
        assert submitted["decision_id"] == exit_key
        report = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='ExecutionReport'").fetchone()[0])
        assert report == {"success": False, "reason": "shadow_no_execution",
                          "account": "agent_paper"}
    finally:
        c.close()


def test_exit_decision_re_run_reuses_the_exit_key_and_appends_nothing(dbs):
    control, market, bars = _exit_scenario(dbs)
    exit_key = f"{DATE}:exit:600000"
    first = _run(control, market, bars, "decision")
    second = _run(control, market, bars, "decision")

    assert first["decision_id"] == exit_key
    assert second["decision_id"] == exit_key
    assert second["steps"]["dispatched"] == []
    assert second["messages_processed"] == 0
    assert _count(control, "DecisionProposed") == 1
    assert _count(control, "OrderSubmitted") == 1
    assert _count(control, "OrderFilled") == 0


def test_no_exit_day_keeps_the_sync_decision_key(dbs):
    """Daily close 9.0 vs cost 8.0 = +12.5% (no rule); the stale stored 11.0
    would read +37.5% (take-profit) -- the fresh close must keep the day a
    no-exit day and leave the sync-derived key in charge."""
    control, market, bars = _exit_scenario(
        dbs, avg_cost=8.0, current_price=11.0, holding_days=2,
        peak_price=9.0)
    summary = _run(control, market, bars, "decision")
    sync_key = f"{DATE}:decision:execution_trader"

    assert summary["decision_id"] == sync_key
    assert summary["orders"] == {
        "submitted": 1, "filled": 0,
        "rejected_by_reason": {"shadow_no_execution": 1},
    }
    c = _conn(control)
    try:
        for row in c.execute(
                "SELECT payload_json FROM agent_messages WHERE trade_date=?",
                (DATE,)):
            assert json.loads(row["payload_json"]) == {"decision_id": sync_key}
        decisions = c.execute(
            "SELECT decision_id, payload_json FROM agent_events"
            " WHERE event_type='DecisionProposed'").fetchall()
        assert len(decisions) == 1
        assert decisions[0]["decision_id"] == sync_key
        decision = json.loads(decisions[0]["payload_json"])
        assert (decision["symbol"], decision["intent"]) == ("600000", "BUY")
    finally:
        c.close()


# ------------------------------- C7 fix round 1: resume / clean / linkage ---

def _kill_after_pm(dbs, monkeypatch):
    """First decision attempt: messages created with the sync key, then fail."""
    from src.agent import org_handlers

    control, market, bars = dbs

    def boom(self, msg):
        raise RuntimeError("verifier down")

    monkeypatch.setattr(org_handlers.Wave1Handlers, "risk_officer", boom)
    first = _run(control, market, bars, "decision")
    monkeypatch.undo()

    assert first["ok"] is False
    assert first["steps"]["failed"] == "risk_officer"
    assert first["decision_id"] == f"{DATE}:decision:execution_trader"
    c = _conn(control)
    try:
        assert sidecar._stored_sync_decision(c, DATE, "decision") == \
            f"{DATE}:decision:execution_trader"
    finally:
        c.close()
    return control, market, bars


def test_resume_after_pm_kill_aborts_when_an_exit_appears(dbs, monkeypatch):
    """The measured scenario: kill after the PM, then a stop-loss appears.

    The first attempt's messages cite the sync key; the retry would compute the
    exit key. Switching silently is refused (no steps dispatched), the sync
    stays incomplete (not a silent clean), and the next day seals cleanly.
    """
    control, market, bars = _kill_after_pm(dbs, monkeypatch)
    _add_exit_columns(market, avg_cost=10.0, current_price=11.0,
                      holding_days=2, peak_price=11.0)

    with pytest.raises(sidecar.ResumeDecisionConflict) as excinfo:
        _run(control, market, bars, "decision")
    assert excinfo.value.note == "resume_decision_conflict"
    assert "resume_decision_conflict" in str(excinfo.value)
    assert "no steps dispatched" in str(excinfo.value)

    c = _conn(control)
    try:
        # No silent clean: the sync is still incomplete, the decision id is the
        # first attempt's, and the retry placed no order under either key.
        assert not sidecar._sync_complete(
            c, DATE, "decision", sidecar._sync_steps("decision", True))
        assert sidecar._stored_sync_decision(c, DATE, "decision") == \
            f"{DATE}:decision:execution_trader"
        assert c.execute(
            "SELECT COUNT(*) FROM agent_events"
            " WHERE event_type='OrderSubmitted'").fetchone()[0] == 0
        assert c.execute(
            "SELECT COUNT(*) FROM agent_events WHERE event_type="
            "'DecisionProposed' AND decision_id LIKE ?",
            (f"{DATE}:exit:%",)).fetchone()[0] == 0
    finally:
        c.close()

    # The next trade date has its own row and seeds under its own exit key.
    next_run = sidecar.run(
        sync="decision", trade_date="2026-12-02", control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars),
        now="2026-12-02T14:45:00")
    assert next_run["ok"] is True
    c = _conn(control)
    try:
        assert sidecar._stored_sync_decision(
            c, "2026-12-02", "decision") == "2026-12-02:exit:600000"
    finally:
        c.close()


def test_resume_conflict_cli_is_rc2_with_note_and_stderr(
        dbs, monkeypatch, capsys):
    control, market, bars = _kill_after_pm(dbs, monkeypatch)
    _add_exit_columns(market, avg_cost=10.0, current_price=11.0,
                      holding_days=2, peak_price=11.0)

    rc = sidecar.main([
        "--sync", "decision", "--date", DATE,
        "--control-db", str(control), "--market-db", str(market),
        "--minute-bars-db", str(bars), "--now", SYNC_NOW["decision"]])

    captured = capsys.readouterr()
    payload = json.loads(captured.out.strip().splitlines()[-1])
    assert rc == 2
    assert payload["ok"] is False
    assert payload["note"] == "resume_decision_conflict"
    assert "resume_decision_conflict" in captured.err


def test_unconsummated_exit_is_not_a_clean_day(dbs, monkeypatch):
    """A seeded exit with no price never orders: clean=false + exit note.

    No ``stock_daily`` row for 600000 forces the stored-price fallback (-6%
    stop), and execution has no reachable quote, so the pretrade gate refuses
    with ``pretrade:no_quote``. The day must not certify clean.
    """
    control, market, bars = dbs
    _add_exit_columns(market, avg_cost=10.0, current_price=9.4,
                      holding_days=2, peak_price=9.4)
    c = _conn(market)
    try:
        c.execute("DELETE FROM stock_daily WHERE code='600000'")
        c.commit()
    finally:
        c.close()

    seen = {}
    monkeypatch.setattr(sidecar.org_alerts, "send",
                        lambda summary, already_sent=(): seen.setdefault(
                            "summary", summary) or {
                                "sent": True, "reasons": ["clean_false"],
                                "title": "t", "error": ""})
    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), notify=True,
        now=SYNC_NOW["decision"])

    assert summary["ok"] is True
    assert summary["clean"] is False
    assert summary["note"] == "exit_not_executed:pretrade:no_quote"
    assert summary["orders"] == {"submitted": 0, "filled": 0,
                                 "rejected_by_reason": {}}
    assert summary["decision_id"] == f"{DATE}:exit:600000"
    # The alert was handed the real summary, and clean_false is its reason.
    assert seen["summary"] is summary
    assert "clean_false" in sidecar.org_alerts.compose_alert(seen["summary"])[
        "reasons"]

    c = _conn(control)
    try:
        decision = json.loads(c.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='DecisionProposed'").fetchone()[0])
        assert "price=position@" in decision["hypothesis"]
        report = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='ExecutionReport'").fetchone()[0])
        assert report["reason"] == "pretrade:no_quote"
    finally:
        c.close()


def test_existing_decision_key_uses_the_sync_messages_not_a_same_day_exit(dbs):
    """A preopen exit decision must not be adopted by a decision sync that was
    sealed under the sync key: the messages are the authority."""
    control, market, bars = dbs
    c = _conn(control)
    try:
        sidecar._init_schemas(c)
        sidecar._ensure_registry(c, "agent_paper")
        pb.propose(
            c, account="agent_paper", stage="exit", symbol="600000",
            intent="SELL", hypothesis="exit:stop_loss:600000:x",
            confidence=0.9, confidence_source="rule", snapshot_id="",
            actor="preopen", decision_key=f"{DATE}:exit:600000",
            trade_date=DATE)
    finally:
        c.close()

    assert _run(control, market, bars, "decision")["ok"] is True

    c = _conn(control)
    try:
        key = sidecar._existing_decision_key(
            c, DATE, "decision", sidecar._sync_steps("decision", True))
    finally:
        c.close()
    assert key == f"{DATE}:decision:execution_trader"


# ------------------------- C7 fix round 2: pre-fix upgrade path ------------

def _seed_sync_messages(control, payloads):
    """Pre-create this sync's messages (with the given payloads) and states."""
    c = _conn(control)
    try:
        mb.init_schema(c)
        for index, payload in enumerate(payloads, start=1):
            mb.append_message(c, {
                "message_id": f"{DATE}:decision:9:{index}",
                "trade_date": DATE,
                "from_agent": "org_chair",
                "to_agent": f"agent{index}",
                "kind": "request",
                "correlation_id": f"{DATE}:decision:agent{index}",
                "deadline_ts": f"{DATE}T14:55:00+00:00",
                "as_of": f"{DATE}T14:45:00+00:00",
                "source_event_ids": [],
                "payload": payload,
            })
    finally:
        c.close()


def _kill_during_pm_pre_fix(dbs, monkeypatch):
    """A pre-fix partial run: PM message created, decision seeded, then killed.

    ``SystemExit`` is not caught by the worker/chair (only ``Exception`` is), so
    it models a process death: the PM message is created under the sync key but
    never completes, and only that one message exists. The pre-fix control DB
    has no ``org_sync_decisions`` row; the claimed lease is reset to pending the
    way a later run would find it after expiry.
    """
    from src.agent import org_handlers

    control, market, bars = dbs
    sync_key = f"{DATE}:decision:execution_trader"

    def die(self, msg):
        raise SystemExit("killed during PM")

    monkeypatch.setattr(org_handlers.Wave1Handlers, "portfolio_manager", die)
    with pytest.raises(SystemExit):
        _run(control, market, bars, "decision")
    monkeypatch.undo()

    c = _conn(control)
    try:
        rows = c.execute(
            "SELECT payload_json FROM agent_messages WHERE trade_date=?",
            (DATE,)).fetchall()
        assert len(rows) == 1
        assert json.loads(rows[0][0]) == {"decision_id": sync_key}
        c.execute("DELETE FROM org_sync_decisions"
                  " WHERE trade_date=? AND sync='decision'", (DATE,))
        c.execute("UPDATE agent_message_state SET status='pending',"
                  " claimed_by='', lease_expired_at=NULL, attempts=0"
                  " WHERE message_id LIKE ?", (f"{DATE}:decision:%",))
        c.commit()
    finally:
        c.close()
    return control, market, bars, sync_key


def test_upgrade_path_adopts_the_key_existing_messages_cite(dbs, monkeypatch):
    """Pre-fix messages under the sync key + a now-firing exit: adopt the key
    they cite (do not record the new exit key); the run proceeds under it. The
    retried PM proposes the exit, which the gateway refuses (the cited decision
    is the pre-fix BUY) -- surfaced by exit_not_executed, never silent clean."""
    control, market, bars, sync_key = _kill_during_pm_pre_fix(dbs, monkeypatch)
    _add_exit_columns(market, avg_cost=10.0, current_price=11.0,
                      holding_days=2, peak_price=11.0)

    summary = _run(control, market, bars, "decision")

    assert summary["ok"] is True
    assert summary["decision_id"] == sync_key          # adopted, not exit key
    assert summary["clean"] is False
    assert summary["note"] == "exit_not_executed:decision_mismatch"
    assert summary["orders"]["submitted"] == 0

    c = _conn(control)
    try:
        assert sidecar._stored_sync_decision(c, DATE, "decision") == sync_key
        plan = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='DecisionProposal'").fetchone()[0])
        assert (plan["symbol"], plan["side"], plan["exit_rule"]) == (
            "600000", "SELL", "stop_loss")
        assert c.execute(
            "SELECT COUNT(*) FROM agent_events"
            " WHERE event_type='OrderSubmitted'").fetchone()[0] == 0
        # The adopted decision stays the pre-fix one (no second decision).
        decisions = c.execute(
            "SELECT decision_id FROM agent_events"
            " WHERE event_type='DecisionProposed' AND decision_id=?",
            (sync_key,)).fetchall()
        assert len(decisions) == 1
    finally:
        c.close()


@pytest.mark.parametrize("payloads", [
    [{"decision_id": f"{DATE}:decision:execution_trader"},
     {"decision_id": f"{DATE}:exit:600000"}],   # disagree
    [{"decision_id": f"{DATE}:decision:execution_trader"}, {}],  # one unreadable
    [{}],                                       # none readable
])
def test_upgrade_path_conflicting_or_unreadable_keys_abort(dbs, payloads):
    control, market, bars = dbs
    _seed_sync_messages(control, payloads)

    with pytest.raises(sidecar.ResumeDecisionConflict) as excinfo:
        _run(control, market, bars, "decision")

    assert excinfo.value.note == "resume_decision_conflict"
    assert "upgrade_path_no_key" in str(excinfo.value)


def test_upgrade_path_conflict_cli_is_rc2(dbs, capsys):
    control, market, bars = dbs
    _seed_sync_messages(control, [
        {"decision_id": f"{DATE}:decision:execution_trader"},
        {"decision_id": f"{DATE}:exit:600000"},
    ])

    rc = sidecar.main([
        "--sync", "decision", "--date", DATE,
        "--control-db", str(control), "--market-db", str(market),
        "--minute-bars-db", str(bars), "--now", SYNC_NOW["decision"]])

    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert rc == 2
    assert payload["ok"] is False
    assert payload["note"] == "resume_decision_conflict"
    assert "upgrade_path_no_key" in payload["error"]


# --------------------------- C7 fix round 3: live-start kill switch ----------

LIVE_PREV = "2026-11-30"
LIVE_UNTIL = "2026-12-05"
LIVE_ACTIVATED = "2026-11-28T09:00:00+00:00"


class _WeekdayCal:
    """A loaded, non-fallback Mon-Fri calendar (no network, no cache)."""

    is_fallback = False
    _trading_dates = [date(2026, 1, 1), date(2026, 12, 31)]

    def is_trading_day(self, day):
        return (self._trading_dates[0] <= day <= self._trading_dates[1]
                and day.weekday() < 5)


def _live_tree(tmp_path, *, armed=True, minute_bar_ts=None, daemon_ts=None):
    """Control/market/bars for a live run: feed watermarks + an armed window.

    The kill switch runs **before** ``_init_schemas``, so the fixture (not the
    run) must have registered the feed watermarks. A clean previous day keeps
    the armed-window demotion checks out of the way so the kill switch is the
    refusal under test.
    """
    root = tmp_path / "live"
    root.mkdir(parents=True, exist_ok=True)
    control, market, bars = (root / "control.db", root / "market.db",
                             root / "minute_bars.db")
    logs = root / "logs"
    logs.mkdir()
    _make_control_db(control)
    _make_market_db(market)
    c = sqlite3.connect(str(market))
    try:
        c.execute("ALTER TABLE sim_portfolios"
                  " ADD COLUMN is_active INTEGER DEFAULT 1")
        c.commit()
    finally:
        c.close()
    _make_minute_bars_db(bars)
    c = _conn(bars)
    try:
        # Inside the daily band (stock_daily pre_close 9.0, limits 9.9/8.1) and
        # with volume: the pretrade gate treats a volume-less bar as suspended.
        c.execute("ALTER TABLE minute_bars ADD COLUMN volume REAL")
        c.execute("UPDATE minute_bars SET close=9.0, volume=1000000")
        c.commit()
    finally:
        c.close()

    c = _conn(control)
    try:
        ps.init_schema(c)
        ps.register_data_snapshot(
            c, "minute_bars", minute_bar_ts or FIXED_CLOCK,
            "ref:bars", now=FIXED_CLOCK)
        ps.register_data_snapshot(
            c, "daemon_signal", daemon_ts or FIXED_CLOCK,
            "ref:daemon", now=FIXED_CLOCK)
        if armed:
            live_window.init_schema(c)
            live_window.arm(
                c, "agent_paper", LIVE_UNTIL, activated_by="test",
                confirm_token=f"ARM:agent_paper:{LIVE_UNTIL}",
                now=LIVE_ACTIVATED)
        dl.init_schema(c)
        risk_state.init_schema(c)
        org_chair.init_schema(c)
        for step_no, sync in enumerate(shadow.SYNCS):
            c.execute(
                "INSERT INTO org_agenda(trade_date,sync,step_no,agent,"
                "depends_on,status,updated_at) VALUES(?,?,?,?,?,'done',?)",
                (LIVE_PREV, sync, step_no, f"{sync}_agent", "",
                 f"{LIVE_PREV}T00:00:00+00:00"))
        c.commit()
    finally:
        c.close()
    (logs / "FinAgent_Org_PreOpen.log").write_text(
        json.dumps({"date": LIVE_PREV, "sync": "preopen", "clean": True}) + "\n",
        encoding="utf-8")
    return control, market, bars, logs


def _live_run(control, market, bars, logs, **kwargs):
    kwargs.setdefault("now", SYNC_NOW["decision"])
    kwargs.setdefault("calendar", _WeekdayCal())
    kwargs.setdefault("log_dir", str(logs))
    return sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), **kwargs)


def _live_spy(monkeypatch):
    """Never place a live fill; record the gateway call."""
    seen: list[dict] = []

    def fake_submit(conn, **kwargs):
        seen.append(kwargs)
        return gateway_adapter.OrderResult(False, "REJECTED", "", "spy")

    monkeypatch.setattr(gateway_adapter, "submit_signal", fake_submit)
    return seen


def _seed_drawdown(market):
    """Peak 100k then 80k: a 20% drawdown, above the 15% limit."""
    c = sqlite3.connect(str(market))
    try:
        c.executemany(
            "INSERT INTO sim_daily_snapshots"
            "(portfolio_id,date,total_value,daily_return) VALUES(3,?,?,?)",
            [("2026-11-27", 100000.0, 0.0),
             ("2026-11-28", 80000.0, 0.0)])
        c.commit()
    finally:
        c.close()


def _live_is_active(market):
    c = sqlite3.connect(str(market))
    try:
        return int(c.execute(
            "SELECT is_active FROM sim_portfolios WHERE name='agent_paper'"
        ).fetchone()[0])
    finally:
        c.close()


def test_live_kill_switch_drawdown_refuses_and_demotes_when_armed(
        tmp_path, monkeypatch):
    control, market, bars, logs = _live_tree(tmp_path)
    _seed_drawdown(market)
    seen = _live_spy(monkeypatch)

    with pytest.raises(sidecar.SidecarError) as excinfo:
        _live_run(control, market, bars, logs, live=True)

    assert "kill_switch" in str(excinfo.value)
    assert "drawdown:" in str(excinfo.value)
    assert seen == []                      # nothing reached the gateway
    assert _live_is_active(market) == 0    # demoted
    c = _conn(control)
    try:
        assert live_window.read_window(c, "agent_paper")["revoked_at"]
    finally:
        c.close()


def test_live_kill_switch_drawdown_cli_is_rc2_and_demotes(
        tmp_path, monkeypatch, capsys):
    clock = datetime(2026, 12, 1, 14, 45).astimezone().isoformat()
    monkeypatch.setattr(sidecar, "_now_clock", lambda: clock)
    control, market, bars, logs = _live_tree(
        tmp_path, minute_bar_ts=clock, daemon_ts=clock)
    _seed_drawdown(market)

    rc = sidecar.main([
        "--sync", "decision", "--date", DATE,
        "--control-db", str(control), "--market-db", str(market),
        "--minute-bars-db", str(bars), "--log-dir", str(logs), "--live"])

    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert rc == 2
    assert payload["ok"] is False
    assert "kill_switch" in payload["error"] and "drawdown:" in payload["error"]
    assert _live_is_active(market) == 0


def test_live_kill_switch_stale_minute_bars_refuses(tmp_path):
    control, market, bars, logs = _live_tree(
        tmp_path, minute_bar_ts="2026-11-01T21:30:00+00:00")

    with pytest.raises(sidecar.SidecarError, match="kill_switch") as excinfo:
        _live_run(control, market, bars, logs, live=True)

    assert "stale_snapshot:minute_bars" in str(excinfo.value)
    assert _live_is_active(market) == 0    # armed -> demoted


def test_live_kill_switch_clean_fixture_proceeds(tmp_path, monkeypatch):
    control, market, bars, logs = _live_tree(tmp_path)
    seen = _live_spy(monkeypatch)

    summary = _live_run(control, market, bars, logs, live=True)

    assert summary["ok"] is True and summary["live"] is True
    assert seen and seen[0]["shadow"] is False
    assert _live_is_active(market) == 1


def test_live_kill_switch_checker_exception_refuses(tmp_path, monkeypatch):
    """Fail closed: an unreadable portfolio value is a refusal, not a pass."""
    control, market, bars, logs = _live_tree(tmp_path, armed=False)
    c = sqlite3.connect(str(market))
    try:
        # SQLite's MAX() prefers TEXT over numbers: the peak becomes 'oops'
        # and the drawdown arithmetic raises.
        c.execute("INSERT INTO sim_daily_snapshots(portfolio_id,date,total_value)"
                  " VALUES(3,'2026-11-27',100000.0)")
        c.execute("INSERT INTO sim_daily_snapshots(portfolio_id,date,total_value)"
                  " VALUES(3,'2026-11-28','oops')")
        c.commit()
    finally:
        c.close()

    with pytest.raises(sidecar.SidecarError, match="kill_switch") as excinfo:
        _live_run(control, market, bars, logs,
                  live=True, confirm_live=DATE)

    assert "error:" in str(excinfo.value)
    assert _live_is_active(market) == 1    # manual run: no window to demote


# ------------------------------------------------- research advisory (R8) ----

def _fresh_dbs(tmp_path, name):
    """A second isolated control/market/bar triple (same shape as ``dbs``)."""
    root = tmp_path / name
    root.mkdir()
    control, market, bars = (root / "control.db", root / "market.db",
                             root / "minute_bars.db")
    _make_control_db(control)
    _make_market_db(market)
    _make_minute_bars_db(bars)
    return control, market, bars


def _write_digest(root, name, payload):
    path = root / "digest" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _quant_message_payload(control, sync="decision"):
    """The request payload the sidecar wrote for ``quant_researcher``."""
    pattern = f"{DATE}:{sync}:%:quant_researcher"
    c = _conn(control)
    try:
        rows = c.execute(
            "SELECT payload_json FROM agent_messages"
            " WHERE trade_date=? AND to_agent='quant_researcher'"
            " AND message_id LIKE ?", (DATE, pattern)).fetchall()
    finally:
        c.close()
    assert len(rows) == 1, f"expected one quant_researcher message, got {len(rows)}"
    return json.loads(rows[0]["payload_json"])


def _research_brief_payload(control):
    """The ``ResearchBrief`` artifact payload -- what PM/challenger read."""
    c = _conn(control)
    try:
        rows = c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='ResearchBrief'").fetchall()
    finally:
        c.close()
    assert len(rows) == 1, f"expected one ResearchBrief, got {len(rows)}"
    return json.loads(rows[0]["payload_json"])


def _digest_hash(digest):
    canonical = json.dumps(digest, sort_keys=True, ensure_ascii=False,
                           separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _run_decision(control, market, bars, **kwargs):
    return sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars),
        now=SYNC_NOW["decision"], **kwargs)


def test_research_advisory_flag_defaults_off():
    parser = sidecar._build_parser()
    assert parser.parse_args(["--sync", "preopen"]).research_advisory is False
    assert parser.parse_args(
        ["--sync", "preopen", "--research-advisory"]).research_advisory is True


# ── selection advisory: off is unchanged, on actually replaces + filters ────

def _write_selection(root, day, rows):
    d = root / "selection"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{day}.json").write_text(
        json.dumps({"ok": True, "as_of": day, "rows": rows}),
        encoding="utf-8")


def test_selection_advisory_flag_defaults_off():
    parser = sidecar._build_parser()
    assert parser.parse_args(["--sync", "decision"]).selection_advisory is False
    assert parser.parse_args(
        ["--sync", "decision", "--selection-advisory"]
    ).selection_advisory is True


def test_selection_advisory_off_adds_no_keys(dbs):
    control, market, bars = dbs
    client = _FakeLLM([LLM_PROPOSAL])

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=client, now=SYNC_NOW["decision"])

    assert not any(key.startswith("selection_") for key in summary)
    assert client.calls == 1


def test_selection_advisory_on_replaces_candidates_and_counts(dbs, tmp_path):
    control, market, bars = dbs
    _write_selection(tmp_path, DATE, [{
        "symbol": "000001", "close": 12.0, "change_pct": -0.4, "score": 1.2,
        "terms": [{"factor": "ret", "value": 0.1, "z": 1.1,
                   "contribution": 0.8}]}])
    client = _FakeLLM([LLM_PROPOSAL])

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=client, now=SYNC_NOW["decision"],
        selection_advisory=True, selection_root=str(tmp_path))

    assert summary["ok"] is True
    assert summary["selection_advisory_enabled"] == 1
    assert summary["proposals_in_screened_set"] == 1
    assert summary["selection_candidates"] == ["000001"]


def test_selection_advisory_out_of_set_abstains_and_counts_zero(dbs, tmp_path):
    control, market, bars = dbs
    _write_selection(tmp_path, DATE, [{
        "symbol": "000001", "close": 12.0, "change_pct": -0.4, "score": 1.2,
        "terms": [{"factor": "ret", "contribution": 0.8}]}])
    outside = dict(LLM_PROPOSAL, symbol="600000")
    client = _FakeLLM([outside])

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=client, now=SYNC_NOW["decision"],
        selection_advisory=True, selection_root=str(tmp_path))

    assert summary["ok"] is True
    assert summary["llm"]["abstain"] is True
    assert summary["llm"]["reason"] == "selection_out_of_set"
    assert summary["selection_advisory_enabled"] == 1
    assert summary["proposals_in_screened_set"] == 0


def test_research_advisory_off_ignores_an_existing_digest(dbs, tmp_path, monkeypatch):
    """Default off: a digest present on disk must not reach the payload."""
    control, market, bars = dbs
    root = tmp_path / "research"
    _write_digest(root, f"{DATE}.json", {"date": DATE, "status": "ok",
                                         "results": [{"protocol_id": "F001"}]})
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))

    summary = _run_decision(control, market, bars)

    assert summary["ok"] is True and summary["clean"] is True
    assert summary["messages_processed"] == 6
    payload = _quant_message_payload(control)
    assert set(payload) == {"decision_id"}
    assert payload["decision_id"] == f"{DATE}:decision:execution_trader"
    # ...and the brief the PM/challenger read is the pre-advisory shape.
    brief = _research_brief_payload(control)
    assert "research_digest" not in brief
    assert "research_digest_note" not in brief


def test_research_advisory_reads_latest_digest_at_or_before_trade_date(
        dbs, tmp_path, monkeypatch):
    """The trade date's digest wins; older dates lose and a future date is
    never read (that would be look-ahead)."""
    control, market, bars = dbs
    root = tmp_path / "research"
    _write_digest(root, "2026-11-30.json", {"date": "2026-11-30", "v": "old"})
    digest = {
        "date": DATE, "status": "ok", "v": "today",
        "results": [
            {"protocol_id": "F001", "family": "momentum", "status": "ok",
             "verdict": "PASS"},
            {"protocol_id": "F002", "family": "value", "status": "ok",
             "verdict": "FAIL"},
            {"protocol_id": "F003", "family": "value", "status": "skipped"},
        ],
        "skipped": [{"protocol_id": "F004"}],
        "errors": [],
    }
    _write_digest(root, f"{DATE}.json", digest)
    _write_digest(root, "2026-12-02.json", {"date": "2026-12-02", "v": "future"})
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))

    summary = _run_decision(control, market, bars, research_advisory=True)

    assert summary["ok"] is True and summary["clean"] is True
    assert summary["messages_processed"] == 6
    payload = _quant_message_payload(control)
    assert payload["research_digest"] == digest
    assert payload["research_digest_source"] == f"digest/{DATE}.json"
    assert "research_digest_note" not in payload

    # The brief -- not the message -- is what the PM/challenger consume.
    view = _research_brief_payload(control)["research_digest"]
    assert view["as_of"] == DATE
    assert view["source"] == f"digest/{DATE}.json"
    assert view["status"] == "ok"
    assert view["hash"] == _digest_hash(digest)
    assert view["verdict_counts"] == {"FAIL": 1, "PASS": 1}
    assert view["protocol_count"] == 3
    assert [row["protocol_id"] for row in view["protocols"]] == [
        "F001", "F002", "F003"]
    assert view["skipped"] == 1 and view["errors"] == 0
    assert "results" not in view          # bounded view, not the whole digest


def test_research_advisory_falls_back_to_panel_digest(dbs, tmp_path, monkeypatch):
    control, market, bars = dbs
    root = tmp_path / "research"
    panel = root / "panel"
    panel.mkdir(parents=True)
    (panel / "digest.json").write_text(
        json.dumps({"date": "2026-11-29", "v": "panel"}), encoding="utf-8")
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))

    summary = _run_decision(control, market, bars, research_advisory=True)

    assert summary["ok"] is True and summary["clean"] is True
    assert _quant_message_payload(control)["research_digest"] == {
        "date": "2026-11-29", "v": "panel"}
    view = _research_brief_payload(control)["research_digest"]
    assert view["as_of"] == "2026-11-29"
    assert view["source"] == "panel/digest.json"


def test_research_advisory_missing_digest_is_noted_and_cannot_dirty_the_sync(
        dbs, tmp_path, monkeypatch):
    """A failed advisory is null + note, and the day matches an unadvised run."""
    control, market, bars = dbs
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(tmp_path / "empty_research"))

    summary = _run_decision(control, market, bars, research_advisory=True)

    assert summary["ok"] is True and summary["clean"] is True
    assert summary["messages_processed"] == 6
    payload = _quant_message_payload(control)
    assert payload["research_digest"] is None
    assert payload["research_digest_note"] == "digest_missing"
    brief = _research_brief_payload(control)
    assert brief["research_digest"] is None
    assert brief["research_digest_note"] == "digest_missing"

    # The same day without the advisory produces the same artifact set/counts.
    off_control, off_market, off_bars = _fresh_dbs(tmp_path, "unadvised")
    off = _run_decision(off_control, off_market, off_bars)
    assert off["clean"] is True
    assert summary["artifacts_by_type"] == off["artifacts_by_type"]
    assert set(summary["artifacts_by_type"]) == {
        "DecisionProposal", "Critique", "RiskVerdict", "ComplianceVerdict",
        "ExecutionReport", "ResearchBrief"}


def test_research_advisory_corrupt_digest_is_noted_and_cannot_dirty_the_sync(
        dbs, tmp_path, monkeypatch):
    control, market, bars = dbs
    root = tmp_path / "research"
    path = root / "digest" / f"{DATE}.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))

    summary = _run_decision(control, market, bars, research_advisory=True)

    assert summary["ok"] is True and summary["clean"] is True
    payload = _quant_message_payload(control)
    assert payload["research_digest"] is None
    assert payload["research_digest_note"] == "digest_invalid"
    brief = _research_brief_payload(control)
    assert brief["research_digest"] is None
    assert brief["research_digest_note"] == "digest_invalid"


def test_research_advisory_future_dated_panel_digest_is_refused(
        dbs, tmp_path, monkeypatch):
    """The panel fallback is date-gated: a future digest is look-ahead."""
    control, market, bars = dbs
    root = tmp_path / "research"
    _write_digest(root, "2026-12-02.json", {"date": "2026-12-02", "v": "future"})
    panel = root / "panel"
    panel.mkdir(parents=True)
    (panel / "digest.json").write_text(
        json.dumps({"date": "2026-12-02", "v": "future-panel"}), encoding="utf-8")
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))

    summary = _run_decision(control, market, bars, research_advisory=True)

    assert summary["ok"] is True and summary["clean"] is True
    payload = _quant_message_payload(control)
    assert payload["research_digest"] is None
    assert payload["research_digest_note"] == "digest_after_trade_date"
    brief = _research_brief_payload(control)
    assert brief["research_digest"] is None
    assert brief["research_digest_note"] == "digest_after_trade_date"


# ------------------------------------------- S2: screener advisory ----------
#
# ``--selection-advisory`` must change what the PM actually receives and what
# it may propose -- not merely add a prompt sentence. The client below records
# the prompt so the context can be inspected, and the out-of-set case proves
# the post-parse allow-list (not the prompt) is what refuses the symbol.

class _RecordingLLM(_FakeLLM):
    def __init__(self, proposals=None, ok=True, usage=None):
        super().__init__(proposals, ok, usage)
        self.prompts = []

    def chat_structured(self, prompt, schema, **kwargs):
        self.prompts.append(prompt)
        return super().chat_structured(prompt, schema, **kwargs)


def _prompt_context(prompt):
    """The JSON context is the line after ``Market context (JSON):``."""
    return json.loads(prompt.splitlines()[1])


def _write_selection_file(root, day, rows, *, ok=True):
    path = root / "selection" / f"{day}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"ok": ok, "as_of": day, "rows": rows}),
                    encoding="utf-8")


SCREENED_ROW = {"symbol": "600000", "name": "PFYH", "score": 2.5,
                "close": 9.0, "change_pct": 0.5,
                "terms": [{"factor": "ret20", "value": 0.08, "z": 1.4,
                           "contribution": 0.7}]}


def test_selection_advisory_flag_defaults_off():
    parser = sidecar._build_parser()
    assert parser.parse_args(["--sync", "decision"]).selection_advisory is False
    assert parser.parse_args(
        ["--sync", "decision", "--selection-advisory"]
    ).selection_advisory is True


def test_selection_advisory_off_ignores_an_existing_screen(dbs, tmp_path):
    """Default off: the file exists, but neither the prompt nor the payload
    changes -- the liquidity candidates are still what the PM sees."""
    control, market, bars = dbs
    root = tmp_path / "logs"
    _write_selection_file(root, DATE, [SCREENED_ROW])
    client = _RecordingLLM([LLM_PROPOSAL])

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=client, now=SYNC_NOW["decision"],
        selection_root=str(root))

    assert summary["llm"] == {"called": 1, "abstain": False, "reason": "",
                              "proposals": 1}
    assert "selection_candidates" not in summary
    assert "selection_fallback" not in summary
    context = _prompt_context(client.prompts[0])
    symbols = [row["symbol"] for row in context["candidates"]]
    assert len(symbols) == 10          # the liquidity top-10, not one row
    assert "600000" in symbols
    assert "选股引擎" not in client.prompts[0]


def test_selection_advisory_replaces_candidates_and_accepts_in_set(
        dbs, tmp_path):
    control, market, bars = dbs
    root = tmp_path / "logs"
    _write_selection_file(root, DATE, [SCREENED_ROW])
    selected = {"symbol": "600000", "side": "BUY", "confidence": 0.65,
                "hypothesis": "screened momentum", "horizon": "T+1"}
    client = _RecordingLLM([selected])

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=client, now=SYNC_NOW["decision"],
        selection_advisory=True, selection_root=str(root))

    assert summary["selection_candidates"] == ["600000"]
    assert "selection_fallback" not in summary
    assert summary["llm"] == {"called": 1, "abstain": False, "reason": "",
                              "proposals": 1}
    context = _prompt_context(client.prompts[0])
    # Replacement, not append: exactly the screened row, no liquidity tail.
    assert [row["symbol"] for row in context["candidates"]] == ["600000"]
    assert context["screened_candidates"] == [
        {"symbol": "600000", "score": 2.5, "reasons": ["ret20 +0.7000"]}]
    assert "候选已由选股引擎筛选" in client.prompts[0]

    c = _conn(control)
    try:
        pm = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='DecisionProposal'").fetchone()[0])
        assert (pm["symbol"], pm["side"]) == ("600000", "BUY")
    finally:
        c.close()


def test_selection_advisory_out_of_set_proposal_abstains(dbs, tmp_path):
    """The PM reply names a symbol outside the screen: no decision, and the
    reason is the observable refusal -- not a schema error."""
    control, market, bars = dbs
    root = tmp_path / "logs"
    _write_selection_file(root, DATE, [SCREENED_ROW])
    client = _RecordingLLM([LLM_PROPOSAL])   # 000001, outside the screen

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=client, now=SYNC_NOW["decision"],
        selection_advisory=True, selection_root=str(root))

    assert summary["selection_candidates"] == ["600000"]
    assert summary["llm"] == {"called": 1, "abstain": True,
                              "reason": "selection_out_of_set", "proposals": 0}
    assert summary["clean"] is False      # an abstain-only day is not clean
    c = _conn(control)
    try:
        assert c.execute("SELECT COUNT(*) FROM agent_events"
                         " WHERE event_type='DecisionProposed'"
                         ).fetchone()[0] == 0
        pm = json.loads(c.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='DecisionProposal'").fetchone()[0])
        assert pm["abstain"] is True and "symbol" not in pm
    finally:
        c.close()


def test_selection_advisory_missing_file_falls_back(dbs, tmp_path):
    control, market, bars = dbs
    root = tmp_path / "logs"            # no selection/ directory at all
    client = _RecordingLLM([LLM_PROPOSAL])

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=client, now=SYNC_NOW["decision"],
        selection_advisory=True, selection_root=str(root))

    assert summary["selection_fallback"] == "selection_missing"
    assert "selection_candidates" not in summary
    assert summary["llm"]["proposals"] == 1          # old liquidity path works
    context = _prompt_context(client.prompts[0])
    assert len(context["candidates"]) == 10
    assert "600000" in [row["symbol"] for row in context["candidates"]]
    assert "screened_candidates" not in context
    assert "选股引擎" not in client.prompts[0]


def test_selection_advisory_stale_file_falls_back(dbs, tmp_path):
    control, market, bars = dbs
    root = tmp_path / "logs"
    # Three trading days before the run: beyond max_stale_days=1.
    _write_selection_file(root, "2026-11-26", [SCREENED_ROW])
    client = _RecordingLLM([LLM_PROPOSAL])

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=client, now=SYNC_NOW["decision"],
        selection_advisory=True, selection_root=str(root))

    assert summary["selection_fallback"] == "selection_stale"
    assert "selection_candidates" not in summary
    assert summary["llm"]["proposals"] == 1


def test_selection_advisory_corrupt_file_falls_back(dbs, tmp_path):
    control, market, bars = dbs
    root = tmp_path / "logs"
    path = root / "selection" / f"{DATE}.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")
    client = _RecordingLLM([LLM_PROPOSAL])

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), llm=True,
        llm_client=client, now=SYNC_NOW["decision"],
        selection_advisory=True, selection_root=str(root))

    assert summary["selection_fallback"] == "selection_invalid"
    assert summary["ok"] is True            # advisory cannot fail the sync
    assert summary["llm"]["proposals"] == 1


# ── C1: the deterministic PM arm now reads the screener ─────────────────────

def _decision_symbol(control):
    c = _conn(control)
    try:
        row = c.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='DecisionProposed' ORDER BY rowid DESC LIMIT 1"
        ).fetchone()
        return json.loads(row[0])["symbol"] if row else None
    finally:
        c.close()


def test_rule_arm_uses_screener_top_not_held(dbs, tmp_path):
    control, market, bars = dbs
    _write_selection(tmp_path, DATE, [
        {"symbol": "600000", "score": 9.0, "reasons": ["held but top"]},
        {"symbol": "000001", "score": 8.0, "reasons": ["ret +0.4"]},
    ])

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars),
        now=SYNC_NOW["decision"], selection_root=str(tmp_path))

    assert _decision_symbol(control) == "000001"
    assert "rule_proposal_fallback" not in summary


def test_rule_arm_falls_back_visibly_without_a_screen(dbs, tmp_path):
    control, market, bars = dbs
    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars),
        now=SYNC_NOW["decision"], selection_root=str(tmp_path))

    assert _decision_symbol(control) == "600000"
    assert summary["rule_proposal_fallback"] == "selection_missing"


def test_rule_arm_falls_back_on_a_stale_screen(dbs, tmp_path):
    control, market, bars = dbs
    _write_selection(tmp_path, "2026-11-20", [
        {"symbol": "000001", "score": 8.0, "reasons": []}])

    summary = sidecar.run(
        sync="decision", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars),
        now=SYNC_NOW["decision"], selection_root=str(tmp_path))

    assert _decision_symbol(control) == "600000"
    assert summary["rule_proposal_fallback"] == "selection_stale"
