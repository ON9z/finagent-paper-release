# -*- coding: utf-8 -*-
"""Beta snapshot aggregates read-only status without inventing values."""
from __future__ import annotations

import json

from scripts import beta_snapshot


def _write(panel, name, payload):
    panel.mkdir(parents=True, exist_ok=True)
    (panel / name).write_text(json.dumps(payload), encoding="utf-8")


def test_beta_snapshot_exposes_status_and_missing(tmp_path):
    panel = tmp_path / "panel"
    _write(panel, "daily_digest.json", {
        "status": "alert", "failed": ["forecast_scorecard"], "warned": []})
    _write(panel, "strategy_allocation.json", {
        "status": "no_eligible", "reason": "no_eligible", "weights": {}})
    _write(panel, "validated3f_selection.json", {
        "ok": True, "coverage": 0.3, "top10": ["A"]})
    out = beta_snapshot.build(panel=panel)
    assert out["digest"]["status"] == "alert"
    assert out["allocator"]["status"] == "no_eligible"
    assert out["validated3f"]["top10"] == ["A"]
    assert "not investment advice" in out["disclaimer"]
    assert set(out) >= {"digest", "selection", "validated3f", "paper",
                        "strategy", "allocator", "risk_gate", "data"}


def test_beta_snapshot_missing_files_is_empty_not_ok(tmp_path):
    out = beta_snapshot.build(panel=tmp_path / "empty")
    assert out["digest"]["status"] is None
    assert out["allocator"]["status"] is None
    assert out["paper"]["accounts"] is None
    assert out["paper_status"] == "unknown"
    assert "C:\\" not in json.dumps(out)


def test_beta_snapshot_catalogs_and_paper_status(tmp_path):
    panel = tmp_path / "panel"
    _write(panel, "paper_catalog.json", {
        "status": "ok", "count": 2, "paper_status": "pending",
        "generated_at": "2026-12-08T00:00:00+00:00"})
    _write(panel, "factor_catalog.json", {
        "status": "ok", "count": 63,
        "generated_at": "2026-12-08T00:00:00+00:00"})
    out = beta_snapshot.build(panel=panel)
    assert out["paper_status"] == "pending"
    assert out["paper"]["paper_status"] == "pending"
    assert out["catalogs"]["paper"]["count"] == 2
    assert out["catalogs"]["factor"]["count"] == 63
    assert out["data"] == {"dataset": "local dataset",
                           "note": "as_of fields are the authoritative freshness markers"}
