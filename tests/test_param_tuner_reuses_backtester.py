# -*- coding: utf-8 -*-
"""账本 `A95`：`param_tuner._bt_for(h)` 必须**按 `h` 复用**回测器（⛔ 不是每个因子新建）。

## 为什么守这个（⚠ 一句话）

`factor_backtester._data()` 的缓存**挂在实例上**，而 `_backtest_factor` 原来**每个因子
新建一个 `FactorBacktester`** ⇒ 冷启动时 **44 个因子 = 44 次全表载入**（⚠ 实测 **319.6 s/次**
⇒ 约 **3.9 小时**）。⇒ ⭐ 复用之后 **44 → 1**。

## 它断言什么（⚠ 机制断言，⛔ 不是「它跑了」）

⭐ **构造次数**：`_bt_for(20)` 调两次 ⇒ `FactorBacktester` 只被构造 **1** 次。
⚠ 反向（准则 05）：`_bt_for(5)` ⇒ **必须是另一个对象** ——
  否则一个「恒返回同一个」的坏实现也会通过。

⚠ 只读；⛔ 不载真面板（⚠ 那要 319 秒 + ~5GB）—— 本测试**只验复用逻辑**，⛔ 不验回测。
"""
from __future__ import annotations

import sys
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture()
def counted(monkeypatch):
    """把 `param_tuner.FactorBacktester` 换成一个**计数用的假类**（⛔ 不碰真类）。"""
    import src.agent.param_tuner as pt
    made = []

    class FakeBT:
        def __init__(self, horizon=5, **kw):
            made.append(horizon)
            self.horizon = horizon

    monkeypatch.setattr(pt, "FactorBacktester", FakeBT)
    monkeypatch.setattr(pt, "_BT_BY_H", {}, raising=True)   # ⚠ 每个用例从空开始
    return pt, made


def test_same_h_is_constructed_once(counted):
    """⭐ 核心：同一个 `h` 调 N 次 ⇒ 只构造 1 次。"""
    pt, made = counted
    a = pt._bt_for(20)
    b = pt._bt_for(20)
    c = pt._bt_for(20)
    assert a is b is c, "⛔ 同一个 h 返回了不同对象 ⇒ 复用没生效"
    assert made == [20], f"⛔ 构造了 {len(made)} 次（期望 1 次）⇒ 44 因子仍会重载 44 次"


def test_different_h_is_not_reused(counted):
    """⚠ 反向（准则 05）：不同 `h` ⇒ **必须是不同对象**。

    ⚠ 只断言「同 h 复用」的话，一个 `return _BT_BY_H.setdefault(h, X)` 写错成
    「恒返回同一个」的实现**也会通过** —— 而那会让不同 horizon 的回测串味。
    """
    pt, made = counted
    a = pt._bt_for(20)
    b = pt._bt_for(5)
    assert a is not b, "⛔ 不同 h 复用了同一实例 ⇒ 不同 horizon 会串味"
    assert sorted(made) == [5, 20], f"⛔ 构造记录 = {made}（期望 [5, 20]）"


def test_backtest_factor_goes_through_bt_for(counted):
    """⭐ **接线断言**（准则 09）：`_backtest_factor` 里的那一行**必须**走 `_bt_for`。

    ⚠ 这条防的是：`_bt_for` 写好了、但 `_backtest_factor` 里**还留着旧的
    `FactorBacktester(horizon=h)`** ⇒ ⭐ **功能齐全而零消费者**（本仓 `work-style-wired-but-never-seen`）。
    ⚠ 做法 = **读源码那一行**（⛔ 不跑真回测 —— 那要 319 秒且 ~5GB）。
    """
    src = (ROOT / "src" / "agent" / "param_tuner.py").read_text(encoding="utf-8")
    i = src.index("def _backtest_factor")
    j = src.index("def ", i + 10)
    body = src[i:j]
    assert "_bt_for(h)" in body, "⛔ `_backtest_factor` 里没有 `_bt_for(h)` ⇒ 复用没接线"
    assert "bt = FactorBacktester(horizon=h)" not in body, (
        "⛔ 旧的「每因子新建」那一行还在 ⇒ 复用被旁路掉了")
