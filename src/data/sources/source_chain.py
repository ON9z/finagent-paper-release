"""数据源 fallback 链 + 状态追踪（借鉴 Vibe-Trading 的多 loader 回退设计）。

将散落的 try-except 兜底统一为显式源链：按优先级顺序尝试，返回第一个
非空结果，并记录每个源的成功/失败，便于观测数据源健康度。
"""

from __future__ import annotations

import os
import threading
from datetime import datetime

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

_stats_lock = threading.Lock()
_source_stats: dict[str, dict] = {}


def record(source: str, ok: bool) -> None:
    """记录某数据源一次成功/失败。"""
    with _stats_lock:
        s = _source_stats.setdefault(source, {"success": 0, "fail": 0})
        key = "success" if ok else "fail"
        s[key] += 1
        s["last_ok" if ok else "last_fail"] = datetime.now().isoformat(timespec="seconds")


def get_stats() -> dict:
    """返回所有数据源的成功/失败统计。"""
    with _stats_lock:
        return {k: dict(v) for k, v in _source_stats.items()}


# ⭐ 单源外层超时（秒）。**为什么必须有**：源链里存在**网络层 timeout 拦不住**的挂死 —
#   ① 后端无超时的裸 socket：`baostock_client` 自述其 `socket.setdefaulttimeout(30)`
#      会被内部 `send_msg` 吞掉（该文件 `:176` 自述）⇒ 超时形同虚设（**代码事实**）；
#   ② 客户端侧 `_rate_limit()` 在异常态下的长时间阻塞。
#   只有**外层**线程超时能同时覆盖这两种。30s > sina 的 15s、> ETF 路径内层守卫的 25s
#   ⇒ 正常调用永不触发，只切病态挂死。环境变量 `SOURCE_CHAIN_TIMEOUT` 可覆盖；0=禁用。
#
#   ⚠⚠ 归属订正（2026-10-14，datapipe-trace 一手复核推翻本注释初版）——
#   初版写「10-13 盘后 `sched-post_market` 实测挂在 baostock（TCP ESTABLISHED :10030）」，
#   **该归属不成立**：那条 `:10030` socket 的持有者是**另一个进程**（PID 4664 = 当天
#   12:37 起的回补脚本），⛔ 与 10-13 那个进程（PID 19912）无关；且 10-13 被杀瞬间的
#   dump（`logs/watchdog_stacks.log` 第 85 块）**栈里没有 baostock 帧**、速率 1.58s/票
#   也 ≠ baostock 的 30s 超时。
#   ⇒ ⭐ **本守卫仍然成立**（① 是可信的**代码事实**：任何源都该有外层超时），
#      但「10-13 死于 baostock」这句话【已被推翻，⛔ 不得再引】。
_SOURCE_TIMEOUT_ENV = "SOURCE_CHAIN_TIMEOUT"
_SOURCE_TIMEOUT_DEFAULT = 30.0


def _source_timeout() -> float:
    try:
        return float(os.environ.get(_SOURCE_TIMEOUT_ENV, _SOURCE_TIMEOUT_DEFAULT))
    except (TypeError, ValueError):
        return _SOURCE_TIMEOUT_DEFAULT


def _call_with_timeout(fn, args, kwargs, timeout: float):
    """在 daemon 线程里跑 `fn(*args, **kwargs)`；超时抛 `TimeoutError`。

    ⚠ 被放弃的源**仍跑在 daemon 线程里**（进程退出即回收，Python 无法强杀线程）
      ⇒ 长跑会累积少量僵尸线程 —— 与 ETF 路径既有守卫（`sina_client` 的
      `_t.join(timeout=25)`）**同一权衡**，换取「整条链不再被单个源无限期卡住」。
    ⛔ 只加超时，不改任何源的返回值语义：正常完成时行为与修前逐字节相同。
    """
    if timeout is None or timeout <= 0:
        return fn(*args, **kwargs)
    box: dict = {}

    def _target():
        try:
            box["r"] = fn(*args, **kwargs)
        except BaseException as e:  # noqa: BLE001 —— 原样带回主线程重抛
            box["e"] = e

    t = threading.Thread(target=_target, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise TimeoutError(f"source hang > {timeout}s")
    if "e" in box:
        raise box["e"]
    return box.get("r")


def first_success(sources, *args, **kwargs):
    """按序尝试源链，返回第一个非空结果。

    Args:
        sources: list[(source_name, callable)]，callable 接收 *args/**kwargs，
                 返回结果或 None（或空 DataFrame）。

    Returns:
        第一个非空结果，全部失败返回 None。

    ★ #98: 胜出的源名会写进 `result.attrs["source"]`。
      修前**调用方无法分辨是哪一源答的**，而链里混着**不复权**(sina/baostock/zzshare)
      与**前复权**(tencent/akshare) ⇒ 拿到 DataFrame 也不知道是什么口径。
      `attrs` 是 pandas 的官方随行元数据通道，不占列、不影响既有消费者。

    ⭐ 2026-10-14：每个源调用外面套**外层超时**（`_call_with_timeout`），防挂死。
      依据 = `_call_with_timeout` 的 docstring（① = `baostock_client` 自身的
      `setdefaulttimeout` 被 `send_msg` 吞掉这一**代码事实**）。
      ⚠ 「10-13 死于 baostock」的归属**已被推翻**（见该 docstring 的订正段），⛔ 别引它。
    """
    _timeout = _source_timeout()
    for name, fn in sources:
        try:
            result = _call_with_timeout(fn, args, kwargs, _timeout)
            if result is not None and not (hasattr(result, "empty") and result.empty):
                record(name, True)
                _tag_source(result, name)
                return result
            record(name, False)
        except TimeoutError as e:
            record(name, False)
            logger.warning("数据源 [%s] 超时(>%ss) —— 落到下一源: %s", name, _timeout, e)
        except Exception as e:
            record(name, False)
            logger.warning("数据源 [%s] 失败: %s", name, e)
    return None


def _tag_source(result, name: str) -> None:
    """把胜出源名写进 `result.attrs`。**尽力而为**：某些对象(如实数/列表)没有 attrs。

    静默失败在这里是**对的** —— 打标记不该让取数失败。但取值方必须能判「没标记」
    (用 `.attrs.get("source")` 拿 None)，不许把「没标记」当「主源」。

    ⚠⚠ 2026-09-27 **补一行现状**（账本 `W50` ③；⛔ 本笔**不改任何行为**）——
    ⭐ **这个标记【目前无落点】：全仓 8 个 `stock_daily` 写者，一个都不读 `attrs`。**
    -------------------------------------------------------------------------
    **实测依据**（`W50` 的格内一手枚举，⛔ 非推断）：
      · 写者全名单：`backfill_all.py:45` · `backfill_aug10.py:33` · `backfill_batch.py:41` ·
        `backfill_etf.py:50` · `backfill_stock_daily_2016.py:140` · `fetch_full_kline.py:42` ·
        `src/cli/app.py:144` · **`src/data/market/stocks.py:224`（本条点名的那条）**；
      · ⭐ 读 `attrs` 的：`grep` 全仓只命中 **本文件 `:71`（写者）** 与
        `sina_client.py:1546/:1574`（它自己的守卫）⇒ **⛔ 8 个写者一个都不读**；
      · ⚠ 而**落点也没有**：`PRAGMA table_info(stock_daily)` **无** `source` / `adjust` / `src` / `caliber`
        ⇒ ⭐ 标记既不进库、也没人读。
    ⇒ ⭐ **所以上面那句「取值方必须能判『没标记』」今天【无对象】**（⚠ 没有取值方）。
      ⚠ **本行【只增声明、⛔ 不改行为】**：⛔ 没加列、⛔ 没改写者、⛔ 没加计数器 ——
      ⭐ 依据账本 `W50` 本轮按 DeepSeek (甲)③ 的加严裁决：「⭐ **C（加一个没人看的计数器）
        若不可收口，也等于换个方式沉默**」⇒ ⭐ **故只写明现状，把「要不要给它一个落点」留给裁决**。
    """
    try:
        result.attrs["source"] = name
    except Exception:
        pass
