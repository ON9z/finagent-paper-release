# -*- coding: utf-8 -*-
"""Strategy draft: range checks only, honest shape, no backtest claims."""
from __future__ import annotations

from src.research import spec_draft as sd

ALLOWED = {"size", "idio_vol", "analyst_upside"}


def test_default_weight_follows_direction():
    spec = sd.build_draft([
        {"name": "size", "direction": "low"},
        {"name": "analyst_upside", "direction": "high"},
        {"name": "idio_vol"},
    ])
    weights = [t["weight"] for t in spec["score"]["terms"]]
    assert weights == [-1.0, 1.0, 1.0]
    assert spec["spec_version"] == 2
    assert spec["portfolio"]["top_k"] == 20
    assert spec["execution"]["lot"] == 100
    assert sd.check_draft(spec, allowed_factors=ALLOWED) == []


def test_check_draft_range_errors():
    ok = sd.build_draft([{"name": "size", "weight": 1.0}])
    assert sd.check_draft(ok, allowed_factors=ALLOWED) == []
    bad = dict(ok)
    bad["score"] = {"terms": [{"factor": "nope", "weight": 0,
                               "transform": "z"}]}
    errors = sd.check_draft(bad, allowed_factors=ALLOWED)
    assert any(e.startswith("unknown_factor") for e in errors)
    assert any(e.startswith("weight_range") for e in errors)
    assert "weights_sum_zero" in errors

    big = sd.build_draft([{"name": "size", "weight": 4.0}])
    assert any(e.startswith("weight_range") for e in
               sd.check_draft(big, allowed_factors=ALLOWED))

    over = sd.build_draft([{"name": "size", "weight": 1.0}], top_k=201)
    assert "top_k" in sd.check_draft(over, allowed_factors=ALLOWED)

    slow = sd.build_draft([{"name": "size", "weight": 1.0}],
                          rebalance_days=61)
    assert "rebalance_days" in sd.check_draft(slow, allowed_factors=ALLOWED)

    many = sd.build_draft([{"name": "size", "weight": 1.0}
                           for _ in range(sd.MAX_TERMS + 1)])
    assert any(e.startswith("terms_count") for e in
               sd.check_draft(many, allowed_factors=ALLOWED))

    dates = sd.build_draft([{"name": "size", "weight": 1.0}],
                           start="2024-06-28", end="2023-03-01")
    assert "date:start_after_end" in sd.check_draft(
        dates, allowed_factors=ALLOWED)


def test_unknown_weighting_and_benchmark_rejected():
    spec = sd.build_draft([{"name": "size", "weight": 1.0}],
                          weighting="magic")
    assert "weighting" in sd.check_draft(spec, allowed_factors=ALLOWED)
    spec = sd.build_draft([{"name": "size", "weight": 1.0}])
    spec["benchmark"] = "spx"
    assert "benchmark" in sd.check_draft(spec, allowed_factors=ALLOWED)
