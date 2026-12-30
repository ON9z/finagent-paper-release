# -*- coding: utf-8 -*-
"""守卫：`trading_daemon` 里那两个**被抄成字面量**的风险阈值，必须与 `RiskManager` 的默认值一致。

## 为什么有它（账本 `W55`，2026-09-25）

`W55` 逐字：「⚠ RiskManager 的阈值在生产路径里被【**抄成字面量**】，两份**无机制保证一致**」，
并给出**两条**最小改法：「字面量改为从 RiskManager 的唯一事实源**派生**，**或加一条断言两边相等**」。

⭐ 本文件走的是**第二条** —— ⛔ **不碰交易路径**（`trading_daemon.py` 一行不改），只加一道会红的断言。

## 现状（2026-09-25 实测，两侧定义我都读过）
- `src/agent/trading_daemon.py:215-216`：`MAX_DRAWDOWN_HALT = 0.15` · `MAX_SECTOR_PCT = 0.40`
- `src/agent/risk_manager.py:39-40`：`risk_cfg.get("max_sector_pct", 0.40)` · `risk_cfg.get("max_drawdown_halt", 0.15)`
⇒ **当前相等** ✅（⚠ 账本那条自己标了「未核：我只读了注释，没读两边定义」—— 本文件把两边定义都读了）

## 守「类别」不守「形状」
本文件**不写死** 0.15/0.40 —— 它从 `RiskManager` **现取**默认值再与字面量比。
⇒ ⚠ **值改了不会误报**（两侧一起改仍绿）；**只有两侧【不一致】才红** ✅
⛔ 若把期望值写成字面量，那这条测试就成了「把同一个字抄两遍」，**恒真**。

## 自证
`test_guard_is_not_vacuous` 用 `monkeypatch` **只改内存里的模块属性**（⛔ 不碰任何文件），
证明两侧不一致时本条**真的会红**。
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _rm_defaults() -> tuple[float, float]:
    """从 `RiskManager` **现取**默认阈值（`config=None` ⇒ 走 `.get(name, default)`）。"""
    from src.agent.risk_manager import RiskManager
    rm = RiskManager(config=None)
    return rm.max_drawdown_halt, rm.max_sector_pct


def test_daemon_literals_match_risk_manager_defaults():
    """⛔ 主判据：生产字面量必须等于 RiskManager 的默认值。"""
    from src.agent import trading_daemon as TD
    dd, sec = _rm_defaults()
    assert TD.MAX_DRAWDOWN_HALT == dd, (
        "`trading_daemon.MAX_DRAWDOWN_HALT = %r` 与 `RiskManager.max_drawdown_halt` 默认值 %r **不一致** "
        "⇒ 两份阈值已漂移（本仓 W55）。修法：把字面量改为从 RiskManager 派生，或同步两边。"
        % (TD.MAX_DRAWDOWN_HALT, dd))
    assert TD.MAX_SECTOR_PCT == sec, (
        "`trading_daemon.MAX_SECTOR_PCT = %r` 与 `RiskManager.max_sector_pct` 默认值 %r **不一致** "
        "⇒ 同上（本仓 W55）。" % (TD.MAX_SECTOR_PCT, sec))


def test_guard_is_not_vacuous(monkeypatch):
    """⚠ 自证：把字面量在**内存里**改掉 ⇒ 主判据必须变红。⛔ 不碰任何文件。"""
    from src.agent import trading_daemon as TD
    monkeypatch.setattr(TD, "MAX_DRAWDOWN_HALT", 0.999)
    with pytest.raises(AssertionError):
        test_daemon_literals_match_risk_manager_defaults()
    monkeypatch.setattr(TD, "MAX_DRAWDOWN_HALT", 0.15)
    monkeypatch.setattr(TD, "MAX_SECTOR_PCT", 0.999)
    with pytest.raises(AssertionError):
        test_daemon_literals_match_risk_manager_defaults()
