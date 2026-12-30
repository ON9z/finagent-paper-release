# -*- coding: utf-8 -*-
"""`_state_of` 与 `_is_done` 的**口径一致性**（2026-09-27 修；两个独立复核员同时指出）。

## 缺陷

`scripts/backlog_status.py` 的 `_state_of` **自己的 docstring 逐字**写着：

> ⚠ 2026-09-25 订正：…同日为 D12 批加了 `NOT_TODO_MARKS`，`_is_done` 也加了同一条【只认首标记】的
> 判断（**两处口径必须一致，否则「状态」与「判决」会各说各话**）

⛔ 而 09-26 收窄 `_is_done` 时**只改了 `_is_done`**：`:168` 用 `_lead_mark(status) in DONE_MARKS`，
而 `_state_of` 仍 `any(m in status for m in DONE_MARKS)`（**扫全文**）
⇒ ⭐ **它违反了自己声明的规矩**。

⚠ 实测分歧（2026-09-27，改前）：全表 **40 条**是 `_is_done=False` 而 `_state_of='done'`。
典型形状：格内**正文**里出现「已修 / 已收口」这类**子串**，而**首标记**是 `⏳` / `开` / 无标记。

## 判据

> **`_state_of(s) == STATE_DONE`  ⟺  `_lead_mark(s) in DONE_MARKS`**
> （在既不是 `_LEAD_OPEN` 也不是 `NOT_TODO_MARKS` 的那些状态上 —— 那两条在本函数里排在前面）

⭐ 另加一条**普查**：拿**真实账本**的每一格跑一遍 ⇒ 分歧必须为 **0**。
（⚠ 只修不加闸 ⇒ 明天还会漂；本仓规矩：守卫要能自证、要按**类别**而不是形状。）
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import backlog_status as B  # noqa: E402


def _diverging(status: str):
    """返回 (done_flag, state) —— 若两者对「做完」的看法不一致就有问题。"""
    return (B._is_done(status), B._state_of(status))


# ── ① 合成样本：两个方向都夹 ────────────────────────────────────────────────
@pytest.mark.parametrize("status,expect_done,expect_state", [
    ("✅ 已修", True, B.STATE_DONE),
    ("✅", True, B.STATE_DONE),
    ("⏳ **已收口**（正文里出现收口词，但首标记是在办）", False, B.STATE_OPEN),
    ("开 【⭐ 2026-09-27 收口 · 提交 abc】", False, B.STATE_OPEN),
    ("未修（正文说没修）", False, B.STATE_OPEN),
    ("🧊 非待办", True, B.STATE_NOT_TODO),   # ⚠ `done=True` 有**三义**：真收口 / 非待办 / 无标记兜底
    ("", False, B.STATE_UNKNOWN),
])
def test_state_of_agrees_with_is_done(status, expect_done, expect_state):
    """⭐ 核心：**首标记**说完成才算完成 —— ⛔ 正文里出现 `已修/已收口` 不算。"""
    assert B._is_done(status) is expect_done, "⚠ _is_done 变了？"
    assert B._state_of(status) == expect_state, (
        "⛔ 两处口径不一致：`_is_done`=%s 而 `_state_of`=%r"
        % (expect_done, B._state_of(status)))


# ── ② 自证：改动前那一行**真的**会分歧 ──────────────────────────────────────
def test_old_line_would_diverge():
    """⭐⭐ 把**改动前**那一行写成字面量 ⇒ 必须对合成样本给出与 `_is_done` **相反**的答案。

    它红了就说明「两处口径曾经不一致」这个前提不成立，本条的定性要重核。
    """
    def old_state_done(status: str) -> bool:
        return any(m in status for m in B.DONE_MARKS)      # ⚠ 改动前，逐字（扫全文）

    s = "⏳ **已收口**（正文里的词）"
    assert old_state_done(s) is True, "⚠ 旧写法居然没命中 ⇒ 前提要重核"
    assert B._is_done(s) is False, "⚠ _is_done 说它没做完"
    assert B._state_of(s) != B.STATE_DONE, "⛔ 新写法还在扫全文"


# ── ③ 真实账本普查：分歧必须为 0 ────────────────────────────────────────────
def test_real_ledger_has_zero_divergence():
    """⭐ 拿**真实账本**每一格跑 —— 改前实测 **40 条**分歧。

    ⚠ **只夹一个方向**（`_state_of==done` ⟹ 首标记是 DONE 标记）。
    ⛔ 反向**不成立，而且不该成立**：`_is_done=True` 还有另外两义 ——
      · `NOT_TODO_MARKS`（`🧊`/`📝`）⇒ `state_of` 是 `not_todo` ✓
      · ⭐ **规则⑤的兜底**（首标记既非 DONE 也非 OPEN ⇒ `True`）⇒ `state_of` 是 `unknown` ✓
    ⚠ 那是**另一条轴**（本仓 docstring 记的 152 条「NEITHER」），
      与我这一笔要修的「**正文子串冒充收口**」不是同一件事 ——
      ⛔ 我第一版把两轴混在一起写过，实测误报 **132 条**，已拆开（这是本条自己的教训）。
    """
    d = B.parse()
    secs = d["sections"]
    rows = []
    for s in (secs if isinstance(secs, list) else secs.values()):
        rows += (s.get("items") or []) if isinstance(s, dict) else []
    assert rows, "⚠ 一条都没解析出来 ⇒ 本普查的入口条件不成立"

    bad = [(str(r.get("id")), str(r.get("status") or "")[:40]) for r in rows
           if B._state_of(str(r.get("status") or "")) == B.STATE_DONE
           and B._lead_mark(str(r.get("status") or "")) not in B.DONE_MARKS]
    assert not bad, (
        "⛔ `_state_of` 把 %d 条判成 done，而它们的**首标记不是** DONE 标记（前 8）：%s\n"
        "   ⇒ 那正是「正文里的『已修/已收口』子串冒充收口」⇒ 两处口径又不一致了"
        % (len(bad), bad[:8]))


# ── ④ 反向：⛔ 别把「未收口」数也改了（它由 `_is_done` 驱动，不该受影响）──
def test_open_count_is_driven_by_is_done_not_state_of():
    """⚠ 本笔只该改 `state_of` 这个**报告值**。若「未收口」数也跟着变了，那是改错了地方。

    ⭐⭐ 2026-10-31 用户裁决（账本 `A93`）—— **本测试的期望被裁决改过**，理由逐字：
      「A93 —— 裁：无状态格单列第三态（**不计已收口、也不计未收口**）」
    ⇒ `open` 不再等于「全量 `_is_done==False`」，而是**再扣掉**「无状态格」（`status_from=="fallback"`）。
      ⚠ 改的是**聚合口径**，⛔ 不是 `_is_done` 的词义（禁区）。

    ⭐ 双向夹逼（⛔ 单向断言对「放松」方向失明）：
      · 若某条回退行被**漏算**进 open ⇒ 右式偏小 ⇒ 红；
      · 若它被**重复计**（同时进 done / open / 第三态）⇒ 三桶和 ≠ 总项 ⇒ 红。
    """
    d = B.parse()
    assert isinstance(d["open"], int) and d["total"] > 0
    secs = d["sections"]
    rows = []
    for s in (secs if isinstance(secs, list) else secs.values()):
        rows += (s.get("items") or []) if isinstance(s, dict) else []
    # ⚠ 三个谓词都**独立重算**（⛔ 不调 `three_state_counts()`，否则是自证同一段代码）
    n_done = sum(1 for r in rows
                 if B._is_done(str(r.get("status") or "")) is True
                 and r.get("status_from") != "fallback")
    n_open = sum(1 for r in rows
                 if B._is_done(str(r.get("status") or "")) is False
                 and r.get("status_from") != "fallback")
    n_third = sum(1 for r in rows if r.get("status_from") == "fallback")
    assert n_open == d["open"], (
        "⚠ parse() 报 open=%s，而按 `_is_done` 逐格重算（扣掉无状态格）是 %s ⇒ 两者不同源"
        % (d["open"], n_open))
    assert n_done == d["done"], (
        "⚠ parse() 报 done=%s，而按 `_is_done` 逐格重算（扣掉无状态格）是 %s ⇒ 两者不同源"
        % (d["done"], n_done))
    assert n_third == d["unknown_no_status_cell"], (
        "⛔ 自报 `unknown_no_status_cell`=%r ≠ 独立数出的 fallback %d"
        % (d["unknown_no_status_cell"], n_third))
    # ⭐ 覆盖闭合：漏计 / 重复计**两个方向**都会红
    assert n_done + n_open + n_third == len(rows) == d["total"], (
        "⛔ 覆盖没闭合：done %d + open %d + 无状态格 %d ≠ 总项 %d（独立数 %d）"
        % (n_done, n_open, n_third, d["total"], len(rows)))
    # ⚠ 入口条件：三桶**都**得非空，否则「闭合」可能是塌成 0 后的恒真
    assert n_done > 0 and n_open > 0 and n_third > 0, (
        "⛔ 有一桶是 0（done=%d / open=%d / 第三态=%d）⇒ 判据可能已恒真，别当好消息"
        % (n_done, n_open, n_third))
