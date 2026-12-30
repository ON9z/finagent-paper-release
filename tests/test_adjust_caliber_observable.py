# -*- coding: utf-8 -*-
"""#98 守卫: 日线 fallback 链的**复权口径**必须可分辨, 不许静默混用。

## 守的类别

    > 同一份 `get_stock_daily(symbol, ...)` 的返回值, 调用方必须能知道它是
      **不复权**还是**前复权**; 断言不出「哪一源答的」时, 必须标 `unknown`,
      **不许**默认成主源口径。

修前: `first_success` 只返回「第一个非空结果」, 不记来源; 缓存
`pd.DataFrame(**entry["df"])` 还会把 `attrs` 一起吃掉 ⇒ 双重的「无从分辨」。

## ⚠ 污染本身**未证实**（如实标注）

审计员做过 3 项检验均不确定。本测试**不**声称数据已被污染 —— 它守的是
「口径可观测」这个性质。所以断言全部落在**元数据**上, 不落在数值上。

口径事实由**读源码**核实（见 `sina_client._SOURCE_ADJUST` 的注释), 不是照抄报告。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import importlib.util  # noqa: E402

from src.data.sources.source_chain import first_success  # noqa: E402


def _df(n=2):
    return pd.DataFrame({"date": ["2026-09-17", "2026-09-18"][:n],
                         "close": [10.0, 10.5][:n]})


def _sina_mod():
    spec = importlib.util.spec_from_file_location(
        "sina_client_for_test", ROOT / "src" / "data" / "sources" / "sina_client.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sina_client_for_test"] = mod
    spec.loader.exec_module(mod)
    return mod


def _client_with(store: dict):
    """造一个不跑 __init__(避开网络/缓存后端)的 SinaClient, 只带假缓存后端。"""
    mod = _sina_mod()

    class _FakeCache:
        def get(self, k):
            return store.get(k)

        def set(self, k, v, ttl=None):
            store[k] = v

        def delete(self, k):
            store.pop(k, None)

    client = mod.SinaClient.__new__(mod.SinaClient)
    client._cache_enabled = True
    client._cache = _FakeCache()
    return mod, client


# ── 1. 胜出源必须被标记 ────────────────────────────────────────────────────

def test_first_success_tags_the_winning_source():
    """第二源胜出时必须记成第二源 —— 不许记成链头（那等于永远报主源）。"""
    def boom():
        raise RuntimeError("primary down")
    got = first_success([("primary", boom), ("fallback", _df)])
    assert got.attrs.get("source") == "fallback"


def test_first_success_tags_primary_when_it_wins():
    got = first_success([("primary", _df), ("fallback", lambda: pytest.fail("不该走到"))])
    assert got.attrs.get("source") == "primary"


def test_empty_result_is_not_a_win():
    """空 DataFrame 不算成功 ⇒ 继续往下走, 更不能被标记成胜出源。"""
    got = first_success([("empty_one", lambda: pd.DataFrame()), ("good", _df)])
    assert got.attrs.get("source") == "good"
    assert len(got) == 2


# ── 2. 缓存 round-trip 不许吃掉口径（修前正是这里丢的） ────────────────────

def test_cache_roundtrip_preserves_attrs():
    """`_cache_set` → `_cache_get` 之后 `attrs` 必须还在。

    修前 `_cache_get` 是 `pd.DataFrame(**entry["df"])` ⇒ **attrs 消失**,
    于是「缓存命中」这条路永远拿不到来源信息。
    """
    _mod, client = _client_with({})

    df = _df()
    df.attrs["source"] = "tencent_daily"
    df.attrs["adjust"] = "qfq"
    client._cache_set("k", df, 60)

    back = client._cache_get("k")
    assert back.attrs.get("source") == "tencent_daily", "缓存把来源吃掉了 ⇒ 命中路径无法判口径"
    assert back.attrs.get("adjust") == "qfq"


def test_cache_read_tolerates_legacy_entry_without_attrs():
    """旧缓存条目没有 `attrs` 键 ⇒ 不抛异常, 读到「无来源」而不是崩。"""
    _mod, client = _client_with({"k": {"df": _df().to_dict(orient="split")}})  # 旧格式, 无 attrs
    back = client._cache_get("k")
    assert back is not None and len(back) == 2
    assert back.attrs.get("source") is None, "没来源就该是 None(未知), 不许编一个"


# ── 3. 口径表本身: 混用是**真的**存在（不是我们臆想出来的类别） ────────────

def test_chain_really_mixes_calibers():
    """自证: 链里**确实**同时存在 raw 与 qfq 两种口径。

    若哪天有人把链统一成同口径, 本测试会 FAIL —— 那时是**好事**, 应当删掉它并
    在 `_SOURCE_ADJUST` 上留一句「链已同口径」。这样这条断言不会变成虚假告警。
    """
    mod = _sina_mod()

    stock_chain = ["sina_kline", "baostock_daily", "tencent_daily",
                   "zzshare_daily", "akshare_daily"]
    calibers = {mod._SOURCE_ADJUST[s] for s in stock_chain}
    assert calibers == {"raw", "qfq"}, \
        f"股票日线链的口径分布变了({calibers}) —— 请复核 _SOURCE_ADJUST 与本断言"


def test_primary_source_is_raw():
    """主源(sina_kline)是**不复权** —— 「口径切换告警」的基准线就是这个。"""
    assert _sina_mod()._SOURCE_ADJUST["sina_kline"] == "raw"


# ── 4. 自证: 旧实现必须在同一组断言上 FAIL ────────────────────────────────

def _old_first_success(sources, *args, **kwargs):
    """修前 `first_success` 的**逐字复刻**（不记来源）。"""
    for name, fn in sources:
        try:
            result = fn(*args, **kwargs)
            if result is not None and not (hasattr(result, "empty") and result.empty):
                return result
        except Exception:
            pass
    return None


def test_guard_fails_on_known_bad_version():
    """旧实现拿不到来源 ⇒ 本测试的核心断言在它身上必须 FAIL。"""
    def boom():
        raise RuntimeError("down")
    got = _old_first_success([("primary", boom), ("fallback", _df)])
    assert got is not None
    assert "source" not in got.attrs, "旧实现确实不记来源(缺陷存在)"
    assert got.attrs.get("source") != "fallback", "旧实现无法分辨兜底源 ⇒ 修复不是空的"


def test_old_cache_roundtrip_loses_attrs():
    """旧 `_cache_get` 写法(`pd.DataFrame(**d)`)确实丢 attrs —— 缺陷存在的直接证据。"""
    df = _df()
    df.attrs["source"] = "tencent_daily"
    rebuilt = pd.DataFrame(**df.to_dict(orient="split"))
    assert rebuilt.attrs.get("source") is None, "旧写法本该丢 attrs(若无此现象则本条不成立)"
