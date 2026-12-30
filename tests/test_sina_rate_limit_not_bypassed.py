# -*- coding: utf-8 -*-
"""`SinaClient` 限流**不被绕过**的回归锁（账本 `#99`）。

## 缺陷（两处，缺一不可）

① `SinaClient.__init__` 的 `self._last_request_time = 0.0`
   ⇒ ⚠ `_rate_limit` 算的是 `time.monotonic() - self._last_request_time`
   ⇒ ⭐ **0.0 = 「上次请求在 1970 年」** ⇒ **新实例的第一条请求 elapsed 巨大 ⇒ 直接跳过节流**。

② `src/data/market/stocks.py` 的 fallback 分支**每个 symbol 新建一个 `SinaClient`**
   ⇒ ⚠ 而节流状态是**实例上的** ⇒ ⭐ **每个新实例的第一条都免节流**
   ⇒ ⚠ 该分支在**逐 symbol 的循环里**被调用 ⇒ **~100% 绕过限流**。

## ⚠⚠ 为什么本文件的喂靶【不是】分片给的那条

分片给的 verify② 是「**同一个 client 连调两次 `_rate_limit`**，断言合计 ≥0.14s」——
⭐ **我实测它在【未修】的代码上就 PASS（0.172s）**：⚠ 因为第一条虽然不睡，但
`_rate_limit` 末尾会 `self._last_request_time = time.monotonic()`
⇒ ⭐ **第二条照样睡** ⇒ ⛔ **那条判据分辨不出修没修**。
⇒ ✅ **能判别的量是「新实例的【第一条】」**（本文件 A 组）。

## 三组

- **A（判据）**：新实例的首条 `_rate_limit` **必须等**（未修时 ≈0 ⇒ FAIL）
- **B（判据）**：fallback 的 client 是**单例**（未修时该函数不存在 ⇒ FAIL）
- ⭐ **C（反向，防把闸收太紧）**：**连续第二条【也必须等】** ——
  ⚠ 我第一版把这条写反了（写成「第二条应 ≈0」），⭐ **实测当场抓住**：
  节流的本义就是「**每次都等够间隔**」⇒ 两条都该等。
"""
from __future__ import annotations

import time

import pytest

from src.data.sources.sina_client import SinaClient

INTERVAL = 0.2          # 300/min ⇒ _min_interval = 0.2s
# ⚠⚠ 2026-09-26 订正（**我自己的测试缺陷，被全套抓住**）：
#   原写 `FLOOR = 0.14` —— 而 `0.2 × 抖动下沿 0.7` **恰好 = 0.140** ⇒
#   ⭐ **阈值压在下界上、零余量** ⇒ 抖动抽到下沿 + 计时噪声就让断言**偶发失败**
#   （⚠ 实测分布：0.2030/0.1410/0.2500/0.1570/0.1570 —— 第二个只高 0.001）。
#   ⭐ 而**未修时是 0.0000**（见 `test_first_request_on_fresh_client_is_throttled` 的喂靶）
#   ⇒ 阈值**只要远离 0 就足以判别**，⛔ 不必贴着理论下界。
#   ⚠ 同族：本仓「**判据可被空满足**」的普查 —— 这条不是空满足，是**余量为零**。
FLOOR = 0.05            # 远离 0（未修 0.0000）且低于抖动下界 0.140 ⇒ 两侧都有余量


# ── A ⭐ 判据：新实例的【第一条】也要等 ─────────────────────────────
def test_first_request_on_fresh_client_is_throttled():
    c = SinaClient(rate_limit_per_minute=300)
    t = time.monotonic()
    c._rate_limit()                      # ⭐ 只一次
    el = time.monotonic() - t
    assert el >= FLOOR, (
        "⛔ 新实例的首条请求没被节流（%.4fs < %.2fs）⇒ `_last_request_time` 又被初始化成 0 了" % (el, FLOOR))


# ── B ⭐ 判据：fallback 用单例（状态跨 symbol 累积）──────────────────
def test_fallback_client_is_a_singleton():
    from src.data.market import stocks as s
    a = s._get_fallback_sina_client()
    b = s._get_fallback_sina_client()
    assert a is b, "⛔ 每次拿到新实例 ⇒ 每个 symbol 的首条都免节流（#99 ② 未修）"
    assert a._min_interval > 0, "单例没带限流参数"


def test_fallback_client_shares_throttle_state_across_calls():
    """⭐ 把「跨 symbol 累积」直接量出来：同一个单例连调两次，两条都要等。"""
    from src.data.market import stocks as s
    c = s._get_fallback_sina_client()
    t0 = time.monotonic(); c._rate_limit(); e1 = time.monotonic() - t0
    t1 = time.monotonic(); c._rate_limit(); e2 = time.monotonic() - t1
    assert e1 >= FLOOR and e2 >= FLOOR, (
        "⛔ 两次调用里有一次没等（%.3f / %.3f）⇒ 状态没累积" % (e1, e2))


# ── C ⭐ 反向：⛔ 别把闸收太紧（连续两条【都】该等）──────────────────
def test_consecutive_calls_both_wait():
    """⚠ 我第一版写反了：以为「第二条应 ≈0」。

    ⭐ 实测才看清：`_rate_limit` 末尾会把时间戳更新为**睡醒之后**的时刻，
    而「睡够一个间隔」正是它的本义 ⇒ **第二条也要等**。
    """
    c = SinaClient(rate_limit_per_minute=300)
    c._rate_limit()                      # 建基准
    t = time.monotonic(); c._rate_limit(); el = time.monotonic() - t
    assert el >= FLOOR, "⛔ 连续第二条没等 —— 那限流就没在工作（%.4fs）" % el


def test_no_throttle_when_disabled():
    """⚠ 反向边界：`rate_limit_per_minute=0`（或负）⇒ `_min_interval` 取默认，但**不该抛**。"""
    c = SinaClient(rate_limit_per_minute=0)
    c._rate_limit()                      # ⛔ 不抛即通过（这里只验不崩）
