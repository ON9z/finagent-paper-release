# -*- coding: utf-8 -*-
"""把「不可阻塞的 tick 路径」与「可以慢的网络取数」分开。

背景（2026-09-22，总账 N10）:
  `trading_daemon._grade_signals` 对**每个信号**串行调用 `get_control` / `get_flow`，
  两者都是同步 `urllib.request.urlopen`。当日候选 184~224 只 ⇒ 累加远超
  `scripts/watchdog_probe.py:6` 的 **300s** 阈值 ⇒ `Daemon FROZEN` ⇒ watchdog 杀进程。
  py-spy 存档栈（`logs/watchdog_stacks.log`，PID 31244）:
      read(ssl.py:1166) ← get_control(control.py:68) ← _grade_signals(trading_daemon.py:3305)
  ⚠ 且本项目 08-25/09-03 已记载：**Windows SSL read 卡死时 `urlopen(timeout=)` 不生效**
    （曾卡 21 分钟）⇒ 单次也可能冻，不只是累加。

修法: tick 侧只读缓存（**绝不发网络**），未命中则**非阻塞**入队；网络取数在后台 daemon 线程做。

三条不变量（改动时别破坏）:
  1. **`fetch_one` 必须在调用时**才去取 fetcher 实例，不能在构造时绑定 ——
     `src/replay/driver.py` 靠替换 `get_control_fetcher` / `get_money_flow_fetcher`
     来关掉实时取数（重放时拿到「现在」的数据会造成未来函数）。构造时绑定就绕过了注入。
  2. **队列必须有回收**（`recent_ttl`）—— 否则「永远取不到」的代码会被每个 tick 重复入队，
     队列单调增长，而它**每一秒都看起来在工作**（教训：准入≠清理 ⇒ 单调累积）。
  3. **worker 是 daemon 线程** —— 卡死的 SSL read 不会阻塞进程退出。
"""
from __future__ import annotations

import queue
import threading
import time

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class PrefetchPool:
    """后台预热池。tick 侧只 `request()`（非阻塞），取数在 daemon 线程里做。"""

    def __init__(self, name: str, fetch_one, workers: int = 3,
                 recent_ttl: float = 3600.0, max_recent: int = 20000) -> None:
        self._name = name
        self._fetch_one = fetch_one          # ⚠ 见模块 docstring 不变量 1
        self._workers = max(1, int(workers))
        self._recent_ttl = float(recent_ttl)
        self._max_recent = int(max_recent)
        self._q: "queue.Queue[str]" = queue.Queue()
        self._recent: dict[str, float] = {}
        self._lock = threading.Lock()
        self._started = False
        self._attempted = 0
        self._skipped = 0

    # -- tick 侧（必须快，绝不做网络）------------------------------------
    def request(self, codes) -> int:
        """把一批代码放进预热队列。返回**实际入队**数（已入过/刚入过的会被跳过）。非阻塞。"""
        now = time.time()
        queued = 0
        with self._lock:
            # 不变量 2：超过上限先回收已过 TTL 的条目，避免字典单调增长
            if len(self._recent) > self._max_recent:
                cut = now - self._recent_ttl
                self._recent = {k: v for k, v in self._recent.items() if v >= cut}
            for c in codes:
                if not c:
                    continue
                if now - self._recent.get(c, 0.0) < self._recent_ttl:
                    self._skipped += 1
                    continue
                self._recent[c] = now
                self._q.put(c)
                queued += 1
        if queued:
            self._ensure_started()
        return queued

    def stats(self) -> dict:
        with self._lock:
            return {"name": self._name, "queued": self._q.qsize(),
                    "attempted": self._attempted, "skipped": self._skipped,
                    "tracked": len(self._recent), "started": self._started}

    # -- 后台侧 ---------------------------------------------------------
    def _ensure_started(self) -> None:
        if self._started:
            return
        with self._lock:
            if self._started:
                return
            for i in range(self._workers):
                t = threading.Thread(target=self._loop, daemon=True,
                                     name=f"prefetch-{self._name}-{i}")
                t.start()
            self._started = True
            logger.info("prefetch 池已启动: %s (%d workers)", self._name, self._workers)

    def _loop(self) -> None:
        while True:
            code = self._q.get()
            try:
                # 不变量 1：**此刻**才解析 fetcher（保住 replay 的 stub 注入）
                self._fetch_one(code)
            except Exception as e:                       # 单个失败不拖垮 worker
                logger.debug("prefetch %s %s: %s", self._name, code, e)
            finally:
                with self._lock:
                    self._attempted += 1
                self._q.task_done()
