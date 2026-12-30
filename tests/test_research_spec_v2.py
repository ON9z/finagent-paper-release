# -*- coding: utf-8 -*-
"""spec v2 / engine v2：raw 选股与 selected winsor 的判据。

v1 的黄金哈希必须逐字不变；v2 必须证明：
- 横截面 winsor 把 top 20 裁成同一个值时，选股仍按 raw 分数的真实顺序；
- score 权重在选中集合内保住离散度（不是 20 个 0.05）；
- risk_parity 不可算时等权 + 原因可见；
- v2 未知键仍拒绝。
"""
from __future__ import annotations

import pandas as pd
import pytest

from src.research.spec import SpecInvalid, canonical_hash, validate_spec
from src.research.strategy_engine import (
    _limit_prices_v2,
    _new_listing_in_panel,
    _targets,
    _targets_v2,
    run_spec,
)
from tests.test_research_strategy_engine import _spec, _simple_panel

_V1_HASH = "bbea4f1799a23d565300d00726b02ead8a0e0538caba6a15ac2242edae77c577"


def _v2(**over) -> dict:
    s = _spec(**over)
    s["spec_version"] = 2
    s["portfolio"] = {**s["portfolio"], "cov_window": 60}
    s["execution"] = {**s["execution"], "max_participation": 0.05}
    return s


def _frame(n=40):
    return pd.DataFrame({"industry": ["bank"] * n,
                         "open": [10.0] * n,
                         "close": [10.0] * n},
                        index=[f"{i:06d}" for i in range(n)])


def _rows(n=40):
    """raw 分数随 symbol 升序递增；display 模拟横截面 99% 裁剪后的同一个值。

    这样 raw top 20 = 000020..000039，旧字母序 top 20 = 000000..000019，
    两条路径的选中集合不重合。
    """
    syms = [f"{i:06d}" for i in range(n)]
    raw = pd.Series({s: float(i) for i, s in enumerate(syms)})
    display = pd.Series({s: 1.0 for s in syms})
    return raw, display, syms, syms


def test_v1_canonical_hash_is_byte_identical():
    assert canonical_hash(_spec()) == _V1_HASH
    norm = validate_spec(_spec())
    assert norm["spec_version"] == 1
    assert "cov_window" not in norm["portfolio"]
    assert "max_participation" not in norm["execution"]


def test_v2_normalizes_new_keys_but_keeps_v1_untouched():
    norm = validate_spec(_v2())
    assert norm["spec_version"] == 2
    assert norm["portfolio"]["cov_window"] == 60
    assert norm["execution"]["max_participation"] == 0.05
    assert canonical_hash(_v2()) != _V1_HASH


def test_v2_selection_uses_raw_scores_not_symbol_order():
    raw, display, syms, _ = _rows()
    spec = validate_spec(_v2(portfolio={**_v2()["portfolio"], "top_k": 20,
                                        "weighting": "score"}))
    weights, reason = _targets_v2(raw, display, _frame(), spec, None, None)
    # raw top 20 = 000020..000039；旧路径（display 全并列）会选字母序前 20。
    assert len(weights) == 20
    assert set(weights) == set(syms[-20:])
    assert "000039" in weights
    assert reason == ""


def test_v1_still_selects_from_winsorized_display():
    raw, display, syms, _ = _rows()
    spec = validate_spec(_spec(portfolio={**_spec()["portfolio"], "top_k": 20,
                                          "weighting": "equal"}))
    weights = _targets(display, _frame(), spec, None)
    # v1 旧行为：display 全 1.0，同分按 symbol 升序
    assert set(weights) == set(syms[:20])
    assert all(abs(w - 0.05) < 1e-12 for w in weights.values())


def test_v2_score_weights_keep_dispersion_inside_selected_set():
    # 取 raw 最高的 20 个，但把最高分放在 000039（否则又被字母序掩盖）
    syms = [f"{i:06d}" for i in range(40)]
    raw = pd.Series({s: (float(i) if i < 39 else 100.0)
                     for i, s in enumerate(syms)})
    display = pd.Series({s: 1.0 for s in syms})
    spec = validate_spec(_v2(portfolio={**_v2()["portfolio"], "top_k": 20,
                                        "weighting": "score"}))
    weights, reason = _targets_v2(raw, display, _frame(), spec, None, None)
    assert "000039" in weights
    assert weights["000039"] == max(weights.values())
    assert len({round(v, 12) for v in weights.values()}) >= 3
    assert reason == ""


def test_v2_risk_parity_falls_back_with_visible_reason():
    raw, display, _, _ = _rows()
    spec = validate_spec(_v2(portfolio={**_v2()["portfolio"], "top_k": 20,
                                        "weighting": "risk_parity"}))
    weights, reason = _targets_v2(raw, display, _frame(), spec, None, None)
    assert reason == "no_returns"
    assert all(abs(w - 0.05) < 1e-12 for w in weights.values())


def test_v2_run_spec_dispatches_to_v2_meta():
    dates = ["2024-01-02", "2024-01-03", "2024-01-04",
             "2024-01-05", "2024-01-08"]
    syms = [f"{i:06d}" for i in range(10)]
    panel = _simple_panel(dates, syms)
    scores = pd.DataFrame(
        [[float(i) for i in range(10)] for _ in dates],
        index=pd.to_datetime(dates), columns=syms)
    spec = validate_spec(_v2(portfolio={**_v2()["portfolio"], "top_k": 3,
                                        "rebalance_days": 1, "max_weight": 1.0,
                                        "industry_cap": 1.0}))
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000)
    assert out["meta"]["spec_version"] == 2
    assert out["meta"]["selection_score"] == "raw"
    assert out["meta"]["weight_winsor_scope"] == "selected"
    # 首个调仓日的持仓应来自 raw top 3（000007..000009），不是字母序前 3
    first = out["holdings"][out["holdings"]["date"] == pd.Timestamp(dates[1])]
    assert set(first["symbol"]) == {"000007", "000008", "000009"}


def test_v2_capacity_caps_fill_and_is_visible():
    dates = ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"]
    panel = _simple_panel(dates, ["000001"])
    panel.loc[:, "volume"] = 1_000  # 5% = 50 股 < 一手 100 ⇒ 无法成交
    scores = pd.DataFrame([[1.0] for _ in dates],
                          index=pd.to_datetime(dates), columns=["000001"])
    spec = validate_spec(_v2(portfolio={**_v2()["portfolio"], "top_k": 1,
                                        "rebalance_days": 1, "max_weight": 1.0,
                                        "industry_cap": 1.0}))
    out = run_spec(panel, spec, score_override=scores,
                   initial_capital=100_000)
    assert out["meta"]["blocked"]["capacity"] > 0
    assert out["trades"].empty


def test_v2_capacity_partial_fill_records_intended_and_filled():
    dates = ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"]
    panel = _simple_panel(dates, ["000001"])
    panel.loc[:, "volume"] = 10_000  # 5% = 500 股
    scores = pd.DataFrame([[1.0] for _ in dates],
                          index=pd.to_datetime(dates), columns=["000001"])
    spec = validate_spec(_v2(portfolio={**_v2()["portfolio"], "top_k": 1,
                                        "rebalance_days": 1, "max_weight": 1.0,
                                        "industry_cap": 1.0}))
    out = run_spec(panel, spec, score_override=scores,
                   initial_capital=1_000_000)
    buys = out["trades"][out["trades"]["direction"] == "BUY"]
    assert not buys.empty
    assert int(buys.iloc[0]["quantity"]) == 500
    assert int(buys.iloc[0]["intended_qty"]) > 500
    assert bool(buys.iloc[0]["capacity_capped"]) is True
    assert out["meta"]["blocked"]["capacity_capped"] > 0


def test_v2_st_limit_switches_on_2026_07_06():
    assert _limit_prices_v2("600000", True, 10.0, "2026-07-05", None)[0] == 10.50
    assert _limit_prices_v2("600000", True, 10.0, "2026-07-06", None)[0] == 11.00


def test_v2_new_listing_window_is_panel_local_and_fail_closed():
    dates = pd.DatetimeIndex(["2024-01-02", "2024-01-03", "2024-01-04",
                              "2024-01-05", "2024-01-08", "2024-01-09"])
    assert _new_listing_in_panel("2024-01-02", "2024-01-04", dates) is True
    assert _new_listing_in_panel("2024-01-02", "2024-01-09", dates) is False
    assert _new_listing_in_panel("2023-12-20", "2024-01-04", dates) is False


def test_v2_rejects_unknown_keys_and_bad_version():
    bad = _v2()
    bad["portfolio"] = {**bad["portfolio"], "selection": "raw"}
    with pytest.raises(SpecInvalid):
        validate_spec(bad)
    bad2 = _v2()
    bad2["spec_version"] = 3
    with pytest.raises(SpecInvalid):
        validate_spec(bad2)
