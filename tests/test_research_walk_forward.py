# -*- coding: utf-8 -*-
"""``src.research.walk_forward`` 的行为判据（R2b）。

⚠ 负控必须**真红**：随机 score ⇒ FAIL；完美前视 score ⇒ **不得 PASS**；合成正控 ⇒ PASS；
1 个折 ⇒ INVALID 且 ``gate_margins`` 为空；``pbo_single`` 返回 None ⇒ 最高 WEAK_PASS；
缺 ``amount`` ⇒ capacity 闸失败 ⇒ 不得 PASS。

合成数据（正控）：

- 潜在分数 ``Z_t`` 是 AR(1)（ρ=0.995 ⇒ 换手低），每日横截面标准化；
- 次日收益 ``r_{t+1} = 0.8 * score_t + ε``，``score_t = 0.002 * Z_t``，``ε ~ N(0, 0.01)``；
  ⇒ 截面 IC ≈ 0.15、Q5−Q1 毛价差 ≈ 0.44%/日，扣成本后仍显著为正；
- 800 个交易日 × 40 只；折 = train 150 / test 150 / step 150 / embargo 21 ⇒ 4 折 / 600 天。

⚠ 前视负控用**声明为反转机制**（``rank_ic_next_day <= 0``）的协议：score = 次日收益 ⇒
机制闸必失败 ⇒ 不得 PASS。这与 brief 的「完美前视也不能自动 PASS」一致；否则单看
rank_ic/q5_q1 前视分数会把每道收益闸都刷满。
"""
from __future__ import annotations

import copy
import json
import math

import numpy as np
import pandas as pd
import pytest

from src.agent.backtest_overfit import pbo_single
from src.research import walk_forward as wf
from src.research.protocol import ProtocolInvalid
from src.research.walk_forward import (
    bootstrap_ci,
    build_folds,
    daily_ic,
    evaluate,
    forward_returns,
    quantile_spread,
)

_DATES = pd.bdate_range("2019-01-02", periods=800)
_SYMS = [f"{i:06d}" for i in range(1, 41)]

_SPEC = {
    "spec_version": 1,
    "universe": "all",
    "start": "2019-01-02",
    "end": "2022-02-01",
    "score": {"terms": [{"factor": "ret", "params": {"days": 5}, "weight": 1.0,
                         "transform": "z"}],
              "winsor": [0.01, 0.99], "nan_policy": "drop"},
    "portfolio": {"top_k": 5, "weighting": "equal", "rebalance_days": 5,
                  "max_weight": 1.0, "industry_cap": 1.0},
    "regime": None,
    "risk": {"stop_loss_pct": None, "trailing_pct": None,
             "time_stop_days": None, "cash_floor": 0.0},
    "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
    "benchmark": "000300",
}


def _proto(**over) -> dict:
    """与 R1 ``DEFAULT_THRESHOLDS`` 逐值一致的协议 dict（不登记，仅供判分）。"""
    p = {
        "protocol_id": "a" * 12,
        "label_horizon": 1,
        "folds": {"train_days": 150, "test_days": 150, "step_days": 150,
                  "min_test_folds": 3},
        "thresholds": {
            "pass": {"rank_ic": 0.020, "icir": 0.30, "q5_q1_net_annual": 0.03,
                     "ls_sharpe_net": 0.50, "pbo_max": 0.30, "dsr_min": 0.95,
                     "degradation_min": 0.50, "ci95_lower_min": 0.0,
                     "capacity_med_amount_min": 10_000_000,
                     "turnover_max_daily": 0.50},
            "weak": {"rank_ic": 0.010, "icir": 0.15, "ls_sharpe_net": 0.20,
                     "pbo_max": 0.50, "degradation_min": 0.30},
            "min_test_folds": 3, "min_test_days": 250, "embargo_days": 21,
        },
        "cost_model": {"commission": 0.00025, "stamp_sell": 0.0005,
                       "slippage": 0.002, "source": "simulation.backtester defaults"},
        "mechanism_signature": {"metric": "rank_ic_next_day", "op": ">=",
                                "threshold": 0.0, "where": "train"},
    }
    for k, v in over.items():
        p[k] = v
    return p


def _synthetic(*, n_days: int = 800, n_syms: int = 40, rho: float = 0.995,
               scale: float = 0.002, noise: float = 0.01, seed: int = 7,
               amount: float = 1e8):
    """返回 ``(panel_df, score_matrix)``；次日收益 = 0.8*score_t + ε。"""
    dates = pd.bdate_range("2019-01-02", periods=n_days)
    syms = [f"{i:06d}" for i in range(1, n_syms + 1)]
    rng = np.random.RandomState(seed)
    z = np.zeros((n_days, n_syms))
    z[0] = rng.randn(n_syms)
    for t in range(1, n_days):
        z[t] = rho * z[t - 1] + math.sqrt(1.0 - rho ** 2) * rng.randn(n_syms)
    z = (z - z.mean(axis=1, keepdims=True)) / z.std(axis=1, keepdims=True)
    score = pd.DataFrame(scale * z, index=dates, columns=syms)

    ret = np.zeros((n_days, n_syms))
    ret[1:] = 0.8 * score.to_numpy()[:-1] + rng.randn(n_days - 1, n_syms) * noise
    close = 100.0 * np.cumprod(1.0 + ret, axis=0)

    rows = []
    for i, d in enumerate(dates):
        for j, s in enumerate(syms):
            rows.append({"date": d, "symbol": s, "close": close[i, j],
                         "open": close[i, j], "amount": amount, "turnover": 1.0,
                         "industry": "bank", "is_st": 0})
    return pd.DataFrame(rows), score


@pytest.fixture(scope="module")
def synth():
    return _synthetic()


# ── 折 ──────────────────────────────────────────────────────────────────────
def test_build_folds_embargo_gap_and_no_partial_test():
    dates = pd.bdate_range("2020-01-01", periods=9)
    folds = build_folds(dates, train_days=3, test_days=2, step_days=2,
                        embargo_days=2)
    # test 起点 = train 终点 + embargo；第三个折的 test 会越界 ⇒ 整折丢弃
    assert folds == [
        {"train": [0, 3], "test": [5, 7]},
        {"train": [2, 5], "test": [7, 9]},
    ]
    for f in folds:
        assert f["test"][1] <= len(dates)


def test_build_folds_rejects_non_positive_step():
    dates = pd.bdate_range("2020-01-01", periods=50)
    with pytest.raises(ValueError):
        build_folds(dates, train_days=10, test_days=5, step_days=0,
                    embargo_days=1)


# ── 日频指标 ────────────────────────────────────────────────────────────────
def test_daily_ic_perfect_and_min_names():
    dates = pd.bdate_range("2020-01-01", periods=3)
    cols = [f"s{i}" for i in range(6)]
    score = pd.DataFrame([[1, 2, 3, 4, 5, 6]] * 3, index=dates, columns=cols,
                         dtype="float64")
    fwd = pd.DataFrame([[0.1, 0.2, 0.3, 0.4, 0.5, 0.6]] * 3, index=dates,
                       columns=cols)
    ic = daily_ic(score, fwd)
    assert np.allclose(ic.to_numpy(), 1.0)

    sparse = score.copy()
    sparse.iloc[:, 0] = np.nan
    sparse.iloc[:, 1] = np.nan  # 只剩 4 只有效 < 5 ⇒ NaN
    assert daily_ic(sparse, fwd).isna().all()


def test_daily_ic_misalignment_raises():
    dates = pd.bdate_range("2020-01-01", periods=3)
    cols = [f"s{i}" for i in range(6)]
    score = pd.DataFrame(np.arange(18, dtype=float).reshape(3, 6), index=dates,
                         columns=cols)
    fwd = score.copy()
    with pytest.raises(ValueError):
        daily_ic(score.iloc[:-1], fwd)
    with pytest.raises(ValueError):
        daily_ic(score.drop(columns=[cols[0]]), fwd)
    # 错行 / 错列都是 ValueError，不是「静默取交集」
    with pytest.raises(ValueError):
        daily_ic(score, fwd.rename(columns={cols[0]: "zzz"}))


def test_quantile_spread_known_value():
    dates = pd.bdate_range("2020-01-01", periods=1)
    cols = [f"s{i}" for i in range(5)]
    score = pd.DataFrame([[1.0, 2.0, 3.0, 4.0, 5.0]], index=dates, columns=cols)
    fwd = pd.DataFrame([[0.01, 0.02, 0.03, 0.04, 0.05]], index=dates, columns=cols)
    spread = quantile_spread(score, fwd, q=5)
    assert spread.iloc[0] == pytest.approx(0.05 - 0.01)


def test_bootstrap_ci_is_deterministic_and_contains_mean():
    rng = np.random.RandomState(3)
    values = pd.Series(rng.randn(200) * 0.1 + 0.05)
    a = bootstrap_ci(values, n_boot=300, block=5, seed=20261206)
    b = bootstrap_ci(values, n_boot=300, block=5, seed=20261206)
    assert a == b
    lo, hi = a
    assert lo < float(values.mean()) < hi
    assert lo < hi


# ── 负控 1：随机 score ⇒ FAIL ───────────────────────────────────────────────
def test_random_score_fails(synth):
    df, score = synth
    rng = np.random.RandomState(11)
    rand = pd.DataFrame(rng.randn(*score.shape), index=score.index,
                        columns=score.columns)
    res = evaluate(df, _SPEC, _proto(), score_override=rand, family_trial_count=1)
    assert res["verdict"] == "FAIL"


# ── 负控 2：完美前视 score ⇒ 不得 PASS ──────────────────────────────────────
def test_perfect_foresight_cannot_pass(synth):
    df, _ = synth
    fwd_next = forward_returns(df, 1)  # score = 次日收益
    reversal = _proto(mechanism_signature={
        "metric": "rank_ic_next_day", "op": "<=", "threshold": 0.0,
        "where": "train"})
    res = evaluate(df, _SPEC, reversal, score_override=fwd_next,
                   family_trial_count=1)
    assert res["verdict"] != "PASS"
    assert res["metrics"]["rank_ic"] > 0.5          # 前视确实「极高」
    assert res["gate_margins"]["mechanism"]["passed"] is False


# ── 负控 3（正控）：合成 alpha ⇒ PASS ───────────────────────────────────────
def test_synthetic_positive_control_passes(synth):
    df, score = synth
    res = evaluate(df, _SPEC, _proto(), score_override=score,
                   family_trial_count=1)
    assert res["verdict"] == "PASS"
    assert res["metrics"]["pbo_variant"] == "cpcv_single_series"
    assert all(g["passed"] for g in res["gate_margins"].values())
    # 正控的机制闸也必须真的过（不是被其它闸「顺带」带过）
    assert res["gate_margins"]["mechanism"]["passed"] is True


# ── 负控 4：只有 1 个折 ⇒ INVALID 且 gate_margins 为空 ───────────────────────
def test_single_fold_is_invalid_with_empty_gate_margins():
    df, score = _synthetic(n_days=400)
    res = evaluate(df, _SPEC, _proto(), score_override=score,
                   family_trial_count=1)
    assert res["verdict"] == "INVALID"
    assert res["metrics"]["n_folds"] == 1
    assert res["metrics"]["invalid_reason"] == "insufficient_folds"
    assert res["gate_margins"] == {}       # ⛔ 不是「全绿」


def test_insufficient_test_days_is_invalid():
    df, score = _synthetic(n_days=400)
    p = _proto(folds={"train_days": 150, "test_days": 60, "step_days": 60,
                      "min_test_folds": 3})
    res = evaluate(df, _SPEC, p, score_override=score, family_trial_count=1)
    assert res["verdict"] == "INVALID"
    assert res["metrics"]["n_folds"] == 3
    assert res["metrics"]["test_days"] == 180
    assert res["metrics"]["invalid_reason"] == "insufficient_test_days"
    assert res["gate_margins"] == {}


def test_score_fwd_misalignment_is_invalid(synth):
    df, score = synth
    res = evaluate(df, _SPEC, _proto(), score_override=score.iloc[:-1],
                   family_trial_count=1)
    assert res["verdict"] == "INVALID"
    assert res["metrics"]["invalid_reason"] == "score_fwd_misaligned"
    assert res["gate_margins"] == {}


# ── 负控 5：pbo_single 返回 None ⇒ 不得 PASS ────────────────────────────────
def test_pbo_unavailable_caps_at_weak_pass(synth, monkeypatch):
    df, score = synth
    monkeypatch.setattr(wf, "pbo_single", lambda *a, **k: None)
    res = evaluate(df, _SPEC, _proto(), score_override=score,
                   family_trial_count=1)
    assert res["verdict"] == "WEAK_PASS"      # 上限就是 WEAK
    assert res["metrics"]["pbo"] is None
    assert res["gate_margins"]["pbo"]["passed"] is False
    assert res["gate_margins"]["pbo"]["note"] == "unavailable"


def test_real_pbo_single_returns_none_for_short_series():
    # 证明上面的 monkeypatch 对应的是**真函数**在短序列上的行为
    assert pbo_single(np.zeros(30, dtype=float), min_n=60) is None


# ── 负控 6：缺 amount ⇒ capacity 闸失败 ⇒ 不得 PASS ─────────────────────────
def test_missing_amount_blocks_pass(synth):
    df, score = synth
    res = evaluate(df.drop(columns=["amount"]), _SPEC, _proto(),
                   score_override=score, family_trial_count=1)
    assert res["verdict"] != "PASS"
    assert res["metrics"]["capacity"] is None
    assert res["gate_margins"]["capacity"]["passed"] is False
    assert res["gate_margins"]["capacity"]["note"] == "amount_column_missing"


# ── 覆盖率闸（valuation 源到期）─────────────────────────────────────────────
def test_term_coverage_below_floor_blocks_pass(synth):
    df, score = synth
    spec = copy.deepcopy(_SPEC)
    spec["score"]["terms"] = [{"factor": "ps_ttm", "params": {}, "weight": 1.0,
                               "transform": "z"}]
    df = df.copy()
    df["ps_ttm"] = np.nan          # 源到 2026-09-23 截止后的窗口
    res = evaluate(df, spec, _proto(), score_override=score,
                   family_trial_count=1)
    assert res["verdict"] != "PASS"
    gate = res["gate_margins"]["term_coverage:ps_ttm"]
    assert gate["value"] == 0.0
    assert gate["passed"] is False


def test_ipo_growth_is_not_killed_by_panel_wide_denominator(synth):
    """IPO 逐步扩大：合法稀疏源（上市后才有值）不该被「面板全符号 × 测试日」误杀。"""
    df, score = synth
    dates = pd.bdate_range("2019-01-02", periods=800)
    ipo_day = dates[760]
    long_syms = set(score.columns[:4])          # 只有 4 只全窗口存在
    sparse = df[df["symbol"].isin(long_syms) | (df["date"] >= ipo_day)].copy()

    res = evaluate(sparse, _SPEC, _proto(), score_override=score,
                   family_trial_count=1)
    gate = res["gate_margins"]["term_coverage:ret"]
    assert gate["passed"] is True
    assert gate["value"] > 0.90

    # 回归证据：同一份面板若用旧分母（面板全符号 × 测试日）会低于 0.20。
    folds = build_folds(dates, train_days=150, test_days=150, step_days=150,
                        embargo_days=21, min_test_folds=3)
    oos = {d for f in folds for d in dates[f["test"][0]:f["test"][1]]}
    valid_rows = int((sparse["date"].isin(oos) & sparse["close"].notna()).sum())
    old_denom = len(oos) * len(score.columns)
    assert valid_rows / old_denom < 0.20


def test_duplicate_panel_keys_are_rejected(synth):
    """与 strategy_engine 同一口径：重复 (date,symbol) ⇒ ValueError，⛔ 不静默去重。"""
    df, score = synth
    dup = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="重复"):
        evaluate(dup, _SPEC, _proto(), score_override=score,
                 family_trial_count=1)


# ── embargo 必须读协议冻结值，⛔ 不重算 ─────────────────────────────────────
def test_embargo_is_read_from_protocol_not_recomputed():
    df, score = _synthetic(n_days=400)
    p = _proto(label_horizon=3)
    p["thresholds"]["embargo_days"] = 5     # 若重算会变成 max(3,20)+1=21
    res = evaluate(df, _SPEC, p, score_override=score, family_trial_count=1)
    assert res["metrics"]["embargo_days"] == 5
    assert res["metrics"]["label_horizon"] == 3


# ── 机制体检 ────────────────────────────────────────────────────────────────
def test_unknown_mechanism_metric_raises(synth):
    df, score = synth
    p = _proto(mechanism_signature={
        "metric": "no_such_metric", "op": ">=", "threshold": 0.0,
        "where": "train"})
    with pytest.raises(ProtocolInvalid):
        evaluate(df, _SPEC, p, score_override=score, family_trial_count=1)


def _fold_date_sets(df):
    """默认折配置下的 (train 并集, test 并集, 仅测试段, 仅训练段)。"""
    dates = forward_returns(df, 1).index
    folds = build_folds(dates, train_days=150, test_days=150, step_days=150,
                        embargo_days=21, min_test_folds=3)
    train_union = pd.DatetimeIndex(sorted(
        {d for f in folds for d in dates[f["train"][0]:f["train"][1]]}))
    test_union = pd.DatetimeIndex(sorted(
        {d for f in folds for d in dates[f["test"][0]:f["test"][1]]}))
    return train_union, test_union, test_union.difference(train_union), \
        train_union.difference(test_union)


def test_mechanism_is_evaluated_on_train_only(synth, monkeypatch):
    """⛔ 不是「断言字面量 where=='train'」：spy 收到的 slice 必须**恰是**训练段并集，
    而且测试段数据的扰动**不影响**机制值（反向再咬一次：训练段扰动必须影响）。"""
    df, score = synth
    captured: dict = {}
    real = wf.evaluate_mechanism

    def spy(score_arg, df_arg, signature, *, train_slice):
        captured["train_slice"] = pd.DatetimeIndex(train_slice)
        return real(score_arg, df_arg, signature, train_slice=train_slice)

    monkeypatch.setattr(wf, "evaluate_mechanism", spy)
    res = evaluate(df, _SPEC, _proto(), score_override=score,
                   family_trial_count=1)
    mech = res["metrics"]["mechanism"]
    assert mech["metric"] == "rank_ic_next_day"
    assert mech["value"] is not None and mech["value"] > 0

    train_union, _, test_only, train_only = _fold_date_sets(df)
    assert set(captured["train_slice"]) == set(train_union)
    assert not (set(captured["train_slice"]) & set(test_only))

    # 扰动「只在测试段出现」的 close ⇒ 机制值逐位不变。
    # ⚠ 跳过 test_only 的第一天：前一交易日（训练段最后一天）的前向收益会用到它。
    df_test = df.copy()
    mask_test = df_test["date"].isin(set(test_only[1:]))
    df_test.loc[mask_test, "close"] *= 3.0
    res_test = evaluate(df_test, _SPEC, _proto(), score_override=score,
                        family_trial_count=1)
    assert res_test["metrics"]["mechanism"]["value"] == mech["value"]

    # 正控（反向咬合）：把只在训练段出现的 score 反号 ⇒ 机制值必须变。
    #   ⚠ 不用「训练段 close 乘常数」：同一天所有标的乘同一因子会整体缩放前向收益，
    #     Spearman rank IC 对**日内单调变换**不变 ⇒ 那样扰动可能不咬合（假正控）。
    score_train = score.copy()
    mask_train = score_train.index.isin(set(train_only))
    score_train.loc[mask_train] = -score_train.loc[mask_train]
    res_train = evaluate(df, _SPEC, _proto(), score_override=score_train,
                         family_trial_count=1)
    assert res_train["metrics"]["mechanism"]["value"] != mech["value"]


def test_turnover_mechanism_missing_column_is_unavailable(synth):
    df, score = synth
    df = df.drop(columns=["turnover"])
    p = _proto(mechanism_signature={
        "metric": "rank_ic_next_day_turnover", "op": ">=", "threshold": 0.0,
        "where": "train"})
    res = evaluate(df, _SPEC, p, score_override=score, family_trial_count=1)
    mech = res["metrics"]["mechanism"]
    assert mech["value"] is None
    assert mech["note"] == "unavailable"
    assert mech["passed"] is False
    assert res["gate_margins"]["mechanism"]["passed"] is False
    assert res["gate_margins"]["mechanism"]["note"] == "unavailable"
    assert res["verdict"] != "PASS"


# ── 输出契约 ────────────────────────────────────────────────────────────────
def test_metrics_are_json_safe(synth):
    df, score = synth
    res = evaluate(df, _SPEC, _proto(), score_override=score,
                   family_trial_count=1)
    # allow_nan=False：NaN/inf 一旦混进 metrics 这里就红
    json.dumps(res, ensure_ascii=False, allow_nan=False, sort_keys=True)
    assert res["gate_margins"]["capacity"]["value"] == pytest.approx(1e8)


def test_family_defaulted_flag(synth):
    """默认族（family 省略/== protocol_id）必须在 metrics 里显式标出，⛔ 不静默。"""
    df, score = synth
    res = evaluate(df, _SPEC, _proto(), score_override=score,
                   family_trial_count=2)
    assert res["metrics"]["family_defaulted"] is True      # _proto 没有 family

    res_explicit = evaluate(df, _SPEC, _proto(family="fam-x"), score_override=score,
                            family_trial_count=2)
    assert res_explicit["metrics"]["family_defaulted"] is False

    short, short_score = _synthetic(n_days=400)
    res_invalid = evaluate(short, _SPEC, _proto(family="fam-x"),
                           score_override=short_score, family_trial_count=2)
    assert res_invalid["verdict"] == "INVALID"
    assert res_invalid["metrics"]["family_defaulted"] is False


def test_dsr_requires_family_trial_count(synth):
    df, score = synth
    res = evaluate(df, _SPEC, _proto(), score_override=score,
                   family_trial_count=None)
    assert res["metrics"]["dsr"] is None
    assert res["gate_margins"]["dsr"]["passed"] is False
    assert res["verdict"] != "PASS"
