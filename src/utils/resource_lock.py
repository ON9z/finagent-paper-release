# -*- coding: utf-8 -*-
"""**准入闸门**的跨进程资源锁 —— 单一实现（2026-09-27 建，账本 `O2`）。

## 为什么需要它（⚠ 手写 PID 文件那条路有两个已实测的失效方向）

本仓曾有 **5 份**各写一份的 `_acquire_lock`：`os.path.exists` → 读 PID → 判活 → 删陈旧 →
`open(..., "x")`。⛔ 它挡不住这两件事：

**① TOCTOU —— `open(x)` 只保证「创建」那一刻唯一，挡不住「先删后建」。**
只要 B 的「删陈旧」落在 A 的 `open(x)` 成功**之后**，B 删掉的就是 **A 刚拿到的那把锁**，
然后 B 自己也独占创建成功 ⇒ **双方都持有**。
⭐ 实测（2026-09-27，钩 `os.remove` 第 2 次调用先延时 ⇒ 窗口**确定性**撑开）：
**30 轮 / 30 轮 双方同时拿到锁**。
⚠ 用多线程碰运气去复现是**错的仪器**（GIL 下往往本来就一个赢 ⇒ 空满足）——本仓已两次记过这条。

**② PID 复用 —— 锁**永不释放**。** Windows 会复用 PID ⇒ 一个复用了旧 PID 的无关进程会让
锁永远判「已在跑」⇒ **采集被静默跳过**（`O2` 正文的症状）。

## ⭐ 一个修法同时关掉两个方向：内核锁 + 持有 fd

· **内核级原子** ⇒ 无 TOCTOU ✓
· **进程死亡时由 OS 自动释放** ⇒ 无陈旧锁 ⇒ **PID 复用与锁无关** ✓
· ⛔ **不 unlink**：见 `_release` 的注释（unlink 会造出「两个 inode 都算持有」）。

⭐ 本仓**早已**用过它两次（`src/web_server.py` 单实例守卫 · `src/utils/atomic_state.py` 的
`state_lock`）。⚠ 本模块是**准入闸门**语义的那一份，⛔ 与 `state_lock` 的**尽力而为**语义相反：

| | 拿不到锁时 | 理由 |
|---|---|---|
| `atomic_state.state_lock` | **照常干活**（只防交错写） | 「写不进去 = 状态丢失 ⇒ 重跑今天的事件，比交替覆盖更坏」 |
| **本模块** | ⛔ **拒绝运行** | 「本采集按**数据窗口**幂等覆盖；任一持锁实例成功即等价完成同一窗口 ⇒ 拒绝不会丢源，双写会破坏库」 |

## ⭐⭐ 锁名按「**数据窗口**」命名，⛔ 不按脚本名

    resource_lock(window_lock_path(LOCK_DIR, "concept_board", "2026-09-27"))

⇒ **今天的定时与今天的补跑互斥**，而**补跑旧日期不跟今天互斥** ⇒
⭐ **准入闸门不会把「不同窗口」误拒**（这正好挡掉「误拒 ⇒ 该采的数据没采到、而源会到期 ⇒ 永久丢失」）。

## 迁移方向（⚠ 本模块是**第 3 处**，⛔ 别再加第 4 处）

1. 把 5 份手写 `_acquire_lock` 逐个换成 `import` 本模块（⚠ DeepSeek 第 4 问的**影子期**：
   先只记 `would-block` 不阻断，观察 ≥2 个自然周期再切）；
2. `src/web_server.py` 的单实例守卫与 `atomic_state.state_lock` 也可收敛到这里
   （⚠ 后者语义不同，需显式选 `on_blocked="proceed"` 之类，⛔ 别默默改语义）；
3. ⭐ `tests/test_no_new_handrolled_pid_locks.py` 是**计数闸** ⇒ 这个数只许**降**。
"""
from __future__ import annotations

import contextlib
import os
import time
from typing import Iterator, Optional

__all__ = ["resource_lock", "window_lock_path", "LOCK_DIR"]

# ⚠ 默认锁目录：与数据同盘、但**不在** `database/` 里（⛔ 别把锁文件混进库目录）
LOCK_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "logs", "locks")


def window_lock_path(lock_dir: str, source: str, window: str) -> str:
    """⭐ 锁名 = 「**数据窗口**」而不是脚本名（见模块 docstring）。"""
    safe = "".join(ch if (ch.isalnum() or ch in "-._") else "_"
                   for ch in "%s__%s" % (source, window))
    return os.path.join(str(lock_dir), safe + ".lock")


def _try_lock(fd: int) -> bool:
    """非阻塞取锁。Windows 走 `msvcrt.locking`，POSIX 走 `flock`。

    ⚠ 返回 `None` = **机制不可用**（⛔ 与 False「被别人持有」区分开 ——
    本仓教训：静默失败与正常不可区分，是最坏的一种）。
    """
    try:
        import msvcrt
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False
    except ImportError:
        pass
    try:
        import fcntl
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False
    except ImportError:
        return None


def _unlock(fd: int) -> None:
    try:
        import msvcrt
        try:
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            return
        except OSError:
            pass
    except ImportError:
        pass
    try:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)
    except Exception:
        pass


@contextlib.contextmanager
def resource_lock(path: str, *, timeout_s: float = 0.0,
                  on_unavailable: str = "proceed",
                  log=None) -> Iterator[bool]:
    """**准入闸门**：`yield` 是否拿到锁。⛔ 调用方拿到 False **必须拒绝运行**。

    · `timeout_s=0`（默认）⇒ **只试一次**（准入语义：有人在写同一窗口就该让路）
    · `on_unavailable="proceed"`（默认，**现有行为逐字不变**）⇒ 机制不可用
      （无 `msvcrt`/`fcntl`）或打不开锁文件时 **yield True 放行** 并**留一条 warning** ——
      ⛔ 「锁的实现坏了」不该变成「采集不跑」；⚠ 但也⛔ **不许静默**。
    · `on_unavailable="deny"`（研究翼 fail-closed）⇒ 同样两种「不可用」都 **yield False**。
      ⚠ 「锁拿不到」与「锁机制坏了」在 deny 模式下**同样拒绝**：研究作业宁可等/退出，
      也不在一把可能不生效的锁下跑（与 `atomic_state.state_lock` 的尽力而为语义相反）。
    · 其他取值 ⇒ `ValueError`（⛔ 不猜、不默认放行）。
    """
    if on_unavailable not in ("proceed", "deny"):
        raise ValueError(
            f"resource_lock: on_unavailable={on_unavailable!r} 非法，须为 'proceed' 或 'deny'")
    deny = on_unavailable == "deny"

    path = str(path)
    d = os.path.dirname(path)
    if d:
        try:
            os.makedirs(d, exist_ok=True)
        except OSError:
            pass

    fd: Optional[int] = None
    got = False
    deadline = time.monotonic() + max(0.0, float(timeout_s))
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_RDWR)
        except OSError as e:
            if log:
                log.warning("resource_lock: 打不开锁文件 %s: %s ⇒ %s", path, e,
                            "拒绝(deny)" if deny else "放行")
            if deny:
                yield False
                return
            yield True
            return
        st = _try_lock(fd)
        if st is True:
            got = True
            break
        if st is None:                      # ⚠ 机制不可用
            if log:
                log.warning("resource_lock: 无 msvcrt/fcntl ⇒ 本锁不生效，%s（⛔ 不静默）",
                            "拒绝(deny)" if deny else "放行")
            try:
                os.close(fd)
            except OSError:
                pass
            if deny:
                yield False
                return
            yield True
            return
        try:
            os.close(fd)
        except OSError:
            pass
        fd = None
        if time.monotonic() >= deadline:
            break
        time.sleep(0.05)

    if got:
        # ⚠ PID 只作**诊断**，⛔ 不作仲裁（仲裁已由内核完成）
        try:
            os.ftruncate(fd, 0)
            os.write(fd, str(os.getpid()).encode("ascii"))
        except OSError:
            pass
    try:
        yield got
    finally:
        if fd is not None:
            if got:
                _unlock(fd)
            try:
                os.close(fd)
            except OSError:
                pass
        # ⛔⛔ 绝不 unlink：见模块 docstring。⭐ 若在持锁期间 unlink，后来的进程会在
        #    **同一个路径**上建出**另一个 inode** ⇒ 「旧 inode 的持有者」与「新 inode 的
        #    持有者」**都算持有** ⇒ 又变回双持，而且这次连内核都拦不住。
