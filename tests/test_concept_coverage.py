# -*- coding: utf-8 -*-
"""概念 PIT 覆盖率：基线排除、前向填充规则、连续天数。"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.analysis.concept_coverage import (BASELINE_DATE, coverage,
                                           _longest_calendar_streak)


def _db(tmp_path) -> sqlite3.Connection:
    conn = sqlite3.connect(tmp_path / "m.db")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
    CREATE TABLE concept_member_snapshot(snapshot_date TEXT, code TEXT,
      concept_name TEXT);
    CREATE TABLE stock_daily(date TEXT);
    """)
    for day in ("2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"):
        conn.execute("INSERT INTO stock_daily VALUES(?)", (day,))
    rows = [
        # A：连续 3 个交易日
        ("2026-12-01", "A"), ("2026-12-02", "A"), ("2026-12-03", "A"),
        # B：只有今天
        ("2026-12-03", "B"),
        # C：只有 seed 基线
        (BASELINE_DATE, "C"),
        # D：12-01 与 12-03（12-02 靠前向填充）
        ("2026-12-01", "D"), ("2026-12-03", "D"),
    ]
    for day, concept in rows:
        conn.execute("INSERT INTO concept_member_snapshot VALUES(?,?,?)",
                     (day, "000001", concept))
    conn.commit()
    return conn


def test_coverage_excludes_the_baseline_and_applies_forward_fill(tmp_path):
    conn = _db(tmp_path)
    try:
        out = coverage(conn, as_of="2026-12-03")
    finally:
        conn.close()
    assert out["recent_trading_days"] == ["2026-12-01", "2026-12-02",
                                          "2026-12-03"]
    a = out["concepts"]["A"]
    assert (a["snapshots"], a["max_calendar_streak"], a["forward_filled_days"],
            a["eligible_last_n"]) == (3, 3, 3, True)
    b = out["concepts"]["B"]
    assert (b["snapshots"], b["forward_filled_days"], b["eligible_last_n"]) == (
        1, 1, False)
    c = out["concepts"]["C"]
    assert c["baseline_only"] is True and c["snapshots"] == 0
    d = out["concepts"]["D"]
    assert (d["snapshots"], d["forward_filled_days"], d["eligible_last_n"]) == (
        2, 3, True)
    assert out["summary"] == {
        "concepts": 4, "baseline_only": 1, "eligible_last_n": 2,
        "not_eligible": 2}


def test_calendar_streak_counts_days_not_snapshots():
    assert _longest_calendar_streak(
        ["2026-12-01", "2026-12-02", "2026-12-04"]) == 2
    assert _longest_calendar_streak([]) == 0
