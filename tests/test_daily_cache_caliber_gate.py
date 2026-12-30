# -*- coding: utf-8 -*-
"""`SinaClient.get_stock_daily` 的**缓存口径门**回归锁（账本 `#98`）。

## 缺陷

`cache_key = ("stock_daily_v3", symbol, start, end)` —— ⚠ **不含【来源】与【复权】**。
而日线源链里**混着不复权**（`sina_kline`/`baostock_daily`/`zzshare_daily`）
**与前复权**（`tencent_daily`/`akshare_daily`）⇒ 由**前复权源兜底**答出的 frame
会被写进**主源（不复权）的那个键** ⇒ **24h 内被无声复用 = 口径静默切换**。

⚠ 既有的那道守卫逐字写着「Don't cache bad data — it would **poison future calls**」，
⛔ **但它只查 `close > 0`** —— ⭐ 而前复权的 frame **既有值、也 `> 0`** ⇒ **它通过那道判据**。
⇒ 本条的修法是**把那一类补进既有守卫**（⛔ 不是新造机制）。

## ⚠ 一条必须一起记住的话（原判词逐字）

「残留 = 口径混用本身 + **污染是否真发生未证**」⇒ ⛔ **本文件【不】断言曾经污染过**。
它只锁「**不会再写进去**」这个**预防**性质。

## 双向夹逼（缺一不可）

1. **主源正常 ⇒ 照旧写缓存**（⛔ 别把缓存整体关掉）
2. **兜底源口径不同 ⇒ 不写**，且返回值的 `attrs["adjust"]` **仍是那个备源的口径**（⛔ 不是 unknown）
3. ⭐ **非空满足自证**：按**旧判据**（只看 `close > 0`）对同一份 qfq frame 求值 ⇒ **必须为 True**
   ⇒ 证明本条锁的确实是新增的那一半（⛔ 不是「两边都过」）

⛔ 全程**不打网络**：`source_chain.first_success` 整体打桩。
"""
from __future__ import annotations

import pandas as pd
import pytest

from src.data.sources import sina_client as SC


def _frame(source: str) -> pd.DataFrame:
    df = pd.DataFrame({"date": ["2026-01-02"], "open": [1.0], "high": [1.0],
                       "low": [1.0], "close": [1.0], "volume": [100]})
    df.attrs["source"] = source
    return df


@pytest.fixture()
def cli(monkeypatch):
    """⚠ 打桩 `source_chain.first_success` —— 它是在函数【内部】import 的，
    所以 patch 模块属性即可拦下，⛔ 不会真的发请求。"""
    return SC.SinaClient()


def _stub(monkeypatch, source: str):
    import src.data.sources.source_chain as chain
    monkeypatch.setattr(chain, "first_success",
                        lambda sources, *a, **k: _frame(source), raising=True)


def _clean_key(cli, symbol: str):
    """⛔ 必做：本测试用的 cache 是【共享的】（`_cache_set` 走 `get_cache()`）——
    ⚠ 不先删干净，断言「没写进去」就会被**别的测试**留下的条目弄成假红。
    ⭐ 这条是【跑全套】才暴露出来的：单跑本文件 4 passed，进全套就红 ⇒ 顺序依赖。
    """
    cli._cache_delete(cli._build_cache_key("stock_daily_v3", symbol,
                                           "2026-01-01", "2026-01-10"))


def _old_gate_would_cache(df: pd.DataFrame) -> bool:
    """⭐ 旧判据的逐字复刻（只查 close > 0）—— ⛔ 只用于自证，不参与生产。

    ⚠ 必须 `bool(...)`：`(cv > 0).any()` 返回的是 **`numpy.bool_`**，
    ⭐ 而 `numpy.bool_ is True` **是 False** ⇒ 用 `is True` 断言会**假红**
    （我第一版就栽在这 —— 测试当场抓住了）。
    """
    cv = df.get("close")
    if cv is None:
        return False
    return bool((cv > 0).any())


# ── ① 主源正常 ⇒ 照旧写缓存（⛔ 方向一：别把闸收得太紧）────────────────
def test_primary_source_still_caches(cli, monkeypatch):
    _clean_key(cli, "600519")
    _stub(monkeypatch, "sina_kline")
    df = cli.get_stock_daily("600519", "2026-01-01", "2026-01-10")
    assert df.attrs.get("adjust") == "raw", "主源口径应是 raw"
    key = cli._build_cache_key("stock_daily_v3", "600519", "2026-01-01", "2026-01-10")
    assert cli._cache_get(key) is not None, "⛔ 主源正常却没写缓存 —— 闸收太紧了"


# ── ② 兜底源口径不同 ⇒ ⛔ 不写缓存 ─────────────────────────────────────
def test_fallback_with_other_caliber_is_not_cached(cli, monkeypatch):
    _clean_key(cli, "000002")
    _stub(monkeypatch, "tencent_daily")          # _SOURCE_ADJUST = qfq
    df = cli.get_stock_daily("000002", "2026-01-01", "2026-01-10")
    assert df.attrs.get("adjust") == "qfq", (
        "⚠ 返回值的口径标记被改坏了（应保留 qfq，⛔ 不是 unknown）")
    key = cli._build_cache_key("stock_daily_v3", "000002", "2026-01-01", "2026-01-10")
    assert cli._cache_get(key) is None, (
        "⛔ 口径不同的备源结果被写进了主源缓存键 ⇒ 24h 内会被无声复用成另一种口径")


def test_all_three_raw_sources_cache(cli, monkeypatch):
    """⭐ 与主源**同口径**的其它源，也必须照旧写（⛔ 不是只放行 sina_kline）。"""
    for i, src in enumerate(("baostock_daily", "zzshare_daily")):
        _stub(monkeypatch, src)
        sym = "00000%d" % (3 + i)
        _clean_key(cli, sym)
        cli.get_stock_daily(sym, "2026-01-01", "2026-01-10")
        key = cli._build_cache_key("stock_daily_v3", sym, "2026-01-01", "2026-01-10")
        assert cli._cache_get(key) is not None, "⛔ 同口径的 %s 被误挡" % src


# ── ③ ⭐ 非空满足自证：旧判据必须【放行】那一份 qfq frame ──────────────
def test_old_gate_would_have_cached_it():
    """⛔ 若这条不成立，说明「旧判据挡不住它」这个前提是假的 ⇒ 上面那条测试就没在守东西。"""
    qfq = _frame("tencent_daily")
    assert _old_gate_would_cache(qfq) is True, (
        "⚠ 旧判据竟然挡得住 qfq frame ⇒ 本条的缺陷前提不成立")
    # ✅ 正例：空数据的旧判据确实是 False（说明这条复刻没写反）
    empty = pd.DataFrame({"close": []})
    assert _old_gate_would_cache(empty) is False
