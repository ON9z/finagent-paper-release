from __future__ import annotations

import pytest

from src.agent.decision_ledger import append_event, connect, init_schema
from scripts.agent_shadow_gate import check_shadow_days


class FakeCal:
    def is_trading_day(self, d):
        return d.weekday() < 5


DAYS = ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27"]


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    yield c
    c.close()


def _decision(c, day):
    append_event(c, "DecisionProposed",
                 {"account": "agent_paper", "symbol": "000001"},
                 decision_id=f"d-{day}", ts=f"{day}T09:30:00+08:00")


def test_five_clean_days_ready(conn):
    for d in DAYS:
        _decision(conn, d)
    out = check_shadow_days(conn, min_days=5, end_date="2026-11-27",
                            calendar=FakeCal())
    assert out["ready"] is True
    assert len(out["days"]) == 5


def test_missing_day_not_ready(conn):
    for d in DAYS[:-1]:
        _decision(conn, d)
    out = check_shadow_days(conn, min_days=5, end_date="2026-11-27",
                            calendar=FakeCal())
    assert out["ready"] is False
    assert any(not x["clean"] for x in out["days"])


def test_fill_blocks_ready(conn):
    for d in DAYS:
        _decision(conn, d)
    append_event(conn, "OrderFilled",
                 {"account": "agent_paper", "symbol": "000001"},
                 decision_id="d-x", ts="2026-11-25T09:31:00+08:00")
    out = check_shadow_days(conn, min_days=5, end_date="2026-11-27",
                            calendar=FakeCal())
    assert out["ready"] is False


def test_halt_blocks_ready(conn):
    for d in DAYS:
        _decision(conn, d)
    append_event(conn, "HaltTriggered", {"reason": "stale"},
                 ts="2026-11-26T10:00:00+08:00")
    out = check_shadow_days(conn, min_days=5, end_date="2026-11-27",
                            calendar=FakeCal())
    assert out["ready"] is False
