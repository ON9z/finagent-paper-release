# -*- coding: utf-8 -*-
"""F2 守卫测试: L3 判决(PASS/NARROW/FAIL) → 登记簿状态(live/observing/wired/dead) 的映射。

缺陷原状(总账 #33 / 记忆 [[finagent-357-bridge-done]]): 两套词汇不映射, NARROW 从未落库,
契约 §1 的「A-flip 唯一自动路径 NARROW→FAIL」结构性零对象。

⛔ 全部测试走 tmp_path 的临时库(monkeypatch `factor_registry.DB`), **绝不碰生产库**。
"""
from __future__ import annotations

import sqlite3

import pytest

from src.agent import factor_registry as fr


@pytest.fixture()
def tmp_registry(tmp_path, monkeypatch):
    """把登记簿指向临时库, 避免污染生产 market_data.db。"""
    db = tmp_path / "registry.db"
    monkeypatch.setattr(fr, "DB", str(db))
    # G-6(2026-10-18)：`record_verdict` 现在还会往有效期日志追加一行 ⇒ 也必须指到 tmp,
    # 否则跑一次测试就往生产 `docs/verdict-expiry.jsonl` 写一条。
    monkeypatch.setattr(fr, "EXPIRY_LOG", str(tmp_path / "verdict-expiry.jsonl"))
    return db


def _state_of(db, factor):
    c = sqlite3.connect(str(db))
    try:
        row = c.execute("SELECT state FROM factor_registry WHERE factor=?",
                        (factor,)).fetchone()
        return row[0] if row else None
    finally:
        c.close()


def _interventions(db, factor):
    c = sqlite3.connect(str(db))
    try:
        return c.execute(
            "SELECT state_from, state_to, who, why FROM factor_interventions "
            "WHERE factor=? ORDER BY id", (factor,)).fetchall()
    finally:
        c.close()


# ── 映射词表 ─────────────────────────────────────────────────────────────────
def test_mapping_covers_all_three_verdicts():
    """三值判决必须都有落点 —— 缺一个就是「无映射」缺陷复发。"""
    assert set(fr.VERDICT_TO_STATE) == set(fr.VERDICTS)
    assert fr.VERDICT_TO_STATE[fr.VERDICT_FAIL] == fr.DEAD
    assert fr.VERDICT_TO_STATE[fr.VERDICT_NARROW] == fr.OBSERVING
    assert fr.VERDICT_TO_STATE[fr.VERDICT_PASS] == fr.OBSERVING   # 未 approve 的安全落点


def test_all_mapped_states_are_legal_states():
    """映射目标必须都在 STATES 里, 否则 register() 会抛。"""
    for st in fr.VERDICT_TO_STATE.values():
        assert st in fr.STATES
    assert fr.VERDICT_PASS_APPROVED_STATE in fr.STATES


# ── 落库行为 ─────────────────────────────────────────────────────────────────
def test_fail_records_dead_automatically(tmp_registry):
    r = fr.record_verdict("demo_f", fr.VERDICT_FAIL, "test", "多闸门 FAIL")
    assert r["state"] == fr.DEAD
    assert r["migrated"] is True
    assert r["needs_human"] is False
    assert _state_of(tmp_registry, "demo_f") == "dead"


def test_narrow_records_observing_not_dead(tmp_registry):
    """NARROW = 窄而真 ⇒ 观察层。落 dead 会把「窄而真」埋掉(项目永久批评)。"""
    r = fr.record_verdict("demo_n", fr.VERDICT_NARROW, "test", "覆盖 8% 其余闸门全过")
    assert r["state"] == fr.OBSERVING
    assert r["state"] != fr.DEAD
    assert "窄通道" in r["why"]
    assert _state_of(tmp_registry, "demo_n") == "observing"


def test_pass_without_approval_lands_observing_and_flags_human(tmp_registry):
    """⚠ 核心安全性质: PASS **不**自动升 live(契约 §1「死→活永不自动」)。"""
    r = fr.record_verdict("demo_p", fr.VERDICT_PASS, "test", "全闸门通过")
    assert r["state"] == fr.OBSERVING
    assert r["state"] != fr.LIVE
    assert r["needs_human"] is True
    assert "待人工审批" in r["why"]
    assert _state_of(tmp_registry, "demo_p") == "observing"


def test_pass_with_approval_lands_live(tmp_registry):
    r = fr.record_verdict("demo_p2", fr.VERDICT_PASS, "test", "人审通过", approve=True)
    assert r["state"] == fr.LIVE
    assert r["needs_human"] is False
    assert _state_of(tmp_registry, "demo_p2") == "live"


def test_approve_is_ignored_for_fail_and_narrow(tmp_registry):
    """approve 只对 PASS 有效 —— FAIL 不能靠 approve 提级(否则绕过 §1)。"""
    rf = fr.record_verdict("demo_f2", fr.VERDICT_FAIL, "test", "FAIL", approve=True)
    assert rf["state"] == fr.DEAD
    assert rf["approve_ignored"] is True


def test_raw_register_cannot_reach_live(tmp_registry):
    """契约 §1 的唯一人工通道不能被裸 register/CLI 绕过(审计遗留项)。"""
    fr.register("demo_raw", fr.OBSERVING, "bot", "先落观察层")
    with pytest.raises(ValueError, match="人工通道"):
        fr.register("demo_raw", fr.LIVE, "bot", "直接上 live")
    assert _state_of(tmp_registry, "demo_raw") == "observing"
    # 判别性: 同一次调用带上人工通道标记就成功 ⇒ 拒绝只由「缺人工标记」触发,
    # ⛔ 不是这条 register 对 live 一律抛错(否则上面的断言对任何 ValueError 都绿)。
    fr.register("demo_raw", fr.LIVE, "human", "人审通过", human_approved=True)
    assert _state_of(tmp_registry, "demo_raw") == "live"


def test_live_note_refresh_is_not_a_promotion(tmp_registry):
    """已 live 的因子刷新 note 不是迁入 live, 不应被人工闸拦住。"""
    r = fr.record_verdict("demo_live", fr.VERDICT_PASS, "human", "人审通过",
                          approve=True)
    assert r["state"] == fr.LIVE
    fr.register("demo_live", fr.LIVE, "ops", "刷新 note", note="still live")
    assert _state_of(tmp_registry, "demo_live") == "live"

    rn = fr.record_verdict("demo_n2", fr.VERDICT_NARROW, "test", "NARROW", approve=True)
    assert rn["state"] == fr.OBSERVING
    assert rn["approve_ignored"] is True


def test_invalid_verdict_raises(tmp_registry):
    with pytest.raises(ValueError):
        fr.record_verdict("demo_x", "SURVIVED", "test", "非法判决")


def test_intervention_audit_trail_appended(tmp_registry):
    """每次真实迁移必须留一条 (state_from, state_to, who, why) —— 审计铁律。"""
    fr.record_verdict("demo_a", fr.VERDICT_FAIL, "who1", "第一判")
    fr.record_verdict("demo_a", fr.VERDICT_NARROW, "who2", "覆盖复核后转窄通道")
    iv = _interventions(tmp_registry, "demo_a")
    assert len(iv) == 2
    assert iv[0][1] == "dead"          # 首录: state_from=None → dead
    assert iv[1][0] == "dead" and iv[1][1] == "observing"
    assert iv[1][2] == "who2"


def test_same_state_is_noop_not_duplicate_intervention(tmp_registry):
    """同状态重复登记不追干预记录(避免噪音), 但仍返回 no-op。"""
    fr.record_verdict("demo_b", fr.VERDICT_FAIL, "w", "第一次")
    r = fr.record_verdict("demo_b", fr.VERDICT_FAIL, "w", "第二次")
    assert r["migrated"] is False
    assert len(_interventions(tmp_registry, "demo_b")) == 1


# ── 已知坏版本对照(work-style-guard-must-fail-on-known-bad) ──────────────────
def test_KNOWN_BAD_naive_mapping_would_fail_the_safety_property(tmp_registry):
    """已知坏版本: 「PASS → live 直接升」的天真映射。

    本项目的铁律是「死→活=过拟合红旗, 永不自动」(契约 §1)。若把映射写成
    `PASS→live`, 上面 test_pass_without_approval_lands_observing_and_flags_human 会 FAIL。
    这里把坏映射**真的算一遍**, 断言它与正确映射**不同** —— 证明该守卫有区分度。
    """
    naive = {fr.VERDICT_FAIL: fr.DEAD,
             fr.VERDICT_NARROW: fr.OBSERVING,
             fr.VERDICT_PASS: fr.LIVE}          # ← 坏
    assert naive[fr.VERDICT_PASS] != fr.VERDICT_TO_STATE[fr.VERDICT_PASS]
    assert naive[fr.VERDICT_PASS] == fr.LIVE         # 坏映射会把 PASS 直接接到 live
    assert fr.VERDICT_TO_STATE[fr.VERDICT_PASS] == fr.OBSERVING   # 正确映射落观察层

    # 另一类坏映射: NARROW 落 dead(把「窄而真」埋掉)
    naive2 = dict(fr.VERDICT_TO_STATE, **{fr.VERDICT_NARROW: fr.DEAD})
    assert naive2[fr.VERDICT_NARROW] != fr.VERDICT_TO_STATE[fr.VERDICT_NARROW]
    assert fr.VERDICT_TO_STATE[fr.VERDICT_NARROW] == fr.OBSERVING
