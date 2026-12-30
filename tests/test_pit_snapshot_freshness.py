from __future__ import annotations

import pytest

from src.agent.decision_ledger import connect
from src.agent.pit_snapshot import (
    SnapshotNotFound, get_snapshot, init_schema, is_fresh, register_snapshot,
)


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    yield c
    c.close()


def test_register_and_get(conn):
    sid = register_snapshot(
        conn, "sina", "2026-11-29T09:30:00+08:00", "2026-11-29T09:30:05+08:00",
        "quotes:2026-11-29", content_hash="abc",
    )
    s = get_snapshot(conn, sid)
    assert s["source"] == "sina"
    assert s["content_hash"] == "abc"


def test_unknown_snapshot_raises(conn):
    with pytest.raises(SnapshotNotFound):
        get_snapshot(conn, "nope")


def test_freshness_boundary(conn):
    sid = register_snapshot(
        conn, "sina", "2026-11-29T09:30:00+08:00", "2026-11-29T09:30:00+08:00",
        "quotes:1",
    )
    s = get_snapshot(conn, sid)
    assert is_fresh(s, 60, now="2026-11-29T09:31:00+08:00") is True
    assert is_fresh(s, 60, now="2026-11-29T09:31:01+08:00") is False


def test_naive_time_is_rejected(conn):
    with pytest.raises(ValueError):
        register_snapshot(conn, "sina", "2026-11-29T09:30:00", "2026-11-29T09:30:00", "x")
