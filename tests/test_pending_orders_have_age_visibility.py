# -*- coding: utf-8 -*-
"""`52` 的**可见性**闸：把「跨日挂单会不会堆积」从【没有对象所以看不见】变成【会报出来】。

## 为什么是闸，⛔ 不是「加过期策略」
账本 `52` 的修法逐字是「**有年龄上限的保留策略**，⛔ 不是一刀切作废」 ——
⚠ 而它的**判据今天是【空满足】**：`pending_orders` 里 `status='pending'` 的**行数是 0**
（实测 `cancelled 68 / filled 81`）⇒ ⭐ **任何「作废策略」今天都没有对象可作用**，
⛔ 写它 = 往交易链路加一条**验证不了**的机制（⚠ 那正是本仓最防的「看起来在工作、实际从不约束」）。

⭐ 而且 `src/simulation/async_orders.py` 的模块 docstring **自己声明了三项重构**
（动态限价 / 分批入场 / 信号后验证）⇒ ⭐ **跨日 pending 是【设计】**，
⛔ 所以「一刀切作废」从一开始就不该是候选。

## 本闸做什么
- ✅ **只读**（`mode=ro`）连 `market_data.db`，跑 `52` 格内那条判据：
  `SELECT COUNT(*) FROM pending_orders WHERE status='pending' AND created_at < datetime('now','-1 day')`
- ✅ **它红了只说明一件事**：出现了**挂超过一天仍 pending** 的单子 ⇒ 那时才轮到
  「有年龄上限的保留策略」上桌（⚠ 而**那时**它就有对象可验了）✓
- ✅ **反空满足**：断言「表读得到」+「查询返回整数」+ 断言**这张表确实有历史行**
  （`cancelled`/`filled` 非零）⇒ ⭐ 证明「0 个超期」是**数出来的**，⛔ 不是「表没了/连不上」✓

⚠ 它**不改任何行为**、⛔ 不取消任何单、⛔ 不写库；它是**测量**，不是机制。
"""
from __future__ import annotations

import sqlite3

import pytest

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
#: ⭐ 下界：`pending_orders` 历史行数（实测 cancelled 68 + filled 81 = 149）
#: ⚠ 低于它 ⇒ 「0 个超期」这个结论**没有依据**（表空/换库/连不上都会让它为 0）
MIN_HISTORY_ROWS = 50


def _ro():
    return sqlite3.connect("file:%s?mode=ro" % DB, uri=True)


def test_pending_orders_table_is_readable_and_has_history():
    """⭐ 反空满足：先证明【表在、有历史行】—— ⛔ 否则「0 个超期」毫无意义。"""
    try:
        conn = _ro()
    except sqlite3.Error as e:
        pytest.skip("读不到生产库（%s）⇒ ⚠ 本闸判不了，⛔ 不算通过" % type(e).__name__)
    try:
        n = conn.execute("SELECT COUNT(*) FROM pending_orders").fetchone()[0]
    except sqlite3.Error as e:
        pytest.fail("pending_orders 读不到：%s ⇒ ⭐ 表名/库变了，本闸要重写（⛔ 不许静默通过）" % e)
    finally:
        conn.close()
    assert n >= MIN_HISTORY_ROWS, (
        "⛔ `pending_orders` 只有 %d 行（下界 %d）⇒ ⭐ 「没有超期挂单」这个结论**没有依据**："
        "表空/换库/连不上都会得到同一个 0" % (n, MIN_HISTORY_ROWS))


def test_no_pending_order_is_older_than_one_day():
    """⭐ `52` 格内那条判据本体 —— 它红了，才轮到「有年龄上限的保留策略」上桌。

    ⚠ 今天它**应当**绿（实测 `pending` = 0 行）；⭐ 而它红了**不是**「本闸坏了」：
    那正是 `52` 说的那个隐患**第一次有了对象** ⇒ ⭐ 届时按 `52` 的修法上「有年龄上限的保留策略」，
    ⛔ 不是一刀切作废（模块 docstring 声明跨日 pending 是设计）✓
    """
    try:
        conn = _ro()
    except sqlite3.Error as e:
        pytest.skip("读不到生产库（%s）⇒ ⚠ 本闸判不了，⛔ 不算通过" % type(e).__name__)
    try:
        rows = conn.execute(
            "SELECT id, symbol, portfolio, created_at FROM pending_orders "
            "WHERE status='pending' AND created_at < datetime('now','-1 day') "
            "ORDER BY created_at LIMIT 20").fetchall()
    except sqlite3.Error as e:
        pytest.fail("判据跑不起来：%s ⇒ ⭐ schema 变了，本闸要重写（⛔ 不许静默通过）" % e)
    finally:
        conn.close()

    assert not rows, (
        "⛔ 有 %d 笔挂单**超过一天仍是 pending**（⚠ 只列前 20）：\n  %s\n"
        "⇒ ⭐ `52` 的隐患**第一次有了对象** ⇒ 现在轮到「**有年龄上限的保留策略**」上桌"
        "（⛔ 不是一刀切作废 —— 见 `async_orders` 的 docstring：跨日 pending 是设计）✓"
        % (len(rows), "\n  ".join("%s %s %s %s" % r for r in rows)))
