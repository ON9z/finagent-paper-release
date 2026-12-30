# -*- coding: utf-8 -*-
"""Read-only public catalogs do not fabricate, leak paths, or write DBs."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from src.research import public_catalog, strategy_library


def _registry_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.execute(
            "CREATE TABLE factor_registry (factor TEXT, state TEXT, since TEXT,"
            " note TEXT, updated_at TEXT)")
        conn.executemany(
            "INSERT INTO factor_registry VALUES (?,?,?,?,?)",
            [("ret", "dead", "2026-01-01", "x", "2026-12-07T10:00:00"),
             ("dividend_lowvol", "wired", "2026-01-01", "x",
              "2026-12-07T11:00:00"),
             ("panic_extreme", "wired", "2026-01-01", "x",
              "2026-12-07T12:00:00")])
        conn.commit()
    finally:
        conn.close()


def test_factor_catalog_union_and_no_paths(tmp_path):
    db = tmp_path / "market.db"
    _registry_db(db)
    out = public_catalog.build_factor_catalog(market_db=db)
    assert out["status"] == "ok"
    assert out["count"] == 63
    assert out["live_count"] == 0
    names = {f["name"] for f in out["factors"]}
    assert {"dividend_lowvol", "panic_extreme"} <= names
    assert any(not f["in_library"] for f in out["factors"])
    text = json.dumps(out, ensure_ascii=False)
    assert "C:\\" not in text and "D:/" not in text


def test_factor_catalog_missing_registry_is_partial(tmp_path):
    out = public_catalog.build_factor_catalog(market_db=tmp_path / "none.db")
    assert out["status"] == "partial"
    assert out["count"] == 61
    assert out["reason"].startswith("registry_")


def _ledger(path: Path) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.execute(
            "CREATE TABLE research_experiments (experiment_id TEXT PRIMARY KEY,"
            " protocol_id TEXT, spec_hash TEXT, git_sha TEXT, data_start TEXT,"
            " data_end TEXT, mechanism_family TEXT, metrics_json TEXT,"
            " gate_margins_json TEXT, verdict TEXT, duration_s REAL,"
            " rss_peak_mb REAL, created_at TEXT)")
        conn.commit()
    finally:
        conn.close()


def test_strategy_catalog_exposes_paper_ready_and_ledger(tmp_path):
    root = tmp_path / "research"
    root.mkdir()
    spec = {
        "benchmark": "000300", "end": "2024-06-28",
        "execution": {"fill": "next_open", "lot": 100,
                      "max_participation": 0.05, "signal_lag_days": 1},
        "portfolio": {"cov_window": 60, "industry_cap": 0.3,
                      "max_weight": 0.1, "rebalance_days": 5, "top_k": 20,
                      "weighting": "score"},
        "regime": None,
        "risk": {"cash_floor": 0.0, "stop_loss_pct": None,
                 "time_stop_days": None, "trailing_pct": None},
        "score": {"nan_policy": "drop", "terms": [
            {"factor": "ret", "params": {}, "transform": "z", "weight": 1.0}],
            "winsor": [0.01, 0.99]},
        "spec_version": 2, "start": "2023-03-01", "universe": "main",
    }
    entry = strategy_library.create(
        "demo", spec, protocol_id="p1", data_start="2023-03-01",
        data_end="2024-06-28", git_sha="abc", author="human",
        root=root)
    ledger = root / "ledger.db"
    _ledger(ledger)
    conn = sqlite3.connect(ledger)
    try:
        conn.execute(
            "INSERT INTO research_experiments VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("e1", "p1", entry["spec_hash"], "abc", "2023-03-01",
             "2024-06-28", "demo", '{"rank_ic":0.02,"dsr":0.9}',
             '{"rank_ic":0.02}', "PASS", 1.0, 1.0,
             "2026-12-07T00:00:00"))
        conn.commit()
    finally:
        conn.close()
    panel = tmp_path / "panel"
    panel.mkdir()
    out = public_catalog.build_strategy_catalog(
        library_root=root, ledger_db=ledger, panel=panel)
    assert out["status"] == "ok"
    version = out["strategies"][0]["versions"][0]
    assert version["state"] == "validated"
    assert version["verdict"] == "PASS"
    assert version["paper_ready"] is True
    assert version["equity_curve"] == "not_stored"
    assert strategy_library.names(root=root) == ["demo"]
    assert strategy_library.ledger_detail(entry, db_path=ledger)["verdict"] == "PASS"


def test_paper_catalog_zero_fill_is_not_fabricated(tmp_path):
    db = tmp_path / "market.db"
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "CREATE TABLE sim_portfolios (id INTEGER, name TEXT,"
            " initial_capital REAL, cash REAL, created_at TEXT, is_active INT)")
        conn.execute("INSERT INTO sim_portfolios VALUES (5,'s',200000,NULL,'x',1)")
        conn.execute(
            "CREATE TABLE sim_positions (id INTEGER, portfolio_id INTEGER,"
            " symbol TEXT, total_qty INTEGER)")
        conn.execute(
            "CREATE TABLE sim_trades (id INTEGER, portfolio_id INTEGER,"
            " symbol TEXT, executed_at TEXT)")
        conn.execute(
            "CREATE TABLE sim_daily_snapshots (id INTEGER, portfolio_id INTEGER,"
            " date TEXT, total_value REAL)")
        conn.commit()
    finally:
        conn.close()
    panel = tmp_path / "panel"
    panel.mkdir()
    (panel / "paper_accounts.json").write_text("{}", encoding="utf-8")
    out = public_catalog.build_paper_catalog(market_db=db, panel=panel)
    assert out["status"] == "ok"
    assert out["paper_status"] == "pending"
    account = out["accounts"]["s"]
    assert account["cash"] is None
    assert account["positions"] == []
    assert account["trades"] == []
    assert account["counts"]["positions"] == 0


def test_build_all_atomic_and_sanitized(tmp_path):
    root = tmp_path / "research"
    root.mkdir()
    panel = tmp_path / "panel"
    summary = public_catalog.build_all(
        panel=panel, library_root=root, ledger_db=root / "ledger.db",
        market_db=tmp_path / "none.db")
    assert set(summary) == {"factor_catalog.json", "strategy_catalog.json",
                            "experiment_catalog.json", "paper_catalog.json",
                            "stock_names.json", "factor_usage.json"}
    for path in panel.glob("*.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert "status" in payload
        assert "C:\\" not in path.read_text(encoding="utf-8")


def test_build_factor_usage_empty_library(tmp_path):
    out = public_catalog.build_factor_usage(library_root=tmp_path / "research")
    assert out["status"] == "ok"
    assert out["factors"] == {}
