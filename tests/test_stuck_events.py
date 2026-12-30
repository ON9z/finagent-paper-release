"""`TradingScheduler._stuck_events` 回归测试。

存在理由: 09-17 之前 `stuck_today` 的判据是 `status == "running"`, **没有时长维度**,
导致每个正常执行中的事件都误报(实测 itick_daily 起跑 10s 即报「调度事件中途死亡」,
health 100→75)。第一次修复(全局 `STUCK_AFTER_MIN=90`)又把 post_market 的假阳性
换成了 qfq_daily 的假阳性 —— 因为没有回归测试兜住。

本文件锁死三件事:
1. 刚起跑的事件**绝不**算卡死(原假阳性);
2. 各事件用**各自**的预算(长事件 qfq_daily/post_market 不被短预算误伤);
3. 真超预算仍能报出(不因放宽而失守)。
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


# #157 修: 固定基准时刻 —— 原用 datetime.now(), 当 now 的当日分钟数 < mins_ago 时
# (即 00:00~05:01) now-mins_ago 会跨到前一日, 而 ts 只有时分秒 ⇒ 拼出的时间戳落在
# **未来** ⇒ 5 个用例失败。实测 23:13 跑 356 passed/0 failed, 01:0x 跑 15 failed。
# 固定为「下午 14:00」⇒ 14*60=840 > 所有 mins_ago(301) ⇒ 恒在同日 ⇒ 时间无关。
_NOW = datetime(2026, 9, 18, 14, 0, 0)


def _sched(status_map: dict) -> TradingScheduler:
    """构造一个不走 __init__ 的实例, 只注入 _last_status(避免启动线程/读盘)。

    ⚠ 必须补齐 `__init__` 会建的属性 —— `_stuck_events` 现在要通过 `_snapshot()`
    在 `_state_lock` 内取拷贝(2026-09-20, backlog #81 连带: 原实现无锁遍历
    `_last_status`, 与 handler 线程的 `_mark` 并发时会抛
    `RuntimeError: dictionary changed size during iteration`)。
    绕过 `__init__` 就等于绕过了它建立的不变量, 这里显式补上。
    """
    s = TradingScheduler.__new__(TradingScheduler)
    s._last_status = status_map
    s._last_run = {}
    s._state_lock = threading.RLock()
    # ⭐⭐ 账本 `#80`（2026-10-01）：`_stuck_events` 现在改看「**这条 `running` 是不是本进程写的**」
    #   （⚠ 替代原来的 24h 上界 —— 见 `scheduler.py::_stuck_events` 那段注释）⇒ ⭐ 本夹具必须补
    #   这个 `__init__` 会建的属性（⭐ 本文件 `_sched` 的 docstring 已经写明这条契约）✓
    #   ⚠⚠ **必须由 `_NOW` 派生，⛔ 不用 `datetime.now()`** —— 本文件 `:47-49` 记着一条实伤：
    #     墙钟与冻结的 `_NOW` 混用 ⇒ **23:59 通过、00:00 失败** ⇒ ⭐ 测试必须与墙钟无关 ✓
    #   ⭐ 取 `_NOW - 30h` 的**含义**：本进程是 30 小时前起的 ⇒ 于是所有 `mins_ago <= 1800`
    #     的条目（含 600 那条「昨天」的）都**晚于**本进程 ⇒ 都算「本进程写的」✓
    #     ⚠ **而 `test_yesterday_running_is_not_stuck` 那条是 34h 前** ⇒ **早于**本进程
    #     ⇒ 尘封 ⇒ ⭐ 改后它的名字终于名副其实：**不是本进程写的，所以不报** ✓
    s._started_at = _NOW - timedelta(hours=30)
    return s


def _entry(mins_ago: float, status: str = "running", day: str | None = None) -> dict:
    now = _NOW
    return {
        "date": day or str(_NOW.date()),
        "status": status,
        "ts": (now - timedelta(minutes=mins_ago)).strftime("%H:%M:%S"),
        "error": "",
    }


# ── 1. 原假阳性: 刚起跑不能被判卡死 ──────────────────────────────────────────

@pytest.mark.parametrize("event", ["itick_daily", "pre_market", "auction_collect",
                                   "mid_day", "zzshare_semantic", "futures_daily"])
def test_just_started_is_not_stuck(event):
    s = _sched({event: _entry(0.2)})          # 12 秒前起跑
    assert s._stuck_events(now=_NOW) == []


# ── 2. per-event 预算: 长事件不被短预算误伤 ──────────────────────────────────

def test_post_market_at_129min_is_not_stuck():
    """09-08 实测 post_market 15:05→17:14 = 129min。全局 90min 会误报。"""
    s = _sched({"post_market": _entry(129)})
    assert s._stuck_events(now=_NOW) == []


def test_qfq_daily_at_119min_is_not_stuck():
    """qfq_daily 16:30 起跑 ~2h。v1 的全局 90min 会在 18:00 必然误报。"""
    s = _sched({"qfq_daily": _entry(119)})
    assert s._stuck_events(now=_NOW) == []


def test_factor_pnl_within_budget_is_not_stuck():
    s = _sched({"factor_pnl": _entry(59)})    # 基线 ~26min
    assert s._stuck_events(now=_NOW) == []


# ── 3. 真超预算仍要报(放宽阈值不能变成失守) ────────────────────────────────

@pytest.mark.parametrize("event,mins", [
    ("qfq_daily", 301),        # 预算 300
    ("post_market", 241),      # 预算 240
    ("factor_pnl", 121),       # 预算 120
    ("itick_daily", 61),       # 预算 60
])
def test_over_budget_is_stuck(event, mins):
    s = _sched({event: _entry(mins)})
    assert s._stuck_events(now=_NOW) == [event]


def test_unknown_event_uses_default_budget():
    below = _sched({"brand_new_event": _entry(STUCK_AFTER_MIN_DEFAULT - 1)})
    above = _sched({"brand_new_event": _entry(STUCK_AFTER_MIN_DEFAULT + 1)})
    assert below._stuck_events(now=_NOW) == []
    assert above._stuck_events(now=_NOW) == ["brand_new_event"]


# ── 4. 非 running / 非当日 / 无 ts ──────────────────────────────────────────

def test_ok_and_failed_are_never_stuck():
    s = _sched({"a": _entry(600, status="ok"), "b": _entry(600, status="failed")})
    assert s._stuck_events(now=_NOW) == []


def test_yesterday_running_is_not_stuck():
    # ⚠ 09-19 00:00 实测抓到的**时钟依赖 bug**：
    #   原来写 `date.today()` —— 那是**真实墙钟**，而 `_stuck_events(now=_NOW)` 用的是
    #   **冻结的 _NOW**(2026-09-18 14:00)。两者混用 ⇒ 跨午夜后 y 从 09-17 变成 09-18，
    #   而 _NOW 不动 ⇒ 计算出的 age 从 34h 变 10h ⇒ 该事件从「尘封跳过」变成「按预算判超时」
    #   ⇒ **23:59 通过、00:00 失败**。整套 pytest 因此不是跨午夜稳定的。
    #   ⇒ 一律以 `_NOW` 为唯一时间基准（测试必须与墙钟无关）。
    y = str(_NOW.date() - timedelta(days=1))
    s = _sched({"a": _entry(600, day=y)})
    # ⚠⚠ 2026-10-01 语义**改了**（账本 `#80`）—— ⭐ **本断言不变，变的是【它为什么成立】**：
    #   ⭐ 原来：因为 `age=34h > 24h` ⇒ **按年龄尘封** ✓
    #   ⭐ 现在：因为 `started(09-17 04:00) < _started_at(09-17 08:00)` ⇒ ⭐ **这条不是本进程写的**
    #     ⇒ 尘封 ✓ ⭐ **两者在这条样本上同结论，而新口径的理由更准**（⭐ 那句注释自己写的目的是
    #     「防『**进程早亡但 state 里仍留 running**』」⇒ ⭐ 那本来就该按【谁写的】判，⛔ 不是按年龄）✓
    assert s._stuck_events(now=_NOW) == []


def test_this_process_running_over_24h_IS_stuck():
    """⭐⭐ **反向**（⚠ 缺了它，本条修法会退化成「永远不报」）——账本 `#80`（2026-10-01）。

    ⭐ 与上一条**只差 9 小时**、**方向相反**，用来把新口径的两侧夹住：
      · `_entry(600, day=昨天)`  ⇒ `started 09-17 04:00` **早于** `_started_at(09-17 08:00)` ⇒ ⛔ 不报
      · `_entry(1500, day=昨天)` ⇒ `started 09-17 13:00` **晚于** `_started_at` ⇒ ⭐ **必须报**
    ⭐ 而后者正是原来那个 **24h 上界的洞**：`age=25h` 的老判据会把它**静默跳过**，
    ⚠ 而 `is_loop_stuck()` 也判不出来（它判的是「**整个循环**不推进」，此样本循环在跑）
    ⇒ ⭐ **两边都不报 = 永久失明** ✓
    """
    y = str(_NOW.date() - timedelta(days=1))
    s = _sched({"a": _entry(1500, day=y)})      # 25 小时前起跑，且**晚于本进程启动**
    assert s._stuck_events(now=_NOW) == ["a"], (
        "⛔ 本进程自己写的 `running` 卡了 25h 却没报 ⇒ ⭐ 那个 24h 尘封的【永久失明】还在")


def test_missing_ts_is_conservatively_reported():
    """无 ts 无法判龄 → 保守仍报(维持原行为, 不静默放行)。"""
    s = _sched({"a": {"date": str(date.today()), "status": "running"}})
    assert s._stuck_events(now=_NOW) == ["a"]


# ── 5. 预算表自身的健全性 ───────────────────────────────────────────────────

def test_every_scheduled_event_has_a_budget():
    """SCHEDULE 里的每个事件都必须登记预算, 否则将来加事件会悄悄用默认值。"""
    from src.agent.scheduler import SCHEDULE
    missing = [e for e, _t, _d in SCHEDULE if e not in EVENT_BUDGET_MIN]
    assert missing == [], f"这些事件没有登记 EVENT_BUDGET_MIN: {missing}"


def test_budgets_are_sane():
    assert all(isinstance(v, int) and v > 0 for v in EVENT_BUDGET_MIN.values())
    # 长事件必须显著大于短事件, 否则 per-event 就白做了
    assert EVENT_BUDGET_MIN["qfq_daily"] > EVENT_BUDGET_MIN["itick_daily"]
