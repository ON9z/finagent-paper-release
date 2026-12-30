# -*- coding: utf-8 -*-
"""`scripts/verify_money_flow_backfill.py` 的判据锁（总账 `A97` 的「续」）。

⚠ 为什么有这条测试（本仓：**一条不在自动通路上的断言 = 不存在**）：
`A97` 的旧判据住在 `logs/tmp/`（⛔ gitignored）⇒ 它**跑一次算一次**、谁也守不住它。
新判据落进了 `scripts/`，但如果没人**自动跑**它，它仍然只是一份文件。
⇒ 本文件用**自带小库**（⛔ 不碰生产库）把它的判决逐条钉死。

⭐ 本文件守的是**判决**（退出码），⛔ 不是「源码里有这句话」：
  0 = 通过 · 1 = 断言不成立 · 2 = 入参缺失（⛔ 判不了 ≠ 通过）
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load():
    """按路径加载脚本（`scripts/` 不是包，⛔ 不靠 import 机制）。"""
    spec = importlib.util.spec_from_file_location(
        "verify_money_flow_backfill", ROOT / "scripts" / "verify_money_flow_backfill.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# 四行覆盖四种口径（顺序/边界直接取自 `money_flow_caliber` 的判定体）：
#   decimal_pct（带小数）· whole_pct_quantized（整数量化）· exotic（主力三列全 0）· missing（NULL）
ROWS = [
    ("600519", "2026-05-06", 1.23, 0.5, 0.73, 0.2, 0.3),
    ("000001", "2026-05-06", 10.0, 4.0, 6.0, 0.0, 0.0),
    ("000002", "2026-05-06", 0.0, 0.0, 0.0, 1.5, 2.5),
    ("000003", "2026-05-06", None, 0.0, 0.0, 0.0, 0.0),
]


@pytest.fixture()
def db(tmp_path):
    p = tmp_path / "m.db"
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE money_flow_daily "
              "(symbol TEXT, date TEXT, main_net REAL, super_large REAL, "
              " large REAL, medium REAL, small REAL)")
    c.executemany("INSERT INTO money_flow_daily VALUES (?,?,?,?,?,?,?)", ROWS)
    c.commit()
    c.close()
    return str(p).replace("\\", "/")


def _backup(tmp_path, pairs, name="bk.json"):
    p = tmp_path / name
    p.write_text(json.dumps({"rows": [{"symbol": s, "date": d} for s, d in pairs]}),
                 encoding="utf-8")
    return str(p)


def test_good_backup_passes(db, tmp_path, capsys):
    """A 全过 + B 够下界 ⇒ 0。"""
    m = _load()
    rc = m.main(["--db", db, "--backup", _backup(tmp_path, [("600519", "2026-05-06")]),
                 "--window-start", "2026-05-01", "--floor", "2"])
    out = capsys.readouterr().out
    assert rc == 0, out
    assert "✅ 通过" in out
    # 分母必须被打出来（本仓：没有分母的计数不许当结论读）
    assert "分母 = 4 行" in out


def test_backup_row_still_old_caliber_fails(db, tmp_path, capsys):
    """⭐ 核心断言：被点名的行**写后仍是** whole_pct_quantized ⇒ A 红 ⇒ 1。"""
    m = _load()
    rc = m.main(["--db", db, "--backup", _backup(tmp_path, [("000001", "2026-05-06")]),
                 "--window-start", "2026-05-01", "--floor", "1"])
    out = capsys.readouterr().out
    assert rc == 1, out
    assert "⛔ 不成立" in out and "whole_pct_quantized" in out


def test_backup_row_missing_from_db_fails(db, tmp_path, capsys):
    """⚠ 「行不存在」与「口径对了」不是一回事 ⇒ 也算 A 红。"""
    m = _load()
    rc = m.main(["--db", db, "--backup", _backup(tmp_path, [("999999", "2026-05-06")]),
                 "--window-start", "2026-05-01", "--floor", "1"])
    out = capsys.readouterr().out
    assert rc == 1, out
    assert "行不存在 = 1" in out


def test_floor_too_high_fails(db, tmp_path, capsys):
    """⭐ B 是**下界**闸：窗口非 decimal 行数 < floor ⇒ 1（防闸塌成哑巴全绿）。"""
    m = _load()
    rc = m.main(["--db", db, "--backup", _backup(tmp_path, [("600519", "2026-05-06")]),
                 "--window-start", "2026-05-01", "--floor", "999999"])
    out = capsys.readouterr().out
    assert rc == 1, out
    assert "下界" in out


def test_missing_backup_is_two_not_zero(db, tmp_path):
    """⭐ 判不了 ≠ 通过：备份文件不存在 ⇒ 2（⛔ 不是 0）。"""
    m = _load()
    rc = m.main(["--db", db, "--backup", str(tmp_path / "nope.json"),
                 "--window-start", "2026-05-01", "--floor", "1"])
    assert rc == 2


def test_empty_backup_is_two_not_zero(db, tmp_path):
    """空备份 ⇒ 2（⛔ 不是「0 行全过」）。"""
    m = _load()
    rc = m.main(["--db", db, "--backup", _backup(tmp_path, []),
                 "--window-start", "2026-05-01", "--floor", "1"])
    assert rc == 2
