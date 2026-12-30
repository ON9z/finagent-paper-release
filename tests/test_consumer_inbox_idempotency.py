"""Stable idempotency keys: consumer_inbox (message_id) + effect_keys (effect_id).

Retries reuse the same business key; only ``attempts`` change. These tests hold
the key -> claim/reserve equivalence across duplicate delivery and restarts.
"""
import sqlite3

import pytest

from src.agent import consumer_inbox as inbox
from src.agent import effect_keys
from src.agent import decision_ledger


def _c(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    inbox.init_schema(c); effect_keys.init_schema(c)
    return c


def test_same_message_id_is_claimed_once(tmp_path):
    c = _c(tmp_path)
    assert inbox.claim(c, "m1", "worker-a") is True
    assert inbox.claim(c, "m1", "worker-b") is False


def test_same_effect_id_is_reserved_once(tmp_path):
    c = _c(tmp_path)
    assert effect_keys.reserve_effect(c, "eff-1", "order", "d1") is True
    assert effect_keys.reserve_effect(c, "eff-1", "order", "d1") is False


def test_retry_after_restart_does_not_duplicate(tmp_path):
    path = tmp_path / "c.db"
    c1 = sqlite3.connect(path); c1.row_factory = sqlite3.Row
    inbox.init_schema(c1)
    assert inbox.claim(c1, "m1", "w") is True
    c1.close()
    c2 = sqlite3.connect(path); c2.row_factory = sqlite3.Row
    inbox.init_schema(c2)
    assert inbox.claim(c2, "m1", "w") is False


def test_mark_done_and_failed_update_status(tmp_path):
    c = _c(tmp_path)
    assert inbox.claim(c, "m-done", "w") is True
    assert inbox.claim(c, "m-fail", "w") is True
    inbox.mark_done(c, "m-done")
    inbox.mark_failed(c, "m-fail", "boom")
    rows = {r["message_id"]: r for r in c.execute("SELECT * FROM consumer_inbox")}
    assert rows["m-done"]["status"] == "done"
    assert rows["m-fail"]["status"] == "failed"
    assert rows["m-fail"]["error"] == "boom"
    # A finished message is still claimed: redelivery must be rejected.
    assert inbox.claim(c, "m-done", "w") is False


def test_done_row_is_terminal(tmp_path):
    # Terminal-dedupe contract: a finished message is never re-claimable.
    c = _c(tmp_path)
    assert inbox.claim(c, "m1", "w") is True
    inbox.mark_done(c, "m1")
    assert inbox.claim(c, "m1", "w") is False


def test_failed_row_is_terminal(tmp_path):
    # Pins the chosen contract: failed is terminal too; no reclaim here.
    c = _c(tmp_path)
    assert inbox.claim(c, "m1", "w") is True
    inbox.mark_failed(c, "m1", "boom")
    assert inbox.claim(c, "m1", "w") is False


def _status(c, message_id):
    return c.execute(
        "SELECT status FROM consumer_inbox WHERE message_id=?", (message_id,),
    ).fetchone()["status"]


def test_done_cannot_flip_to_failed(tmp_path):
    # done is terminal: a late failure report must not rewrite it.
    c = _c(tmp_path)
    assert inbox.claim(c, "m1", "w") is True
    inbox.mark_done(c, "m1")
    inbox.mark_failed(c, "m1", "late-boom")
    assert _status(c, "m1") == "done"


def test_failed_cannot_flip_to_done(tmp_path):
    # failed is terminal: a late success report must not rewrite it.
    c = _c(tmp_path)
    assert inbox.claim(c, "m1", "w") is True
    inbox.mark_failed(c, "m1", "boom")
    inbox.mark_done(c, "m1")
    assert _status(c, "m1") == "failed"


def test_empty_keys_are_rejected(tmp_path):
    # An empty key would collapse every message/effect into one row; reject it
    # the same way decision_ledger.reserve_order_key does.
    c = _c(tmp_path)
    with pytest.raises(ValueError):
        inbox.claim(c, "", "w")
    with pytest.raises(ValueError):
        effect_keys.reserve_effect(c, "", "order", "d1")


def test_decision_ledger_schema_creates_both_tables(tmp_path):
    c = sqlite3.connect(tmp_path / "ledger.db")
    c.row_factory = sqlite3.Row
    decision_ledger.init_schema(c)
    decision_ledger.init_schema(c)  # CREATE TABLE IF NOT EXISTS: idempotent
    names = {r["name"] for r in c.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"consumer_inbox", "effect_keys"} <= names
