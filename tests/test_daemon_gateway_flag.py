from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timezone

import pytest

from src.agent import agent_flags, agent_lessons as al, agent_registry as ar
from src.agent import decision_ledger as dl
from src.agent.trading_daemon import TradingDaemon


@pytest.fixture()
def ctrl(tmp_path, monkeypatch):
    path = str(tmp_path / "events.db")
    monkeypatch.setattr(dl, "DEFAULT_DB", path)
    c = dl.connect(path)
    dl.init_schema(c)
    ar.init_schema(c)
    al.init_schema(c)
    ar.register_account(c, "agent_paper", "paper_agent", 100_000.0, enabled=True)
    c.close()
    return path


SIGNALS = [{"symbol": "000001", "direction": "BUY", "confidence": 0.6,
            "reason": "test", "quantity": 100}]

_SIM_MARKET_SCHEMA = """
CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL, initial_capital REAL);
CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
  symbol TEXT, total_qty INTEGER, available_qty INTEGER, market_value REAL);
CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT);
CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT, total_value REAL,
  daily_return REAL, PRIMARY KEY(portfolio_id,date));
INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000.0,100000.0);
"""


class _Self:
    """Stand-in for TradingDaemon with the per-symbol quote data times."""

    def __init__(self, data_time):
        self._quote_data_time_by_symbol = {"000001": data_time}


def _redirect_all_dbs(tmp_path, monkeypatch):
    """Point every hardcoded DB the mirror opens at temp DBs.

    The control ledger is already temp via ``ctrl`` (``dl.DEFAULT_DB``). This
    redirects the market DB and the minute-bar DB, which the mirror opens
    directly. Returns a fresh quote/bar timestamp.
    """
    mkt = tmp_path / "market_data.db"
    m = sqlite3.connect(mkt)
    m.executescript(_SIM_MARKET_SCHEMA)
    m.commit()
    m.close()

    fresh = datetime.now(timezone.utc).isoformat(timespec="seconds")
    bars = tmp_path / "minute_bars.db"
    b = sqlite3.connect(bars)
    b.execute("CREATE TABLE minute_bars(code TEXT, timestamp TEXT)")
    b.execute("INSERT INTO minute_bars VALUES('000001', ?)", (fresh,))
    b.commit()
    b.close()

    real_connect = sqlite3.connect

    def _connect(path, *args, **kwargs):
        norm = str(path).replace("\\", "/")
        if norm.endswith("minute_bars.db"):
            return real_connect(bars, *args, **kwargs)
        if norm.endswith("/market_data.db"):
            return real_connect(mkt, *args, **kwargs)
        return real_connect(path, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", _connect)
    return fresh


def test_mirror_flag_off_is_noop(ctrl, monkeypatch):
    monkeypatch.setattr(agent_flags, "AGENT_GATEWAY_ENABLED", False)
    TradingDaemon._mirror_signals_to_agent_paper(
        object(), SIGNALS, "main_paper", date(2026, 11, 29), "normal_trading")
    c = dl.connect(ctrl)
    assert c.execute("SELECT COUNT(*) FROM agent_events").fetchone()[0] == 0


def test_mirror_shadow_never_fills(ctrl, monkeypatch, tmp_path):
    monkeypatch.setattr(agent_flags, "AGENT_GATEWAY_ENABLED", True)
    monkeypatch.setattr(agent_flags, "AGENT_SHADOW_MODE", True)

    # Fully hermetic: ledger (ctrl), market and minute-bars all point at temp
    # DBs, and the fake self certifies the symbol with a fresh quote time, so
    # the PIT gate passes deterministically.
    fresh = _redirect_all_dbs(tmp_path, monkeypatch)

    TradingDaemon._mirror_signals_to_agent_paper(
        _Self(fresh), SIGNALS, "main_paper", date.today(), "normal_trading")
    c = dl.connect(ctrl)
    types = [r[0] for r in c.execute(
        "SELECT event_type FROM agent_events ORDER BY event_id")]
    assert "DecisionProposed" in types
    assert "OrderSubmitted" in types
    assert "OrderRejected" in types
    assert "OrderFilled" not in types


def test_mirror_only_for_hunter(ctrl, monkeypatch):
    monkeypatch.setattr(agent_flags, "AGENT_GATEWAY_ENABLED", True)
    monkeypatch.setattr(agent_flags, "AGENT_SHADOW_MODE", True)
    TradingDaemon._mirror_signals_to_agent_paper(
        object(), SIGNALS, "portfolio_2", date(2026, 11, 29), "normal_trading")
    c = dl.connect(ctrl)
    assert c.execute("SELECT COUNT(*) FROM agent_events").fetchone()[0] == 0


def test_mirror_applies_active_lesson(ctrl, monkeypatch, tmp_path):
    monkeypatch.setattr(agent_flags, "AGENT_GATEWAY_ENABLED", True)
    monkeypatch.setattr(agent_flags, "AGENT_SHADOW_MODE", True)
    c = dl.connect(ctrl)
    lid = al.emit_lesson(
        c, decision_id="d0", symbol="000001", feature="signal_confidence",
        applies_to="entry_confidence", magnitude=0.1, confidence=0.8,
        evidence={"note": "seed"},
    )
    al.activate(c, lid)
    c.close()

    fresh = _redirect_all_dbs(tmp_path, monkeypatch)
    TradingDaemon._mirror_signals_to_agent_paper(
        _Self(fresh), SIGNALS, "main_paper", date.today(), "normal_trading")

    c = dl.connect(ctrl)
    row = c.execute(
        "SELECT payload_json FROM agent_events"
        " WHERE event_type='DecisionProposed' ORDER BY event_id DESC LIMIT 1"
    ).fetchone()
    payload = json.loads(row[0])
    assert payload["base_confidence"] == pytest.approx(0.6)
    assert payload["confidence"] == pytest.approx(0.7)
    assert payload["applied_lessons"] == [lid]


def test_halt_blocks_mirror(ctrl, monkeypatch):
    monkeypatch.setattr(agent_flags, "AGENT_GATEWAY_ENABLED", True)
    monkeypatch.setattr(agent_flags, "AGENT_SHADOW_MODE", True)
    from src.agent.kill_switch import halt
    c = dl.connect(ctrl)
    halt(c, "drawdown", scope="agent_paper")
    c.close()

    TradingDaemon._mirror_signals_to_agent_paper(
        object(), SIGNALS, "main_paper", date(2026, 11, 29), "normal_trading")

    c = dl.connect(ctrl)
    n = c.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type='DecisionProposed'"
    ).fetchone()[0]
    assert n == 0


def test_mirror_sell_without_agent_holding_is_skipped(ctrl, monkeypatch, tmp_path):
    monkeypatch.setattr(agent_flags, "AGENT_GATEWAY_ENABLED", True)
    monkeypatch.setattr(agent_flags, "AGENT_SHADOW_MODE", True)
    fresh = _redirect_all_dbs(tmp_path, monkeypatch)
    sell = [dict(SIGNALS[0], direction="SELL")]
    TradingDaemon._mirror_signals_to_agent_paper(
        _Self(fresh), sell, "main_paper", date.today(), "normal_trading")
    c = dl.connect(ctrl)
    n = c.execute("SELECT COUNT(*) FROM agent_events").fetchone()[0]
    assert n == 0
