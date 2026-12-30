"""Message bus: append-only messages, lease claiming, retry/dead-letter, recovery.

Status lives in the ``agent_message_state`` projection; the message content in
``agent_messages`` is append-only. Claiming is a short ``BEGIN IMMEDIATE``
transaction; no LLM/tool work happens inside it.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from src.agent import message_bus as mb


def _c(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    mb.init_schema(c)
    return c


def _msg(mid="m1", to="challenger"):
    now = datetime.now(timezone.utc)
    return {
        "message_id": mid, "trade_date": "2026-12-01", "from_agent": "pm",
        "to_agent": to, "kind": "proposal", "correlation_id": "d1",
        "deadline_ts": (now + timedelta(minutes=10)).isoformat(timespec="seconds"),
        "schema_version": 1, "as_of": now.isoformat(timespec="seconds"),
        "source_event_ids": ["e1"], "payload": {"x": 1},
    }


def _iso(dt):
    return dt.isoformat(timespec="seconds")


def _state(c, mid="m1"):
    return c.execute(
        "SELECT status, claimed_by, lease_expired_at, attempts, last_error"
        " FROM agent_message_state WHERE message_id=?", (mid,),
    ).fetchone()


def test_claim_is_exclusive_and_lease_reclaims(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    a = mb.claim_next(c, "w1", lease_seconds=1)
    assert a and a["message_id"] == "m1"
    assert a["to_agent"] == "challenger"
    assert mb.claim_next(c, "w2") is None
    later = _iso(datetime.now(timezone.utc) + timedelta(seconds=2))
    assert mb.requeue_expired(c, now=later) == 1
    assert mb.claim_next(c, "w2", now=later)["message_id"] == "m1"


def test_duplicate_message_id_is_rejected(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    try:
        mb.append_message(c, _msg())
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("duplicate message_id must raise")


def test_restart_requeues_expired_claim(tmp_path):
    p = tmp_path / "c.db"
    c1 = sqlite3.connect(p)
    c1.row_factory = sqlite3.Row
    mb.init_schema(c1)
    mb.append_message(c1, _msg())
    assert mb.claim_next(c1, "w1", lease_seconds=1)["message_id"] == "m1"
    c1.close()  # crash: lease is never released, no mark_done/mark_failed

    later = _iso(datetime.now(timezone.utc) + timedelta(seconds=2))
    c2 = sqlite3.connect(p)
    c2.row_factory = sqlite3.Row
    mb.init_schema(c2)  # idempotent on an existing DB
    assert mb.requeue_expired(c2, now=later) == 1
    again = mb.claim_next(c2, "w2", now=later)
    assert again and again["message_id"] == "m1"
    st = _state(c2)
    assert st["attempts"] == 2
    assert st["claimed_by"] == "w2"
    c2.close()


def test_first_failure_returns_to_pending_and_is_reclaimable(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    assert mb.claim_next(c, "w1")["message_id"] == "m1"
    mb.mark_failed(c, "m1", "boom", worker_id="w1")
    st = _state(c)
    assert st["status"] == "pending"
    assert st["attempts"] == 1
    assert st["last_error"] == "boom"
    assert st["claimed_by"] == ""
    assert st["lease_expired_at"] is None
    again = mb.claim_next(c, "w2")
    assert again and again["message_id"] == "m1"
    assert _state(c)["attempts"] == 2
    assert _state(c)["claimed_by"] == "w2"


def test_second_failure_dead_letters_and_is_not_reclaimable(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    assert mb.claim_next(c, "w1")["message_id"] == "m1"
    mb.mark_failed(c, "m1", "first", worker_id="w1")
    assert mb.claim_next(c, "w2")["message_id"] == "m1"
    mb.mark_failed(c, "m1", "second", worker_id="w2")
    st = _state(c)
    assert st["status"] == "failed"
    assert st["attempts"] == 2
    assert st["last_error"] == "second"
    assert st["lease_expired_at"] is None

    far = _iso(datetime.now(timezone.utc) + timedelta(hours=1))
    assert mb.requeue_expired(c, now=far) == 0
    assert mb.claim_next(c, "w3", now=far) is None


def test_expired_claim_with_exhausted_attempts_dead_letters(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    now = datetime.now(timezone.utc)
    assert mb.claim_next(c, "w1", now=_iso(now), lease_seconds=1)["message_id"] == "m1"
    later = _iso(now + timedelta(seconds=2))
    assert mb.requeue_expired(c, now=later) == 1  # attempts=1 -> pending
    assert mb.claim_next(c, "w2", now=later, lease_seconds=1)["message_id"] == "m1"
    later2 = _iso(now + timedelta(seconds=4))
    assert mb.requeue_expired(c, now=later2) == 1  # attempts=2 -> dead-letter
    assert _state(c)["status"] == "failed"
    assert _state(c)["attempts"] == 2
    assert mb.claim_next(c, "w3", now=later2) is None


def test_repeated_expired_claims_dead_letter_without_requeue_expired(tmp_path):
    """The live loop only calls claim_next; the guard must still bite."""
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    t0 = datetime(2026, 12, 1, 6, 0, 0, tzinfo=timezone.utc)
    at = lambda s: _iso(t0 + timedelta(seconds=s))
    assert mb.claim_next(c, "w1", now=at(0), lease_seconds=1)["message_id"] == "m1"  # attempts=1
    assert mb.claim_next(c, "w2", now=at(2), lease_seconds=1)["message_id"] == "m1"  # attempts=2
    assert _state(c)["attempts"] == 2
    assert mb.claim_next(c, "w3", now=at(4)) is None  # expired + exhausted -> dead-letter
    st = _state(c)
    assert st["status"] == "failed"
    assert st["claimed_by"] == "w2"  # last owner kept for diagnostics
    assert st["lease_expired_at"] is None
    assert mb.claim_next(c, "w4", now=at(6)) is None


def test_live_exhausted_claim_is_not_dead_lettered(tmp_path):
    """A live lease belongs to its worker; exhaustion alone must not kill it."""
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    t0 = datetime(2026, 12, 1, 6, 0, 0, tzinfo=timezone.utc)
    at = lambda s: _iso(t0 + timedelta(seconds=s))
    assert mb.claim_next(c, "w1", now=at(0), lease_seconds=120)["message_id"] == "m1"
    assert mb.claim_next(c, "w2", now=at(121), lease_seconds=120)["message_id"] == "m1"
    assert _state(c)["attempts"] == 2
    assert mb.claim_next(c, "w3", now=at(122)) is None
    st = _state(c)
    assert st["status"] == "claimed"
    assert st["claimed_by"] == "w2"


def test_pending_row_with_exhausted_attempts_is_dead_lettered_not_stuck(tmp_path):
    """A pending row over the current cap must not become permanently unclaimable."""
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    assert mb.claim_next(c, "w1")["message_id"] == "m1"  # attempts=1
    mb.mark_failed(c, "m1", "x", max_attempts=5, worker_id="w1")  # 1 < 5 -> pending
    assert _state(c)["status"] == "pending"
    assert mb.claim_next(c, "w2", max_attempts=1) is None
    assert _state(c)["status"] == "failed"


def test_mark_done_is_terminal_and_failed_cannot_rewrite_it(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    assert mb.claim_next(c, "w1")["message_id"] == "m1"
    mb.mark_done(c, "m1", worker_id="w1")
    assert mb.claim_next(c, "w2") is None
    mb.mark_failed(c, "m1", "late failure after done", worker_id="w1")
    st = _state(c)
    assert st["status"] == "done"
    assert st["last_error"] == ""


def test_mark_done_clears_last_error(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    assert mb.claim_next(c, "w1")["message_id"] == "m1"
    mb.mark_failed(c, "m1", "transient", worker_id="w1")
    assert _state(c)["last_error"] == "transient"
    assert mb.claim_next(c, "w2")["message_id"] == "m1"
    mb.mark_done(c, "m1", worker_id="w2")
    st = _state(c)
    assert st["status"] == "done"
    assert st["last_error"] == ""
    assert st["claimed_by"] == "w2"


def test_stale_worker_cannot_mark_a_stolen_claim(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    t0 = datetime(2026, 12, 1, 6, 0, 0, tzinfo=timezone.utc)
    assert mb.claim_next(c, "w1", now=_iso(t0), lease_seconds=1)["message_id"] == "m1"
    later = _iso(t0 + timedelta(seconds=2))
    assert mb.claim_next(c, "w2", now=later)["message_id"] == "m1"  # w2 stole it

    mb.mark_done(c, "m1", worker_id="w1")
    assert _state(c)["status"] == "claimed"
    mb.mark_failed(c, "m1", "stale", worker_id="w1")
    st = _state(c)
    assert st["status"] == "claimed"
    assert st["claimed_by"] == "w2"
    assert st["last_error"] == ""

    mb.mark_done(c, "m1", worker_id="w2")
    assert _state(c)["status"] == "done"


def test_message_content_is_append_only(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    with pytest.raises(sqlite3.DatabaseError):
        c.execute("UPDATE agent_messages SET kind='request' WHERE message_id='m1'")
    c.rollback()
    with pytest.raises(sqlite3.DatabaseError):
        c.execute("DELETE FROM agent_messages WHERE message_id='m1'")
    c.rollback()
    row = c.execute("SELECT kind FROM agent_messages WHERE message_id='m1'").fetchone()
    assert row["kind"] == "proposal"


def test_spec_fields_round_trip(tmp_path):
    c = _c(tmp_path)
    m = _msg()
    m.update({
        "parent_message_id": "m0", "ttl": 90,
        "assumptions": ["a1", "a2"], "confidence": 0.62,
        "as_of": "2026-12-01T14:45:00+08:00",
        "deadline_ts": "2026-12-01T14:55:00+08:00",
        "source_event_ids": [],
    })
    mb.append_message(c, m)
    row = c.execute("SELECT * FROM agent_messages WHERE message_id='m1'").fetchone()
    assert row["parent_message_id"] == "m0"
    assert row["ttl"] == 90
    assert json.loads(row["assumptions_json"]) == ["a1", "a2"]
    assert row["confidence"] == 0.62
    assert json.loads(row["source_event_ids"]) == []
    assert row["as_of"] == "2026-12-01T06:45:00+00:00"
    assert row["deadline_ts"] == "2026-12-01T06:55:00+00:00"


def test_optional_spec_fields_default_when_absent(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    row = c.execute("SELECT * FROM agent_messages WHERE message_id='m1'").fetchone()
    assert row["parent_message_id"] == ""
    assert row["ttl"] is None
    assert row["assumptions_json"] == "[]"
    assert row["confidence"] is None


def test_missing_source_event_ids_is_rejected(tmp_path):
    c = _c(tmp_path)
    m = _msg()
    del m["source_event_ids"]
    with pytest.raises(KeyError):
        mb.append_message(c, m)
    assert c.execute("SELECT COUNT(*) FROM agent_messages").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM agent_message_state").fetchone()[0] == 0


def test_live_local_offset_lease_is_not_stolen_by_utc_now(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    local = timezone(timedelta(hours=8))
    claim_now = datetime(2026, 12, 1, 15, 0, 0, tzinfo=local)  # 07:00Z
    assert mb.claim_next(c, "w1", now=_iso(claim_now), lease_seconds=120)["message_id"] == "m1"
    assert _state(c)["lease_expired_at"] == "2026-12-01T07:02:00+00:00"
    before_expiry = datetime(2026, 12, 1, 7, 1, 0, tzinfo=timezone.utc)  # 15:01+08:00
    assert mb.claim_next(c, "w2", now=_iso(before_expiry)) is None
    st = _state(c)
    assert st["status"] == "claimed"
    assert st["claimed_by"] == "w1"


def test_expired_local_offset_lease_is_requeued_by_utc_now(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    local = timezone(timedelta(hours=8))
    claim_now = datetime(2026, 12, 1, 15, 0, 0, tzinfo=local)  # 07:00Z
    assert mb.claim_next(c, "w1", now=_iso(claim_now), lease_seconds=60)["message_id"] == "m1"
    after_expiry = datetime(2026, 12, 1, 7, 2, 0, tzinfo=timezone.utc)  # 15:02+08:00
    assert mb.requeue_expired(c, now=_iso(after_expiry)) == 1
    assert mb.claim_next(c, "w2", now=_iso(after_expiry))["message_id"] == "m1"
    assert _state(c)["claimed_by"] == "w2"


def test_invalid_lease_seconds_rejected(tmp_path):
    c = _c(tmp_path)
    for bad in (0, -1):
        with pytest.raises(ValueError):
            mb.claim_next(c, "w1", lease_seconds=bad)


def test_init_schema_sets_pragmas(tmp_path):
    c = _c(tmp_path)
    assert c.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    assert c.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    assert c.execute("PRAGMA synchronous").fetchone()[0] == 2  # FULL
