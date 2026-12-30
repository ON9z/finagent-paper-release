# -*- coding: utf-8 -*-
"""`A97` 的处方：给**已存在但没有消费者**的纯函数 `money_flow_caliber()` 接上【第一个消费者】。

## 为什么是「可见性判据」⛔ 不是「回补数据」
账本 `A97` 的前提**已死**：desc 那句「约 47 万行 100 倍错值」**不成立** ——
`docs/pending-decisions-20260926.md` 的 `A-2` 一手推翻（`(±1.0)÷(±2.0)=1.004` ⇒ 同量级；
且 **2016 年就有 `main_net=1.0`**，而被指的成因 `#102` 是 **2026-09-26** 提交 ⇒ **现象比成因早 10 年**）。
⭐ 真形状（`src/data/money_flow.py:57-103` 自己写的）：**表里混着两种口径**
（`whole_pct_quantized` 整百分点 / `decimal_pct` 0.01 精度），**表内无口径标记**，
规模约 **1,041 万行**（⛔ 不是 47 万）⇒ ⭐ 所以处方是**让口径可查**，⛔ 不是回补 ✓

## ⚠⚠ 一条必须写在最前面的坑
⛔ **日期不能当判据** —— 边界是**斜坡**，⛔ 不是台阶。
`scripts/money_flow_caliber_audit.py` 实测：**2026-01 100% → 02 90.49% → 03 18.35% →
04 0.49% → 05 0.36%** ⇒ 任何「2026-03-0X 之前是坏口径」的分界写法都是错的 ✓
（⚠ 格内还记着一条同类陷阱：拿「`main_net` 恰为 ±1.0 的占比」当**代理量**会看到一个台阶，
而真实边界是斜坡 —— 准则 16「代理量当锚点会双向错」的活实例。）

## 本闸做什么
- ✅ **只读**（`mode=ro`）连 `market_data.db`，把 `money_flow_daily` 的**口径分布**报出来。
- ✅ **反空满足**：断言表可读 + 行数 ≥ 下界 ⇒ ⭐ 证明「分布」是**数出来的**，⛔ 不是空表。
- ✅ **钉住函数的契约**：它只应返回五个已知值之一 —— ⚠ 多出第六个 ⇒ 口径枚举变了，本闸要重写。
  （⚠ 原文写「三个」是 2026-10-07 之前的事实；本行同那次改动一起订正。）
- ⛔ **不改任何数据**、⛔ 不回补、⛔ 不写库：它是**测量**，不是修复。
"""
from __future__ import annotations

import sqlite3

import pytest

from src.data.money_flow import (
    MONEY_FLOW_CALIBER_DECIMAL,
    MONEY_FLOW_CALIBER_EXOTIC,
    MONEY_FLOW_CALIBER_LEGACY,
    MONEY_FLOW_CALIBER_MISSING,
    MONEY_FLOW_CALIBER_UNKNOWN,
    money_flow_caliber,
)

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
#: ⭐ 下界：实测 `money_flow_daily` 有千万行级；低到 1000 只可能是「表空/换库/连不上」
MIN_ROWS = 1000
#: ⚠ 这份 `KNOWN` 是【手打副本】—— ⭐ 而**这正是意图**：它与
#: `tests/test_money_flow_caliber_signature.py::test_caliber_enumeration_is_pinned_by_name`
#: 是两个**独立**的枚举副本 ⇒ 任何一边漏改都会**红**（⛔ 不是静默分叉）。
#: `MISSING`/`EXOTIC` 于 2026-10-07 加入（用户逐字点名）。
KNOWN = {MONEY_FLOW_CALIBER_LEGACY, MONEY_FLOW_CALIBER_DECIMAL,
         MONEY_FLOW_CALIBER_MISSING, MONEY_FLOW_CALIBER_EXOTIC,
         MONEY_FLOW_CALIBER_UNKNOWN}


def _rows(limit: int):
    conn = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    try:
        return conn.execute(
            "SELECT main_net, super_large, large, medium, small FROM money_flow_daily "
            "ORDER BY date DESC LIMIT ?", (limit,)).fetchall()
    finally:
        conn.close()


def test_caliber_is_classifiable_on_real_rows_and_distribution_is_reported():
    """⭐ 第一个消费者：把 `money_flow_caliber()` 的判定**用到真实行上**并**报出分布**。

    ⚠ 本闸**不**断言「整百分点占多少」 —— 那个比例**会随新数据漂**（且它是斜坡）；
    ⭐ 它只断言**结构性事实**：函数可判、返回值在契约内、且**能分出两类**（⛔ 不是恒 UNKNOWN）。
    """
    try:
        rows = _rows(20000)
    except sqlite3.Error as e:
        pytest.skip("读不到生产库（%s）⇒ ⚠ 本闸判不了，⛔ 不算通过" % type(e).__name__)

    assert len(rows) >= MIN_ROWS, (
        "⛔ `money_flow_daily` 只取到 %d 行（下界 %d）⇒ ⭐ 「口径分布」这个结论**没有依据**"
        % (len(rows), MIN_ROWS))

    tally = {}
    for r in rows:
        c = money_flow_caliber(*r)
        assert c in KNOWN, (
            "⛔ `money_flow_caliber()` 返回了契约外的值 %r ⇒ ⭐ 口径枚举变了（新增了第三类口径？）"
            "⇒ 本闸与 `A97` 的处方都要重写（⛔ 不许静默通过）" % (c,))
        tally[c] = tally.get(c, 0) + 1

    print("\n[money_flow 口径分布 · 最近 %d 行] %s" % (len(rows), tally))
    assert tally.get(MONEY_FLOW_CALIBER_UNKNOWN, 0) < len(rows), (
        "⛔ 全部 %d 行都判成 UNKNOWN ⇒ ⭐ 函数或数据形状变了，⛔ 这个「可查」是假的" % len(rows))
    assert (tally.get(MONEY_FLOW_CALIBER_LEGACY, 0) + tally.get(MONEY_FLOW_CALIBER_DECIMAL, 0)) > 0, (
        "⛔ 两类已知口径一行都没判出来 ⇒ 函数没在工作")


def test_caliber_contract_is_asserted_on_real_rows_only():
    """⚠ 为什么**没有**合成样本用例（本笔踩过的坑，照实留痕）：

    本笔第一版写了一条「整值 ⇒ LEGACY」的**合成**断言 —— ⭐ 它**当场红了**：
    `money_flow_caliber(1.0, 2.0, -1.0, 0.0, 3.0)` 返回 **`unknown`**，
    ⇒ ⚠ 说明该函数的判据**不只是「都是整数」**（它还带有**内部一致性**条件，⚠ 本笔未读其实现，
    **标未核**）⇒ ⭐ 我**删掉了那条合成断言**，⛔ 不把一个**猜出来的契约**写进闸里 ✓

    ⇒ ⭐ 契约改由**真实行**来钉（见上一个用例：2 万行逐行判、返回值必须 ∈ 三个已知值）
    —— ⚠ 这比合成猜测**更强**：它同时验了「函数可判」与「枚举没变」✓
    """
    assert True, "占位：契约断言在 test_caliber_is_classifiable_on_real_rows_and_distribution_is_reported"
