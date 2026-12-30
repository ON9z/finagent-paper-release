# -*- coding: utf-8 -*-
"""``src/research/critic.py`` 的判据（R3）。

每条都能咬：坏样本必须红、好样本必须绿，且「空比较」不得被读成 stable。
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd
import pytest

from src.research import ledger as ledger_mod
from src.research import walk_forward
from src.research.critic import (
    COVERAGE_FLOOR,
    audit_experiment,
    audit_spec_fields,
    leak_replay,
)

_DATES = pd.bdate_range("2020-01-01", periods=80)
_SYMS = [f"{i:06d}" for i in range(1, 9)]
_T0 = _DATES[39]


def _panel() -> pd.DataFrame:
    rng = np.random.RandomState(3)
    rows = []
    for i, d in enumerate(_DATES):
        for j, s in enumerate(_SYMS):
            close = 10.0 + 0.05 * i + 0.1 * j + rng.randn() * 0.01
            rows.append({
                "date": d, "symbol": s, "open": close * 0.99,
                "high": close * 1.01, "low": close * 0.98, "close": close,
                "volume": 1e6 + 1000.0 * i, "amount": 1e8 + 1e5 * i,
                "industry": "银行", "is_st": 0,
            })
    return pd.DataFrame(rows)


def _valid_spec() -> dict:
    return {
        "spec_version": 1, "universe": "all",
        "start": _DATES[0].strftime("%Y-%m-%d"),
        "end": _DATES[-1].strftime("%Y-%m-%d"),
        "score": {"terms": [{"factor": "ret", "params": {"days": 5},
                             "weight": 1.0, "transform": "z"}],
                  "winsor": [0.01, 0.99], "nan_policy": "drop"},
        "portfolio": {"top_k": 5, "weighting": "equal", "rebalance_days": 5,
                      "max_weight": 1.0, "industry_cap": 1.0},
        "regime": None,
        "risk": {"stop_loss_pct": None, "trailing_pct": None,
                 "time_stop_days": None, "cash_floor": 0.0},
        "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
        "benchmark": "000300",
    }


# ── leak_replay ─────────────────────────────────────────────────────────────
def _leaky_score_fn(df: pd.DataFrame, spec: dict) -> pd.DataFrame:
    """故意读未来：t 日的分数 = t+1 日的收盘。"""
    close = df.pivot(index="date", columns="symbol", values="close").sort_index()
    return close.shift(-1)


def test_leak_replay_detects_future_close_dependency():
    df = _panel()
    # 防「全 NaN 的比较」：被比对的格子里必须有真实值
    pre = _leaky_score_fn(df, _valid_spec()).loc[lambda s: s.index <= _T0]
    assert int(pre.notna().to_numpy().sum()) > 0
    out = leak_replay(df, _valid_spec(), t0=_T0, score_fn=_leaky_score_fn)
    assert out["stable"] is False
    assert out["changed_cells"] > 0
    assert out["first_change"] is not None
    # t0 那一行本身读了 t0+1 的收盘 ⇒ 一定被扰动命中
    assert out["first_change"]["date"].startswith(str(_T0.date()))
    assert out["n_cells"] > 0
    assert out["t0"].startswith(str(_T0.date()))


def test_leak_replay_causal_factor_is_stable():
    df = _panel()
    # 防空转：正常因子确实产出了分数（不是全 NaN 的「稳定」）
    from src.research.strategy_engine import compute_scores
    pre = compute_scores(df, _valid_spec())
    pre = pre.loc[pre.index <= _T0]
    assert int(pre.notna().to_numpy().sum()) > 0
    out = leak_replay(df, _valid_spec(), t0=_T0)  # 默认 strategy_engine.compute_scores
    assert out["stable"] is True
    assert out["changed_cells"] == 0
    assert out["first_change"] is None
    assert out["n_cells"] == 40 * len(_SYMS)  # 索引 0..39（含 t0）
    # 字符串列无法数值扰动 ⇒ 必须如实上报盲区（fixture 里有 industry）
    assert "industry" in out["skipped_non_numeric"]


def test_leak_replay_reports_non_numeric_columns_as_blind_spot():
    df = _panel()
    df["future_label"] = "later"     # 非数值列：无法做数值扰动
    out = leak_replay(df, _valid_spec(), t0=_T0, score_fn=_leaky_score_fn)
    assert "future_label" in out["skipped_non_numeric"]
    assert "industry" in out["skipped_non_numeric"]
    # 数值列仍被扰动 ⇒ leaky score_fn 仍必须红
    assert out["stable"] is False
    assert out["changed_cells"] > 0


def test_leak_replay_last_day_plus_string_future_column():
    """t0=最后一天（空扰动）+ 字符串未来列（无法数值扰动）：
    必须同时给出 `stable=None` 与 `skipped_non_numeric`，⛔ 不许绿。"""
    df = _panel()
    df["future_label"] = "later"
    out = leak_replay(df, _valid_spec(), t0=_DATES[-1], score_fn=_leaky_score_fn)
    assert out["n_perturbed_rows"] == 0
    assert out["stable"] is None
    assert out["reason"] == "no_rows_perturbed"
    assert "future_label" in out["skipped_non_numeric"]


def test_leak_replay_without_perturbation_is_stable():
    out = leak_replay(_panel(), _valid_spec(), t0=_T0, perturb_after_t0=False,
                      score_fn=_leaky_score_fn)
    assert out["stable"] is True
    assert out["changed_cells"] == 0


def test_leak_replay_vacuous_when_t0_is_last_date():
    """t0 >= max(date) ⇒ 没有任何行被扰动；leaky score_fn 也看不出泄漏。
    ⛔ 这不许报 stable=True（「没跑」不等于「通过」），必须是 None + reason。"""
    out = leak_replay(_panel(), _valid_spec(), t0=_DATES[-1],
                      score_fn=_leaky_score_fn)
    assert out["n_perturbed_rows"] == 0
    assert out["changed_cells"] == 0
    assert out["stable"] is None
    assert out["reason"] == "no_rows_perturbed"


def test_leak_replay_reports_perturbed_rows_on_real_check():
    out = leak_replay(_panel(), _valid_spec(), t0=_T0, score_fn=_leaky_score_fn)
    assert out["n_perturbed_rows"] > 0
    assert out["reason"] is None
    assert out["perturbation_applied"] is True
    assert out["stable"] is False


def test_leak_replay_refuses_empty_comparison():
    # t0 早于所有数据 ⇒ t0 之前 0 格 ⇒ 必须抛，⛔ 不得 stable=True
    with pytest.raises(ValueError, match="空比较"):
        leak_replay(_panel(), _valid_spec(), t0=_DATES[0] - pd.Timedelta(days=10))


# ── audit_spec_fields ───────────────────────────────────────────────────────
def _codes(findings: list[dict], severity: str | None = None) -> set[str]:
    return {f["code"] for f in findings
            if severity is None or f["severity"] == severity}


def test_spec_fields_valid_spec_has_no_high():
    findings = audit_spec_fields(_valid_spec())
    assert _codes(findings, "high") == set()
    # 静态口径的 note 必须在（universe / benchmark）
    assert "universe_not_pit" in _codes(findings)
    assert "benchmark_not_pit" in _codes(findings)


@pytest.mark.parametrize("mutate", [
    lambda s: s["execution"].__setitem__("fill", "same_close"),
    lambda s: s["execution"].__setitem__("signal_lag_days", 0),
])
def test_spec_fields_future_execution_is_high(mutate):
    spec = _valid_spec()
    mutate(spec)
    high = _codes(audit_spec_fields(spec), "high")
    assert high, f"期望 high finding，实际 {audit_spec_fields(spec)}"
    assert high & {"execution_fill_future", "signal_lag_future"}


def test_spec_fields_custom_score_code_is_high():
    spec = _valid_spec()
    spec["score"]["expr"] = "close.shift(-1)"
    assert "score_custom_code" in _codes(audit_spec_fields(spec), "high")
    spec2 = _valid_spec()
    spec2["score"]["terms"][0]["factor"] = "not_a_registered_factor"
    assert "unregistered_factor" in _codes(audit_spec_fields(spec2), "high")


def _code_spec() -> dict:
    spec = _valid_spec()
    spec["score"] = {"code_hash": "ab" * 32, "terms": [],
                     "winsor": [0.01, 0.99], "nan_policy": "drop"}
    return spec


def test_spec_fields_code_branch_is_sanctioned():
    """R4 的 code_hash 分支是**受登记**的；静态层只核形状（因果性交给 leak_replay）。"""
    findings = audit_spec_fields(_code_spec())
    assert _codes(findings, "high") == set()
    assert "score_code_branch" in _codes(findings)


def test_spec_fields_code_hash_with_terms_is_high():
    spec = _code_spec()
    spec["score"]["terms"] = [{"factor": "ret", "params": {"days": 5},
                               "weight": 1.0, "transform": "z"}]
    assert "score_code_and_terms" in _codes(audit_spec_fields(spec), "high")


def test_spec_fields_code_hash_shape_is_high():
    spec = _code_spec()
    spec["score"]["code_hash"] = "not-a-sha256"
    assert "code_hash_invalid" in _codes(audit_spec_fields(spec), "high")


def test_spec_fields_code_entry_is_allowed_and_hash_bound():
    """R4 F3：``entry`` 属于 code 分支；值写进 note，并说明已进 canonical_hash。"""
    spec = _code_spec()
    spec["score"]["entry"] = "alpha"
    findings = audit_spec_fields(spec)
    assert _codes(findings, "high") == set()
    low = [f for f in findings if f["code"] == "score_entry_registered"]
    assert low and "alpha" in low[0]["note"]
    assert "canonical_hash" in low[0]["note"]


@pytest.mark.parametrize("entry", ["", "  ", 123, "not-an-identifier"])
def test_spec_fields_code_entry_invalid_is_high(entry):
    spec = _code_spec()
    spec["score"]["entry"] = entry
    assert "score_entry_invalid" in _codes(audit_spec_fields(spec), "high")


def test_spec_fields_term_spec_entry_is_high():
    spec = _valid_spec()
    spec["score"]["entry"] = "alpha"
    assert "score_entry_without_code" in _codes(audit_spec_fields(spec), "high")


def test_spec_fields_stops_with_same_close_are_high():
    spec = _valid_spec()
    spec["execution"]["fill"] = "same_close"
    spec["risk"]["stop_loss_pct"] = 0.05
    codes = _codes(audit_spec_fields(spec), "high")
    assert "risk_execution_future" in codes
    assert "execution_fill_future" in codes


# ── audit_experiment ────────────────────────────────────────────────────────
def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    ledger_mod.init_schema(conn)
    return conn


def _pass_experiment() -> dict:
    gates = {
        "rank_ic": {"value": 0.05, "threshold": 0.02, "margin": 0.03, "passed": True},
        "pbo": {"value": 0.1, "threshold": 0.3, "margin": 0.2, "passed": True},
        "mechanism": {"value": 0.04, "threshold": 0.0, "margin": 0.04, "passed": True},
    }
    metrics = {
        "verdict": "PASS", "pbo": 0.1, "pbo_variant": "cpcv_single_series",
        "dsr": 0.99, "mechanism": {"value": 0.04, "passed": True},
        "term_coverage": {"ret": 0.9}, "family_trial_count": 0,
        "ci95_lower": 0.01, "ci95_upper": 0.09, "rank_ic": 0.05,
    }
    return {
        "experiment_id": "exp-1", "protocol_id": "pid-1",
        "mechanism_family": "protocol:pid-1",
        "verdict": "PASS", "metrics": metrics, "gate_margins": gates,
    }


def _protocol() -> dict:
    return {"protocol_id": "pid-1", "holdout_lock_date": "2024-01-01"}


def test_audit_experiment_pass_is_ok_with_unknowns():
    conn = _conn()
    try:
        verdict = audit_experiment(_pass_experiment(), _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert verdict["ok"] is True
    assert verdict["findings"] == []
    assert verdict["unknowns"], "known unknowns 不得为空"
    assert verdict["experiment_id"] == "exp-1"
    assert verdict["checked_at"]


def test_audit_experiment_pass_with_pbo_none_fails():
    exp = _pass_experiment()
    exp["metrics"]["pbo"] = None
    conn = _conn()
    try:
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert verdict["ok"] is False
    assert "pbo_unavailable_on_pass" in _codes(verdict["findings"], "high")


def test_audit_experiment_pass_with_dsr_none_fails():
    exp = _pass_experiment()
    exp["metrics"]["dsr"] = None
    conn = _conn()
    try:
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "dsr_unavailable_on_pass" in _codes(verdict["findings"], "high")


def test_audit_experiment_mechanism_false_fails():
    exp = _pass_experiment()
    exp["mechanism_ok"] = False
    conn = _conn()
    try:
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "mechanism_failed_on_pass" in _codes(verdict["findings"], "high")


def test_audit_experiment_low_coverage_fails():
    exp = _pass_experiment()
    exp["metrics"]["term_coverage"] = {"ret": 0.1}
    conn = _conn()
    try:
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "coverage_below_floor" in _codes(verdict["findings"], "high")
    assert COVERAGE_FLOOR == 0.20


def test_audit_experiment_coverage_missing_on_pass_fails():
    exp = _pass_experiment()
    del exp["metrics"]["term_coverage"]
    conn = _conn()
    try:
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "coverage_missing" in _codes(verdict["findings"], "high")


def test_audit_experiment_verdict_gate_inconsistency():
    exp = _pass_experiment()
    exp["gate_margins"]["rank_ic"]["passed"] = False  # 台账仍写 PASS
    conn = _conn()
    try:
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert verdict["ok"] is False
    assert "verdict_inconsistent" in _codes(verdict["findings"], "high")


def test_audit_experiment_pbo_variant_required():
    exp = _pass_experiment()
    del exp["metrics"]["pbo_variant"]
    conn = _conn()
    try:
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "pbo_variant_missing" in _codes(verdict["findings"])


def test_audit_experiment_contradiction_lists_both_values():
    exp = _pass_experiment()
    exp.update({"factor": "ret", "direction": "high", "horizon": 1,
                "sign_stable": True, "value": 0.05})
    prior = {
        "experiment_id": "exp-0", "protocol_id": "pid-1",
        "mechanism_family": "protocol:pid-1", "verdict": "FAIL",
        "factor": "ret", "direction": "high", "horizon": 1,
        "sign_stable": True, "value": -0.04,
        "metrics": {"verdict": "FAIL", "rank_ic": -0.04},
    }
    conn = _conn()
    try:
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn,
                                   prior_experiments=[prior])
    finally:
        conn.close()
    cont = [f for f in verdict["findings"] if f["code"] == "contradiction"]
    assert len(cont) == 1
    assert cont[0]["severity"] == "medium"
    assert "0.05" in cont[0]["note"] and "-0.04" in cont[0]["note"]


def test_audit_experiment_contradiction_without_priors_is_unknown():
    """没有同族历史行 ⇒「没检查」必须进 unknowns，⛔ 不许静默早退。"""
    exp = _pass_experiment()
    exp.update({"factor": "ret", "direction": "high", "horizon": 1,
                "sign_stable": True, "value": 0.05})
    conn = _conn()
    try:
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn,
                                   prior_experiments=[])
    finally:
        conn.close()
    assert any("prior_experiments 为空" in u for u in verdict["unknowns"])


def test_audit_experiment_contradiction_unstable_sign_is_unknown():
    exp = _pass_experiment()
    exp.update({"factor": "ret", "direction": "high", "horizon": 1,
                "sign_stable": False, "value": 0.05})
    prior = {"experiment_id": "exp-0", "factor": "ret", "direction": "high",
             "horizon": 1, "sign_stable": True, "value": -0.04,
             "metrics": {"verdict": "FAIL"}}
    conn = _conn()
    try:
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn,
                                   prior_experiments=[prior])
    finally:
        conn.close()
    assert any("符号不稳定" in u for u in verdict["unknowns"])


def test_audit_experiment_contradiction_needs_declared_key():
    exp = _pass_experiment()  # 不带 factor/direction/horizon
    conn = _conn()
    try:
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn,
                                   prior_experiments=[{"experiment_id": "exp-0"}])
    finally:
        conn.close()
    assert any("矛盾检验不可判定" in u for u in verdict["unknowns"])


def test_audit_experiment_family_trial_count_against_ledger():
    conn = _conn()
    try:
        # 台账确实是 0 行；metrics 写 5 ⇒ 不一致（DSR 会按 5 收紧，方向保守但口径错）
        exp = _pass_experiment()
        exp["metrics"]["family_trial_count"] = 5
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "family_trial_count_mismatch" in _codes(verdict["findings"], "medium")


def test_audit_experiment_family_trial_count_accepts_n_trials_key():
    """R2b 的键名演进：``metrics.n_trials`` 必须与旧 ``family_trial_count`` 同权核对。"""
    conn = _conn()
    try:
        exp = _pass_experiment()
        exp["metrics"].pop("family_trial_count", None)
        exp["metrics"]["n_trials"] = 0          # 台账现值 = 0
        ok = audit_experiment(exp, _protocol(), ledger_conn=conn)
        exp["metrics"]["n_trials"] = 5
        bad = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "family_trial_count_missing" not in _codes(ok["findings"])
    assert "family_trial_count_mismatch" not in _codes(ok["findings"])
    assert "family_trial_count_mismatch" in _codes(bad["findings"], "medium")


def test_audit_experiment_family_defaulted_on_pass_is_medium():
    """协议省略 family ⇒ n_trials≈1（PSR 而非 DSR）：PASS 必须被标出来。"""
    conn = _conn()
    try:
        exp = _pass_experiment()
        exp["metrics"]["family_defaulted"] = True
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "family_defaulted_on_pass" in _codes(verdict["findings"], "medium")


def test_audit_experiment_family_defaulted_non_pass_is_unknown():
    conn = _conn()
    try:
        exp = _pass_experiment()
        exp["verdict"] = "FAIL"
        exp["metrics"]["verdict"] = "FAIL"
        exp["metrics"]["family_defaulted"] = True
        exp["gate_margins"] = {}
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "family_defaulted_on_pass" not in _codes(verdict["findings"])
    assert any("family_defaulted" in u for u in verdict["unknowns"])


def test_audit_experiment_family_trial_count_old_key_still_read():
    """旧实验只带 ``family_trial_count`` ⇒ 仍按同一口径核对（改名不能丢老行）。"""
    conn = _conn()
    try:
        exp = _pass_experiment()          # 只带 family_trial_count=0，没有 n_trials
        assert "n_trials" not in exp["metrics"]
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "family_trial_count_missing" not in _codes(verdict["findings"])
    assert "family_trial_count_mismatch" not in _codes(verdict["findings"])


def test_audit_experiment_family_trial_count_both_missing_is_medium():
    """两个键都缺 ⇒ fail-closed：medium ``family_trial_count_missing``。"""
    conn = _conn()
    try:
        exp = _pass_experiment()
        exp["metrics"].pop("family_trial_count", None)
        exp["metrics"].pop("n_trials", None)
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "family_trial_count_missing" in _codes(verdict["findings"], "medium")


def test_audit_experiment_legacy_invalid_skips_trial_count_comparison():
    """**旧代际** INVALID（无 ``family_defaulted``）：n_trials 是「已烧+1」，
    与 ledger（不计 INVALID）恒差 1 ⇒ 跳过比较（进 unknowns），⛔ 不报 medium。"""
    conn = _conn()
    try:
        exp = _pass_experiment()
        exp["verdict"] = "INVALID"
        exp["metrics"]["verdict"] = "INVALID"
        exp["metrics"]["n_trials"] = 5      # 台账现值 = 0（INVALID 不计）
        exp["metrics"].pop("family_defaulted", None)
        exp["gate_margins"] = {}
        verdict = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "family_trial_count_mismatch" not in _codes(verdict["findings"])
    assert "family_trial_count_missing" not in _codes(verdict["findings"])
    assert any("旧代际" in u for u in verdict["unknowns"])


def test_audit_experiment_new_generation_invalid_still_compares_trial_count():
    """61f8e2e1 起 INVALID 行带 ``family_defaulted`` 且 n_trials=prior ⇒ 两口径可比，
    ⛔ 不许把新行也放过：不一致必须是 medium。"""
    conn = _conn()
    try:
        exp = _pass_experiment()
        exp["verdict"] = "INVALID"
        exp["metrics"]["verdict"] = "INVALID"
        exp["metrics"]["family_defaulted"] = False   # 新代际标记
        exp["metrics"]["n_trials"] = 0               # prior == ledger 0
        exp["gate_margins"] = {}
        ok = audit_experiment(exp, _protocol(), ledger_conn=conn)
        exp["metrics"]["n_trials"] = 5               # 与 ledger 0 不一致
        bad = audit_experiment(exp, _protocol(), ledger_conn=conn)
    finally:
        conn.close()
    assert "family_trial_count_mismatch" not in _codes(ok["findings"])
    assert "family_trial_count_mismatch" in _codes(bad["findings"], "medium")


def test_coverage_floor_matches_walk_forward():
    # 两处常量的双向夹逼：改一边而不改另一边 ⇒ 这条测试红
    assert COVERAGE_FLOOR == walk_forward.COVERAGE_MIN
