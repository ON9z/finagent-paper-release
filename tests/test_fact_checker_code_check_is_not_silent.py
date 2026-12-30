# -*- coding: utf-8 -*-
"""⭐ `A52` Step 1 的不变量：**「代码核查没做成」不得与「核查通过」同形**。

## ⚠ 为什么（⚠ 2026-09-29）
⭐ 外部复核逐字：「**无警告 ≠ 已检查通过；无警告 可能 = check skipped**」⇒
  ⚠ 而 `_check_stock_codes` 原先 `except Exception: logger.debug(...)` ⇒ `return warnings`（**空**）
  ⇒ ⭐ **异常 ⇒ 返回值与「全通过」逐字相同** ⇒ ⚠ **编造的代码会被放行** ✓
⇒ ⭐ 本测试把那条修法锁住（⚠ 双向，本仓准则 5）✓

⚠ 判据（⚠ 两条，互相独立）：
  · ⭐ **异常路径**：DB 取不到 ⇒ `warnings` **必须非空**，且含「未能执行」
  · ⭐ **正常路径**：真代码 `600519` ⇒ **不得**出现那条「未能执行」警告（⚠ 防过度）
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

fc_mod = pytest.importorskip("src.agent.fact_checker",
                             reason="fact_checker 不在 ⇒ ⚠ 跳过（⛔ 不等于通过）")
FactChecker = fc_mod.FactChecker
SENTINEL = "未能执行"


def test_failure_is_loud(monkeypatch) -> None:
    """⭐ 异常路径：取 DB 失败 ⇒ `warnings` 必须非空（⛔ 不许静默）。"""
    def _boom(*_a, **_k):
        raise RuntimeError("simulated db outage")

    # ⚠ 把取 session 的那条路打断（⚠ 按符号，⛔ 不按行号）
    import src.data.storage.database as db
    monkeypatch.setattr(db, "get_session", _boom, raising=True)

    _v, warnings = FactChecker().check("推荐买入 688999 这只股票。")
    assert warnings, (
        "⛔ 核查器【没做成】却返回了空警告 ⇒ ⭐ 「无警告」与「没检查」同形 "
        "（⚠ 外部复核点名的那条）")
    assert any(SENTINEL in w for w in warnings), (
        "⛔ 有警告，但没有那条【说明它没做成】的 ⇒ ⚠ 读者仍会把空警告读成「通过」：%r" % warnings)


def test_success_has_no_failure_warning() -> None:
    """⭐ 正常路径：真代码 ⇒ **不得**出现那条「未能执行」（⚠ 防过度红）。"""
    _v, warnings = FactChecker().check("推荐买入 600519 这只股票。")
    assert not any(SENTINEL in w for w in warnings), (
        "⛔ 正常路径也报了「未能执行」⇒ ⚠ 那条警告就废了（⚠ 误拦有痛感，但会让人学会忽略它）")
