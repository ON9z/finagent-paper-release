# -*- coding: utf-8 -*-
"""`itick_client.history` 对「坏时间戳」的容忍（账本 `#106` 子项③）。

## 缺陷（一手核过，且**抛出点有两个**）

`history` 建 `page` 用的判据是 `b.get("t") is not None`（守住的），
而翻页那行原来逐字是 `min(b["t"] for b in bars)` —— ⛔ **判据不同**：

| 输入 | 后果 |
|---|---|
| bar **缺 `"t"` 键** | `b["t"]` ⇒ **`KeyError`**（而 `page` 用 `.get` 静默放行）|
| 混合页（有 `None` 也有真值）| `min` 比较 ⇒ **`TypeError`** |
| ⭐ **整页全 `None`** | ⚠ **`min` 单元素不比较、直接返回 `None`** ⇒ **`min` 不抛**，异常改在 **`et = earliest - 1`** 抛 `TypeError` |

⇒ ⭐ **抛出点有两个，而处方只点了 `min` 那一个。**

⚠ **抛出范围**（取证复核过，⛔ 不是「整个 symbol 全丢」）：`_fetch_symbol` 内无 `try`
⇒ 上溯到 `update()` 的 per-symbol `try/except` ⇒ **只中断这一个 symbol**；
且异常在 **`yield` 之后** ⇒ ⭐ **已落库的页不丢**，丢的是**更早的历史（截断）**。

## ⛔ 处方那条判据是【单向】的 —— 本文件刻意不用它

处方说「断言**不抛 `TypeError`**」。⚠ 一个**只把 `min` 加上 `default=None` 的"修法"**
能过那条判据，而**整页全 `None` 时它仍然抛**（`ValueError: min() arg is an empty sequence`）
⇒ ⭐ **判据照过**。⇒ 本文件断言的是「**不抛任何异常**」+「全 None 页也走通」（②③）。

## ⚠ 不发网络

`_throttle()` 在 `kline()` 内（`:84`）⇒ ⭐ **打桩 `kline` 就等于绕开那 15s 节流**
（否则每页要睡 15s）。`history` 是生成器 ⇒ 必须消费。
"""
from __future__ import annotations

import pytest

from src.data.sources import itick_client as ic


def _consume(pages: list[list[dict]], **kw) -> list[list[dict]]:
    """打桩 `kline` 后把 `history` 生成器跑完 ⇒ 取回它 yield 的页。"""
    seq = list(pages)

    def _fake_kline(*a, **k):
        return seq.pop(0) if seq else []          # ⚠ 空列表 ⇒ history 自行 break，保证终止

    orig = ic.kline
    ic.kline = _fake_kline
    try:
        return list(ic.history("p", "r", "c", **kw))
    finally:
        ic.kline = orig


# ── ① ⭐ 混合页（有 None 也有真值）⇒ 不许抛 ────────────────────────────
def test_mixed_page_does_not_raise():
    got = _consume([[{"t": 1000, "c": 1}, {"t": None, "c": 2}]])
    assert len(got) == 1, "⛔ 混合页应产出 1 页（只有 t 非 None 的那根）：%r" % got


# ── ② ⭐⭐ 整页全 None ⇒ 不许抛 —— ⭐ 这是处方【点漏】的那个抛出点 ────────
def test_all_none_page_does_not_raise():
    """⚠ 未修时这里**不抛 `TypeError`（`min` 不比较）**，而是在 `et = earliest - 1` 抛
    ⇒ ⭐ **只看 `min` 的判据会以为这里没事。**"""
    got = _consume([[{"t": None, "c": 1}]])
    assert got == [], "⛔ 全 None 页不该产出任何页：%r" % got


# ── ③ ⭐ 缺 "t" 键 ⇒ 不许 KeyError（页成立 `.get` 静默放行，翻页却下标）────
def test_missing_t_key_does_not_raise():
    got = _consume([[{"t": 1000, "c": 1}, {"c": 2}]])
    assert len(got) == 1, "⛔ 缺 t 键的 bar 应被跳过而不是抛 KeyError：%r" % got


# ── ④ ⭐ 行为保持：正常页 ⇒ `et` 序列与旧实现【逐字相同】────────────────
def test_normal_pages_advance_by_earliest_minus_one():
    """⭐ 这条是**反向**约束：修法**不许**改变正常路径的行为。

    ⚠ 旧实现 `min(b["t"] for b in bars)` 在 bars 全带 `t` 时与新实现同值
    ⇒ 用它算出的 `et` 序列必须是 `[999, 499, ...]`。
    """
    seen_ets = []

    pages = [[{"t": 1000}, {"t": 500}], [{"t": 400}], []]
    def _fake(*a, **k):
        seen_ets.append(k.get("et"))
        return pages.pop(0) if pages else []
    orig = ic.kline
    ic.kline = _fake
    try:
        list(ic.history("p", "r", "c"))
    finally:
        ic.kline = orig
    # 第一次调用 et=None（由 history 自己填 now）⇒ 往后每页 = 上一页最早 - 1
    assert seen_ets[0] is None or isinstance(seen_ets[0], int)
    assert seen_ets[1] == 499, "⛔ 第二页的 et 应是 500-1=499，实得 %r" % seen_ets[1]
    assert seen_ets[2] == 399, "⛔ 第三页的 et 应是 400-1=399，实得 %r" % seen_ets[2]


# ── ⑤ ⚠ 点名那条会【假绿】的判据：只给 min 加 default=None 的"修法" ──────
def test_the_naive_fix_would_still_break_on_all_none(capsys):
    """⭐ 把「只加 `default=None`」那种修法跑一遍 ⇒ ⭐ **全 None 页仍然抛**。

    ⇒ ⚠ 这就是为什么处方的判据（「断言不抛 `TypeError`」）**是单向的**：
    它对「换成 `ValueError`」这一半失明。⛔ 本文件不用那条判据。
    """
    def naive(bars):
        ts = [b["t"] for b in bars]
        earliest = min(ts, default=None)          # ⚠ 只加 default
        return earliest - 1                        # ⭐ 全 None ⇒ None - 1 ⇒ TypeError
    with pytest.raises(TypeError):
        naive([{"t": None}])                       # ⭐ 仍会抛 ⇒ 假绿判据看不出
    # ⚠ 而混合页在 naive 下会抛 TypeError（不是 KeyError）——处方只防了这一种
    with pytest.raises(TypeError):
        naive([{"t": 1000}, {"t": None}])


# ── ⑥ ⭐ 判据自证：打桩真的生效（⛔ 防「其实发了真网络」）─────────────────
def test_the_stub_actually_intercepts_kline():
    """⭐ 没有这条，①②③ 的「没抛异常」可能只是「根本没跑到那儿」。"""
    called = []

    def _fake(*a, **k):
        called.append(1)
        return []
    orig = ic.kline
    ic.kline = _fake
    try:
        list(ic.history("p", "r", "c"))
    finally:
        ic.kline = orig
    assert called, "⛔ 打桩没生效 ⇒ 本文件的断言全部无效（可能真发网络了）"
