# -*- coding: utf-8 -*-
"""Pure public API helpers: pagination, filters, errors, CSV safety."""
from __future__ import annotations

import json

import pytest

from src.research import public_api


def test_paginate_bounds_and_filters():
    rows = [{"name": f"f{i}", "state": "dead" if i % 2 else "live",
             "description": "x"} for i in range(8)]
    page, meta = public_api.paginate(rows, 3, 2)
    assert [r["name"] for r in page] == ["f2", "f3", "f4"]
    assert meta == {"limit": 3, "offset": 2, "total": 8}
    assert public_api.paginate(rows, 1, 99)[0] == []
    with pytest.raises(ValueError):
        public_api.paginate(rows, 0, 0)
    with pytest.raises(ValueError):
        public_api.paginate(rows, 501, 0)
    with pytest.raises(ValueError):
        public_api.paginate(rows, 1, -1)
    assert [r["name"] for r in public_api.filter_factors(
        rows, state="dead")] == ["f1", "f3", "f5", "f7"]


def test_load_catalog_missing_and_error(tmp_path):
    got = public_api.load_catalog(tmp_path, "factors")
    assert got["ok"] is False and got["status"] == "missing"
    (tmp_path / "factor_catalog.json").write_text("{bad", encoding="utf-8")
    assert public_api.load_catalog(tmp_path, "factors")["status"] == "error"
    (tmp_path / "factor_catalog.json").write_text(json.dumps({
        "status": "error", "reason": "x"}), encoding="utf-8")
    got = public_api.load_catalog(tmp_path, "factors")
    assert got["ok"] is False and got["error"] == "catalog_error"
    (tmp_path / "factor_catalog.json").write_text(json.dumps({
        "status": "missing", "count": 0}), encoding="utf-8")
    got = public_api.load_catalog(tmp_path, "factors")
    assert got["ok"] is False and got["error"] == "catalog_missing"


def test_csv_guard_preserves_numbers_and_prefixes_strings():
    rows = [{"name": "=cmd", "state": "-0.02", "direction": "+x",
             "unit": "@x", "available_since": "2020-01-01",
             "in_library": True, "in_registry": False,
             "description": "a,b\nc"}]
    body, n = public_api.csv_bytes("factors", rows)
    assert n == 1
    text = body.decode("utf-8-sig")
    assert "'=cmd" in text
    assert "'+x" in text
    assert "'@x" in text
    assert "'-0.02" in text  # string cells are guarded
    assert "a,b" in text
    assert text.startswith("name,state")


def test_csv_negative_float_is_not_modified():
    rows = [{"name": "ret", "state": "dead", "direction": "high",
             "unit": "ratio", "available_since": "2020-01-01",
             "in_library": True, "in_registry": True,
             "description": -0.02}]
    body, _ = public_api.csv_bytes("factors", rows)
    assert "-0.02" in body.decode("utf-8-sig")


def test_selection_and_forecast_loaders(tmp_path):
    panel = tmp_path / "research" / "panel"
    panel.mkdir(parents=True)
    (panel / "selection.json").write_text(json.dumps({
        "as_of": "2026-12-07", "status": "ok",
        "rows": [{"symbol": "A", "score": 1, "close": 2, "industry": "x"}]}),
        encoding="utf-8")
    assert public_api.load_selection(panel)["ok"] is True
    assert public_api.load_selection(panel, "2026-12-07")["status"] == "missing"
    assert public_api.load_selection(panel, "bad")["error"] == "bad_date"
    forecast_root = tmp_path / "forecast"
    forecast_root.mkdir()
    (forecast_root / "2026-12-07.h1.json").write_text(json.dumps({
        "as_of": "2026-12-07", "meta": {"horizon": 1},
        "rows": [{"symbol": "A", "direction": "up", "p_up": 0.6}]}),
        encoding="utf-8")
    got = public_api.load_forecast(panel, 1)
    assert got["ok"] is True
    assert public_api.forecast_rows(got["catalog"])[0]["symbol"] == "A"
    assert public_api.load_forecast(panel, 10)["error"] == "bad_horizon"


def test_paper_trade_rows_only_requested_account():
    account = {"trades": [{"executed_at": "2026-12-08", "symbol": "A",
                           "direction": "BUY", "quantity": 1, "price": 2,
                           "amount": 2, "total_cost": 2}]}
    rows = public_api.paper_trade_rows(account)
    assert rows[0]["symbol"] == "A"
    assert public_api.paper_trade_rows(None) == []


def test_load_scorecard_missing_and_invalid(tmp_path):
    panel = tmp_path / "logs" / "research" / "panel"
    panel.mkdir(parents=True)
    got = public_api.load_scorecard(panel)
    assert got["ok"] is False and got["error"] == "scorecard_missing"
    score = panel.parent.parent / "forecast" / "scorecard"
    score.mkdir(parents=True)
    (score / "latest.json").write_text("{", encoding="utf-8")
    got = public_api.load_scorecard(panel)
    assert got["ok"] is False and got["error"] == "scorecard_invalid"
    (score / "latest.json").write_text('{"as_of":"x","horizons":{"5":{"status":"fail"}}}',
                                       encoding="utf-8")
    got = public_api.load_scorecard(panel)
    assert got["ok"] is True and got["horizons"]["5"]["status"] == "fail"


def test_load_scorecard_accepts_bundle_layout(tmp_path):
    panel = tmp_path / "app" / "panel"
    panel.mkdir(parents=True)
    score = panel.parent / "forecast" / "scorecard"
    score.mkdir(parents=True)
    (score / "latest.json").write_text(
        '{"as_of":"2026-12-08","horizons":{"5":{"status":"fail"}}}',
        encoding="utf-8")
    got = public_api.load_scorecard(panel)
    assert got["ok"] is True
    assert got["horizons"]["5"]["status"] == "fail"


def test_load_selection_accepts_bundle_layout(tmp_path):
    panel = tmp_path / "app" / "panel"
    panel.mkdir(parents=True)
    sel = panel.parent / "selection"
    sel.mkdir(parents=True)
    (sel / "2026-12-07.json").write_text(
        json.dumps({"as_of": "2026-12-07", "rows": [{"symbol": "A"}]}),
        encoding="utf-8")
    got = public_api.load_selection(panel, "2026-12-07")
    assert got["ok"] is True
    assert got["catalog"]["rows"][0]["symbol"] == "A"
