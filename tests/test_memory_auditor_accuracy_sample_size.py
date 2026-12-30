# -*- coding: utf-8 -*-
"""`MemoryAuditor.check_accuracy_metric` 的样本量判据（账本 `#70` 子项 ③）。

## 缺陷：docstring 声明了两条判据，代码只实现了一条

`check_accuracy_metric` 的 docstring 逐字：

    信号准确率口径: **必须带样本量 n=**, **且不能是无样本的 100%**。

而旧代码只有那一行：

    bad = [f"#{i} {c[:60]}" for i, c in rows if "n=" not in c]

⇒ ⭐ **它只判 `n=` 这个子串在不在，⛔ 后面那个数字从来没被读过**
⇒ `买入100%(n=0)` 与 `买入50%(n=2)` **都会通过** —— 正是 docstring 说要防的。

⭐ 与账本 `#158` 同形（「兑现一条注释描述过、代码里却从未存在的 guard」）。

## ⚠ 但**照字面补会造出一条空满足的判据**

docstring 那句字面瞄准的是「无样本的 **100%**」；
⚠ 而生产者**从不输出那个串** —— 它写的是「买入**无样本(n=0)**」，**不带百分比**
（实测 `agent_memory.db`：`信号准确率(...n=15): 33% | 买入无样本(n=0) 卖出33%(n=15)`）。

⇒ ⭐ 所以本条补的是**类**（「有百分比却没有可用样本量」），⛔ 不是那个字面串。
   判据是否恒真的自问：**「这个检查在什么输入下会为假？」** ——
   见 `test_pct_with_usable_sample_is_not_flagged`（合法输入必须放行）。

## ⚠ 为什么小样本只给 `WARN` 而不是 `FAIL`

`has_failure` **只认 `FAIL`/`error`** ⇒ 把它做成 FAIL 会**静默改变审计的判决**，
而「多小的 n 算不可信」是一个**校准**决定（本仓已有 `A101` 同族待裁）。
⇒ 本文件同时锁住：**样本量低必须可见（WARN），但⛔ 不许让 `has_failure` 变真**。
"""
from __future__ import annotations

import sqlite3

import pytest

from src.agent.memory_auditor import OK, WARN, FAIL, THIN_N, MemoryAuditor


def _auditor_with(rows, tmp_path):
    """造一个只含这些记忆的最小 `agent_memories` 库。"""
    db = tmp_path / "mem.db"
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE agent_memories (id INTEGER PRIMARY KEY, date TEXT, content TEXT)")
    c.executemany("INSERT INTO agent_memories (id, date, content) VALUES (?,?,?)", rows)
    c.commit()
    c.close()
    return MemoryAuditor(memory_db=str(db), market_db=str(db))


def _status(a, day="2026-09-26"):
    return a.check_accuracy_metric(day)


# ── ① ⭐ 已知坏样本：有百分比、样本量全 0 ⇒ 必须 FAIL ───────────────────
def test_percentage_with_all_zero_samples_fails(tmp_path):
    """⭐ docstring 第二条的【类】。未修时这条会红（旧代码只判 `n=` 在不在）。"""
    a = _auditor_with([(1, "2026-09-26", "信号准确率(T+3, 近30日): 100% | 买入100%(n=0)")], tmp_path)
    r = _status(a)
    assert r["status"] == FAIL, "⛔ 无样本的百分比被放行：%r" % r


# ── ② ✅ 反向（放松方向）：合法输入必须放行 —— 证明 ① 不是恒真 ─────────
def test_pct_with_usable_sample_is_not_flagged(tmp_path):
    """⚠ 判据会不会恒真：**这个检查在什么输入下为假？** ⇒ 就这条。

    实测数据里的真实形态（`#2666` 逐字）：
        `信号准确率(T+3真实收益, 近30日, n=15): 33% | 买入无样本(n=0) 卖出33%(n=15)`
    ⇒ ⚠ 它**同时含 `n=0` 与百分比**，但 `max(ns)=15>0` ⇒ **必须放行**。
    ⛔ 别把判据写成「只要出现 n=0 就红」—— 那会把全部真实记忆都判红。
    """
    a = _auditor_with([(1, "2026-09-26",
                        "信号准确率(T+3真实收益, 近30日, n=15): 33% | 买入无样本(n=0) 卖出33%(n=15)")],
                      tmp_path)
    r = _status(a)
    assert r["status"] in (OK, WARN), "⛔ 合法记忆被误判：%r" % r
    assert r["status"] != FAIL


# ── ③ 判据 ① 未被削弱：整条没有任何 n= ⇒ 仍须 FAIL ────────────────────
def test_no_sample_size_at_all_still_fails(tmp_path):
    a = _auditor_with([(1, "2026-09-26", "信号准确率: 100%")], tmp_path)
    assert _status(a)["status"] == FAIL, "⛔ 原有那条判据被削弱了"


# ── ④ ⭐ 小样本：必须【可见】（WARN）但 ⛔ 不许改判决 ──────────────────
def test_thin_sample_is_visible_but_does_not_change_the_verdict(tmp_path, monkeypatch):
    """⭐ 判据分两层：**可观测性**（WARN）≠ **判决**（FAIL）。

    ⚠ 实测里真有 `n=2`（`#2575` 逐字 `买入50%(n=2) 卖出80%(n=5)`）⇒ 这条**可达**。
    ⚠ `has_failure` 只认 FAIL/error ⇒ 本条同时断言它**不**变真；否则这个「可观测性
    改进」会**静默改变审计的判决**（本仓已有 `A101` 同族的校准问题待裁）。
    """
    a = _auditor_with([(1, "2026-09-26", "信号准确率(T+3, 近30日, n=2): 50% | 买入50%(n=2)")], tmp_path)
    r = _status(a)
    assert r["status"] == WARN, "⛔ 低样本量没有可见：%r" % r
    assert f"<{THIN_N}" in r["detail"] or "偏低" in r["detail"], r["detail"]

    # ⚠ `has_failure` 只有在**其余 6 个检查不干扰**时才量得到本条的贡献 ——
    #   它们在本 fixture 的瘦库上会各自 error，而 `has_failure` 把 "error" 也算真
    #   （⚠ 我第一版没做这一步，断言量到的是别的检查，不是本条 —— 测试当场抓住了）。
    #   ⇒ 把其余 6 个换成 SKIP，让 `has_failure` **只**由本条决定。
    for name, _fn in [
        ("check_trades_vs_memory", None), ("check_sector_memory_date", None),
        ("check_breadth_scope", None), ("check_phantom_symbols", None),
        ("check_tn_backfill", None), ("check_contradictions", None),
    ]:
        monkeypatch.setattr(type(a), name, lambda self, day, _n=name: {"status": "skipped", "detail": _n},
                            raising=False)
    audit = a.audit("2026-09-26")
    assert audit["summary"].get(WARN, 0) == 1, "本条没有以 WARN 进入 summary：%r" % audit["summary"]
    assert audit["has_failure"] is False, (
        "⛔ 可观测性改进把审计判决改成了失败 —— 那越过了校准决定")


# ── ⑤ 边界：恰好在阈值上 ⇒ 不 WARN（阈值口径写死，防 off-by-one）────────
@pytest.mark.parametrize("n,expect_warn", [(THIN_N - 1, True), (THIN_N, False), (THIN_N + 1, False)])
def test_threshold_boundary(tmp_path, n, expect_warn):
    a = _auditor_with([(1, "2026-09-26", f"信号准确率(T+3, 近30日, n={n}): 50%")], tmp_path)
    r = _status(a)
    assert (r["status"] == WARN) is expect_warn, "n=%d ⇒ %r" % (n, r)


# ── ⑥ 无记忆 ⇒ SKIP（⛔ 别把「没有对象」报成失败）──────────────────────
def test_no_rows_is_skip(tmp_path):
    a = _auditor_with([], tmp_path)
    assert _status(a)["status"] == "skipped"


# ── ⑦ ⭐ 多个 n= 取**最大**那个判（别被一个 n=0 带偏）─────────────────
def test_uses_max_of_all_sample_sizes(tmp_path):
    a = _auditor_with([(1, "2026-09-26", "信号准确率(n=0): 0% | 卖出80%(n=12)")], tmp_path)
    r = _status(a)
    assert r["status"] == OK, "⛔ 取了 min 或第一个 n= ⇒ 真实记忆会被误判：%r" % r
