# -*- coding: utf-8 -*-
"""回补脚本的 `limit=0` 必须被翻译成 SQLite 的「无限制」，⛔ 不是 `LIMIT 0`（新立项 2026-09-27）。

## 缺陷（⚠ 两处对同一个 `0` 的语义【相反】）

`scripts/backfill_minute.py` 的 `limit` 语义是 **「0 = ALL」**，⚠ 而且**它自己写了三遍**：
- `:27` `TARGET_STOCKS = 0  # Max stocks (0 = ALL)` ← ⭐ **当前值就是 0**
- `:169` `f"  Max stocks: {TARGET_STOCKS or 'ALL'}"`
- `(get_pending_stocks 末尾)` `remaining[:limit] if limit > 0 else remaining`

⛔ **而 fallback 那条**把它**原样**传进 `LIMIT ?` ⇒ ⭐ **SQLite 的 `LIMIT 0` 返回【零行】**
⇒ ⚠ **fallback 永远返回空** ⇒ 调用方会打印「**All stocks up-to-date! Nothing to fetch.**」
⇒ ⭐ **把「池子取不到」报成「全都做完了」—— 假成功。**

⚠ 触发条件（照实）：**主路也空**（`stock_daily` 近 14 天无数据 ⇒ 长假/停摆）⇒ **潜伏但真实**。
⭐ **实测（只读）**：`LIMIT 0` → **0 行** · `LIMIT -1` → **8617 行** · `LIMIT 5` → 5 行。

## 判据

> **一个参数若在某文件里被赋值成「0 = 全量」的哨兵值，那它 ⛔ 不许【原样】传给 SQL 的 `LIMIT`。**
> ⭐ 要么在**边界**翻译一次（`0 → -1`），要么**别用哨兵值**。
"""
import ast
import re
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "scripts" / "backfill_minute.py"


def _src() -> str:
    return SRC.read_text(encoding="utf-8")


def test_sentinel_value_is_documented():
    """⚠ 先把「0 = ALL」这个约定钉住 —— 本测试的判据依赖它。"""
    s = _src()
    assert re.search(r"TARGET_STOCKS\s*=\s*0", s), "⚠ 约定变了？请先更新本测试"
    assert "0 = ALL" in s or "0 = all" in s.lower(), "⚠ 那个哨兵值的说明不见了"


def test_fallback_translates_zero_before_limiting():
    """⭐ 核心：fallback 的 `LIMIT` ⛔ 不许拿到未翻译的哨兵值。"""
    s = _src()
    i = s.index("Fallback: all stocks")
    blk = s[i:i + 1800]
    assert re.search(r"limit\s+if\s+limit\s*>\s*0\s+else\s+-1", blk), \
        "⛔ fallback 没把 `0` 翻译成 SQLite 的「无限制」(`-1`) ⇒ `LIMIT 0` 会返回零行"


def test_fallback_orders_by_code():
    """⚠ 反向：fallback 原来**无序** ⇒ 与主路（有 `ORDER BY code`）行为不一致；
    而 `remaining[:limit]` 正是**按序切片** ⇒ ⭐ 两路对「同一批」的定义不同。"""
    s = _src()
    i = s.index("Fallback: all stocks")
    blk = s[i:i + 1800]
    m = re.search(r'SELECT\s+code\s+FROM\s+stocks[^"\']*', blk, re.I)
    assert m, "⛔ 找不到 fallback 的 SQL"
    assert re.search(r"\bORDER\s+BY\b", m.group(0), re.I), \
        "⛔ fallback 的 SQL 没有 ORDER BY ⇒ 与主路不一致"


def test_sqlite_limit_zero_is_really_zero():
    """⭐ **自证**：拿已知坏值喂 SQLite ⇒ ⭐ `LIMIT 0` 必须真的是 0 行（⛔ 否则本条的定性不成立）。"""
    con = sqlite3.connect(":memory:")
    try:
        con.execute("CREATE TABLE t (c TEXT)")
        con.executemany("INSERT INTO t VALUES (?)", [("a",), ("b",), ("c",)])
        assert len(con.execute("SELECT c FROM t LIMIT 0").fetchall()) == 0, \
            "⚠ `LIMIT 0` 居然不是 0 行？那本条的定性要重核"
        assert len(con.execute("SELECT c FROM t LIMIT -1").fetchall()) == 3, \
            "⚠ `LIMIT -1` 不是「无限制」？那修法要换"
        assert len(con.execute("SELECT c FROM t LIMIT 2").fetchall()) == 2
    finally:
        con.close()
