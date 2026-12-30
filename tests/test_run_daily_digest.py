"""C3 — the daily digest reports failures and never treats "no data" as clear."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pytest

from scripts import run_daily_digest as digest

DAY = "2026-12-04"


@pytest.fixture
def world(tmp_path):
    root = tmp_path / "logs"
    org = root / "agent_org"
    org.mkdir(parents=True)
    for name in digest.SYNC_LOG.values():
        (org / f"FinAgent_Org_{name}.log").write_text(
            json.dumps({"trade_date": DAY, "ok": True, "clean": True}) + "\n",
            encoding="utf-8")
    for sub, payload in (("selection", {"ok": True}), ("forecast", {"ok": True})):
        d = root / sub
        d.mkdir()
        (d / f"{DAY}.json").write_text(json.dumps(payload), encoding="utf-8")
    basket = root / "basket"
    basket.mkdir()
    (basket / f"{DAY}.report.json").write_text(
        json.dumps({"ok": True, "legs": 2, "results": []}), encoding="utf-8")

    market = tmp_path / "market.db"
    c = sqlite3.connect(str(market))
    c.executescript("""
    CREATE TABLE stock_daily(code TEXT, date TEXT);
    CREATE TABLE stock_daily_qfq(code TEXT, date TEXT, close REAL);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, cash REAL, positions_value REAL);
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL,
      initial_capital REAL);
    CREATE TABLE sim_positions(portfolio_id INTEGER, symbol TEXT,
      total_qty INTEGER, available_qty INTEGER, avg_cost REAL,
      current_price REAL, market_value REAL, peak_price REAL,
      holding_days INTEGER);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, direction TEXT, quantity INTEGER, limit_price REAL,
      status TEXT, reason TEXT, placed_at TEXT, decision_id TEXT);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, order_id INTEGER,
      portfolio_id INTEGER, symbol TEXT, direction TEXT, quantity INTEGER,
      price REAL, amount REAL, commission REAL, stamp_tax REAL,
      transfer_fee REAL, executed_at TEXT);
    CREATE TABLE strategy_signals(symbol TEXT, date TEXT);
    INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000,100000);
    """)
    c.execute("INSERT INTO stock_daily VALUES('600000', ?)", (DAY,))
    c.execute("INSERT INTO stock_daily_qfq VALUES('600000', ?, 10)", (DAY,))
    c.execute("INSERT INTO strategy_signals VALUES('600000', ?)", (DAY,))
    for i in range(8):
        c.execute("INSERT INTO sim_daily_snapshots VALUES(3, ?, 100000, 50000, 50000)",
                  (f"2026-11-{24 + i:02d}",))
    c.execute("INSERT INTO sim_daily_snapshots VALUES"
              "(3,'2026-12-04',100000,50000,50000)")
    c.commit()
    c.close()
    return {"root": root, "org": org, "market": str(market), "tmp": tmp_path}


def _run(world, **over):
    return digest.build_digest(
        DAY, market_db=world["market"], org_dir=world["org"],
        logs_root=world["root"], digest_dir=world["tmp"] / "digest",
        panel_dir=world["tmp"] / "panel",
        now=datetime(2026, 12, 4, 19, tzinfo=timezone.utc), **over)


def test_all_clear(world):
    result = _run(world)
    assert result["status"] == "ok", [c for c in result["checks"] if c["status"] == "fail"]
    assert result["failed"] == []
    assert (world["tmp"] / "digest" / f"{DAY}.json").is_file()
    assert (world["tmp"] / "panel" / "daily_digest.json").is_file()
    assert not (world["tmp"] / "panel" / "digest.json").exists()


def test_structure_check_fails_only_when_the_source_is_complete():
    """源库不足 ⇒ warn（数据缺口）；源库完整而报告缺失/失败 ⇒ fail。"""
    missing = {"unknowns": ["no_stock_daily_rows"]}
    assert digest._check_structure(missing, 5)["status"] == "warn"
    assert digest._check_structure(missing, 1200)["status"] == "fail"
    alert = {"as_of": "2026-12-04", "status": "alert", "unknowns": ["breadth_none"]}
    assert digest._check_structure(alert, 1200)["status"] == "fail"
    ok = {"as_of": "2026-12-04", "status": "ok",
          "themes": {"industry": {"top": ["银行"]}}, "unknowns": []}
    assert digest._check_structure(ok, 1200)["status"] == "ok"
    # 普跌日没有入选行业：报告有效，digest 记 warn（⛔ 不是 fail）
    empty = {"as_of": "2026-12-04", "status": "ok", "note": "no_eligible_theme",
             "themes": {"industry": {"top": []}}, "unknowns": []}
    assert digest._check_structure(empty, 1200)["status"] == "warn"


def test_missing_sync_is_an_alert(world):
    (world["org"] / "FinAgent_Org_Close.log").unlink()
    result = _run(world)
    assert result["status"] == "alert"
    assert "task_success" in result["failed"]


def test_stale_data_is_an_alert(world):
    c = sqlite3.connect(world["market"])
    c.execute("UPDATE stock_daily SET date='2026-11-01'")
    c.commit()
    c.close()
    result = _run(world)
    assert "data_freshness" in result["failed"]


def test_no_snapshots_is_an_alert_not_clear(world):
    c = sqlite3.connect(world["market"])
    c.execute("DELETE FROM sim_daily_snapshots")
    c.commit()
    c.close()
    result = _run(world)
    assert "exposure_p95" in result["failed"]
    assert "drawdown_7d" in result["failed"]


def test_push_off_never_touches_the_notifier(world, monkeypatch):
    def boom():
        raise AssertionError("notifier must not be called")
    monkeypatch.setattr("src.utils.notify.get_notifier", boom)
    assert _run(world, notify=False)["status"] == "ok"


def test_push_on_sends_one_summary(world, monkeypatch):
    calls = []

    class N:
        def send(self, title, text):
            calls.append((title, text))
            return True

    monkeypatch.setattr("src.utils.notify.get_notifier", lambda: N())
    _run(world, notify=True)
    assert len(calls) == 1


def test_notify_on_fail_does_not_send_an_ok_digest(world, monkeypatch):
    calls = []

    class N:
        def send(self, title, text):
            calls.append((title, text))
            return True

    monkeypatch.setattr("src.utils.notify.get_notifier", lambda: N())
    result = _run(world, notify=True, notify_on_fail=True)
    assert result["status"] == "ok"
    assert calls == []


def test_risk_gate_and_allocation_checks_have_asymmetric_status(tmp_path):
    import json
    panel = tmp_path / "research" / "panel"
    panel.mkdir(parents=True)
    (panel / "risk_gate.json").write_text(json.dumps({
        "risk_gate": {"mode": "enforce", "ok": False,
                      "reasons": [{"code": "max_single"}]}}), encoding="utf-8")
    out = digest._check_risk_gate_artifact(tmp_path)
    assert out["status"] == "fail"

    (panel / "risk_gate.json").write_text(json.dumps({
        "as_of": "2026-12-04",
        "risk_gate": {"mode": "shadow", "ok": True,
                      "reasons": []}}), encoding="utf-8")
    assert digest._check_risk_gate_artifact(
        tmp_path, "2026-12-07")["status"] == "warn"

    (panel / "strategy_allocation.json").write_text(json.dumps({
        "status": "no_eligible", "weights": {}, "rejected": []}),
        encoding="utf-8")
    assert digest._check_strategy_allocation(tmp_path)["status"] == "warn"
    (panel / "strategy_allocation.json").write_text(json.dumps({
        "status": "ok", "weights": {"s": 1.0}, "rejected": []}),
        encoding="utf-8")
    assert digest._check_strategy_allocation(tmp_path)["status"] == "ok"


def test_concept_membership_freshness_matrix(tmp_path, monkeypatch):
    from src.analysis import board_membership as bm
    monkeypatch.setattr(bm, "MIN_STOCKS", 3)
    db = tmp_path / "membership.db"
    c = sqlite3.connect(db)
    c.executescript("""
    CREATE TABLE stock_daily(date TEXT);
    CREATE TABLE ths_web_membership_snapshot(snapshot_date TEXT, code TEXT,
      concept_name TEXT, source TEXT DEFAULT 'iwencai_web');
    CREATE TABLE em_board_membership_snapshot(snapshot_date TEXT, code TEXT,
      board_code TEXT, board_name TEXT, src TEXT DEFAULT 'em');
    """)
    import pandas as pd
    for d in pd.bdate_range("2026-11-02", "2026-12-04"):
        c.execute("INSERT INTO stock_daily VALUES(?)", (d.strftime("%Y-%m-%d"),))
    codes = ["000001", "000002", "000003", "000004"]
    for code in codes:
        c.execute("INSERT INTO ths_web_membership_snapshot VALUES"
                  "('2026-12-04',?,'人工智能','iwencai_web')", (code,))
        c.execute("INSERT INTO em_board_membership_snapshot VALUES"
                  "('2026-12-04',?,'BK1','人工智能','em')", (code,))
    c.commit()
    c.close()
    ok = digest._check_concept_membership_freshness("2026-12-04", str(db), 5000)
    assert ok["status"] == "ok"
    # ths 过龄（11-01），EM 仍新鲜 ⇒ warn + degraded
    c = sqlite3.connect(db)
    c.execute("UPDATE ths_web_membership_snapshot SET snapshot_date='2026-11-01'")
    c.commit()
    c.close()
    warn = digest._check_concept_membership_freshness("2026-12-04", str(db), 5000)
    assert warn["status"] == "warn"
    assert warn["value"]["degraded"] == "ths_web_stale"
    # 两源都过龄 ⇒ fail
    c = sqlite3.connect(db)
    c.execute("UPDATE em_board_membership_snapshot SET snapshot_date='2026-11-01'")
    c.commit()
    c.close()
    fail = digest._check_concept_membership_freshness("2026-12-04", str(db), 5000)
    assert fail["status"] == "fail"
    # 缺表 + 完整源库 ⇒ fail；缺表 + 合成小库 ⇒ warn
    empty = tmp_path / "empty.db"
    sqlite3.connect(empty).close()
    assert digest._check_concept_membership_freshness(
        "2026-12-04", str(empty), 5000)["status"] == "fail"
    assert digest._check_concept_membership_freshness(
        "2026-12-04", str(empty), 1)["status"] == "warn"


def test_announcement_freshness_matrix(tmp_path):
    db = tmp_path / "ann.db"
    c = sqlite3.connect(db)
    c.executescript("""
    CREATE TABLE stock_daily(date TEXT);
    CREATE TABLE apocdata_announcements(ann_date TEXT);
    """)
    import pandas as pd
    for d in pd.bdate_range("2026-11-02", "2026-12-04"):
        c.execute("INSERT INTO stock_daily VALUES(?)", (d.strftime("%Y-%m-%d"),))
    c.execute("INSERT INTO apocdata_announcements VALUES('2026-12-04')")
    c.commit()
    c.close()
    assert digest._check_announcement_freshness(
        "2026-12-04", str(db), 5000)["status"] == "ok"
    c = sqlite3.connect(db)
    c.execute("UPDATE apocdata_announcements SET ann_date='2026-12-01'")
    c.commit()
    c.close()
    assert digest._check_announcement_freshness(
        "2026-12-04", str(db), 5000)["status"] == "warn"
    c = sqlite3.connect(db)
    c.execute("UPDATE apocdata_announcements SET ann_date='2026-11-01'")
    c.commit()
    c.close()
    assert digest._check_announcement_freshness(
        "2026-12-04", str(db), 5000)["status"] == "fail"
    empty = tmp_path / "empty.db"
    sqlite3.connect(empty).close()
    assert digest._check_announcement_freshness(
        "2026-12-04", str(empty), 5000)["status"] == "fail"
    assert digest._check_announcement_freshness(
        "2026-12-04", str(empty), 1)["status"] == "warn"



def test_forecast_scorecard_check_maps_statuses():
    assert digest._check_forecast_scorecard(
        {"status": "ok", "horizons": {}})["status"] == "ok"
    assert digest._check_forecast_scorecard(
        {"status": "pending", "horizons": {}})["status"] == "warn"
    assert digest._check_forecast_scorecard(
        {"status": "fail", "horizons": {}})["status"] == "fail"
    assert digest._check_forecast_scorecard(None)["status"] == "fail"
