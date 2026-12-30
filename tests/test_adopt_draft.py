# -*- coding: utf-8 -*-
"""Adopting a public draft: plan-only by default, no silent writes."""
from __future__ import annotations

import pytest

from scripts import adopt_draft

SPEC = {
    "spec_version": 2, "universe": "main", "start": "2023-03-01",
    "end": "2024-06-28", "benchmark": "000300",
    "score": {"terms": [{"factor": "size", "params": {}, "transform": "z",
                         "weight": -1.0}],
              "winsor": [0.01, 0.99], "nan_policy": "drop"},
    "portfolio": {"top_k": 20, "weighting": "score", "rebalance_days": 5,
                  "max_weight": 0.1, "industry_cap": 0.3, "cov_window": 60},
    "regime": None,
    "risk": {"stop_loss_pct": None, "trailing_pct": None,
             "time_stop_days": None, "cash_floor": 0.0},
    "execution": {"signal_lag_days": 1, "fill": "next_open", "lot": 100,
                  "max_participation": 0.05},
}


def test_plan_binds_hash_and_defaults():
    payload = adopt_draft.plan(SPEC, "demo_strategy", "小市值")
    assert payload["spec_hash"]
    draft = payload["protocol_draft"]
    assert draft["implemented_by"] == {"kind": "spec",
                                       "hash": payload["spec_hash"]}
    assert draft["family"] == "demo_strategy"
    assert draft["folds"]["min_test_folds"] == 3
    assert draft["universe"] == "main"


def test_dry_run_does_not_write(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(tmp_path / "research"))
    payload = adopt_draft.plan(SPEC, "demo_strategy", "小市值")
    result = adopt_draft.adopt(payload, confirm=False)
    assert result["ok"] is True and result["dry_run"] is True
    assert not (tmp_path / "research").exists()


def test_invalid_spec_rejected():
    bad = dict(SPEC)
    bad["spec_version"] = 99
    with pytest.raises(Exception):
        adopt_draft.plan(bad, "x", "y")
