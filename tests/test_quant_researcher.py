"""P1: ``quant_researcher`` research brief and its challenger objection.

Guard shapes that keep the assertions from being vacuous:

* ``ret20`` is hand-computed from a deliberately flat series, so a constant or
  off-by-one window would read a different number;
* the short-history stock is checked to be ``null`` **and** sorted last -- both
  halves, because sorting ``null`` first would still pass a null-only check;
* ``rank_pct`` is exercised at 0.0 / 0.5 / 1.0 (weakest, middle, strongest) so
  the objection line is a real threshold, not "always object";
* the SELL arm proves the objection is gated on side, not on momentum alone;
* the no-market and registry-failure arms prove the handler degrades to a noted
  gap instead of raising, and the registry failure cannot read as zero counts;
* the sidecar arm proves ``--no-wave2`` removes the step, not merely skips work.

All databases are temporary; the factor registry is injected so no test here
touches the production registry.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3

import pytest

from scripts import agent_org_daily as sidecar
from src.agent import (agent_registry as reg, artifacts, blackboard,
                       decision_ledger as dl, org_handlers, org_roles,
                       quant_researcher, risk_state)
from src.agent.turn_contract import validate_output

DATE = "2026-12-01"
# 21 calendar rows ending 2026-11-30 (date-string ordering is what the handler
# relies on; every row is <= the trade date).
DATES = [f"2026-11-{day:02d}" for day in range(10, 31)]

# Hand-built series. ``600001`` gains 20% over 20 sessions with a single 20%
# return and 19 zero returns => sample stdev = sqrt(0.038 / 19) = sqrt(0.002).
# ``600002`` is flat (vol 0, ret 0). ``600003`` falls 20% (weakest, symmetric
# vol). ``600004`` has only 19 closes => every metric is null.
CLOSES = {
    "600001": [10.0] * 20 + [12.0],
    "600002": [10.0] * 21,
    "600003": [10.0] * 20 + [8.0],
    "600004": [10.0] * 18 + [9.0],
}
SQRT_POINT_002 = 0.044721359549995796


# ----------------------------------------------------------------- setup ----

def _control(tmp_path):
    c = sqlite3.connect(str(tmp_path / "c.db"))
    c.row_factory = sqlite3.Row
    for module in (dl, reg, risk_state, artifacts, blackboard):
        module.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)
    return c


def _market(tmp_path):
    m = sqlite3.connect(str(tmp_path / "m.db"))
    m.row_factory = sqlite3.Row
    m.executescript("""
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
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL, amount REAL);
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 100000.0, 100000.0);
    """)
    for symbol, closes in CLOSES.items():
        symbols_dates = DATES[-len(closes):]
        m.executemany(
            "INSERT INTO stock_daily VALUES(?,?,?,?)",
            [(symbol, day, close, 1000.0)
             for day, close in zip(symbols_dates, closes)])
    m.commit()
    return m


def _msg(mid, agent="quant_researcher", did="dec", payload=None):
    now = dl.utc_now()
    return {"message_id": mid, "trade_date": DATE, "from_agent": "chair",
            "to_agent": agent, "kind": "request", "correlation_id": did,
            "deadline_ts": now, "as_of": now, "source_event_ids": [],
            "payload": dict(payload or {})}


def _payload(conn, artifact_id):
    row = conn.execute(
        "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?",
        (artifact_id,)).fetchone()
    return json.loads(row[0])


def _key_payload(conn, key):
    artifact_id = blackboard.get(conn, DATE, key)
    assert artifact_id, f"blackboard key {key!r} is missing"
    return _payload(conn, artifact_id)


_DEFAULT_STATES = object()


def _brief(conn, market, *, mid="q1", states_fn=_DEFAULT_STATES,
           registry_path=None, payload=None):
    """Run the handler; the default injects ``{}`` unless a real path is given.

    No test here may read the production registry, so the default is a stub.
    ``registry_path`` exercises the real read-only reader against a temp DB.
    """
    if states_fn is _DEFAULT_STATES:
        states_fn = (lambda: {}) if registry_path is None else None
    handler = quant_researcher.QuantHandlers(
        conn, market, trade_date=DATE, states_fn=states_fn,
        registry_path=registry_path)
    return _payload(conn, handler.quant_researcher(_msg(mid, payload=payload)))


def _put_plan(conn, symbol, side):
    now = dl.utc_now()
    out = validate_output({
        "agent_id": "portfolio_manager", "trade_date": DATE,
        "turn_id": f"plan-{symbol}-{side}",
        "artifacts": [{
            "type": "DecisionProposal",
            "payload": {"symbol": symbol, "side": side},
            "evidence_refs": [], "as_of": now,
            "source_event_ids": [f"plan-{symbol}-{side}"],
        }],
        "messages": [], "abstain": False, "reason": "",
    })
    aid = artifacts.append_artifact(
        conn, f"plan-{symbol}-{side}", "portfolio_manager", out.artifacts[0])
    blackboard.put(conn, DATE, "portfolio_plan", aid)


def _put_brief(conn, rank_pct, mid):
    """Place a synthetic ResearchBrief so the check line is tested directly."""
    now = dl.utc_now()
    out = validate_output({
        "agent_id": "quant_researcher", "trade_date": DATE, "turn_id": mid,
        "artifacts": [{
            "type": "ResearchBrief",
            "payload": {
                "ok": True, "note": "ok", "universe": 5, "snapshot": [],
                "factor_library": {},
                "momentum_rank": {"symbol": "600001", "rank_pct": rank_pct,
                                  "ret20": 0.1, "note": "ok"},
            },
            "evidence_refs": [], "as_of": now, "source_event_ids": [mid],
        }],
        "messages": [], "abstain": False, "reason": "",
    })
    aid = artifacts.append_artifact(conn, mid, "quant_researcher", out.artifacts[0])
    blackboard.put(conn, DATE, "research_brief", aid)


def _proposal_llm(symbol, side):
    def llm(task, ctx):
        if task == "propose":
            return {"symbol": symbol, "side": side}
        return {"objection": None}
    return llm


# --------------------------------------------------------------- metrics ----

def test_ret20_vol20_amount20_are_hand_computable_and_sorted(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)

    brief = _brief(conn, market)

    assert brief["ok"] is True and brief["note"] == "ok"
    # The universe counts computable ret20 values only; 600004 has 19 closes.
    assert brief["universe"] == 3
    snapshot = brief["snapshot"]
    assert [row["symbol"] for row in snapshot] == [
        "600001", "600002", "600003", "600004"]

    first = snapshot[0]
    assert first["ret20"] == pytest.approx(0.2)
    assert first["vol20"] == pytest.approx(SQRT_POINT_002)
    assert first["amount20"] == pytest.approx(1000.0)

    flat = snapshot[1]
    assert flat["ret20"] == pytest.approx(0.0)
    assert flat["vol20"] == pytest.approx(0.0)

    weakest = snapshot[2]
    assert weakest["ret20"] == pytest.approx(-0.2)
    assert weakest["vol20"] == pytest.approx(SQRT_POINT_002)

    # 19 closes -> every metric null, and null momentum sorts last.
    short = snapshot[3]
    assert short["symbol"] == "600004"
    assert short["close"] == pytest.approx(9.0)
    assert short["ret20"] is None
    assert short["vol20"] is None
    assert short["amount20"] is None


def test_stock_daily_is_preferred_and_qfq_is_only_a_fallback(tmp_path):
    """One table per brief: preferring stock_daily means never mixing qfq."""
    conn = _control(tmp_path)

    both = sqlite3.connect(str(tmp_path / "both.db"))
    both.row_factory = sqlite3.Row
    both.executescript("""
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL);
    CREATE TABLE stock_daily_qfq(code TEXT, date TEXT, close REAL);
    """)
    # Raw table has a single (different) close; qfq has the full 21-row series.
    both.execute("INSERT INTO stock_daily VALUES('600001','2026-11-30',1.0)")
    both.executemany(
        "INSERT INTO stock_daily_qfq VALUES(?,?,?)",
        [("600001", day, close) for day, close in zip(DATES, CLOSES["600001"])])
    both.commit()
    try:
        brief = _brief(conn, both, mid="q-both")
    finally:
        both.close()
    # stock_daily wins, so the 21 qfq closes must NOT leak into ret20. With a
    # single raw close there is no computable ret20, hence universe 0.
    assert brief["universe"] == 0
    assert brief["note"] == "no_data"
    assert brief["snapshot"][0]["ret20"] is None

    qfq_only = sqlite3.connect(str(tmp_path / "qfq.db"))
    qfq_only.row_factory = sqlite3.Row
    qfq_only.execute(
        "CREATE TABLE stock_daily_qfq(code TEXT, date TEXT, close REAL)")
    qfq_only.executemany(
        "INSERT INTO stock_daily_qfq VALUES(?,?,?)",
        [("600001", day, close) for day, close in zip(DATES, CLOSES["600001"])])
    qfq_only.commit()
    try:
        brief = _brief(conn, qfq_only, mid="q-qfq")
    finally:
        qfq_only.close()
    assert brief["snapshot"][0]["ret20"] == pytest.approx(0.2)


def test_rows_after_trade_date_are_ignored(tmp_path):
    """No look-ahead: a post-date row must not change the window or the day."""
    conn = _control(tmp_path)
    market = sqlite3.connect(str(tmp_path / "pit.db"))
    market.row_factory = sqlite3.Row
    market.execute("CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL)")
    market.executemany(
        "INSERT INTO stock_daily VALUES(?,?,?)",
        [("600001", day, close) for day, close in zip(DATES, CLOSES["600001"])])
    # A big move strictly after trade_date, plus a symbol that only appears there.
    market.execute("INSERT INTO stock_daily VALUES('600001','2026-12-02',999.0)")
    market.execute("INSERT INTO stock_daily VALUES('600002','2026-12-02',50.0)")
    market.commit()
    try:
        brief = _brief(conn, market)
    finally:
        market.close()

    assert brief["universe"] == 1
    assert [row["symbol"] for row in brief["snapshot"]] == ["600001"]
    assert brief["snapshot"][0]["close"] == pytest.approx(12.0)
    assert brief["snapshot"][0]["ret20"] == pytest.approx(0.2)


def test_universe_is_not_capped_and_the_last_code_still_ranks(tmp_path):
    """400+ codes: the lexicographically last symbol must still be measured."""
    conn = _control(tmp_path)
    market = sqlite3.connect(str(tmp_path / "big.db"))
    market.row_factory = sqlite3.Row
    market.execute("CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL)")
    codes = [str(600000 + i) for i in range(401)]
    target = codes[-1]  # 600400, lexicographically last
    rows = []
    for code in codes:
        closes = [10.0] * 20 + [11.0 if code == target else 10.0]
        rows.extend((code, day, close) for day, close in zip(DATES, closes))
    market.executemany("INSERT INTO stock_daily VALUES(?,?,?)", rows)
    market.commit()
    try:
        _put_plan(conn, target, "BUY")
        brief = _brief(conn, market, mid="q-big")
    finally:
        market.close()

    assert brief["universe"] == 401
    assert brief["snapshot"][0]["symbol"] == target
    rank = brief["momentum_rank"]
    assert rank["symbol"] == target
    assert rank["rank_pct"] == pytest.approx(1.0)


def test_amount_column_absent_is_null_not_zero(tmp_path):
    conn = _control(tmp_path)
    market = sqlite3.connect(str(tmp_path / "m2.db"))
    market.row_factory = sqlite3.Row
    market.executescript("""
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL);
    """)
    market.executemany(
        "INSERT INTO stock_daily VALUES(?,?,?)",
        [("600001", day, close) for day, close in zip(DATES, CLOSES["600001"])])
    market.commit()

    brief = _brief(conn, market)

    row = brief["snapshot"][0]
    assert row["ret20"] == pytest.approx(0.2)
    assert row["amount20"] is None


# ---------------------------------------------------------- factor library ----

def test_factor_library_counts_only_the_four_live_states(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)
    states = {
        "a": {"state": "live"}, "b": {"state": "observing"},
        "c": {"state": "observing"}, "d": {"state": "wired"},
        "e": {"state": "dead"}, "f": {"state": "untested"},
        "g": {},  # malformed entry: must not be counted anywhere
    }

    library = _brief(conn, market, states_fn=lambda: states)["factor_library"]

    assert library == {"live": 1, "observing": 2, "wired": 1, "dead": 1,
                       "note": "ok"}


def test_unreadable_registry_is_null_counts_not_zero(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)

    def boom():
        raise RuntimeError("registry down")

    library = _brief(conn, market, states_fn=boom)["factor_library"]

    assert library == {"live": None, "observing": None, "wired": None,
                       "dead": None, "note": "registry_unavailable"}


def _registry_db(path, rows=(("is_live", "live"), ("is_dead", "dead"))):
    conn = sqlite3.connect(str(path))
    conn.execute(
        "CREATE TABLE factor_registry("
        "factor TEXT PRIMARY KEY, state TEXT NOT NULL, since TEXT,"
        " note TEXT, updated_at TEXT)")
    conn.executemany(
        "INSERT INTO factor_registry(factor, state) VALUES(?,?)", rows)
    conn.commit()
    conn.close()
    return path


def test_missing_registry_path_yields_null_counts(tmp_path):
    """The default reader (no injected fn) fails closed on a missing DB."""
    conn, market = _control(tmp_path), _market(tmp_path)

    library = _brief(
        conn, market, registry_path=str(tmp_path / "missing.db"))["factor_library"]

    assert library == {"live": None, "observing": None, "wired": None,
                       "dead": None, "note": "registry_unavailable"}


def test_registry_is_read_read_only_and_left_byte_identical(tmp_path):
    """The reader must not open the DB read-write (``states()`` would DDL it)."""
    conn, market = _control(tmp_path), _market(tmp_path)
    registry = _registry_db(tmp_path / "registry.db")
    before = (registry.stat().st_size, registry.stat().st_mtime_ns)

    library = _brief(conn, market, registry_path=str(registry))["factor_library"]

    assert library == {"live": 1, "observing": 0, "wired": 0, "dead": 1,
                       "note": "ok"}
    after = (registry.stat().st_size, registry.stat().st_mtime_ns)
    assert after == before
    # And the connection the reader uses really is read-only: a write fails.
    uri = registry.as_uri() + "?mode=ro"
    readonly = sqlite3.connect(uri, uri=True)
    try:
        with pytest.raises(sqlite3.OperationalError):
            readonly.execute(
                "INSERT INTO factor_registry(factor, state) VALUES('x','live')")
    finally:
        readonly.close()


# ----------------------------------------------------------- momentum rank ----

def test_momentum_rank_is_null_without_a_plan(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)

    brief = _brief(conn, market)

    assert brief["momentum_rank"] is None


def test_momentum_rank_percentile_0_05_1(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)
    expected = {"600003": 0.0, "600002": 0.5, "600001": 1.0}

    for symbol, want in expected.items():
        _put_plan(conn, symbol, "BUY")
        rank = _brief(conn, market, mid=f"q-{symbol}")["momentum_rank"]
        assert rank["symbol"] == symbol
        assert rank["rank_pct"] == pytest.approx(want)


def test_momentum_rank_null_for_a_symbol_off_the_history(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)
    _put_plan(conn, "600004", "BUY")  # in the universe, but 19 closes only

    rank = _brief(conn, market)["momentum_rank"]

    assert rank == {"symbol": "600004", "rank_pct": None, "ret20": None,
                    "note": "target_not_in_universe"}


# ------------------------------------------------------------- no market ----

def test_no_market_table_is_a_noted_gap(tmp_path):
    conn = _control(tmp_path)
    empty = sqlite3.connect(":memory:")
    empty.row_factory = sqlite3.Row

    try:
        brief = _brief(conn, empty)
    finally:
        empty.close()

    assert brief["ok"] is False
    assert brief["note"] == "no_market_data"
    assert brief["universe"] == 0
    assert brief["snapshot"] == []
    assert brief["momentum_rank"] is None


def test_empty_market_table_is_a_noted_gap(tmp_path):
    conn = _control(tmp_path)
    market = sqlite3.connect(str(tmp_path / "empty.db"))
    market.row_factory = sqlite3.Row
    market.execute("CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL)")
    market.commit()
    try:
        brief = _brief(conn, market)
    finally:
        market.close()

    assert brief["ok"] is False and brief["note"] == "no_market_data"


# ------------------------------------------- challenger / risk / execution ----

def _event_count(conn, event_type):
    return conn.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type=?",
        (event_type,)).fetchone()[0]


def test_weak_momentum_buy_is_objected_and_risk_denies(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)
    handlers = org_handlers.Wave1Handlers(
        conn, market, llm_fn=_proposal_llm("600003", "BUY"))

    handlers.portfolio_manager(_msg("m-pm", "portfolio_manager"))
    quant_researcher.QuantHandlers(
        conn, market, trade_date=DATE, states_fn=lambda: {}
    ).quant_researcher(_msg("m-quant"))
    handlers.challenger(_msg("m-challenger", "challenger"))

    critique = _key_payload(conn, "critique")
    assert critique["deterministic_objections"] == ["buy_against_momentum"]
    momentum = [check for check in critique["checks"]
                if check["name"] == "momentum"][0]
    assert momentum["objection"] == "buy_against_momentum"
    assert "rank_pct=0;" in momentum["detail"]

    handlers.risk_officer(_msg("m-risk", "risk_officer"))
    verdict = _key_payload(conn, "risk_verdict")
    assert verdict["verdict"] == "deny"
    assert verdict["reason"] == "challenger:buy_against_momentum"

    handlers.compliance_officer(_msg("m-comp", "compliance_officer"))
    handlers.execution_trader(_msg("m-exec", "execution_trader"))
    assert _event_count(conn, "OrderSubmitted") == 0


def test_mid_momentum_buy_is_not_objected(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)
    handlers = org_handlers.Wave1Handlers(
        conn, market, llm_fn=_proposal_llm("600002", "BUY"))

    handlers.portfolio_manager(_msg("m-pm", "portfolio_manager"))
    quant_researcher.QuantHandlers(
        conn, market, trade_date=DATE, states_fn=lambda: {}
    ).quant_researcher(_msg("m-quant"))
    handlers.challenger(_msg("m-challenger", "challenger"))

    critique = _key_payload(conn, "critique")
    assert "buy_against_momentum" not in critique["deterministic_objections"]
    momentum = [check for check in critique["checks"]
                if check["name"] == "momentum"][0]
    assert momentum["objection"] is None
    assert "rank_pct=0.5" in momentum["detail"]


def test_sell_is_not_objected_even_at_the_weakest_momentum(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)
    handlers = org_handlers.Wave1Handlers(
        conn, market, llm_fn=_proposal_llm("600003", "SELL"))

    handlers.portfolio_manager(_msg("m-pm", "portfolio_manager"))
    quant_researcher.QuantHandlers(
        conn, market, trade_date=DATE, states_fn=lambda: {}
    ).quant_researcher(_msg("m-quant"))
    handlers.challenger(_msg("m-challenger", "challenger"))

    critique = _key_payload(conn, "critique")
    assert "buy_against_momentum" not in critique["deterministic_objections"]
    momentum = [check for check in critique["checks"]
                if check["name"] == "momentum"][0]
    assert momentum["objection"] is None


@pytest.mark.parametrize("rank_pct,expected", [
    (0.0, True),
    (0.19, True),
    (0.2, True),       # the line is inclusive: mutating <= to < must fail
    (0.2001, False),   # just above the line: mutating 0.2 to 0.21 must fail
    (1.0, False),
])
def test_objection_line_is_inclusive_at_exactly_0_2(tmp_path, rank_pct, expected):
    conn, market = _control(tmp_path), _market(tmp_path)
    handlers = org_handlers.Wave1Handlers(
        conn, market, llm_fn=_proposal_llm("600001", "BUY"))
    handlers.portfolio_manager(_msg("m-pm", "portfolio_manager"))
    _put_brief(conn, rank_pct, f"brief-{rank_pct}")
    handlers.challenger(_msg(f"m-ch-{rank_pct}", "challenger"))

    critique = _key_payload(conn, "critique")
    objected = "buy_against_momentum" in critique["deterministic_objections"]
    assert objected is expected


def test_risk_recomputes_momentum_without_a_critique(tmp_path):
    """A dead-lettered challenger must not hide the momentum objection."""
    conn, market = _control(tmp_path), _market(tmp_path)
    handlers = org_handlers.Wave1Handlers(
        conn, market, llm_fn=_proposal_llm("600003", "BUY"))

    handlers.portfolio_manager(_msg("m-pm", "portfolio_manager"))
    quant_researcher.QuantHandlers(
        conn, market, trade_date=DATE, states_fn=lambda: {}
    ).quant_researcher(_msg("m-quant"))
    # No challenger call: risk falls back to ``_deterministic_checks``.
    handlers.risk_officer(_msg("m-risk", "risk_officer"))

    verdict = _key_payload(conn, "risk_verdict")
    assert verdict["verdict"] == "deny"
    assert verdict["reason"] == "challenger:buy_against_momentum"


# --------------------------------------------------------------- wiring -------

def test_quant_researcher_is_a_wave2_non_critical_step():
    assert "quant_researcher" in org_roles.WAVE2_ROLES
    assert "quant_researcher" not in org_roles.CRITICAL_AGENTS
    preopen = [step["agent"] for step in org_roles.SYNC_STEPS["preopen"]]
    decision = [step["agent"] for step in org_roles.SYNC_STEPS["decision"]]
    for steps in (preopen, decision):
        assert steps.index("portfolio_manager") < steps.index("quant_researcher")
        assert steps.index("quant_researcher") < steps.index("challenger")
    # The challenger reads the brief, so it must depend on the researcher.
    for sync in ("preopen", "decision"):
        challenger = next(step for step in org_roles.SYNC_STEPS[sync]
                          if step["agent"] == "challenger")
        assert "quant_researcher" in challenger["depends_on"]


# ------------------------------------------------- research advisory (R8) ----

def _digest_payload(digest, source="digest/2026-11-30.json", **extra):
    payload = {"research_digest": digest, "research_digest_source": source}
    payload.update(extra)
    return payload


def _digest_hash(digest):
    canonical = json.dumps(digest, sort_keys=True, ensure_ascii=False,
                           separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def test_advisory_digest_reaches_the_brief_as_a_bounded_view(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)
    digest = {
        "date": "2026-11-30", "status": "ok",
        "results": [
            {"protocol_id": "F001", "family": "momentum", "status": "ok",
             "verdict": "PASS"},
            {"protocol_id": "F002", "family": "value", "status": "ok",
             "verdict": "FAIL"},
            {"protocol_id": "F003", "family": "value", "status": "skipped"},
        ],
        "skipped": [{"protocol_id": "F004"}],
        "errors": [{"protocol_id": "F005", "error": "boom"}],
        "proposal": {"status": "ok", "proposals": []},
    }

    brief = _brief(conn, market, payload=_digest_payload(digest))

    view = brief["research_digest"]
    assert view["as_of"] == "2026-11-30"
    assert view["source"] == "digest/2026-11-30.json"
    assert view["status"] == "ok"
    assert view["verdict_counts"] == {"FAIL": 1, "PASS": 1}
    assert [row["protocol_id"] for row in view["protocols"]] == [
        "F001", "F002", "F003"]
    assert view["protocol_count"] == 3
    assert view["skipped"] == 1 and view["errors"] == 1
    assert view["hash"] == _digest_hash(digest)
    # A bounded view: the raw results / proposal are never copied wholesale.
    assert "results" not in view and "proposal" not in view
    assert "research_digest_note" not in brief


def test_advisory_digest_view_is_capped(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)
    results = [{"protocol_id": "X" * 1000,
                "family": "Y" * 1000, "status": "ok", "verdict": "PASS"}]
    results += [{"protocol_id": f"F{i:03d}", "verdict": "PASS"}
                for i in range(30)]
    digest = {"date": "2026-11-30", "status": "ok", "results": results}

    view = _brief(conn, market, payload=_digest_payload(digest))["research_digest"]

    assert quant_researcher.DIGEST_PROTOCOL_LIMIT == 20
    assert len(view["protocols"]) == 20
    assert view["protocol_count"] == 31
    assert len(view["protocols"][0]["protocol_id"]) == 120
    assert len(view["protocols"][0]["family"]) == 120


def test_advisory_absent_from_the_message_leaves_the_brief_unchanged(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)

    brief = _brief(conn, market)

    assert "research_digest" not in brief
    assert "research_digest_note" not in brief


def test_advisory_null_and_junk_digests_are_noted_not_raised(tmp_path):
    conn, market = _control(tmp_path), _market(tmp_path)

    missing = _brief(conn, market, mid="q-null", payload={
        "research_digest": None, "research_digest_note": "digest_missing"})
    assert missing["research_digest"] is None
    assert missing["research_digest_note"] == "digest_missing"

    note_passthrough = _brief(conn, market, mid="q-junk", payload={
        "research_digest": "not-a-dict",
        "research_digest_note": "digest_after_trade_date"})
    assert note_passthrough["research_digest"] is None
    assert note_passthrough["research_digest_note"] == "digest_after_trade_date"

    junk = _brief(conn, market, mid="q-junk2",
                  payload={"research_digest": 42})
    assert junk["research_digest"] is None
    assert junk["research_digest_note"] == "digest_invalid"


def test_advisory_reads_payload_json_when_payload_is_absent(tmp_path):
    """The bus delivers ``payload_json`` (a string), not a dict."""
    conn, market = _control(tmp_path), _market(tmp_path)
    handler = quant_researcher.QuantHandlers(
        conn, market, trade_date=DATE, states_fn=lambda: {})
    msg = _msg("q-json")
    msg.pop("payload")
    msg["payload_json"] = json.dumps(_digest_payload(
        {"date": "2026-11-30", "status": "ok"}))

    payload = _payload(conn, handler.quant_researcher(msg))

    assert payload["research_digest"]["as_of"] == "2026-11-30"


def test_advisory_digest_is_pinned_per_message_id(tmp_path):
    """A retry returns the first artifact; a changed digest cannot swap it."""
    conn, market = _control(tmp_path), _market(tmp_path)
    handler = quant_researcher.QuantHandlers(
        conn, market, trade_date=DATE, states_fn=lambda: {})
    first = {"date": "2026-11-30", "status": "ok", "results": []}
    second = {"date": "2026-11-30", "status": "error", "results": []}

    aid1 = handler.quant_researcher(_msg("q-retry", payload=_digest_payload(first)))
    aid2 = handler.quant_researcher(_msg(
        "q-retry", payload=_digest_payload(second, source="panel/digest.json")))

    assert aid2 == aid1
    view = _payload(conn, aid1)["research_digest"]
    assert view["hash"] == _digest_hash(first)
    assert view["status"] == "ok"
    assert view["source"] == "digest/2026-11-30.json"


# --------------------------------------------------------------- sidecar -----

def _sidecar_dbs(tmp_path):
    control = tmp_path / "control.db"
    market = tmp_path / "market.db"
    bars = tmp_path / "minute_bars.db"

    c = sqlite3.connect(str(control))
    c.row_factory = sqlite3.Row
    reg.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)
    c.close()

    m = sqlite3.connect(str(market))
    m.row_factory = sqlite3.Row
    m.executescript("""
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
    m.commit()
    m.close()

    b = sqlite3.connect(str(bars))
    b.execute("CREATE TABLE minute_bars(code TEXT, timestamp TEXT, close REAL,"
              " PRIMARY KEY(code, timestamp))")
    b.execute("INSERT INTO minute_bars VALUES('600000', ?, 10.0)",
              ("2026-12-01T09:31:00",))
    b.commit()
    b.close()
    return control, market, bars


def test_no_wave2_filters_the_quant_step_and_handler(tmp_path):
    assert "quant_researcher" in [
        step["agent"] for step in sidecar._sync_steps("preopen", True)]
    assert "quant_researcher" in [
        step["agent"] for step in sidecar._sync_steps("decision", True)]
    assert "quant_researcher" not in [
        step["agent"] for step in sidecar._sync_steps("preopen", False)]
    assert "quant_researcher" not in [
        step["agent"] for step in sidecar._sync_steps("decision", False)]

    control, market, bars = _sidecar_dbs(tmp_path)
    summary = sidecar.run(
        sync="preopen", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), wave2=False,
        now="2026-12-01T08:00:00")

    assert summary["ok"] is True
    assert "quant_researcher" not in [
        item["agent"] for item in summary["steps"]["dispatched"]]
    assert "ResearchBrief" not in summary["artifacts_by_type"]


def test_wave2_mounts_the_quant_handler(tmp_path, monkeypatch):
    # Inject the registry so the sidecar run never opens the production one.
    monkeypatch.setattr(
        quant_researcher, "_read_registry_states", lambda path=None: {})
    control, market, bars = _sidecar_dbs(tmp_path)

    summary = sidecar.run(
        sync="preopen", trade_date=DATE, control_db=str(control),
        market_db=str(market), minute_bars_db=str(bars), wave2=True,
        now="2026-12-01T08:00:00")

    assert summary["ok"] is True
    assert "quant_researcher" in [
        item["agent"] for item in summary["steps"]["dispatched"]]
    assert "ResearchBrief" in summary["artifacts_by_type"]
