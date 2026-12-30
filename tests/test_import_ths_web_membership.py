# -*- coding: utf-8 -*-
"""问财网页 membership 导入：概念白名单、新 `*概念`、幂等。"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts.import_ths_web_membership import import_rows  # noqa: E402


def _row(code, concepts):
    return [1, "", code, "名称", "10", "1.0", concepts, "上海", "电子-半导体",
            "主板"]


def test_import_filters_to_the_concept_universe_and_is_idempotent(tmp_path):
    db = str(tmp_path / "m.db")
    rows = [
        _row("000001", "人工智能-融资融券-电子-新锐概念"),
        _row("000002", "人工智能-半导体"),
        _row("000003", "只-有-行业"),
    ]
    first = import_rows(rows, date="2026-12-06", db=db,
                        concepts={"人工智能"})
    assert first["stocks"] == 2
    assert first["rows"] == 3          # 人工智能×2 + 新锐概念×1
    conn = sqlite3.connect(db)
    try:
        got = conn.execute(
            "SELECT code, concept_name FROM ths_web_membership_snapshot"
            " ORDER BY code, concept_name").fetchall()
    finally:
        conn.close()
    assert got == [("000001", "人工智能"), ("000001", "新锐概念"),
                   ("000002", "人工智能")]
    second = import_rows(rows, date="2026-12-06", db=db,
                         concepts={"人工智能"})
    assert second["rows"] == 0         # 同日重跑不重复
