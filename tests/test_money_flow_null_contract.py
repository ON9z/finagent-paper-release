# -*- coding: utf-8 -*-
"""改动 3 的回归锁：`_fetch_real_money_flow_values` 对「**键存在但值是 NULL**」的处置。

## 它守的是什么
`money_flow_daily` 里有两件**长得像、其实是两件事**的情况：
  ① **结构性 miss**：该股当日**根本没有** money_flow 行 ⇒ 旧语义 = 填 `0.0`（保留）。
  ② **有行没值**：键**在**、值是 `NULL` ⇒ 2026-10-07 之前会被 `fillna(0)` **静默当 0**
     ⇒ 一个「不存在的观测」被喂进特征，而输出里看不出来。
本闸把 ② 变成**异常**（`MoneyFlowInvariantError`），① 原样不动。

## ⚠ 为什么不能用 `merged["symbol"].notna()` 来区分
left-join 之后那一列对**每一行**都非空（df 自己的列）⇒ **恒真**，
分不出「键不存在」与「键存在但值是 NULL」。⇒ 必须 `merge(..., indicator=True)`
看 `_merge == "both"`。（2026-10-07 顾问 Q3 指出；我 Step 3 那版判据确实不够。）

## ⚠ 实测前提（2026-10-07，改动 1 之后）
全表 NULL **恰 996 行**，而这 996 行的 `(symbol,date)` 在
`stock_daily` / `stock_daily_qfq` 里命中 **0**（它们正是「无 K 线」的那批）
⇒ ⭐ 本闸在**合法数据**上恒为空集，⛔ 不会恒红（准则 6）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import src.ml.trainer as T

FE = T.FeatureEngineer


def _cache(monkeypatch, mf):
    """把 `_MONEY_FLOW_CACHE` 顶掉 ⇒ ⛔ 不碰生产库（只读也一样，能免则免）。"""
    monkeypatch.setattr(T, "_MONEY_FLOW_CACHE", mf, raising=False)
    monkeypatch.setattr(T, "_MONEY_FLOW_CACHE_READY", True, raising=False)


def _mf(rows):
    return pd.DataFrame(rows, columns=["symbol", "date", "main_net", "super_large"])


def _df(pairs):
    return pd.DataFrame({"code": [p[0] for p in pairs],
                         "date": [p[1] for p in pairs]})


# ── ① 坏形状 ⇒ 必须抛（本题的核心）────────────────────────────────────
def test_key_present_but_null_raises(monkeypatch):
    """⭐ 键在、值是 NULL ⇒ 抛 `MoneyFlowInvariantError`（⛔ 不是静默填 0）。"""
    _cache(monkeypatch, _mf([("000001", "2026-05-06", np.nan, 0.0)]))
    df = _df([("000001", "2026-05-06")])
    with pytest.raises(T.MoneyFlowInvariantError):
        FE._fetch_real_money_flow_values(df)


def test_null_in_either_column_raises(monkeypatch):
    """⚠ 两条列各喂一次 —— 只守 `main_net` 那半 = 半个修复（准则 17）。"""
    _cache(monkeypatch, _mf([("000001", "2026-05-06", 1.0, np.nan)]))
    with pytest.raises(T.MoneyFlowInvariantError):
        FE._fetch_real_money_flow_values(_df([("000001", "2026-05-06")]))


# ── ② 反向：合法形状**不许**抛（单向守卫只挡得住踩过的那一脚）──────────
def test_structural_miss_is_still_filled_with_zero(monkeypatch):
    """⭐ 反向断言：键**不在**表里 ⇒ 照旧填 `0.0`，⛔ 不许抛。

    ⚠ 若本条红了，说明守卫过度（把正常的「该股当日无资金流」也当成了坏形状）
    —— 那会让整条训练通路在**正常数据**上炸掉。
    """
    _cache(monkeypatch, _mf([("999999", "2026-05-06", 1.0, 2.0)]))
    a, b = FE._fetch_real_money_flow_values(_df([("000001", "2026-05-06")]))
    assert list(a) == [0.0] and list(b) == [0.0]


def test_real_values_pass_through_unchanged(monkeypatch):
    """⭐ 反向断言：正常值原样透传（⛔ 不许被新的赋值顺序改掉）。"""
    _cache(monkeypatch, _mf([("000001", "2026-05-06", 1.5, -0.25)]))
    a, b = FE._fetch_real_money_flow_values(_df([("000001", "2026-05-06")]))
    assert a.iloc[0] == pytest.approx(1.5)
    assert b.iloc[0] == pytest.approx(-0.25)


def test_null_row_outside_df_does_not_raise(monkeypatch):
    """⭐ 反向断言：表里有 NULL 行、但**这批 df 没碰上它** ⇒ 不抛。

    ⇒ 证明报警是**按 (code,date) 命中**判的，⛔ 不是「表里只要有一个 NULL 就炸」。
    """
    _cache(monkeypatch, _mf([("000001", "2026-05-06", np.nan, 0.0),
                             ("000002", "2026-05-06", 1.0, 2.0)]))
    a, b = FE._fetch_real_money_flow_values(_df([("000002", "2026-05-06")]))
    assert a.iloc[0] == pytest.approx(1.0)


# ── ③ 喂靶：证明这条守卫**真的在干活**（准则 10）─────────────────────
def test_old_implementation_would_have_silently_written_zero(monkeypatch):
    """⭐ 拿**改动前那一版**（`fillna(0)` 无区分）喂同一份输入 ⇒ 它**不抛**、给 0.0。

    ⇒ 证明上面那些 `pytest.raises` 不是**空满足**：新旧行为**在同一条输入上不同**。
    """
    def _old(df, mf):
        merged = df[["date"]].copy()
        merged["code_str"] = df["code"].astype(str).str.zfill(6)
        merged = merged.merge(mf, left_on=["code_str", "date"],
                              right_on=["symbol", "date"], how="left")
        return merged["main_net"].fillna(0), merged["super_large"].fillna(0)

    df = _df([("000001", "2026-05-06")])
    mf = _mf([("000001", "2026-05-06", np.nan, 0.0)])
    a, b = _old(df, mf)                       # ⛔ 不抛
    assert list(a) == [0.0], "⚠ 旧版没把 NULL 静默当 0 ⇒ 本闸守的东西不存在，重挑样本"
    with pytest.raises(T.MoneyFlowInvariantError):   # ✅ 新版抛
        _cache(monkeypatch, mf)
        FE._fetch_real_money_flow_values(df)


# ── ④ `_missing` 指示器：NaN 也要算「缺」（⛔ 不只是 0）────────────────
def test_missing_indicator_counts_nan(monkeypatch):
    """⭐ `NaN == 0` 是 **False** ⇒ 只判 `== 0` 会把 NaN 标成「不缺失」。

    ⚠ 本用例的 df **自带** `main_net_ratio` 列（含 NaN）；缓存为空 ⇒
    函数走 `(None, None)` 早退、**不动**已有列，于是 NaN 会留到 `_missing` 那一步。
    """
    _cache(monkeypatch, pd.DataFrame(
        columns=["symbol", "date", "main_net", "super_large"]))
    n = 6
    df = pd.DataFrame({
        "high": np.arange(n, dtype=float) + 10.0,
        "low": np.arange(n, dtype=float) + 9.0,
        "close": np.arange(n, dtype=float) + 9.5,
        "volume": np.full(n, 1e6),
        "code": ["000001"] * n,
        "date": pd.date_range("2026-05-06", periods=n).strftime("%Y-%m-%d"),
        "main_net_ratio": [np.nan, 0.0, 1.0, -2.0, np.nan, 0.0],
    })
    out = FE.compute_money_flow_proxy(df)
    got = list(out["main_net_ratio_missing"])
    assert got == [1.0, 1.0, 0.0, 0.0, 1.0, 1.0], (
        "⛔ NaN 没被算成缺值 ⇒ 位置 0/4 应为 1.0，实测 %r" % got)
