# -*- coding: utf-8 -*-
"""`MoneyFlowFetcher._parse_pct` 的契约回归锁（账本 `#102`）。

## 缺陷

原实现：`round(v/100, 2) if abs(v) > 1 else round(v, 2)`
—— ⚠ **`|v| ≤ 1` 时原样返回、连 100 都不除**，而函数**自己的 docstring** 写的是
「`-350` means `-3.50%`」= **整数×100 的严格契约，⛔ 没有「小值例外」**。

⇒ 源端 raw 恰为 **`+1` / `-1`** 时，真值 `±0.01%` 被写成 **`±1.0%`** ⇒ **100 倍误差**。

## ⭐ 为什么这不是一条「理论上的」缺陷（生产库实测，⛔ 非推断）

`money_flow_daily.main_net` 里：
`1.0` = **231,807** 次 · `-1.0` = **238,664** 次，而**紧邻**的
`±0.99` 各 ~350 · `±1.01` 各 ~350 · `±0.5` 各 ~380
⇒ **`±1.0` 被过度代表约 670 倍** —— 对一个连续量**不可能**是真实分布。
⇒ 约 **47 万行**受影响。

## 双向夹逼（缺一不可）

1. **契约**：所有 raw 整数都必须 ÷100（含 `±1`、`0`、大值）
2. ⭐ **非空满足自证**：把**旧公式**写成字面量，断言它在 `±1` 上给出**错的**答案
   ⇒ 证明本测试【分辨得出】修与未修（⛔ 不是「两边都过」）
3. **边界**：`None` / `""` / `"-"` / 非法串 ⇒ `0.0`（⛔ 不抛）
4. **自检告警**：非整数输入要**出声**（⛔ 不再靠猜口径）
"""
from __future__ import annotations

import pytest

from src.data.money_flow import MoneyFlowFetcher as M


# ── ① 契约：raw 整数 ⇒ 一律 ÷100 ────────────────────────────────────
@pytest.mark.parametrize("raw,expect", [
    (1, 0.01),      # ⭐ 本条的主角：原实现返回 1.0（100 倍）
    (-1, -0.01),    # ⭐ 同上
    (0, 0.0),
    (3, 0.03),
    (-350, -3.5),   # docstring 自己的例子
    (50, 0.5),
    (100, 1.0),
    (-100, -1.0),
    (1234, 12.34),
])
def test_contract_integer_times_100(raw, expect):
    assert M._parse_pct(raw) == pytest.approx(expect), \
        "raw %r 应换算成 %s，实测 %s" % (raw, expect, M._parse_pct(raw))


# ── ② ⭐ 非空满足自证：旧公式必须在 ±1 上失败 ────────────────────────
def _old_impl(v):
    """原实现的逐字复刻（⛔ 只用于证明测试分辨得出，不参与生产）。"""
    return round(v / 100, 2) if abs(v) > 1 else round(v, 2)


@pytest.mark.parametrize("raw", [1, -1])
def test_old_impl_really_was_wrong(raw):
    """⭐ 若这条不成立，说明「±1 曾被算错」这个前提是假的 ⇒ 上面那条测试就没在守东西。"""
    assert _old_impl(raw) != M._parse_pct(raw), \
        "⚠ 旧实现与新实现在 raw=%r 上【结果相同】⇒ 本文件分辨不出修与未修" % raw
    assert _old_impl(raw) == pytest.approx(raw * 1.0), "旧实现在 ±1 上是原样返回"


def test_the_regression_is_specifically_the_pm1_window():
    """⚠ 把「触发窗口」钉死：**只有 raw ∈ {-1, +1}** 曾经错（`0` 恰好无害）。"""
    wrongly_old = [r for r in range(-3, 4) if _old_impl(r) != M._parse_pct(r)]
    assert wrongly_old == [-1, 1], \
        "触发窗口变了：实测 %r（预期 [-1, 1]）—— ⚠ 若源契约变了，本条要重新评估" % (wrongly_old,)


# ── ③ 边界：缺值 ⇒ 0.0，⛔ 不抛 ──────────────────────────────────────
@pytest.mark.parametrize("bad", [None, "", "-"])
def test_missing_values_are_zero(bad):
    assert M._parse_pct(bad) == 0.0


@pytest.mark.parametrize("junk", ["abc", object()])
def test_junk_does_not_raise(junk):
    assert M._parse_pct(junk) == 0.0


# ── ④ 自检：非整数输入要出声，但**换算仍按 ÷100**（⛔ 不猜） ────────
def test_non_integer_warns_but_still_divides(capsys):
    """⚠ **探测器本身要先校准**：本仓的 logger 是 **structlog**，它写 **stdout**，
    ⛔ **不经过 stdlib logging** ⇒ 我第一版用 `caplog` 断言 ⇒ ⚠ **`caplog.records` 恒为空**，
    于是「探测不到」被我误读成「没出声」。⭐ 但那次失败输出里其实**明明打出了那句话**
    ⇒ 是**仪器看不见**，⛔ 不是行为不对（同族：`work-style-instrument-calibration-first`）。
    """
    got = M._parse_pct(-3.96)              # 已按百分比返回的形态（非整数）
    out = capsys.readouterr().out
    # ⚠ 注意返回是 round(...,2) ⇒ -3.96/100 = -0.0396 **四舍五入到 -0.04**（这是设计，不是错）
    assert got == pytest.approx(-0.04), \
        "⚠ 非整数也要按 ÷100 换算（口径恒定），实测 %s" % got
    assert "非整数" in out, \
        "⚠ 非整数输入【没有出声】—— 那就退回成「静默猜口径」了。stdout=%r" % out[:200]
