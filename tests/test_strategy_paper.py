# -*- coding: utf-8 -*-
"""策略仿真盘：目标/仅信号/纸面缝/版本账户/状态漂移。

评测器与 gateway 在纸面测试里被替换成可断言的假实现；这里咬的是**编排**：
账户命名、run_id 幂等、paper 的 validated 闸、状态漂移阻断、execute 的
account/decision_prefix。
"""
from __future__ import annotations

import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import ledger, strategy_library as lib, strategy_paper as sp
from src.research.spec import validate_spec

DATES = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-08-01", "2026-12-04")]
SYMS = [f"{i:06d}" for i in range(1, 7)]


def _spec(start: str, end: str) -> dict:
    return validate_spec({
        "spec_version": 1, "universe": "all", "start": start, "end": end,
        "score": {"terms": [{"factor": "ret", "params": {"days": 5},
                             "weight": 1.0, "transform": "z"}],
                  "winsor": [0.01, 0.99], "nan_policy": "drop"},
        "portfolio": {"top_k": 3, "weighting": "equal", "rebalance_days": 1,
                      "max_weight": 1.0, "industry_cap": 1.0},
        "regime": None,
        "risk": {"stop_loss_pct": None, "trailing_pct": None,
                 "time_stop_days": None, "cash_floor": 0.0},
        "execution": {"signal_lag_days": 1, "fill": "next_open", "lot": 100},
        "benchmark": "000300",
    })


def _mk(tmp_path):
    market = tmp_path / "market.db"
    rng = np.random.default_rng(11)
    ret = 0.0005 + rng.normal(size=(len(DATES), len(SYMS))) * 0.01
    close = 20.0 * np.cumprod(1.0 + ret, axis=0)
    c = sqlite3.connect(market)
    c.executescript("""
    CREATE TABLE stock_daily_qfq(code TEXT, date TEXT, close REAL, open REAL,
      amount REAL);
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL);
    CREATE TABLE stocks(code TEXT, name TEXT, industry_sw_l1 TEXT,
      list_date TEXT, delist_date TEXT);
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL,
      initial_capital REAL, commission_rate REAL, min_commission REAL,
      stamp_tax_rate REAL, is_active INTEGER);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER, avg_cost REAL,
      current_price REAL, market_value REAL, peak_price REAL,
      holding_days INTEGER);
    """)
    for i, d in enumerate(DATES):
        for j, s in enumerate(SYMS):
            px = float(close[i, j])
            c.execute("INSERT INTO stock_daily_qfq VALUES(?,?,?,?,?)",
                      (s, d, px, px, 1e8))
            c.execute("INSERT INTO stock_daily VALUES(?,?,?)", (s, d, px))
    c.executemany("INSERT INTO stocks VALUES(?,?,?,?,?)",
                  [(s, "测试股", "银行", "2000-01-01", None) for s in SYMS])
    c.execute("INSERT INTO sim_portfolios VALUES(1,'strategy_paper_demo_v1',"
              "100000,100000,0.00025,5,0.0005,1)")
    c.commit()
    c.close()
    return market


def _library(tmp_path, spec, *, pass_row=False):
    root = tmp_path / "research"
    root.mkdir()
    entry = lib.create("demo", spec, protocol_id="a1b2c3d4e5f6",
                       data_start=DATES[0], data_end=DATES[-1],
                       git_sha="deadbeef", author="human", root=root)
    if pass_row:
        db = root / "ledger.db"
        conn = sqlite3.connect(db)
        ledger.init_schema(conn)
        ledger.record(conn, {
            "protocol_id": entry["protocol_id"], "spec_hash": entry["spec_hash"],
            "git_sha": "deadbeef", "data_start": DATES[0],
            "data_end": DATES[-1], "mechanism_family": "fam",
            "metrics_json": {"n_trials": 1}, "gate_margins_json": {},
            "verdict": "PASS", "duration_s": 0.1,
        }, jsonl_path=root / "experiments.jsonl")
        conn.close()
    return root, entry


def test_dry_run_and_signal_only_never_touch_the_broker(tmp_path, monkeypatch):
    market = _mk(tmp_path)
    spec = _spec(DATES[0], DATES[-1])
    root, _ = _library(tmp_path, spec)
    called = []
    monkeypatch.setattr(sp.basket, "execute_plan",
                        lambda *a, **k: called.append(k) or {"ok": True})
    dry = sp.run("demo", 1, signal_date=DATES[-1], market_db=str(market),
                 root=str(root), state_root=str(tmp_path / "state"),
                 dry_run=True)
    assert dry["ok"] is True and dry["targets"] and dry["legs"]
    assert called == []
    assert not (tmp_path / "state" / "strategy_paper_demo_v1" / "runs.jsonl").exists()

    sig = sp.run("demo", 1, signal_date=DATES[-1], market_db=str(market),
                 root=str(root), state_root=str(tmp_path / "state"))
    assert sig["ok"] is True and sig["record"]["mode"] == "signal"
    assert called == []
    runs = tmp_path / "state" / "strategy_paper_demo_v1" / "runs.jsonl"
    assert runs.is_file()
    again = sp.run("demo", 1, signal_date=DATES[-1], market_db=str(market),
                   root=str(root), state_root=str(tmp_path / "state"))
    assert again["duplicate"] is True


def test_zero_fill_paper_run_can_retry_once(tmp_path, monkeypatch):
    market = _mk(tmp_path)
    spec = _spec(DATES[0], DATES[-1])
    root, entry = _library(tmp_path, spec, pass_row=True)
    monkeypatch.setattr(sp.lib, "status", lambda *a, **k: {
        "state": "validated", "spec_hash": entry["spec_hash"]})
    monkeypatch.setattr(sp.protocol, "load", lambda pid, dir=None: {
        "implemented_by": {"hash": entry["spec_hash"]}})
    calls = []

    def zero_exec(built, **kwargs):
        calls.append("zero")
        return {"ok": True, "results": [
            {"status": "skipped_no_live_price"} for _ in built["legs"]]}

    monkeypatch.setattr(sp.basket, "execute_plan", zero_exec)
    first = sp.run("demo", 1, signal_date=DATES[-1], market_db=str(market),
                   control_db="", root=str(root),
                   state_root=str(tmp_path / "state"), paper=True,
                   accepted_fill_deviation=True,
                   now=datetime(2026, 12, 7, 9, 0))
    assert first["ok"] is True and first["duplicate"] is False

    def filled_exec(built, **kwargs):
        calls.append("filled")
        return {"ok": True, "submitted": len(built["legs"]),
                "results": [{"status": "submitted"} for _ in built["legs"]]}

    monkeypatch.setattr(sp.basket, "execute_plan", filled_exec)
    second = sp.run("demo", 1, signal_date=DATES[-1], market_db=str(market),
                    control_db="", root=str(root),
                    state_root=str(tmp_path / "state"), paper=True,
                    accepted_fill_deviation=True, retry_unfilled=True,
                    now=datetime(2026, 12, 8, 9, 50))
    assert second["ok"] is True and second["duplicate"] is False
    assert second["record"]["retry_of"] == first["run_id"]
    assert calls == ["zero", "filled"]

    third = sp.run("demo", 1, signal_date=DATES[-1], market_db=str(market),
                   control_db="", root=str(root),
                   state_root=str(tmp_path / "state"), paper=True,
                   accepted_fill_deviation=True, retry_unfilled=True,
                   now=datetime(2026, 12, 9, 9, 50))
    assert third["duplicate"] is True


def test_paper_requires_a_validated_version(tmp_path):
    market = _mk(tmp_path)
    spec = _spec(DATES[0], DATES[-1])
    root, _ = _library(tmp_path, spec)   # 没有 PASS 行 ⇒ unvalidated
    out = sp.run("demo", 1, signal_date=DATES[-1], market_db=str(market),
                 root=str(root), state_root=str(tmp_path / "state"),
                 paper=True, accepted_fill_deviation=True,
                 now=datetime(2026, 12, 7, 9, 0))
    assert out["ok"] is False
    assert out["reason"].startswith("paper_requires_validated")


def test_paper_uses_the_version_account_and_prefix(tmp_path, monkeypatch):
    market = _mk(tmp_path)
    spec = _spec(DATES[0], DATES[-1])
    root, entry = _library(tmp_path, spec, pass_row=True)
    monkeypatch.setattr(sp.lib, "status", lambda *a, **k: {
        "state": "validated", "spec_hash": entry["spec_hash"]})
    monkeypatch.setattr(sp.protocol, "load", lambda pid, dir=None: {
        "implemented_by": {"hash": entry["spec_hash"]}})
    captured = {}

    def fake_exec(built, **kwargs):
        captured["built"] = built
        captured.update(kwargs)
        return {"ok": True, "results": [{"status": "submitted"}]}

    monkeypatch.setattr(sp.basket, "execute_plan", fake_exec)
    out = sp.run("demo", 1, signal_date=DATES[-1], market_db=str(market),
                 control_db="", root=str(root),
                 state_root=str(tmp_path / "state"), paper=True,
                 accepted_fill_deviation=True,
                 now=datetime(2026, 12, 7, 9, 0))
    assert out["ok"] is True, out
    assert captured["account"] == "strategy_paper_demo_v1"
    assert captured["decision_prefix"] == "strategy_demo_v1"
    assert captured["built"]["legs"]


def test_state_drift_blocks_paper(tmp_path, monkeypatch):
    market = _mk(tmp_path)
    spec = _spec(DATES[0], DATES[-1])
    root, entry = _library(tmp_path, spec, pass_row=True)
    monkeypatch.setattr(sp.lib, "status", lambda *a, **k: {
        "state": "validated", "spec_hash": entry["spec_hash"]})
    monkeypatch.setattr(sp.protocol, "load", lambda pid, dir=None: {
        "implemented_by": {"hash": entry["spec_hash"]}})
    account = sp.account_for("demo", 1)
    state = {"schema_version": 1, "account": account, "run_count": 1,
             "last_cash": 1.0, "last_positions_hash": "x"}
    sp.save_state(state, account, str(tmp_path / "state"))
    out = sp.run("demo", 1, signal_date=DATES[-1], market_db=str(market),
                 control_db="", root=str(root),
                 state_root=str(tmp_path / "state"), paper=True,
                 accepted_fill_deviation=True,
                 now=datetime(2026, 12, 7, 9, 0))
    assert out["ok"] is False
    assert out["reason"] == "state_drift:cash"


def test_cli_refuses_live():
    from scripts.run_strategy_paper import main
    assert main(["--name", "demo", "--version", "1", "--live"]) == 2


def test_paper_passes_execution_date_to_execute_plan(tmp_path, monkeypatch):
    market = _mk(tmp_path)
    spec = _spec(DATES[0], DATES[-1])
    root, entry = _library(tmp_path, spec, pass_row=True)
    monkeypatch.setattr(sp.lib, "status", lambda *a, **k: {
        "state": "validated", "spec_hash": entry["spec_hash"]})
    monkeypatch.setattr(sp.protocol, "load", lambda pid, dir=None: {
        "implemented_by": {"hash": entry["spec_hash"]}})
    captured = {}

    def fake_exec(built, **kwargs):
        captured.update(kwargs)
        return {"ok": True, "submitted": 0, "results": []}

    monkeypatch.setattr(sp.basket, "execute_plan", fake_exec)
    out = sp.run("demo", 1, signal_date=DATES[-2],
                 execution_date=DATES[-1], market_db=str(market),
                 control_db="", root=str(root),
                 state_root=str(tmp_path / "state"), paper=True,
                 accepted_fill_deviation=True,
                 now=datetime(2026, 12, 7, 9, 50))
    assert out["ok"] is True
    assert captured["trade_date"] == DATES[-1]
