# -*- coding: utf-8 -*-
"""研究翼 **fail-closed** 作业守卫：跨进程研究锁 + 可用内存地板。

## 为什么是 fail-closed

研究作业（面板扫描 / 因子搜索）在 8–16 GB 机器上与数据服务、回测进程共享内存。
本仓已有两类实伤：

1. **锁机制失效却放行** ⇒ 两个研究作业同时把 4-bit 模型/大面板装进显存/内存，互相挤掉；
2. **可用内存不足仍开跑** ⇒ 作业跑到一半被 OOM 杀，日志块缓冲还会伪装成「卡住」。

⇒ 本模块的拒绝都用**非 0 退出码**表达：

| rc | 异常 | 含义 |
|---|---|---|
| 78 | `ResearchGuardDenied` | 拿不到研究锁（另一研究作业在跑 / 锁机制不可用 ⇒ `on_unavailable="deny"`） |
| 79 | `ResearchGuardDenied` | 可用内存低于地板（或 psutil 不可用 ⇒ ⛔ 也拒绝，不许静默放行） |
| 80 | `ResearchEnvError` | 解释器/依赖不满足（Python ≠3.11 / 缺 pandas / 缺 psutil） |

⭐ **R6 / nightly 调用方的异常契约**：必须
``except (ResearchGuardDenied, ResearchEnvError) as e:`` 并把本次执行 **defer**（记录
``e.rc``），⛔ 不许只捕获其中一个 —— 78/79 是「现在不能跑」，80 是「这台解释器不该跑」，
两者都要 deferred 而不是 crash-loop。

## 用法

    with research_guard("panel-sweep") as info:
        cmd = guarded_child_cmd(sys.executable, "src.research.scan", "--x")
        ...

`guarded_child_cmd` 的形状与 `src/web_server.py` 已在用的 mem_guard 包装一致：

    [py, -X utf8, -m src.utils.mem_guard, --max-rss-mb, N, --, py, -X utf8, -m module, *args]

## ⚠ 入口先断言环境（2026-12-06 实测订正）

`mem_guard.py` 在 psutil 缺失时只 warning 就放行，而默认 `python`（3.14）**没有 psutil**
⇒ 若研究入口不先断言环境，整条 guard 会**静默失效**。因此 `research_guard` 进入时
先调 :func:`assert_research_env`（Python 必须 3.11；pandas/psutil 必须可 import），
失败抛 :class:`ResearchEnvError`（⛔ 它与 :class:`ResearchGuardDenied` 是**不同**失败原因）。

⚠ `free_floor_mb` 默认 **4096**（2026-12-06 实测：本机总 16,065 MB，available 1,079 MB，
31 个 python 进程 RSS 合计 4,039 MB；cap=3000 的子进程再起会换页 ⇒ 地板必须
≥ cap(3000) + headroom(1024)）。
"""
from __future__ import annotations

import contextlib
import sys
from typing import Iterator

from src.utils.resource_lock import LOCK_DIR, resource_lock, window_lock_path

__all__ = [
    "ResearchEnvError",
    "ResearchGuardDenied",
    "assert_research_env",
    "research_guard",
    "guarded_child_cmd",
]

_MB = 1024 * 1024

RC_LOCK_DENIED = 78
RC_LOW_MEMORY = 79
RC_ENV_ERROR = 80


class ResearchEnvError(RuntimeError):
    """研究环境不满足（Python 版本 / pandas / psutil）。``rc = 80``。

    ⛔ **不是** :class:`ResearchGuardDenied`：后者是「环境没问题，但当前不能跑」，
    本异常是「这台解释器根本不该跑研究作业」。调用方仍须把它与 78/79 一起
    `except (ResearchGuardDenied, ResearchEnvError)` 并 defer（见模块 docstring）。
    """

    rc = RC_ENV_ERROR


class ResearchGuardDenied(RuntimeError):
    """研究守卫拒绝运行。``rc`` = 78（锁）/ 79（内存）。"""

    rc: int

    def __init__(self, rc: int, message: str = ""):
        super().__init__(message or f"research guard denied (rc={rc})")
        self.rc = int(rc)


def assert_research_env() -> dict:
    """断言研究环境；不满足 ⇒ :class:`ResearchEnvError`（⛔ fail-closed，不放行）。

    · Python 必须 **3.11**（默认 `python` 是 3.14，连 pandas 都没有）；
    · pandas / psutil 必须可 import（psutil 缺失时 `mem_guard` 只 warning 就放行 ⇒
      这里必须炸，否则整条 guard 静默失效）。
    · 返回 ``{"python": sys.version, "pandas": ..., "psutil": ...}``。
    """
    if sys.version_info[:2] != (3, 11):
        raise ResearchEnvError(
            f"研究作业要求 Python 3.11，当前 {sys.version.split()[0]}"
            f"（{sys.executable}）⇒ 拒绝运行（⛔ 默认 python 3.14 没有 psutil）")
    try:
        import pandas as pd
    except ImportError as e:  # pragma: no cover - 本机 3.11 有 pandas；缺了必须炸
        raise ResearchEnvError(f"研究环境缺少 pandas：{e}") from e
    try:
        import psutil
    except ImportError as e:
        raise ResearchEnvError(
            "研究环境缺少 psutil ⇒ mem_guard 只 warning 就放行，"
            "本守卫 fail-closed（⛔ 不静默放行）") from e
    return {"python": sys.version, "pandas": pd.__version__, "psutil": psutil.__version__}


def _free_mb():
    """可用内存（MB）；psutil 不可用 ⇒ ``None``（调用方必须拒绝）。"""
    try:
        import psutil
    except Exception:
        return None
    try:
        return float(psutil.virtual_memory().available) / _MB
    except Exception:
        return None


@contextlib.contextmanager
def research_guard(job: str, *, cap_mb: int = 3000, free_floor_mb: int = 4096,
                   wait_s: int = 1800, lock_dir: str | None = None) -> Iterator[dict]:
    """断言环境 → 取研究锁 → 检查可用内存 → yield 作业元信息。

    · **入口先** :func:`assert_research_env`（Python 3.11 / pandas / psutil）；
      失败抛 :class:`ResearchEnvError` —— ⛔ 不是 :class:`ResearchGuardDenied`；
    · 锁路径 = ``window_lock_path(lock_dir or LOCK_DIR, "research", job)``；
    · 必须 ``on_unavailable="deny"``（锁机制坏了也不放行），``timeout_s=wait_s``；
    · ``wait_s=0`` ⇒ 只试一次（测试用）；
    · 内存检查在**取锁之后、干活之前**；低于地板 ⇒ 释放锁并抛 rc=79。
    · ``free_floor_mb`` 默认 4096 = ``cap_mb(3000) + headroom(1024)``（实测 2026-12-06）。
    """
    assert_research_env()
    path = window_lock_path(lock_dir or LOCK_DIR, "research", job)
    with resource_lock(path, timeout_s=wait_s, on_unavailable="deny") as got:
        if not got:
            raise ResearchGuardDenied(
                RC_LOCK_DENIED,
                f"研究锁拿不到：{path}（另一研究作业在跑，或锁机制不可用）⇒ 拒绝运行")
        free_mb = _free_mb()
        if free_mb is None:
            raise ResearchGuardDenied(
                RC_LOW_MEMORY,
                "psutil 不可用 ⇒ 无法核对可用内存；研究守卫 fail-closed，拒绝运行")
        if free_mb < float(free_floor_mb):
            # 抛异常时 with resource_lock 会 _unlock + close ⇒ 锁被释放
            raise ResearchGuardDenied(
                RC_LOW_MEMORY,
                f"可用内存 {free_mb:.0f} MB < 地板 {free_floor_mb} MB ⇒ 拒绝运行")
        yield {"lock_path": path, "free_mb": free_mb, "cap_mb": cap_mb}


def guarded_child_cmd(py: str, module: str, *args, cap_mb: int = 3000) -> list[str]:
    """把子进程包进 ``src.utils.mem_guard``（形状与 web_server 已在用的一致）。"""
    return [py, "-X", "utf8", "-m", "src.utils.mem_guard", "--max-rss-mb", str(cap_mb),
            "--", py, "-X", "utf8", "-m", module, *args]
