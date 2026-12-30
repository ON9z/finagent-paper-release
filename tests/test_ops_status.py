# -*- coding: utf-8 -*-
"""Read-only ops snapshot: status/age/allocation are surfaced, not masked."""
from __future__ import annotations

import json
from pathlib import Path

from scripts import ops_status


def test_snapshot_reports_stale_gate_and_no_eligible(tmp_path):
    panel = tmp_path / "panel"
    panel.mkdir()
    (panel / "ops.json").write_text(json.dumps({
        "digest": "alert", "failed": ["drawdown_7d"], "warned": []}))
    (panel / "risk_gate.json").write_text(json.dumps({
        "as_of": "2026-12-04",
        "risk_gate": {"mode": "shadow", "ok": True, "reasons": []}}))
    (panel / "strategy_allocation.json").write_text(json.dumps({
        "status": "no_eligible", "reason": "no_strategy_accounts",
        "weights": {}}))
    out = ops_status.build_status(root=tmp_path, as_of="2026-12-07")
    assert out["digest"]["status"] == "alert"
    assert out["risk_gate"]["age_days"] == 3
    assert out["allocator"]["status"] == "no_eligible"
    assert out["allocator"]["reason"] == "no_strategy_accounts"
    assert "digest_alert" in out["alerts"]


def test_snapshot_is_read_only(tmp_path):
    before = sorted(p.name for p in tmp_path.rglob("*"))
    ops_status.build_status(root=tmp_path, as_of="2026-12-07")
    after = sorted(p.name for p in tmp_path.rglob("*"))
    assert before == after
