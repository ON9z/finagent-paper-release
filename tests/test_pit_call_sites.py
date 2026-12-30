import json
import sqlite3
from datetime import date, datetime, timedelta, timezone

from src.agent import agent_flags
from src.agent import agent_registry as reg, decision_ledger as dl
from src.agent import pit_snapshot as ps, risk_state
from src.agent.gateway_adapter import submit_signal
from src.agent.kill_switch import _latest_data_snapshot, check_kill_switch
from src.agent.signal_time import register_minute_bar_snapshot, signal_data_time
from src.agent.trading_daemon import TradingDaemon


def _setup(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    for m in (dl, ps, reg, risk_state):
        m.init_schema(c)
    reg.seed_defaults(c); reg.set_enabled(c, "agent_paper", True)
    m = sqlite3.connect(tmp_path / "m.db"); m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER, market_value REAL);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT, total_value REAL,
      daily_return REAL, PRIMARY KEY(portfolio_id,date));
    INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000.0,100000.0);
    """)
    m.commit()
    return c, m


def test_daily_snapshot_uses_data_time_not_ingest(tmp_path):
    c, m = _setup(tmp_path)
    now = datetime.now(timezone.utc)
    old = now - timedelta(hours=1)
    sid = ps.register_data_snapshot(
        c, "orchestrator_decide", old.isoformat(timespec="seconds"),
        "ref:1", now=now.isoformat(timespec="seconds"),
    )
    did = dl.append_event(c, "DecisionProposed", {"account": "agent_paper"},
                          decision_id="d1", actor="t")
    res = submit_signal(
        c,
        intent_kwargs={"decision_id": "d1", "account": "agent_paper",
                       "symbol": "600000", "side": "BUY", "quantity": 100,
                       "snapshot_id": sid, "limit_price": 10.0},
        shadow=True, portfolio_loader=lambda account: None,
        market_conn=m, max_snapshot_age_seconds=86400,
    )
    assert res.reason == "shadow_no_execution"  # not STALE_SNAPSHOT
    assert check_kill_switch(c, market_conn=m, now=now.isoformat(timespec="seconds")) == []


def test_kill_switch_rejects_future_event_time(tmp_path):
    c, m = _setup(tmp_path)
    now = datetime.now(timezone.utc)
    ps.register_data_snapshot(
        c, "minute_bars", (now + timedelta(minutes=10)).isoformat(timespec="seconds"),
        "ref:f", now=now.isoformat(timespec="seconds"),
    )
    reasons = check_kill_switch(c, market_conn=m, now=now.isoformat(timespec="seconds"))
    assert any("stale_snapshot" in r for r in reasons)


def test_mixed_offsets_are_stored_and_ordered_as_utc(tmp_path):
    """A text ORDER BY must not pick the lexicographically larger timestamp.

    ``2026-11-30T06:00:00+08:00`` is *earlier* (22:00Z) than
    ``2026-11-29T23:30:00+00:00`` yet sorts *after* it as a raw string.
    """
    c, m = _setup(tmp_path)
    utc_early = ps.register_data_snapshot(
        c, "sina", "2026-11-29T20:00:00+00:00", "ref:a",
        now="2026-11-29T20:00:05+00:00",
    )
    cst_later = ps.register_data_snapshot(  # chronologically later than utc_early
        c, "minute_bars", "2026-11-30T05:00:00+08:00", "ref:b",
        now="2026-11-30T05:00:05+08:00",
    )
    lexically_largest = ps.register_data_snapshot(  # 22:00Z: lexically largest, not latest
        c, "minute_bars", "2026-11-30T06:00:00+08:00", "ref:c",
        now="2026-11-30T06:00:05+08:00",
    )
    utc_latest = ps.register_data_snapshot(
        c, "sina", "2026-11-29T23:30:00+00:00", "ref:d",
        now="2026-11-29T23:30:05+00:00",
    )

    stored = {
        sid: ps.get_snapshot(c, sid)["event_time"]
        for sid in (utc_early, cst_later, lexically_largest, utc_latest)
    }
    assert all(v.endswith("+00:00") for v in stored.values())
    assert stored[cst_later] == "2026-11-29T21:00:00+00:00"
    assert stored[lexically_largest] == "2026-11-29T22:00:00+00:00"
    assert stored[utc_latest] == "2026-11-29T23:30:00+00:00"

    assert _latest_data_snapshot(c) == ("sina", "2026-11-29T23:30:00+00:00")
    # With now=23:40Z the latest is 10 min old and inside every mapped budget;
    # picking the lexically largest (22:00Z) instead would report it stale.
    assert check_kill_switch(
        c, market_conn=m, now="2026-11-29T23:40:00+00:00") == []


# ── C3: signal data time (not mirror time) drives the snapshot ──────────────

def test_signal_data_time_prefers_data_time():
    assert signal_data_time(
        {"data_time": "2026-11-30T09:30:00+00:00",
         "ts": "2026-11-30T10:00:00+00:00",
         "timestamp": "2026-11-30T11:00:00+00:00"},
        "sym", "fb",
    ) == "2026-11-30T09:30:00+00:00"


def test_signal_data_time_falls_back_through_ts_and_timestamp():
    assert signal_data_time({"ts": "t-ts", "timestamp": "t-stamp"}, "sym", "fb") == "t-ts"
    assert signal_data_time({"timestamp": "t-stamp"}, "sym", "fb") == "t-stamp"
    # Empty values must fall through, not be returned as "".
    assert signal_data_time({"data_time": "", "ts": "t-ts"}, "sym", "fb") == "t-ts"


def test_signal_data_time_uses_symbol_time_then_fallback():
    # No signal-level timestamp: the symbol's quote time is the data clock.
    assert signal_data_time({}, "sym", "fb") == "sym"
    assert signal_data_time(
        {"data_time": None, "ts": None, "timestamp": ""}, "sym", "fb") == "sym"
    assert signal_data_time({}, None, "fb") == "fb"
    # No signal time, no symbol time and no fallback => uncertified, never now.
    assert signal_data_time({}, None, None) is None
    assert signal_data_time({"data_time": "", "ts": None}, None, None) is None


# ── C4/I9: per-source freshness, not the global latest ──────────────────────

def test_required_sources_catches_stale_source_masked_by_global_latest(tmp_path):
    c, m = _setup(tmp_path)
    now = datetime.now(timezone.utc)
    now_s = now.isoformat(timespec="seconds")
    ps.register_data_snapshot(
        c, "minute_bars", (now - timedelta(minutes=30)).isoformat(timespec="seconds"),
        "ref:mb", now=now_s,
    )
    ps.register_data_snapshot(c, "daemon_signal", now_s, "ref:ds", now=now_s)

    # Global latest is the fresh daemon_signal, so the old global check is blind.
    assert check_kill_switch(c, market_conn=m, now=now_s) == []

    reasons = check_kill_switch(
        c, market_conn=m, now=now_s,
        required_sources={"daemon_signal": 900, "minute_bars": 900},
    )
    assert any("minute_bars" in r and r.startswith("stale_snapshot") for r in reasons)
    assert not any("daemon_signal" in r for r in reasons)


def test_required_sources_reports_missing_source(tmp_path):
    c, m = _setup(tmp_path)
    now_s = datetime.now(timezone.utc).isoformat(timespec="seconds")
    reasons = check_kill_switch(
        c, market_conn=m, now=now_s, required_sources={"minute_bars": 900})
    assert "stale_snapshot:missing:minute_bars" in reasons


# ── C4/I9: submit_signal consults the per-source freshness gate ─────────────

def _intent_kwargs(sid, decision_id):
    return {"decision_id": decision_id, "account": "agent_paper",
            "symbol": "600000", "side": "BUY", "quantity": 100,
            "snapshot_id": sid}


def test_submit_signal_rejects_when_required_source_is_stale(tmp_path):
    c, m = _setup(tmp_path)
    now = datetime.now(timezone.utc)
    now_s = now.isoformat(timespec="seconds")
    ps.register_data_snapshot(
        c, "minute_bars", (now - timedelta(minutes=30)).isoformat(timespec="seconds"),
        "ref:mb", now=now_s,
    )
    sid = ps.register_data_snapshot(c, "daemon_signal", now_s, "ref:ds", now=now_s)
    dl.append_event(c, "DecisionProposed", {"account": "agent_paper"},
                    decision_id="d-stale", actor="t")

    res = submit_signal(
        c, intent_kwargs=_intent_kwargs(sid, "d-stale"),
        shadow=True, portfolio_loader=lambda account: None, market_conn=m,
        required_sources={"daemon_signal": 900, "minute_bars": 900},
        now_fn=lambda: now_s,
    )
    assert res.success is False and res.reason == "stale_snapshot"
    rejects = dl.iter_events(c, decision_id="d-stale", event_type="OrderRejected")
    assert len(rejects) == 1
    payload = json.loads(rejects[0]["payload_json"])
    assert payload["reason"] == "stale_snapshot"
    assert "minute_bars" in payload["detail"]
    assert dl.iter_events(
        c, decision_id="d-stale", event_type="OrderSubmitted") == []


def test_submit_signal_passes_when_all_required_sources_are_fresh(tmp_path):
    c, m = _setup(tmp_path)
    now = datetime.now(timezone.utc)
    now_s = now.isoformat(timespec="seconds")
    ps.register_data_snapshot(
        c, "minute_bars", (now - timedelta(seconds=30)).isoformat(timespec="seconds"),
        "ref:mb", now=now_s,
    )
    sid = ps.register_data_snapshot(c, "daemon_signal", now_s, "ref:ds", now=now_s)
    dl.append_event(c, "DecisionProposed", {"account": "agent_paper"},
                    decision_id="d-fresh", actor="t")

    res = submit_signal(
        c, intent_kwargs=_intent_kwargs(sid, "d-fresh"),
        shadow=True, portfolio_loader=lambda account: None, market_conn=m,
        required_sources={"daemon_signal": 900, "minute_bars": 900},
        now_fn=lambda: now_s,
    )
    assert res.reason == "shadow_no_execution"  # passed the freshness gate


# ── N2: a missing bar must register nothing (no fabricated watermark) ──────

def test_register_minute_bar_snapshot_only_for_real_bar(tmp_path):
    c, _ = _setup(tmp_path)
    now_s = datetime.now(timezone.utc).isoformat(timespec="seconds")

    assert register_minute_bar_snapshot(c, None, "2026-12-01", now_s) is None
    assert c.execute(
        "SELECT COUNT(*) FROM data_snapshots WHERE source='minute_bars'"
    ).fetchone()[0] == 0

    # Positive control: a real bar IS registered.
    assert register_minute_bar_snapshot(c, now_s, "2026-12-01", now_s) is not None
    assert c.execute(
        "SELECT COUNT(*) FROM data_snapshots WHERE source='minute_bars'"
    ).fetchone()[0] == 1


# ── C3 at the source: the mirror uses the exchange quote data_time ─────────

_SIM_MARKET_SCHEMA = """
CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL, initial_capital REAL);
CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
  symbol TEXT, total_qty INTEGER, available_qty INTEGER, market_value REAL);
CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT);
CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT, total_value REAL,
  daily_return REAL, PRIMARY KEY(portfolio_id,date));
INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000.0,100000.0);
"""

_MIRROR_SIGNALS = [{"symbol": "000001", "direction": "BUY", "confidence": 0.6,
                    "reason": "test", "quantity": 100}]


def _mirror_ledger(tmp_path, monkeypatch):
    events = tmp_path / "events.db"
    monkeypatch.setattr(dl, "DEFAULT_DB", str(events))
    c = dl.connect(events)
    dl.init_schema(c)
    reg.init_schema(c)
    reg.seed_defaults(c)
    reg.set_enabled(c, "agent_paper", True)
    c.close()
    return events


def _redirect_mirror_dbs(tmp_path, monkeypatch, bar_ts=None):
    """Point the mirror's hardcoded minute_bars/market paths at temp DBs."""
    bars = tmp_path / "minute_bars.db"
    b = sqlite3.connect(bars)
    b.execute("CREATE TABLE minute_bars(code TEXT, timestamp TEXT)")
    if bar_ts:
        b.execute("INSERT INTO minute_bars VALUES('000001', ?)", (bar_ts,))
    b.commit()
    b.close()

    mkt = tmp_path / "market_data.db"
    m = sqlite3.connect(mkt)
    m.executescript(_SIM_MARKET_SCHEMA)
    m.commit()
    m.close()

    real_connect = sqlite3.connect

    def _connect(path, *args, **kwargs):
        norm = str(path).replace("\\", "/")
        if norm.endswith("minute_bars.db"):
            return real_connect(bars, *args, **kwargs)
        if norm.endswith("/market_data.db"):
            return real_connect(mkt, *args, **kwargs)
        return real_connect(path, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", _connect)
    return mkt


def _run_mirror(monkeypatch, per_symbol, signals=None):
    monkeypatch.setattr(agent_flags, "AGENT_GATEWAY_ENABLED", True)
    monkeypatch.setattr(agent_flags, "AGENT_SHADOW_MODE", True)

    class _Self:
        _quote_data_time_by_symbol = per_symbol

    TradingDaemon._mirror_signals_to_agent_paper(
        _Self(), signals or _MIRROR_SIGNALS, "main_paper", date.today(),
        "normal_trading")


def _two_signals():
    return [
        {"symbol": "000001", "direction": "BUY", "confidence": 0.6,
         "reason": "a", "quantity": 100},
        {"symbol": "600000", "direction": "BUY", "confidence": 0.6,
         "reason": "b", "quantity": 100},
    ]


def test_mirror_per_symbol_stale_a_fresh_b(tmp_path, monkeypatch):
    """(a) One batch: A's own quote is stale, B's is fresh."""
    events = _mirror_ledger(tmp_path, monkeypatch)
    now = datetime.now(timezone.utc)
    fresh = (now - timedelta(seconds=30)).isoformat(timespec="seconds")
    stale = (now - timedelta(minutes=30)).isoformat(timespec="seconds")
    _redirect_mirror_dbs(tmp_path, monkeypatch, bar_ts=fresh)

    _run_mirror(monkeypatch, {"000001": stale, "600000": fresh}, _two_signals())

    c = dl.connect(events)
    snap_times = sorted(r[0] for r in c.execute(
        "SELECT event_time FROM data_snapshots WHERE source='daemon_signal'"))
    assert snap_times == sorted([stale, fresh])
    subs = [json.loads(r[0]) for r in c.execute(
        "SELECT payload_json FROM agent_events WHERE event_type='OrderSubmitted'")]
    assert [s["symbol"] for s in subs] == ["600000"]
    reasons = [json.loads(r[0])["reason"] for r in c.execute(
        "SELECT payload_json FROM agent_events WHERE event_type='OrderRejected'")]
    assert "stale_snapshot" in reasons          # A rejected on its own time
    assert "shadow_no_execution" in reasons     # B submitted (shadow)
    c.close()


def test_mirror_no_quote_time_skips_fail_closed(tmp_path, monkeypatch):
    """(b) Fallback source (no data_time): no daemon_signal, no order."""
    events = _mirror_ledger(tmp_path, monkeypatch)
    now = datetime.now(timezone.utc)
    fresh_bar = (now - timedelta(seconds=30)).isoformat(timespec="seconds")
    _redirect_mirror_dbs(tmp_path, monkeypatch, bar_ts=fresh_bar)

    _run_mirror(monkeypatch, {})  # no per-symbol data time at all

    c = dl.connect(events)
    assert c.execute(
        "SELECT COUNT(*) FROM data_snapshots WHERE source='daemon_signal'"
    ).fetchone()[0] == 0
    types = [r[0] for r in c.execute("SELECT event_type FROM agent_events")]
    assert "DecisionProposed" not in types
    assert "OrderSubmitted" not in types and "OrderRejected" not in types
    # The bar source is independent and is still registered.
    assert c.execute(
        "SELECT COUNT(*) FROM data_snapshots WHERE source='minute_bars'"
    ).fetchone()[0] == 1
    c.close()


def test_mirror_dead_collector_rejects_with_fresh_quote(tmp_path, monkeypatch):
    """(c) Fresh quote but stale bar: the minute_bars source rejects."""
    events = _mirror_ledger(tmp_path, monkeypatch)
    now = datetime.now(timezone.utc)
    fresh = (now - timedelta(seconds=30)).isoformat(timespec="seconds")
    stale_bar = (now - timedelta(minutes=30)).isoformat(timespec="seconds")
    _redirect_mirror_dbs(tmp_path, monkeypatch, bar_ts=stale_bar)

    _run_mirror(monkeypatch, {"000001": fresh})

    c = dl.connect(events)
    bar = c.execute(
        "SELECT event_time FROM data_snapshots WHERE source='minute_bars'").fetchone()
    sig = c.execute(
        "SELECT event_time FROM data_snapshots WHERE source='daemon_signal'").fetchone()
    assert bar is not None and bar[0] == stale_bar
    assert sig is not None and sig[0] == fresh
    types = [r[0] for r in c.execute("SELECT event_type FROM agent_events")]
    assert "OrderSubmitted" not in types
    rej = json.loads(c.execute(
        "SELECT payload_json FROM agent_events WHERE event_type='OrderRejected'"
    ).fetchone()[0])
    assert rej["reason"] == "stale_snapshot"
    assert "minute_bars" in rej["detail"]
    c.close()


def test_mirror_fresh_quote_and_bar_passes(tmp_path, monkeypatch):
    """(d) Fresh quote + fresh bar => the shadow order is submitted."""
    events = _mirror_ledger(tmp_path, monkeypatch)
    now = datetime.now(timezone.utc)
    fresh = (now - timedelta(seconds=30)).isoformat(timespec="seconds")
    _redirect_mirror_dbs(tmp_path, monkeypatch, bar_ts=fresh)

    _run_mirror(monkeypatch, {"000001": fresh})

    c = dl.connect(events)
    types = [r[0] for r in c.execute("SELECT event_type FROM agent_events")]
    assert "OrderSubmitted" in types and "OrderFilled" not in types
    c.close()
