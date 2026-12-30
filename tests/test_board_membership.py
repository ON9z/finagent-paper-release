# -*- coding: utf-8 -*-
"""东财板块归属读取：地域/指数/属性过滤、半日快照、过龄、未来日期。"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.analysis import board_membership as bm


def _db(tmp_path) -> sqlite3.Connection:
    conn = sqlite3.connect(tmp_path / "m.db")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
    CREATE TABLE em_board_membership_snapshot(
      snapshot_date TEXT, code TEXT, board_code TEXT, board_name TEXT,
      src TEXT DEFAULT 'em');
    CREATE TABLE stock_daily(code TEXT, date TEXT);
    """)
    for day in ("2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"):
        conn.execute("INSERT INTO stock_daily VALUES('000001', ?)", (day,))
    rows = []
    for code, boards in {
        "000001": ["人工智能", "贵州板块", "HS300_", "融资融券", "昨日涨停"],
        "000002": ["人工智能", "贵州板块", "HS300_", "融资融券"],
        "000003": ["人工智能", "HS300_", "融资融券"],
        "000004": ["银行", "HS300_"],
    }.items():
        for board in boards:
            rows.append(("2026-12-04", code, "BK0000", board))
    conn.executemany(
        "INSERT INTO em_board_membership_snapshot VALUES(?,?,?,?,?)",
        [(d, c, bc, n, "em") for d, c, bc, n in rows])
    conn.commit()
    return conn


def test_is_theme_filters_regions_indices_and_attributes():
    assert bm.is_theme("人工智能")
    assert bm.is_theme("酿酒概念")
    assert not bm.is_theme("贵州板块")
    assert not bm.is_theme("HS300_")
    assert not bm.is_theme("融资融券")
    assert not bm.is_theme("股东户数减少")
    assert not bm.is_theme("连续亏损")
    assert not bm.is_theme("证金持股")
    assert not bm.is_theme("2026中报预增")
    assert bm.is_theme("国企改革")
    assert bm.is_theme("专精特新")


def test_load_groups_keeps_themes_and_reports_exclusions(tmp_path):
    conn = _db(tmp_path)
    try:
        groups, meta = bm.load_groups(conn, "2026-12-04", min_stocks=3)
    finally:
        conn.close()
    assert set(groups) == {"人工智能", "银行"}
    assert groups["人工智能"] == {"000001", "000002", "000003"}
    assert groups["银行"] == {"000004"}
    assert meta["source"] == "em_slist"
    assert meta["mapping_as_of"] == "2026-12-04"
    assert meta["stocks"] == 4
    assert meta["boards"] == 2
    assert meta["excluded_boards"] >= 4


def test_partial_day_is_refused(tmp_path):
    conn = _db(tmp_path)
    try:
        groups, meta = bm.load_groups(conn, "2026-12-04", min_stocks=10)
    finally:
        conn.close()
    assert groups is None
    assert meta["reason"] == "partial_day"
    assert meta["stocks"] == 4 and meta["required_stocks"] == 10


def test_future_snapshot_is_excluded(tmp_path):
    conn = _db(tmp_path)
    try:
        conn.execute("INSERT INTO em_board_membership_snapshot VALUES"
                     "('2026-12-05','000001','BK1','未来题材','em')")
        conn.commit()
        groups, meta = bm.load_groups(conn, "2026-12-04", min_stocks=3)
        assert "未来题材" not in groups
        assert meta["mapping_as_of"] == "2026-12-04"
    finally:
        conn.close()


def test_stale_snapshot_is_refused(tmp_path):
    conn = sqlite3.connect(tmp_path / "stale.db")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
    CREATE TABLE em_board_membership_snapshot(
      snapshot_date TEXT, code TEXT, board_code TEXT, board_name TEXT,
      src TEXT DEFAULT 'em');
    CREATE TABLE stock_daily(code TEXT, date TEXT);
    """)
    conn.execute("INSERT INTO em_board_membership_snapshot VALUES"
                 "('2026-11-20','000001','BK1','旧题材','em')")
    for day in ("2026-11-21", "2026-11-24", "2026-12-01", "2026-12-04"):
        conn.execute("INSERT INTO stock_daily VALUES('000001', ?)", (day,))
    conn.commit()
    try:
        groups, meta = bm.load_groups(conn, "2026-12-04", min_stocks=1,
                                      max_age=1)
    finally:
        conn.close()
    assert groups is None and meta["reason"] == "stale_em_board_snapshot"
    assert meta["gap_trading_days"] > 1


def test_load_ths_web_groups_filters_attributes(tmp_path):
    conn = _db(tmp_path)
    conn.executescript("""
    CREATE TABLE ths_web_membership_snapshot(snapshot_date TEXT, code TEXT,
      concept_name TEXT, source TEXT DEFAULT 'iwencai_web');
    """)
    rows = []
    for code in ("000001", "000002", "000003", "000004"):
        for name in ("人工智能", "融资融券", "贵州板块"):
            rows.append(("2026-12-04", code, name))
    for code in ("000001", "000002", "000003"):
        rows.append(("2026-12-04", code, "专精特新"))
    conn.executemany("INSERT INTO ths_web_membership_snapshot VALUES(?,?,?,?)",
                     [(d, c, n, "iwencai_web") for d, c, n in rows])
    conn.commit()
    try:
        groups, meta = bm.load_ths_web_groups(conn, "2026-12-04", min_stocks=3)
    finally:
        conn.close()
    assert set(groups) == {"人工智能", "专精特新"}
    assert groups["专精特新"] == {"000001", "000002", "000003"}
    assert meta["source"] == "iwencai_web"
    assert meta["stocks"] == 4


def test_missing_table_is_explicit(tmp_path):
    conn = sqlite3.connect(tmp_path / "empty.db")
    try:
        groups, meta = bm.load_groups(conn, "2026-12-04")
    finally:
        conn.close()
    assert groups is None and meta["reason"] == "no_em_board_table"


def test_too_broad_board_is_removed(tmp_path):
    conn = _db(tmp_path)
    try:
        groups, meta = bm.load_groups(conn, "2026-12-04", min_stocks=3,
                                      max_board_size=2)
    finally:
        conn.close()
    assert "人工智能" not in groups       # 3 members > 2
    assert "人工智能" in meta["too_broad"]
