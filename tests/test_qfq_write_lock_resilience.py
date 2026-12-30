# -*- coding: utf-8 -*-
"""`W29` 修法 (a) 的**喂靶自证**：锁异常不再中止整轮。

## 为什么是这个形状

本文件 `:106` 的注释**自己写着**被修的那个缺陷：「`executemany` 直接抛 `database is locked`
并**中止整轮**」。实测后果：`stock_daily_qfq` 在 09-22/23/24 各缺 ~4,650 行。

⚠ 两条边界（本项目准则）：
1. **自证不得碰生产** ⇒ 全程在**临时库**上，且用脚本**自己的 `init_table()`** 建表
   （⛔ 不自己写一份 schema —— 那正是本项目「fixture 自建全列表 ⇒ 迁移零覆盖」的坑）。
2. **双向夹逼** ⇒ 不能只证「锁住了也不崩」；还要证「**非锁类异常仍然抛**」
   （⛔ 否则这个修法就是把真 bug 一起吞掉）。另证「锁放开后能正常写入」
   —— 那一条同时证明我推出来的那个连锁：**失败后必须 `rollback()`**，
   否则后续写会以「cannot start a transaction within a transaction」继续失败。
"""
import pathlib
import sqlite3
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import backfill_qfq_daily as B  # noqa: E402  （⚠ 模块级零网络：get_qfq_daily 是函数内导入）

ROWS = [("X1", "2026-09-22", 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0)]


def _temp_db(tmp_path, monkeypatch):
    """临时库 + 用【脚本自己】的 init_table() 建表（防 fixture 与真 schema 漂移）。"""
    p = tmp_path / "t.db"
    monkeypatch.setattr(B, "DB", str(p))
    B.init_table()
    return p


def test_lock_conflict_does_not_abort(tmp_path, monkeypatch):
    """① 锁竞争 ⇒ 重试 4 次后**跳过该块**（返回 0 + 记进 failed），⛔ **不抛、不中止**。"""
    p = _temp_db(tmp_path, monkeypatch)
    holder = sqlite3.connect(str(p))
    holder.execute("BEGIN IMMEDIATE")            # 攥住写锁
    conn = sqlite3.connect(str(p), timeout=0.1)  # 短超时 ⇒ 快速失败而不是长等
    failed = []
    try:
        got = B.write_chunk_retry(conn, ROWS, "X1", "2026-09-22", "2026-09-23",
                                  failed, _sleep=lambda s: None)
        assert got == 0, "锁竞争时应返回 0（跳过本块），实际 %r" % got
        assert failed == ["X1"], "被跳过的票必须记进 failed（可见，不静默）: %r" % failed
    finally:
        conn.close()
        holder.rollback()
        holder.close()


def test_write_succeeds_after_lock_released(tmp_path, monkeypatch):
    """② 锁放开后必须能正常写入 —— 同时证明**失败后 `rollback()` 留了干净状态**。

    ⚠ 这一条是针对我推出来的那条连锁：失败的事务若留在连接上，
    后续写会以「cannot start a transaction within a transaction」继续失败
    ⇒ 一次中断变永久中断。
    """
    p = _temp_db(tmp_path, monkeypatch)
    holder = sqlite3.connect(str(p))
    holder.execute("BEGIN IMMEDIATE")
    conn = sqlite3.connect(str(p), timeout=0.1)
    failed = []
    assert B.write_chunk_retry(conn, ROWS, "X1", "a", "b", failed, _sleep=lambda s: None) == 0
    holder.rollback()                             # 放开锁
    holder.close()
    # ⭐ 同一条 conn 继续用（模拟真实循环里下一块/下一只票）
    got = B.write_chunk_retry(conn, ROWS, "X1", "a", "b", failed, _sleep=lambda s: None)
    assert got == 1, "锁放开后应真写入 1 行，实际 %r ⇒ 连接状态可能没清干净" % got
    n = conn.execute("SELECT COUNT(*) FROM stock_daily_qfq").fetchone()[0]
    assert n == 1, "库里应有 1 行，实际 %d" % n
    conn.close()


def test_non_lock_error_still_raises(tmp_path, monkeypatch):
    """③ **双向夹逼**：非锁类的 `OperationalError`（表不存在）**必须照抛** ——
    ⛔ 修法的意图是「锁不杀整轮」，**不是**「什么错都吞」。
    """
    p = _temp_db(tmp_path, monkeypatch)
    conn = sqlite3.connect(str(p))
    conn.execute("DROP TABLE stock_daily_qfq")    # 造一个【非锁】的 OperationalError
    with pytest.raises(sqlite3.OperationalError) as ei:
        B.write_chunk_retry(conn, ROWS, "X1", "a", "b", [], _sleep=lambda s: None)
    assert "locked" not in str(ei.value).lower() and "busy" not in str(ei.value).lower()
    conn.close()


def test_preexisting_behavior_the_scenario_is_real(tmp_path, monkeypatch):
    """④ 反证：**裸** `executemany` 在同一把锁下确实会抛 ——
    证明①③测的场景不是造出来的空气（⛔ 否则「喂靶」没有靶）。
    """
    p = _temp_db(tmp_path, monkeypatch)
    holder = sqlite3.connect(str(p))
    holder.execute("BEGIN IMMEDIATE")
    conn = sqlite3.connect(str(p), timeout=0.1)
    with pytest.raises(sqlite3.OperationalError) as ei:
        conn.executemany(
            "INSERT OR IGNORE INTO stock_daily_qfq "
            "(code,date,open,high,low,close,pre_close,volume,amount,change_pct,turnover) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)", ROWS)
    assert "locked" in str(ei.value).lower() or "busy" in str(ei.value).lower(), (
        "期望是锁类错误，实际: %r" % str(ei.value))
    conn.close()
    holder.rollback()
    holder.close()
