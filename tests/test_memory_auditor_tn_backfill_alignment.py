# -*- coding: utf-8 -*-
"""`check_tn_backfill` 的判据必须与【生产者】对齐（账本 `214`）。

## 缺陷（一手复跑过）

审计器 `MemoryAuditor.check_tn_backfill` 与生产者 `AgentMemory.backfill_tn_outcomes`
是**两套口径**：

    审计器：WHERE category='trade_decision'          （无日期窗口）+ `check_date <= today`
    生产者：WHERE date >= today-(h+14)  AND check_date <= today

⇒ 两处后果：

 ① **总体错配** —— 掉出 `h+14` 窗口的旧记录**永远回填不上**，却**永久计入 overdue**
    ⇒ 审计器给的那句「手动补跑 `backfill_tn_outcomes(3)`」对它**结构上够不着**。
 ② **到期基准错** —— `check_date` 由 `reflector` 写成 `signal_date + h` **日历日**，
    而回填要的是**第 h 个交易日**收盘。实测 24 条带 `check_date` 者里 **15 条（62.5%）**
    落在非交易日 ⇒ 判据**按构造就会提前报警**。

**今日现场（2026-10-06）**：5 条（id 2699–2703，`check_date=2026-10-03`，全 SELL）
⇒ 旧判据 `overdue=5`，而它们真结算日 = **10-13** ⇒ **5/5 是假阳性**。

## 设计文档已明文裁过

`docs/audit-staleness-20260925/deepseek-a111-shape-20260929.md:89` 逐字：
「回填到期条件应是 `check_date + horizon + 7 <= today`，**不能只判 `check_date > today`**」
⇒ 审计器用的是**被裁掉的形状**。

## ⚠ 为什么本文件要能【双向】红

只测「假阳性不报了」是**单向**的 —— 一个恒返回 `overdue=0` 的实现也能全绿。
⇒ 必须同时测「**真逾期仍然报**」，且那条记录**不能**落进窗口外或未到期的分类里。
"""
from __future__ import annotations

import datetime
import json
import sqlite3

import pytest

from src.agent.memory_auditor import (
    MemoryAuditor, OK, WARN,
    _TN_HORIZON, _TN_SCAN_SLACK, _TN_WINDOW_SLACK,
)


def _mk_db(tmp_path, records):
    """建一个只有 `agent_memories(id, date, category, context, outcome)` 的最小库。

    ⚠ 列的**名字**必须与生产表一致 —— 本仓教训 `SELECT *` 位置解包会静默错位。
    """
    p = tmp_path / "mem.db"
    con = sqlite3.connect(str(p))
    con.execute("""CREATE TABLE agent_memories (
        id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, category TEXT,
        context TEXT, outcome TEXT)""")
    for i, (day, ctx) in enumerate(records, start=1):
        con.execute(
            "INSERT INTO agent_memories (id, date, category, context, outcome) "
            "VALUES (?,?,?,?,?)",
            (i, day, "trade_decision", json.dumps(ctx, ensure_ascii=False), "pending"))
    con.commit()
    con.close()
    return str(p)


def _d(days_ago: int) -> str:
    return (datetime.date.today() - datetime.timedelta(days=days_ago)).isoformat()


def _overdue_ctx(days_ago: int) -> dict:
    """构造一条**真的已到期**（比现在的窗口更早）的待回填记录。"""
    return {"signal_date": _d(days_ago), "check_date": _d(days_ago), "symbol": "600519"}


# ── ⓪ ⭐ 反空满足：先证「真逾期」这条探针本身会红 ────────────────────
def test_genuinely_overdue_is_reported(tmp_path):
    """⭐ 双向的左半边：一条**确实逾期**的记录必须被报出来。

    ⛔ 没有这一条，一个恒返回 `overdue=0` 的实现能通过下面所有断言。

    ⚠ **两个区间必须同时满足**（我第一次写错成 29 天前 ⇒ 掉出窗口 ⇒ 探针自己变空）：
      ① 在扫描窗口内：`days_ago  <= h + scan_slack`   = 17
      ② 已到期：      `days_ago  >  h + window_slack` = 10
    ⇒ 取 12 天前，并**断言**它确实落在 (10, 17] 里（⛔ 不许靠「我记得」）。
    """
    days_ago = _TN_HORIZON + _TN_WINDOW_SLACK + 2      # = 12
    assert (_TN_HORIZON + _TN_WINDOW_SLACK) < days_ago <= (_TN_HORIZON + _TN_SCAN_SLACK), (
        "⛔ 探针日期 %d 不在 (10, 17] 里 —— 本测试会变成空满足" % days_ago)
    db = _mk_db(tmp_path, [(_d(days_ago), _overdue_ctx(days_ago))])
    r = MemoryAuditor(memory_db=db).check_tn_backfill(datetime.date.today().isoformat())
    assert r["status"] == WARN, "⛔ 真逾期没报出来（探针恒真）：%r" % r
    assert r["overdue"] == 1, r
    assert r["outside_window"] == 0, "⛔ 真逾期被误分类到窗口外：%r" % r


# ── ① ⭐ 缺陷本身：check_date 是「日历日 h 天」，但真结算日未到 ⇒ 不报 ──
def test_not_yet_due_business_day_is_not_reported(tmp_path):
    """⭐ 2026-10-06 的 5 条现场（`check_date=2026-10-03`，真结算日 10-13）。

    构造等价情形：`check_date` = 今天 - 1，而 `h + window_slack` = 10 ⇒
    `due` 还在未来 ⇒ **必须不报**。
    """
    cd = _d(1)
    db = _mk_db(tmp_path, [(_d(1), {"signal_date": _d(1 - 3), "check_date": cd,
                                    "symbol": "000001"})])
    r = MemoryAuditor(memory_db=db).check_tn_backfill(datetime.date.today().isoformat())
    assert r["status"] == OK, "⛔ 未到期却报警（假阳性复发）：%r" % r
    assert r["overdue"] == 0, r
    assert r["outside_window"] == 0, "⛔ 被误分类到窗口外：%r" % r


# ── ② ⭐ 总体错配：窗口外的记录单独计，⛔ 不混进 overdue ────────────────
def test_out_of_window_is_counted_separately(tmp_path):
    """掉出 `h+14` 窗口的旧记录：生产者**够不着** ⇒ 报 `outside_window` 而非 `overdue`。

    ⚠ 这正是「永久 WARN 且处方够不着」那半边的修法。
    """
    days_ago = _TN_HORIZON + _TN_SCAN_SLACK + 400      # 远超窗口
    db = _mk_db(tmp_path, [(_d(days_ago), _overdue_ctx(days_ago))])
    r = MemoryAuditor(memory_db=db).check_tn_backfill(datetime.date.today().isoformat())
    assert r["outside_window"] == 1, "⛔ 窗口外没被单独计：%r" % r
    assert r["overdue"] == 0, "⛔ 窗口外的仍混进 overdue（原缺陷）：%r" % r
    assert "够不着" in r["detail"], "⛔ detail 没把窗口外的事实说出来：%r" % r["detail"]


# ── ③ ⭐ 已回填 / 无 check_date ⇒ 两个计数都不加 ─────────────────────
@pytest.mark.parametrize("ctx", [
    {"signal_date": _d(30), "check_date": _d(30), "tn_backfilled": True},
    {"signal_date": _d(30)},                                   # 无 check_date
])
def test_backfilled_or_missing_is_ignored(tmp_path, ctx):
    days_ago = _TN_HORIZON + _TN_SCAN_SLACK + _TN_WINDOW_SLACK + 5
    db = _mk_db(tmp_path, [(_d(days_ago), ctx)])
    r = MemoryAuditor(memory_db=db).check_tn_backfill(datetime.date.today().isoformat())
    assert r["overdue"] == 0 and r["outside_window"] == 0, "⛔ 不该计：%r" % r


# ── ④ ⭐ 未来日期基准：min(day, today) 的既有保证不被破坏 ────────────
def test_future_day_does_not_report(tmp_path):
    """⚠ 既有行为（自测发现过）：审未来日期时不能把「那天才到期」的报成逾期。

    审计 `today + 20` 时，一条 `check_date = today + 5` 的记录**不该**报。
    """
    future = (datetime.date.today() + datetime.timedelta(days=5)).isoformat()
    db = _mk_db(tmp_path, [(datetime.date.today().isoformat(),
                            {"signal_date": datetime.date.today().isoformat(),
                             "check_date": future})])
    day = (datetime.date.today() + datetime.timedelta(days=20)).isoformat()
    r = MemoryAuditor(memory_db=db).check_tn_backfill(day)
    assert r["overdue"] == 0, "⛔ 审计未来日期时误报：%r" % r


# ── ⑤ ⭐ 与生产者常数同源（⛔ 别让两处各写一份数）────────────────────
def test_constants_match_the_producer():
    """⭐ 本仓教训：两处各自计算的常数**必然分叉**。

    `_TN_HORIZON` 必须等于 `AgentMemory.backfill_tn_outcomes` 的默认值；
    `_TN_SCAN_SLACK` 必须等于它的扫描窗口余量（源码里是字面量 `14`）。
    """
    import inspect
    from src.agent import memory as mem_mod
    sig = inspect.signature(mem_mod.AgentMemory.backfill_tn_outcomes)
    assert sig.parameters["horizon_days"].default == _TN_HORIZON, (
        "⛔ 生产者的 horizon 默认值变了 —— 审计器的到期基准会跟着失真")
    src = inspect.getsource(mem_mod.AgentMemory.backfill_tn_outcomes)
    assert "horizon_days + 14" in src, (
        "⛔ 生产者的扫描窗口余量变了（不再是 14）—— 请同步 _TN_SCAN_SLACK")

    # 设计文档逐字裁过的那个形状必须仍是我们的形状
    assert _TN_HORIZON + _TN_WINDOW_SLACK == 10, (
        "⛔ `check_date + h + 7` 的形状变了")
