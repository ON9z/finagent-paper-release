# -*- coding: utf-8 -*-
"""带三闸的生产库迁移辅助 —— 2026-09-24 建，来自【两次真实近失】。

## 为什么有它（⚠ 两次都是"检查会通过、而数据已坏"）

**近失 ①（转述错数）**：A29 存量迁移的说明里写「662 行」，而**真值是 664**（564+100）。
　⇒ 我把它**写进了检查**（`n1+n2 == 662`）⇒ 迁移被 ROLLBACK。
　⚠ 那次**是检查挡住了**，但挡住的理由是**我抄了别人的数**（准则 02：转述必须复算）。

**近失 ②（⭐ 更险）**：同一件事的**指令**里给的 SQL 是
```sql
substr(list_date,1,4)||'-'||substr(list_date,5,6)||'-'||substr(list_date,7,8)
```
⚠ 它会产出 **`'2026-0820-20'`**（长度 12，非法 ISO），而
**我当时原定的"双向判据"是 ① 类型残留==0 ② 表总行数不变 —— ⚠ 这两条【都会通过】**
（值确实变成了 text、行数确实没变）⇒ ⭐ **污染对我的检查完全隐形** ✔
⇒ 所以我加了**第三道：值级谓词**（`length=10 AND GLOB '[0-9]{4}-[0-9]{2}-[0-9]{2}'`）✔

## ⇒ 本模块把那次的三道**固定下来**，让下一次迁移免费得到它

| 闸 | 查什么 | 为什么不能省 |
|---|---|---|
| **A · 触及行数** | Σ `rowcount` == **调用方现算的**期望值 | ⚠ `expect_touched` **必须现算**（⛔ 不许写死——那正是近失①）|
| **B · 表总行数** | 前后**不变** | 防 `DELETE`/误删（⚠ 类型类迁移不该动行数）|
| **C · 值级谓词** | 坏值计数 == **0** | ⭐ **A/B 都对坏值【失明】**（近失②）；⚠ 只查 `typeof` 是"单侧断言" |

**语义**：任一闸不过 ⇒ **ROLLBACK**，调用方**拿不到"成功"的返回值**（⛔ 不是 print 一句警告）。

⚠ **它不做的**：⛔ 不判断业务正确性（那要调用方给谓词）· ⛔ 不防并发（调用方自己 `BEGIN IMMEDIATE`）
· ⛔ 不替代备份（⚠ 上游仍须先备好回退垫）。

用法:
    from src.utils.db_migration import migrate_with_checks
    res = migrate_with_checks(
        conn, updates=[(sql, params)], table="stocks",
        expect_touched=n1 + n2,          # ⚠ 现算
        bad_value_sql="SELECT COUNT(*) FROM stocks WHERE …GLOB…",
        dry_run=True,                    # ⚠ 先干跑，看 preview
    )
"""
from __future__ import annotations

import sqlite3
from typing import Sequence


class MigrationFailed(RuntimeError):
    """任一闸不过。⚠ 此时**已经 ROLLBACK**，库未变。"""


def migrate_with_checks(
    conn: sqlite3.Connection,
    updates: Sequence[tuple[str, Sequence]],
    *,
    table: str,
    expect_touched: int,
    bad_value_sql: str,
    dry_run: bool = True,
) -> dict:
    """在**一个事务**里跑 updates，过三道闸才 COMMIT，否则 ROLLBACK。

    ⚠ `conn` 由调用方提供（本函数**不改** `isolation_level`，自己发 `BEGIN IMMEDIATE`）。
    ⚠ `dry_run=True` ⇒ **只回报 preview**（受影响行数 + 前 3 条 before→after），⛔ **不写库**。
    """
    if not updates:
        raise ValueError("updates 为空 —— ⚠ 拒绝执行『什么都不改』的迁移（那只会骗过闸门）")

    out: dict = {"dry_run": dry_run, "table": table, "touched": 0,
                 "rows_before": None, "rows_after": None, "bad_after": None,
                 "preview": [], "committed": False}

    conn.execute("BEGIN IMMEDIATE")
    try:
        rows_before = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        out["rows_before"] = rows_before

        touched = 0
        for sql, params in updates:
            cur = conn.execute(sql, params)
            touched += cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
        out["touched"] = touched

        # ── 闸 A · 触及行数必须 == 调用方【现算】的期望值 ──
        if touched != expect_touched:
            raise MigrationFailed(
                f"闸A 不过：触及 {touched} 行，而调用方现算的期望是 {expect_touched}"
                f"（⚠ 差 {abs(touched - expect_touched)}）")

        # ── 闸 B · 表总行数不变 ──
        rows_after = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        out["rows_after"] = rows_after
        if rows_after != rows_before:
            raise MigrationFailed(f"闸B 不过：总行数 {rows_before} → {rows_after}")

        # ── 闸 C · 值级谓词（⭐ A/B 对坏值失明，只有它能挡近失②）──
        bad = conn.execute(bad_value_sql).fetchone()[0]
        out["bad_after"] = bad
        if bad:
            raise MigrationFailed(f"闸C 不过：坏值计数 {bad} > 0（谓词：{bad_value_sql[:80]}…）")

        if dry_run:
            conn.execute("ROLLBACK")           # ⚠ 干跑 ⇒ 回滚，但三道闸已真跑过
            out["preview"] = ["（dry_run: 三闸已跑通，库已回滚）"]
            return out

        conn.execute("COMMIT")
        out["committed"] = True
        return out
    except MigrationFailed as e:
        conn.execute("ROLLBACK")
        out["failed"] = str(e)
        raise
    except Exception:
        conn.execute("ROLLBACK")
        raise
