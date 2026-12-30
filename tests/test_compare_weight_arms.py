# -*- coding: utf-8 -*-
"""Weight-arm NAV sensitivity: three finite arms, basket default unchanged."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts import compare_weight_arms as cmp  # noqa: E402
from src.portfolio import basket  # noqa: E402
from tests.test_run_strategy_backtest import _DATES, _mk_market_db, _spec_doc  # noqa: E402


def test_three_arms_produce_finite_nav_stats(tmp_path):
    market = _mk_market_db(tmp_path / "market.db")
    start = _DATES[0].strftime("%Y-%m-%d")
    end = _DATES[300].strftime("%Y-%m-%d")
    spec = _spec_doc(start, end)
    out = cmp.compare(spec, start=start, end=end, db_path=str(market),
                      out_root=tmp_path / "arms")
    assert [r["weighting"] for r in out["arms"]] == ["equal", "score", "vol_inv"]
    assert len({r["spec_hash"] for r in out["arms"]}) == 3
    navs = {round(r["stats"]["final_nav"], 2) for r in out["arms"]}
    assert len(navs) == 3
    assert out["identical_stats"] == []
    for arm in out["arms"]:
        stats = arm["stats"]
        assert stats["n_days"] > 100
        assert stats["max_drawdown"] <= 0.0
        assert stats["final_nav"] > 0
    assert "not independent trials" in out["disclaimer"]
    assert basket.DEFAULT_CONFIG["weighting"] == "equal"
    assert (tmp_path / "arms" / "panel" / "weight_arms.json").is_file()
