# -*- coding: utf-8 -*-
"""`T-6` 的 D4 重构 · **阶段 0（影子期）**：取锁**只记**，⛔ 绝不阻断（2026-10-01）。

## 阶段 0 的唯一行为

`scheduler._run_handler_and_mark` 对**参与屏障的事件**取一把**窗口锁**，
⚠ 而**拿到与否都不改变行为**：`not got` ⇒ **只记一条 warning** ⇒ ⭐ **handler 照跑** ✓

⚠ 目的：**先把「两个上游会不会真的并发」量出来**，⛔ 不改任何控制流 ✓
（⭐ 形状见 `docs/T6-D4-refactor-design-20261001.md`）

## 本文件钉三件（⭐ 双向）

① ⭐⭐ **不阻断**：**锁被别人持有时，handler 必须仍然被调用** —— ⚠ 这是阶段 0 的**全部承诺**
② ⭐ **反向**：**拿到锁时【不许】记 `would-block`**（⚠ 否则那条日志就不是证据）
③ ⭐ **只有参与屏障的事件才取锁**（⚠ 条件化：⛔ `itick_daily` 之类不该碰这把锁）
"""
from __future__ import annotations

import threading
import pathlib
import sys

import pytest

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC.parent))

from src.agent import scheduler as S  # noqa: E402
from src.utils.resource_lock import resource_lock, window_lock_path  # noqa: E402


def _sched(handler):
    """构造一个不走 `__init__` 的实例（⚠ 同 `test_stuck_events` 的契约：必须补 `__init__` 会建的属性）。"""
    s = S.TradingScheduler.__new__(S.TradingScheduler)
    s.on_event = handler
    s._last_status = {}
    s._last_run = {}
    s._state_lock = threading.RLock()
    s._state_corrupt = False
    return s


def _calls():
    calls = []
    return calls, (lambda ev, desc: (calls.append(ev), {"produced": 1})[1])


WINDOW = "2026-10-01"


@pytest.fixture(autouse=True)
def _never_touch_production(tmp_path, monkeypatch):
    """⛔⛔ 本文件**绝不许**碰生产：把【锁目录】与【调度状态文件】都指到 tmp。

    ⚠ 2026-10-01 实伤（⭐ 就发生在本文件身上，而且是**每跑一次测试就写一次**）：
      它原来用**模块级的真 `LOCK_DIR`** + 真窗口 `2026-10-01`，并调 `_run_handler_and_mark`
      ⇒ 每跑一次就朝生产写两样：
      ① 真锁文件 `logs/locks/post_market_barrier__2026-10-01.lock`；
      ② ⭐ `<EXCLUDED_DATA_ROOT>\\database\\scheduler_state.json` —— 它把 `post_market` 记成了
         `{"date":"2026-10-01","status":"failed","error":"boom"}`，
         ⚠ **那个 `"boom"` 就是本文件 `test_lock_is_released_even_when_the_handler_raises` 造的**
         ⇒ ⭐ **测试夹具的字串进了生产状态**。
    ⚠ 后果**有限但真实**：当天健康视图会把 `post_market` 报成 failed（自愈点 = 16:30 真跑时覆盖它）；
      ✅ 而「防重跑」用的是 `_last_run`（本文件不写它）⇒ ⛔ **不会导致当天不跑**（⚠ 这点我核过）✓
    ⭐ 判据：**本文件跑完，生产那两个文件一个字节都不该变** ✓
    """
    monkeypatch.setattr(S, "LOCK_DIR", str(tmp_path / "locks"))
    monkeypatch.setattr(S, "_STATE_FILE", str(tmp_path / "scheduler_state.json"))
    monkeypatch.setattr(S, "_SHADOW_LOG", str(tmp_path / "locks" / "d4_shadow.jsonl"))
    return tmp_path


def _lock_path():
    """⭐ 从**当前**的 `S.LOCK_DIR` 算锁路径 —— ⚠ 所以它跟着上面那个 fixture 走，
    ⛔ 不写死真实目录（⭐ 这正是实伤那次的成因：写死了）。"""
    return window_lock_path(S.LOCK_DIR, S._BARRIER_RESOURCE, WINDOW)


# ── ① ⭐⭐ 不阻断：别人持着锁，handler 也必须跑 ──────────────────────
def test_shadow_lock_held_by_someone_else_still_runs_the_handler():
    """⭐⭐ 阶段 0 的**全部承诺**：⛔ 不阻断 ⇒ 锁被占时 handler 仍然被调用 ✓"""
    calls, h = _calls()
    s = _sched(h)
    with resource_lock(_lock_path()) as outer:            # ⭐ 别人先拿着
        assert outer is True, "⚠ 前置：外层必须拿到锁（否则本节量不到东西）"
        status = s._run_handler_and_mark("post_market", "收盘全流程", WINDOW)
    assert calls == ["post_market"], (
        "⛔⛔ 锁被别人持有时 handler 【没有】被调用 ⇒ ⭐ 阶段 0 变成了【阻断】"
        "（⚠ 那是阶段 1 的事，⛔ 不是阶段 0 该做的）")
    assert status == "ok", "⛔ handler 的产出声明没被采信 ⇒ 影子期动了控制流"


# ── ② ⭐ 反向：拿到锁时不许报 would-block ───────────────────────────
def test_no_would_block_when_the_lock_is_free():
    """⚠ 反向：⭐ 若空闲时也报，那条日志就**不是**「并发」的证据 ⇒ 阶段 0 白做 ✓"""
    calls, h = _calls()
    s = _sched(h)
    status = s._run_handler_and_mark("post_market", "收盘全流程", WINDOW)
    assert calls == ["post_market"] and status == "ok"


# ── ③ ⭐ 条件化：非屏障事件不该碰这把锁 ─────────────────────────────
def test_non_barrier_event_does_not_take_the_lock():
    """⚠ 只对**参与屏障的事件**取锁 ⇒ ⭐ 故「别人持锁」对非屏障事件**毫无影响** ✓"""
    calls, h = _calls()
    s = _sched(h)
    assert "itick_daily" not in S._BARRIER_EVENTS, "⚠ 前置：本用例假设 itick_daily 不参与屏障"
    with resource_lock(_lock_path()) as outer:
        assert outer is True
        status = s._run_handler_and_mark("itick_daily", "分钟采集", WINDOW)
    assert calls == ["itick_daily"] and status == "ok"


# ── ④ ⭐ 异常路径：handler 抛了，锁也必须释放（否则阶段 1 会死锁）──
def test_lock_is_released_even_when_the_handler_raises():
    def boom(ev, desc):
        raise RuntimeError("boom")
    s = _sched(boom)
    status = s._run_handler_and_mark("post_market", "收盘全流程", WINDOW)
    assert status == "failed", "⚠ handler 上抛必须记 failed（原有行为，⛔ 不许被影子期改动）"
    # ⭐ 锁必须已释放：再拿一次应当成功
    with resource_lock(_lock_path()) as again:
        assert again is True, "⛔ handler 抛异常后锁没释放 ⇒ ⚠ 阶段 1 会死锁"


# ── ⑥ ⭐⭐ 观察出口：被占时必须【落一行到文件】⛔ 不能只打日志 ─────────
def test_contention_is_recorded_to_a_file(tmp_path, monkeypatch):
    """⭐⭐ 账本 `T-6` 的 D4 阶段 0 **要能观察** ⇒ 被占时必须落文件。

    ⚠ 为什么不能只打日志：⭐ `web_server` 由 `watchdog.bat` 以 `start /min "" …` 起、
    ⛔ **没有重定向** ⇒ 日志落进一个**最小化的控制台窗口** ⇒ ⭐ 观察数据会随窗口消失 ✓
    （⚠ 本仓同一个形状吃过一次：`restart_and_verify` 的计划任务 stdout 曾被丢弃）
    """
    import json
    p = tmp_path / "d4_shadow.jsonl"
    monkeypatch.setattr(S, "_SHADOW_LOG", str(p))
    S._shadow_record("post_market", WINDOW)
    S._shadow_record("factor_pnl", WINDOW)
    lines = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(lines) == 2, "⛔ 被占两次却只落了 %d 行" % len(lines)
    assert {x["event"] for x in lines} == {"post_market", "factor_pnl"}
    assert all(x.get("ts") and x.get("window") == WINDOW for x in lines), "⚠ 每行要带时刻与窗口"


def test_shadow_record_never_raises_even_if_it_cannot_write(monkeypatch):
    """⛔ 观察失败不许抛 —— ⚠ 一次观察不该把被观察的调度弄挂 ✓"""
    monkeypatch.setattr(S, "_SHADOW_LOG", "Z:/definitely-not-a-drive/x.jsonl")
    S._shadow_record("post_market", WINDOW)      # ⭐ 不抛 = 通过


def test_shadow_log_is_built_from_the_lock_dir():
    """⚠ 观察文件必须**从 `LOCK_DIR` 派生**（与锁同址），⛔ 不写死、⛔ 不进 `database/` ✓

    ⚠ 为什么改成【读源码】而⛔ 不读 `S._SHADOW_LOG`：本文件有一条 autouse fixture 会把它
      指到 tmp ⇒ ⚠ 读运行值只测得到 patch 之后的东西，⛔ 测不到它**默认**落在哪 ✓
    """
    src = (SRC / "agent" / "scheduler.py").read_text(encoding="utf-8")
    assert '_SHADOW_LOG = os.path.join(LOCK_DIR, "d4_shadow.jsonl")' in src, (
        "⚠ 观察文件的位置变了 ⇒ 它应当从 LOCK_DIR 派生（与锁同址）✓")


def test_the_contention_branch_actually_calls_the_recorder():
    """⭐ **接线断言**：⛔ 防「函数写了没人调」—— ⚠ 上面几条测的是【函数本身】，
    少了本条，把调用点删掉它们**全绿**（⭐ 那就是「零消费者」的死代码）✓"""
    src = (SRC / "agent" / "scheduler.py").read_text(encoding="utf-8")
    # ⚠⚠ 必须断言**调用形态**，⛔ 不能只写 `_shadow_record(event_name` ——
    #   ⭐ 那个串**在函数定义那一行也有**（`def _shadow_record(event_name: str, …)`）
    #   ⇒ ⚠ 我第一版就是这么写的，**喂靶删掉调用点它仍然绿**（⭐ 假阳性守卫）✓
    assert "_shadow_record(event_name, str(today_str))" in src, (
        "⛔ 被占分支里**没有**调观察出口 ⇒ ⭐ D4 阶段 0 观察不到东西（等于没设置观察）")


# ── ⑤ ⚠ 前置：屏障资源名是【按被争用的东西】命名的，⛔ 不是事件名 ──
def test_the_barrier_lock_is_not_named_per_event():
    """⛔ 若按事件名命名，两个上游会拿两把锁 ⇒ 谁也挡不住谁 ⇒ 屏障失效（设计 §7）✓"""
    assert S._BARRIER_RESOURCE not in S._BARRIER_EVENTS, (
        "⛔ 屏障资源名与事件名重合 ⇒ 复核：它必须按【被争用的那个东西】命名 ✓")
    assert set(S._BARRIER_EVENTS) == {"post_market", "factor_pnl"}, (
        "⚠ 参与屏障的事件集合变了 ⇒ 请重读设计 §0（为什么只有这两个上游）")
