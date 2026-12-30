# -*- coding: utf-8 -*-
"""调参作业：预算、每 trial 入账、DSR 的 n_trials 递增、从不改策略库。

评测器在本文件里被替换成确定性的假实现（评测本身由 walk_forward 测试覆盖），
这样断言咬的是**编排**：预算是否真的拦住、每个变体是否各自入账、INVALID 是否
按台账口径不烧 trial、调参前后策略库是否逐字节不变。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts import strategy_tune as st  # noqa: E402
from src.research import ledger, strategy_library as lib  # noqa: E402
from src.research.spec import canonical_hash, validate_spec  # noqa: E402

PROTO = "a1b2c3d4e5f6"
START, END, GIT = "2024-01-01", "2024-06-30", "deadbeef"


def _spec(**over) -> dict:
    spec = {
        "spec_version": 1, "universe": "all", "start": START, "end": END,
        "score": {"terms": [
            {"factor": "ret", "params": {"days": 5}, "weight": 1.0,
             "transform": "rank"}],
            "winsor": [0.01, 0.99], "nan_policy": "drop"},
        "portfolio": {"top_k": 5, "weighting": "equal", "rebalance_days": 5,
                      "max_weight": 1.0, "industry_cap": 1.0},
        "regime": None,
        "risk": {"stop_loss_pct": None, "trailing_pct": None,
                 "time_stop_days": None, "cash_floor": 0.0},
        "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
        "benchmark": "000300",
    }
    spec.update(over)
    return validate_spec(spec)


@pytest.fixture()
def env(tmp_path, monkeypatch):
    root = tmp_path / "research"
    root.mkdir()
    lib.create("demo", _spec(), protocol_id=PROTO, data_start=START,
               data_end=END, git_sha=GIT, author="human", root=root)
    monkeypatch.setattr(st.protocol, "load",
                        lambda pid: {"protocol_id": pid, "family": "fam",
                                     "label_horizon": 5, "thresholds": {}})
    monkeypatch.setattr(st.panel, "load_panel",
                        lambda *a, **k: object())
    return root, root / "ledger.db"


def _fake_eval(verdict="PASS"):
    def evaluate(df, spec, proto, *, family_trial_count=None, spec_hash=None):
        k = spec["portfolio"]["top_k"]
        return {"verdict": verdict,
                "metrics": {"ls_sharpe_net": k * 0.1,
                            "max_drawdown_net": -0.1, "turnover_daily": 0.1,
                            "n_trials": family_trial_count},
                "gate_margins": {"g": 0.1}}
    return evaluate


def _rows(db: Path) -> list[dict]:
    conn = sqlite3.connect(db)
    try:
        return [dict(zip(("verdict", "metrics"), row))
                for row in conn.execute(
                    "SELECT verdict, metrics_json FROM research_experiments"
                    " ORDER BY rowid")]
    finally:
        conn.close()


def test_grid_is_a_cartesian_product_with_whitelisted_paths():
    grid = {"portfolio.top_k": [5, 10], "risk.stop_loss_pct": [None, 0.05]}
    variants = st.expand_grid(grid)
    assert len(variants) == 4
    with pytest.raises(st.GridError):
        st.expand_grid({"universe": ["all"]})
    with pytest.raises(st.GridError):
        st.expand_grid({"portfolio.top_k": []})


def test_factor_level_paths_validate_and_dedupe():
    base = _spec()
    built = st.build_variants(base, [
        {"score.terms.0.weight": 0.5,
         "score.terms.0.transform": "z"}])
    assert built[0][1]["score"]["terms"][0]["weight"] == 0.5
    with pytest.raises(st.GridError, match="spec 非法"):
        st.build_variants(base, [{"score.terms.0.factor": "nope"}])
    with pytest.raises(st.GridError, match="重复条件"):
        st.build_variants(base, [
            {"score.terms.0.params.days": 5},
            {"score.terms.0.weight": 1.0}])
    with pytest.raises(st.GridError, match="下标越界"):
        st.build_variants(base, [{"score.terms.9.weight": 1.0}])


def test_market_db_cannot_be_the_research_ledger(env, tmp_path):
    root, _db = env
    market = tmp_path / "market.db"
    sqlite3.connect(str(market)).close()
    with pytest.raises(st.GridError, match="市场库"):
        st.run(name="demo", version=1, protocol_id=PROTO,
               grid={"portfolio.top_k": [5]}, max_trials=1,
               root=str(root), db=str(market), market_db=str(market))


def test_stop_on_pass_stops_and_reports_remaining(env, monkeypatch):
    root, db = env
    seq = iter(["FAIL", "PASS", "FAIL"])

    def evaluate(df, spec, proto, *, family_trial_count=None, spec_hash=None):
        return {"verdict": next(seq), "metrics": {"ls_sharpe_net": 0.1},
                "gate_margins": {}}

    monkeypatch.setattr(st.walk_forward, "evaluate", evaluate)
    out = st.run(name="demo", version=1, protocol_id=PROTO,
                 variants=[{"portfolio.top_k": 5},
                           {"portfolio.top_k": 10},
                           {"portfolio.top_k": 15}],
                 max_trials=3, root=str(root), db=str(db),
                 stop_on_pass=True)
    assert out["n_trials"] == 2
    assert out["n_remaining"] == 1
    assert out["stopped_on"]["verdict"] == "PASS"
    assert len(_rows(db)) == 2


def test_budget_overrun_refuses_before_writing_anything(env):
    root, db = env
    with pytest.raises(st.GridError, match="超过"):
        st.run(name="demo", version=1, protocol_id=PROTO,
               grid={"portfolio.top_k": [1, 2, 3],
                     "risk.cash_floor": [0.0, 0.1]},
               max_trials=5, root=str(root), db=str(db))
    assert not db.exists()


def test_each_trial_is_recorded_and_n_trials_increments(env, monkeypatch):
    root, db = env
    monkeypatch.setattr(st.walk_forward, "evaluate", _fake_eval())
    out = st.run(name="demo", version=1, protocol_id=PROTO,
                 grid={"portfolio.top_k": [5, 10],
                       "risk.stop_loss_pct": [None, 0.05]},
                 max_trials=4, root=str(root), db=str(db))
    rows = _rows(db)
    assert len(rows) == 4
    assert [json.loads(r["metrics"])["n_trials"] for r in rows] == [1, 2, 3, 4]
    assert out["applied"] is False
    # 排名是描述性的：top_k=10 的臂 Sharpe 更高，排第一
    assert out["ranking"][0]["params"]["portfolio.top_k"] == 10


def test_tuning_does_not_touch_the_library(env, monkeypatch):
    root, db = env
    before = lib.library_path(root).read_bytes()
    monkeypatch.setattr(st.walk_forward, "evaluate", _fake_eval())
    st.run(name="demo", version=1, protocol_id=PROTO,
           grid={"portfolio.top_k": [5, 10]},
           max_trials=2, root=str(root), db=str(db))
    assert lib.library_path(root).read_bytes() == before


def test_invalid_verdict_does_not_burn_a_trial(env, monkeypatch):
    root, db = env
    monkeypatch.setattr(st.walk_forward, "evaluate", _fake_eval("INVALID"))
    st.run(name="demo", version=1, protocol_id=PROTO,
           grid={"portfolio.top_k": [5, 10]},
           max_trials=2, root=str(root), db=str(db))
    rows = _rows(db)
    assert [r["verdict"] for r in rows] == ["INVALID", "INVALID"]
    assert [json.loads(r["metrics"])["n_trials"] for r in rows] == [0, 0]


def test_dry_run_writes_nothing(env):
    root, db = env
    out = st.run(name="demo", version=1, protocol_id=PROTO,
                 grid={"portfolio.top_k": [5, 10]},
                 max_trials=2, root=str(root), db=str(db), dry_run=True)
    assert out["dry_run"] is True and out["n_trials"] == 2
    assert not db.exists()


def test_invalid_variant_is_refused_before_any_run(env):
    root, db = env
    with pytest.raises(st.GridError, match="spec 非法"):
        st.run(name="demo", version=1, protocol_id=PROTO,
               grid={"portfolio.weighting": ["nope"]},
               max_trials=2, root=str(root), db=str(db))
    assert not db.exists()


def test_real_evaluator_end_to_end(tmp_path, monkeypatch):
    """不 mock 评测器：真 panel + 真 walk_forward，跑 2 个 trial。"""
    from datetime import date as _date
    from tests.test_run_strategy_backtest import (
        _DATES, _draft, _mk_market_db, _spec_doc)
    from src.research import protocol

    root = tmp_path / "research"
    root.mkdir()
    market = _mk_market_db(tmp_path / "market.db")
    start = _DATES[0].strftime("%Y-%m-%d")
    end = _DATES[560].strftime("%Y-%m-%d")
    spec = _spec_doc(start, end)
    proto = protocol.register(_draft(canonical_hash(spec)), out_dir=root,
                              db_path=market, today=_date(2026, 12, 6))
    lib.create("real", spec, protocol_id=proto["protocol_id"],
               data_start=start, data_end=end, git_sha="deadbeef",
               author="human", root=root)
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))

    before = lib.library_path(root).read_bytes()
    out = st.run(name="real", version=1, protocol_id=proto["protocol_id"],
                 grid={"portfolio.top_k": [3, 5]}, max_trials=2,
                 root=str(root), db=str(root / "ledger.db"),
                 market_db=str(market))
    assert out["n_trials"] == 2
    assert all(t["verdict"] in ("PASS", "WEAK_PASS", "FAIL", "INVALID")
               for t in out["trials"])
    assert lib.library_path(root).read_bytes() == before
    rows = _rows(root / "ledger.db")
    assert len(rows) == 2
