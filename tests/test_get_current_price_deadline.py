# -*- coding: utf-8 -*-
"""N13 回归：`_get_current_price` 必须有**硬截止**（tick 线程不得被无界网络调用卡住）。

## 背景（2026-09-23 普查查出）

`_tick`（tick 线程）→ `_auto_prune_positions` → `for candidates[:3]` → `_get_current_price`
→ `sc.get_stock_quotes([symbol])`，而该调用**无硬超时**（本仓 08-25 事故：曾卡 21 分钟）
⇒ tick 阻塞 ⇒ `last_tick` 变旧 ⇒ watchdog 判 FROZEN 杀掉。
同一类缺陷本仓**已修两处**（注释里标了号），**这是第三处**。

## 本文件验两件（缺一不可）

1. **机制**：喂一个**永不返回**的取价 ⇒ 本函数必须在截止附近返回 `0.0`（而不是跟着卡）。
   ⚠ 同时给出**对照**：同一份坏样本喂给"没有截止的调用" ⇒ 确实会卡 —— 证明夹具真的坏。
2. **算术**：截止值必须 **< 看门狗 FROZEN 线**、且 **3×截止 < SCAN_INTERVAL**
   （调用点最多 3 次）—— 否则"加了截止"也可能仍触发冻结。
"""
from __future__ import annotations

import time

import pytest

from src.agent.trading_daemon import SCAN_INTERVAL, TradingDaemon

# 看门狗的 FROZEN 判据：`scripts/watchdog_probe.py:6` —— last_tick 停滞 >300s 即判冻结。
WATCHDOG_FROZEN_S = 300


class _BareDaemon(TradingDaemon):
    """只承载 `_get_current_price` 需要的字段（绕开 __init__ 的重型初始化）。"""

    def __init__(self):
        self._QUOTE_DEADLINE_S = TradingDaemon._QUOTE_DEADLINE_S
        self._QUOTE_THREADS_MAX = TradingDaemon._QUOTE_THREADS_MAX


def _hang(*_a, **_kw):
    """已知坏样本：永不返回。"""
    time.sleep(600)
    return None


def test_hanging_fetch_returns_within_deadline(monkeypatch):
    """机制：永不返回的取价 ⇒ 在截止附近返回 0.0。"""
    from src.data.sources.sina_client import SinaClient
    monkeypatch.setattr(SinaClient, "get_stock_quotes", _hang, raising=True)
    d = _BareDaemon()
    d._QUOTE_DEADLINE_S = 1              # 只验机制；常数本身的边界由下面那条测
    t0 = time.time()
    price = d._get_current_price("000001")
    dt = time.time() - t0
    assert price == 0.0, f"超时应返回 0.0（调用点据此跳过该候选），实际 {price}"
    assert dt < 3.0, f"必须在截止(1s)附近返回，实际 {dt:.1f}s"


def test_known_bad_baseline_actually_hangs(monkeypatch):
    """对照：同一份坏样本喂给**没有截止**的调用 ⇒ 确实卡住。

    ⚠ 没有这条，"上一个测试通过"就可能只是因为夹具根本没坏（准则 10）。
    用 0.5s 的守护窗口观察它在跑（不真的等 600s）。
    """
    import threading
    from src.data.sources.sina_client import SinaClient
    monkeypatch.setattr(SinaClient, "get_stock_quotes", _hang, raising=True)
    sc = SinaClient(cache_enabled=False)
    done = threading.Event()

    def _naive():
        try:
            sc.get_stock_quotes(["000001"])
        finally:
            done.set()

    t = threading.Thread(target=_naive, daemon=True)
    t.start()
    assert not done.wait(0.5), "已知坏样本竟然 0.5s 内返回了 ⇒ 夹具失效，本文件的结论不成立"


def test_fast_fetch_is_unchanged(monkeypatch):
    """不改变成功路径：取价很快时，返回值与从前的实现一致（原样透出 price）。"""
    import pandas as pd
    from src.data.sources.sina_client import SinaClient
    df = pd.DataFrame([{"code": "000001", "price": 12.34}])
    monkeypatch.setattr(SinaClient, "get_stock_quotes", lambda *a, **k: df, raising=True)
    d = _BareDaemon()
    assert d._get_current_price("000001") == pytest.approx(12.34)


def test_deadline_arithmetic_is_below_freeze_and_scan_interval():
    """算术：截止值必须同时低于 FROZEN 线和「3 次调用 < 一个 tick」。

    调用点是 `for best in candidates[:3]`（`_redeploy_cash`）⇒ 最坏 3 倍。
    """
    dl = TradingDaemon._QUOTE_DEADLINE_S
    assert dl > 0
    assert dl < WATCHDOG_FROZEN_S, (
        f"截止 {dl}s 不低于看门狗 FROZEN 线 {WATCHDOG_FROZEN_S}s ⇒ 仍可能被判定冻结")
    assert 3 * dl < SCAN_INTERVAL, (
        f"3×截止 = {3*dl}s 超过 SCAN_INTERVAL({SCAN_INTERVAL}s) ⇒ 一次再投资会撑爆一个 tick")


# ── 准则 13「准入 ≠ 清理」：被截止丢弃的线程谁清 ─────────────────────────────

def _live_quote_threads(d):
    return [t for t in getattr(d, "_quote_threads", []) if t.is_alive()]


def test_abandoned_threads_are_capped(monkeypatch):
    """源持续不可用 ⇒ 被丢弃的线程必须**有上限**，不能每 15 分钟漏 3 个、单调累积。

    ⚠ 这是准则 13 的现场：Python 杀不掉卡死的线程，"等超时就放弃"是唯一手段
      ⇒ **"已经漏出去的那些谁清"必须有答案** —— 本实现答的是"准入侧设上限"。
    """
    from src.data.sources.sina_client import SinaClient
    monkeypatch.setattr(SinaClient, "get_stock_quotes", _hang, raising=True)
    d = _BareDaemon()
    d._QUOTE_DEADLINE_S = 0.3
    d._QUOTE_THREADS_MAX = 2
    import time as _t
    for i in range(6):                       # 反复"源不可用"
        t0 = _t.time()
        assert d._get_current_price(f"00000{i}") == 0.0
        if i >= d._QUOTE_THREADS_MAX:        # 触顶后应当**不再发起**（立刻返回）
            assert _t.time() - t0 < 0.2, (
                f"第 {i+1} 次仍花了 {_t.time()-t0:.2f}s ⇒ 触顶后还在发起新线程")
    live = _live_quote_threads(d)
    assert len(live) <= d._QUOTE_THREADS_MAX, (
        f"被丢弃的线程 {len(live)} 个 > 上限 {d._QUOTE_THREADS_MAX} ⇒ 只准入不回收，会单调累积")


def test_finished_threads_are_reclaimed(monkeypatch):
    """反向：源正常时，跑完的线程**要被划掉** ⇒ 上限不会把健康源永久挡住。

    没有这条，"加上限"就可能变成"跑几次之后永远拒绝取价"（把守卫改成新的故障源）。
    """
    import pandas as pd
    from src.data.sources.sina_client import SinaClient
    df = pd.DataFrame([{"code": "000001", "price": 9.99}])
    monkeypatch.setattr(SinaClient, "get_stock_quotes", lambda *a, **k: df, raising=True)
    d = _BareDaemon()
    d._QUOTE_THREADS_MAX = 1                 # 故意设成 1：只要回收正常，就不会被挡住
    for _ in range(5):
        assert d._get_current_price("000001") == pytest.approx(9.99)
    assert len(_live_quote_threads(d)) == 0, "跑完的线程没有被划掉 ⇒ 上限会永久挡住健康源"


# ── 复用件本身（本文件第 4 处同类：`chart_math` 取日线也走它）─────────────────

def test_bounded_fetch_times_out_and_returns_none(monkeypatch):
    """`_bounded_fetch`：永不返回的 fn ⇒ 在截止附近返回 None（调用方按"拿不到"处理）。"""
    d = _BareDaemon()
    d._QUOTE_DEADLINE_S = 1
    import time as _t
    t0 = _t.time()
    assert d._bounded_fetch(_hang, "probe") is None
    assert _t.time() - t0 < 3.0


def test_bounded_fetch_passes_through_value_and_exceptions(monkeypatch):
    """两向都验：正常值原样透出；**fn 抛异常也返回 None**（不让异常穿透 tick）。"""
    d = _BareDaemon()
    assert d._bounded_fetch(lambda: 42, "probe") == 42

    def _boom():
        raise RuntimeError("boom")
    assert d._bounded_fetch(_boom, "probe") is None


def test_tick_path_sites_route_through_the_helper():
    """静态：tick 路径上那两处**必须**走同一个 `_bounded_fetch`（不再各修各的）。

    ⚠ 这是一条**形状**判据（不是类别判据）—— 它挡的是"有人把某处改回直接调用"。
      真正的类别守卫是 `scripts/unbounded_call_census.py --loops`（人读）。
    """
    import pathlib
    src = pathlib.Path("src/agent/trading_daemon.py").read_text(encoding="utf-8")
    # 第四处：chart_math 的取日线必须包在 _bounded_fetch 里
    assert "daily = self._bounded_fetch(" in src, (
        "chart_math 取日线没有走 _bounded_fetch ⇒ tick 线程又会被无界网络调用卡住")
    # 第三处：_get_current_price 的取价必须包在 _bounded_fetch 里
    assert "q = self._bounded_fetch(lambda: sc.get_stock_quotes([symbol])" in src, (
        "_get_current_price 没有走 _bounded_fetch")
