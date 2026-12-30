# -*- coding: utf-8 -*-
"""``scripts/run_research_nightly.py`` 的行为判据（R6b）。

每条都咬一个**具体失效方向**：

- 空队列 ⇒ digest ``no_protocols`` 且 rc 0（⛔ 不是「跑失败」）；
- guard 拒绝（78 锁 / 79 内存）⇒ 原样 rc 且写 ``deferred``，**不调用 evaluate**；
- 同族最近 3 个计数 verdict 全 FAIL ⇒ 本轮不选该族（未探索族优先）；
- ``iteration_budget`` 用尽 / 已有 PASS/WEAK ⇒ 不进队列；
- ``--dry-run`` ⇒ 不建台账库、不写 digest、不调提议者；
- 协议 INVALID ⇒ rc 1 且 digest ``status=error``。
"""
from __future__ import annotations

import contextlib
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import ledger  # noqa: E402


def _load():
    path = _ROOT / "scripts" / "run_research_nightly.py"
    spec = importlib.util.spec_from_file_location("r6b_nightly_test", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _passing_guard(mod, monkeypatch):
    @contextlib.contextmanager
    def guard(*_a, **_k):
        yield {"free_mb": 99999.0}

    monkeypatch.setattr(mod, "research_guard", guard)


@pytest.fixture()
def research_root(tmp_path, monkeypatch):
    root = tmp_path / "research"
    root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))
    return root


def _record(conn, jsonl, *, protocol_id, family, verdict, spec_hash):
    ledger.record(conn, {
        "protocol_id": protocol_id,
        "spec_hash": spec_hash,
        "git_sha": "deadbeef",
        "data_start": "2024-01-01",
        "data_end": "2024-06-01",
        "mechanism_family": family,
        "metrics_json": {},
        "gate_margins_json": {},
        "verdict": verdict,
        "duration_s": 0.1,
    }, jsonl_path=jsonl)


def test_empty_queue_writes_no_protocols_digest(tmp_path, research_root, monkeypatch):
    mod = _load()
    _passing_guard(mod, monkeypatch)
    calls: list[int] = []
    monkeypatch.setattr(
        mod, "run_proposer",
        lambda root, max_proposals=1, market_db=None, blocked_families=None: calls.append(1) or {
            "status": "budget_exhausted", "rc": 0})

    rc = mod.main(["--date", "2026-12-01"])
    assert rc == 0

    digest_path = research_root / "digest" / "2026-12-01.json"
    assert digest_path.is_file()
    digest = json.loads(digest_path.read_text(encoding="utf-8"))
    assert digest["status"] == "no_protocols"
    assert digest["executed"] == 0
    assert digest["results"] == []
    assert digest["proposal"]["status"] == "budget_exhausted"
    assert (research_root / "digest" / "2026-12-01.md").is_file()
    assert (research_root / "panel" / "digest.json").is_file()
    assert calls == [1]


@pytest.mark.parametrize("rc", [78, 79])
def test_guard_denied_defers_and_never_evaluates(research_root, monkeypatch, rc):
    mod = _load()

    @contextlib.contextmanager
    def deny(*_a, **_k):
        if True:  # 缩进一层：避免「同一层 raise 之后的语句」编辑残留判据把 yield 判红
            raise mod.ResearchGuardDenied(rc, "denied by test")
        yield  # pragma: no cover

    monkeypatch.setattr(mod, "research_guard", deny)

    def boom(*_a, **_k):
        raise AssertionError("guard 拒绝时 ⛔ 不得调用 execute_protocol/evaluate")

    monkeypatch.setattr(mod, "execute_protocol", boom)

    assert mod.main(["--date", "2026-12-01"]) == rc
    digest = json.loads(
        (research_root / "digest" / "2026-12-01.json").read_text(encoding="utf-8"))
    assert digest["status"] == "deferred"
    assert digest["deferred"]["rc"] == rc


def test_family_quota_skips_after_three_fails(tmp_path):
    mod = _load()
    conn = sqlite3.connect(tmp_path / "ledger.db")
    jsonl = tmp_path / "experiments.jsonl"
    try:
        for i in range(3):
            _record(conn, jsonl, protocol_id="p1", family="famA",
                    verdict="FAIL", spec_hash=f"spec-{i}")
        protocols = [
            {"protocol_id": "aaa", "family": "famA", "iteration_budget": 9},
            {"protocol_id": "bbb", "family": "famB", "iteration_budget": 9},
        ]
        selected, skipped = mod.select_queue(conn, protocols, 9)
    finally:
        conn.close()
    assert [p["protocol_id"] for p in selected] == ["bbb"]
    assert any(s["protocol_id"] == "aaa"
               and s["reason"].startswith("family_streak") for s in skipped)


def test_queue_respects_budget_and_success(tmp_path):
    mod = _load()
    conn = sqlite3.connect(tmp_path / "ledger.db")
    jsonl = tmp_path / "experiments.jsonl"
    try:
        for i in range(2):
            _record(conn, jsonl, protocol_id="budgeted", family="f1",
                    verdict="FAIL", spec_hash=f"b-{i}")
        _record(conn, jsonl, protocol_id="passed", family="f2",
                verdict="WEAK_PASS", spec_hash="w-1")
        protocols = [
            {"protocol_id": "budgeted", "family": "f1", "iteration_budget": 2},
            {"protocol_id": "passed", "family": "f2", "iteration_budget": 9},
            {"protocol_id": "open", "family": "f3", "iteration_budget": 9},
        ]
        selected, skipped = mod.select_queue(conn, protocols, 9)
    finally:
        conn.close()
    assert [p["protocol_id"] for p in selected] == ["open"]
    reasons = {s["protocol_id"]: s["reason"] for s in skipped}
    assert reasons["budgeted"].startswith("budget_exhausted")
    assert reasons["passed"] == "has_pass_or_weak"


@pytest.mark.parametrize("proposal,expected", [
    ({"status": "env_error", "rc": 80}, True),
    ({"status": "holdout_unavailable", "rc": 2}, True),
    ({"status": "timeout", "rc": 124}, True),
    ({"status": "unparsed", "rc": 0}, True),
    ({"status": "budget_exhausted", "rc": 0}, False),
    ({"status": "degraded", "rc": 0}, False),
    ({"status": "hard_stop", "rc": 0}, False),
    ({"status": "invalid_spec", "rc": 0}, False),
    ({"status": "invalid_llm", "rc": 0}, False),
    ({"status": "blocked_family", "rc": 0, "family": "famX"}, False),
    ({"status": "ok", "rc": 0, "protocol_id": "abc"}, False),
])
def test_proposal_failed_classifies_rc_and_status(proposal, expected):
    mod = _load()
    assert mod.proposal_failed(proposal) is expected


@pytest.mark.parametrize("proposal", [
    {"status": "env_error", "rc": 80},
    {"status": "holdout_unavailable", "rc": 2},
    {"status": "timeout", "rc": 124},
    {"status": "unparsed", "rc": 0},
])
def test_proposer_failure_makes_nightly_nonzero(
        research_root, monkeypatch, proposal):
    """提议者失败 ⇒ 夜间作业必须非 0（旧行为会 exit 0）。"""
    mod = _load()
    _passing_guard(mod, monkeypatch)
    monkeypatch.setattr(
        mod, "run_proposer",
        lambda root, max_proposals=1, market_db=None, blocked_families=None: dict(proposal))
    rc = mod.main(["--date", "2026-12-01"])
    assert rc == 80
    digest = json.loads(
        (research_root / "digest" / "2026-12-01.json").read_text(encoding="utf-8"))
    assert digest["status"] == "error"


def test_queue_gate_fails_closed_on_live_read_error(tmp_path):
    """live 路径的台账读错误必须 re-raise；dry-run 才允许降级为 0/False/[]。"""
    mod = _load()
    db = tmp_path / "empty.db"
    db.write_bytes(b"")  # 合法但没有任何表的 SQLite 文件
    conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    proto = {"protocol_id": "p", "family": "f", "iteration_budget": 3}
    try:
        with pytest.raises(sqlite3.OperationalError):
            mod.select_queue(conn, [proto], 3)
        selected, _skipped = mod.select_queue(conn, [proto], 3, dry_run=True)
        assert [p["protocol_id"] for p in selected] == ["p"]
    finally:
        conn.close()


def test_ledger_read_error_makes_nightly_rc80(research_root, monkeypatch):
    mod = _load()
    _passing_guard(mod, monkeypatch)

    def boom(*_a, **_k):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(mod, "select_queue", boom)
    rc = mod.main(["--date", "2026-12-01"])
    assert rc == 80
    digest = json.loads(
        (research_root / "digest" / "2026-12-01.json").read_text(encoding="utf-8"))
    assert digest["status"] == "error"
    assert "fail-closed" in digest["errors"][0]["error"]


def test_invalid_only_family_is_still_unexplored(tmp_path):
    """INVALID 不烧 trial，也不说明机制被检验过 ⇒ 该族仍是未探索族。"""
    mod = _load()
    conn = sqlite3.connect(tmp_path / "ledger.db")
    jsonl = tmp_path / "experiments.jsonl"
    try:
        _record(conn, jsonl, protocol_id="p1", family="famA",
                verdict="INVALID", spec_hash="i-1")
        _record(conn, jsonl, protocol_id="p2", family="famB",
                verdict="FAIL", spec_hash="f-1")
        assert mod._family_explored(conn, "famA") is False
        assert mod._family_explored(conn, "famB") is True
    finally:
        conn.close()


def test_blocked_families_are_passed_to_proposer(research_root, monkeypatch):
    """3 连败的族名必须传给提议者（只有名字），否则每晚提进同一个死族。"""
    mod = _load()
    _passing_guard(mod, monkeypatch)
    conn = sqlite3.connect(research_root / "ledger.db")
    jsonl = research_root / "experiments.jsonl"
    try:
        for i in range(3):
            _record(conn, jsonl, protocol_id="p1", family="famA",
                    verdict="FAIL", spec_hash=f"fail-{i}")
    finally:
        conn.close()
    monkeypatch.setattr(mod, "load_protocols",
                        lambda root: ([{"protocol_id": "aaa", "family": "famA",
                                        "iteration_budget": 9}], []))
    seen: dict = {}

    def fake_proposer(root, *, max_proposals=1, market_db=None,
                      blocked_families=None):
        seen["blocked"] = blocked_families
        return {"status": "blocked_family", "rc": 0, "family": "famA"}

    monkeypatch.setattr(mod, "run_proposer", fake_proposer)
    rc = mod.main(["--date", "2026-12-01"])
    assert rc == 0  # blocked_family 是预期内跳过，不是环境失败
    assert seen["blocked"] == ["famA"]
    digest = json.loads(
        (research_root / "digest" / "2026-12-01.json").read_text(encoding="utf-8"))
    assert digest["blocked_families"] == ["famA"]
    assert digest["status"] == "no_protocols"  # 没有 selected，也没有条件被跳过


def test_all_conditions_skipped_is_not_no_protocols(tmp_path, research_root,
                                                     monkeypatch):
    mod = _load()
    _passing_guard(mod, monkeypatch)
    proto = {"protocol_id": "aaaaaaaaaaaa", "family": "fam",
             "iteration_budget": 5}
    monkeypatch.setattr(mod, "load_protocols", lambda root: ([proto], []))
    monkeypatch.setattr(mod, "select_queue",
                        lambda conn, protos, n, **k: (protos, []))
    spec = {"start": "2024-01-01", "end": "2024-06-01",
            "universe": "all", "benchmark": "equal_weight_all"}
    monkeypatch.setattr(
        mod, "load_spec_for",
        lambda p, r: (spec, research_root / "spec.json", "h" * 64))
    monkeypatch.setattr(
        mod, "execute_protocol",
        lambda *a, **k: {"protocol_id": "aaaaaaaaaaaa", "executed": False,
                         "status": "skipped",
                         "reason": "condition_already_ran"})
    monkeypatch.setattr(
        mod, "run_proposer",
        lambda *a, **k: {"status": "budget_exhausted", "rc": 0})
    market = tmp_path / "market.db"
    market.write_bytes(b"")

    assert mod.main(["--date", "2026-12-01", "--db", str(market)]) == 0
    digest = json.loads(
        (research_root / "digest" / "2026-12-01.json").read_text(encoding="utf-8"))
    assert digest["status"] == "all_conditions_skipped"
    assert digest["skipped_conditions"] == [
        {"protocol_id": "aaaaaaaaaaaa", "reason": "condition_already_ran"}]


def test_dry_run_with_existing_ledger_reads_but_does_not_write(
        research_root, monkeypatch, capsys):
    """台账**已存在**时 dry-run 必须读它（队列判定）但一个字节都不写。"""
    mod = _load()
    _passing_guard(mod, monkeypatch)
    conn = sqlite3.connect(research_root / "ledger.db")
    jsonl = research_root / "experiments.jsonl"
    try:
        for i in range(3):
            _record(conn, jsonl, protocol_id="aaa", family="famA",
                    verdict="FAIL", spec_hash=f"f-{i}")
    finally:
        conn.close()
    before = (research_root / "ledger.db").read_bytes()
    monkeypatch.setattr(mod, "load_protocols",
                        lambda root: ([{"protocol_id": "aaa", "family": "famA",
                                        "iteration_budget": 9}], []))
    rc = mod.main(["--date", "2026-12-01", "--dry-run"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert any(s["protocol_id"] == "aaa"
               and s["reason"].startswith("family_streak")
               for s in payload["skipped"])
    assert (research_root / "ledger.db").read_bytes() == before
    assert not (research_root / "digest").exists()
    assert not (research_root / "panel").exists()


def test_dry_run_writes_nothing_and_calls_no_llm(research_root, monkeypatch):
    mod = _load()
    _passing_guard(mod, monkeypatch)
    calls: list[int] = []
    monkeypatch.setattr(mod, "run_proposer",
                        lambda *a, **k: calls.append(1) or {})

    rc = mod.main(["--date", "2026-12-01", "--dry-run"])
    assert rc == 0
    assert calls == []
    assert not (research_root / "digest").exists()
    assert not (research_root / "panel").exists()
    assert not (research_root / "ledger.db").exists()


def test_invalid_protocol_makes_rc1(tmp_path, research_root, monkeypatch):
    mod = _load()
    _passing_guard(mod, monkeypatch)
    proto = {"protocol_id": "aaaaaaaaaaaa", "family": "fam",
             "iteration_budget": 5}
    monkeypatch.setattr(mod, "load_protocols", lambda root: ([proto], []))
    monkeypatch.setattr(mod, "select_queue",
                        lambda conn, protos, n, **k: (protos, []))
    spec = {"start": "2024-01-01", "end": "2024-06-01",
            "universe": "all", "benchmark": "equal_weight_all"}
    monkeypatch.setattr(
        mod, "load_spec_for",
        lambda p, r: (spec, research_root / "spec.json", "h" * 64))

    def invalid(*_a, **_k):
        return {"protocol_id": "aaaaaaaaaaaa", "executed": True,
                "status": "error", "verdict": "INVALID",
                "experiment_id": "e1", "audit": {"rc": 0}}

    monkeypatch.setattr(mod, "execute_protocol", invalid)
    market = tmp_path / "market.db"
    market.write_bytes(b"")

    assert mod.main(["--date", "2026-12-01", "--db", str(market)]) == 1
    digest = json.loads(
        (research_root / "digest" / "2026-12-01.json").read_text(encoding="utf-8"))
    assert digest["status"] == "error"
    assert digest["results"][0]["verdict"] == "INVALID"


def test_condition_counted_covers_invalid_to_avoid_an_infinite_rerun(tmp_path):
    """INVALID 不烧预算，但**同条件已跑过**必须跳过 —— 否则研究循环停住。"""
    mod = _load()
    conn = sqlite3.connect(tmp_path / "ledger.db")
    jsonl = tmp_path / "experiments.jsonl"
    try:
        _record(conn, jsonl, protocol_id="p", family="f",
                verdict="INVALID", spec_hash="s-invalid")
        assert mod.condition_counted(conn, "p", "s-invalid", "2024-01-01",
                                     "2024-06-01", "deadbeef") is True
        assert mod.condition_counted(conn, "p", "s-other", "2024-01-01",
                                     "2024-06-01", "deadbeef") is False
        # 换 git_sha = 新条件（重跑是允许的）
        assert mod.condition_counted(conn, "p", "s-invalid", "2024-01-01",
                                     "2024-06-01", "cafebabe") is False
    finally:
        conn.close()
