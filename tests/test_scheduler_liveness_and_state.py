"""Tests for backlog #80 (scheduler liveness) and #81 (state-file atomicity).

Self-proof discipline (`work-style-guard-must-fail-on-known-bad`): each test names
the PRE-FIX behaviour it would have caught, and the atomicity test fails outright
against the old `open(..., "w")` implementation (verified by the inline PRE-FIX
stand-in in test_pre_fix_write_would_truncate).
"""
from __future__ import annotations

import json
import threading
import time
from datetime import date, datetime, timedelta

import pytest

from src.agent import scheduler as S


@pytest.fixture()
def sched(tmp_path, monkeypatch):
    """A scheduler with its state file redirected into tmp (never touches D:)."""
    sf = tmp_path / "scheduler_state.json"
    monkeypatch.setattr(S, "_STATE_FILE", str(sf))
    s = S.TradingScheduler()
    monkeypatch.setattr(s, "_is_trading_day", lambda d: True)   # no network in tests
    return s


# ---------------------------------------------------------------------------
# #81: atomic write
# ---------------------------------------------------------------------------

def test_save_state_leaves_no_tmp_and_parses(sched, tmp_path):
    sched._last_run = {"pre_market": "2026-09-18"}
    sched._last_status = {"pre_market": {"date": "2026-09-18", "status": "ok",
                                         "ts": "09:25:00", "error": ""}}
    sched._save_state()
    data = json.loads((tmp_path / "scheduler_state.json").read_text(encoding="utf-8"))
    assert data["_last_run"] == {"pre_market": "2026-09-18"}
    assert data["_status"]["pre_market"]["status"] == "ok"
    leftovers = [p.name for p in tmp_path.iterdir() if ".tmp" in p.name]
    assert leftovers == [], leftovers


def test_pre_fix_write_would_truncate(tmp_path):
    """Layer 0: demonstrate the OLD non-atomic write really does truncate.

    Reconstructs the pre-fix implementation verbatim and shows that a failure
    partway through json.dump leaves the file EMPTY. If this ever stops being
    true the atomicity test below has no teeth.
    """
    target = tmp_path / "old.json"
    target.write_text('{"_last_run": {"pre_market": "2026-09-18"}}', encoding="utf-8")

    def boom(*a, **k):
        raise OSError("disk full mid-write")

    import json as _json
    real_dump = _json.dump
    _json.dump = boom
    try:
        with pytest.raises(OSError):
            with open(target, "w", encoding="utf-8") as f:  # PRE-FIX form
                _json.dump({}, f)
    finally:
        _json.dump = real_dump
    assert target.read_text(encoding="utf-8") == ""   # <- the truncation, proven


def test_save_state_failure_does_not_truncate_existing(sched, tmp_path, monkeypatch):
    """Same failure scenario, but against the NEW implementation: file survives."""
    sched._last_run = {"post_market": "2026-09-18"}
    sched._save_state()
    good = (tmp_path / "scheduler_state.json").read_text(encoding="utf-8")

    import json as _json

    def boom(*a, **k):
        raise OSError("disk full mid-write")

    monkeypatch.setattr(_json, "dump", boom)
    sched._last_run = {"post_market": "2026-09-19"}
    sched._save_state()          # must NOT raise, must NOT truncate

    after = (tmp_path / "scheduler_state.json").read_text(encoding="utf-8")
    assert after == good, "atomic write failed: target changed despite a mid-write error"
    assert json.loads(after)["_last_run"] == {"post_market": "2026-09-18"}


def test_truncated_state_is_flagged_corrupt_not_empty(sched, tmp_path):
    """#81 core defect: a truncated file used to read as 'nothing ran today'."""
    (tmp_path / "scheduler_state.json").write_text(
        '{"_last_run": {"pre_market": "2026-09-1', encoding="utf-8")
    s2 = S.TradingScheduler()
    assert s2._state_corrupt is True
    assert s2._last_run == {}
    # a copy is quarantined for forensics, and the original is left in place
    q = [p.name for p in tmp_path.iterdir() if ".corrupt-" in p.name]
    assert len(q) == 1, q


def test_missing_state_file_is_not_corrupt(sched, tmp_path):
    """First-ever run is a legitimate empty state, not corruption."""
    s2 = S.TradingScheduler()
    assert s2._state_corrupt is False
    assert s2._last_run == {}


# ---------------------------------------------------------------------------
# #7 (2026-09-25): checksum + 陈旧 tmp 回收
# ---------------------------------------------------------------------------

def test_checksum_mismatch_is_corrupt(sched, tmp_path):
    """⭐ #7 新增的那一道闸：**合法 JSON 但内容对不上** ⇒ 必须当损坏处理。

    ⚠ 这一格是 `json.load` **拦不住**的（它照样能解析）⇒ 只有 checksum 能抓。
    ⚠ 它同时是「幽灵补跑」的最后一道防线：位翻转/错 tmp 被 replace 上去，
    若被当成合法状态读进来，`_last_run` 就可能是**错的日期** ⇒ 要么重复跑、要么漏跑。
    """
    import src.utils.atomic_state as A
    sf = tmp_path / "scheduler_state.json"
    A.write_state(str(sf), {"_last_run": {"pre_market": "2026-09-18"}, "_status": {}})
    tampered = json.loads(sf.read_text(encoding="utf-8"))
    tampered["_last_run"]["pre_market"] = "1999-01-01"
    sf.write_text(json.dumps(tampered), encoding="utf-8")

    s2 = S.TradingScheduler()
    assert s2._state_corrupt is True, "内容篡改没被 checksum 抓到"
    assert s2._last_run == {}
    assert [p.name for p in tmp_path.iterdir() if ".corrupt-" in p.name], "损坏须留证备份"


def test_v1_file_without_checksum_still_loads(sched, tmp_path):
    """⚠ 反向夹逼：**旧的无 checksum 文件必须照常读**（否则升级即事故）。"""
    sf = tmp_path / "scheduler_state.json"
    sf.write_text(json.dumps({"_last_run": {"pre_market": "2026-09-18"}, "_status": {}}),
                  encoding="utf-8")
    s2 = S.TradingScheduler()
    assert s2._state_corrupt is False
    assert s2._last_run == {"pre_market": "2026-09-18"}


def test_stale_tmp_reclaimed_on_init(sched, tmp_path):
    """⭐ 「清 `.tmp<pid>` 仅超时且 pid 不存在」的**接线段**（不只看 helper 本身跑没跑）。"""
    import os as _os
    sf = tmp_path / "scheduler_state.json"
    dead = f"{sf}.tmp999999"                     # 实测 999999 不存在
    open(dead, "w", encoding="utf-8").write("{}")
    _os.utime(dead, (_os.path.getmtime(dead) - 7200,) * 2)
    live = f"{sf}.tmp{_os.getpid()}"
    open(live, "w", encoding="utf-8").write("{}")
    _os.utime(live, (_os.path.getmtime(live) - 7200,) * 2)

    S.TradingScheduler()                          # 构造即触发回收
    assert not _os.path.exists(dead), "陈旧且 pid 不存在的 tmp 没被回收"
    assert _os.path.exists(live), "还活着的 pid 的 tmp 被误删了"


def test_all_instances_share_the_state_lock(sched, tmp_path):
    """⚠ #7：两个实例必须**共用**同一把锁。

    ⚠ 本进程里 `TradingScheduler` 有两个构造点（`web_server.py:3036` 起的那把 +
    `orchestrator.scheduler` 惰性那把）⇒ 每实例一把锁 = **零互斥** ⇒ 交替 `replace`
    ⇒ 互相抹掉对方的 `_last_run`（就是"重复跑"的来源）。
    """
    a, b = S.TradingScheduler(), S.TradingScheduler()
    assert a._state_lock is b._state_lock, "两个实例各持一把锁 ⇒ 同进程内零互斥"


def test_corrupt_state_refuses_catchup(sched, monkeypatch, tmp_path):
    """#81 payoff: corrupt state must NOT ghost-re-run the whole day (incl. post_market)."""
    (tmp_path / "scheduler_state.json").write_text("{not json", encoding="utf-8")
    s = S.TradingScheduler()
    assert s._state_corrupt is True
    fired = []
    s.on_event = lambda name, desc: fired.append(name)
    # a weekday, well after the last scheduled event
    monkeypatch.setattr(S, "get_network_time",
                        lambda: datetime(2026, 9, 18, 23, 30))
    s._tick()
    assert fired == [], f"ghost catch-up fired: {fired}"
    assert s._last_run, "past events should still be marked done"
    # and the failure is VISIBLE to /api/health's failed_today reader
    failed = [k for k, v in s._last_status.items() if v.get("status") == "failed"]
    assert failed, "refusal must be observable, not silent"


def test_healthy_state_still_does_catchup(sched, monkeypatch, tmp_path):
    """No over-correction: a GOOD state file still runs the catch-up path."""
    (tmp_path / "scheduler_state.json").write_text(
        json.dumps({"_last_run": {}, "_status": {}}), encoding="utf-8")
    s = S.TradingScheduler()
    assert s._state_corrupt is False
    fired = []
    s.on_event = lambda name, desc: fired.append(name)
    monkeypatch.setattr(S, "get_network_time",
                        lambda: datetime(2026, 9, 18, 23, 30))
    s._tick()
    assert fired, "catch-up regressed: nothing fired with a healthy state file"


# ---------------------------------------------------------------------------
# #80: liveness probe
# ---------------------------------------------------------------------------

def test_loop_age_and_stuck(sched):
    assert sched.loop_age_seconds() is None
    assert sched.is_loop_stuck() is False, "unknown must not read as stuck"
    sched._last_loop_ts = time.monotonic()
    assert sched.is_loop_stuck() is False
    sched._last_loop_ts = time.monotonic() - S.SCHEDULER_HEARTBEAT_STALE_SEC - 1
    assert sched.is_loop_stuck() is True


def test_loop_stuck_is_independent_of_is_alive(sched):
    """The whole point of #80: a thread blocked in `requests` stays is_alive()==True."""
    sched._running = True
    sched._thread = threading.Thread(target=lambda: time.sleep(30), daemon=True)
    sched._thread.start()
    sched._last_loop_ts = time.monotonic() - S.SCHEDULER_HEARTBEAT_STALE_SEC - 1
    assert sched._thread.is_alive() is True      # the blind spot
    assert sched.is_loop_stuck() is True         # the new signal


def test_missing_events_reports_never_fired(sched):
    """#80: 'should have run but did not' -- the case failed_today/stuck_today miss."""
    sched._last_run = {}
    now = datetime(2026, 9, 18, 23, 30)          # Fri, after every event
    missing = sched.missing_events(now=now)
    assert "post_market" in missing and "pre_market" in missing
    # once marked, it stops being missing
    sched._last_run = {e: "2026-09-18" for e, _t, _d in S.SCHEDULE}
    assert sched.missing_events(now=now) == []


def test_missing_events_respects_grace_and_weekend(sched):
    sched._last_run = {}
    # 09:26, one minute after pre_market fires: inside the grace window
    assert "pre_market" not in sched.missing_events(now=datetime(2026, 9, 18, 9, 26))
    # Saturday: nothing is expected at all
    assert sched.missing_events(now=datetime(2026, 9, 19, 23, 30)) == []


def test_missing_events_skips_trading_day_events_on_holiday(sched, monkeypatch):
    sched._last_run = {}
    monkeypatch.setattr(sched, "_is_trading_day", lambda d: False)
    missing = sched.missing_events(now=datetime(2026, 9, 18, 23, 30))
    assert "post_market" not in missing
    assert "evening" in missing          # evening is NOT trading-day-only


def test_get_status_survives_concurrent_marks(sched):
    """#81 连带: iterating _last_status without the lock raised RuntimeError."""
    stop = threading.Event()
    errors = []

    def hammer():
        while not stop.is_set():
            try:
                sched._mark("post_market", "2026-09-18", "ok")
            except Exception as e:            # pragma: no cover
                errors.append(e)
            time.sleep(0.001)   # keep the test cheap; the race is in the iteration,
                                # not in how many thousands of writes we cram in

    t = threading.Thread(target=hammer, daemon=True)
    t.start()
    try:
        for _ in range(80):
            st = sched.get_status()
            assert "stuck_today" in st
    except RuntimeError as e:
        pytest.fail(f"get_status raced with _mark: {e}")
    finally:
        stop.set()
        t.join(timeout=5)
    assert not errors


def test_get_status_exposes_liveness_fields(sched):
    st = sched.get_status()
    for k in ("loop_age_sec", "loop_stuck", "missing_today", "state_corrupt",
              "heartbeat_stale_sec"):
        assert k in st, k
