# -*- coding: utf-8 -*-
"""HF static site carries only sanitized derived snapshots."""
from __future__ import annotations

import json
from pathlib import Path

from scripts import build_static_site


def _write(panel: Path, name: str, payload: dict) -> None:
    panel.mkdir(parents=True, exist_ok=True)
    (panel / name).write_text(json.dumps(payload), encoding="utf-8")


def _panel(tmp_path: Path) -> Path:
    panel = tmp_path / "panel"
    _write(panel, "beta.json", {
        "generated_at": "2026-12-08T00:00:00+00:00",
        "paper_status": "pending", "digest": {"status": "alert"},
        "catalogs": {"factor": {"status": "ok", "count": 1}}})
    _write(panel, "factor_catalog.json", {
        "status": "ok", "count": 1, "live_count": 0,
        "as_of": "2026-12-07", "generated_at": "2026-12-08T00:00:00+00:00",
        "factors": [{"name": "<script>", "state": "dead", "direction": "high",
                     "unit": "ratio", "available_since": "2020-01-01",
                     "in_library": True, "in_registry": True,
                     "description": "=cmd D:/secret/path"}]})
    _write(panel, "strategy_catalog.json", {
        "status": "ok", "count": 1, "as_of": "2026-12-07",
        "generated_at": "2026-12-08T00:00:00+00:00",
        "strategies": [{"name": "s", "latest_version": 1, "versions": [{
            "name": "s", "version": 1, "latest": True, "state": "validated",
            "verdict": "WEAK_PASS", "paper_ready": True,
            "paper_block_reason": None, "spec_error": None,
            "metrics": {"dsr": 0.9, "pbo": 0.2}}]}]})
    _write(panel, "experiment_catalog.json", {
        "status": "ok", "count": 1, "as_of": "2026-12-07",
        "generated_at": "2026-12-08T00:00:00+00:00",
        "experiments": [{"experiment_id": "e1", "verdict": "FAIL",
                         "mechanism_family": "m", "data_start": "2023-01-01",
                         "data_end": "2024-01-01", "created_at": "x",
                         "metrics": {"rank_ic": -0.1}}]})
    _write(panel, "paper_catalog.json", {
        "status": "ok", "count": 1, "paper_status": "pending",
        "as_of": "2026-12-07", "generated_at": "2026-12-08T00:00:00+00:00",
        "accounts": {"acct": {
            "as_of": "2026-12-07", "nav": 1.0, "cash": 1.0,
            "risk": {"var95": None},
            "counts": {"positions": 0, "trades": 0},
            "positions": [{"symbol": "A"}],
            "trades": [{"symbol": "A", "decision_id": "d"}]}}})
    _write(panel, "selection.json", {
        "as_of": "2026-12-07", "status": "ok", "coverage": 0.3,
        "rows": [{"symbol": "A", "score": 1, "close": 2, "industry": "x"}]})
    _write(panel, "validated3f_selection.json", {
        "as_of": "2026-12-07", "ok": True, "top10": ["A"],
        "coverage": 0.3, "term_coverage": {}, "analyst_report_max_date": "x"})
    _write(panel, "forecast.json", {
        "as_of": "2026-12-07", "meta": {"horizon": 5},
        "rows": [{"symbol": "A", "direction": "up", "p_up": 0.6,
                  "q10": -0.1, "q50": 0.0, "q90": 0.1, "confidence": 0.6}]})
    _write(panel, "forecast_scores.json", {
        "status": "ok", "metrics": {"brier": 0.2, "brier_skill": -1.0,
                                    "direction_hit_rate": 0.5, "n": 10}})
    return panel


def test_static_site_is_sanitized(tmp_path):
    out = tmp_path / "site"
    summary = build_static_site.build(panel=_panel(tmp_path), out=out)
    assert summary["bytes"] < 10 * 1024 * 1024
    assert "index.html" in summary["files"]
    assert "README.md" in summary["files"]
    text = "\n".join((out / name).read_text(encoding="utf-8")
                     for name in ("index.html", "factors.html",
                                  "strategies.html", "paper.html",
                                  "about.html"))
    assert "数据截至" in text and "生成时间" in text
    assert "C:\\" not in text and "D:/secret" not in text
    assert "8888" not in text and "0.0.0.0" not in text
    assert "&lt;script&gt;" in text
    factor = json.loads((out / "data" / "factor_catalog.json").read_text())
    assert factor["factors"][0]["description"].find("D:/") == -1
    paper = json.loads((out / "data" / "paper_catalog.json").read_text())
    account = paper["accounts"]["acct"]
    assert "trades" not in account and "positions" not in account
    assert "'=cmd" in (out / "data" / "factors.csv").read_text(
        encoding="utf-8-sig")
    assert "spec" not in (out / "data" / "strategy_catalog.json").read_text()

    for name in ("index", "factors", "strategies", "paper", "notebooks", "about"):
        zh = (out / f"{name}.html").read_text(encoding="utf-8")
        en = (out / f"{name}.en.html").read_text(encoding="utf-8")
        assert '<html lang="zh-CN">' in zh
        assert '<html lang="en">' in en
        for page in (zh, en):
            assert "<script" not in page
            assert "style=" not in page
            assert "http://" not in page and "https://" not in page
    assert "index.en.html" in (out / "index.html").read_text(encoding="utf-8")
    assert "index.html" in (out / "index.en.html").read_text(encoding="utf-8")
    assert "factors.en.html" in (out / "factors.html").read_text(encoding="utf-8")
    assert "factors.html" in (out / "factors.en.html").read_text(encoding="utf-8")


def test_static_site_has_no_chat_or_realtime(tmp_path):
    out = tmp_path / "site"
    build_static_site.build(panel=_panel(tmp_path), out=out)
    for name in ("chat", "realtime", "forecast", "backtests", "selection",
                 "builder", "experiments", "settings", "status"):
        assert not (out / f"{name}.html").exists()
        assert not (out / f"{name}.en.html").exists()
    for name in ("index", "factors", "strategies", "paper", "notebooks",
                 "about"):
        page = (out / f"{name}.html").read_text(encoding="utf-8")
        assert "realtime.html" not in page
        assert "/forecast" not in page
        assert "/builder" not in page
        assert "/selection" not in page
        assert "/settings" not in page
        assert "/backtests" not in page
        assert "/status" not in page
        assert "/experiments" not in page
        assert 'href="/realtime"' not in page
        assert "/static/app.js" not in page
