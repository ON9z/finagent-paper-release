# -*- coding: utf-8 -*-
import sqlite3

from src.thesis import paper_sim


def test_paper_sim_uses_next_day_open_and_t1_exit(tmp_path):
    db = tmp_path / "m.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE stock_daily_qfq (code TEXT, date TEXT, open REAL,"
              " high REAL, low REAL, close REAL, pre_close REAL, volume REAL,"
              " amount REAL)")
    c.executemany("INSERT INTO stock_daily_qfq VALUES (?,?,?,?,?,?,?,?,?)", [
        ("A", "2026-01-05", 10, 10, 10, 10, 10, 100, 1000),
        ("A", "2026-01-06", 11, 11, 11, 11, 11, 100, 1000),
        ("A", "2026-01-07", 12, 12, 12, 12, 12, 100, 1000),
    ])
    c.commit(); c.close()
    out = paper_sim.simulate(str(db), [{
        "task_id": "2026-01-05:A", "ok": True,
        "final": {"symbol": "A", "quantity": 100}}])
    assert out["filled"] == 1 and out["t1_violations"] == 0
    rec = out["records"][0]
    assert rec["entry"] == 11 and rec["exit"] == 12
    assert rec["entry_day"] == "2026-01-06"
