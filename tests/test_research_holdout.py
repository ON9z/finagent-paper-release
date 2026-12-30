# -*- coding: utf-8 -*-
"""`src.research.holdout` 的行为判据（R1）。

每条断言咬一个**具体失效方向**：

- ``end <= lock`` 无租约 ⇒ 放行；``end > lock`` 无租约 ⇒ HoldoutDenied；
- 首租约成功；同协议第二次 issue ⇒ LeaseDenied("outstanding")；
  consumed 后再次 issue ⇒ LeaseDenied("already_consumed")；
- 伪造 lease_id / spec_hash 不匹配 / protocol 不匹配 ⇒ HoldoutDenied；
- **只 issue 未 consume ⇒ 拒**；consume 后同 run_id ⇒ 放行；换 run_id ⇒ 拒；
- in_progress 下 issue ⇒ 拒；人工 expire 后可再 issue；consumed 不可过期；
- 被拒事件也写进 ``research_holdout_access``（不是只记成功）。
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import pytest

from src.research import protocol as protocol_mod
from src.research.holdout import (
    HoldoutDenied,
    LeaseDenied,
    consume,
    expire,
    finish,
    init_schema,
    issue_lease,
    require_allowed,
)

_DATES = [f"2024-01-{d:02d}" for d in range(2, 12)]  # 10 个交易日 ⇒ lock=_DATES[8]


def _mk_market_db(path):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE stock_daily_qfq (code TEXT, date TEXT, close REAL)")
    con.executemany("INSERT INTO stock_daily_qfq VALUES (?,?,?)",
                    [("000001", d, 10.0) for d in _DATES])
    con.commit()
    con.close()
    return path


def _draft(**over):
    d = {
        "hypothesis": "训练段 rank IC 为正的因子在样本外仍为正",
        "mechanism": ("盈利质量改善的公司在信息扩散前定价不足，"
                      "因此质量因子的截面排序对次日收益有稳定的正向预测力。"),
        "mechanism_signature": {
            "metric": "rank_ic_next_day", "op": ">=",
            "threshold": 0.0, "where": "train",
        },
        "universe": "all",
        "benchmark": "equal_weight_all",
        "label_horizon": 5,
        "folds": {"train_days": 250, "test_days": 60,
                  "step_days": 60, "min_test_folds": 3},
        "iteration_budget": 12,
        "stop_when": "族内 12 次试验用尽或连续 3 次 WEAK_PASS 以下即停止",
        "cost_model": {"commission": 0.00025, "stamp_sell": 0.0005,
                       "slippage": 0.002, "source": "simulation.backtester defaults"},
        "implemented_by": {"kind": "code", "hash": "ab" * 32},
    }
    d.update(over)
    return d


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(tmp_path / "research"))
    market = _mk_market_db(tmp_path / "market.db")
    proto = protocol_mod.register(_draft(), db_path=market)
    conn = sqlite3.connect(tmp_path / "research.db")
    # schema 由调用方/issue_lease 建；require_allowed 自身⛔不建表（见其 docstring）
    init_schema(conn)
    yield conn, proto, tmp_path
    conn.close()


@pytest.fixture
def other_proto(env):
    _, _, tmp_path = env
    return protocol_mod.register(_draft(), db_path=tmp_path / "market.db")


def _lock(proto):
    return date.fromisoformat(proto["holdout_lock_date"])


# ── 边界 ───────────────────────────────────────────────────────────────────
def test_train_side_allowed_without_lease(env):
    conn, proto, _ = env
    require_allowed(conn, _lock(proto) - timedelta(days=1), protocol_id=proto["protocol_id"])
    require_allowed(conn, _lock(proto), protocol_id=proto["protocol_id"])  # 含端点


def test_sealed_side_without_lease_denied(env):
    conn, proto, _ = env
    with pytest.raises(HoldoutDenied):
        require_allowed(conn, _lock(proto) + timedelta(days=1),
                        protocol_id=proto["protocol_id"])
    n = conn.execute(
        "SELECT COUNT(*) FROM research_holdout_access WHERE event='denied'").fetchone()[0]
    assert n == 1


def test_sealed_access_without_schema_is_holdout_denied(env):
    """schema 未建时封存侧抛 HoldoutDenied(schema_missing)，⛔ 不是 OperationalError。"""
    conn, proto, tmp_path = env
    virgin = sqlite3.connect(tmp_path / "virgin.db")
    try:
        # 训练段不需要 schema/表
        require_allowed(virgin, _lock(proto), protocol_id=proto["protocol_id"])
        with pytest.raises(HoldoutDenied) as ei:
            require_allowed(virgin, _lock(proto) + timedelta(days=1),
                            protocol_id=proto["protocol_id"])
        assert ei.value.reason == "schema_missing"
        # ⛔ 判定路径不建表（DDL 只在 init_schema / issue_lease）
        n = virgin.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        assert n == 0
    finally:
        virgin.close()


def test_unknown_protocol_is_fail_closed(env):
    conn, _, _ = env
    with pytest.raises(HoldoutDenied):
        require_allowed(conn, date(2099, 1, 1), protocol_id="000000000000")


# ── 签发 / 唯一性 ───────────────────────────────────────────────────────────
def test_first_lease_ok_then_outstanding_then_consumed(env):
    conn, proto, _ = env
    pid, h = proto["protocol_id"], proto["implemented_by"]["hash"]
    lid = issue_lease(conn, pid, h, run_id="run-1")
    with pytest.raises(LeaseDenied) as ei:
        issue_lease(conn, pid, h, run_id="run-2")
    assert ei.value.reason == "outstanding"

    consume(conn, lid, run_id="run-1")
    finish(conn, lid, run_id="run-1", result_hash="result-abc")
    with pytest.raises(LeaseDenied) as ei2:
        issue_lease(conn, pid, h, run_id="run-3")
    assert ei2.value.reason == "already_consumed"


def test_issue_requires_registered_protocol(env):
    conn, _, _ = env
    with pytest.raises(LeaseDenied) as ei:
        issue_lease(conn, "ffffffffffff", "ab" * 32, run_id="run-1")
    assert ei.value.reason == "unknown_protocol"


# ── 开封是必要条件 ─────────────────────────────────────────────────────────
def test_issued_lease_cannot_read_sealed(env):
    conn, proto, _ = env
    pid, h = proto["protocol_id"], proto["implemented_by"]["hash"]
    lid = issue_lease(conn, pid, h, run_id="run-1")
    with pytest.raises(HoldoutDenied) as ei:
        require_allowed(conn, _lock(proto) + timedelta(days=1),
                        protocol_id=pid, lease_id=lid, run_id="run-1")
    assert ei.value.reason == "lease_status"


def test_consumed_lease_allows_only_same_run_id(env):
    conn, proto, _ = env
    pid, h = proto["protocol_id"], proto["implemented_by"]["hash"]
    lid = issue_lease(conn, pid, h, run_id="run-1")
    consume(conn, lid, run_id="run-1")
    end = _lock(proto) + timedelta(days=1)

    require_allowed(conn, end, protocol_id=pid, lease_id=lid, run_id="run-1")
    with pytest.raises(HoldoutDenied) as ei:
        require_allowed(conn, end, protocol_id=pid, lease_id=lid, run_id="run-2")
    assert ei.value.reason == "run_mismatch"


def test_finished_lease_cannot_read_sealed(env):
    """consumed 是终态：封存段一次性，finish 之后同一租约不能再看。"""
    conn, proto, _ = env
    pid, h = proto["protocol_id"], proto["implemented_by"]["hash"]
    lid = issue_lease(conn, pid, h, run_id="run-1")
    consume(conn, lid, run_id="run-1")
    finish(conn, lid, run_id="run-1", result_hash="done")
    with pytest.raises(HoldoutDenied) as ei:
        require_allowed(conn, _lock(proto) + timedelta(days=1),
                        protocol_id=pid, lease_id=lid, run_id="run-1")
    assert ei.value.reason == "lease_status"


def test_expire_issued_allows_new_issue_but_not_access(env):
    """被签发后从未开封的租约可由人工 expire；旧租约仍不能读封存段。"""
    conn, proto, _ = env
    pid, h = proto["protocol_id"], proto["implemented_by"]["hash"]
    lid = issue_lease(conn, pid, h, run_id="run-1")
    with pytest.raises(HoldoutDenied):  # 未 consume，先确认它读不了
        require_allowed(conn, _lock(proto) + timedelta(days=1),
                        protocol_id=pid, lease_id=lid, run_id="run-1")

    expire(conn, lid, by="human:test")  # issued 也可过期
    lid2 = issue_lease(conn, pid, h, run_id="run-2")
    assert lid2 != lid
    with pytest.raises(HoldoutDenied) as ei:  # 过期租约不是租约
        require_allowed(conn, _lock(proto) + timedelta(days=1),
                        protocol_id=pid, lease_id=lid, run_id="run-1")
    assert ei.value.reason == "lease_status"


def test_forged_lease_is_denied(env):
    conn, proto, _ = env
    with pytest.raises(HoldoutDenied) as ei:
        require_allowed(conn, _lock(proto) + timedelta(days=1),
                        protocol_id=proto["protocol_id"],
                        lease_id="lease-deadbeef", run_id="run-1")
    assert ei.value.reason == "unknown_lease"


def test_spec_hash_mismatch_is_denied(env):
    conn, proto, _ = env
    pid = proto["protocol_id"]
    lid = issue_lease(conn, pid, "0" * 64, run_id="run-1")  # 与 implemented_by.hash 不同
    consume(conn, lid, run_id="run-1")
    with pytest.raises(HoldoutDenied) as ei:
        require_allowed(conn, _lock(proto) + timedelta(days=1),
                        protocol_id=pid, lease_id=lid, run_id="run-1")
    assert ei.value.reason == "spec_hash_mismatch"


def test_protocol_mismatch_is_denied(env, other_proto):
    conn, proto, _ = env
    pid = proto["protocol_id"]
    lid = issue_lease(conn, pid, proto["implemented_by"]["hash"], run_id="run-1")
    consume(conn, lid, run_id="run-1")
    with pytest.raises(HoldoutDenied) as ei:
        require_allowed(conn, _lock(proto) + timedelta(days=1),
                        protocol_id=other_proto["protocol_id"],
                        lease_id=lid, run_id="run-1")
    assert ei.value.reason == "protocol_mismatch"


# ── 状态机 ─────────────────────────────────────────────────────────────────
def test_in_progress_blocks_new_lease_until_human_expire(env):
    conn, proto, _ = env
    pid, h = proto["protocol_id"], proto["implemented_by"]["hash"]
    lid = issue_lease(conn, pid, h, run_id="run-1")
    consume(conn, lid, run_id="run-1")
    with pytest.raises(LeaseDenied) as ei:
        issue_lease(conn, pid, h, run_id="run-2")
    assert ei.value.reason == "outstanding"

    expire(conn, lid, by="human:test")
    lid2 = issue_lease(conn, pid, h, run_id="run-3")
    assert lid2 != lid


def test_consumed_is_terminal_and_cannot_expire(env):
    conn, proto, _ = env
    pid, h = proto["protocol_id"], proto["implemented_by"]["hash"]
    lid = issue_lease(conn, pid, h, run_id="run-1")
    consume(conn, lid, run_id="run-1")
    finish(conn, lid, run_id="run-1", result_hash="r")
    with pytest.raises(LeaseDenied) as ei:
        expire(conn, lid, by="human:test")
    assert ei.value.reason == "bad_status"


def test_finish_requires_consuming_run_id(env):
    conn, proto, _ = env
    lid = issue_lease(conn, proto["protocol_id"],
                      proto["implemented_by"]["hash"], run_id="run-1")
    with pytest.raises(LeaseDenied):  # issued 不能直接 finish
        finish(conn, lid, run_id="run-1", result_hash="r")
    consume(conn, lid, run_id="run-1")
    with pytest.raises(LeaseDenied) as ei:
        finish(conn, lid, run_id="run-2", result_hash="r")
    assert ei.value.reason == "run_mismatch"
    finish(conn, lid, run_id="run-1", result_hash="r")
    with pytest.raises(LeaseDenied):  # 不能重复 finish
        consume(conn, lid, run_id="run-1")


# ── 审计面 ─────────────────────────────────────────────────────────────────
def test_access_log_records_denials_too(env):
    conn, proto, _ = env
    pid, h = proto["protocol_id"], proto["implemented_by"]["hash"]
    issue_lease(conn, pid, h, run_id="run-1")
    with pytest.raises(LeaseDenied):  # outstanding → denied
        issue_lease(conn, pid, h, run_id="run-2")
    with pytest.raises(HoldoutDenied):  # missing lease → denied
        require_allowed(conn, _lock(proto) + timedelta(days=1), protocol_id=pid)

    events = [r[0] for r in conn.execute(
        "SELECT event FROM research_holdout_access ORDER BY id")]
    assert events.count("denied") >= 2
    assert "issued" in events
    details = [r[0] for r in conn.execute(
        "SELECT detail FROM research_holdout_access WHERE event='denied'")]
    assert any("outstanding" in d for d in details)
    assert any("missing_lease" in d for d in details)
