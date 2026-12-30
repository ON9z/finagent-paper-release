# -*- coding: utf-8 -*-
"""守护实例生命周期的两条守卫（2026-09-19，A7 余项 #74 / #72 / #76 同族）。

## 背景（实测）

· **#74**：启动路径是
  `try: _daemon_instance = TradingDaemon(); .start() except: print(...)` ——
  构造/启动一旦抛异常，实例**永久为 None**，而守护那侧写的是
  `if _daemon_instance is not None:` ⇒ **整块跳过、永不介入** ⇒ **静默永久无守护**。
  与记忆 `work-style-selfheal-needs-target`（自愈的前提是被守护对象存在）**同形**。
· **#72**：守护**无退避** ⇒ 遇到过单分钟 **190 次**重启风暴。
· **#76**：`_daemon_instance` 原来是**两处**可创建 ⇒ 可能有**第二个交易实例 = 重复下单**。

⇒ 修法：把创建收敛成**唯一一处** `_spawn_daemon()`，启动与守护共用，且带退避与留痕。

## 本文件守什么

· 已有活着的实例 ⇒ **拒绝再创建**（防双实例 ⇒ 防重复下单）
· 连续失败 ⇒ **进入退避**，不再无退避地疯狂重建
"""
from __future__ import annotations

import builtins
import types

import pytest

import src.web_server as ws


class _AliveDaemon:
    """假实例：线程报告「活着」。"""

    def __init__(self):
        self._thread = types.SimpleNamespace(is_alive=lambda: True)
        self._running = True


@pytest.fixture(autouse=True)
def _reset_spawn_state(monkeypatch):
    monkeypatch.setattr(ws, "_daemon_instance", None)
    monkeypatch.setattr(ws, "_DAEMON_SPAWN_FAILS", 0)
    monkeypatch.setattr(ws, "_DAEMON_SPAWN_COOLDOWN_UNTIL", 0.0)


def test_spawn_refuses_when_an_instance_is_alive(monkeypatch):
    """**核心**：已有活着的实例 ⇒ 不得再创建（否则 = 双实例重复下单，#76 同族）。

    ⚠ 这条在**修复前不成立** —— 那时 `_daemon_instance` 有两处可创建，没有这道闸。
    """
    monkeypatch.setattr(ws, "_daemon_instance", _AliveDaemon())
    ok, why = ws._spawn_daemon()
    assert ok is True
    assert why == "already-running", f"已有活实例却没被拦住：{why}"


def test_spawn_backs_off_after_repeated_failures(monkeypatch):
    """**#72 的退避**：连续失败 3 次 ⇒ 进入冷却，第 4 次直接返回「退避中」。

    构造必失败：把 `src.agent.trading_daemon` 的 import 打掉。
    """
    real_import = builtins.__import__

    def _boom(name, *a, **k):
        if name == "src.agent.trading_daemon":
            raise RuntimeError("boom")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", _boom)
    for i in range(3):
        ok, why = ws._spawn_daemon()
        assert ok is False, f"第 {i+1} 次本该失败"
    ok4, why4 = ws._spawn_daemon()
    assert ok4 is False
    assert "退避" in why4, f"连续 3 次失败后没有退避，而是：{why4}"


def test_spawn_failure_is_recorded_not_silent(monkeypatch):
    """⚠ **失败必须留痕**：原实现只 `print` 一行 ⇒ 守护与外部都看不见。

    现在要写进 `_health_status["daemon_spawn"]`。
    """
    real_import = builtins.__import__

    def _boom(name, *a, **k):
        if name == "src.agent.trading_daemon":
            raise RuntimeError("boom-for-trace")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", _boom)
    ws._spawn_daemon()
    assert "daemon_spawn" in ws._health_status, "失败没有留痕"
    assert "FAIL" in str(ws._health_status["daemon_spawn"])


# ── #76 的**类别**守卫：创建点必须唯一 ───────────────────────────────────────
# 原实现在 web_server.py 里**两处**可创建 TradingDaemon ⇒ 可能有第二个交易实例
# ⇒ **重复下单**。收敛成 `_spawn_daemon()` 之后，这类守卫保证它不会被重新引入。
#
# ⚠ 为什么用 AST 而不是 grep 字符串：字符串守卫是**形状**守卫，换个写法（如
#   `TradingDaemon ( )`、别名 import、工厂别名）就失效。

def test_only_one_place_constructs_trading_daemon():
    """`web_server.py` 里 `TradingDaemon()` 的构造**只允许出现在 `_spawn_daemon` 内**。"""
    import ast
    from pathlib import Path

    src = Path("src/web_server.py").read_text(encoding="utf-8")
    tree = ast.parse(src)

    hits = []          # (行号, 所在函数名)
    def _walk(node, fn):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn = node.name
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)                 and node.func.id == "TradingDaemon":
            hits.append((node.lineno, fn))
        for ch in ast.iter_child_nodes(node):
            _walk(ch, fn)
    _walk(tree, "<module>")

    assert hits, "找不到 TradingDaemon() 的构造？结构变了，请更新本守卫"
    bad = [h for h in hits if h[1] != "_spawn_daemon"]
    assert not bad, (
        f"`TradingDaemon()` 在 `_spawn_daemon` 之外还有构造点 {bad} —— "
        f"两处创建 = 可能双实例 = **重复下单**（#76）。请统一走 `_spawn_daemon()`。"
    )


def test_guard_would_catch_the_old_code():
    """**已知坏版本自证**：把「两处构造」的形态喂给同一套 AST 判据，必须报出来。"""
    import ast

    old = """
def _spawn_daemon():
    return TradingDaemon()

def main():
    d = TradingDaemon()      # <- 第二处（原实现的形态）
    d.start()
"""
    tree = ast.parse(old)
    hits = []
    def _walk(node, fn):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn = node.name
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)                 and node.func.id == "TradingDaemon":
            hits.append((node.lineno, fn))
        for ch in ast.iter_child_nodes(node):
            _walk(ch, fn)
    _walk(tree, "<module>")
    assert [h[1] for h in hits if h[1] != "_spawn_daemon"] == ["main"], "守不住已知坏版本"
