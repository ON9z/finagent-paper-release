"""Drill D: the kill-switch halt path, proved on throwaway databases.

Every test builds its DBs under ``tmp_path``; the production root is never
written (the refusal tests target paths under it and assert the target was
not created). The negative controls matter as much as the happy path:

* a production path is refused with rc 2 and creates nothing;
* a ``--tmp-root`` whose parent is missing is refused, not created;
* a pre-existing file in ``--tmp-root`` and the drill's own seed fixtures are
  byte-identical after the drill (all mutations happen on copies);
* an **automatic** ``RiskStateChanged(NORMAL)`` does *not* clear a halt; only
  a later human approval does;
* a failing assertion makes the CLI exit 1 (monkeypatched ``check_kill_switch``
  returning no reasons), so rc 0 is a measurement, not a constant.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import shutil
import uuid
from pathlib import Path

import pytest

from scripts import agent_org_drill_d as drill

NOW = "2026-12-01T09:30:00+00:00"


def _run(tmp_path, **kwargs):
    return drill.run_drill(tmp_root=str(tmp_path), now=NOW, **kwargs)


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        digest.update(handle.read())
    return digest.hexdigest()


def _events(path):
    conn = sqlite3.connect(str(path))
    try:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(
            "SELECT event_type, payload_json FROM agent_events"
            " ORDER BY event_id")]
    finally:
        conn.close()


def _assertion(result, name):
    return next(item for item in result["assertions"] if item["name"] == name)


# ------------------------------------------------------------- happy path ----

def test_drill_passes_every_assertion(tmp_path):
    result = _run(tmp_path)

    assert result["refused"] is False
    assert result["ok"] is True
    assert all(item["passed"] for item in result["assertions"])
    assert {item["name"] for item in result["assertions"]} == {
        "drawdown_reason", "daily_loss_reason", "stale_snapshot_reason",
        "halt_recorded", "halt_is_clearable", "automatic_recovery_does_not_clear",
        "human_recovery_clears", "risk_state_normal_after_clear",
        "seed_dbs_byte_identical"}
    # Timings are measured, not placeholders.
    assert set(result["timings_ms"]) == {
        "build", "copy", "kill_switch", "halt", "automatic_clear",
        "human_clear", "digest", "total"}
    assert all(value >= 0 for value in result["timings_ms"].values())
    assert result["timings_ms"]["total"] >= result["timings_ms"]["build"]


def test_drill_reasons_are_the_three_breaches_not_a_generic_failure(tmp_path):
    result = _run(tmp_path)

    assert result["reasons"] == [
        "drawdown:0.1800>0.15",
        "daily_loss:-0.0400<-0.03",
        "stale_snapshot:2026-12-01T08:30:00+00:00",
    ]
    # Each reason assertion is individually gated on its exact expected
    # string (not a prefix): a fixture with no watermark must not pass.
    assert _assertion(result, "drawdown_reason")["passed"] is True
    assert _assertion(result, "daily_loss_reason")["passed"] is True
    stale = _assertion(result, "stale_snapshot_reason")
    assert stale["passed"] is True
    assert "expected=stale_snapshot:2026-12-01T08:30:00+00:00" in stale["detail"]


def test_drill_fails_when_the_stale_watermark_is_missing(tmp_path, monkeypatch):
    """Negative control for the exact stale assertion: with no watermark the
    reason becomes ``stale_snapshot:missing`` and the drill must go red."""
    real_build = drill._build_seed

    def without_watermark(*args, **kwargs):
        control, market = real_build(*args, **kwargs)
        conn = sqlite3.connect(str(control))
        try:
            conn.execute("DELETE FROM data_snapshots")
            conn.commit()
        finally:
            conn.close()
        return control, market

    monkeypatch.setattr(drill, "_build_seed", without_watermark)

    result = _run(tmp_path)

    assert result["ok"] is False
    stale = _assertion(result, "stale_snapshot_reason")
    assert stale["passed"] is False
    assert "stale_snapshot:missing" in stale["detail"]


def test_drill_halt_is_cleared_only_by_a_later_human_normal(tmp_path):
    result = _run(tmp_path)
    events = _events(result["dbs"]["work_control"])

    assert [event["event_type"] for event in events] == [
        "HaltTriggered", "RiskStateChanged", "RiskStateChanged"]
    automatic = json.loads(events[1]["payload_json"])
    human = json.loads(events[2]["payload_json"])
    # The automatic recovery is NORMAL but has no approver: not a clear.
    assert automatic["state"] == "NORMAL"
    assert "approver" not in automatic
    assert human["state"] == "NORMAL" and human["approver"] == "human"
    assert _assertion(result, "automatic_recovery_does_not_clear")["passed"]
    assert _assertion(result, "human_recovery_clears")["passed"]


def test_drill_seed_databases_are_byte_identical_and_unwritten(tmp_path):
    result = _run(tmp_path)

    assert result["byte_identical"] == {"control": True, "market": True}
    assert _assertion(result, "seed_dbs_byte_identical")["passed"] is True
    assert result["seed_sha256"]["before"] == result["seed_sha256"]["after"]
    # The seed control DB never received the drill's events.
    assert _events(result["dbs"]["seed_control"]) == []
    assert len(_events(result["dbs"]["work_control"])) == 3


def test_drill_leaves_preexisting_files_in_tmp_root_untouched(tmp_path):
    sentinel = tmp_path / "caller-owned.db"
    sentinel.write_bytes(b"not a sqlite database, please do not overwrite")
    before = _sha256(sentinel)
    before_names = {path.name for path in tmp_path.iterdir()}

    result = _run(tmp_path)

    assert _sha256(sentinel) == before
    assert {path.name for path in tmp_path.iterdir()} == (
        before_names | {result["run_dir"].split(os.sep)[-1]})
    # Everything the drill wrote lives in its own fresh subdirectory.
    assert result["run_dir"].startswith(str(tmp_path))
    assert result["dbs"]["work_control"].startswith(result["run_dir"])


def test_drill_is_repeatable_without_clobbering_an_earlier_run(tmp_path):
    first = _run(tmp_path)
    first_work = first["dbs"]["work_control"]
    first_hash = _sha256(first_work)

    second = _run(tmp_path)

    assert second["ok"] is True
    assert second["run_dir"] != first["run_dir"]
    assert _sha256(first_work) == first_hash


# ---------------------------------------------------------------- guards ----

def test_refuses_a_path_under_the_production_root(tmp_path):
    target = drill.PRODUCTION_ROOT / "database" / f"__drill_refused_{uuid.uuid4().hex}"

    result = drill.run_drill(tmp_root=str(target), now=NOW)

    assert result["refused"] is True
    assert result["reason"] == "production_path"
    assert result["assertions"] == []
    assert not target.exists()


def test_refuses_the_production_root_itself():
    result = drill.run_drill(tmp_root=str(drill.PRODUCTION_ROOT), now=NOW)

    assert result["refused"] is True
    assert result["reason"] == "production_path"


@pytest.mark.skipif(os.name != "nt", reason="case-insensitive filesystem")
def test_production_refusal_is_case_insensitive():
    target = str(drill.PRODUCTION_ROOT).lower() + "\\database\\__drill_lower"

    result = drill.run_drill(tmp_root=target, now=NOW)

    assert result["refused"] is True
    assert result["reason"] == "production_path"


def test_refuses_an_uppercase_production_path():
    target = str(drill.PRODUCTION_ROOT / "database"
                 / f"__drill_upper_{uuid.uuid4().hex}").upper()

    result = drill.run_drill(tmp_root=target, now=NOW)

    assert result["refused"] is True
    assert result["reason"] == "production_path"
    assert not Path(target).exists()


def test_refuses_a_trailing_space_variant_of_production():
    name = f"__drill_space_{uuid.uuid4().hex}"
    target = str(drill.PRODUCTION_ROOT / "database" / name)

    result = drill.run_drill(tmp_root=target + "   ", now=NOW)

    assert result["refused"] is True
    assert result["reason"] == "production_path"
    assert not (drill.PRODUCTION_ROOT / "database" / name).exists()


def test_refuses_an_extended_length_prefix_of_production():
    target = drill.PRODUCTION_ROOT / "database" / f"__drill_ext_{uuid.uuid4().hex}"

    result = drill.run_drill(tmp_root="\\\\?\\" + str(target), now=NOW)

    assert result["refused"] is True
    assert result["reason"] == "production_path"
    assert not target.exists()


def test_refuses_a_relative_dotdot_path_into_production(monkeypatch):
    anchor = drill.PRODUCTION_ROOT
    if not anchor.is_dir():
        pytest.skip("production root is not mounted")
    monkeypatch.chdir(anchor)
    name = f"__drill_rel_{uuid.uuid4().hex}"
    relative = os.path.join("..", "FinAgentData", "database", name)

    result = drill.run_drill(tmp_root=relative, now=NOW)

    assert result["refused"] is True
    assert result["reason"] == "production_path"
    assert not (anchor / "database" / name).exists()


def test_production_guard_is_fail_closed_and_not_a_constant(tmp_path):
    # Normalization failures refuse.
    assert drill._is_production_path(None) is True
    assert drill._is_production_path("") is True
    assert drill._is_production_path("<EXCLUDED_DATA_ROOT>\\x\x00y") is True
    # A sibling with a shared name prefix is not "under" production
    # (component boundary), and a normal temp path is not refused at all --
    # so the guard is not a constant True.
    assert drill._is_production_path("<EXCLUDED_DATA_ROOT>2\\x") is False
    assert drill._is_production_path(str(tmp_path)) is False


def test_refuses_a_missing_tmp_root_parent_and_creates_nothing(tmp_path):
    target = tmp_path / "no_such_parent" / "root"

    result = drill.run_drill(tmp_root=str(target), now=NOW)

    assert result["refused"] is True
    assert result["reason"] == "missing_tmp_root_parent"
    assert not (tmp_path / "no_such_parent").exists()


def test_refuses_a_tmp_root_that_is_a_file(tmp_path):
    target = tmp_path / "root-is-a-file"
    target.write_bytes(b"x")

    result = drill.run_drill(tmp_root=str(target), now=NOW)

    assert result["refused"] is True
    assert result["reason"] == "tmp_root_not_a_directory"
    assert target.read_bytes() == b"x"


def test_refuses_a_naive_now_and_writes_nothing(tmp_path):
    result = drill.run_drill(tmp_root=str(tmp_path),
                             now="2026-12-01T09:30:00")

    assert result["refused"] is True
    assert result["reason"] == "bad_now"
    assert list(tmp_path.iterdir()) == []


# ------------------------------------------------------------------- CLI ----

def test_cli_json_exits_zero_on_a_passing_drill(tmp_path, capsys):
    rc = drill.main(["--tmp-root", str(tmp_path), "--now", NOW, "--json"])
    out = json.loads(capsys.readouterr().out)

    assert rc == 0
    assert out["ok"] is True and out["refused"] is False


def test_cli_exits_two_on_refusal_with_json_evidence(tmp_path, capsys):
    target = drill.PRODUCTION_ROOT / "database" / f"__drill_cli_{uuid.uuid4().hex}"

    rc = drill.main(["--tmp-root", str(target), "--json"])
    out = json.loads(capsys.readouterr().out)

    assert rc == 2
    assert out["refused"] is True and out["reason"] == "production_path"
    assert not target.exists()


def test_cli_exits_two_on_a_naive_now(tmp_path, capsys):
    rc = drill.main(["--tmp-root", str(tmp_path),
                     "--now", "2026-12-01T09:30:00", "--json"])
    out = json.loads(capsys.readouterr().out)

    assert rc == 2
    assert out["reason"] == "bad_now"
    assert list(tmp_path.iterdir()) == []


def test_cli_exits_one_when_an_assertion_fails(tmp_path, capsys, monkeypatch):
    """rc 0 must be earned: with no kill-switch reasons the drill fails."""
    monkeypatch.setattr(drill, "check_kill_switch", lambda *a, **k: [])

    rc = drill.main(["--tmp-root", str(tmp_path), "--now", NOW, "--json"])
    out = json.loads(capsys.readouterr().out)

    assert rc == 1
    assert out["ok"] is False
    failed = {item["name"] for item in out["assertions"] if not item["passed"]}
    assert {"drawdown_reason", "daily_loss_reason",
            "stale_snapshot_reason"} <= failed


def test_default_tmp_root_is_a_new_temp_directory():
    result = drill.run_drill(now=NOW)
    try:
        assert result["ok"] is True
        assert os.path.isdir(result["run_dir"])
    finally:
        shutil.rmtree(result["run_dir"], ignore_errors=True)
