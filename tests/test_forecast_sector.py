# -*- coding: utf-8 -*-
"""Sector aggregation: group by industry, skip unknown/short groups."""
from __future__ import annotations

from src.forecast.sector import build_sector_forecast


def _row(ind, p, q50, vol):
    return {"features": {"industry": ind}, "p_up": p, "q50": q50,
            "vol_pred": vol}


def test_aggregates_and_skips_short_groups():
    rows = [
        _row("银行", 0.6, 0.01, 0.1), _row("银行", 0.8, 0.02, 0.2),
        _row("银行", 0.4, 0.00, 0.3),
        _row("计算机", 0.7, 0.03, 0.4), _row("计算机", 0.9, 0.04, 0.5),
        _row("unknown", 0.9, 0.9, 0.9),
    ]
    out = build_sector_forecast(rows, as_of="2026-12-07", min_members=3)
    assert out["status"] == "ok"
    assert {s["industry"] for s in out["sectors"]} == {"银行"}
    bank = out["sectors"][0]
    assert bank["n_members"] == 3
    assert abs(bank["p_up_mean"] - 0.6) < 1e-12
    assert abs(bank["breadth_up"] - 2 / 3) < 1e-12
    assert abs(bank["q50_mean"] - 0.01) < 1e-12


def test_empty_is_no_data():
    assert build_sector_forecast([], as_of="2026-12-07")["status"] == "no_data"
