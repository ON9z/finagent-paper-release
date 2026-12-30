"""Cost governor: pre-call reservation, post-call settlement, hard-cap state.

The three tests at the top are the ones from the task brief (assertions kept
verbatim). The rest pin the boundaries the brief's three do not reach:
   * 80% / 100% thresholds from both sides (normal below, hard_stop at cap),
   * a refused reservation leaves no partial budget behind,
   * an unsettled reservation is *pending* budget (counted at its estimate),
   * usage is per (day, agent), not global,
   * the check-and-insert really happens under a write lock (a concurrent
     uncommitted reservation must be seen), and
   * settle() on a missing id is not a silent no-op.
"""
from __future__ import annotations

import sqlite3
import threading

import pytest

from src.agent import cost_governor as cg

DAY = "2026-12-01"


def _c(tmp_path, name="c.db"):
    c = sqlite3.connect(tmp_path / name)
    c.row_factory = sqlite3.Row
    cg.init_schema(c)
    return c


# ── brief's three tests ─────────────────────────────────────────────────────

def test_reservation_blocks_over_cap(tmp_path):
    # Brief's token values, with an explicit 100k cap: 60k + 50k = 110k > 100k.
    # (Under the production 1M cap these two calls both fit, so the brief's
    # version of this test passed only by accident of its implementation --
    # see task-5-report.md §"Brief defect".)
    c = _c(tmp_path)
    assert cg.reserve(c, DAY, "pm", 60_000, 10_000,
                      cap_in=100_000, cap_out=100_000) is not None
    assert cg.reserve(c, DAY, "pm", 50_000, 10_000,
                      cap_in=100_000, cap_out=100_000) is None


def test_reservation_blocks_over_default_cap(tmp_path):
    c = _c(tmp_path)
    assert cg.reserve(c, DAY, "pm", 600_000, 100_000) is not None
    assert cg.reserve(c, DAY, "pm", 500_000, 100_000) is None


def test_settle_updates_usage(tmp_path):
    c = _c(tmp_path)
    rid = cg.reserve(c, DAY, "pm", 10_000, 1_000)
    cg.settle(c, rid, 8_000, 900)
    u = cg.usage(c, DAY)
    assert u["pm"] == (8_000, 900)


def test_state_thresholds(tmp_path):
    c = _c(tmp_path)
    cg.reserve(c, DAY, "pm", 850_000, 100_000)
    cg.settle(c, 1, 850_000, 100_000)
    assert cg.state(c, DAY) == "degraded"


# ── defaults / empty state ──────────────────────────────────────────────────

def test_default_caps_match_spec():
    assert cg.DEFAULT_CAP_IN == 1_000_000
    assert cg.DEFAULT_CAP_OUT == 200_000


def test_empty_day_is_normal_and_usage_empty(tmp_path):
    c = _c(tmp_path)
    assert cg.usage(c, DAY) == {}
    assert cg.state(c, DAY) == "normal"


# ── thresholds, both sides ─────────────────────────────────────────────────

@pytest.mark.parametrize("tokens, expected", [
    (799_999, "normal"),
    (800_000, "degraded"),
    (999_999, "degraded"),
    (1_000_000, "hard_stop"),
])
def test_input_cap_thresholds(tmp_path, tokens, expected):
    c = _c(tmp_path)
    rid = cg.reserve(c, DAY, "pm", tokens, 0)
    assert rid is not None
    cg.settle(c, rid, tokens, 0)
    assert cg.state(c, DAY) == expected


@pytest.mark.parametrize("tokens, expected", [
    (159_999, "normal"),
    (160_000, "degraded"),
    (200_000, "hard_stop"),
])
def test_output_cap_thresholds(tmp_path, tokens, expected):
    c = _c(tmp_path)
    rid = cg.reserve(c, DAY, "pm", 0, tokens)
    assert rid is not None
    cg.settle(c, rid, 0, tokens)
    assert cg.state(c, DAY) == expected


@pytest.mark.parametrize("tokens, expected", [
    (500, "normal"),
    (800, "degraded"),
    (1_000, "hard_stop"),
])
def test_state_uses_custom_caps(tmp_path, tokens, expected):
    c = _c(tmp_path)
    rid = cg.reserve(c, DAY, "pm", tokens, 0, cap_in=1_000, cap_out=1_000)
    assert rid is not None
    cg.settle(c, rid, tokens, 0)
    assert cg.state(c, DAY, cap_in=1_000, cap_out=1_000) == expected


# ── reservation boundaries ─────────────────────────────────────────────────

def test_reservation_exactly_at_cap_is_allowed(tmp_path):
    c = _c(tmp_path)
    assert cg.reserve(c, DAY, "pm", 1_000_000, 200_000) is not None
    assert cg.reserve(c, DAY, "pm", 1, 0) is None


def test_refused_reservation_leaves_no_partial_budget(tmp_path):
    c = _c(tmp_path)
    assert cg.reserve(c, DAY, "pm", 60_000, 0, cap_in=100_000) is not None
    assert cg.reserve(c, DAY, "pm", 50_000, 0, cap_in=100_000) is None
    # the refused 50k must not have been recorded: 40k still fits exactly.
    assert cg.reserve(c, DAY, "pm", 40_000, 0, cap_in=100_000) is not None
    assert cg.reserve(c, DAY, "pm", 1, 0, cap_in=100_000) is None


def test_unsettled_reservation_counts_at_estimate(tmp_path):
    c = _c(tmp_path)
    cg.reserve(c, DAY, "pm", 850_000, 0)
    assert cg.usage(c, DAY)["pm"] == (850_000, 0)
    assert cg.state(c, DAY) == "degraded"


def test_usage_is_per_day_and_per_agent(tmp_path):
    c = _c(tmp_path)
    cg.reserve(c, DAY, "pm", 10_000, 1_000)
    cg.reserve(c, DAY, "challenger", 5_000, 500)
    cg.reserve(c, "2026-12-02", "pm", 7_000, 700)
    assert cg.usage(c, DAY) == {"pm": (10_000, 1_000), "challenger": (5_000, 500)}
    assert cg.usage(c, "2026-12-02") == {"pm": (7_000, 700)}
    assert cg.state(c, "2026-12-02") == "normal"


def test_negative_amounts_are_rejected(tmp_path):
    c = _c(tmp_path)
    with pytest.raises(ValueError):
        cg.reserve(c, DAY, "pm", -1, 0)
    rid = cg.reserve(c, DAY, "pm", 1_000, 0)
    with pytest.raises(ValueError):
        cg.settle(c, rid, 1_000, -1)


# ── settlement ─────────────────────────────────────────────────────────────

def test_settle_unknown_reservation_raises(tmp_path):
    c = _c(tmp_path)
    with pytest.raises(ValueError):
        cg.settle(c, 999, 1, 1)


def test_settle_twice_keeps_last_actuals(tmp_path):
    c = _c(tmp_path)
    rid = cg.reserve(c, DAY, "pm", 10_000, 1_000)
    cg.settle(c, rid, 8_000, 900)
    cg.settle(c, rid, 7_000, 800)
    assert cg.usage(c, DAY)["pm"] == (7_000, 800)


# ── atomicity: the read must happen under the write lock ───────────────────

def test_reserve_sees_another_connection_uncommitted_reservation(tmp_path):
    db = tmp_path / "race.db"
    setup = _c(tmp_path, "race.db")
    setup.close()

    holder = sqlite3.connect(db, timeout=5.0)
    holder.row_factory = sqlite3.Row
    holder.execute("BEGIN IMMEDIATE")
    holder.execute(
        "INSERT INTO agent_budget_reservations(day,agent_id,est_in,est_out,created_at)"
        " VALUES(?,?,?,?,?)", (DAY, "other", 60_000, 0, "x"))

    result: dict[str, object] = {}
    done = threading.Event()

    def _try_reserve():
        conn = sqlite3.connect(db, timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            result["id"] = cg.reserve(conn, DAY, "pm", 60_000, 0, cap_in=100_000)
        finally:
            conn.close()
            done.set()

    worker = threading.Thread(target=_try_reserve)
    worker.start()
    try:
        # The worker must be blocked behind the holder's write lock, not
        # reading a stale total and inserting after it finishes.
        assert not done.wait(0.3), "reserve did not wait for the write lock"
    finally:
        holder.commit()
        holder.close()
        worker.join(5)

    assert done.is_set(), "reserve never returned after the lock was released"
    # 60k (committed by the holder) + 60k > 100k cap => the atomic
    # implementation refuses. A check-then-insert without the lock would
    # have read 0 and returned an id, putting the day at 120k/100k.
    assert result["id"] is None


# ── day report: tokens field ───────────────────────────────────────────────

def _report_db(tmp_path, with_llm_calls=True):
    from src.agent.decision_ledger import connect, init_schema
    c = connect(tmp_path / "events.db")
    init_schema(c)
    c.execute("CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL)")
    c.execute("CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,"
              " symbol TEXT, direction TEXT, quantity REAL, price REAL, executed_at TEXT)")
    c.execute("CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,"
              " symbol TEXT, total_qty REAL)")
    c.execute("INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000.0)")
    if with_llm_calls:
        c.execute("CREATE TABLE llm_calls(id INTEGER PRIMARY KEY AUTOINCREMENT,"
                  " ts TEXT, usage_json TEXT)")
    c.commit()
    return c


def test_day_report_tokens_summed_for_the_day(tmp_path):
    from scripts.agent_day_report import build_report
    c = _report_db(tmp_path)
    c.executemany("INSERT INTO llm_calls(ts, usage_json) VALUES(?,?)", [
        ("2026-11-29 09:31:00", '{"prompt_tokens": 100, "completion_tokens": 20}'),
        ("2026-11-29 10:00:00", '{"prompt_tokens": 250, "completion_tokens": 100}'),
        ("2026-11-29 11:00:00", None),
        ("2026-11-30 09:00:00", '{"prompt_tokens": 999, "completion_tokens": 999}'),
    ])
    c.commit()
    r = build_report(c, "2026-11-29")
    assert r["tokens"] == {"input": 350, "output": 120}


def test_day_report_tokens_zero_when_llm_calls_absent(tmp_path):
    from scripts.agent_day_report import build_report
    c = _report_db(tmp_path, with_llm_calls=False)
    r = build_report(c, "2026-11-29")
    assert r["tokens"] == {"input": 0, "output": 0}
