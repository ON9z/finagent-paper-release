# -*- coding: utf-8 -*-
r"""⭐ 闸：**调度器的自愈**必须真的接通（账本 `#147` 的 Scheduler 半）。

## 它盯的病

⚠ `_health_monitor` 里原来是 `if _scheduler_instance is not None:`——**没有 `else`**
  ⇒ ⭐ 实例为 `None`（= 启动块里 `TradingScheduler()` 构造失败）时**整块被跳过**
  ⇒ 永久无调度，而 `_health_status["scheduler"]` **停在初始值** `"stopped"`
  ⚠ **与「还没起」不可区分** ⇒ 静默 ✓
⭐ 而下面那条支**只管「实例在、线程死了」**（`_running` 仍 True）⇒ 是**两件事** ✓

## ⚠⚠ 判据形状（账本 `#147` 逐字要求）

> 「⚠ 判据必须【**注入构造失败**】——『日志里有 scheduler 启动』这种判据**未修时也会通过**」✓

⇒ ⭐ 所以本文件**注入** `TradingScheduler()` 抛异常，断言 `_health_status` 里**留下痕迹**
  （⛔ 不是断言「有人 print 过」）✓

## ⚠ 反向边界（⭐ 这一条同等重要）

⭐ `on_schedule_event` **⛔ 不许被 hoist 到模块级** —— 它捕获 `run_server()` 的局部量
  （那些类是在同一个 try 块里 import 的）⇒ ⚠ **hoist 会打断闭包，而闭包错是静默的** ✓
⭐ 本笔的解法是**把它存进模块级引用 `_schedule_handler`**（⭐ 它本来只是被**赋值成属性**、
  ⛔ 不需要在模块作用域被**引用**）⇒ ⭐ 所以那个「仍是嵌套」的性质**必须被守住** ✓

⚠ 只读源码 + 直接调那个函数；⛔ 不起服务器、⛔ 不碰网络、⛔ 不碰 DB。
"""
from __future__ import annotations

import ast
import pathlib

import pytest

from src import web_server as ws
from src.agent import scheduler as sched_mod

SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "web_server.py"


@pytest.fixture(autouse=True)
def _reset_spawn_state(monkeypatch):
    """⚠ 每个用例前后把模块级的退避/实例状态复位（⛔ 否则冷却会挡住后续调用）。"""
    for name, val in (("_scheduler_instance", None), ("_schedule_handler", None),
                      ("_SCHED_SPAWN_FAILS", 0), ("_SCHED_SPAWN_COOLDOWN_UNTIL", 0.0)):
        monkeypatch.setattr(ws, name, val, raising=False)
    monkeypatch.setitem(ws._health_status, "scheduler", "stopped")
    yield


class _FakeSched:
    def __init__(self):
        self._running = False
        self.on_event = None

    def start(self):
        self._running = True


def test_injected_construction_failure_leaves_a_trace(monkeypatch):
    """⭐⭐ 核心：**注入构造失败** ⇒ `_health_status` 必须留痕（⛔ 不是只 print）。

    ⚠ 这就是账本 `#147` 要的那个判据形状 —— 「日志里有启动」未修时也会通过。
    """
    monkeypatch.setattr(ws, "_schedule_handler", lambda *a: None)   # 有 handler，放行到构造
    def _boom():
        raise RuntimeError("注入的构造失败")
    monkeypatch.setattr(sched_mod, "TradingScheduler", _boom)

    ok, why = ws._spawn_scheduler()
    assert ok is False, "⛔ 构造失败却返回成功"
    st = ws._health_status["scheduler"]
    assert "SPAWN-FAIL" in st, f"⛔ 失败没留痕 ⇒ 静默（现状 = {st!r}）"
    assert "注入的构造失败" in st, "⛔ 留痕里没有原因 ⇒ 排查时看不到为什么"
    assert ws._SCHED_SPAWN_FAILS == 1, "⛔ 失败计数没涨 ⇒ 退避不会生效"


def test_success_path_is_visible(monkeypatch):
    """✅ 对照：构造成功 ⇒ `_health_status` 看得出「起来了」，且 handler 挂上了。"""
    monkeypatch.setattr(ws, "_schedule_handler", lambda *a: None)
    monkeypatch.setattr(sched_mod, "TradingScheduler", _FakeSched)

    ok, why = ws._spawn_scheduler()
    assert ok is True and why == "spawned"
    assert "spawned" in ws._health_status["scheduler"]
    assert ws._scheduler_instance.on_event is ws._schedule_handler, \
        "⛔ handler 没挂上去 ⇒ 起了个「收到事件也没人处理」的调度器"


def test_default_deny_without_handler(monkeypatch):
    """⭐⭐ **默认拒绝**：没有 handler ⇒ ⛔ 不许创建（否则会起一个空转的调度器）。

    ⚠ 这是本笔的一个**新增安全边界**：`_spawn_scheduler` 是模块级的，收不到那个嵌套的
    `on_schedule_event` ⇒ ⭐ 若引用还没填，就必须**拒绝**，⛔ 不能硬起 ✓
    """
    monkeypatch.setattr(ws, "_schedule_handler", None)
    monkeypatch.setattr(sched_mod, "TradingScheduler", _FakeSched)
    ok, why = ws._spawn_scheduler()
    assert ok is False and why == "no-handler"
    assert ws._scheduler_instance is None, "⛔ 没有 handler 也把调度器建起来了"


def test_health_monitor_has_the_none_branch():
    """⭐ **接线断言**（源码级）：`_health_monitor` 里必须有「实例为 None ⇒ 重建」那一支。

    ⚠ 为什么用源码断言：⭐ 那支的**可达性**要「启动块构造失败」才成立 ⇒ 运行期构造不出来 ✓
    """
    src = SRC.read_text(encoding="utf-8")
    i = src.index("def _health_monitor")
    j = src.index("\ndef ", i + 10)          # 到下一个顶层 def 为止
    blk = src[i:j]
    assert "if _scheduler_instance is None:" in blk, (
        "⛔ `_health_monitor` 里没有「实例为 None」的分支 ⇒ 实例缺失时没人重建（账本 `#147` 的原病）")
    assert "_spawn_scheduler()" in blk, "⛔ 有分支但没走唯一创建点"


def test_on_schedule_event_is_still_nested():
    """⭐⭐ **反向边界**：`on_schedule_event` **⛔ 不许被 hoist** 到模块级。

    ⚠ 它捕获 `run_server()` 的局部量（那些类在同一 try 块里 import）⇒
      ⭐ hoist 会打断闭包、而**闭包错是静默的**（行为变了但不报错）✓
    ⭐ 本笔的解法是「存进模块级引用」，⛔ **不是**搬家 ⇒ 所以这条性质要守住 ✓
    """
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    offs = [n.col_offset for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "on_schedule_event"]
    assert offs, "⛔ 找不到 on_schedule_event"
    assert offs[0] != 0, (
        "⛔ on_schedule_event 被 hoist 到模块级了 —— ⚠ 那会打断它对 run_server 局部量的捕获；"
        "⭐ 自愈不需要 hoist：把它存进 `_schedule_handler` 即可")
