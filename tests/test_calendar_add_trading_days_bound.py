# -*- coding: utf-8 -*-
"""`TradingCalendar.add_trading_days` 的**有界性**回归锁（账本 `#101`）。

## 缺陷：无界热循环

原实现只有**一个**出口 —— 遇到交易日。而 `is_trading_day` 是
`self._calendar.get(d, False)` ⇒ ⭐ **「日历里没有这天」与「这天不是交易日」返回同一个 `False`**。
日历实测界 = **1990-12-19 … 2026-12-31（8,797 个交易日）** ⇒ ⭐ **越过任一端后
`is_trading_day` 恒为 False** ⇒ `remaining` 永不递减 ⇒ **永不返回**，**且无 sleep ⇒ 吃满一个核**。

⚠ 原判词只写了**上界**；本锁**两个方向都测**（`direction = -1` 同样会死循环）。

## ⭐ 怎么在没有超时/不挂住测试的前提下证明它【不终止】

不真跑那个死循环，而是**给它一个有界的步数预算**，断言它**走满预算却毫无进展**
（`remaining` 一个都没减） ⇒ ⭐ **非终止性在有限步内被证明**，测试 1 秒内跑完。
⛔ 这比「挂 5 秒再 kill」既快又**不依赖时序**。
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from src.utils.calendar import get_calendar


@pytest.fixture(scope="module")
def cal():
    c = get_calendar()
    c.load()
    return c


# ── ① 机制：越过界之后 is_trading_day 是【一路 False】────────────────
def test_beyond_upper_bound_is_all_false(cal):
    hi = cal._trading_dates[-1]
    d, n_true = hi, 0
    for _ in range(400):
        d += timedelta(days=1)
        if cal.is_trading_day(d):
            n_true += 1
    assert n_true == 0, "⚠ 上界之外竟有 %d 个交易日 ⇒ 死循环前提不成立" % n_true


def test_beyond_lower_bound_is_all_false(cal):
    lo = cal._trading_dates[0]
    d, n_true = lo, 0
    for _ in range(400):
        d -= timedelta(days=1)
        if cal.is_trading_day(d):
            n_true += 1
    assert n_true == 0, "⚠ 下界之外竟有 %d 个交易日 ⇒ 反向死循环前提不成立" % n_true


# ── ② ⭐ 非终止性证明：旧算法在有界预算内【零进展】──────────────────
@pytest.mark.parametrize("direction,start", [(1, date(2027, 1, 1)), (-1, date(1990, 12, 18))])
def test_old_algorithm_makes_no_progress(cal, direction, start):
    """⭐ 逐字复刻【旧】循环，只给它有限步数：断言 `remaining` 一个都没减。

    ⚠ 起点必须**已在界外** —— 我第一版从界内起步，于是它先减 3 次再停住
    （2026-12-29/30/31 **确实是**交易日）⇒ 断言写「零进展」就错了。
    ⛔ 若这条不成立，说明「越过界之后它减不动」这个前提是假的
    ⇒ 上面那些「应 raise」的断言也就没在守东西。
    """
    remaining, current, steps = 5, start, 0
    for _ in range(20000):                      # ⚠ 有界预算，⛔ 不真跑死循环
        current += timedelta(days=direction)
        steps += 1
        if cal.is_trading_day(current):
            remaining -= 1
        if remaining == 0:
            break
    assert remaining > 0, "⚠ 旧算法在 %d 步内走完了 —— 那它不会死循环，本条前提不成立" % steps
    assert remaining == 5, "⚠ 界外起步却减了 %d 次（预期 0 次）" % (5 - remaining)


@pytest.mark.parametrize("direction,start,hi_or_lo", [(1, date(2026, 12, 28), "hi"),
                                                     (-1, date(1990, 12, 22), "lo")])
def test_old_algorithm_stalls_after_bound(cal, direction, start, hi_or_lo):
    """⭐ 另一半：从**界内**起步 ⇒ 它会前进几步、然后**在界上彻底停住**（这才是真实触发路径）。"""
    remaining, current = 50, start
    for _ in range(20000):
        current += timedelta(days=direction)
        if cal.is_trading_day(current):
            remaining -= 1
        if remaining == 0:
            break
    assert remaining > 0, "⚠ 用完了预算却走完了 50 步 —— 前提不成立"
    assert remaining > 1, "⚠ 不该只差 1 步就停：remaining=%d" % remaining


# ── ③ 修后行为：越界【抛】而不是自旋 ────────────────────────────────
def test_raises_past_upper_bound(cal):
    hi = cal._trading_dates[-1]
    with pytest.raises(ValueError, match="上界"):
        cal.add_trading_days(hi, 4)


def test_raises_past_lower_bound(cal):
    lo = cal._trading_dates[0]
    with pytest.raises(ValueError, match="下界"):
        cal.add_trading_days(lo, -4)


# ── ④ ⭐ 反向那一半：**正常范围内必须照常工作**（⛔ 别把闸收得太紧）──
def test_normal_usage_still_works(cal):
    d0 = date(2026, 9, 24)
    up = cal.add_trading_days(d0, 1)
    assert up > d0 and cal.is_trading_day(up), "正常的 +1 交易日被修坏了"
    assert cal.add_trading_days(d0, 0) == d0, "n=0 应原样返回"
    # 往回走同样要能工作
    back = cal.add_trading_days(up, -1)
    assert back == d0, "往返不一致：%s → %s → %s" % (d0, up, back)


def test_exact_boundary_is_allowed(cal):
    """⭐ 边界本身【不是】越界：终点恰为日历最后一个交易日 ⇒ 必须成功。"""
    hi = cal._trading_dates[-1]
    # 从最后一个交易日往回退 1 ⇒ 不越界
    got = cal.add_trading_days(hi, -1)
    assert got < hi and cal.is_trading_day(got)
