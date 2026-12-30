# -*- coding: utf-8 -*-
"""The first-fill gate must not green-light zero-fill runs."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from scripts import verify_paper_fill


def _fixture(tmp_path: Path, *, trades=0, positions=0, orders=0,
             other_trades=0, paper=None, runs=None,
             order_status="submitted"):
    db = tmp_path / "market.db"
    conn = sqlite3.connect(db)
    try:
        conn.execute("CREATE TABLE sim_trades (id INTEGER PRIMARY KEY,"
                     " portfolio_id INTEGER, executed_at TEXT)")
        conn.execute("CREATE TABLE sim_positions (id INTEGER PRIMARY KEY,"
                     " portfolio_id INTEGER, total_qty INTEGER)")
        conn.execute("CREATE TABLE sim_orders (id INTEGER PRIMARY KEY,"
                     " portfolio_id INTEGER, status TEXT, decision_id TEXT)")
        for i in range(trades):
            conn.execute("INSERT INTO sim_trades VALUES (?,?,?)",
                         (i + 1, 5, "2026-12-08 10:00:00"))
        for i in range(other_trades):
            conn.execute("INSERT INTO sim_trades VALUES (?,?,?)",
                         (100 + i, 6, "2026-12-08 10:00:00"))
        for i in range(positions):
            conn.execute("INSERT INTO sim_positions VALUES (?,?,?)",
                         (i + 1, 5, 100))
        for i in range(orders):
            conn.execute("INSERT INTO sim_orders VALUES (?,?,?,?)",
                         (i + 1, 5, order_status,
                          "2026-12-08:strategy_observing2_pilot_v2:"))
        conn.commit()
    finally:
        conn.close()
    logs = tmp_path / "logs"
    (logs / "research" / "paper_daily").mkdir(parents=True)
    (logs / "strategy" / "strategy_paper_observing2_pilot_v2").mkdir(
        parents=True)
    (logs / "research" / "paper_fill_baseline.json").write_text(
        json.dumps({"date": "2026-12-08", "sim_trades": 0,
                    "sim_positions": 0}), encoding="utf-8")
    (logs / "research" / "paper_daily" / "2026-12-08.json").write_text(
        json.dumps(paper or {}), encoding="utf-8")
    with (logs / "strategy" / "strategy_paper_observing2_pilot_v2"
          / "runs.jsonl").open("w", encoding="utf-8") as fh:
        for row in runs or []:
            fh.write(json.dumps(row) + "\n")
    return db, logs


def test_zero_fill_with_ok_run_is_not_filled(tmp_path):
    db, logs = _fixture(
        tmp_path, paper={"ran": [], "skipped": [{"reason": "late_execution"}]},
        runs=[{"created_at": "2026-12-08T09:50:00", "signal_date": "2026-12-07",
               "execution": {"ok": True, "submitted": 0, "results": [
                   {"status": "skipped_no_live_price"}]}}])
    out = verify_paper_fill.evaluate(
        day="2026-12-08", account="strategy_paper_observing2_pilot_v2",
        market_db=db, logs_root=logs, now=datetime(2026, 12, 8, 9, 56))
    assert out["filled"] is False
    assert "no_trades_today" in out["reasons"]
    assert out["retry_eligible"] is True


def test_fill_requires_all_evidence(tmp_path):
    db, logs = _fixture(
        tmp_path, trades=1, positions=1, orders=1,
        paper={"ran": [{"account": "strategy_paper_observing2_pilot_v2"}],
               "skipped": [{"account": "strategy_paper_observing3_pilot_v2",
                            "reason": "protocol_hash_mismatch"}]},
        runs=[{"created_at": "2026-12-08T09:50:00", "signal_date": "2026-12-07",
               "execution": {"submitted": 1, "results": [
                   {"status": "submitted"}]}}])
    out = verify_paper_fill.evaluate(
        day="2026-12-08", account="strategy_paper_observing2_pilot_v2",
        market_db=db, logs_root=logs, now=datetime(2026, 12, 8, 9, 56))
    assert out["filled"] is True
    assert out["evidence"]["new_trades"] == 1


def test_other_account_trades_do_not_count(tmp_path):
    db, logs = _fixture(tmp_path, other_trades=1,
                        paper={"ran": [{"account":
                                        "strategy_paper_observing2_pilot_v2"}]},
                        runs=[{"created_at": "2026-12-08T09:50:00",
                               "execution": {"submitted": 1}}])
    out = verify_paper_fill.evaluate(
        day="2026-12-08", account="strategy_paper_observing2_pilot_v2",
        market_db=db, logs_root=logs, now=datetime(2026, 12, 8, 9, 56))
    assert out["filled"] is False


def test_uppercase_filled_and_other_skip_is_filled(tmp_path):
    db, logs = _fixture(
        tmp_path, trades=15, positions=15, orders=15,
        order_status="FILLED",
        paper={"ran": [{"account": "strategy_paper_observing2_pilot_v2"}],
               "skipped": [{"account": "strategy_paper_observing3_pilot_v2",
                            "reason": "protocol_hash_mismatch"}]},
        runs=[{"created_at": "2026-12-08T09:50:00",
               "execution": {"submitted": 0, "results": [
                   {"status": "submitted"}] * 15}}])
    out = verify_paper_fill.evaluate(
        day="2026-12-08", account="strategy_paper_observing2_pilot_v2",
        market_db=db, logs_root=logs, now=datetime(2026, 12, 8, 9, 56))
    assert out["filled"] is True
    assert out["paper_label"] == "ran"
    assert out["evidence"]["submitted_orders"] == 15
    assert out["evidence"]["run_submitted"] == 15
    assert out["conflicts"] == []


def test_target_skipped_with_trades_is_conflict_but_filled(tmp_path):
    db, logs = _fixture(
        tmp_path, trades=1, positions=1, orders=1,
        paper={"ran": [], "skipped": [{
            "account": "strategy_paper_observing2_pilot_v2",
            "reason": "late_execution"}]},
        runs=[{"created_at": "2026-12-08T09:50:00",
               "execution": {"submitted": 1, "results": [
                   {"status": "submitted"}]}}])
    out = verify_paper_fill.evaluate(
        day="2026-12-08", account="strategy_paper_observing2_pilot_v2",
        market_db=db, logs_root=logs, now=datetime(2026, 12, 8, 9, 56))
    assert out["filled"] is True
    assert "paper_daily_skipped_but_trades_exist" in out["conflicts"]


def test_paper_daily_conflict_is_reported(tmp_path):
    db, logs = _fixture(tmp_path, paper={"ran": [{
        "account": "strategy_paper_observing2_pilot_v2"}]},
                        runs=[{"created_at": "2026-12-08T09:50:00",
                               "execution": {"submitted": 0}}])
    out = verify_paper_fill.evaluate(
        day="2026-12-08", account="strategy_paper_observing2_pilot_v2",
        market_db=db, logs_root=logs, now=datetime(2026, 12, 8, 9, 56))
    assert "paper_daily_ran_but_no_trades" in out["conflicts"]


def test_retry_window_and_already_retried(tmp_path):
    paper = {"ran": [], "skipped": [{"reason": "late_execution"}]}
    sub1 = tmp_path / "late"
    sub1.mkdir()
    db, logs = _fixture(sub1, paper=paper, runs=[
        {"created_at": "2026-12-08T09:50:00",
         "execution": {"submitted": 0}}])
    out = verify_paper_fill.evaluate(
        day="2026-12-08", account="strategy_paper_observing2_pilot_v2",
        market_db=db, logs_root=logs, now=datetime(2026, 12, 8, 10, 1))
    assert out["retry_eligible"] is False
    sub2 = tmp_path / "retried"
    sub2.mkdir()
    db2, logs2 = _fixture(sub2, paper=paper, runs=[
        {"created_at": "2026-12-08T09:50:00", "retry_of": "r1",
         "execution": {"submitted": 0}}])
    out = verify_paper_fill.evaluate(
        day="2026-12-08", account="strategy_paper_observing2_pilot_v2",
        market_db=db2, logs_root=logs2, now=datetime(2026, 12, 8, 9, 56))
    assert out["retry_eligible"] is False


def test_protocol_mismatch_or_stale_bar_is_not_filled(tmp_path):
    db, logs = _fixture(
        tmp_path, paper={"ran": [], "skipped": [{"reason": "protocol_hash_mismatch"}]},
        runs=[{"created_at": "2026-12-08T09:50:00",
               "execution": {"submitted": 0, "results": [
                   {"status": "skipped_no_bar"}]}}])
    out = verify_paper_fill.evaluate(
        day="2026-12-08", account="strategy_paper_observing2_pilot_v2",
        market_db=db, logs_root=logs, now=datetime(2026, 12, 8, 9, 56))
    assert out["filled"] is False
    assert "no_positions" in out["reasons"]
