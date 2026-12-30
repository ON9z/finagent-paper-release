# -*- coding: utf-8 -*-
import sqlite3

from src.thesis import data_view


def test_universe_and_price_are_previous_day_not_today_close(tmp_path):
    db = tmp_path / "m.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE stock_daily_qfq (code TEXT, date TEXT, open REAL,"
              " high REAL, low REAL, close REAL, pre_close REAL, volume REAL,"
              " amount REAL)")
    rows = [
        ("600000", "2026-01-01", 1, 1, 1, 10, 10, 500, 5000),
        ("600001", "2026-01-01", 1, 1, 1, 10, 10, 100, 1000),
        ("159700", "2026-01-01", 1, 1, 1, 10, 10, 900, 90000),
        ("600000", "2026-01-05", 11, 99, 99, 99, 10, 999999, 999999),
        ("600001", "2026-01-05", 12, 1, 1, 1, 10, 999999, 999999),
    ]
    # A has more *previous-day* amount -> A must be picked first.
    c.executemany("INSERT INTO stock_daily_qfq VALUES (?,?,?,?,?,?,?,?,?)",
                  rows)
    c.commit(); c.close()
    tasks = data_view.load_tasks(str(db), "2026-01-05", limit=1)
    assert len(tasks) == 1
    t = tasks[0]
    assert t.symbol == "600000"  # ETF 159700 is excluded even with higher amount
    assert t.candidate["price"] == 11.0  # today's open, not today's close 99
    assert t.stock_info["day_volume"] == 500  # previous-day volume


def test_zero_open_and_zero_volume_is_marked_suspended(tmp_path):
    db = tmp_path / "m.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE stock_daily_qfq (code TEXT, date TEXT, open REAL,"
              " high REAL, low REAL, close REAL, pre_close REAL, volume REAL,"
              " amount REAL)")
    c.executemany("INSERT INTO stock_daily_qfq VALUES (?,?,?,?,?,?,?,?,?)", [
        ("600000", "2026-01-01", 10, 10, 10, 10, 10, 500, 5000),
        ("600000", "2026-01-05", 0, 0, 0, 0, 10, 0, 0),
    ])
    c.commit(); c.close()
    tasks = data_view.load_tasks(str(db), "2026-01-05", limit=1)
    assert len(tasks) == 1
    t = tasks[0]
    assert t.stock_info["suspended"] is True
    assert t.candidate["price"] == 10.0  # pre_close fallback, but not "tradable"
