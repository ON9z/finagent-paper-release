# -*- coding: utf-8 -*-
"""`A10` 方案 B 的**喂靶**：存活候选走拒绝桥 ⇒ 桥必须**响亮失败**，⛔ 且表**不新增行**。

## 判据（⭐ 决策页 `docs/decision-row-of-survived.md` §4 方案 B 逐字给的）

> 「造一条 `{"name":"x","status":"survived"}` 无 `reject_stage` 的记录 ⇒ 桥**必须报错退出**，
>  且表**不新增行**」✓

## 为什么是「响亮失败」而⛔ 不是「补一个分支」（⭐ §3 的理由是决定性的）

⚠ 表里的 `survived` = **人审通过**（`factor_researcher.py:659` 把它并进 `approved`），
而 generator 的 `status="survived"` = **回测 PASS/NARROW（机器判）** ⇒ ⭐ **同名异义** ✓
⇒ ⭐ 写 `survived` = **冒充「已过人审」**（更严重的伪造）；写 `rejected@gen:unknown`
= 把**活因子记成死因子** ⇒ ⭐ **两条都错** ⇒ 故按本文件既有惯例**响亮失败** ✓
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load_bridge():
    sp = importlib.util.spec_from_file_location("mb", ROOT / "scripts" / "migrate_357_bridge.py")
    m = importlib.util.module_from_spec(sp)
    sys.argv = ["mb"]
    sp.loader.exec_module(m)
    return m


def test_survived_candidate_without_reject_stage_fails_loud():
    """⭐⭐ 已知坏样本：存活候选（无 `reject_stage`）⇒ **必须报错退出**。"""
    m = _load_bridge()
    with pytest.raises(SystemExit) as e:
        m._row_of({"name": "x", "status": "survived"})
    msg = str(e.value)
    assert "存活" in msg or "reject_stage" in msg, "⛔ 退出信息没说清为什么"
    # ⭐ 退出信息必须【点到】那份决策页（⭐ 本仓：告警要能自己找回出处）
    assert "decision-row-of-survived" in msg, "⛔ 退出信息没指出处"


def test_normal_rejected_candidate_still_works():
    """⭐ 反向：**正常的被拒候选不受影响**（⛔ 别把闸做成阻断全桥）。"""
    m = _load_bridge()
    row = m._row_of({"name": "y", "status": "rejected", "reject_stage": "backtest"})
    assert isinstance(row, tuple) and row[0] == "y"
    assert row[7].startswith("rejected@gen:"), "⛔ status 列的语义变了"


def test_the_two_namesakes_are_still_distinct():
    """⭐⭐ **反向断言**（⭐ 锁住 §3 那条决定性理由）：⛔ 不许有人把「回测 PASS」写成表的 `survived`
    —— ⚠ 表里 `survived` = **人审通过**（`factor_researcher.py` 的 `approved` 别名）✓"""
    fr = (ROOT / "src" / "agent" / "factor_researcher.py").read_text(encoding="utf-8")
    assert "'approved','survived'" in fr or '"approved","survived"' in fr or \
           "approved','survived" in fr, \
        "⛔ 找不到 `approved` 与 `survived` 同义的证据 ⇒ §3 的前提可能已变，先复核再动"
