# -*- coding: utf-8 -*-
"""`src.research.ledger` 的行为判据（R1）。

- 非法 verdict ⇒ ValueError（⛔ 不落库、⛔ 不落 JSONL）；
- 同 id 同内容重复 record ⇒ ok、表仍 1 行、JSONL 也不重复膨胀；
- 同 id 不同 metrics ⇒ ExperimentConflict（不可变语义）；
- **同 id 重试只改 duration/rss ⇒ 不冲突**（非语义字段），表保留首跑值；
- **幂等分支补写 JSONL**：文件缺行时重试会补回，且补的是表里存的那一行；
- **`reconcile_jsonl`** 从表重建缺失行（返回条数，重复调用返回 0）；
- family_trial_count 只数 PASS/WEAK_PASS/FAIL（1 PASS + 1 FAIL + 2 INVALID ⇒ 2）；
  **同条件的显式 id 重跑不计 trial**；
- JSONL 行数与表行数一致，且逐行 experiment_id 集合相等；
- gate_census 兼容 `{gate: 数}` 与 R2b 的 `{gate: {"margin": 数}}` 两种形状。
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from src.research.ledger import (
    ExperimentConflict,
    family_trial_count,
    gate_census,
    reconcile_jsonl,
    record,
)


@pytest.fixture
def conn(tmp_path):
    c = sqlite3.connect(tmp_path / "research.db")
    yield c
    c.close()


@pytest.fixture
def jsonl(tmp_path):
    return tmp_path / "experiments.jsonl"


def _row(**over):
    r = {
        "protocol_id": "aaaaaaaaaaaa",
        "spec_hash": "s" * 64,
        "git_sha": "deadbeef",
        "data_start": "2020-01-02",
        "data_end": "2023-12-29",
        "mechanism_family": "quality",
        "metrics_json": {"rank_ic": 0.03, "icir": 0.35},
        "gate_margins_json": {"rank_ic": 0.01},
        "verdict": "PASS",
        "duration_s": 12.5,
        "rss_peak_mb": 800.0,
    }
    r.update(over)
    return r


def test_invalid_verdict_raises(conn, jsonl):
    with pytest.raises(ValueError):
        record(conn, _row(verdict="pass"), jsonl_path=jsonl)
    assert conn.execute("SELECT COUNT(*) FROM research_experiments").fetchone()[0] == 0
    assert not jsonl.exists()


def test_idempotent_record_is_one_row_and_one_line(conn, jsonl):
    row = _row()
    eid1 = record(conn, row, jsonl_path=jsonl)
    eid2 = record(conn, dict(row), jsonl_path=jsonl)
    assert eid1 == eid2
    assert conn.execute("SELECT COUNT(*) FROM research_experiments").fetchone()[0] == 1
    lines = jsonl.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["experiment_id"] == eid1


def test_same_id_different_metrics_conflicts(conn, jsonl):
    record(conn, _row(), jsonl_path=jsonl)
    with pytest.raises(ExperimentConflict):
        record(conn, _row(metrics_json={"rank_ic": 0.99}), jsonl_path=jsonl)
    # 冲突不得留下第二行
    assert conn.execute("SELECT COUNT(*) FROM research_experiments").fetchone()[0] == 1
    assert len(jsonl.read_text(encoding="utf-8").splitlines()) == 1


def test_retry_with_different_duration_does_not_conflict(conn, jsonl):
    """duration/rss 是执行环境读数，不是实验内容 ⇒ 重试不同不冲突、也不改写首跑值。"""
    eid = record(conn, _row(), jsonl_path=jsonl)
    same = record(conn, _row(duration_s=987.6, rss_peak_mb=4096.0), jsonl_path=jsonl)
    assert same == eid
    assert conn.execute("SELECT COUNT(*) FROM research_experiments").fetchone()[0] == 1
    got = conn.execute(
        "SELECT duration_s, rss_peak_mb FROM research_experiments").fetchone()
    assert got == (12.5, 800.0)  # 首跑值没被重试覆盖
    assert len(jsonl.read_text(encoding="utf-8").splitlines()) == 1


def test_idempotent_retry_repairs_missing_jsonl_line(conn, jsonl):
    """模拟「表已 commit、文件 append 之前崩溃」：重试必须补回，且用表里的值。"""
    eid = record(conn, _row(), jsonl_path=jsonl)
    jsonl.unlink()
    assert record(conn, _row(duration_s=999.0), jsonl_path=jsonl) == eid

    lines = [json.loads(x) for x in jsonl.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 1
    assert lines[0]["experiment_id"] == eid
    assert lines[0]["duration_s"] == 12.5  # 补写的是表里存的那一行


def test_reconcile_restores_all_missing_lines(conn, jsonl):
    ids = [record(conn, _row(spec_hash=f"h{i}"), jsonl_path=jsonl) for i in range(3)]
    lines = jsonl.read_text(encoding="utf-8").splitlines()
    # 删掉中间一行 + 清空整个文件两种情况都由同一条重建路径覆盖
    jsonl.write_text(lines[0] + "\n" + lines[2] + "\n", encoding="utf-8", newline="\n")
    assert reconcile_jsonl(conn, jsonl_path=jsonl) == 1
    restored = [json.loads(x) for x in jsonl.read_text(encoding="utf-8").splitlines()]
    assert {r["experiment_id"] for r in restored} == set(ids)
    assert len(restored) == 3
    # 幂等：再跑一次没有可补的
    assert reconcile_jsonl(conn, jsonl_path=jsonl) == 0

    jsonl.unlink()
    assert reconcile_jsonl(conn, jsonl_path=jsonl) == 3
    assert len(jsonl.read_text(encoding="utf-8").splitlines()) == 3


def test_reconcile_refuses_corrupt_jsonl(conn, jsonl):
    record(conn, _row(), jsonl_path=jsonl)
    jsonl.write_text("not-json\n", encoding="utf-8", newline="\n")
    with pytest.raises(ValueError):
        reconcile_jsonl(conn, jsonl_path=jsonl)


def test_explicit_experiment_id_is_respected(conn, jsonl):
    eid = record(conn, _row(experiment_id="exp-001"), jsonl_path=jsonl)
    assert eid == "exp-001"
    assert conn.execute(
        "SELECT experiment_id FROM research_experiments").fetchone()[0] == "exp-001"


def test_unknown_field_is_rejected(conn, jsonl):
    with pytest.raises(ValueError):
        record(conn, _row(metrics={"rank_ic": 0.1}), jsonl_path=jsonl)  # 打错列名


def test_family_trial_count_ignores_invalid(conn, jsonl):
    record(conn, _row(spec_hash="h1", verdict="PASS"), jsonl_path=jsonl)
    record(conn, _row(spec_hash="h2", verdict="FAIL"), jsonl_path=jsonl)
    record(conn, _row(spec_hash="h3", verdict="INVALID"), jsonl_path=jsonl)
    record(conn, _row(spec_hash="h4", verdict="INVALID"), jsonl_path=jsonl)
    assert family_trial_count(conn, "quality") == 2
    assert family_trial_count(conn, "another-family") == 0


def test_family_trial_count_rerun_same_condition_is_not_a_new_trial(conn, jsonl):
    """显式 id 的重跑（同 protocol/spec/数据窗/git）多一行，但不额外烧 trial。"""
    record(conn, _row(experiment_id="run-1", verdict="PASS"), jsonl_path=jsonl)
    record(conn, _row(experiment_id="run-2", verdict="PASS", duration_s=99.0),
           jsonl_path=jsonl)
    assert conn.execute("SELECT COUNT(*) FROM research_experiments").fetchone()[0] == 2
    assert family_trial_count(conn, "quality") == 1

    # 换 git_sha（新代码）⇒ 是新的实验条件
    record(conn, _row(experiment_id="run-3", git_sha="cafebabe", verdict="FAIL"),
           jsonl_path=jsonl)
    assert family_trial_count(conn, "quality") == 2


def test_jsonl_matches_table(conn, jsonl):
    rows = [
        _row(spec_hash="h1", verdict="PASS"),
        _row(spec_hash="h2", verdict="WEAK_PASS"),
        _row(spec_hash="h3", verdict="FAIL", metrics_json={"rank_ic": -0.01}),
        _row(spec_hash="h4", verdict="INVALID"),
    ]
    ids = {record(conn, r, jsonl_path=jsonl) for r in rows}
    table_n = conn.execute("SELECT COUNT(*) FROM research_experiments").fetchone()[0]
    lines = [json.loads(x) for x in jsonl.read_text(encoding="utf-8").splitlines()]
    assert table_n == 4
    assert len(lines) == table_n
    assert {x["experiment_id"] for x in lines} == ids


def test_gate_census_counts_and_medians_both_shapes(conn, jsonl):
    record(conn, _row(spec_hash="h1", verdict="PASS",
                      gate_margins_json={"rank_ic": 0.10}), jsonl_path=jsonl)
    record(conn, _row(spec_hash="h2", verdict="FAIL",
                      gate_margins_json={"rank_ic": {"value": 0.02,
                                                     "threshold": 0.02,
                                                     "margin": 0.30,
                                                     "passed": True}}), jsonl_path=jsonl)
    record(conn, _row(spec_hash="h3", verdict="INVALID",
                      gate_margins_json={"icir": 0.05}), jsonl_path=jsonl)
    census = gate_census(conn)
    assert census["verdict_counts"] == {
        "PASS": 1, "WEAK_PASS": 0, "FAIL": 1, "INVALID": 1}
    assert census["margin_median_by_gate"]["rank_ic"] == pytest.approx(0.20)
    assert census["margin_median_by_gate"]["icir"] == pytest.approx(0.05)
