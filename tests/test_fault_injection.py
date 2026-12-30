"""Fault injection: the minimum set that must degrade safely, not silently.

Covers terminal duplicate delivery across a restart, malformed LLM output,
the two-attempt retry/dead-letter ruling, duplicate ``message_id``, lease
reclaim after a crash, cyclic messages stopping after one pass, and a
read-only DB refusing an append.
"""
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from src.agent import consumer_inbox as inbox, message_bus as mb, worker_pool
from src.agent.turn_contract import validate_output


def test_claim_after_restart_is_idempotent(tmp_path):
    p = tmp_path / "c.db"
    c1 = sqlite3.connect(p); c1.row_factory = sqlite3.Row
    inbox.init_schema(c1)
    assert inbox.claim(c1, "m1", "w") is True
    c1.close()
    c2 = sqlite3.connect(p); c2.row_factory = sqlite3.Row
    inbox.init_schema(c2)
    assert inbox.claim(c2, "m1", "w") is False


def test_malformed_llm_output_is_rejected():
    with pytest.raises(ValidationError):
        validate_output({"bad": 1})


def test_worker_marks_failed_on_timeout(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    mb.init_schema(c)
    mb.append_message(c, {
        "message_id": "m1", "trade_date": "2026-12-01", "from_agent": "pm",
        "to_agent": "challenger", "kind": "proposal", "correlation_id": "d1",
        "deadline_ts": "2026-12-01T14:55:00+08:00",
        "as_of": "2026-12-01T14:45:00+08:00", "source_event_ids": ["e1"],
        "payload": {},
    })
    def boom(msg):
        raise TimeoutError("tool timeout")
    out1 = worker_pool.run_once(c, {"challenger": boom})
    assert out1["status"] == "pending"
    row1 = c.execute("SELECT status FROM agent_message_state WHERE message_id='m1'").fetchone()
    assert row1["status"] == "pending"
    out2 = worker_pool.run_once(c, {"challenger": boom})
    assert out2["status"] == "failed"
    row2 = c.execute("SELECT status FROM agent_message_state WHERE message_id='m1'").fetchone()
    assert row2["status"] == "failed"


def test_duplicate_message_id_is_rejected(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    mb.init_schema(c)
    msg = {
        "message_id": "m1", "trade_date": "2026-12-01", "from_agent": "pm",
        "to_agent": "challenger", "kind": "proposal", "correlation_id": "d1",
        "deadline_ts": "2026-12-01T14:55:00+08:00",
        "as_of": "2026-12-01T14:45:00+08:00", "source_event_ids": ["e1"],
        "payload": {},
    }
    mb.append_message(c, msg)
    with pytest.raises(sqlite3.IntegrityError):
        mb.append_message(c, msg)


def _msg(mid: str, to: str):
    return {
        "message_id": mid, "trade_date": "2026-12-01", "from_agent": "pm",
        "to_agent": to, "kind": "proposal", "correlation_id": "d1",
        "deadline_ts": "2026-12-01T14:55:00+08:00",
        "as_of": "2026-12-01T14:45:00+08:00", "source_event_ids": ["e1"],
        "payload": {},
    }


def test_lease_reclaim_after_expiry(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    mb.init_schema(c)
    mb.append_message(c, _msg("m1", "challenger"))
    now = datetime.now(timezone.utc)
    assert mb.claim_next(c, "w1", now=now.isoformat(timespec="seconds"), lease_seconds=1)
    later = (now + timedelta(seconds=2)).isoformat(timespec="seconds")
    assert mb.requeue_expired(c, now=later) == 1
    assert mb.claim_next(c, "w2", now=later)["message_id"] == "m1"


def test_cyclic_messages_stop_after_one_pass(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    mb.init_schema(c)
    mb.append_message(c, _msg("m1", "pm"))
    mb.append_message(c, _msg("m2", "challenger"))
    handlers = {"pm": lambda m: None, "challenger": lambda m: None}
    assert worker_pool.run_once(c, handlers)["status"] == "done"
    assert worker_pool.run_once(c, handlers)["status"] == "done"
    assert worker_pool.run_once(c, handlers) is None


def test_read_only_db_rejects_append(tmp_path):
    p = tmp_path / "c.db"
    c = sqlite3.connect(p); mb.init_schema(c); c.close()
    ro = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    with pytest.raises(sqlite3.OperationalError):
        mb.append_message(ro, _msg("m-ro", "pm"))
