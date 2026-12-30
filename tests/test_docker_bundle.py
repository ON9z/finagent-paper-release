# -*- coding: utf-8 -*-
"""The ModelScope Docker bundle is minimal and carries no credentials."""
from __future__ import annotations

import json

from scripts import build_docker_bundle


def test_docker_bundle_contains_only_runtime_and_panel(tmp_path):
    panel = tmp_path / "panel"
    panel.mkdir()
    (panel / "beta.json").write_text(
        json.dumps({"generated_at": "x", "paper_status": "pending"}),
        encoding="utf-8")
    for name in ("factor_catalog.json", "strategy_catalog.json",
                 "paper_catalog.json", "realtime.json"):
        (panel / name).write_text(json.dumps({"status": "ok", "count": 0}),
                                  encoding="utf-8")
    scorecard = tmp_path / "forecast" / "scorecard" / "latest.json"
    scorecard.parent.mkdir(parents=True)
    scorecard.write_text(json.dumps({"as_of": "2026-12-08", "horizons": {}}),
                         encoding="utf-8")
    (tmp_path / "forecast" / "2026-12-07.h1.json").write_text(
        json.dumps({"as_of": "2026-12-07", "meta": {"horizon": 1},
                    "rows": []}), encoding="utf-8")
    (tmp_path / "forecast" / "2026-12-07.h20.json").write_text(
        json.dumps({"as_of": "2026-12-07", "meta": {"horizon": 20},
                    "rows": []}), encoding="utf-8")
    out = tmp_path / "bundle"
    summary = build_docker_bundle.build(
        out=out, panel=panel, scorecard=scorecard,
        forecast_dir=tmp_path / "forecast")
    assert (out / "Dockerfile").is_file()
    assert (out / "ms_deploy.json").is_file()
    assert (out / "app" / "scripts" / "beta_gateway.py").is_file()
    assert (out / "app" / "src" / "research" / "public_api.py").is_file()
    assert (out / "app" / "src" / "research" / "ui_kit.py").is_file()
    assert (out / "app" / "src" / "research" / "ui_presenters.py").is_file()
    assert (out / "app" / "src" / "research" / "catalog_qa.py").is_file()
    assert (out / "app" / "src" / "research" / "spec_draft.py").is_file()
    assert (out / "app" / "panel" / "realtime.json").is_file()
    assert (out / "app" / "forecast" / "scorecard" / "latest.json").is_file()
    assert summary["scorecard"] is True
    assert (out / "app" / "forecast" / "2026-12-07.h1.json").is_file()
    assert (out / "app" / "forecast" / "2026-12-07.h20.json").is_file()
    assert sorted(summary["forecast_files"]) == ["2026-12-07.h1.json",
                                                 "2026-12-07.h20.json"]
    assert (out / "docker.yaml").is_file()
    deploy = json.loads((out / "ms_deploy.json").read_text(encoding="utf-8"))
    assert deploy == {
        "sdk_type": "docker",
        "resource_configuration": "platform/2v-cpu-16g-mem",
        "port": 7860}
    dockerfile = (out / "Dockerfile").read_text(encoding="utf-8")
    assert "0.0.0.0" in dockerfile and "7860" in dockerfile
    assert "--from-env" in dockerfile and "--allow-public-bind" in dockerfile
    import json as _json
    import re
    cmd = re.sub(r"\\\s*\n\s*", "",
                 dockerfile.split("\nCMD ", 1)[1]).strip()
    assert _json.loads(cmd)[0] == "python"
    assert "--panel" in _json.loads(cmd)
    assert summary["bytes"] < 2 * 1024 * 1024
    text = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                     for p in out.rglob("*") if p.is_file())
    assert "market_data.db" not in text
    assert "FINAGENT_BETA_SECRET=" not in text
    assert not (out / "app" / "config").exists()
    assert not list(out.rglob("*.secret"))
    import subprocess
    import sys
    proc = subprocess.run(
        [sys.executable, "-c", "import scripts.beta_gateway"],
        cwd=out / "app", capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr


def test_bundle_refuses_to_ship_llm_key(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setenv("FINAGENT_LLM_API_KEY", "sk-leak-test-value")
    panel = tmp_path / "panel"
    panel.mkdir()
    (panel / "beta.json").write_text(
        json.dumps({"generated_at": "x", "paper_status": "pending",
                    "note": "sk-leak-test-value"}), encoding="utf-8")
    out = tmp_path / "bundle"
    with pytest.raises(RuntimeError):
        build_docker_bundle.build(out=out, panel=panel)
    assert not out.exists()
