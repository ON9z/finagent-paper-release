"""`_stuck_events` 跨午夜失效（#156）—— **专门抓这个生产缺陷的测试**。

存在理由（**重要**）:
  修 #157 时，我把 `test_stuck_events.py` 改成「注入固定 `_NOW`」使它**时间无关** ——
  但那**同时抹掉了它抓 #156 的能力**：
      修复前: 00:00~05:01 时它 5 个失败 ⇒ **顺带抓到 #156**
      修复后: 任何时候都通过 ⇒ **#156 不再被抓**
  ⇒ **「修测试」不能变成「掩盖生产缺陷」。** 本文件是为此补的**独立**测试：
     它**任何时候跑都必须红**，直到 #156 真被修好。

**#156 的本质**：
  `scheduler.py:267-270` 写 `{"date": today_str, "ts": now().strftime("%H:%M:%S")}`
  —— `date` 是**事件启动日**、`ts` **无日期**。
  `scheduler.py:497` 又 `if v.get("date") != str(date.today()): continue`
  ⇒ **跨午夜运行的事件**（启动日 ≠ 今天）被**整段跳过** ⇒
     即使它已远超预算，也**永不被报为卡死**。

  影响面: `post_market`(240min) / `qfq_daily`(300min) / `factor_pnl`(120min)
  —— 这三个都可能跨午夜运行。与 #80「scheduler 缺存活探针」同族。

TDD 状态: 现在应 **FAIL（红）** —— #156 未修。
"""
from __future__ import annotations

import threading
from datetime import date, datetime, timedelta

import pytest

from src.agent.scheduler import (
    EVENT_BUDGET_MIN,
    STUCK_AFTER_MIN_DEFAULT,
    TradingScheduler,
)

# 固定的「现在」= 次日 01:00（典型跨午夜窗口）
_NOW = datetime(2026, 9, 18, 1, 0, 0)


def _sched(status_map: dict) -> TradingScheduler:
    """⚠ 补齐 `__init__` 会建的属性: `_stuck_events` 现在经 `_snapshot()` 在
    `_state_lock` 内取拷贝(2026-09-20, backlog #81 连带 —— 无锁遍历 `_last_status`
    会与 handler 线程的 `_mark` 撞 RuntimeError)。绕过 `__init__` 就得自己补不变量。

    ⚠⚠ 2026-10-01 实伤（本文件当时 **5 条全炸 `AttributeError`**）：账本 `#80` 给
      `_stuck_events` 引入了 `self._started_at`（它用「这条 `running` 是不是**本进程**
      写的」**替代**原先的 24h 尘封），而**本助手没跟着补** ⇒ `TradingScheduler.__new__`
      出来的对象没有那个属性。⭐ 兄弟文件 `tests/test_stuck_events.py` 同时补了，
      **这一份漏了** —— 而「绕过 `__init__` 就得自己补不变量」这句话**没有任何机制保证它一直为真**。

    ⚠ 取值语义（照 `__init__` 的 `self._started_at = datetime.now()`）：
      必须**早于**用例里每个事件的启动时刻，那些事件才算「本进程写的」⇒ 才该被报卡死。
      本文件最远的用例是 400min 前 ⇒ `30h` 足够早。
    """
    s = TradingScheduler.__new__(TradingScheduler)
    s._last_status = status_map
    s._last_run = {}
    s._state_lock = threading.RLock()
    s._started_at = _NOW - timedelta(hours=30)
    return s


def _entry_cross(started_day: date, mins_ago: float, status: str = "running") -> dict:
    """构造一个**启动于 started_day**、已运行 mins_ago 分钟、状态仍 running 的事件。

    `ts` 按生产代码的写法 = **只有时分秒**。
    """
    started = _NOW - timedelta(minutes=mins_ago)
    return {
        "date": str(started_day),
        "status": status,
        "ts": started.strftime("%H:%M:%S"),      # ← 与 scheduler.py:269 同款：无日期
        "error": "",
    }


# ── 核心: 跨午夜 + 超预算 ⇒ 必须被判卡死 ────────────────────────────────────
@pytest.mark.parametrize("event,mins", [
    ("qfq_daily", 400),        # 预算 300; 昨天 18:20 启动, 现在 01:00 ⇒ 超 100min
    ("post_market", 300),      # 预算 240; 昨天 20:00 启动
    ("factor_pnl", 200),       # 预算 120; 昨天 21:40 启动
])
def test_crossmidnight_over_budget_is_stuck(event, mins):
    """**这就是 #156**：跨午夜 + 超预算的事件必须被判卡死。

    未修时: `_stuck_events` 跳过 `date != today` 的事件 ⇒ 返回 [] ⇒ **本测试红**。
    """
    yesterday = _NOW.date() - timedelta(days=1)
    assert mins >= EVENT_BUDGET_MIN[event], "用例参数应确实超预算"
    s = _sched({event: _entry_cross(yesterday, mins)})
    got = s._stuck_events(now=_NOW)
    assert got == [event], (
        f"跨午夜超预算的 {event} 未被判卡死（得 {got}）\n"
        f"⇒ #156：`date != today` 的过滤把跨日运行的事件整段跳过了")


def test_crossmidnight_unknown_event_uses_default_budget():
    """未知事件走 `STUCK_AFTER_MIN_DEFAULT`（90），跨午夜同样必须报。"""
    yesterday = _NOW.date() - timedelta(days=1)
    s = _sched({"brand_new_event": _entry_cross(yesterday, STUCK_AFTER_MIN_DEFAULT + 10)})
    assert s._stuck_events(now=_NOW) == ["brand_new_event"], "⇒ #156（未知事件分支同样失效）"


# ── 对照: 同日、未超预算 ⇒ 不报（防「修 #156 时把判据放宽到误报」）───────────
def test_same_day_within_budget_still_not_stuck():
    """同日 + 未超预算 ⇒ 不报（对照，确保修 #156 不会引入误报）。"""
    today = _NOW.date()
    s = _sched({"itick_daily": _entry_cross(today, 10)})     # 预算 60, 才跑 10min
    assert s._stuck_events(now=_NOW) == []


def test_crossmidnight_running_within_budget_is_not_stuck():
    """跨午夜 + **仍在 running** + **未超预算** ⇒ 不报。

    ⚠ 这与 `test_previous_day_completed_is_not_stuck` **不同**：
      那个是「昨日启动、昨日**已完成**」（status=ok）；本测试是「昨日启动、**今日仍在跑**、但没超预算」
      —— 用户 09-18 指出这两者必须分开覆盖（前者测的是「历史事件不误报」，后者测的是
      「跨日长跑事件在预算内不该被误报」）。
    """
    yesterday = _NOW.date() - timedelta(days=1)
    # qfq_daily 预算 300min; 昨日 23:50 启动, 现在 01:00 ⇒ 才跑 70min < 300 ⇒ 不报
    s = _sched({"qfq_daily": _entry_cross(yesterday, 70, status="running")})
    assert s._stuck_events(now=_NOW) == []


def test_previous_day_completed_is_not_stuck():
    """昨日**已完成**的事件（status != running）⇒ 不报（跨日不应误报历史事件）。"""
    yesterday = _NOW.date() - timedelta(days=1)
    s = _sched({"qfq_daily": _entry_cross(yesterday, 400, status="ok")})
    assert s._stuck_events(now=_NOW) == []
