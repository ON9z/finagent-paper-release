"""Completeness tests for ``MinuteBarCollector.collect_batches``.

Every test injects a fake quote client and a temp ``minute_bars.db`` /
``market_data.db``; nothing here opens a production DB or the network.

The cases map to the four defects the task exists for:
* an empty/broken batch used to be skipped silently -> retried once and, if it
  still fails, *counted*;
* a hung request used to stall the whole round -> bounded per request;
* a sorted universe means ``6xxxxx`` (including 600000) sits at the tail, so a
  round cut short always missed the same tail -> deterministic rotation;
* "some data arrived" was indistinguishable from "the universe was covered" ->
  one ``minute_coverage_daily`` row per round.
"""
from __future__ import annotations

import sqlite3
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

from src.ml.minute_collector import (BATCH_SIZE, MinuteBarCollector,
                                     plan_batch_order)

NOW = datetime(2026, 12, 1, 10, 0, 0)
EMPTY = pd.DataFrame()


def _quotes(codes, price: float = 10.0):
    return pd.DataFrame({
        "code": list(codes),
        "price": [price] * len(codes),
        "volume": [100.0] * len(codes),
        "amount": [1000.0] * len(codes),
        "change_pct": [0.5] * len(codes),
    })


class FakeClient:
    """Records every request and answers with ``handler(codes, call_no)``."""

    def __init__(self, handler):
        self.handler = handler
        self.calls: list[list[str]] = []

    def get_stock_quotes(self, codes):
        self.calls.append(list(codes))
        return self.handler(list(codes), len(self.calls))


def _codes(n: int) -> list[str]:
    return [f"{i:06d}" for i in range(1, n + 1)]


@pytest.fixture()
def collector(tmp_path):
    return MinuteBarCollector(str(tmp_path / "minute_bars.db"),
                              market_db_path=str(tmp_path / "market.db"))


def _coverage_rows(collector):
    conn = sqlite3.connect(collector.db_path)
    try:
        return conn.execute(
            "SELECT date, run_ts, expected_codes, returned_codes, batches_ok, "
            "batches_failed, last_cursor FROM minute_coverage_daily "
            "ORDER BY run_ts").fetchall()
    finally:
        conn.close()


# ---------------------------------------------------------------- batching ---

def test_requests_are_batched_at_no_more_than_fifty_codes(collector):
    fake = FakeClient(lambda codes, _n: _quotes(codes))
    stats = collector.collect_batches(_codes(51), client=fake, now=NOW)

    assert [len(call) for call in fake.calls] == [50, 1]
    assert BATCH_SIZE == 50
    assert stats["batches_ok"] == 2
    assert stats["attempted_batches"] == 2
    assert stats["returned_codes"] == 51


# ------------------------------------------------------------------ retries ---

def test_empty_batch_is_retried_once_then_counted_ok(collector):
    seen: dict[tuple, int] = {}

    def handler(codes, _call_no):
        key = tuple(codes)
        seen[key] = seen.get(key, 0) + 1
        return EMPTY if seen[key] == 1 else _quotes(codes)

    fake = FakeClient(handler)
    stats = collector.collect_batches(_codes(100), client=fake, now=NOW)

    assert stats["batches_ok"] == 2
    assert stats["batches_failed"] == 0
    assert stats["retried"] == 2
    assert stats["returned_codes"] == 100
    assert len(fake.calls) == 4  # 2 batches x (fail + retry)


def test_batch_that_stays_empty_is_counted_failed_not_raised(collector):
    fake = FakeClient(lambda _codes, _n: EMPTY)
    stats = collector.collect_batches(_codes(100), client=fake, now=NOW)

    assert stats["batches_ok"] == 0
    assert stats["batches_failed"] == 2
    assert stats["returned_codes"] == 0
    assert len(fake.calls) == 4  # one retry per batch


def test_a_raising_client_is_retried_and_counted_failed(collector):
    def handler(_codes, _n):
        raise ConnectionError("sina down")

    fake = FakeClient(handler)
    stats = collector.collect_batches(_codes(100), client=fake, now=NOW)

    assert stats["batches_failed"] == 2
    assert stats["retried"] == 2
    assert len(fake.calls) == 4


def test_a_partial_batch_counts_only_the_codes_that_came_back(collector):
    def handler(codes, _n):
        return _quotes(codes[:25]) if codes and codes[0] == "000001" \
            else _quotes(codes)

    fake = FakeClient(handler)
    stats = collector.collect_batches(_codes(100), client=fake, now=NOW)

    assert stats["batches_ok"] == 2
    assert stats["batches_failed"] == 0
    assert stats["returned_codes"] == 75


# ------------------------------------------------------------------ timeout ---

def test_a_stalled_request_times_out_and_does_not_hang_the_round(collector):
    def handler(_codes, _n):
        time.sleep(0.5)
        return _quotes([])

    fake = FakeClient(handler)
    started = time.monotonic()
    stats = collector.collect_batches(
        _codes(100), client=fake, now=NOW, timeout=0.02, retries=1)
    elapsed = time.monotonic() - started

    assert elapsed < 2.0, elapsed
    assert stats["batches_failed"] == 2
    assert stats["timed_out"] == 4  # 2 batches x (timeout + retry)
    assert stats["returned_codes"] == 0


def test_timeout_zero_disables_the_wrapper():
    from src.ml.minute_collector import call_with_timeout

    assert call_with_timeout(lambda x: x + 1, 0, 41) == 42
    assert call_with_timeout(lambda x: x + 1, None, 41) == 42


# ----------------------------------------------------------------- rotation ---

def test_plan_batch_order_rotates_deterministically():
    assert plan_batch_order(3, minute_of_day=0) == [0, 1, 2]
    assert plan_batch_order(3, minute_of_day=540) == [0, 1, 2]  # 540 % 3 == 0
    assert plan_batch_order(3, minute_of_day=541) == [1, 2, 0]
    assert plan_batch_order(3, minute_of_day=542) == [2, 0, 1]
    # A persisted cursor wins over the clock, and wraps.
    assert plan_batch_order(3, start_batch=2) == [2, 0, 1]
    assert plan_batch_order(3, start_batch=4) == [1, 2, 0]
    # The bound is applied after rotation, so it truncates the *rotated* tail.
    assert plan_batch_order(3, minute_of_day=542, max_batches=1) == [2]
    assert plan_batch_order(0) == []


def test_rotation_requests_the_tail_batch_within_n_rounds(collector):
    codes = _codes(120)  # 3 batches: [0:50], [50:100], [100:120]
    tail = set(codes[100:])
    requested_per_round = []
    for minute in (540, 541, 542):  # 09:00, 09:01, 09:02 -> offsets 0, 1, 2
        fake = FakeClient(lambda batch, _n: _quotes(batch))
        collector.collect_batches(
            codes, client=fake, now=NOW.replace(hour=9, minute=minute % 60),
            max_batches=1)
        assert len(fake.calls) == 1
        requested_per_round.append(set(fake.calls[0]))

    # Three one-batch rounds cover all three batches, including the tail.
    assert requested_per_round[0] == set(codes[:50])
    assert requested_per_round[1] == set(codes[50:100])
    assert requested_per_round[2] == tail
    assert tail <= set().union(*requested_per_round)


def test_deadline_stops_before_starting_another_batch(collector):
    # First read starts the round clock, then one read per batch check.
    ticks = iter([0, 0, 100, 200])

    def clock():
        return next(ticks)

    fake = FakeClient(lambda batch, _n: _quotes(batch))
    stats = collector.collect_batches(
        _codes(150), client=fake, now=NOW, deadline=150, clock=clock)

    assert stats["attempted_batches"] == 2  # 0 and 100 < 150; 200 stops it
    assert stats["last_cursor"] == 2
    assert stats["deadline_hit"] is True
    assert len(fake.calls) == 2


def test_a_round_is_bounded_by_its_own_deadline(collector):
    """Even with no caller deadline, a round cannot outlive 240s by default."""
    from src.ml.minute_collector import DEFAULT_ROUND_DEADLINE_SECONDS

    assert DEFAULT_ROUND_DEADLINE_SECONDS == 240.0
    # The fake client consumes 60s of clock per request.
    ticks = iter([0, 0, 60, 120, 180, 240, 300])

    def clock():
        return next(ticks)

    fake = FakeClient(lambda batch, _n: _quotes(batch))
    stats = collector.collect_batches(
        _codes(150), client=fake, now=NOW, clock=clock)  # 3 batches

    # Round clock starts at 0; checks at 0, 60, 120 fit under 240; the
    # 4th read would start batch 3 but 240 is not < 240 -> stop.
    assert stats["attempted_batches"] == 3
    assert stats["batches_ok"] == 3
    # A single short round that finished its order did not hit the ceiling.
    assert stats["deadline_hit"] is False


def test_round_deadline_marks_deadline_hit_and_stops_early(collector):
    ticks = iter([0, 0, 100, 250, 400])

    def clock():
        return next(ticks)

    fake = FakeClient(lambda batch, _n: _quotes(batch))
    stats = collector.collect_batches(
        _codes(300), client=fake, now=NOW, clock=clock,  # 6 batches
        round_deadline_seconds=240)

    assert stats["attempted_batches"] == 2  # checks at 0 and 100 pass, 250 stops
    assert stats["deadline_hit"] is True
    assert stats["last_cursor"] == 2
    assert len(fake.calls) == 2


def test_cursor_from_a_cut_short_round_resumes_the_next_batch(collector):
    fake = FakeClient(lambda batch, _n: _quotes(batch))
    first = collector.collect_batches(
        _codes(150), client=fake, now=NOW, start_batch=0, max_batches=1)
    assert first["last_cursor"] == 1
    assert collector.get_last_cursor(NOW.strftime("%Y-%m-%d")) == 1

    # 10:02 -> minute_of_day 602; 602 % 3 == 2, which is NOT the persisted
    # cursor (1). Ignoring the cursor would request batch 2 first and fail.
    later = NOW.replace(minute=2)
    assert (later.hour * 60 + later.minute) % 3 != 1
    fake2 = FakeClient(lambda batch, _n: _quotes(batch))
    second = collector.collect_batches(
        _codes(150), client=fake2, now=later,
        start_batch=collector.get_last_cursor(NOW.strftime("%Y-%m-%d")),
        max_batches=1)
    assert second["last_cursor"] == 2
    assert fake2.calls[0] == _codes(150)[50:100]


# ----------------------------------------------------------------- coverage ---

def test_coverage_row_equals_the_returned_round(collector):
    fake = FakeClient(lambda batch, _n: _quotes(batch))
    stats = collector.collect_batches(_codes(100), client=fake, now=NOW)

    rows = _coverage_rows(collector)
    assert len(rows) == 1
    assert rows[0] == (stats["date"], stats["run_ts"],
                       stats["expected_codes"], stats["returned_codes"],
                       stats["batches_ok"], stats["batches_failed"],
                       stats["last_cursor"])
    assert rows[0][2] == 100
    assert rows[0][3] == 100
    assert rows[0][4] == 2


def test_a_failed_round_still_writes_a_coverage_row(collector):
    fake = FakeClient(lambda _batch, _n: EMPTY)
    stats = collector.collect_batches(_codes(60), client=fake, now=NOW)

    rows = _coverage_rows(collector)
    assert rows[0][3] == 0                       # returned_codes
    assert rows[0][4] == 0 and rows[0][5] == 2   # ok / failed
    assert stats["batches_failed"] == 2


def test_each_round_writes_its_own_row(collector):
    fake = FakeClient(lambda batch, _n: _quotes(batch))
    collector.collect_batches(_codes(100), client=fake, now=NOW)
    collector.collect_batches(_codes(100), client=fake,
                              now=NOW.replace(minute=5))
    assert len(_coverage_rows(collector)) == 2


def test_bars_use_the_head_timestamp_format_and_parse_strictly(collector):
    """`web_server::_minute_heartbeat_stale` parses "%Y-%m-%d %H:%M" exactly.

    A "…:00" key would make that strict reader raise, and its `except` branch
    reads as "not stalled" -- a silently blinded 12-minute alarm.
    """
    fake = FakeClient(lambda batch, _n: _quotes(batch))
    stats = collector.collect_batches(_codes(100), client=fake, now=NOW)

    assert stats["stored_bars"] == 100
    conn = sqlite3.connect(collector.db_path)
    try:
        stamps = [r[0] for r in conn.execute(
            "SELECT DISTINCT timestamp FROM minute_bars").fetchall()]
    finally:
        conn.close()
    assert stamps == ["2026-12-01 10:00"]
    parsed = datetime.strptime(stamps[0], "%Y-%m-%d %H:%M")
    assert parsed == NOW.replace(second=0, microsecond=0)


def test_collect_snapshot_keeps_the_head_timestamp_format(tmp_path):
    collector = MinuteBarCollector(str(tmp_path / "bars.db"),
                                   market_db_path=str(tmp_path / "market.db"))
    collector.collect_snapshot(_quotes(["600000"]))

    conn = sqlite3.connect(collector.db_path)
    try:
        stamp = conn.execute("SELECT timestamp FROM minute_bars").fetchone()[0]
    finally:
        conn.close()
    assert len(stamp) == 16  # "YYYY-MM-DD HH:MM", no seconds
    datetime.strptime(stamp, "%Y-%m-%d %H:%M")


# ---------------------------------------------------------------- universe ---

def _market_db_with(path: Path, rows):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE stocks (code TEXT, delist_date TEXT)")
    conn.executemany("INSERT INTO stocks VALUES (?,?)", rows)
    conn.commit()
    conn.close()


def test_universe_excludes_delisted_and_non_a_share_boards(tmp_path):
    market = tmp_path / "market.db"
    _market_db_with(market, [
        ("600000", None), ("000001", None),
        ("830001", None),      # Beijing exchange
        ("900001", None),      # B share (SH)
        ("200001", None),      # B share (SZ)
        ("400001", None),      # 4xxxxx
        ("600001", "2020-01-01"),
    ])
    collector = MinuteBarCollector(str(tmp_path / "bars.db"),
                                   market_db_path=str(market))
    assert collector.load_universe_codes() == ["000001", "600000"]


def test_collect_batches_reads_the_universe_when_codes_is_none(tmp_path):
    market = tmp_path / "market.db"
    _market_db_with(market, [("600000", None), ("000001", None)])
    collector = MinuteBarCollector(str(tmp_path / "bars.db"),
                                   market_db_path=str(market))
    fake = FakeClient(lambda batch, _n: _quotes(batch))
    stats = collector.collect_batches(client=fake, now=NOW)

    assert stats["expected_codes"] == 2
    assert fake.calls == [["000001", "600000"]]


def test_unreadable_universe_returns_none_without_writing(tmp_path):
    collector = MinuteBarCollector(str(tmp_path / "bars.db"),
                                   market_db_path=str(tmp_path / "missing.db"))
    assert collector.collect_batches(now=NOW) is None
    assert _coverage_rows(collector) == []


# ------------------------------------------------------- legacy entry point ---

def test_collect_full_universe_returns_frame_with_coverage_attrs(collector):
    fake = FakeClient(lambda batch, _n: _quotes(batch))
    frame = collector.collect_full_universe(codes=_codes(100), client=fake, now=NOW)

    assert frame is not None and len(frame) == 100
    assert frame.attrs["collection"]["returned_codes"] == 100
    assert frame.attrs["collection"]["expected_codes"] == 100
    assert len(_coverage_rows(collector)) == 1


def test_collect_full_universe_returns_none_when_every_batch_fails(collector):
    fake = FakeClient(lambda _batch, _n: EMPTY)
    assert collector.collect_full_universe(codes=_codes(100), client=fake,
                                           now=NOW) is None
    # The failure is still recorded: None alone would hide it.
    assert _coverage_rows(collector)[0][3] == 0
