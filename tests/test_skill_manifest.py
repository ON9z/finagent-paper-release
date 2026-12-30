# -*- coding: utf-8 -*-
"""能力清单：可失败校验、任务覆盖、包装器运行前闸、权限交叉核对。"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts import research_schedule as rs  # noqa: E402
from scripts import skill_guard  # noqa: E402
from src.skills import manifest  # noqa: E402


def _write(tmp_path, mutate) -> Path:
    data = json.loads(manifest.DEFAULT_PATH.read_text(encoding="utf-8"))
    mutate(data["skills"])
    path = tmp_path / "skills.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def test_the_repo_manifest_is_valid_and_covers_nine_tasks():
    out = manifest.validate()
    assert out == {"ok": True, "skills": len(manifest.load()),
                   "scheduled": 11}


def test_task_names_match_the_scheduler():
    names = {rs.NIGHTLY_TASK_NAME, rs.PANEL_TASK_NAME, rs.SELECTION_TASK_NAME,
             rs.FORECAST_TASK_NAME, rs.REALTIME_TASK_NAME, rs.ASK_TASK_NAME,
             rs.BASKET_TASK_NAME, rs.DIGEST_TASK_NAME,
             rs.STRATEGY_PAPER_TASK_NAME, rs.HORIZONS_TASK_NAME,
             rs.SCORECARD_TASK_NAME}
    assert names == set(manifest.TASK_NAMES)


def test_paper_orders_must_declare_an_account(tmp_path):
    def mutate(skills):
        for item in skills:
            if item["side_effects"] == "paper_orders":
                item["accounts"] = []
    path = _write(tmp_path, mutate)
    with pytest.raises(manifest.ManifestError, match="paper_orders"):
        manifest.validate(path)


def test_non_paper_account_is_refused(tmp_path):
    def mutate(skills):
        for item in skills:
            if item["side_effects"] == "paper_orders":
                item["accounts"] = ["main_paper"]
    path = _write(tmp_path, mutate)
    with pytest.raises(manifest.ManifestError, match="非纸面账户"):
        manifest.validate(path)


def test_unknown_agent_is_refused(tmp_path):
    def mutate(skills):
        skills[0]["allowed_agents"] = ["ghost_agent"]
    path = _write(tmp_path, mutate)
    with pytest.raises(manifest.ManifestError, match="未知 agent"):
        manifest.validate(path)


def test_missing_task_coverage_is_refused(tmp_path):
    def mutate(skills):
        skills[:] = [s for s in skills if s.get("schedule") != "FinAgent_Daily_Digest"]
    path = _write(tmp_path, mutate)
    with pytest.raises(manifest.ManifestError, match="未被清单覆盖"):
        manifest.validate(path)


def test_ask_intents_are_declared_and_known():
    declared = manifest.declared_intents()
    assert declared is not None
    assert {"facts", "rank", "screen", "structure", "dossier"} <= declared
    assert manifest.declared_intents("scripts/run_screener.py") is None


def test_unknown_intent_is_refused(tmp_path):
    def mutate(skills):
        for item in skills:
            if item["name"] == "ask_service":
                item["intents"] = ["facts", "ghost"]
    path = _write(tmp_path, mutate)
    with pytest.raises(manifest.ManifestError, match="未知 intent"):
        manifest.validate(path)


def test_unknown_field_is_refused(tmp_path):
    def mutate(skills):
        skills[0]["unexpected"] = True
    path = _write(tmp_path, mutate)
    with pytest.raises(manifest.ManifestError, match="未知字段"):
        manifest.validate(path)


def test_guard_cli_fails_closed_on_an_unknown_entry(capsys):
    assert skill_guard.main(["--entry", "scripts/run_screener.py"]) == 0
    assert skill_guard.main(["--entry", "scripts/nope.py"]) == 2
    assert "不在能力清单" in capsys.readouterr().err


def test_every_wrapper_carries_the_manifest_guard(tmp_path):
    tasks = rs.build_tasks(python=str(tmp_path / "python.exe"),
                           workdir=str(tmp_path / "repo"),
                           wrapper_dir=str(tmp_path / "wrappers"),
                           start_date="2026-12-06")
    by_schedule = {s["schedule"]: s["entry"] for s in manifest.load()}
    for task in tasks:
        text = task.wrapper_text()
        entry = by_schedule[task.name]
        assert "scripts.skill_guard --entry" in text
        assert entry in text
        # 闸在真正的命令之前，但在 log 目录创建之后（guard 自己也重定向到那个日志）
        guard_at = text.index("scripts.skill_guard --entry")
        assert guard_at < text.index(task.wrapper_command)
        mkdir_at = text.find("mkdir")
        if mkdir_at != -1:
            assert mkdir_at < guard_at


def test_build_refuses_a_task_without_a_manifest_entry(monkeypatch, tmp_path):
    real = manifest.entry_for_task

    def fake(task_name, path=None):
        return None if task_name == rs.DIGEST_TASK_NAME else real(task_name, path)

    monkeypatch.setattr(manifest, "entry_for_task", fake)
    with pytest.raises(ValueError, match="without a skill-manifest entry"):
        rs.build_tasks(python=str(tmp_path / "python.exe"),
                       workdir=str(tmp_path / "repo"),
                       wrapper_dir=str(tmp_path / "wrappers"),
                       start_date="2026-12-06")
