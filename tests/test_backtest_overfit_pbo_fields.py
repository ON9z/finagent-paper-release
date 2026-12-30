# -*- coding: utf-8 -*-
"""A53①：`Prob[OOS<0]` 是**具名量**（`pbo_single.prob_oos_neg`），⛔ 不是「1 减」现推。

## 为什么需要这个文件
`docs/audit-staleness-20260925/SUBPART-OUT-1.md` 逐字：「「Prob[OOS<0] = 1 − oos_pos_frac」
在现有产物里可直接读出」—— ⚠ **这句话在边界上不成立**：`oos_pos_frac` 的补集是
`Prob[OOS<=0]`，而 `Prob[OOS<0]` 严格小于 0。两者只在「有路径 OOS 均值恰为 0」时分叉，
⭐ 而那一分叉**正是** `pbo` 第一条子句（`oos_mean <= 0`）的边界。

## 夹具怎么造的（⚠ 全部确定性，⛔ 不靠手算 CPCV 路径）
- **全零块**：`v = [1,-1]×30`、`n=60`、`embargo=0` ⇒ 每个 10 观测块的和恰为 0
  ⇒ **每条路径 `oos_mean == 0.0`**。这是**已知会分叉**的样本：
  `1 - oos_pos_frac = 1`，而 `Prob[OOS<0] = 0` ⇒ ⛔ 旧读法在这里**答错**。
- **严格正**：`v = arange(60)` ⇒ 所有路径 `oos_mean > 0` ⇒ 两个占比都是 0。
- **严格负**：`v = -arange(60)` ⇒ 所有路径 `oos_mean < 0` ⇒ 两个占比都是 1。

⛔ 本文件不碰 `pbo` 的判决语义（软闸、不 fail）；它只锁**三个占比各自的名字与边界**。
"""
from __future__ import annotations

import numpy as np

from src.agent import backtest_overfit as bo


def _res(v):
    r = bo.pbo_single(np.asarray(v, dtype=float), embargo=0)
    assert r is not None, "样本长度 60 应满足 min_n=60"
    return r


def test_prob_oos_neg_is_named_and_present():
    """⭐ 量必须**具名存在**（⚠ `res.get(...) is None` 与「没这个键」不可区分 ⇒ 直接查键）。"""
    r = _res(np.arange(60, dtype=float))
    assert "prob_oos_neg" in r, "A53① 要的显式量不存在"
    assert "prob_oos_nonpos" in r
    assert r["prob_oos_neg"] is not None


def test_strict_positive_all_zero_fractions():
    r = _res(np.arange(60, dtype=float))
    assert r["prob_oos_neg"] == 0.0
    assert r["prob_oos_nonpos"] == 0.0
    assert r["oos_pos_frac"] == 1.0
    assert r["pbo"] == 0.0


def test_strict_negative_all_one_fractions():
    r = _res(-np.arange(60, dtype=float))
    assert r["prob_oos_neg"] == 1.0
    assert r["prob_oos_nonpos"] == 1.0
    assert r["oos_pos_frac"] == 0.0
    assert r["pbo"] == 1.0


def test_zero_mean_paths_separate_lt0_from_le0():
    """⭐⭐ 已知会分叉的样本：`oos_mean == 0` 的路径。

    ⛔ 这里若用 `1 - oos_pos_frac` 读 `Prob[OOS<0]` ⇒ 得到 **1**（错）；
    ⭐ 具名量的答案是 **0**。⚠ 同时 `pbo` 仍是 1 —— 因为它的第一条子句是 `<=0`。
    """
    r = _res(np.tile([1.0, -1.0], 30))
    assert r["n_paths"] == 15, r["n_paths"]  # C(6,2)
    assert r["oos_pos_frac"] == 0.0
    assert 1.0 - r["oos_pos_frac"] == 1.0          # 旧读法
    assert r["prob_oos_neg"] == 0.0                 # ⭐ 具名量（严格 <0）
    assert r["prob_oos_nonpos"] == 1.0              # pbo 第一条子句的同界量
    assert r["prob_oos_nonpos"] == 1.0 - r["oos_pos_frac"]
    assert r["pbo"] == 1.0                          # 并集仍命中（<=0）


def test_all_three_fixtures_agree_on_the_nonpos_identity():
    """`prob_oos_nonpos` 必须**恒等于** `1 - oos_pos_frac`（⚠ 三个夹具都查，⛔ 不是抽一个）。"""
    for v in (np.arange(60, dtype=float),
              -np.arange(60, dtype=float),
              np.tile([1.0, -1.0], 30)):
        r = _res(v)
        assert r["prob_oos_nonpos"] == 1.0 - r["oos_pos_frac"], v[:3]
