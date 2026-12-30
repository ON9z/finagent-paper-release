from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.agent.agent_lessons import (
    NarrativeOnlyLesson, activate, active_lessons, apply_lessons,
    emit_lesson, init_schema, retire,
)
from src.agent.decision_ledger import connect, init_schema as init_ledger


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_ledger(c)
    init_schema(c)
    yield c
    c.close()


def _emit(conn, **over):
    base = dict(
        decision_id="d1", symbol="000001", feature="chase_pct",
        applies_to="entry_confidence", magnitude=0.1, confidence=0.8,
        evidence={"decision_id": "d1", "outcome": "win"}, ttl_days=90,
    )
    base.update(over)
    return emit_lesson(conn, **base)


def test_narrative_only_lesson_is_rejected(conn):
    with pytest.raises(NarrativeOnlyLesson):
        _emit(conn, symbol="")
    with pytest.raises(NarrativeOnlyLesson):
        _emit(conn, feature="")


def test_emit_activate_and_apply(conn):
    lid = _emit(conn)
    assert active_lessons(conn) == []
    activate(conn, lid)
    lessons = active_lessons(conn)
    assert len(lessons) == 1
    new_conf, applied = apply_lessons(
        conn, base_confidence=0.5, symbol="000001", feature="chase_pct",
        applies_to="entry_confidence",
    )
    assert new_conf == pytest.approx(0.6)
    assert applied == [lid]


def test_expired_lesson_not_applied(conn):
    lid = _emit(conn, ttl_days=1)
    activate(conn, lid)
    old = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat(timespec="seconds")
    conn.execute("UPDATE agent_lessons SET created_at=? WHERE lesson_id=?", (old, lid))
    conn.commit()
    assert active_lessons(conn) == []


def test_retired_lesson_not_applied(conn):
    lid = _emit(conn)
    activate(conn, lid)
    retire(conn, lid, "counter_evidence")
    assert active_lessons(conn) == []


def test_apply_is_capped(conn):
    a = _emit(conn, magnitude=0.2)
    b = _emit(conn, magnitude=0.2)
    activate(conn, a)
    activate(conn, b)
    new_conf, applied = apply_lessons(
        conn, base_confidence=0.5, symbol="000001", feature="chase_pct",
        applies_to="entry_confidence", max_delta=0.2,
    )
    assert new_conf == pytest.approx(0.7)
    assert len(applied) == 2


def test_feature_mismatch_not_applied(conn):
    lid = _emit(conn, feature="other_feature")
    activate(conn, lid)
    new_conf, applied = apply_lessons(
        conn, base_confidence=0.5, symbol="000001", feature="chase_pct",
        applies_to="entry_confidence",
    )
    assert new_conf == pytest.approx(0.5)
    assert applied == []


def test_low_confidence_lesson_cannot_activate(conn):
    lid = _emit(conn, confidence=0.5)
    with pytest.raises(ValueError):
        activate(conn, lid)
