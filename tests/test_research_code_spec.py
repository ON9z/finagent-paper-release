# -*- coding: utf-8 -*-
"""``src.research.code_spec`` 的行为判据（R4）。

每条断言咬一个**具体失效方向**：

- 静态层：``shift(-1)`` / ``bfill`` / ``[::-1]`` / ``import os`` / ``open()`` ⇒ 各自的稳定错误码；
- 入口：缺 ``def score`` / 参数个数不对 ⇒ ``missing_entry`` / ``entry_signature``；
- 动态层：**静态黑名单抓不到**的泄漏（``transform("last")`` 把未来值广播回过去）⇒
  ``future_leak`` —— 证明「静态 + 动态」两层都要有，而不是一条恒绿的静态检查；
- 契约：长度 / dtype / inf / NaN≥99% ⇒ 各自的 ``contract:*``；
- 超时：死循环 ⇒ ``timeout``（且真的返回，不是挂住）；
- 新颖性：恒等于 ``ret`` 的代码 ⇒ ``rejected``；随机代码 ⇒ 不拒；**判不了**（样本不足）
  ⇒ ``judged=False`` 且 ``rejected=False``（⛔ 「没判」不是「通过」）；
- 确定性：同一份代码两次 ⇒ 逐位相同；
- ``spec`` 的 code 分支：与 terms 互斥、既有 term 规格的规范化输出**不多一个键**、
  ``compute_scores`` 对 code 分支**失败关闭**（⛔ 不返回全 0 冒充分数）。
"""
from __future__ import annotations

import copy
import json

import numpy as np
import pandas as pd
import pytest

from src.research import code_spec as cs
from src.research.spec import (
    SpecInvalid,
    canonical_hash,
    score_kind,
    validate_spec,
)
from src.research.strategy_engine import compute_scores

_GOOD = 'def score(df):\n    return df["close"] / df["open"] - 1.0\n'


def _panel(n_dates: int = 40, n_syms: int = 5, *, seed: int = 3) -> pd.DataFrame:
    dates = pd.bdate_range("2020-01-01", periods=n_dates)
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_syms):
        close = 10.0 + i
        for d in dates:
            close *= 1.0 + rng.normal(0.0002, 0.02)
            rows.append({
                "date": d, "symbol": f"{i:06d}", "close": close,
                "open": close * 0.995, "amount": 1e8,
                "industry": "银行", "is_st": bool(i == 0),
            })
    return pd.DataFrame(rows)


def _spec(**over) -> dict:
    raw = {
        "spec_version": 1,
        "universe": "all",
        "start": "2024-01-02",
        "end": "2024-06-28",
        "score": {"code_hash": cs.code_hash(_GOOD), "winsor": [0.01, 0.99],
                  "nan_policy": "drop"},
        "portfolio": {"top_k": 5, "weighting": "equal", "rebalance_days": 5,
                      "max_weight": 1.0, "industry_cap": 1.0},
        "regime": None,
        "risk": {"stop_loss_pct": None, "trailing_pct": None,
                 "time_stop_days": None, "cash_floor": 0.0},
        "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
        "benchmark": "000300",
    }
    raw.update(over)
    return raw


# ── 静态校验：五条负控 ─────────────────────────────────────────────────────
@pytest.mark.parametrize("code,expected", [
    ('def score(df):\n    return df["close"].shift(-1)\n', "future:shift_negative"),
    ('def score(df):\n    return df["close"].bfill()\n', "future:bfill"),
    ('def score(df):\n    return df["close"][::-1]\n', "future:reverse_slice"),
    ('import os\ndef score(df):\n    return df["close"]\n', "forbidden_import:os"),
    ('def score(df):\n    return open("x")\n', "forbidden_call:open"),
])
def test_validate_code_negative_controls(code, expected):
    codes = cs.validate_code(code)
    assert codes, "负控必须产生非空错误码"
    assert expected in codes


def test_validate_code_accepts_causal_code():
    assert cs.validate_code(_GOOD) == []


def test_validate_code_entry_checks():
    assert cs.validate_code("def other(df):\n    return df\n") == ["missing_entry:score"]
    assert cs.validate_code("def score(a, b):\n    return a\n") == ["entry_signature:score"]
    assert cs.validate_code("") == ["empty_code"]
    assert cs.validate_code("def score(df:  # broken\n") == ["syntax_error"]
    # 自定义 entry：别名入口也要能通过
    assert cs.validate_code("def alpha(df):\n    return df\n", entry="alpha") == []
    assert cs.validate_code(_GOOD, entry="alpha") == ["missing_entry:alpha"]


def test_validate_code_does_not_drop_unmapped_messages(monkeypatch):
    """扫描器新增消息 ⇒ 必须带原文出现（⛔ 不许静默放行）。"""
    monkeypatch.setattr(cs, "ast_scan_sandbox", lambda code: ["全新扫描器消息"])
    assert cs.validate_code(_GOOD) == ["sandbox_violation:全新扫描器消息"]


def test_referenced_columns_sees_literals_only():
    code = ('def score(df):\n'
            '    x = df["close"] / df["open"]\n'
            '    return x + df.amount + df[["high", "low"]].mean(axis=1)\n')
    assert cs.referenced_columns(code) == ["amount", "close", "high", "low", "open"]
    # 变量下标 ≔ 看不见（调用方必须把 KeyError 当 sandbox_exit，⛔ 不当「没引用」）
    assert cs.referenced_columns('def score(df):\n    c = "close"\n    return df[c]\n') == []
    # ⚠ df.<method> 是方法名不是列：混进列清单会让 load_panel 误杀合法代码
    assert "groupby" not in cs.referenced_columns(
        'def score(df):\n    return df.groupby("code")["close"].pct_change(5)\n')
    # ⚠ df.groupby(..)["turnover"]：下标的最左根是 df ⇒ 必须算它的列（常见写法）
    assert cs.referenced_columns(
        'def score(df):\n    return df.groupby("code")["turnover"].pct_change(5)\n'
    ) == ["turnover"]
    # 变量下标仍看不见
    assert cs.referenced_columns(
        'def score(df):\n    x = df["close"]\n    return x["foo"]\n') == ["close"]


# ── 动态沙箱 ────────────────────────────────────────────────────────────────
def test_run_code_returns_causal_series_and_is_deterministic():
    df = _panel()
    a = cs.run_code(_GOOD, df, timeout_s=60)
    b = cs.run_code(_GOOD, df, timeout_s=60)
    assert len(a) == len(df)
    assert a.index.equals(df.index)
    assert a.dtype == np.float64
    assert np.array_equal(a.to_numpy(), b.to_numpy())
    expected = df["close"].to_numpy() / df["open"].to_numpy() - 1.0
    assert np.allclose(a.to_numpy(), expected)


def test_run_code_bool_column_survives_perturbation():
    """``is_st`` 是 bool ⇒ 扰动必须跳过它；否则「按 ST 过滤」的合法代码会误报未来泄漏。"""
    df = _panel()
    code = ('def score(df):\n'
            '    return (df["close"] / df["open"] - 1.0).where(df["is_st"], 0.0)\n')
    out = cs.run_code(code, df, timeout_s=60)
    assert out.notna().all()


def test_run_code_custom_entry():
    code = 'def alpha(df):\n    return df["close"] / df["open"] - 1.0\n'
    out = cs.run_code(code, _panel(), timeout_s=60, entry="alpha")
    assert len(out) == len(_panel())
    with pytest.raises(cs.CodeError) as ei:
        cs.run_code(code, _panel(), timeout_s=60)          # 默认 entry=score
    assert ei.value.code == "rejected:missing_entry:score"


def test_run_code_rejects_static_violation_without_executing():
    with pytest.raises(cs.CodeError) as ei:
        cs.run_code("import os\ndef score(df):\n    return df['close']\n", _panel())
    assert ei.value.code == "rejected:forbidden_import:os"


@pytest.mark.parametrize("code,expected", [
    ('def score(df):\n    return df["close"].iloc[:-1]\n', "contract:length"),
    ('def score(df):\n    return df["close"] / 0.0\n', "contract:inf"),
    ('def score(df):\n    return pd.Series([np.nan] * len(df))\n', "contract:nan_ratio"),
    ('def score(df):\n    return df["is_st"]\n', "contract:dtype"),
])
def test_run_code_contract_negative_controls(code, expected):
    with pytest.raises(cs.CodeError) as ei:
        cs.run_code(code, _panel(), timeout_s=60)
    assert ei.value.code == expected


def test_run_code_fails_closed_when_no_rows_before_t0():
    """F2：`date < t0` 零行 ⇒ 扰动测试没有可比格子。⛔ 不许返回「无未来依赖」。"""
    for n in (1, 2):
        with pytest.raises(cs.CodeError) as ei:
            cs.run_code(_GOOD, _panel(n_dates=n, n_syms=2), timeout_s=60)
        assert ei.value.code == "future:no_pre_rows"
    # n=3 时 t0=首日（n-2=1 → idx=0? 实际 idx=min(int(2.55)=2, 1)=1）⇒ 有 1 行在 t0 前
    assert cs.run_code(_GOOD, _panel(n_dates=3, n_syms=2), timeout_s=60).notna().any()


def test_run_code_detects_dynamic_future_not_visible_to_static_scan():
    """``transform("last")`` 把**每组最后一天**的 close 广播回整组（未来信息）。

    静态黑名单看不见它（没有 shift(-k) / bfill / [::-1]）⇒ 必须由扰动测试抓住。
    """
    code = 'def score(df):\n    return df.groupby("code")["close"].transform("last")\n'
    assert cs.validate_code(code) == [], "这是负控的前提：静态层确实看不见"
    with pytest.raises(cs.CodeError) as ei:
        cs.run_code(code, _panel(), timeout_s=60)
    assert ei.value.code == "future_leak"


def test_run_code_timeout_kills_and_returns():
    code = "def score(df):\n    while True:\n        pass\n"
    assert cs.validate_code(code) == []
    with pytest.raises(cs.CodeError) as ei:
        cs.run_code(code, _panel(n_dates=10, n_syms=1), timeout_s=1)
    assert ei.value.code == "timeout"


# ── 新颖性 ──────────────────────────────────────────────────────────────────
def test_novelty_rejects_ret_clone():
    df = _panel(n_dates=120, n_syms=30, seed=11)
    code = 'def score(df):\n    return df.groupby("code")["close"].pct_change(5)\n'
    out = cs.check_novelty(code, df, every_days=5, timeout_s=60, min_rows=200)
    assert out["judged"] is True
    assert out["most_similar"] == "ret"
    assert out["max_abs_spearman"] == pytest.approx(1.0, abs=1e-9)
    assert out["rejected"] is True
    assert out["novelty_subsample"] == {"every_days": 5,
                                       "note": "corr on ~1/5 trading days"}


def test_novelty_accepts_code_unrelated_to_library():
    df = _panel(n_dates=120, n_syms=30, seed=12)
    code = ('def score(df):\n'
            '    return pd.Series(np.random.RandomState(7).randn(len(df)))\n')
    out = cs.check_novelty(code, df, every_days=5, timeout_s=60, min_rows=200)
    assert out["judged"] is True
    assert out["rejected"] is False
    assert out["max_abs_spearman"] < 0.95


def test_novelty_reports_effective_subsample_when_panel_already_sampled():
    df = _panel(n_dates=120, n_syms=30, seed=13)
    out = cs.check_novelty(_GOOD, df, every_days=1, panel_sampled_every=5,
                           timeout_s=60, min_rows=200)
    assert out["novelty_subsample"] == {"every_days": 5,
                                        "note": "corr on ~1/5 trading days"}
    assert out["judged_ratio"].endswith("/61")


def test_factor_input_columns_is_the_full_union_not_base_columns():
    cols = set(cs.factor_input_columns())
    assert {"close", "turnover", "volume", "high", "low", "pe_ttm", "industry",
            "fpit_sq_rev_yoy", "analyst_score"} <= cols
    # 并集必须覆盖 61 因子里**所有**可加载的输入（只差面板不支持的那些）
    from src.research.panel import supported_columns
    from src.agent import factor_library as fl
    need = set()
    for meta in fl.FACTORS.values():
        need |= set(meta["inputs"])
    assert cols == (need & supported_columns())
    assert len(cols) > 40, "新颖性面板的列不该退化成 base 列"


def test_novelty_constant_score_is_unjudged_not_compared():
    """F8：常数 score 与任何因子的 Spearman **未定义**。⛔ 不许记成「已比、不像」。"""
    df = _panel(n_dates=120, n_syms=30, seed=14)
    code = 'def score(df):\n    return pd.Series(np.ones(len(df)))\n'
    out = cs.check_novelty(code, df, every_days=5, timeout_s=60, min_rows=200)
    assert out["score_constant"] is True
    assert out["judged"] is False
    assert out["factors_checked"] == 0
    assert out["max_abs_spearman"] is None
    assert out["rejected"] is False
    assert out["judged_ratio"] == "0/61"
    assert out["factors_skipped"], "逐条列出被跳过的因子（⛔ 不静默）"
    # 能算的因子（ret 只需 close）必须记成「常数 score」，⛔ 不是「已比、不像」
    assert "常数 score" in out["factors_skipped"]["ret"]


def test_novelty_constant_factor_is_not_counted_as_compared():
    df = _panel(n_dates=120, n_syms=30, seed=15)
    df["turnover"] = 1.0                      # 常数因子（turnover_avg 会退化成常数）
    out = cs.check_novelty(_GOOD, df, every_days=5, timeout_s=60, min_rows=200)
    assert "turnover_avg" in out["factors_skipped"]
    assert "常数因子" in out["factors_skipped"]["turnover_avg"]
    assert out["judged"] is True               # 其他因子照常可判
    assert out["max_abs_spearman"] is not None


def test_novelty_unjudged_is_not_a_pass():
    df = _panel(n_dates=30, n_syms=2)
    out = cs.check_novelty(_GOOD, df, every_days=5, timeout_s=60, min_rows=10 ** 9)
    assert out["judged"] is False
    assert out["rejected"] is False
    assert out["max_abs_spearman"] is None
    assert out["most_similar"] is None
    assert out["factors_total"] == 61
    assert out["factors_checked"] == 0
    assert out["factors_skipped"], "没算的因子必须逐个列出来（⛔ 不记成「不像」）"


# ── CodeSpec / spec 的 code 分支 ────────────────────────────────────────────
def test_code_spec_dataclass_and_build():
    spec = cs.CodeSpec.build(_GOOD)
    assert spec.code_hash == cs.code_hash(_GOOD)
    assert spec.entry == "score"
    with pytest.raises(ValueError):
        cs.CodeSpec(code=_GOOD, code_hash="0" * 64)
    with pytest.raises(ValueError):
        cs.CodeSpec(code=_GOOD, code_hash=cs.code_hash(_GOOD), entry="1bad")


def test_code_to_spec_is_valid_normalized_and_hash_stable():
    spec = cs.code_to_spec(_GOOD, universe="all", start="2024-01-02",
                           end="2024-06-28", top_k=5, rebalance_days=5)
    assert spec == validate_spec(spec)
    assert score_kind(spec) == "code"
    assert spec["score"]["code_hash"] == cs.code_hash(_GOOD)
    assert spec["score"]["terms"] == []
    assert spec["score"]["winsor"] == [0.01, 0.99]
    h1 = canonical_hash(spec)
    assert h1 == canonical_hash(validate_spec(spec))
    # 改代码 ⇒ 哈希变；改一个组合参数 ⇒ 哈希也变
    assert canonical_hash(cs.code_to_spec(
        _GOOD + "# comment\n", universe="all", start="2024-01-02",
        end="2024-06-28", top_k=5, rebalance_days=5)) != h1
    assert canonical_hash(cs.code_to_spec(
        _GOOD, universe="all", start="2024-01-02", end="2024-06-28",
        top_k=6, rebalance_days=5)) != h1


def test_entry_is_part_of_the_canonical_hash():
    """F3：同一份代码 + 同一组参数，换入口必须是**另一个**哈希。"""
    base = cs.code_to_spec(_GOOD, universe="all", start="2024-01-02",
                           end="2024-06-28", top_k=5, rebalance_days=5)
    alpha = cs.code_to_spec(_GOOD, universe="all", start="2024-01-02",
                            end="2024-06-28", top_k=5, rebalance_days=5,
                            entry="alpha")
    assert base["score"]["entry"] == "score"
    assert alpha["score"]["entry"] == "alpha"
    assert canonical_hash(base) != canonical_hash(alpha)
    # entry 进规范化输出（幂等）
    assert validate_spec(alpha) == alpha
    # 非法 entry
    bad = copy.deepcopy(alpha)
    bad["score"]["entry"] = "1bad"
    with pytest.raises(SpecInvalid):
        validate_spec(bad)


def test_entry_on_term_spec_is_rejected():
    term_spec = _spec()
    term_spec["score"] = {
        "terms": [{"factor": "ret", "params": {"days": 5}, "weight": 1.0,
                   "transform": "rank"}],
        "entry": "score",
    }
    with pytest.raises(SpecInvalid, match="entry"):
        validate_spec(term_spec)


def test_code_branch_is_mutually_exclusive_with_terms():
    bad = _spec()
    bad["score"]["terms"] = [{"factor": "ret", "params": {}, "weight": 1.0,
                              "transform": "z"}]
    with pytest.raises(SpecInvalid, match="互斥"):
        validate_spec(bad)
    # 缺 terms 允许（规范化成空表）
    assert validate_spec(_spec())["score"]["terms"] == []
    # 坏 hash
    bad2 = _spec()
    bad2["score"]["code_hash"] = "ABC"
    with pytest.raises(SpecInvalid):
        validate_spec(bad2)


def test_term_spec_normalized_output_has_no_new_keys():
    """⛔ 既有 term 规格的规范化输出必须逐字不变（否则已登记协议的哈希会漂）。"""
    term_spec = _spec()
    term_spec["score"] = {
        "terms": [{"factor": "ret", "params": {"days": 5}, "weight": 1.0,
                   "transform": "rank"}],
    }
    out = validate_spec(term_spec)
    assert set(out["score"]) == {"terms", "winsor", "nan_policy"}
    assert score_kind(out) == "terms"


def test_compute_scores_fails_closed_on_code_spec():
    spec = cs.code_to_spec(_GOOD, universe="all", start="2024-01-02",
                           end="2024-06-28", top_k=5, rebalance_days=5)
    with pytest.raises(SpecInvalid, match="code"):
        compute_scores(_panel(), spec)


# ── 分数矩阵 ────────────────────────────────────────────────────────────────
def test_to_score_matrix_pivots_by_date_and_symbol():
    df = _panel(n_dates=6, n_syms=3)
    fv = cs.run_code(_GOOD, df, timeout_s=60)
    mat = cs.to_score_matrix(fv, df)
    assert mat.index.name == "date"
    assert mat.columns.name == "symbol"
    assert mat.shape == (6, 3)
    # 逐格与长表一致
    row = df.iloc[7]
    assert mat.loc[pd.Timestamp(row["date"]), row["symbol"]] == pytest.approx(
        row["close"] / row["open"] - 1.0)


def test_to_score_matrix_rejects_duplicate_keys():
    df = pd.concat([_panel(n_dates=4, n_syms=2)] * 2, ignore_index=True)
    fv = pd.Series(np.zeros(len(df)))
    with pytest.raises(cs.CodeError) as ei:
        cs.to_score_matrix(fv, df)
    assert ei.value.code == "panel_duplicate"


# ── 产物落盘（R3 审计复跑）──────────────────────────────────────────────────
def test_write_code_artifact_roundtrips_and_is_atomic(tmp_path):
    path = cs.write_code_artifact(_GOOD, root=tmp_path)
    assert path == tmp_path / "code" / f"{cs.code_hash(_GOOD)}.py"
    assert path.read_text(encoding="utf-8") == _GOOD
    assert cs.code_hash(path.read_text(encoding="utf-8")) == cs.code_hash(_GOOD)
    # 同名重写：内容替换、无 .tmp 残留
    path2 = cs.write_code_artifact(_GOOD + "# v2\n", root=tmp_path)
    assert path2 != path and path.read_text(encoding="utf-8") == _GOOD
    assert list((tmp_path / "code").glob("*.tmp*")) == []
    assert path2.read_text(encoding="utf-8") == _GOOD + "# v2\n"


def test_write_spec_artifact_matches_canonical_hash(tmp_path):
    spec = cs.code_to_spec(_GOOD, universe="all", start="2024-01-02",
                           end="2024-06-28", top_k=5, rebalance_days=5)
    path = cs.write_spec_artifact(spec, root=tmp_path)
    assert path == tmp_path / "specs" / f"{canonical_hash(spec)}.json"
    loaded = validate_spec(json.loads(path.read_text(encoding="utf-8")))
    assert canonical_hash(loaded) == canonical_hash(spec)
    assert score_kind(loaded) == "code"
    # 保留 code_hash 与组合参数（台账里没有 top_k/rebalance_days）
    assert loaded["score"]["code_hash"] == cs.code_hash(_GOOD)
    assert loaded["portfolio"]["top_k"] == 5
    assert list((tmp_path / "specs").glob("*.tmp*")) == []
