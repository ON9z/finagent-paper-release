"""守护线程「存活性/自愈」回归测试。

背景（08-24 事故）: daemon 线程卡死在阻塞 I/O, is_alive() 仍为 True, 健康监控
只查「线程死了没」, 查不出冻结 → 整早盘空转、丢一天交易。本文件把「冻结检测 +
强制重建」这条自愈链路做成可模拟运行的回归测试, 防止以后再退化。

覆盖:
  1. _daemon_frozen 检测逻辑（纯函数, 冻结/健康/停摆/无心跳/坏时间戳）。
  2. force_restart 强制重建的接线不变量（代际自增 + 换线程 + 心跳复位）。
  3. 代际退场语义: 旧代际线程在 generation 变更后必须退出（不重建同线程）。
  4. start 能恢复「已死线程」, stop 会推进代际。
"""
import threading
import time
from datetime import datetime, timedelta

import pytest

from src.agent import trading_daemon as td
from src.agent.trading_daemon import TradingDaemon
from src.web_server import _daemon_frozen


def _make_stale(frozen_for_seconds=600):
    return (datetime.now() - timedelta(seconds=frozen_for_seconds)).strftime("%Y-%m-%d %H:%M:%S")


class _FakeDaemon:
    """仅承载 _daemon_frozen 需要的字段, 避免实例化真实 TradingDaemon。"""
    def __init__(self, running=True, last_tick=None):
        self._running = running
        self._status = {"last_tick": last_tick}


_ORDER_MGR_SENTINEL = object()   # 见 `_NoopDaemon.__init__` 里 W52 ③ 那段注释


class _NoopDaemon(TradingDaemon):
    """绕过 TradingDaemon.__init__ 的重型初始化(HunterStrategy 等), 只保留
    force_restart/start/stop/_run 依赖的字段, 并让 _tick 空转。

    ⚠ 本 stub 必须与 `TradingDaemon.__init__` 的**依赖字段集**保持同步。
    09-17 A7/#75 修复后, `force_restart` 新增依赖 `_status_lock` / `_stop_evt` /
    `_restart_*` —— 漏补就会以 `AttributeError: '_NoopDaemon' object has no attribute ...`
    的形式表现为「既有测试回归」。**改 force_restart 的依赖 → 同步改这里。**
    """
    def __init__(self):
        self._thread = None
        self._running = False
        self._generation = 0
        self._status = {"status": "idle", "last_scan": None, "trades_today": 0,
                        "signals_today": 0, "lessons_today": 0, "market_open": False,
                        "hunter_mode": "defensive", "last_tick": None}
        # ── A7/#75 修复后 force_restart 的新依赖（与 __init__ 保持一致）──
        self._status_lock = threading.Lock()
        self._stop_evt = threading.Event()
        self._restart_history = []
        self._restart_exhausted = False
        self._leaked_threads = 0
        # ── W52 ③（2026-10-08 落地）后 `start()` 的新依赖 ──
        # ⚠ `start()` 现在会跑一次 `pending_orders` 迁移；本 stub 是【单元测试】，
        #   ⛔ 不许因为起个线程就连生产库（真 `AsyncOrderManager()` 会 open 写连接）。
        #   ⇒ 给一个非 None 的哨兵 = 「迁移已跑过」⇒ `_ensure_order_schema` 直接短路。
        #   （迁移本身的接线/幂等/失败不阻断，由 `tests/test_w52_migration_runs_at_daemon_start.py` 覆盖。）
        self._async_orders = _ORDER_MGR_SENTINEL

    def _tick(self):
        pass


# --- _daemon_frozen 检测 ---

def test_frozen_detected_when_heartbeat_stale():
    assert _daemon_frozen(_FakeDaemon(running=True, last_tick=_make_stale(600))) is True


def test_not_frozen_when_heartbeat_fresh():
    assert _daemon_frozen(_FakeDaemon(running=True, last_tick=_make_stale(10))) is False


def test_not_frozen_when_stopped():
    # 故意 stop 的 daemon(_running=False)即便心跳久远也不该被误判为冻结。
    assert _daemon_frozen(_FakeDaemon(running=False, last_tick=_make_stale(3600))) is False


def test_not_frozen_when_no_heartbeat_yet():
    # 冷启动后尚未产生首个 tick(last_tick=None)不得判冻结, 否则会误 force_restart。
    assert _daemon_frozen(_FakeDaemon(running=True, last_tick=None)) is False


def test_not_frozen_on_malformed_timestamp():
    assert _daemon_frozen(_FakeDaemon(running=True, last_tick="garbage")) is False


def test_threshold_around_300s():
    # 阈值是「>300s 才冻结」; 用留足余量的边界值避免墙钟推进导致的抖动。
    assert _daemon_frozen(_FakeDaemon(running=True, last_tick=_make_stale(299))) is False
    assert _daemon_frozen(_FakeDaemon(running=True, last_tick=_make_stale(301))) is True


# --- force_restart 强制重建接线 ---

def test_force_restart_increments_generation_and_rebuilds_thread():
    d = _NoopDaemon()
    d._running = True
    gen0 = d._generation
    old_thread = threading.Thread(target=d._run, args=(gen0,), daemon=True)
    old_thread.start()
    # 模拟冻结: 心跳早已停滞
    d._status["last_tick"] = _make_stale(3600)

    d.force_restart()

    assert d._generation == gen0 + 1
    assert d._running is True
    assert d._thread is not None and d._thread is not old_thread
    # ⚠ 09-17 订正: 本条**原为**「心跳被复位为新鲜, 防止同一冻结被 30s 内的下次检查再次触发」
    #    —— 那正是 #75 的缺陷本身: force_restart 把「冻结」从自己的心跳上抹掉,
    #    /api/liveness 与 watchdog 于是永远看不见反复冻结(08-31/09-03 各 25 分钟被掩盖)。
    #    **这个测试在保护缺陷**, 是 #75 长期存活的原因之一。现改为断言正确行为:
    #    last_tick 不被 force_restart 触碰(冻结对 watchdog 持续可见);
    #    重启这件事改由 last_restart / restart_count 记账。
    stale = _make_stale(3600)
    assert d._status["last_tick"] == stale, (
        "force_restart 又复位了 last_tick —— 冻结被自己抹掉, watchdog 永远看不见(#75 回归)"
    )
    assert d._status.get("last_restart") is not None, "重启未记账到 last_restart"
    assert d._status.get("restart_count", 0) >= 1
    # 收尾: 让新旧线程都能退出
    d._running = False
    d._stop_evt.set()
    d._generation += 1


def test_old_generation_thread_exits(monkeypatch):
    """代际退场: force_restart 推进 generation 后, 旧代际线程必须退出循环。"""
    # 让 _run 内的 time.sleep 变无操作, 否则旧线程会睡在 sleep(120) 里不退出。
    monkeypatch.setattr("time.sleep", lambda s: None)
    d = _NoopDaemon()
    d._running = True
    gen0 = d._generation
    old = threading.Thread(target=d._run, args=(gen0,), daemon=True)
    old.start()

    d.force_restart()  # generation -> gen0+1, 起新线程

    old.join(timeout=2)
    assert not old.is_alive(), "旧代际线程未随 generation 变更退出, 会与新线程并发重复 _tick"
    d._running = False
    d._generation += 1


# --- start / stop 语义 ---

def test_start_recovers_dead_thread():
    d = _NoopDaemon()
    d._running = True          # 模拟「线程已死但 _running 仍 True」的真崩溃
    d._thread = None
    d.start()
    assert d._thread is not None and d._thread.is_alive()
    d._running = False
    d._generation += 1


def test_stop_advances_generation():
    d = _NoopDaemon()
    d._running = True
    d._thread = threading.Thread(target=d._run, args=(d._generation,), daemon=True)
    d._thread.start()
    gen0 = d._generation
    d.stop()
    assert d._generation > gen0
    assert d._running is False
