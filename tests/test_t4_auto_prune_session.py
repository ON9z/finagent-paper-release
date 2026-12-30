# -*- coding: utf-8 -*-
"""账本 `T4`（B2）：`_auto_prune_positions` 里那条 `pf._session.commit()`。

## 被测的缺陷（一手读码，2026-11-03）

`trading_daemon._auto_prune_positions` 逐字 `with PaperPortfolio(use_sqlite3=True, …) as pf:`
⇒ `portfolio.PaperPortfolio.__init__` 在 sqlite 分支**提前 return**，`_session` **从未赋值**
⇒ 裸 `pf._session.commit()` 必然 `AttributeError`
⇒ 被外层 `except Exception as e: logger.debug(...)` **吞掉** ⇒ 其后的 `_redeploy_cash` **永不执行**。

## 本文件锁什么（三条，各自能红也能绿 —— 准则 5/6）

1. **已知坏样本**：sqlite 形状的 pf（`_use_sqlite3=True`，无 `_session`）
   ⇒ 旧写法 `pf._session.commit()` **必须抛 `AttributeError`**（证明这个坏样本真的是坏的）；
   ⇒ 新写法 `_commit_portfolio_session(pf)` **必须不抛且返回 False**。
2. **已知好样本**：ORM 形状的 pf（`_use_sqlite3=False`，带假 session）
   ⇒ `_commit_portfolio_session` 必须**真的调用 commit**（断言调用次数 —— 准则 9：
   「没抛异常」⛔ 不等于「它做了事」），且返回 True。
3. **接线断言**（读源码，⛔ 不靠"测试过了"）：`_auto_prune_positions` 体内
   必须有 `_commit_portfolio_session(`，且**没有**裸 `pf._session.commit()`。

⚠ 本测试**不**主张 `_redeploy_cash` 应当可达 —— T4 行内 2026-09-26 已判 `later`
  （接活它 = 开启一条真实下单路径）。本测试只锁「静默失败 ⇒ 显式跳过」。
"""
from __future__ import annotations

import inspect
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))


class _FakeSession:
    def __init__(self):
        self.calls = 0

    def commit(self):
        self.calls += 1


class _SqlitePf:
    """sqlite 形状：`portfolio.py` 的早退路径下 `_session` 不存在。"""
    _use_sqlite3 = True


class _OrmPf:
    _use_sqlite3 = False

    def __init__(self):
        self._session = _FakeSession()


def test_known_bad_sample_really_raises():
    """先证明坏样本是坏的：旧写法在这个对象上**必然** AttributeError。"""
    pf = _SqlitePf()
    with pytest.raises(AttributeError):
        pf._session.commit()


def test_sqlite_path_skips_and_returns_false():
    from src.agent.trading_daemon import _commit_portfolio_session
    pf = _SqlitePf()
    assert _commit_portfolio_session(pf) is False
    # 幂等：连调两次也不抛
    assert _commit_portfolio_session(pf) is False


def test_orm_path_commits_and_returns_true():
    from src.agent.trading_daemon import _commit_portfolio_session
    pf = _OrmPf()
    assert _commit_portfolio_session(pf) is True
    assert pf._session.calls == 1, "必须真的 commit（⛔ 「没抛」不等于「做了事」）"


def test_wiring_auto_prune_uses_helper():
    """接线断言：auto_prune 体内走 helper，且不再有裸 `pf._session.commit()`。"""
    from src.agent import trading_daemon as td
    src = inspect.getsource(td.TradingDaemon._auto_prune_positions)
    assert "_commit_portfolio_session(" in src, "⛔ 工具写好了但没接上（准则 9）"
    assert "pf._session.commit()" not in src, "⛔ 仍是裸 commit ⇒ sqlite 路径照旧抛"


def test_redeploy_still_gated_off():
    """行为不变断言的**字面**：开启开关写在同一个常量上，且默认关闭。

    ⚠ 这里锁的是「常量存在且为 False」，⛔ 不是「运行时真的没走」——
      后者要靠 `_auto_prune_positions` 的集成测试，而它要真库 ⇒ 不在本文件。
    """
    from src.agent import trading_daemon as td
    assert hasattr(td, "_REDEPLOY_ENABLED")
    assert td._REDEPLOY_ENABLED is False
