# -*- coding: utf-8 -*-
"""总账 `W52` ③：`pending_orders` 迁移必须在 **daemon 启动时**跑一次，⛔ 不等盘中首次下单。

背景（逐字取自账本 W52 格尾）：
    「③ ⭐⭐ 只剩一件，而它不写生产库：让迁移与交易窗口解耦（或启动时跑一次）
      ⇒ 落点 `src/agent/trading_daemon.py:341 start()`」

用户 2026-10-08 裁决逐字：「W52=不算」⇒「纯代码改动，我可直接做」。

本文件的三条断言（⚠ 缺任一条都测不出这个动作）：
  ① **正**：`start()` 之后，`AsyncOrderManager` 被构造过（= 迁移跑了）。
  ② **反**（双向夹逼的另一半）：**只构造、不 start** ⇒ ⛔ 不许构造。
     ⚠ 少了这条，「①是通过别的路径顺带做到的」就测不出来。
  ③ `start()` 触发的那次构造**失败也不能抛**（否则 daemon 起不来，比静默更坏）。

⛔ 本文件不碰生产库：`AsyncOrderManager` 全程被替换成一个**记录器**（⛔ 真构造器会连
   `<EXCLUDED_DATA_ROOT>\\database\\market_data.db`）。
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.agent.trading_daemon import TradingDaemon  # noqa: E402
from src.simulation import async_orders as ao  # noqa: E402


class _Stub(TradingDaemon):
    """绕过 `TradingDaemon.__init__` 的重型初始化（HunterStrategy 等），只留 start/stop 需要的字段。"""

    def __init__(self):
        self._thread = None
        self._running = False
        self._generation = 0
        self._stop_evt = threading.Event()
        self._ran = False
        # ⚠ 镜像真 `TradingDaemon.__init__` 的这一个字段（`_ensure_order_schema` 靠它判幂等）
        self._async_orders = None

    def _run(self, gen):        # ⛔ 不跑真循环
        self._ran = True


@pytest.fixture()
def recorder(monkeypatch):
    """把 `AsyncOrderManager` 换成记录器 —— ⚠ 本仓代码是【函数内 import】，
    所以 patch 模块属性就能生效（⛔ 不需要 patch trading_daemon）。"""
    calls = []

    def _factory(*a, **kw):
        calls.append((a, kw))
        return object()          # 任何非 None 对象都行

    monkeypatch.setattr(ao, "AsyncOrderManager", _factory)
    return calls


def test_0_probe_is_visible(recorder):
    """正对照：先证明这个记录器真的看得见调用 —— ⛔ 否则下面「没被调用」可能只是探针坏了。"""
    ao.AsyncOrderManager()
    assert len(recorder) == 1, "⛔ 记录器没记到 ⇒ 下面所有断言都可能是恒真"


def test_before_start_nothing_is_built(recorder):
    """② 反方向：只构造实例、不 `start()` ⇒ ⛔ 不许跑迁移。"""
    _Stub()
    assert recorder == [], "⛔ 还没 start() 就构造了下单器 ⇒ 本测试的 ① 就不是 start() 的功劳"


def test_start_runs_the_migration(recorder):
    """① 正方向：`start()` ⇒ 恰好构造一次（= 迁移跑了）。"""
    d = _Stub()
    d.start()
    try:
        assert len(recorder) == 1, (
            "⛔ start() 没有跑 pending_orders 迁移 ⇒ W52 ③ 没接线"
            "（迁移仍只在盘中首次下单时惰性触发）")
        assert d._async_orders is not None
    finally:
        d._running = False
        d._generation += 1


def test_second_start_does_not_rebuild(recorder):
    """幂等：已经建过（含被懒加载建过）⇒ ⛔ 不重复构造。"""
    d = _Stub()
    d._async_orders = None
    d._ensure_order_schema()
    assert len(recorder) == 1
    d._ensure_order_schema()
    assert len(recorder) == 1, "⛔ 第二次仍构造 ⇒ 每次 start/force_restart 都会重开库连接"


def test_build_failure_does_not_block_start(recorder, monkeypatch):
    """③ `AsyncOrderManager()` 抛异常 ⇒ ⛔ 不许冒泡（daemon 必须照样能起来）。"""
    def _boom(*a, **kw):
        raise RuntimeError("database is locked")

    monkeypatch.setattr(ao, "AsyncOrderManager", _boom)
    d = _Stub()
    d.start()                      # ⛔ 不许在这里抛
    try:
        # ⚠ 判据是「交易线程**跑起来了**」而不是「它此刻还活着」——
        #   本桩的 `_run` 立刻返回 ⇒ 到断言这一刻线程已 stopped 是【正常】的。
        #   故：join 到它结束，再断言 `_run` 真的进过。
        assert d._thread is not None, "⛔ 迁移失败把线程都没建起来 ⇒ 迁移不该拦住交易线程"
        d._thread.join(timeout=5)
        assert d._ran, "⛔ 交易线程被迁移失败带停了（`_run` 没进去）⇒ 迁移不该拦住交易线程"
        assert d._async_orders is None, "⛔ 构造失败还留下了半个对象"
    finally:
        d._running = False
        d._generation += 1
