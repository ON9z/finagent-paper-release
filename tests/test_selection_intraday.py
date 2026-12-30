# -*- coding: utf-8 -*-
"""Intraday snapshot: minute aggregation and price/volume-only guard."""
from __future__ import annotations

import sqlite3

from src.selection import intraday


def test_minute_agg_ohlc_volume(tmp_path):
    db = tmp_path / "minute.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE minute_bars (code TEXT, timestamp TEXT,"
                 " open REAL, high REAL, low REAL, close REAL,"
                 " volume REAL, amount REAL)")
    rows = [
        ("600000", "2026-12-08 09:30", 10.0, 10.2, 9.9, 10.1, 100, 1010),
        ("600000", "2026-12-08 09:31", 10.1, 10.4, 10.0, 10.3, 200, 2040),
        ("600000", "2026-12-08 09:32", 10.3, 10.5, 10.2, 10.4, 300, 3090),
        ("000001", "2026-12-08 09:30", 5.0, 5.1, 4.9, 5.05, 50, 251),
        ("000001", "2026-12-08 09:31", 5.05, 5.2, 5.0, 5.1, 60, 306),
        ("000002", "2026-12-08 09:30", 8.0, 8.1, 7.9, 8.0, 100, 1000),
        ("000002", "2026-12-08 09:31", 8.0, 8.0, 7.8, 7.9, 50, 500),
        ("000002", "2026-12-08 09:32", 7.9, 8.1, 7.9, 8.0, 80, 800),
    ]
    conn.executemany("INSERT INTO minute_bars VALUES (?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    conn.close()
    out = intraday._minute_agg(str(db), "2026-12-08")
    by = {r.symbol: r for r in out.itertuples(index=False)}
    assert by["600000"].open == 10.0
    assert by["600000"].high == 10.5
    assert by["600000"].low == 9.9
    assert by["600000"].close == 10.4
    # Cumulative feed: the last bar is the day total, not the sum.
    assert by["600000"].volume == 300
    assert by["600000"].amount == 3090
    assert by["000001"].close == 5.1
    assert by["000001"].volume == 60
    # Non-monotonic feed: fall back to the sum and do not undercount.
    assert by["000002"].volume == 230
    assert by["000002"].amount == 2300


def test_spec_supported_price_volume_only():
    ok, bad = intraday.spec_supported(
        [{"factor": "ret", "params": {"days": 20}},
         {"factor": "idio_vol", "params": {}}])
    assert ok is True and bad == []
    ok, bad = intraday.spec_supported([{"factor": "analyst_upside"}])
    assert ok is False and bad
