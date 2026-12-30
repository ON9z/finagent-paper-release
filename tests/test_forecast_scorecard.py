# -*- coding: utf-8 -*-
"""Forecast scorecard: negative skill fails on one date; positive needs sample."""
from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.forecast import scorecard as sc


def _forecast(fdir: Path, day: str, horizon: int = 5):
    fdir.mkdir(parents=True, exist_ok=True)
    (fdir / f"{day}.json").write_text(
        json.dumps({"meta": {"horizon": horizon}}), encoding="utf-8")


def _fake(metrics_by_day):
    def fake(day, **kwargs):
        metrics = metrics_by_day.get(day)
        if metrics == "pending":
            return {"status": "pending", "reason": "future_dates_missing"}
        return {"status": "ok", "metrics": metrics}
    return fake


def test_one_negative_matured_date_fails(tmp_path, monkeypatch):
    fdir = tmp_path / "forecast"
    _forecast(fdir, "2026-11-19")
    monkeypatch.setattr(sc.score_mod, "score_forecast", _fake({
        "2026-11-19": {"n": 50, "brier": 0.5835, "brier_skill": -6.928,
                       "quantile_coverage": 0.82, "event_precision": None}}))
    out = sc.build_scorecard(fdir, "unused", as_of="2026-12-07", dry_run=True)
    h = out["horizons"]["5"]
    assert out["status"] == "fail" and h["status"] == "fail"
    assert h["bss_min_of_dates"] == -6.928
    assert h["event_signal"] == "none"


def test_positive_skill_needs_three_dates(tmp_path, monkeypatch):
    fdir = tmp_path / "forecast"
    days = ["2026-11-01", "2026-11-08", "2026-11-15"]
    for day in days:
        _forecast(fdir, day)
    monkeypatch.setattr(sc.score_mod, "score_forecast", _fake({
        day: {"n": 40, "brier": 0.2, "brier_skill": 0.1,
              "quantile_coverage": 0.82, "event_precision": 0.5}
        for day in days}))
    out = sc.build_scorecard(fdir, "unused", as_of="2026-12-07", dry_run=True)
    assert out["status"] == "ok"
    assert out["horizons"]["5"]["event_signal"] == "defined"


def test_pending_only_is_warn(tmp_path, monkeypatch):
    fdir = tmp_path / "forecast"
    _forecast(fdir, "2026-11-27")
    monkeypatch.setattr(sc.score_mod, "score_forecast", _fake({
        "2026-11-27": "pending"}))
    out = sc.build_scorecard(fdir, "unused", as_of="2026-12-07", dry_run=True)
    assert out["status"] == "warn"
    assert out["horizons"]["5"]["pending_dates"] == ["2026-11-27"]


def test_tagged_horizon_files_are_scored_separately(tmp_path, monkeypatch):
    fdir = tmp_path / "forecast"
    fdir.mkdir(parents=True)
    (fdir / "2026-12-07.json").write_text(json.dumps({"meta": {"horizon": 5}}))
    (fdir / "2026-12-07.h1.json").write_text(json.dumps({"meta": {"horizon": 1}}))
    (fdir / "2026-12-07.h20.json").write_text(json.dumps({"meta": {"horizon": 20}}))
    seen = []
    def fake(day, **kwargs):
        seen.append((day, kwargs.get("filename"), kwargs.get("horizon")))
        return {"status": "pending", "reason": "future_dates_missing"}
    monkeypatch.setattr(sc.score_mod, "score_forecast", fake)
    out = sc.build_scorecard(fdir, "unused", as_of="2026-12-07", dry_run=True)
    assert set(out["horizons"]) == {"1", "5", "20"}
    assert {s[1] for s in seen} == {
        "2026-12-07.json", "2026-12-07.h1.json", "2026-12-07.h20.json"}


def test_no_files_is_empty_not_ok(tmp_path):
    out = sc.build_scorecard(tmp_path / "forecast", "unused",
                             as_of="2026-12-07", dry_run=True)
    assert out["status"] == "warn" and out["horizons"] == {}
    assert out["forecast_files"] == []


def test_horizons_are_not_pooled(tmp_path, monkeypatch):
    fdir = tmp_path / "forecast"
    _forecast(fdir, "2026-11-01", horizon=5)
    _forecast(fdir, "2026-11-02", horizon=10)
    monkeypatch.setattr(sc.score_mod, "score_forecast", _fake({
        "2026-11-01": {"n": 40, "brier": 0.2, "brier_skill": 0.1,
                       "quantile_coverage": 0.82},
        "2026-11-02": {"n": 40, "brier": 0.4, "brier_skill": -0.2,
                       "quantile_coverage": 0.82}}))
    out = sc.build_scorecard(fdir, "unused", as_of="2026-12-07", dry_run=True)
    assert set(out["horizons"]) == {"5", "10"}
    assert out["horizons"]["5"]["status"] != out["horizons"]["10"]["status"]
