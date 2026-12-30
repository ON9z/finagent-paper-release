# -*- coding: utf-8 -*-
"""外层超时守卫: 源链**不许被单个源无限期卡住**, 且「被卡住」这件事必须**可观测**。

## 守的类别

    > 源链里任一个源调用**挂死**（网络层 timeout 拦不住的那种）时,
      (a) 整条链必须**在有限时间内**落到下一个源 —— ⛔ 不许把 `post_market` 这样的
          调度事件整夜钉死;
      (b) 那次挂死必须被 `record(name, False)` **记成一次 fail** —— ⛔ 不许静默;
      (c) 反方向也必须成立: **正常返回**的源 **不许**被这道闸砍掉。

## 为什么需要它（2026-10-14 实伤）

`logs/watchdog_stacks.log` 末块实测（Process 19912）::

    Thread 9872 "sched-post_market"
        first_success      (src/data/sources/source_chain.py:35)
        get_stock_daily    (src/data/sources/sina_client.py:1554)
        fetch_market_data  (src/data/pipeline.py:597)
        on_schedule_event  (src/web_server.py:2978)

> ⚠ **只贴栈, 不下「死于哪个源」的判断** —— 那条归属 2026-10-14 已被推翻
> （`source_chain.py` 自己 docstring 的订正段逐字记录）。本测试守的是**类别**
> （「任何源都不许把链钉死」), ⛔ 不是那一次的形状（准则 18）。

## ⛔ 本测试**不碰**任何真实数据源 / 生产库

「坏样本」是一个**纯 Python 可调用对象**（`time.sleep`）, 经参数直接喂给
`first_success(sources)` ⇒ 与生产数据无关（准则 31：坏样本只喂副本）。
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data.sources import source_chain as SC  # noqa: E402
from src.data.sources.source_chain import first_success, get_stats  # noqa: E402


def _df(n=2):
    return pd.DataFrame({"date": ["2026-10-09", "2026-10-10"][:n],
                         "close": [10.0, 10.5][:n]})


def _fail_count(name: str) -> int:
    return get_stats().get(name, {}).get("fail", 0)


def _ok_count(name: str) -> int:
    return get_stats().get(name, {}).get("success", 0)


# ─────────────────────────── (a) 挂死必须被切断 ───────────────────────────

def test_hang_is_cut_and_falls_through(monkeypatch):
    """挂死的源 ⇒ 链在 ~timeout 内落到下一源; 且**赢的是下一源**。"""
    monkeypatch.setenv("SOURCE_CHAIN_TIMEOUT", "0.3")
    f_hang, f_good = f"st-hang-{time.time_ns()}", f"st-good-{time.time_ns()}"

    def hung():
        time.sleep(3.0)               # ⚠ 纯 sleep, 不是网络 —— 不可被更内层的 timeout 救
        return _df()

    t0 = time.monotonic()
    got = first_success([(f_hang, hung), (f_good, _df)])
    elapsed = time.monotonic() - t0

    assert got is not None and not got.empty, "链被钉死或全部失败 ⇒ 守卫没生效"
    assert got.attrs.get("source") == f_good, "赢的必须是下一源, ⛔ 不是挂死那个"
    assert elapsed < 1.5, f"应当 ~0.3s 内切走, 实际 {elapsed:.2f}s ⇒ 超时没生效"
    # (b) 可观测：那次挂死必须**留痕**，⛔ 不许静默
    assert _fail_count(f_hang) >= 1, "挂死的源没有被 record(fail) ⇒ 静默失败"
    assert _ok_count(f_good) >= 1


def test_old_shape_would_have_hung(monkeypatch):
    """⭐ 自证「这道守卫是承重的」：把**修前的形状**原地重建, 证明它会卡住。

    修前 = 「按序 try, 无外层超时」。同样的坏样本喂给它 ⇒ 必须**慢**（= 旧形状的
    症状）。⚠ 这一步是**对照臂**: 若它也快, 说明上面那条断言不承重。
    """
    def hung():
        time.sleep(2.0)
        return _df()

    def old_first_success(sources):        # ← 修前形状（只有 try/except，无超时）
        for _name, fn in sources:
            try:
                r = fn()
                if r is not None and not (hasattr(r, "empty") and r.empty):
                    return r
            except Exception:
                continue
        return None

    t0 = time.monotonic()
    old_first_success([("hung", hung), ("good", _df)])
    old_elapsed = time.monotonic() - t0
    assert old_elapsed >= 1.5, (
        f"对照臂只用了 {old_elapsed:.2f}s ⇒ 坏样本不够坏, 上一条断言不承重")


# ─────────────────── (c) 反方向: 正常调用不许被砍 ───────────────────

def test_fast_source_is_not_cut(monkeypatch):
    """阈值之内正常返回的源: 必须赢, ⛔ 不许被记为 fail。"""
    monkeypatch.setenv("SOURCE_CHAIN_TIMEOUT", "5")
    f_fast = f"st-fast-{time.time_ns()}"
    got = first_success([(f_fast, _df)])
    assert got is not None and got.attrs.get("source") == f_fast
    assert _fail_count(f_fast) == 0, "正常返回的源被记了 fail ⇒ 闸砍到了自己人"


def test_timeout_zero_disables_the_gate(monkeypatch):
    """`SOURCE_CHAIN_TIMEOUT=0` ⇒ 关闸, **逐字等于修前行为**（慢但合法的源不许被砍）。"""
    monkeypatch.setenv("SOURCE_CHAIN_TIMEOUT", "0")
    f_slow = f"st-slow-{time.time_ns()}"

    def slow():
        time.sleep(1.0)
        return _df()

    got = first_success([(f_slow, slow)])
    assert got is not None and got.attrs.get("source") == f_slow
    assert _fail_count(f_slow) == 0, "关闸后仍被砍 ⇒ 关闸路径坏了"


def test_exception_path_unchanged(monkeypatch):
    """非挂死的异常: 行为与修前一致 —— 记 fail、落到下一源。"""
    monkeypatch.setenv("SOURCE_CHAIN_TIMEOUT", "5")
    f_boom, f_good = f"st-boom-{time.time_ns()}", f"st-good2-{time.time_ns()}"

    def boom():
        raise ValueError("源自己抛的, ⛔ 不是超时")

    got = first_success([(f_boom, boom), (f_good, _df)])
    assert got is not None and got.attrs.get("source") == f_good
    assert _fail_count(f_boom) >= 1


# ─────────────────── 守卫与量具同一口径 ───────────────────

def test_bad_timeout_env_falls_back_to_default(monkeypatch):
    """⚠ 环境变量写坏时**必须回落到默认 30s**, ⛔ 不许悄悄变成 0（= 静默关闸）。"""
    monkeypatch.setenv("SOURCE_CHAIN_TIMEOUT", "not-a-number")
    assert SC._source_timeout() == SC._SOURCE_TIMEOUT_DEFAULT
    monkeypatch.setenv("SOURCE_CHAIN_TIMEOUT", "0")
    assert SC._source_timeout() == 0.0, "显式 0 才是关闸 —— 与「写坏」必须区分开"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
