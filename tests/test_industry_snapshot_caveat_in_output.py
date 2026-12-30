# -*- coding: utf-8 -*-
"""行业中性化的【非 PIT】告警必须出现在**回测输出里**（账本 `#112` / `#148`）。

## 这两条是同一对象的两条断言 —— 必须一起办

账本与 `APPLY-G6` 都逐字说 `#112` 与 `#148` 是**同一对象的两条断言**
⇒ ⛔ **只闭其一 = 假收口**。本文件同时服务两条。

## 缺陷（一手核过）

`src/agent/factor_backtester.py::_load_industry` 逐字：

    SELECT code, industry_sw_l1 FROM stocks

⇒ ⭐ **当前快照，无 PIT**：`stocks` 无生效日列、全库无行业历史表
（实测唯一含 industry 的表是 `sector_performances`，那是**业绩**表，⛔ 不是**分类历史**）。
而 `DEFAULT_NEUTRALIZE = "sector,size"` ⇒ ⭐ **它喂的是【每一个因子】的中性化**。

## ⛔ 本文件**不**主张「泄漏量化了危害」

⭐ 泄漏的**方向与量级我没核** ⇒ 本文件只锁两件**能证的**：
  ① 输出里**必须**出现这条告警（否则它只活在消费方的 docstring 里，决策者看不到）；
  ② 告警里的占比是**真算出来的**（⛔ 不是写死的数）。

## ⚠ 为什么是 note（信息项）而不是 FAIL

与既有裁决一致（记忆 `finagent-factor-backtester-audit-neutralize` 逐字
「**中性化当报告项不当硬闸** …… 只报告不硬改判决」）⇒ ⭐ 正确动作是**让它可见**。
⭐ 判据是否恒真的自问：**「这个检查在什么输入下会为假？」** ⇒ 见
`test_no_industry_column_means_no_caveat`（没有 industry 列时必须**不出**这条 note）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.agent import factor_backtester as fb


def _panel(with_industry: bool, unknown_frac: float) -> pd.DataFrame:
    n = 1000
    codes = [f"{i:06d}" for i in range(n)]
    rng = np.random.RandomState(0)
    k = int(n * unknown_frac)
    ind = ["机械设备"] * n
    for i in range(k):
        ind[i] = "未知"
    df = pd.DataFrame({
        "code": codes,
        "date": pd.to_datetime(["2024-01-02"] * n),
        "f": rng.randn(n),
        "close": rng.rand(n) * 10 + 5,
        "open": rng.rand(n) * 10 + 5,
        "delist": pd.to_datetime(["2099-01-01"] * n),
    })
    if with_industry:
        df["industry"] = ind
    return df


def _notes(df) -> list[str]:
    out = fb._data_contract(df, since="2024-01-01")
    return out["notes"]


# ── ① ⭐ 有 industry 列 ⇒ 输出里必须出现非 PIT 告警 ────────────────────
def test_caveat_appears_in_output():
    ns = _notes(_panel(True, 0.4))
    hit = [x for x in ns if "无 PIT" in x]
    assert hit, "⛔ 非 PIT 告警没有进回测输出 —— 它只活在 docstring 里：%r" % ns
    assert "当前快照" in hit[0]


# ── ② ⭐ 占比是【真算的】，不是写死的数 ────────────────────────────────
@pytest.mark.parametrize("frac", [0.1, 0.6])
def test_ratio_is_actually_measured(frac):
    ns = _notes(_panel(True, frac))
    hit = [x for x in ns if "无 PIT" in x][0]
    assert f"{frac:.1%}" in hit, "⛔ 占比不是真算的：%r" % hit


# ── ③ ⭐ 判据的【放松方向】：没有 industry 列 ⇒ ⛔ 不许出这条 note ──────
def test_no_industry_column_means_no_caveat():
    """⚠ 「这个检查在什么输入下会为假？」

    `_data_contract` 会被**没有 industry 列**的调用方用到（该列的挂载点在
    数据装配处，不在本函数里）⇒ ⭐ 那种情况下**不应**声称「行业中性化用了快照」，
    因为根本没有行业中性化。⇒ 没有这一条，① 就可能是**恒真**的。
    """
    ns = _notes(_panel(False, 0.0))
    assert not [x for x in ns if "无 PIT" in x], (
        "⛔ 没有 industry 列却报了行业中性化告警：%r" % ns)


# ── ④ ⭐ 「未知」高占比必须**额外**说清它的后果 ──────────────────────
def test_high_unknown_bucket_explains_the_consequence():
    """⭐ 「未知」是一个**正常组**参与去均值（`fillna("未知")`），
    ⚠ 而它是 3,414/8,617 只彼此无关的股票 ⇒ 对该桶的「行业中性」接近于全市场去均值。
    ⚠ 既有守卫 `industry_top_missing_rate` **测不到这一层**（它测的是「缺失股中」的集中度）。
    """
    hit = [x for x in _notes(_panel(True, 0.5)) if "无 PIT" in x][0]
    assert "全市场去均值" in hit, "⛔ 高「未知」占比的后果没说清：%r" % hit


# ── ⑤ 反向：低占比时⛔ 不要画蛇添足地说「接近全市场去均值」────────────
def test_low_unknown_bucket_does_not_overclaim():
    hit = [x for x in _notes(_panel(True, 0.05)) if "无 PIT" in x][0]
    assert "全市场去均值" not in hit, "⛔ 低占比却夸大成全市场去均值：%r" % hit
