# -*- coding: utf-8 -*-
"""``scripts/run_screener.py`` 的 CLI 契约（第三期 S1）。

判据只咬 brief 写死的 rc 与 dry-run：

- ``ok=True`` ⇒ rc 0；``empty_universe`` / ``low_coverage`` ⇒ rc 1；
- 输入 / DB / spec 错误 ⇒ rc 2；
- ``--dry-run`` ⇒ 一个文件都不写（目录前后文件数相等）；
- 非 dry-run ⇒ 三个落点：``<date>.json``（canonical）+ ``latest.json``（指针）+
  面板裁剪摘要；⛔ 不写每日 markdown。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

import src.selection.screener as screener

_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO / "scripts"))
import run_screener as cli  # noqa: E402

_SCHEMA = """
CREATE TABLE stock_daily_qfq (
    code TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL,
    pre_close REAL, change_pct REAL, turnover REAL, volume REAL, amount REAL,
    total_mv REAL, circ_mv REAL, pe_ttm REAL, pb REAL,
    PRIMARY KEY (code, date));
CREATE TABLE stocks (
    code TEXT PRIMARY KEY, name TEXT, industry_sw_l1 TEXT,
    list_date TEXT, delist_date TEXT);
"""

_DATES = [d.date().isoformat() for d in pd.bdate_range("2026-01-05", periods=65)]
_AS_OF = _DATES[-1]


def _mk_db(tmp_path, codes, *, names=None) -> str:
    db = tmp_path / "market.db"
    con = sqlite3.connect(db)
    con.executescript(_SCHEMA)
    rows = []
    for code in codes:
        for i, d in enumerate(_DATES):
            close = 10.0 * (1.0 + (0.03 if code.endswith("1") else 0.01)) \
                if i == len(_DATES) - 1 else 10.0
            pre = 10.0
            rows.append((code, d, close, close + 0.01, close - 0.01, close,
                         pre, (close / pre - 1.0) * 100.0, 1.0, 1e6, 1e8,
                         1e6, 8e5, 12.0, 1.5))
    con.executemany(
        "INSERT INTO stock_daily_qfq VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.executemany(
        "INSERT INTO stocks VALUES (?,?,?,?,?)",
        [(c, (names or {}).get(c, f"股票{c}"), "银行", "1990-01-01", None)
         for c in codes])
    con.commit()
    con.close()
    return str(db)


def _spec(as_of=_AS_OF, *, exclude_st=False, top_n=2) -> dict:
    return {
        "screen_version": 1,
        "universe": "main",
        "as_of": as_of,
        "filters": {
            "min_amount": 0.0,
            "max_price": 1000.0,
            "exclude_st": exclude_st,
            "exclude_limit_up": False,
            "min_list_days": 0,
        },
        "score": {"terms": [
            {"factor": "ret", "params": {"days": 1},
             "weight": 1.0, "transform": "z"}],
            "winsor": [0.0, 1.0]},
        "top_n": top_n,
    }


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    """任何 CLI 测试都不得写进仓库的 ``logs/``。"""
    monkeypatch.setattr(
        screener, "_panel_dir", lambda: tmp_path / "research" / "panel")
    monkeypatch.setattr(
        screener, "_default_out_dir", lambda: tmp_path / "selection_default")


def _panel_file(tmp_path) -> Path:
    return tmp_path / "research" / "panel" / "selection.json"


def _write_spec(tmp_path, spec) -> str:
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return str(path)


def test_ok_returns_zero_and_writes_canonical_pointer_panel(tmp_path, capsys):
    db = _mk_db(tmp_path, ["600001", "600002"])
    out = tmp_path / "selection"
    rc = cli.main(["--date", _AS_OF, "--spec", _write_spec(tmp_path, _spec()),
                   "--db", db, "--out-dir", str(out)])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True and payload["as_of"] == _AS_OF

    assert (out / f"{_AS_OF}.json").exists()
    latest = json.loads((out / "latest.json").read_text(encoding="utf-8"))
    assert latest["as_of"] == _AS_OF and latest["path"] == f"{_AS_OF}.json"
    assert "rows" not in latest, "latest.json 是指针，不是 canonical 副本"
    assert not (out / f"{_AS_OF}.md").exists(), "YAGNI：不再写每日 markdown"
    assert _panel_file(tmp_path).exists()


def test_dry_run_writes_nothing(tmp_path, capsys):
    db = _mk_db(tmp_path, ["600001", "600002"])
    out = tmp_path / "selection"
    rc = cli.main(["--date", _AS_OF, "--spec", _write_spec(tmp_path, _spec()),
                   "--db", db, "--out-dir", str(out), "--dry-run"])
    assert rc == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["ok"] is True and summary["rows"] == 2
    assert not out.exists(), "dry-run 不得创建输出目录"
    assert not _panel_file(tmp_path).exists()


def test_empty_universe_returns_one_not_zero(tmp_path, capsys):
    db = _mk_db(tmp_path, ["600001", "600002"],
                names={"600001": "ST甲", "600002": "*ST乙"})
    out = tmp_path / "selection"
    rc = cli.main(["--date", _AS_OF,
                   "--spec", _write_spec(tmp_path, _spec(exclude_st=True)),
                   "--db", db, "--out-dir", str(out), "--dry-run"])
    assert rc == 1, "空宇宙必须 rc1，⛔ 不能当成功"
    summary = json.loads(capsys.readouterr().out)
    assert summary["ok"] is False
    assert summary["reason"] == "empty_universe"
    assert summary["rows"] == 0


def test_missing_db_is_rc_two(tmp_path, capsys):
    rc = cli.main(["--date", _AS_OF, "--spec", _write_spec(tmp_path, _spec()),
                   "--db", str(tmp_path / "nope.db"), "--dry-run"])
    assert rc == 2
    assert "ERROR" in capsys.readouterr().err


def test_invalid_spec_is_rc_two(tmp_path, capsys):
    db = _mk_db(tmp_path, ["600001", "600002"])
    bad = _spec(top_n=0)
    rc = cli.main(["--date", _AS_OF, "--spec", _write_spec(tmp_path, bad),
                   "--db", db, "--dry-run"])
    assert rc == 2


def test_invalid_top_override_is_rc_two(tmp_path, capsys):
    db = _mk_db(tmp_path, ["600001", "600002"])
    rc = cli.main(["--date", _AS_OF, "--spec", _write_spec(tmp_path, _spec()),
                   "--db", db, "--top", "0", "--dry-run"])
    assert rc == 2


def test_bad_json_spec_is_rc_two(tmp_path, capsys):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    rc = cli.main(["--date", _AS_OF, "--spec", str(path), "--dry-run"])
    assert rc == 2


def test_date_flag_overrides_spec_as_of(tmp_path, capsys):
    db = _mk_db(tmp_path, ["600001", "600002"])
    rc = cli.main(["--date", _AS_OF,
                   "--spec", _write_spec(tmp_path, _spec(as_of="2000-01-04")),
                   "--db", db, "--dry-run"])
    assert rc == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["as_of"] == _AS_OF, "--date 必须覆盖 spec.as_of"
