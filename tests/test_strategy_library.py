# -*- coding: utf-8 -*-
"""策略库：命名版本 / 血缘 / 回滚 / 读取时派生状态。

每条负控都咬一个具体失效方向：

- PASS 只有在 **protocol_id + spec_hash + data_start + data_end + git_sha**
  五项全同才算这一版的证据（换个协议/窗口/git_sha 的 PASS 不算）；
- FAIL / INVALID ⇒ rejected，⛔ 不是 validated；
- spec 正文缺失 ⇒ orphan，⛔ 不是 unvalidated 的沉默版本；
- 哈希链被改写 ⇒ :class:`LibraryTampered`；
- 回滚 = 追加新版本，历史条数只增不减。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts import strategy_library as cli  # noqa: E402
from src.research import ledger, strategy_library as lib  # noqa: E402
from src.research.code_spec import spec_artifact_path  # noqa: E402
from src.research.spec import canonical_hash, validate_spec  # noqa: E402

PROTO = "a1b2c3d4e5f6"
START, END, GIT = "2024-01-01", "2024-06-30", "deadbeef"


def _spec(**over) -> dict:
    spec = {
        "spec_version": 1,
        "universe": "all",
        "start": START,
        "end": END,
        "score": {"terms": [
            {"factor": "ret", "params": {"days": 5}, "weight": 1.0,
             "transform": "rank"}],
            "winsor": [0.01, 0.99], "nan_policy": "drop"},
        "portfolio": {"top_k": 5, "weighting": "equal", "rebalance_days": 5,
                      "max_weight": 1.0, "industry_cap": 1.0},
        "regime": None,
        "risk": {"stop_loss_pct": None, "trailing_pct": None,
                 "time_stop_days": None, "cash_floor": 0.0},
        "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
        "benchmark": "000300",
    }
    spec.update(over)
    return validate_spec(spec)


@pytest.fixture()
def root(tmp_path) -> Path:
    path = tmp_path / "research"
    path.mkdir()
    return path


@pytest.fixture()
def db(root) -> Path:
    path = root / "ledger.db"
    conn = sqlite3.connect(path)
    ledger.init_schema(conn)
    conn.close()
    return path


def _record(root: Path, db: Path, spec: dict, verdict: str, *,
            protocol_id=PROTO, start=START, end=END, git_sha=GIT) -> str:
    conn = sqlite3.connect(db)
    try:
        return ledger.record(conn, {
            "protocol_id": protocol_id,
            "spec_hash": canonical_hash(spec),
            "git_sha": git_sha,
            "data_start": start,
            "data_end": end,
            "mechanism_family": "fam",
            "metrics_json": {"n_trials": 1},
            "gate_margins_json": {"g": 0.1},
            "verdict": verdict,
            "duration_s": 0.1,
        }, jsonl_path=root / "experiments.jsonl")
    finally:
        conn.close()


def _create(root: Path, spec: dict, *, name="demo", author="human",
            parent=None, protocol_id=PROTO, start=START, end=END,
            git_sha=GIT) -> dict:
    return lib.create(name, spec, protocol_id=protocol_id, data_start=start,
                      data_end=end, git_sha=git_sha, author=author,
                      parent=parent, root=root)


# ── 版本与血缘 ──────────────────────────────────────────────────────────────

def test_versions_are_monotonic_and_parented(root):
    v1 = _create(root, _spec())
    v2 = _create(root, _spec(portfolio={
        "top_k": 10, "weighting": "equal", "rebalance_days": 5,
        "max_weight": 1.0, "industry_cap": 1.0}))
    assert (v1["version"], v2["version"]) == (1, 2)
    assert v1["parent"] is None and v2["parent"] == 1
    assert spec_artifact_path(v1["spec_hash"], root=root).exists()
    assert spec_artifact_path(v2["spec_hash"], root=root).exists()
    assert lib.get("demo", 1, root=root)["spec_hash"] == v1["spec_hash"]


def test_duplicate_conditions_are_still_a_new_version(root):
    spec = _spec()
    a = _create(root, spec)
    b = _create(root, spec)  # 同 spec 同条件：允许，是「再登记一版」
    assert (a["version"], b["version"]) == (1, 2)
    assert a["spec_hash"] == b["spec_hash"]


def test_name_and_author_are_validated(root):
    with pytest.raises(lib.LibraryError):
        _create(root, _spec(), name="bad name")
    with pytest.raises(lib.LibraryError):
        _create(root, _spec(), author="robot")
    with pytest.raises(lib.LibraryError):
        _create(root, _spec(), git_sha="")
    with pytest.raises(lib.LibraryError):
        _create(root, _spec(), start=END, end=START)


# ── 状态派生：只有五项全同的 PASS 才算证据 ─────────────────────────────────

def test_pass_with_exact_condition_validates(root, db):
    spec = _spec()
    _create(root, spec)
    _record(root, db, spec, "PASS")
    st = lib.status("demo", root=root, db_path=db)
    assert st["state"] == "validated"
    assert st["experiment"]["verdict"] == "PASS"
    assert st["spec_present"] is True


@pytest.mark.parametrize("over", [
    {"protocol_id": "ffffffffffff"},
    {"start": "2024-02-01"},
    {"end": "2024-07-31"},
    {"git_sha": "cafebabe"},
])
def test_pass_under_another_condition_does_not_validate(root, db, over):
    spec = _spec()
    _create(root, spec)
    _record(root, db, spec, "PASS", **over)
    assert lib.status("demo", root=root, db_path=db)["state"] == "unvalidated"


@pytest.mark.parametrize("verdict", ["FAIL", "INVALID"])
def test_fail_or_invalid_is_rejected(root, db, verdict):
    spec = _spec()
    _create(root, spec)
    _record(root, db, spec, verdict)
    st = lib.status("demo", root=root, db_path=db)
    assert st["state"] == "rejected"
    assert st["reason"] == f"experiment_{verdict.lower()}"


def test_missing_spec_is_orphan(root, db):
    spec = _spec()
    entry = _create(root, spec)
    spec_artifact_path(entry["spec_hash"], root=root).unlink()
    st = lib.status("demo", root=root, db_path=db)
    assert st["state"] == "orphan"
    assert st["spec_present"] is False


def test_tampered_entry_breaks_the_chain(root):
    _create(root, _spec())
    path = lib.library_path(root)
    lines = path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[0])
    entry["note"] = "changed without rehashing"
    path.write_text(json.dumps(entry, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    with pytest.raises(lib.LibraryTampered):
        lib.versions("demo", root=root)


# ── 差异与回滚 ─────────────────────────────────────────────────────────────

def test_diff_is_canonical_not_textual(root):
    a = _spec()
    # 同一份 spec，键序故意打乱 —— 规范化后哈希相同，diff 必须为空
    b = {k: a[k] for k in reversed(list(a))}
    _create(root, a)
    _create(root, b)
    out = lib.diff("demo", 1, 2, root=root)
    assert out["equal"] is True and out["changes"] == []
    assert out["spec_hash_a"] == out["spec_hash_b"]


def test_diff_reports_changed_fields(root):
    _create(root, _spec())
    _create(root, _spec(portfolio={
        "top_k": 20, "weighting": "score", "rebalance_days": 5,
        "max_weight": 1.0, "industry_cap": 1.0}))
    out = lib.diff("demo", 1, 2, root=root)
    paths = {c["path"] for c in out["changes"]}
    assert "portfolio.top_k" in paths and "portfolio.weighting" in paths
    assert out["equal"] is False


def test_rollback_appends_a_new_version_pointing_at_the_old_spec(root):
    v1 = _create(root, _spec())
    _create(root, _spec(portfolio={
        "top_k": 10, "weighting": "equal", "rebalance_days": 5,
        "max_weight": 1.0, "industry_cap": 1.0}))
    v3 = lib.rollback("demo", 1, author="human", root=root)
    assert v3["version"] == 3
    assert v3["spec_hash"] == v1["spec_hash"]
    assert v3["parent"] == 2
    assert len(lib.versions("demo", root=root)) == 3
    # 历史版本没有被改写
    assert lib.get("demo", 1, root=root)["spec_hash"] == v1["spec_hash"]


def test_rollback_requires_an_author(root):
    _create(root, _spec())
    with pytest.raises(lib.LibraryError):
        lib.rollback("demo", 1, author="robot", root=root)


# ── 从实验自动沉淀 ─────────────────────────────────────────────────────────

def test_append_from_experiment_is_idempotent_on_the_same_condition(root):
    spec = _spec()
    row = {"protocol_id": PROTO, "spec_hash": canonical_hash(spec),
           "data_start": START, "data_end": END, "git_sha": GIT,
           "mechanism_family": "fam", "experiment_id": "e1"}
    first = lib.append_from_experiment(row, spec, root=root)
    second = lib.append_from_experiment(row, spec, root=root)
    assert first is not None and second is None
    assert len(lib.versions("fam", root=root)) == 1


def test_append_refuses_a_spec_that_does_not_match_the_row(root):
    spec = _spec()
    row = {"protocol_id": PROTO, "spec_hash": "not-the-hash",
           "data_start": START, "data_end": END, "git_sha": GIT,
           "mechanism_family": "fam"}
    with pytest.raises(lib.LibraryError):
        lib.append_from_experiment(row, spec, root=root)


# ── CLI ────────────────────────────────────────────────────────────────────

def test_cli_list_status_diff_rollback(root, db, capsys):
    _create(root, _spec())
    _create(root, _spec(portfolio={
        "top_k": 10, "weighting": "equal", "rebalance_days": 5,
        "max_weight": 1.0, "industry_cap": 1.0}))
    base = ["--root", str(root), "--db", str(db)]

    assert cli.main(["list"] + base) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed["strategies"][0]["latest"] == 2

    assert cli.main(["status", "--name", "demo"] + base) == 0
    st = json.loads(capsys.readouterr().out)["status"]
    assert st["state"] == "unvalidated"

    assert cli.main(["diff", "--name", "demo", "--from", "1", "--to", "2"] + base) == 0
    out = json.loads(capsys.readouterr().out)["diff"]
    assert out["equal"] is False

    assert cli.main(["rollback", "--name", "demo", "--to", "1",
                     "--author", "human"] + base) == 0
    rolled = json.loads(capsys.readouterr().out)["entry"]
    assert rolled["version"] == 3


def test_cli_unknown_name_is_rc2(root, db, capsys):
    rc = cli.main(["show", "--name", "nope", "--root", str(root),
                   "--db", str(db)])
    assert rc == 2
    assert "ERROR" in capsys.readouterr().err
