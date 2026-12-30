"""`TradingDaemon._should_force_liquidate` 跨日复位不变量（E1 的修复验收）。

存在理由（用户 2026-09-17 评审抓出的**实盘风险**）:
  原实现 `if not self._liquidated_today:` 用的是**布尔**标志, 且**永不比较日期** ——
  `web_server` 是常驻进程（实测 14:57 启动、跨午夜运行), 所以：
      第 1 天 14:50 清仓 → `_liquidated_today = True`
      跨午夜 → 标志**保持 True**
      第 2 天起 14:50 → **静默跳过**清仓
  ⇒ 猎豹每日风控锚点失效, 仓位可累积超风险限额。

  相邻的 `_overnight_gap_checked` 用对了模式（存**日期**并比较 `!= today`), E1 没有。

本文件锁死四条硬规则:
  R1 **跨日必须复位** —— 标志=昨天 ⇒ 今天要执行（这是 E1 的核心）
  R2 **同日不重复**   —— 标志=今天 ⇒ 今天第二次调用不再执行
  R3 **首次运行要执行** —— 无 `_liquidated_today` 属性 ⇒ 执行（fail-safe）
  R4 **异常值按未做处理** —— 属性为 None ⇒ 执行（fail-safe, 不是跳过）

外加窗口边界: 14:49 / 14:56 不执行, 14:50 / 14:55 执行。

TDD 状态: 本文件**先于修复**写成。在旧代码上 **FAIL**（红）—— 旧代码根本没有
`_should_force_liquidate` 这个方法（AttributeError), 且标志是布尔 ⇒ R1 必红。
修复落地后转 **PASS**（绿）。
"""
from __future__ import annotations

import datetime as _dt
from datetime import date, time

from src.agent.trading_daemon import TradingDaemon


def _bare_daemon(**attrs) -> TradingDaemon:
    """不走 __init__（避免起线程 / 连 DB), 只造一个「已构造完成」的最小对象。

    `_should_force_liquidate` 只依赖 `_liquidated_today`, 所以这里只需它能被 getattr 到。
    """
    d = TradingDaemon.__new__(TradingDaemon)
    d._status = {}
    for k, v in attrs.items():
        setattr(d, k, v)
    return d


TODAY = date(2026, 9, 18)
YESTERDAY = date(2026, 9, 17)
IN_WINDOW = time(14, 50)
IN_WINDOW_END = time(14, 55)


# ── R1 跨日必须复位（E1 核心）─────────────────────────────────────────────
def test_cross_day_reset():
    """标志停在**昨天** ⇒ 今天必须执行清仓。旧代码(布尔)在此必红。"""
    d = _bare_daemon(_liquidated_today=YESTERDAY)
    assert d._should_force_liquidate(IN_WINDOW, TODAY) is True, \
        "跨日后标志未复位 ⇒ 14:50 强制清仓被静默跳过 (E1)"


# ── R2 同日不重复 ─────────────────────────────────────────────────────────
def test_same_day_no_repeat():
    """标志=**今天** ⇒ 当日内不再执行（窗口 14:50–14:55 内 _tick 会跑多次）。"""
    d = _bare_daemon(_liquidated_today=TODAY)
    assert d._should_force_liquidate(IN_WINDOW, TODAY) is False
    assert d._should_force_liquidate(IN_WINDOW_END, TODAY) is False


# ── R3 首次运行要执行（fail-safe）──────────────────────────────────────────
def test_first_run_no_attribute():
    """无该属性（进程刚起）⇒ 执行。"""
    d = _bare_daemon()
    assert not hasattr(d, "_liquidated_today")
    assert d._should_force_liquidate(IN_WINDOW, TODAY) is True


# ── R4 异常值按「未做」处理（fail-safe, 不是跳过）──────────────────────────
def test_none_value_failsafe():
    """属性为 None（异常值）⇒ 必须**执行**，不能跳过 —— 风控宁可多做不可漏做。"""
    d = _bare_daemon(_liquidated_today=None)
    assert d._should_force_liquidate(IN_WINDOW, TODAY) is True


def test_unexpected_scalar_value_failsafe():
    """属性被写成 `True`（旧的布尔残留 / 手工置位）⇒ 与今天不等 ⇒ 执行（fail-safe）。"""
    d = _bare_daemon(_liquidated_today=True)
    assert d._should_force_liquidate(IN_WINDOW, TODAY) is True


# ── 窗口边界 ──────────────────────────────────────────────────────────────
def test_outside_window_never_fires():
    d = _bare_daemon(_liquidated_today=YESTERDAY)
    for t in (time(14, 49), time(14, 56), time(9, 30), time(15, 0)):
        assert d._should_force_liquidate(t, TODAY) is False, f"{t} 不应触发"


def test_window_boundaries_inclusive():
    d = _bare_daemon(_liquidated_today=YESTERDAY)
    assert d._should_force_liquidate(time(14, 50), TODAY) is True
    assert d._should_force_liquidate(time(14, 55), TODAY) is True


# ── 源码级不变量: 存的是**日期**而非布尔 ──────────────────────────────────
def test_source_stores_date_not_bool():
    """锁死「标志存日期」这一实现选择 —— 防止未来有人改回布尔。

    用源码正文断言（去掉 docstring）, 因为它锁的是**实现形态**而非行为。
    """
    import inspect
    import re

    src = inspect.getsource(TradingDaemon._tick)
    body = re.sub(r'""".*?"""', "", src, flags=re.S)
    assert "self._liquidated_today = today" in body, \
        "调用点必须把**日期**写回标志（自复位），而不是布尔 True"
    assert "self._liquidated_today = True" not in body, \
        "不得改回布尔写法（会导致跨午夜后永不复位 = E1）"
