# -*- coding: utf-8 -*-
"""单实例闸门必须是**真锁**、不是**探测**（2026-09-19，#76 的 TOCTOU）。

## 缺陷

`run_server()` 原来只有 `if _port_already_serving(PORT): return` ——
那是**检查**（`connect()` 能连上就以为有人），与「本进程继续启动」之间有**时间窗**：
两个进程可以**都**通过探测 ⇒ 都起 `TradingDaemon` ⇒ **对同一账户重复下单**。

⇒ 修法：第一道改为内核级文件锁 `msvcrt.locking(LK_NBLCK)`（原子、进程死自动释放），
端口探测降为第二道兜底。

## 本文件守什么

**「另一个进程持锁时，本进程必须拿不到」** —— 这条**探测式实现做不到**
（探测看不见「另一个进程正在启动但还没监听端口」的那一段），
所以它是区分「真锁」与「探测」的**判据**。

## ⚠ 2026-09-19 订正：测试必须与**生产锁路径**解耦

原来 `_HOLDER` 里写死仓库根的 `.web_server.lock`。后果：
**生产 `web_server` 一在跑，它就持着那把锁** ⇒ 子进程 `msvcrt.locking(LK_NBLCK)`
抛 `PermissionError` ⇒ 这两条测试**必红**。

但那是**假警报**：红的原因**不是锁坏了，是服务正开着**。实测触发 2026-09-19 23:0x：
`PID 12768` 监听 8888、锁文件 mtime 21:43 ⇒ 全量套件 `2 failed, 613 passed`。

**⇒ 一个「生产一跑就报红」的守卫会被当成噪声忽略，比没有守卫更糟。**
两种修法里选了后者：
- ✗ 前置不成立就 `skip` —— 但服务基本一直开着 ⇒ **守卫实际永不执行**（= 死守卫）
- ✓ **把锁路径提成 `web_server._LOCK_PATH` 模块常量，测试 monkeypatch 到 tmp** ⇒
  **守卫任何时刻都能跑**，且与生产零耦合 ✓

（`_LOCK_PATH` 的提取见 `src/web_server.py` 该常量处的说明。)
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

import src.web_server as ws

PY = sys.executable

# ⚠ 路径由 fixture 注入（tmp），**不写死仓库根** —— 见模块 docstring 的订正说明。
_HOLDER_TMPL = (
    "import msvcrt, os, time\n"
    "fd = os.open(r'{lock}', os.O_CREAT | os.O_RDWR)\n"
    "msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)\n"
    "print('held', flush=True)\n"
    "time.sleep(30)\n"
)


def _release_our_lock(monkeypatch) -> None:
    """本进程若持有锁 ⇒ 释放（否则会毒害同机的后续启动）。"""
    fd = ws._instance_lock_fd
    if fd is not None:
        try:
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except Exception:
            pass
        try:
            os.close(fd)
        except Exception:
            pass
        monkeypatch.setattr(ws, "_instance_lock_fd", None)


@pytest.fixture(autouse=True)
def isolated_lock_path(monkeypatch, tmp_path):
    """把生产锁路径换成 tmp 下的一次性文件 ⇒ 本文件**任何时刻**都能跑。

    生产路径 `.web_server.lock` 由运行中的 `web_server` 持有 —— 若测试用它，
    「服务开着」会被误读成「锁坏了」。
    """
    p = tmp_path / ".web_server.lock"
    monkeypatch.setattr(ws, "_LOCK_PATH", p)
    yield p
    _release_our_lock(monkeypatch)


def _spawn_holder(lock) -> subprocess.Popen:
    return subprocess.Popen([PY, "-X", "utf8", "-c", _HOLDER_TMPL.format(lock=lock)],
                            stdout=subprocess.PIPE, text=True, encoding="utf-8")


def test_lock_is_exclusive_against_another_process(isolated_lock_path):
    """**核心判据**：另一进程持锁时，本进程 `_acquire_instance_lock()` 必须返回 False。"""
    p = _spawn_holder(isolated_lock_path)
    try:
        line = p.stdout.readline().strip()          # 等它真的持上锁
        assert line == "held", f"子进程没能持锁：{line!r}"
        got = ws._acquire_instance_lock()
        assert got is False, (
            "另一个进程持锁时本进程竟然拿到了 —— 这把锁不是真锁（或没生效）"
        )
    finally:
        p.kill()
        p.wait(timeout=10)


def test_lock_is_released_when_holder_dies(isolated_lock_path):
    """**无陈旧锁**：持有者进程死掉后，锁必须自动释放（这是选它而非 PID 文件的理由）。"""
    p = _spawn_holder(isolated_lock_path)
    assert p.stdout.readline().strip() == "held"
    p.kill()
    p.wait(timeout=10)
    time.sleep(0.5)                                  # 让 OS 收尾
    assert ws._acquire_instance_lock() is True, (
        "持有者已死却仍拿不到锁 ⇒ 留下了陈旧锁（会**拒绝启动**，比原缺陷更糟）"
    )


def test_production_lock_path_is_not_touched(isolated_lock_path):
    """**回归守卫（本次订正的直接判据）**：测试用的锁**必须不是**生产那把。

    否则「生产在跑」又会把测试毒红。这条锁的是**订正本身**，不是锁的行为。
    """
    prod = ws.Path(ws.__file__).parent.parent / ".web_server.lock"
    assert isolated_lock_path != prod, \
        f"测试锁路径 == 生产锁路径({prod}) ⇒ 服务一开测试就红（本次订正回归）"


def test_lock_failure_in_mechanism_fails_open(monkeypatch):
    """⚠ **失败方向**：锁机制本身不可用（如无 msvcrt）⇒ **放行**，
    由端口探测兜底 —— 绝不能让「锁的实现有问题」变成「服务起不来」。"""
    import builtins
    real = builtins.__import__

    def _boom(name, *a, **k):
        if name == "msvcrt":
            raise ImportError("no msvcrt on this platform")
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", _boom)
    assert ws._acquire_instance_lock() is True, "锁机制不可用时不该拒绝启动"
