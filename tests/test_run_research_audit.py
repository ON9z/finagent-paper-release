# -*- coding: utf-8 -*-
"""``scripts/run_research_audit.py`` 的行为判据（R3）。

每条都咬一个**具体失效方向**：

- 台账 metrics 与**新进程独立复跑**一致 ⇒ rc 0；
- 篡改 metrics（不改数据/spec）⇒ 复跑对不上 ⇒ finding ``rerun_mismatch``（high）⇒ rc 1；
- ``--holdout`` 但**拿不到租约**（已有未了结租约）⇒ rc 2，且
  ``research_holdout_access`` 里有 ``denied`` —— ⛔ 不是静默跳过。

⚠ 小面板只用于让 ``evaluate`` 走**确定性**的 INVALID 分支（折数不足）；本测试
  咬的是「复跑重算 + 逐字段比对 + 租约拒绝」，不是 walk-forward 的统计判据
  （那由 ``tests/test_research_walk_forward.py`` 负责）。
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import holdout, ledger, panel, protocol, walk_forward  # noqa: E402
from src.research.spec import canonical_hash, validate_spec  # noqa: E402

_DATES = pd.bdate_range("2021-01-04", periods=100)
_SYMS = ("000001", "000002", "600000")


def _load_script():
    path = _ROOT / "scripts" / "run_research_audit.py"
    spec = importlib.util.spec_from_file_location("run_research_audit_test", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _mk_market_db(path: Path) -> Path:
    con = sqlite3.connect(path)
    con.execute(
        "CREATE TABLE stock_daily_qfq (code TEXT, date TEXT, open REAL, high REAL,"
        " low REAL, close REAL, pre_close REAL, volume REAL, amount REAL, turnover REAL)")
    con.execute(
        "CREATE TABLE stocks (code TEXT PRIMARY KEY, name TEXT, industry_sw_l1 TEXT,"
        " list_date TEXT, delist_date TEXT)")
    rng = np.random.RandomState(11)
    rows = []
    for s in _SYMS:
        con.execute("INSERT INTO stocks VALUES (?,?,?,?,?)",
                    (s, "甲股票", "银行", "2000-01-01", None))
    for i, d in enumerate(_DATES):
        for j, s in enumerate(_SYMS):
            close = 10.0 + 0.01 * i + 0.1 * j + rng.randn() * 0.01
            rows.append((s, d.strftime("%Y-%m-%d"), close * 0.99, close * 1.01,
                         close * 0.98, close, close, 1e6, 1e8, 1.0))
    con.executemany(
        "INSERT INTO stock_daily_qfq VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return path


def _spec(start: str, end: str) -> dict:
    return {
        "spec_version": 1, "universe": "all", "start": start, "end": end,
        "score": {"terms": [{"factor": "ret", "params": {"days": 5},
                             "weight": 1.0, "transform": "z"}],
                  "winsor": [0.01, 0.99], "nan_policy": "drop"},
        "portfolio": {"top_k": 2, "weighting": "equal", "rebalance_days": 5,
                      "max_weight": 1.0, "industry_cap": 1.0},
        "regime": None,
        "risk": {"stop_loss_pct": None, "trailing_pct": None,
                 "time_stop_days": None, "cash_floor": 0.0},
        "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
        "benchmark": "equal_weight_all",
    }


def _draft(spec_hash: str, *, kind: str = "spec") -> dict:
    return {
        "hypothesis": "短期反转在剔除极端波动后仍提供截面收益",
        "mechanism": ("流动性冲击造成的短期价格偏离会在随后的交易日被修正，"
                      "因此过去 N 日收益的截面排序对次日收益有稳定的反向预测力。"),
        "mechanism_signature": {"metric": "rank_ic_next_day", "op": ">=",
                                "threshold": 0.0, "where": "train"},
        "universe": "all", "benchmark": "equal_weight_all", "label_horizon": 1,
        # 小面板（61/81 个交易日）里也要能推出第一折训练段最后一天 ⇒ train_days=20。
        "folds": {"train_days": 20, "test_days": 20, "step_days": 20,
                  "min_test_folds": 3},
        "iteration_budget": 5,
        "stop_when": "族内 5 次试验用尽或连续 3 次 WEAK_PASS 以下即停止",
        "cost_model": {"commission": 0.00025, "stamp_sell": 0.0005,
                       "slippage": 0.002, "source": "simulation.backtester defaults"},
        "implemented_by": {"kind": kind, "hash": spec_hash},
    }


def _prepare(tmp_path: Path, *, end_index: int = -40):
    """建市场库 + 协议 + spec 文件；返回 ``(mod, market, research_db, proto, spec, spec_path)``。"""
    mod = _load_script()
    research_root = tmp_path / "research"
    research_root.mkdir(parents=True, exist_ok=True)
    market = _mk_market_db(tmp_path / "market.db")

    raw = _spec(_DATES[0].strftime("%Y-%m-%d"),
                _DATES[end_index].strftime("%Y-%m-%d"))
    norm = validate_spec(raw)
    spec_hash = canonical_hash(norm)
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(norm, ensure_ascii=False), encoding="utf-8")

    proto = protocol.register(_draft(spec_hash), db_path=market, out_dir=research_root)
    research_db = tmp_path / "ledger.db"
    return mod, market, research_db, proto, norm, spec_path, research_root


def _expected_metrics(mod, market, proto, spec, *, family_trial_count: int = 0) -> dict:
    columns = mod._required_columns(spec, proto)
    df = panel.load_panel(spec["start"], spec["end"], columns=columns,
                          universe=spec["universe"], db_path=str(market))
    result = walk_forward.evaluate(df, spec, proto,
                                   family_trial_count=family_trial_count,
                                   spec_hash=canonical_hash(spec))
    return result


def _record(research_db: Path, *, experiment_id: str, proto: dict, spec: dict,
            result: dict) -> None:
    conn = sqlite3.connect(research_db)
    try:
        ledger.init_schema(conn)
        holdout.init_schema(conn)
        ledger.record(conn, {
            "experiment_id": experiment_id,
            "protocol_id": proto["protocol_id"],
            "spec_hash": canonical_hash(spec),
            "git_sha": "deadbeef",
            "data_start": spec["start"], "data_end": spec["end"],
            "mechanism_family": f"protocol:{proto['protocol_id']}",
            "metrics_json": result["metrics"],
            "gate_margins_json": result["gate_margins"],
            "verdict": result["verdict"],
            "duration_s": 1.0,
        }, jsonl_path=research_db.parent / "experiments.jsonl")
    finally:
        conn.close()


def _argv(*, proto, experiment_id, spec_path, market, research_db, research_root,
          holdout_flag=False, out=None, code_path=None):
    argv = ["--protocol", proto["protocol_id"], "--experiment", experiment_id,
            "--spec", str(spec_path), "--db", str(market),
            "--research-db", str(research_db),
            "--protocol-dir", str(research_root)]
    if holdout_flag:
        argv.append("--holdout")
    if code_path is not None:
        argv += ["--code", str(code_path)]
    if out is not None:
        argv += ["--out", str(out)]
    return argv


# ── 0a. 泄漏复跑必须真的在审计路径上（monkeypatch 判 green/red）──────────────
def _fake_leak(**over) -> dict:
    base = {
        "stable": True, "changed_cells": 0, "first_change": None,
        "t0": "2021-01-01T00:00:00", "n_cells": 30, "n_perturbed_rows": 12,
        "reason": None, "skipped_non_numeric": [],
    }
    base.update(over)
    return base


@pytest.mark.parametrize("stable,code", [
    (False, "leak_detected"),
    (None, "leak_unverified"),
])
def test_leak_replay_not_true_is_high_rc1(tmp_path, monkeypatch, stable, code):
    mod, market, research_db, proto, spec, spec_path, root = _prepare(tmp_path)
    result = _expected_metrics(mod, market, proto, spec)
    _record(research_db, experiment_id="exp-leak", proto=proto, spec=spec,
            result=result)
    monkeypatch.setattr(
        mod.critic, "leak_replay",
        lambda *a, **k: _fake_leak(
            stable=stable,
            reason="no_rows_perturbed" if stable is None else None))

    out = tmp_path / "leak.json"
    rc = mod.main(_argv(proto=proto, experiment_id="exp-leak", spec_path=spec_path,
                        market=market, research_db=research_db, research_root=root,
                        out=out))
    assert rc == 1, out.read_text(encoding="utf-8")
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert any(f["code"] == code and f["severity"] == "high"
               for f in payload["findings"]), payload["findings"]


def test_leak_replay_clean_and_blind_columns(tmp_path, monkeypatch):
    mod, market, research_db, proto, spec, spec_path, root = _prepare(tmp_path)
    result = _expected_metrics(mod, market, proto, spec)
    _record(research_db, experiment_id="exp-leak", proto=proto, spec=spec,
            result=result)

    # 1) stable=True, skipped=[] ⇒ rc0、无 leak finding
    monkeypatch.setattr(mod.critic, "leak_replay", lambda *a, **k: _fake_leak())
    out = tmp_path / "clean.json"
    rc = mod.main(_argv(proto=proto, experiment_id="exp-leak", spec_path=spec_path,
                        market=market, research_db=research_db, research_root=root,
                        out=out))
    assert rc == 0, out.read_text(encoding="utf-8")
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert not [f for f in payload["findings"] if f["code"].startswith("leak_")]

    # 2) skipped 里有本实验**不读**的列（ret 只读 close）⇒ ⛔ 不产生 medium。
    #    否则 industry/is_st 会让每条审计都挂一条恒在的 medium，真盲区被噪声淹掉。
    monkeypatch.setattr(
        mod.critic, "leak_replay",
        lambda *a, **k: _fake_leak(
            skipped_non_numeric=["industry", "is_st", "future_group"]))
    out2 = tmp_path / "noise.json"
    rc2 = mod.main(_argv(proto=proto, experiment_id="exp-leak", spec_path=spec_path,
                         market=market, research_db=research_db, research_root=root,
                         out=out2))
    assert rc2 == 0, out2.read_text(encoding="utf-8")
    payload2 = json.loads(out2.read_text(encoding="utf-8"))
    assert not [f for f in payload2["findings"]
                if f["code"] == "leak_blind_columns"]
    # 盲区仍完整落盘（可见），但不升级成 finding
    leak2 = payload2["rerun"]["leak_replay"]
    assert leak2["skipped_non_numeric"] == ["industry", "is_st", "future_group"]
    assert leak2["referenced_columns"] == ["close"]


_GOOD_CODE = 'def score(df):\n    return df["close"] / df["open"] - 1.0\n'
_FUTURE_CODE = 'def score(df):\n    return df["close"].shift(-1)\n'
_CODE_REFS_FUTURE = "def score(df):\n    return df['future_group'].astype(float)\n"


def _prepare_code_spec(tmp_path, code: str = _GOOD_CODE):
    from src.research import code_spec
    mod = _load_script()
    root = tmp_path / "research"
    root.mkdir(parents=True, exist_ok=True)
    market = _mk_market_db(tmp_path / "market.db")
    code_path = tmp_path / "strategy.py"
    code_path.write_text(code, encoding="utf-8")
    spec = code_spec.code_to_spec(
        code, universe="all",
        start=_DATES[0].strftime("%Y-%m-%d"),
        end=_DATES[-40].strftime("%Y-%m-%d"), top_k=2, rebalance_days=5)
    spec_path = tmp_path / "code_spec.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    proto = protocol.register(_draft(canonical_hash(spec), kind="code"),
                              db_path=market, out_dir=root)
    return mod, market, tmp_path / "ledger.db", proto, spec, spec_path, root, code_path


def _expected_code_metrics(mod, market, proto, spec, code: str) -> dict:
    from src.research import code_spec
    columns = mod._audit_columns(spec, proto, code)
    df = panel.load_panel(spec["start"], spec["end"], columns=columns,
                          universe=spec["universe"], db_path=str(market))
    fv = code_spec.run_code(code, df)
    score = code_spec.to_score_matrix(fv, df, winsor=spec["score"]["winsor"])
    return walk_forward.evaluate(df, spec, proto, score_override=score,
                                 family_trial_count=0,
                                 spec_hash=canonical_hash(spec))


def test_code_spec_blind_columns_intersect_referenced(tmp_path, monkeypatch):
    """code spec 读 `future_group` ⇒ medium **且只列 future_group**（不列 industry/is_st）。"""
    mod, market, rdb, proto, spec, sp, root, code_path = _prepare_code_spec(
        tmp_path, _CODE_REFS_FUTURE)
    metrics = {"verdict": "INVALID", "n_trials": 0}
    _record(rdb, experiment_id="exp-code", proto=proto, spec=spec,
            result={"verdict": "INVALID", "gate_margins": {}, "metrics": metrics})

    # future_group 不是可加载列 ⇒ 只为本用例提供静态面板（leak_replay 本身被打桩）。
    fake = pd.DataFrame({
        "date": list(pd.bdate_range("2021-01-04", periods=30)) * 2,
        "symbol": ["000001"] * 30 + ["000002"] * 30,
    })
    monkeypatch.setattr(mod.panel, "load_panel", lambda *a, **k: fake.copy())
    monkeypatch.setattr(
        mod.critic, "leak_replay",
        lambda *a, **k: _fake_leak(
            skipped_non_numeric=["industry", "is_st", "future_group"]))
    monkeypatch.setattr(
        mod, "_spawn_worker",
        lambda job: {"ok": True, "worker_rc": 0,
                     "result": {"metrics": dict(metrics), "verdict": "INVALID"}})

    out = tmp_path / "code-audit.json"
    rc = mod.main(_argv(proto=proto, experiment_id="exp-code", spec_path=sp,
                        market=market, research_db=rdb, research_root=root,
                        code_path=code_path, out=out))
    assert rc == 0, out.read_text(encoding="utf-8")
    payload = json.loads(out.read_text(encoding="utf-8"))
    blind = [f for f in payload["findings"] if f["code"] == "leak_blind_columns"]
    assert blind and blind[0]["severity"] == "medium"
    assert "future_group" in blind[0]["note"]
    assert "industry" not in blind[0]["note"]
    assert "is_st" not in blind[0]["note"]
    assert payload["rerun"]["leak_replay"]["referenced_columns"] == ["future_group"]


def test_code_spec_end_to_end_momentum_rc0(tmp_path):
    """真实 worker（不打桩）跑沙箱代码 ⇒ 复跑逐字段一致，rc0。"""
    mod, market, rdb, proto, spec, sp, root, code_path = _prepare_code_spec(
        tmp_path, _GOOD_CODE)
    result = _expected_code_metrics(mod, market, proto, spec, _GOOD_CODE)
    assert result["verdict"] == "INVALID"
    _record(rdb, experiment_id="exp-code", proto=proto, spec=spec, result=result)

    out = tmp_path / "code-e2e.json"
    rc = mod.main(_argv(proto=proto, experiment_id="exp-code", spec_path=sp,
                        market=market, research_db=rdb, research_root=root,
                        code_path=code_path, out=out))
    assert rc == 0, out.read_text(encoding="utf-8")
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["rerun"]["metrics_diff_count"] == 0
    leak = payload["rerun"]["leak_replay"]
    assert leak["status"] == "ok"
    assert leak["stable"] is True
    assert leak["referenced_columns"] == ["close", "open"]
    assert not [f for f in payload["findings"] if f["code"].startswith("leak_")]


def test_code_spec_future_shift_static_high_no_worker(tmp_path, monkeypatch):
    """shift(-1) 的 code 在**静态阶段**就被沙箱拒绝 ⇒ rc1，且不进入 worker。"""
    mod, market, rdb, proto, spec, sp, root, code_path = _prepare_code_spec(
        tmp_path, _FUTURE_CODE)
    metrics = {"verdict": "INVALID", "n_trials": 0, "family_defaulted": True}
    _record(rdb, experiment_id="exp-code", proto=proto, spec=spec,
            result={"verdict": "INVALID", "gate_margins": {}, "metrics": metrics})

    calls = {"n": 0}

    def spy(job):
        calls["n"] += 1
        return {"ok": False, "error_type": "ShouldNotRun",
                "error": "worker entered despite static high"}

    monkeypatch.setattr(mod, "_spawn_worker", spy)
    out = tmp_path / "code-future.json"
    rc = mod.main(_argv(proto=proto, experiment_id="exp-code", spec_path=sp,
                        market=market, research_db=rdb, research_root=root,
                        code_path=code_path, out=out))
    assert rc == 1, out.read_text(encoding="utf-8")
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert any(f["code"] == "leak_detected" and f["severity"] == "high"
               for f in payload["findings"])
    assert calls["n"] == 0, "静态 high 后⛔ 不应再进 worker"
    assert payload["rerun"]["status"] == "skipped"
    assert payload["rerun"]["rerun_skipped"] == "static_high"


# ── 0. 比对器本身：嵌套差异必须被看到，容差固定 1e-9 ────────────────────────
def test_compare_metrics_sees_nested_diff_and_tolerance():
    mod = _load_script()
    rec = {"a": {"x": 1.0, "y": [1.0, 2.0]}, "b": 3.0}
    assert mod.compare_metrics(rec, json.loads(json.dumps(rec))) == []
    nested = {"a": {"x": 1.0 + 1e-6, "y": [1.0, 2.0]}, "b": 3.0}
    diffs = mod.compare_metrics(rec, nested)
    assert len(diffs) == 1, diffs
    assert diffs[0]["path"] == "a.x"
    # 相对容差固定 1e-9（⛔ 不从 thresholds 读）：1e-10 相对差通过，1e-8 不通过。
    assert mod.compare_metrics({"x": 1.0}, {"x": 1.0 + 1e-10}) == []
    assert len(mod.compare_metrics({"x": 1.0}, {"x": 1.0 + 1e-8})) == 1
    assert mod.RERUN_REL_TOL == 1e-9


# ── 1. 复跑一致 ⇒ rc0；篡改 metrics ⇒ rc1 ───────────────────────────────────
def test_rerun_match_rc0_then_tampered_metrics_rc1(tmp_path):
    mod, market, research_db, proto, spec, spec_path, root = _prepare(tmp_path)
    result = _expected_metrics(mod, market, proto, spec)
    assert result["verdict"] == "INVALID"  # 小面板 ⇒ 折数不足（确定性分支）
    _record(research_db, experiment_id="exp-audit", proto=proto, spec=spec,
            result=result)

    out = tmp_path / "audit.json"
    rc = mod.main(_argv(proto=proto, experiment_id="exp-audit", spec_path=spec_path,
                        market=market, research_db=research_db, research_root=root,
                        out=out))
    assert rc == 0, out.read_text(encoding="utf-8")
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["ok"] is True
    assert not [f for f in payload["findings"] if f["code"] == "rerun_mismatch"]
    assert payload["rerun"]["metrics_diff_count"] == 0
    # 真实泄漏复跑确实在审计路径上跑过（不是只有库函数）：
    leak = payload["rerun"]["leak_replay"]
    assert leak["status"] == "ok"
    assert leak["stable"] is True
    assert leak["n_perturbed_rows"] > 0
    assert "industry" in leak["skipped_non_numeric"]     # 盲区仍被记录
    assert leak["referenced_columns"] == ["close"]       # ret 只读 close
    # 动量 spec 不读 industry/is_st ⇒ ⛔ 不产生恒在的 medium
    assert not [f for f in payload["findings"] if f["code"].startswith("leak_")]

    # 篡改台账里的 metrics（数据/spec 不变）⇒ 新进程复跑得到原值 ⇒ 必须红
    tampered = json.loads(json.dumps(result["metrics"]))
    tampered["test_days"] = int(tampered.get("test_days") or 0) + 7
    conn = sqlite3.connect(research_db)
    try:
        conn.execute(
            "UPDATE research_experiments SET metrics_json=? WHERE experiment_id=?",
            (json.dumps(tampered, sort_keys=True), "exp-audit"))
        conn.commit()
    finally:
        conn.close()

    out2 = tmp_path / "audit2.json"
    rc2 = mod.main(_argv(proto=proto, experiment_id="exp-audit", spec_path=spec_path,
                         market=market, research_db=research_db, research_root=root,
                         out=out2))
    assert rc2 == 1
    payload2 = json.loads(out2.read_text(encoding="utf-8"))
    assert payload2["ok"] is False
    mism = [f for f in payload2["findings"] if f["code"] == "rerun_mismatch"]
    assert mism and mism[0]["severity"] == "high"
    assert payload2["rerun"]["metrics_diff_count"] > 0


# ── 2. --holdout 拿不到租约 ⇒ rc2 + denied 记录 ─────────────────────────────
def test_holdout_request_without_available_lease_is_rc2_and_denied(tmp_path):
    # end 越过封存锁（lock = 100 个交易日里第 80 个）
    mod, market, research_db, proto, spec, spec_path, root = _prepare(tmp_path, end_index=-1)
    lock = protocol.coerce_date(proto["holdout_lock_date"], "lock")
    assert protocol.coerce_date(spec["end"], "end") > lock

    result = {"verdict": "INVALID", "gate_margins": {},
              "metrics": {"verdict": "INVALID", "family_trial_count": 0}}
    _record(research_db, experiment_id="exp-sealed", proto=proto, spec=spec,
            result=result)

    # 预先留一张未了结租约 ⇒ 脚本的 issue_lease 必须被拒（outstanding）
    conn = sqlite3.connect(research_db)
    try:
        holdout.init_schema(conn)
        holdout.issue_lease(conn, proto["protocol_id"],
                            holdout.protocol_impl_hash(proto), run_id="prior-run",
                            dir=root)
        before = conn.execute(
            "SELECT COUNT(*) FROM research_holdout_access WHERE event='denied'").fetchone()[0]
    finally:
        conn.close()

    rc = mod.main(_argv(proto=proto, experiment_id="exp-sealed", spec_path=spec_path,
                        market=market, research_db=research_db, research_root=root,
                        holdout_flag=True))

    assert rc == 2
    conn = sqlite3.connect(research_db)
    try:
        denied = conn.execute(
            "SELECT COUNT(*) FROM research_holdout_access WHERE event='denied'").fetchone()[0]
        details = [r[0] for r in conn.execute(
            "SELECT detail FROM research_holdout_access WHERE event='denied'").fetchall()]
    finally:
        conn.close()
    assert denied == before + 1
    assert any("outstanding" in (d or "") for d in details)


# ── 3. 静态 high ⇒ --holdout 不得碰一次性租约；静态干净 ⇒ 正常 consume 一次 ──
def test_static_high_with_holdout_does_not_touch_lease(tmp_path):
    mod, market, research_db, proto, spec, spec_path, root = _prepare(tmp_path, end_index=-1)
    gates = {"rank_ic": {"value": 0.05, "threshold": 0.02,
                         "margin": 0.03, "passed": True}}
    metrics = {
        "verdict": "PASS", "pbo": None,          # ⇒ pbo_unavailable_on_pass (high)
        "pbo_variant": "cpcv_single_series", "dsr": 0.99,
        "mechanism": {"value": 0.01, "passed": True},
        "term_coverage": {"ret": 0.9}, "n_trials": 0,
    }
    _record(research_db, experiment_id="exp-static-high", proto=proto, spec=spec,
            result={"verdict": "PASS", "gate_margins": gates, "metrics": metrics})

    out = tmp_path / "audit.json"
    rc = mod.main(_argv(proto=proto, experiment_id="exp-static-high",
                        spec_path=spec_path, market=market, research_db=research_db,
                        research_root=root, holdout_flag=True, out=out))
    assert rc == 1, out.read_text(encoding="utf-8")
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["rerun"]["holdout_skipped"] == "static_high"
    assert payload["rerun"]["status"] == "skipped"
    high = {f["code"] for f in payload["findings"] if f["severity"] == "high"}
    assert "pbo_unavailable_on_pass" in high

    conn = sqlite3.connect(research_db)
    try:
        leases = conn.execute(
            "SELECT COUNT(*) FROM research_holdout_leases").fetchone()[0]
        events = [r[0] for r in conn.execute(
            "SELECT event FROM research_holdout_access").fetchall()]
    finally:
        conn.close()
    assert leases == 0, "静态 high 时⛔ 不得签发租约"
    assert not ({"issued", "opened", "consumed"} & set(events)), events


def test_static_clean_with_holdout_consumes_exactly_one_lease(tmp_path):
    mod, market, research_db, proto, spec, spec_path, root = _prepare(tmp_path, end_index=-1)
    result = _expected_metrics(mod, market, proto, spec)
    assert result["verdict"] == "INVALID"        # 小面板 ⇒ 确定性 INVALID
    _record(research_db, experiment_id="exp-sealed-ok", proto=proto, spec=spec,
            result=result)

    out = tmp_path / "audit.json"
    rc = mod.main(_argv(proto=proto, experiment_id="exp-sealed-ok",
                        spec_path=spec_path, market=market, research_db=research_db,
                        research_root=root, holdout_flag=True, out=out))
    assert rc == 0, out.read_text(encoding="utf-8")
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["rerun"]["lease_status"] == "consumed"
    assert payload["rerun"]["metrics_diff_count"] == 0

    conn = sqlite3.connect(research_db)
    try:
        rows = conn.execute(
            "SELECT status, COUNT(*) FROM research_holdout_leases GROUP BY status"
        ).fetchall()
        events = [r[0] for r in conn.execute(
            "SELECT event FROM research_holdout_access").fetchall()]
    finally:
        conn.close()
    assert rows == [("consumed", 1)]
    assert events.count("issued") == 1
    assert events.count("opened") == 1
    assert events.count("consumed") == 1


# ── 4. 异常路径：worker 崩溃 ⇒ expire + rc2；finish 失败 ⇒ 不静默 ───────────
def _sealed_clean_case(tmp_path):
    mod, market, research_db, proto, spec, spec_path, root = _prepare(tmp_path, end_index=-1)
    result = _expected_metrics(mod, market, proto, spec)
    _record(research_db, experiment_id="exp-exc", proto=proto, spec=spec, result=result)
    return mod, market, research_db, proto, spec_path, root


def test_worker_crash_expires_lease_and_writes_error_json(tmp_path, monkeypatch):
    mod, market, research_db, proto, spec_path, root = _sealed_clean_case(tmp_path)

    def boom(job):
        return {"ok": False, "error_type": "Boom", "error": "simulated worker crash"}

    monkeypatch.setattr(mod, "_spawn_worker", boom)
    out = tmp_path / "crash.json"
    rc = mod.main(_argv(proto=proto, experiment_id="exp-exc", spec_path=spec_path,
                        market=market, research_db=research_db, research_root=root,
                        holdout_flag=True, out=out))
    assert rc == 2
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert any(f["code"] == "rerun_error" and f["severity"] == "high"
               for f in payload["findings"])
    assert payload["rerun"]["error_type"] == "Boom"
    assert payload["rerun"]["lease_status"] == "expired"

    conn = sqlite3.connect(research_db)
    try:
        rows = conn.execute(
            "SELECT status, COUNT(*) FROM research_holdout_leases GROUP BY status").fetchall()
        events = [r[0] for r in conn.execute(
            "SELECT event FROM research_holdout_access").fetchall()]
    finally:
        conn.close()
    assert rows == [("expired", 1)], "worker 崩溃后租约必须 expire，⛔ 不许留在 in_progress"
    assert events.count("expired") == 1


def test_holdout_finish_failure_is_not_silent(tmp_path, monkeypatch):
    mod, market, research_db, proto, spec_path, root = _sealed_clean_case(tmp_path)

    def bad_finish(*args, **kwargs):
        raise RuntimeError("simulated finish failure")

    monkeypatch.setattr(mod.holdout, "finish", bad_finish)
    out = tmp_path / "finish-fail.json"
    rc = mod.main(_argv(proto=proto, experiment_id="exp-exc", spec_path=spec_path,
                        market=market, research_db=research_db, research_root=root,
                        holdout_flag=True, out=out))
    assert rc == 2
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert any(f["code"] == "holdout_finish_failed" and f["severity"] == "high"
               for f in payload["findings"])
    assert payload["rerun"]["lease_status"] == "expired"

    conn = sqlite3.connect(research_db)
    try:
        rows = conn.execute(
            "SELECT status, COUNT(*) FROM research_holdout_leases GROUP BY status").fetchall()
        events = [r[0] for r in conn.execute(
            "SELECT event FROM research_holdout_access").fetchall()]
    finally:
        conn.close()
    assert rows == [("expired", 1)]
    assert events.count("expired") == 1


# ── 5. 封存段但未传 --holdout ⇒ worker 的 require_allowed 拒绝并记 denied ────
def test_sealed_experiment_without_holdout_is_denied_by_worker(tmp_path):
    mod, market, research_db, proto, spec, spec_path, root = _prepare(tmp_path, end_index=-1)
    lock = protocol.coerce_date(proto["holdout_lock_date"], "lock")
    assert protocol.coerce_date(spec["end"], "end") > lock

    result = {"verdict": "INVALID", "gate_margins": {},
              "metrics": {"verdict": "INVALID", "n_trials": 0}}
    _record(research_db, experiment_id="exp-sealed", proto=proto, spec=spec,
            result=result)

    rc = mod.main(_argv(proto=proto, experiment_id="exp-sealed", spec_path=spec_path,
                        market=market, research_db=research_db, research_root=root,
                        holdout_flag=False))
    assert rc == 2

    conn = sqlite3.connect(research_db)
    try:
        details = [r[0] for r in conn.execute(
            "SELECT detail FROM research_holdout_access WHERE event='denied'").fetchall()]
    finally:
        conn.close()
    assert any("missing_lease" in (d or "") for d in details), details
