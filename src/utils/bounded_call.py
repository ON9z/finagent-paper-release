# -*- coding: utf-8 -*-
"""**调用方侧的截止**：在 daemon 线程里跑 `fn()`，最多等 `deadline` 秒。

## 为什么需要它（⚠ 不是「加一个 timeout 参数」）

本仓两处逐字记载（⚠ 引用带**符号名**，行号只作附注 —— 见 `handoff/000373.md`）：

- `src/data/prefetch.py`（模块 docstring）：**Windows SSL read 卡死时 `urlopen(timeout=)` 不生效**
  （曾卡 **21 分钟**）⇒ **单次调用也可能冻，不只是累加**。
- `TradingDaemon._bounded_fetch` 的 docstring：⚠ **必须是「调用方侧的截止」**……
  只有**另起线程**才真能封顶。

⇒ 判据是「**卡死时能不能止血**」，⛔ 不是「timeout 参数存不存在」。这两个是**不同的量**
（`handoff/000373.md` 那条「测量更干净 ≠ 判据更强」）。

## 三条设计约束（每条都有过实伤，⛔ 别改掉）

1. ⚠ **daemon 线程，⛔ 不用 `ThreadPoolExecutor`** —— executor 的 worker **默认非 daemon**，
   Python 的 atexit 会 **join** 它们 ⇒ 卡死的 worker 会**拖住解释器退出**。
2. ⚠ **必须有在册表 + 上限**（准则 13「准入 ≠ 清理」）—— Python **杀不掉卡死的线程**
   ⇒ 「等超时就放弃」是唯一手段 ⇒ 那个线程**永久驻留**。⭐ 只做截止 = **只准入不回收**
   ⇒ 源持续不可用时线程**无界累积**（把「调用线程被占住」换成「进程内卡死线程无界累积」）。
3. ⚠ **先回收、再准入** —— 每次调用先把跑完的从在册表划掉。

## ⚠ 在册表归谁：由**调用方**给（`registry` + `cap` 两个参数）

OS 线程是**进程级**资源，按说该进程级单例。⚠ 而本仓有**两条测试把 tick 路径的在册表
钉成【每实例一个】**（`tests/test_get_current_price_deadline.py:_live_quote_threads` 读
`d._quote_threads`；`tests/test_tick_net_bounded.py` 显式 `fake._quote_threads = []`）
⇒ ⭐ 本件**共用实现、在册表由调用方决定归属**：`TradingDaemon` 传自己的实例表，
非 daemon 的消费者传模块级表。⛔ 不替调用方决定 —— 改归属会让那两条断言**空满足**
（`getattr(..., [])` 读到空表 ⇒ `0 <= cap` 恒真 ⇒ 看着全绿而什么都没验）。
"""

import threading

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def bounded_call(fn, label: str, deadline: float, registry: list, cap: int):
    """在 daemon 线程里跑 `fn()`，最多等 `deadline` 秒。**超时/异常/触顶都返回 `None`**。

    Args:
        fn: 无参可调用（调用方用 `lambda` 闭包传参）。
        label: 进日志、进线程名的短标签（如 `"stop-loss-quotes"`）。
        deadline: 秒。
        registry: **在册表**（一个 `list`，由调用方持有）。⚠ 本函数**原地**裁剪它
            （`registry[:] = ...`，⛔ 不是重新绑定）⇒ 调用方持有的别名仍然有效。
        cap: 在册表上限。已满 ⇒ **本次不发起**，立刻返回 `None`。

    Returns:
        `fn()` 的返回值；超时 / `fn` 抛异常 / 触顶 ⇒ `None`。
    """
    registry[:] = [t for t in registry if t.is_alive()]      # ⚠ 先回收（准则 13）
    if len(registry) >= cap:
        logger.warning("取数线程已积压 %d/%d ⇒ **本次不发起**、按拿不到处理: %s"
                       "（源很可能持续不可用）", len(registry), cap, label)
        return None
    holder: list = []

    def _run():
        try:
            holder.append(fn())
        except Exception:
            pass

    th = threading.Thread(target=_run, daemon=True, name="fetch-%s" % label)
    registry.append(th)
    th.start()
    th.join(deadline)
    if th.is_alive():
        logger.warning("取数超时(%ss) ⇒ 按拿不到处理: %s（线程留后台，daemon；在册 %d/%d）",
                       deadline, label, len(registry), cap)
        return None
    return holder[0] if holder else None
