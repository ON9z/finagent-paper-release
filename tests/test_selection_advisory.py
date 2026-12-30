"""``llm_proposal.load_selection_for`` — the advisory reader must degrade, not raise.

The sidecar's ``--selection-advisory`` is only useful if a missing / stale /
corrupt screener output is a *visible fallback* rather than an exception or a
silent empty candidate list. These tests pin every fallback reason.
"""
from __future__ import annotations

import json
from datetime import date, timedelta

from src.agent import llm_proposal


class FakeCalendar:
    def __init__(self, lag: int):
        self.lag = lag

    def trading_days_between(self, start, end):
        return [start + timedelta(days=i + 1) for i in range(self.lag)]


def _write(root, day: str, payload: dict):
    d = root / "selection"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{day}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _payload(ok=True, rows=None):
    return {"ok": ok, "as_of": "2026-12-04", "rows": rows if rows is not None else [
        {"symbol": "000001", "close": 12.0, "change_pct": -0.4, "score": 1.25,
         "terms": [{"factor": "ret", "value": 0.1, "z": 1.2,
                    "contribution": 0.8}]},
    ]}


def test_fresh_rows_are_mapped(tmp_path):
    _write(tmp_path, "2026-12-04", _payload())
    (tmp_path / "selection" / "latest.json").write_text(
        json.dumps({"symbol": "999999"}), encoding="utf-8")

    rows, reason = llm_proposal.load_selection_for(
        "2026-12-05", root=str(tmp_path), calendar=FakeCalendar(1))

    assert reason is None
    assert rows == [{"symbol": "000001", "close": 12.0, "change_pct": -0.4,
                     "score": 1.25, "reasons": ["ret +0.8000"]}]


def test_missing_directory_is_a_reason(tmp_path):
    rows, reason = llm_proposal.load_selection_for(
        "2026-12-05", root=str(tmp_path), calendar=FakeCalendar(0))
    assert rows is None
    assert reason == "selection_missing"


def test_stale_file_is_rejected(tmp_path):
    _write(tmp_path, "2026-11-01", _payload())

    rows, reason = llm_proposal.load_selection_for(
        "2026-12-05", root=str(tmp_path), calendar=FakeCalendar(5))

    assert rows is None
    assert reason == "selection_stale"


def test_screener_not_ok_is_a_reason(tmp_path):
    _write(tmp_path, "2026-12-04", _payload(ok=False))

    rows, reason = llm_proposal.load_selection_for(
        "2026-12-05", root=str(tmp_path), calendar=FakeCalendar(1))

    assert rows is None
    assert reason == "selection_not_ok"


def test_invalid_json_is_a_reason(tmp_path):
    d = tmp_path / "selection"
    d.mkdir(parents=True)
    (d / "2026-12-04.json").write_text("{not json", encoding="utf-8")

    rows, reason = llm_proposal.load_selection_for(
        "2026-12-05", root=str(tmp_path), calendar=FakeCalendar(1))

    assert rows is None
    assert reason == "selection_invalid"


def test_empty_rows_is_a_reason(tmp_path):
    _write(tmp_path, "2026-12-04", _payload(rows=[]))

    rows, reason = llm_proposal.load_selection_for(
        "2026-12-05", root=str(tmp_path), calendar=FakeCalendar(1))

    assert rows is None
    assert reason == "selection_empty"


def test_calendar_unavailable_is_a_fallback_not_a_pass(tmp_path):
    _write(tmp_path, "2026-12-04", _payload())

    class Broken:
        def trading_days_between(self, *_a):
            raise RuntimeError("no calendar")

    rows, reason = llm_proposal.load_selection_for(
        "2026-12-05", root=str(tmp_path), calendar=Broken())

    assert rows is None
    assert reason == "selection_calendar_unavailable"
