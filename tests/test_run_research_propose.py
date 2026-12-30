# -*- coding: utf-8 -*-
"""``scripts/run_research_propose.py`` 的行为判据（R6b）。

每条都咬一个**具体失效方向**：

- 提示词里**没有**任何判分阈值键（D4）；用一条「故意注入 rank_ic」的正控证明
  这个断言不是恒真；
- ``cost_governor.reserve`` 返回 ``None`` ⇒ **不调用 LLM**、rc 0；
- ``state=degraded`` ⇒ 不调用 LLM；
- LLM 给的 spec 非法 ⇒ **不登记**（没有 protocols/preregistry）；
- 系统填的 draft：``thresholds`` 不出现、``folds.min_test_folds`` 与默认表同数字、
  ``implemented_by.hash == canonical_hash(spec)``；
- ``--dry-run`` ⇒ 不调 LLM、不碰 control DB。
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.agent import factor_library as fl  # noqa: E402
from src.research import ledger, protocol  # noqa: E402


def _load():
    path = _ROOT / "scripts" / "run_research_propose.py"
    spec = importlib.util.spec_from_file_location("r6b_propose_test", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _threshold_keys(obj, out=None):
    out = set() if out is None else out
    if isinstance(obj, dict):
        for key, value in obj.items():
            out.add(str(key))
            _threshold_keys(value, out)
    elif isinstance(obj, list):
        for value in obj:
            _threshold_keys(value, out)
    return out


def _mk_market(path: Path) -> Path:
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE stock_daily_qfq (code TEXT, date TEXT, close REAL)")
    rows = [(f"{i:06d}", f"2024-01-{i:02d}", 10.0 + i) for i in range(1, 21)]
    con.executemany("INSERT INTO stock_daily_qfq VALUES (?,?,?)", rows)
    con.commit()
    con.close()
    return path


_STAGE1 = {
    "family": "famX",
    "hypothesis": "现金流质量高的公司未来收益更高",
    "mechanism": "现金转换周期恶化意味着经营现金流被应收与存货占用，"
                 "这种恶化会在随后若干交易日内被市场重新定价，因此截面排序有预测力。",
    "mechanism_signature": {"metric": "rank_ic_next_day", "op": ">",
                            "threshold": 0.0, "where": "train"},
    "label_horizon": 5,
}

_VALID_SPEC = {
    "spec_version": 1,
    "universe": "all",
    "score": {"terms": [{"factor": "ret", "params": {"days": 5},
                         "weight": 1.0, "transform": "z"}]},
    "portfolio": {"top_k": 2, "weighting": "equal", "rebalance_days": 5,
                  "max_weight": 1.0, "industry_cap": 1.0},
    "regime": None,
    "risk": {"stop_loss_pct": None, "trailing_pct": None,
             "time_stop_days": None, "cash_floor": 0.0},
    "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
    "benchmark": "equal_weight_all",
}

_CTX = {
    "factors": [{"name": "ret", "params": {"days": {"min": 2, "max": 250,
                                                   "default": 20}}}],
    "raw_columns": [{"name": "close"}],
    "families": [{"family": "famX", "n_protocols": 1, "n_experiments": 0,
                  "last_verdict": None}],
    "ledger": {"available": True, "n_experiments": 0, "families": []},
    "bad_protocols": 0,
}


def test_prompts_contain_no_threshold_keys():
    mod = _load()
    stage1 = mod.render_stage1_prompt(_CTX)
    stage2 = mod.render_stage2_prompt(_CTX, _STAGE1)
    keys = _threshold_keys(mod.DEFAULT_THRESHOLDS)
    assert "rank_ic" in keys and "pbo_max" in keys  # 表里确实有这些键
    for prompt in (stage1, stage2):
        for key in keys:
            # 按 **JSON 键** 判：``"rank_ic"`` 是阈值表键；
            # ``"rank_ic_next_day"`` 是 LLM 自己的 metric 名，不是阈值泄露。
            assert f'"{key}"' not in prompt, f"提示词泄露了阈值键 {key!r}"
        assert json.dumps(mod.DEFAULT_THRESHOLDS, sort_keys=True) not in prompt

    # 正控：把同一个键注入上下文 ⇒ 上面的断言会变红（证明它不是恒真）。
    leaky_ctx = dict(_CTX)
    leaky_ctx["ledger"] = {"available": True, "n_experiments": 1,
                           "families": [{"family": "famX", "rank_ic": 0.02}]}
    leaky = mod.render_stage1_prompt(leaky_ctx)
    assert '"rank_ic"' in leaky


def test_real_factor_library_also_has_no_threshold_keys():
    """真实词典（不是测试构造的 mini ctx）也不能带出阈值键。"""
    mod = _load()
    ctx = dict(_CTX)
    ctx["factors"] = fl.list_factors()
    ctx["raw_columns"] = fl.raw_columns()
    prompt = mod.render_stage1_prompt(ctx)
    for key in _threshold_keys(mod.DEFAULT_THRESHOLDS):
        assert f'"{key}"' not in prompt, f"真实词典泄露阈值键 {key!r}"


def test_ledger_summary_excludes_rows_past_the_lock(tmp_path):
    """提示词里的训练段摘要必须按 data_end <= lock 过滤（封存段行不进提示词）。"""
    mod = _load()
    conn = sqlite3.connect(tmp_path / "ledger.db")
    jsonl = tmp_path / "experiments.jsonl"
    try:
        ledger.record(conn, {
            "protocol_id": "p-train", "spec_hash": "s1", "git_sha": "g",
            "data_start": "2023-01-01", "data_end": "2024-01-01",
            "mechanism_family": "fam", "metrics_json": {},
            "gate_margins_json": {}, "verdict": "FAIL",
            "duration_s": 0.1}, jsonl_path=jsonl)
        ledger.record(conn, {
            "protocol_id": "p-sealed", "spec_hash": "s2", "git_sha": "g",
            "data_start": "2023-01-01", "data_end": "2024-09-01",
            "mechanism_family": "fam", "metrics_json": {},
            "gate_margins_json": {}, "verdict": "PASS",
            "duration_s": 0.1}, jsonl_path=jsonl)
        summary = mod.build_ledger_summary(conn, "2024-06-01")
    finally:
        conn.close()
    assert summary["n_experiments"] == 1
    assert summary["families"][0]["verdict_counts"] == {"FAIL": 1}
    assert summary["families"][0]["last_verdict"] == "FAIL"


def test_estimate_input_tokens_has_a_floor_and_scales():
    mod = _load()
    assert mod.estimate_input_tokens("") == mod.EST_IN_FLOOR
    assert mod.estimate_input_tokens("x" * 100_000) > 100_000


def test_ledger_summary_fails_closed_without_lock(tmp_path):
    """拿不到封存锁 ⇒ 台账摘要整段不可用（⛔ 不印未过滤的行）。"""
    mod = _load()
    conn = sqlite3.connect(tmp_path / "ledger.db")
    jsonl = tmp_path / "experiments.jsonl"
    try:
        ledger.record(conn, {
            "protocol_id": "p", "spec_hash": "s", "git_sha": "g",
            "data_start": "2023-01-01", "data_end": "2024-02-01",
            "mechanism_family": "sealed_fam", "metrics_json": {},
            "gate_margins_json": {}, "verdict": "FAIL",
            "duration_s": 0.1}, jsonl_path=jsonl)
        summary = mod.build_ledger_summary(conn, None)
    finally:
        conn.close()
    assert summary["available"] is False
    assert summary["families"] == []
    assert summary["reason"] == "lock_unavailable"


def test_reserve_estimate_covers_the_measured_two_stage_call(tmp_path, monkeypatch):
    """实测两次 provider 调用合计 36,473 输入 tokens；旧固定 12,000 低估 3×。"""
    mod = _load()
    market = _mk_market(tmp_path / "market.db")
    seen: dict = {}

    def fake_reserve(conn, day, agent_id, est_in, est_out):
        seen.update(est_in=est_in, est_out=est_out)
        return None

    monkeypatch.setattr(mod.cost_governor, "reserve", fake_reserve)
    result = mod.propose_one(root=tmp_path / "research", market_db=market,
                             control_db=tmp_path / "control.db",
                             day="2026-12-06", client=object())
    assert result["status"] == "budget_exhausted"
    assert seen["est_in"] >= mod.EST_IN_FLOOR >= 40_000
    assert seen["est_in"] > 36_473
    assert seen["est_out"] == mod.EST_OUT


def test_happy_path_registers_protocol_and_system_fills(tmp_path, monkeypatch):
    """正控：合法 LLM JSON ⇒ 协议落盘，系统字段由系统填，且提示词接缝无阈值。"""
    mod = _load()
    market = _mk_market(tmp_path / "market.db")
    root = tmp_path / "research"
    prompts: list[tuple[str, str]] = []

    def fake_llm(stage, prompt, _schema, _client):
        prompts.append((stage, prompt))
        if stage == "stage1":
            return {"ok": True, "parsed": dict(_STAGE1)}
        return {"ok": True, "parsed": {"spec": json.loads(json.dumps(_VALID_SPEC))}}

    monkeypatch.setattr(mod, "call_llm", fake_llm)
    monkeypatch.setattr(mod.cost_governor, "reserve", lambda *a, **k: 1)
    monkeypatch.setattr(mod.cost_governor, "settle", lambda *a, **k: None)

    result = mod.propose_one(root=root, market_db=market,
                             control_db=tmp_path / "control.db",
                             day="2026-12-06", client=object())
    assert result["status"] == "ok"
    pid = result["protocol_id"]
    assert (root / "protocols" / f"{pid}.json").is_file()
    assert (root / "specs" / f"{result['spec_hash']}.json").is_file()
    loaded = protocol.load(pid, dir=root)
    assert loaded["family"] == "famX"
    assert loaded["implemented_by"]["hash"] == result["spec_hash"]
    assert loaded["holdout_lock_date"] == "2024-01-17"
    # 系统填的阈值：与 DEFAULT_THRESHOLDS 同表；embargo 由 label_horizon=5 求值
    assert loaded["thresholds"]["pass"] == mod.DEFAULT_THRESHOLDS["pass"]
    assert loaded["thresholds"]["weak"] == mod.DEFAULT_THRESHOLDS["weak"]
    assert loaded["thresholds"]["min_test_folds"] == int(
        mod.DEFAULT_THRESHOLDS["min_test_folds"])
    assert loaded["thresholds"]["embargo_days"] == 21
    assert "thresholds" not in json.loads(
        (root / "specs" / f"{result['spec_hash']}.json").read_text(encoding="utf-8"))

    # D4 在 **fake-LLM 接缝**断言：两阶段真正送出去的 prompt 里没有阈值键。
    assert [stage for stage, _ in prompts] == ["stage1", "stage2"]
    keys = _threshold_keys(mod.DEFAULT_THRESHOLDS)
    for _stage, prompt in prompts:
        for key in keys:
            assert f'"{key}"' not in prompt, f"接缝泄露阈值键 {key!r}"


def test_blocked_family_is_refused_before_stage2(tmp_path, monkeypatch):
    mod = _load()
    market = _mk_market(tmp_path / "market.db")
    root = tmp_path / "research"
    prompts: list[tuple[str, str]] = []

    def fake_llm(stage, prompt, _schema, _client):
        prompts.append((stage, prompt))
        if stage == "stage1":
            return {"ok": True, "parsed": dict(_STAGE1)}
        raise AssertionError("blocked family ⛔ 不得进入 stage2")

    monkeypatch.setattr(mod, "call_llm", fake_llm)
    monkeypatch.setattr(mod.cost_governor, "reserve", lambda *a, **k: 1)
    monkeypatch.setattr(mod.cost_governor, "settle", lambda *a, **k: None)
    result = mod.propose_one(root=root, market_db=market,
                             control_db=tmp_path / "control.db",
                             day="2026-12-06", client=object(),
                             blocked_families=["famX"])
    assert result["status"] == "blocked_family"
    assert [stage for stage, _ in prompts] == ["stage1"]
    assert "famX" in prompts[0][1]  # 只有族名，不含阈值
    assert not (root / "protocols").exists()
    assert not (root / "specs").exists()


def test_reserve_none_skips_llm(tmp_path, monkeypatch):
    mod = _load()
    market = _mk_market(tmp_path / "market.db")
    root = tmp_path / "research"

    monkeypatch.setattr(mod.cost_governor, "reserve",
                        lambda *a, **k: None)

    def boom(*_a, **_k):
        raise AssertionError("reserve 返回 None 时 ⛔ 不得调用 LLM")

    monkeypatch.setattr(mod, "call_llm", boom)
    result = mod.propose_one(root=root, market_db=market,
                             control_db=tmp_path / "control.db",
                             day="2026-12-06", client=object())
    assert result["status"] == "budget_exhausted"
    assert not (root / "protocols").exists()


def test_degraded_state_skips_llm(tmp_path, monkeypatch):
    mod = _load()
    market = _mk_market(tmp_path / "market.db")
    monkeypatch.setattr(mod.cost_governor, "state", lambda *a, **k: "degraded")

    def boom(*_a, **_k):
        raise AssertionError("degraded 时 ⛔ 不得调用 LLM")

    monkeypatch.setattr(mod, "call_llm", boom)
    monkeypatch.setattr(mod.cost_governor, "reserve", boom)
    result = mod.propose_one(root=tmp_path / "research", market_db=market,
                             control_db=tmp_path / "control.db",
                             day="2026-12-06", client=object())
    assert result["status"] == "degraded"


def test_invalid_spec_is_not_registered(tmp_path, monkeypatch):
    mod = _load()
    market = _mk_market(tmp_path / "market.db")
    root = tmp_path / "research"
    monkeypatch.setattr(mod.cost_governor, "reserve", lambda *a, **k: 1)
    monkeypatch.setattr(mod.cost_governor, "settle",
                        lambda *a, **k: None)

    def fake_llm(stage, _prompt, _schema, _client):
        if stage == "stage1":
            return {"ok": True, "parsed": dict(_STAGE1)}
        return {"ok": True, "parsed": {"spec": {"bogus": 1}}}

    monkeypatch.setattr(mod, "call_llm", fake_llm)
    result = mod.propose_one(root=root, market_db=market,
                             control_db=tmp_path / "control.db",
                             day="2026-12-06", client=object())
    assert result["status"] == "invalid_spec"
    assert not (root / "protocols").exists()
    assert not (root / "preregistry.jsonl").exists()
    assert not (root / "specs").exists()


def test_invalid_llm_output_is_not_registered(tmp_path, monkeypatch):
    mod = _load()
    market = _mk_market(tmp_path / "market.db")
    root = tmp_path / "research"
    monkeypatch.setattr(mod.cost_governor, "reserve", lambda *a, **k: 1)
    monkeypatch.setattr(mod.cost_governor, "settle", lambda *a, **k: None)
    monkeypatch.setattr(
        mod, "call_llm",
        lambda stage, p, s, c: {"ok": False, "errors": ["bad json"], "raw": "{"})
    result = mod.propose_one(root=root, market_db=market,
                             control_db=tmp_path / "control.db",
                             day="2026-12-06", client=object())
    assert result["status"] == "invalid_llm"
    assert not (root / "protocols").exists()


def test_build_draft_lets_the_system_fill_thresholds():
    mod = _load()
    spec = mod.fill_spec(_VALID_SPEC, "2021-01-01", "2024-09-25")
    draft = mod.build_draft(_STAGE1, spec, date(2024, 9, 25))
    assert "thresholds" not in draft
    assert draft["folds"]["min_test_folds"] == int(
        mod.DEFAULT_THRESHOLDS["min_test_folds"])
    assert draft["implemented_by"]["hash"] == mod.canonical_hash(spec)
    assert draft["universe"] == spec["universe"]
    assert draft["benchmark"] == spec["benchmark"]
    assert draft["holdout_lock_date"] == "2024-09-25"


def test_dry_run_does_not_call_llm_or_touch_control_db(tmp_path, monkeypatch):
    mod = _load()
    root = tmp_path / "research"
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))
    market = _mk_market(tmp_path / "market.db")
    control = tmp_path / "control.db"
    out = tmp_path / "out"

    def boom(*_a, **_k):
        raise AssertionError("--dry-run ⛔ 不得调用 LLM")

    monkeypatch.setattr(mod, "call_llm", boom)
    rc = mod.main(["--dry-run", "--db", str(market),
                   "--control-db", str(control), "--out", str(out)])
    assert rc == 0
    assert not control.exists()
    assert not (root / "protocols").exists()
    payload = json.loads(
        (out / f"{date.today().isoformat()}-dry-run.json").read_text(
            encoding="utf-8"))
    assert payload["status"] == "dry_run"
    assert payload["stage1_prompt"]
    assert payload["ledger_filtered"] is True


def test_dry_run_filters_sealed_ledger_rows(tmp_path, monkeypatch):
    """dry-run 打印的提示词也必须按 data_end <= 封存锁过滤。"""
    mod = _load()
    root = tmp_path / "research"
    root.mkdir()
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))
    conn = sqlite3.connect(root / "ledger.db")
    jsonl = tmp_path / "experiments.jsonl"
    try:
        ledger.record(conn, {
            "protocol_id": "p-train", "spec_hash": "s1", "git_sha": "g",
            "data_start": "2023-01-01", "data_end": "2024-01-10",
            "mechanism_family": "train_fam", "metrics_json": {},
            "gate_margins_json": {}, "verdict": "FAIL",
            "duration_s": 0.1}, jsonl_path=jsonl)
        ledger.record(conn, {
            "protocol_id": "p-sealed", "spec_hash": "s2", "git_sha": "g",
            "data_start": "2023-01-01", "data_end": "2024-02-01",
            "mechanism_family": "sealed_fam", "metrics_json": {},
            "gate_margins_json": {}, "verdict": "PASS",
            "duration_s": 0.1}, jsonl_path=jsonl)
    finally:
        conn.close()
    market = _mk_market(tmp_path / "market.db")  # lock = 2024-01-17
    out = tmp_path / "out"
    rc = mod.main(["--dry-run", "--db", str(market),
                   "--control-db", str(tmp_path / "control.db"),
                   "--out", str(out)])
    assert rc == 0
    payload = json.loads(
        (out / f"{date.today().isoformat()}-dry-run.json").read_text(
            encoding="utf-8"))
    assert payload["ledger_filtered"] is True
    prompt = payload["stage1_prompt"]
    assert "train_fam" in prompt
    assert "sealed_fam" not in prompt


def _claim_env(tmp_path, monkeypatch):
    from src.research.ingest import claims as claims_mod
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    monkeypatch.setenv("FINAGENT_RESEARCH_INBOX", str(inbox))
    doc = inbox / "report.txt"
    text = "净利润增长 12.3%"
    doc.write_text(text, encoding="utf-8")
    conn = claims_mod.connect(tmp_path / "claims.db")
    cid = claims_mod.add_claim(
        conn, doc=str(doc), page_text=text, page=1,
        span_start=text.index("12.3"), span_end=text.index("12.3%") + 5,
        entity="某公司", metric="净利润增速", period="2026Q3",
        value=12.3, unit="%", kind="fact", source="text")
    conn.close()
    return cid


def test_claims_path_registers_and_writes_sidecar(tmp_path, monkeypatch):
    mod = _load()
    from src.research import hypothesis as hyp_mod
    from src.research.ingest import claims as claims_mod
    cid = _claim_env(tmp_path, monkeypatch)
    cconn = claims_mod.connect(tmp_path / "claims.db")
    try:
        evidence = hyp_mod.build_evidence(cconn, [cid])
    finally:
        cconn.close()
    market = _mk_market(tmp_path / "market.db")
    root = tmp_path / "research"
    stage1 = dict(_STAGE1)
    stage1.update({
        "hypothesis": "净利润增长 12.3% 值得作为待检验假设",
        "mechanism": "披露增速与 20 日动量同向时，盈利修正与资金流可能让强势股在随后数周继续跑赢，形成可检验的截面假设。",
        "mechanism_signature": {"metric": "ret", "op": ">", "threshold": 0.0,
                                "where": "train"},
        "evidence_claim_ids": [cid],
    })

    def fake_llm(stage, prompt, _schema, _client):
        if stage == "stage1":
            assert "## CLAIMS" in prompt
            return {"ok": True, "parsed": stage1}
        return {"ok": True, "parsed": {"spec": json.loads(json.dumps(_VALID_SPEC))}}

    monkeypatch.setattr(mod, "call_llm", fake_llm)
    monkeypatch.setattr(mod.cost_governor, "reserve", lambda *a, **k: 1)
    monkeypatch.setattr(mod.cost_governor, "settle", lambda *a, **k: None)
    out = mod.propose_one(root=root, market_db=market,
                          control_db=tmp_path / "control.db",
                          day="2026-12-06", client=object(), claims=evidence)
    assert out["status"] == "ok", out
    sidecar = list((root / "hypotheses").glob("*.json"))
    assert len(sidecar) == 1
    payload = json.loads(sidecar[0].read_text(encoding="utf-8"))
    assert payload["evidence_claim_ids"] == [cid]
    assert payload["protocol_id"] == out["protocol_id"]


def test_claims_path_rejects_a_forged_claim_before_stage2(tmp_path, monkeypatch):
    mod = _load()
    from src.research import hypothesis as hyp_mod
    from src.research.ingest import claims as claims_mod
    cid = _claim_env(tmp_path, monkeypatch)
    cconn = claims_mod.connect(tmp_path / "claims.db")
    try:
        evidence = hyp_mod.build_evidence(cconn, [cid])
    finally:
        cconn.close()
    market = _mk_market(tmp_path / "market.db")
    root = tmp_path / "research"
    calls = []

    def fake_llm(stage, prompt, _schema, _client):
        calls.append(stage)
        stage1 = dict(_STAGE1)
        stage1.update({"hypothesis": "净利润增长 12.3%",
                       "evidence_claim_ids": ["forged"]})
        return {"ok": True, "parsed": stage1}

    monkeypatch.setattr(mod, "call_llm", fake_llm)
    monkeypatch.setattr(mod.cost_governor, "reserve", lambda *a, **k: 1)
    monkeypatch.setattr(mod.cost_governor, "settle", lambda *a, **k: None)
    out = mod.propose_one(root=root, market_db=market,
                          control_db=tmp_path / "control.db",
                          day="2026-12-06", client=object(), claims=evidence)
    assert out["status"] == "invalid_claims"
    assert calls == ["stage1"]
    assert not (root / "protocols").exists()
