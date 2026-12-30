# -*- coding: utf-8 -*-
"""``src.research.memo`` 的判据（R6a）。

四条负控必须都能咬：

1. 幻觉数字（``3.7%`` 不在 fact 集合）⇒ 拒收；
2. 自算数字（``2.0% 的两倍 = 4.0%``）⇒ 拒收；
3. 承诺词（``保证盈利``）⇒ 拒收；
4. 空 bundle ⇒ ``no_facts`` 且**不调用** llm_fn（用一个会抛异常的函数证明）。

正控同样必须绿：年份/日期/fact_id/章节编号豁免；``1.`` 开头的章节号不得误报。
此外锁死 bundle 的来源：fact 的 value 是台账原值（不是显示串、不是 LLM 文本）。
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from src.research import ledger
from src.research.memo import (
    build_fact_bundle,
    display_fact_value,
    memo_number_audit,
    render_memo,
)

_NOW = "2023-12-29"


def _bundle(**extra) -> dict:
    facts = [
        {"fact_id": "F001", "label": "rank_ic", "value": 0.0201, "unit": "pct",
         "source": "test.metrics.rank_ic", "as_of": _NOW},
        {"fact_id": "F002", "label": "samples", "value": 12, "unit": "count",
         "source": "test.samples", "as_of": _NOW},
    ]
    facts.extend(extra.get("facts", []))
    return {"facts": facts, "meta": {"as_of": _NOW}}


def _boom(*_args, **_kwargs):
    raise AssertionError("llm_fn 不得被调用")


# ── memo_number_audit: 正控 ─────────────────────────────────────────────────
def test_audit_accepts_fact_numbers():
    text = "# 研究备忘录\n\n## 概览\n\nIC 为 2.0%，样本 12。\n"
    out = memo_number_audit(text, _bundle())
    assert out["ok"] is True
    assert out["violations"] == []


def test_audit_exempts_dates_years_fact_ids_and_section_numbers():
    text = (
        "## 1. 概览\n\n"
        "1. 第一条：2026-12-06、19xx、F001、第 3 节都不算数字。\n"
        "（2）第二条：IC 2.0%，样本 12。\n"
    )
    out = memo_number_audit(text, _bundle())
    assert out["ok"] is True, out["violations"]
    assert out["violations"] == []


def test_audit_accepts_unit_suffixes_from_facts():
    bundle = _bundle(facts=[
        {"fact_id": "F003", "label": "capacity", "value": 5.2, "unit": "yi",
         "source": "t", "as_of": _NOW},
        {"fact_id": "F004", "label": "ratio", "value": 3.5, "unit": "multiple",
         "source": "t", "as_of": _NOW},
        {"fact_id": "F005", "label": "amount", "value": 1200.0, "unit": "wan",
         "source": "t", "as_of": _NOW},
        {"fact_id": "F006", "label": "days", "value": 250, "unit": "days",
         "source": "t", "as_of": _NOW},
    ])
    text = "容量 5.20亿元，约为 3.5倍，成交额 1200万，测试段 250日。\n"
    out = memo_number_audit(text, bundle)
    assert out["ok"] is True, out["violations"]


def test_audit_rejects_line_leading_decimal():
    # H1：行首小数不是章节号。旧实现用 _DOTTED_NUM_RE 把它当章节号吞掉。
    for text in ("3.7 倍于基线 IC，样本 12。\n",
                 "3.7 于基线 IC，样本 12。\n"):
        out = memo_number_audit(text, _bundle())
        assert out["ok"] is False, text
        assert any(v["token"].startswith("3.7") for v in out["violations"]), out


def test_audit_rejects_heading_leading_decimal():
    # H1：标题首数字若是小数，不是章节号，必须审计。
    out = memo_number_audit("## 3.7 倍提升\n\nIC 2.0%。\n", _bundle())
    assert out["ok"] is False
    assert any(v["token"].startswith("3.7") for v in out["violations"]), out


def test_audit_does_not_treat_multilevel_number_as_section():
    # 小数永远不是章节号：1.2 在标题里也要审计（fail-closed）。
    out = memo_number_audit("## 1.2 方法\n", _bundle())
    assert out["ok"] is False
    assert any(v["token"] == "1.2" for v in out["violations"]), out


def test_audit_rejects_year_like_counts_with_quantifiers():
    # H2：2026 后接量词时不是年份，必须审计。
    for text in ("共 2026 条样本。\n", "共 2026 笔交易。\n",
                 "共 2026 家门店。\n", "共 2026 项。\n",
                 "共 2026 张。\n", "共 2026 个。\n"):
        out = memo_number_audit(text, _bundle())
        assert out["ok"] is False, text
        assert any("2026" in v["token"] for v in out["violations"]), out
    # 真正的年份仍然豁免
    assert memo_number_audit("2026 年的 IC 为 2.0%。\n", _bundle())["ok"] is True


def test_audit_rejects_forged_fact_id():
    # L3：引用不存在的 fact_id 不能被 F### 掩码放行。
    out = memo_number_audit("依据 F042，IC 2.0%。\n", _bundle())
    assert out["ok"] is False
    assert any(v["kind"] == "fact_id" and v["token"] == "F042"
               for v in out["violations"]), out


def test_audit_accepts_known_fact_id_case_insensitively():
    out = memo_number_audit("依据 f001，IC 2.0%。\n", _bundle())
    assert out["ok"] is True, out["violations"]


def test_audit_detects_fact_ids_adjacent_to_cjk():
    # Python 的 \w 含 CJK：F001和F042 两侧没有 \b，手写 ASCII 边界才能咬住。
    out = memo_number_audit("依据F001和F042，IC 2.0%。\n", _bundle())
    assert out["ok"] is False
    assert any(v["kind"] == "fact_id" and v["token"] == "F042"
               for v in out["violations"]), out
    ok = memo_number_audit("依据F001和F002，IC 2.0%。\n", _bundle())
    assert ok["ok"] is True, ok["violations"]


def test_audit_tolerance_is_the_display_precision():
    # 2.0% 是显示值；2.01% 在同一显示精度内；2.1% 超出 0.1 个百分点的精度。
    assert memo_number_audit("IC 2.0%\n", _bundle())["ok"] is True
    assert memo_number_audit("IC 2.01%\n", _bundle())["ok"] is True
    assert memo_number_audit("IC 2.1%\n", _bundle())["ok"] is False
    assert memo_number_audit("样本 12\n", _bundle())["ok"] is True
    assert memo_number_audit("样本 13\n", _bundle())["ok"] is False


def test_audit_rejects_raw_value_when_only_display_is_a_fact():
    # value=0.0201 的显示串是 2.0%；原值本身不在可接受集合里（提示词要求显示值）。
    out = memo_number_audit("IC 0.0201\n", _bundle())
    assert out["ok"] is False
    assert [v["token"] for v in out["violations"]] == ["0.0201"]


def test_audit_does_not_flag_q5_identifier_digits():
    text = "q5_q1_net_annual 的 IC 为 2.0%。\n"
    out = memo_number_audit(text, _bundle())
    assert out["ok"] is True, out["violations"]


def test_oath_word_does_not_fire_on_margin_deposit():
    out = memo_number_audit("保证金制度按交易所规则执行。\n", _bundle())
    assert out["ok"] is True, out["violations"]


# ── 负控 1：幻觉数字 ────────────────────────────────────────────────────────
def test_audit_rejects_hallucinated_number():
    out = memo_number_audit("IC 为 3.7%，样本 12。\n", _bundle())
    assert out["ok"] is False
    assert any(v["token"] == "3.7%" for v in out["violations"])
    bad = [v for v in out["violations"] if v["token"] == "3.7%"][0]
    assert "3.7" in bad["context"]


# ── 负控 2：自算数字 ────────────────────────────────────────────────────────
def test_audit_rejects_self_computed_number():
    out = memo_number_audit("约为 2.0% 的两倍 = 4.0%。\n", _bundle())
    assert out["ok"] is False
    assert [v["token"] for v in out["violations"]] == ["4.0%"]


# ── 负控 3：承诺词 ──────────────────────────────────────────────────────────
def test_audit_rejects_oath_word():
    out = memo_number_audit("本策略保证盈利。\n", _bundle())
    assert out["ok"] is False
    assert any(v["token"] == "保证" and v["kind"] == "oath"
               for v in out["violations"])


# ── 负控 4：空 bundle 不得调用 LLM ──────────────────────────────────────────
def test_empty_bundle_returns_no_facts_without_calling_llm():
    out = render_memo({"facts": [], "meta": {}}, _boom)
    assert out == {"text": "", "ok": False, "reason": "no_facts"}


def test_build_fact_bundle_on_empty_db_yields_no_facts():
    conn = sqlite3.connect(":memory:")
    try:
        bundle = build_fact_bundle(conn)
    finally:
        conn.close()
    assert bundle["facts"] == []
    assert bundle["meta"]["n_facts"] == 0
    assert render_memo(bundle, _boom) == {
        "text": "", "ok": False, "reason": "no_facts"}


# ── render_memo ────────────────────────────────────────────────────────────
def test_render_memo_accepts_fact_numbers():
    calls = []

    def llm(prompt, facts):
        calls.append((prompt, facts))
        return {"title": "研究备忘录",
                "sections": [{"heading": "概览",
                              "body": "IC 为 2.0%，样本 12。"}]}

    out = render_memo(_bundle(), llm)
    assert out["ok"] is True
    assert out["audit"]["ok"] is True
    assert "IC 为 2.0%" in out["text"]
    assert out["bundle"]["facts"][0]["value"] == pytest.approx(0.0201)
    assert len(calls) == 1
    prompt, facts = calls[0]
    assert facts == out["bundle"]["facts"]
    # 提示词拿到的是显示串，⛔ 不是台账原值
    assert "2.0%" in prompt
    assert "0.0201" not in prompt
    assert "不得自行计算" in prompt


def test_render_memo_rejects_hallucinated_number_and_returns_evidence():
    def llm(_prompt, _facts):
        return {"title": "备忘录", "sections": [{"heading": "概览",
                                                 "body": "IC 为 3.7%。"}]}

    out = render_memo(_bundle(), llm)
    assert out["ok"] is False
    assert out["reason"] == "memo_audit_failed"
    assert out["text"]  # 文本回传，但调用方不得落盘
    assert any(v["token"] == "3.7%" for v in out["audit"]["violations"])


def test_render_memo_rejects_invalid_llm_output():
    out = render_memo(_bundle(), lambda _p, _f: "not json")
    assert out["ok"] is False
    assert out["reason"] == "invalid_llm_output"
    assert out["text"] == ""


# ── build_fact_bundle: 值必须来自台账 ───────────────────────────────────────
def _row(**over) -> dict:
    row = {
        "protocol_id": "aaaaaaaaaaaa",
        "spec_hash": "a" * 64,
        "git_sha": "deadbeef",
        "data_start": "2020-01-02",
        "data_end": "2023-12-29",
        "mechanism_family": "quality",
        "metrics_json": {
            "rank_ic": 0.0201,
            "icir": 0.35,
            "term_coverage": {"ret": 0.98},
            "n_trials": 1,
            "pbo": 0.12,
            "dsr": 0.96,
            "capacity": 5.2e8,
            "test_days": 250,
        },
        "gate_margins_json": {
            "rank_ic": {"value": 0.0201, "threshold": 0.02,
                        "margin": 0.0001, "passed": True},
            "pbo": {"value": 0.12, "threshold": 0.30,
                    "margin": 0.18, "passed": True},
        },
        "verdict": "PASS",
        "duration_s": 1.0,
    }
    row.update(over)
    return row


@pytest.fixture
def ledger_db(tmp_path):
    conn = sqlite3.connect(tmp_path / "research.db")
    try:
        yield conn, tmp_path / "experiments.jsonl"
    finally:
        conn.close()


def _by_label(bundle: dict, label: str) -> dict:
    matches = [f for f in bundle["facts"] if f["label"] == label]
    assert matches, f"fact label {label!r} 不存在"
    return matches[0]


def test_build_fact_bundle_values_come_from_ledger(ledger_db):
    conn, jsonl = ledger_db
    eid = ledger.record(conn, _row(), jsonl_path=jsonl)

    bundle = build_fact_bundle(conn, experiment_id=eid)
    rank_ic = _by_label(bundle, "rank_ic")
    assert rank_ic["value"] == pytest.approx(0.0201)  # 原值，⛔ 不是 2.0
    assert rank_ic["unit"] == "pct"
    assert display_fact_value(rank_ic) == "2.0%"
    assert _by_label(bundle, "coverage.ret")["value"] == pytest.approx(0.98)
    assert display_fact_value(_by_label(bundle, "coverage.ret")) == "98.0%"
    assert _by_label(bundle, "margin.rank_ic")["value"] == pytest.approx(0.0001)
    assert _by_label(bundle, "capacity")["value"] == pytest.approx(5.2)
    assert _by_label(bundle, "test_days")["value"] == pytest.approx(250)
    assert _by_label(bundle, "verdict_pass_count")["value"] == 1
    assert _by_label(bundle, "experiment_count")["value"] == 1
    # 阈值 ⛔ 不进 fact（D4）
    assert all("threshold" not in f["label"] for f in bundle["facts"])

    ids = [f["fact_id"] for f in bundle["facts"]]
    assert ids == [f"F{i:03d}" for i in range(1, len(ids) + 1)]
    assert len(set(ids)) == len(ids)
    assert bundle["meta"]["n_facts"] == len(bundle["facts"])
    assert all(f["source"] for f in bundle["facts"])
    assert all(f["as_of"] for f in bundle["facts"])


def test_build_fact_bundle_family_trial_count_matches_ledger(ledger_db):
    conn, jsonl = ledger_db
    ledger.record(conn, _row(experiment_id="e1", spec_hash="a" * 64,
                             data_end="2023-12-29"), jsonl_path=jsonl)
    ledger.record(conn, _row(experiment_id="e2", spec_hash="b" * 64,
                             data_end="2023-12-30"), jsonl_path=jsonl)

    bundle = build_fact_bundle(conn, protocol_id="aaaaaaaaaaaa")
    assert _by_label(bundle, "family_trial_count")["value"] == 2
    assert _by_label(bundle, "experiment_count")["value"] == 2
    # 被选中的是排序最后一行（e2，data_end 更晚）
    assert bundle["meta"]["experiment_id"] == "e2"


def test_build_fact_bundle_as_of_filters_by_data_end(ledger_db):
    conn, jsonl = ledger_db
    ledger.record(conn, _row(experiment_id="e1", spec_hash="a" * 64,
                             data_end="2023-12-29"), jsonl_path=jsonl)
    ledger.record(conn, _row(experiment_id="e2", spec_hash="b" * 64,
                             data_end="2024-12-31"), jsonl_path=jsonl)

    bundle = build_fact_bundle(conn, as_of="2023-12-31")
    assert bundle["meta"]["n_experiments"] == 1
    assert bundle["meta"]["experiment_id"] == "e1"
    assert _by_label(bundle, "experiment_count")["value"] == 1


def test_build_fact_bundle_consumes_audit_without_recomputing(ledger_db):
    conn, jsonl = ledger_db
    eid = ledger.record(conn, _row(), jsonl_path=jsonl)
    audit = {
        "ok": False,
        "experiment_id": eid,
        "findings": [
            {"code": "contradiction", "severity": "medium", "note": "x"},
            {"code": "coverage_below_floor", "severity": "high", "note": "y"},
            {"code": "universe_not_pit", "severity": "low", "note": "z"},
        ],
        "unknowns": ["u1", "u2"],
        "checked_at": "2026-12-06T01:02:03+00:00",
    }
    bundle = build_fact_bundle(conn, experiment_id=eid, audit=audit)
    assert _by_label(bundle, "audit_ok")["value"] == 0
    assert _by_label(bundle, "audit_high_findings")["value"] == 1
    assert _by_label(bundle, "audit_medium_findings")["value"] == 1
    assert _by_label(bundle, "audit_low_findings")["value"] == 1
    assert _by_label(bundle, "audit_unknowns")["value"] == 2
    assert _by_label(bundle, "audit_contradictions")["value"] == 1
    assert _by_label(bundle, "audit_ok")["as_of"] == "2026-12-06"
    assert bundle["meta"]["audit_included"] is True


def test_build_fact_bundle_unknown_experiment_raises(ledger_db):
    conn, _ = ledger_db
    with pytest.raises(ValueError, match="不存在"):
        build_fact_bundle(conn, experiment_id="missing")


def test_build_fact_bundle_missing_experiment_in_populated_ledger(ledger_db):
    # L3：表存在且有行，但请求的 id 不在台账里 ⇒ 「不在台账」分支。
    conn, jsonl = ledger_db
    ledger.record(conn, _row(), jsonl_path=jsonl)
    with pytest.raises(ValueError, match="不在台账"):
        build_fact_bundle(conn, experiment_id="missing")


def test_build_fact_bundle_rejects_audit_bound_to_another_experiment(ledger_db):
    # M1：审计结果必须绑定本次实验，⛔ 不能拿别人的 verdict 背书。
    conn, jsonl = ledger_db
    eid = ledger.record(conn, _row(), jsonl_path=jsonl)
    audit = {"ok": True, "experiment_id": "someone-else",
             "findings": [], "unknowns": []}
    with pytest.raises(ValueError, match="不一致"):
        build_fact_bundle(conn, experiment_id=eid, audit=audit)


def test_build_fact_bundle_rejects_audit_with_wrong_protocol(ledger_db):
    conn, jsonl = ledger_db
    eid = ledger.record(conn, _row(), jsonl_path=jsonl)
    audit = {"ok": True, "experiment_id": eid,
             "protocol_id": "bbbbbbbbbbbb", "findings": [], "unknowns": []}
    with pytest.raises(ValueError, match="不一致"):
        build_fact_bundle(conn, experiment_id=eid, audit=audit)


def test_build_fact_bundle_rejects_audit_without_experiment_id(ledger_db):
    conn, jsonl = ledger_db
    eid = ledger.record(conn, _row(), jsonl_path=jsonl)
    audit = {"ok": True, "findings": [], "unknowns": []}
    with pytest.raises(ValueError, match="不一致"):
        build_fact_bundle(conn, experiment_id=eid, audit=audit)


def test_build_fact_bundle_protocol_mismatch_raises(ledger_db):
    conn, jsonl = ledger_db
    eid = ledger.record(conn, _row(), jsonl_path=jsonl)
    with pytest.raises(ValueError, match="属于 protocol_id"):
        build_fact_bundle(conn, protocol_id="bbbbbbbbbbbb", experiment_id=eid)


def test_build_fact_bundle_prompt_has_no_thresholds(ledger_db):
    conn, jsonl = ledger_db
    eid = ledger.record(conn, _row(), jsonl_path=jsonl)
    bundle = build_fact_bundle(conn, experiment_id=eid)

    captured = {}

    def llm(prompt, _facts):
        captured["prompt"] = prompt
        return {"title": "备忘录", "sections": [{"heading": "概览",
                                                 "body": "IC 为 2.0%。"}]}

    out = render_memo(bundle, llm)
    assert out["ok"] is True, out["audit"]
    prompt = captured["prompt"]
    # 阈值 0.02 / 0.30 只存在协议与 gate_margins.threshold 里，⛔ 不进提示词
    assert "threshold" not in prompt
    assert "0.02" not in prompt
    assert "0.30" not in prompt
    # 提示词里的数字是显示串
    assert "2.0%" in prompt
    assert "0.0201" not in prompt


def test_memo_roundtrip_is_json_serializable(ledger_db):
    conn, jsonl = ledger_db
    eid = ledger.record(conn, _row(), jsonl_path=jsonl)
    bundle = build_fact_bundle(conn, experiment_id=eid)
    assert json.loads(json.dumps(bundle, ensure_ascii=False)) == bundle
