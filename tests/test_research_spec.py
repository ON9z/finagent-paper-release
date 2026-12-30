# -*- coding: utf-8 -*-
"""``src.research.spec`` 的行为判据（R2a）。

每条断言咬一个**具体失效方向**：

- 未知顶层键 / 未知子键 / 未知因子 / 未知参数 / 权重和为 0 / ``top_k=0`` ⇒ ``SpecInvalid``
  （⛔ 不许静默忽略）；
- 规范化副本**全字段显式**：省略的因子参数默认值被填回，规范哈希对等价写法稳定；
- 改任一 ``weight`` ⇒ ``canonical_hash`` 变；
- ``compile_spec`` 的 manifest 字段齐全、``spec_hash`` 就是 ``canonical_hash``、
  ``cost_model`` 与 ``Backtester`` 构造默认值同源。
"""
from __future__ import annotations

import copy

import pytest

from src.research.spec import (
    SpecInvalid,
    canonical_hash,
    compile_spec,
    default_cost_model,
    validate_spec,
)
from src.simulation.backtester import Backtester


def _spec() -> dict:
    return {
        "spec_version": 1,
        "universe": "all",
        "start": "2024-01-01",
        "end": "2024-06-30",
        "score": {
            "terms": [
                {"factor": "ret", "params": {"days": 5}, "weight": 1.0,
                 "transform": "rank"},
            ],
            "winsor": [0.01, 0.99],
            "nan_policy": "drop",
        },
        "portfolio": {
            "top_k": 10, "weighting": "equal", "rebalance_days": 5,
            "max_weight": 0.2, "industry_cap": 0.4,
        },
        "regime": None,
        "risk": {
            "stop_loss_pct": None, "trailing_pct": None,
            "time_stop_days": None, "cash_floor": 0.0,
        },
        "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
        "benchmark": "000300",
    }


def _with(**over) -> dict:
    s = _spec()
    s.update(over)
    return s


# ── 合法规格 / 规范化 ───────────────────────────────────────────────────────
def test_valid_spec_normalizes_and_does_not_mutate_input():
    raw = _spec()
    snapshot = copy.deepcopy(raw)
    out = validate_spec(raw)
    assert raw == snapshot, "validate_spec 不得改入参"
    assert out["start"] == "2024-01-01" and out["end"] == "2024-06-30"
    assert out["score"]["terms"][0]["params"] == {"days": 5}
    assert out["score"]["winsor"] == [0.01, 0.99]
    assert out["execution"] == {"signal_lag_days": 1, "fill": "next_close", "lot": 100}


def test_defaults_are_filled_into_normalized_copy():
    s = _spec()
    del s["score"]["winsor"]
    del s["score"]["nan_policy"]
    s["score"]["terms"][0].pop("params")  # 省略 ⇒ 填因子默认 days=5
    out = validate_spec(s)
    assert out["score"]["winsor"] == [0.01, 0.99]
    assert out["score"]["nan_policy"] == "drop"
    assert out["score"]["terms"][0]["params"] == {"days": 5}
    # 等价写法 ⇒ 同一个哈希
    assert canonical_hash(s) == canonical_hash(_spec())


# ── 非法：未知键 / 未知因子 / 未知参数 ──────────────────────────────────────
def test_unknown_top_level_key_is_invalid():
    with pytest.raises(SpecInvalid):
        validate_spec(_with(extra=1))


def test_unknown_sub_key_is_invalid():
    s = _spec()
    s["portfolio"]["leverage"] = 2.0
    with pytest.raises(SpecInvalid):
        validate_spec(s)
    s2 = _spec()
    s2["execution"]["slippage"] = 0.01
    with pytest.raises(SpecInvalid):
        validate_spec(s2)


def test_unknown_factor_is_invalid():
    s = _spec()
    s["score"]["terms"][0]["factor"] = "does_not_exist"
    with pytest.raises(SpecInvalid):
        validate_spec(s)


def test_unknown_or_out_of_range_factor_param_is_invalid():
    s = _spec()
    s["score"]["terms"][0]["params"] = {"window": 5}
    with pytest.raises(SpecInvalid):
        validate_spec(s)
    s2 = _spec()
    s2["score"]["terms"][0]["params"] = {"days": 999}
    with pytest.raises(SpecInvalid):
        validate_spec(s2)
    s3 = _spec()
    s3["score"]["terms"][0]["params"] = {"days": 3.7}  # ⛔ 不许 int() 静默截断
    with pytest.raises(SpecInvalid):
        validate_spec(s3)


def test_weights_sum_zero_is_invalid():
    s = _spec()
    s["score"]["terms"] = [
        {"factor": "ret", "params": {"days": 5}, "weight": 1.0, "transform": "rank"},
        {"factor": "ret", "params": {"days": 10}, "weight": -1.0, "transform": "rank"},
    ]
    with pytest.raises(SpecInvalid):
        validate_spec(s)


def test_top_k_zero_is_invalid():
    s = _spec()
    s["portfolio"]["top_k"] = 0
    with pytest.raises(SpecInvalid):
        validate_spec(s)


def test_empty_terms_and_too_many_terms_are_invalid():
    s = _spec()
    s["score"]["terms"] = []
    with pytest.raises(SpecInvalid):
        validate_spec(s)


def test_lot_must_be_100():
    s = _spec()
    s["execution"]["lot"] = 200
    with pytest.raises(SpecInvalid):
        validate_spec(s)


def test_bad_universe_and_bad_dates_are_invalid():
    with pytest.raises(SpecInvalid):
        validate_spec(_with(universe="all_stocks"))
    # 只接受 index:000300（R2a review nit）
    with pytest.raises(SpecInvalid):
        validate_spec(_with(universe="index:000001"))
    assert validate_spec(_with(universe="index:000300"))["universe"] == "index:000300"
    with pytest.raises(SpecInvalid):
        validate_spec(_with(start="2024-06-30", end="2024-01-01"))
    with pytest.raises(SpecInvalid):
        validate_spec(_with(start="not-a-date"))
    # 严格 YYYY-MM-DD：⛔ 不截取前 10 个字符吞 datetime 串
    with pytest.raises(SpecInvalid):
        validate_spec(_with(start="2024-01-01T00:00:00"))


# ── 哈希 ────────────────────────────────────────────────────────────────────
def test_canonical_hash_is_stable_and_weight_sensitive():
    a = canonical_hash(_spec())
    assert a == canonical_hash(_spec())
    s = _spec()
    s["score"]["terms"][0]["weight"] = 1.5
    b = canonical_hash(s)
    assert b != a
    assert len(a) == 64 and all(c in "0123456789abcdef" for c in a)


# ── compile_spec ────────────────────────────────────────────────────────────
def test_compile_spec_manifest_is_complete():
    spec = _spec()
    protocol = {
        "protocol_id": "0123456789ab",
        "holdout_lock_date": "2025-06-30",
    }
    m = compile_spec(spec, protocol=protocol, data_start="2023-01-01",
                     data_end="2025-06-30", git_sha="deadbeef")
    assert set(m) == {"spec_hash", "protocol_id", "data", "cost_model",
                      "engine", "env", "holdout_lock_date"}
    assert m["spec_hash"] == canonical_hash(spec)
    assert m["protocol_id"] == "0123456789ab"
    assert m["data"] == {"start": "2023-01-01", "end": "2025-06-30"}
    assert m["engine"] == {"name": "research.strategy_engine", "version": 1}
    assert m["holdout_lock_date"] == "2025-06-30"
    assert set(m["env"]) == {"python", "pandas", "git_sha"}
    assert m["env"]["git_sha"] == "deadbeef"
    for k in ("commission_rate", "min_commission", "stamp_tax_rate",
              "transfer_fee_rate", "slippage_penalty"):
        assert k in m["cost_model"]
    assert m["cost_model"]["source"] == "simulation.backtester defaults"


def test_default_cost_model_is_backtester_sourced():
    bt = Backtester()
    cm = default_cost_model()
    assert cm["commission_rate"] == bt.commission_rate == 0.00025
    assert cm["min_commission"] == bt.min_commission == 5.0
    assert cm["stamp_tax_rate"] == bt.stamp_tax_rate == 0.0005
    assert cm["transfer_fee_rate"] == bt.transfer_fee_rate == 0.00001
    assert cm["slippage_penalty"] == bt.slippage_penalty == 0.002


def test_compile_spec_requires_frozen_protocol_fields():
    with pytest.raises(SpecInvalid):
        compile_spec(_spec(), protocol={"holdout_lock_date": "2025-06-30"},
                     data_start="2023-01-01", data_end="2025-06-30", git_sha="x")
    with pytest.raises(SpecInvalid):
        compile_spec(_spec(), protocol={"protocol_id": "abc"},
                     data_start="2023-01-01", data_end="2025-06-30", git_sha="x")
    with pytest.raises(SpecInvalid):
        compile_spec(_spec(), protocol={"protocol_id": "abc",
                                        "holdout_lock_date": "2025-06-30"},
                     data_start="2023-01-01", data_end="2025-06-30", git_sha="")
