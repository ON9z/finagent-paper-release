"""T1 修复验证：公司行动入账的内层 `BEGIN` 必须去掉（2026-09-24 用户拍板）。

## 缺陷本体（代码层实测）
`apply_corporate_actions` 里 `:274` 的 `INSERT OR IGNORE` 是 **DML** ⇒ SQLite **已开隐式事务**；
紧接着两支又 `conn.execute("BEGIN")` ⇒ `sqlite3.OperationalError: cannot start a transaction
within a transaction` ⇒ 被 `except` 接住 ⇒ **送转与分红两条支都断**，且 `ROLLBACK` 把幂等标记
一起抹掉 ⇒ **每次重跑都在同一处失败**。

## 本测试测三件（⚠ 只碰临时库，⛔ 不碰生产库）
1. **修后能入账**：送转加股 + 现金分红入账 + `corporate_actions` 落 1 行且两个 done 标记都置 1。
2. ⭐ **标记先落盘**（新语义）：让更新失败 ⇒ **标记行仍在**（`split_done=0`）⇒ 下一轮可重试。
3. ⚠ **反向**：`dry_run=True` 时**一个字节都不写**。
"""
from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from src.simulation import corporate_action as ca


def _seed(path):
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE sim_portfolios (id INTEGER PRIMARY KEY, name TEXT, cash REAL)")
    c.execute("INSERT INTO sim_portfolios VALUES (1,'main_paper',10000.0)")
    c.execute("CREATE TABLE sim_positions (portfolio_id INT, symbol TEXT, total_qty REAL,"
              " available_qty REAL, avg_cost REAL, total_dividend REAL)")
    c.execute("INSERT INTO sim_positions VALUES (1,'600519',1000.0,1000.0,100.0,0.0)")
    c.execute("CREATE TABLE sim_trades (portfolio_id INT, symbol TEXT, direction TEXT, executed_at TEXT)")
    c.commit()
    c.close()


EVENT = {"symbol": "600519", "end_date": "2026-09-01", "record_date": "2026-09-01",
         "ex_date": "2026-09-02", "pay_date": "2026-09-02",
         "cash_div": 1.0, "stk_div": 0.5}


def _run(tmp_path, monkeypatch, *, dry_run=False, break_update=False):
    db = tmp_path / "t.db"
    _seed(db)
    monkeypatch.setattr(ca, "DB", str(db))
    monkeypatch.setattr(ca, "fetch_implemented_dividends", lambda sym: [dict(EVENT)])
    monkeypatch.setattr(ca, "_first_buy_date", lambda conn, pid, sym: None)
    if break_update:
        # ⚠⚠ 2026-09-27 修（账本 `83` 的「测试缺口」）—— 原来这一行是【空操作】：
        #   `monkeypatch.setattr(ca, "sim_positions_table_name", "no_such_table", raising=False)`
        #   ⚠ 而**生产模块里根本没有 `sim_positions_table_name` 这个符号**（实测 `grep` 只在 tests/ 命中），
        #   且那句 SQL 是**硬编码字面量** `"UPDATE sim_positions ..."`（`corporate_action.py:301/:323`）
        #   ⇒ ⭐ `raising=False` 让它**静默成功、⛔ 不会让任何 UPDATE 失败** ⇒ 那半即使被调用也是【空过】。
        #   ⭐ 正确的破坏方式：**让 `UPDATE` 失败而 `SELECT` 仍成功**（⚠ 必须先 SELECT 出持仓，
        #   才能在 `:293` 把幂等标记 commit 落盘）⇒ 用 `BEFORE UPDATE` 触发器 `RAISE(ABORT)`。
        c0 = sqlite3.connect(str(db))
        c0.execute("CREATE TRIGGER _break_pos_update BEFORE UPDATE ON sim_positions "
                   "BEGIN SELECT RAISE(ABORT, '测试用：让持仓更新失败'); END")
        c0.commit()
        c0.close()
    res = ca.apply_corporate_actions("main_paper", date(2026, 9, 3), dry_run=dry_run)
    c = sqlite3.connect(str(db))
    c.row_factory = sqlite3.Row
    row = c.execute("SELECT * FROM corporate_actions").fetchone()
    cash = c.execute("SELECT cash FROM sim_portfolios WHERE id=1").fetchone()[0]
    pos = c.execute("SELECT total_qty, total_dividend FROM sim_positions WHERE symbol='600519'").fetchone()
    c.close()
    return res, dict(row) if row else None, cash, dict(pos) if pos else None


def test_applies_split_and_dividend(tmp_path, monkeypatch):
    """① 修后必须真的入账（旧代码这里会一条都不入）。"""
    res, row, cash, pos = _run(tmp_path, monkeypatch)
    assert row is not None, "corporate_actions 没有标记行 ⇒ 幂等标记没落盘"
    assert row["split_done"] == 1, f"送转未入账（split_done={row['split_done']}）"
    assert row["dividend_done"] == 1, f"分红未入账（dividend_done={row['dividend_done']}）"
    assert pos["total_qty"] == pytest.approx(1500.0), f"送转股数不对: {pos['total_qty']}"
    assert cash == pytest.approx(11000.0), f"现金分红未入账: cash={cash}"
    assert pos["total_dividend"] == pytest.approx(1000.0)
    assert len(res["applied"]) == 2, f"应报 2 笔(SPLIT+DIVIDEND)，实为 {res['applied']}"


def test_dry_run_writes_nothing(tmp_path, monkeypatch):
    """③ 反向：试跑不许写。"""
    _res, row, cash, _pos = _run(tmp_path, monkeypatch, dry_run=True)
    assert row is None, "dry_run 竟然写了 corporate_actions"
    assert cash == pytest.approx(10000.0), "dry_run 竟然改了现金"

def test_marker_survives_a_failed_update(tmp_path, monkeypatch):
    """⭐ **第 2 件（docstring 的第 2 条）**：**标记先落盘** —— 让更新失败 ⇒ 标记行仍在、
    且 `split_done=0` ⇒ ⭐ **下一轮可重试**（幂等重试语义）。

    ⚠ 这条是本文件 docstring 自称「测三件」里的**第 2 件**，而它此前【一个 test 都没有】
    （⚠ 而为它准备的 `break_update=True` 分支**从未被任何 test 调用**，且那行 monkeypatch 本身是空操作）
    —— 账本 `83` 记的就是这个缺口（2026-09-27 我复算确认后补齐）。
    """
    res, row, cash, pos = _run(tmp_path, monkeypatch, break_update=True)
    assert row is not None, "⛔ 幂等标记行没落盘 ⇒ 「标记先落盘」这条语义不成立"
    assert row["split_done"] == 0, (
        "⚠ 送转那支本应失败（UPDATE 被触发器挡下）⇒ `split_done` 必须仍是 0，"
        f"实得 {row['split_done']!r} ⇒ 要么触发器没生效、要么它在失败路径上也被置了 1")
