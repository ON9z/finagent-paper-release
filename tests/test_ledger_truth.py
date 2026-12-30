from __future__ import annotations

from scripts.ledger_truth import build_report, classify_item, proposed_state


DATA = {
    "sections": [{
        "title": "S",
        "items": [
            {"id": "A", "desc": "a", "status": "✅ done", "done": True,
             "status_from": "header", "uid": "S#A"},
            {"id": "B", "desc": "b", "status": "⏳ open", "done": False,
             "status_from": "header", "uid": "S#B"},
            {"id": "C", "desc": "c", "status": "开", "done": False,
             "status_from": "fallback", "uid": "S#C"},
            {"id": "D", "desc": "d", "status": "", "done": False,
             "status_from": "header", "uid": "S#D"},
        ],
    }],
    "total": 4, "done": 1, "open": 1, "unknown_no_status_cell": 1,
}


def test_classify_four_states():
    items = DATA["sections"][0]["items"]
    assert classify_item(items[0]) == "closed"
    assert classify_item(items[1]) == "open"
    assert classify_item(items[2]) == "third_state"
    assert classify_item(items[3]) == "unknown"


def test_build_report_counts_and_coverage():
    r = build_report(DATA)
    assert r["counts"] == {
        "closed": 1, "open": 1, "third_state": 1, "unknown": 1,
        "not_todo": 0, "total": 4,
    }
    assert r["coverage_ok"] is True


def test_proposed_state_machine():
    items = DATA["sections"][0]["items"]
    assert proposed_state(items[0]) == "closed"
    assert proposed_state(items[1]) == "open"
    assert proposed_state(items[2]) == "investigating"
    assert proposed_state(items[3]) == "investigating"
