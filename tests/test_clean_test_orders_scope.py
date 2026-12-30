# -*- coding: utf-8 -*-
"""`clean_test_orders.py` 的**账户判别**回归锁（账本 `#65`）。

## 为什么有它

该脚本原版逐字是 `DELETE FROM pending_orders WHERE status='pending'` ——
⭐ **无账户判别 + 默认直接执行 + 只 print 总行数**（⇒ 事后无法归因）。
它唯一的自律闸 `FINAGENT_SCHEDULED=1` 只挡「被调度触发」，⛔ **挡不住人工直跑**
（`AUDIT_BRIEF.md` §8 D9③：**单向守卫**）。

⚠⚠ **为什么不能靠「生产库行数没变」来验**：现在生产库里 `status='pending'` **恰好 0 行**
⇒ `before == after == 0` **恒成立，即使真的跑了 DELETE 也成立** —— ⭐ **那是空满足**。
⇒ 所以本测试**自建一个库、放真行进去**，再断言「目标账户被删、另一个账户原样」。

## 双向夹逼（缺一不可）

1. **不删**：`--portfolio X` **不加 `--apply`** ⇒ 两账户的行数**都不变**
2. **删得准**：`--portfolio X --apply` ⇒ **只有 X 的 pending 行没了**，⛔ **Y 的行必须还在**
3. **拒裸跑**：不带 `--portfolio` ⇒ `argparse` 抛 `SystemExit`，⛔ 一行都不删

⭐ **已知坏版本会红**：把 `AND portfolio=?` 去掉 ⇒ 断言 2 立刻红（Y 的行被删了）。
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load_mod():
    spec = importlib.util.spec_from_file_location("_cto", ROOT / "clean_test_orders.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture()
def mod(tmp_path, monkeypatch):
    m = _load_mod()
    db = tmp_path / "t.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE pending_orders (portfolio TEXT, status TEXT, code TEXT)")
    c.executemany(
        "INSERT INTO pending_orders VALUES (?,?,?)",
        [("main_paper", "pending", "600000"), ("main_paper", "pending", "000001"),
         ("portfolio_2", "pending", "600519"),
         ("main_paper", "filled", "300438"),          # ⚠ 非 pending ⇒ 任何情况下都该留
         ("portfolio_2", "cancelled", "601318")],
    )
    c.commit()
    c.close()
    monkeypatch.setattr(m, "DB", str(db))
    monkeypatch.delenv("FINAGENT_SCHEDULED", raising=False)
    m._db = str(db)
    return m


def _pending(db, pf):
    c = sqlite3.connect(db)
    n = c.execute("SELECT COUNT(*) FROM pending_orders WHERE status='pending' AND portfolio=?",
                  (pf,)).fetchone()[0]
    c.close()
    return n


def _run(mod, argv, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["clean_test_orders.py"] + argv)
    return mod.main()


def test_dry_run_deletes_nothing(mod, monkeypatch):
    """① 不加 --apply ⇒ ⛔ 一行都不许少。"""
    assert _pending(mod._db, "main_paper") == 2
    assert _pending(mod._db, "portfolio_2") == 1
    rc = _run(mod, ["--portfolio", "main_paper"], monkeypatch)
    assert rc == 0
    assert _pending(mod._db, "main_paper") == 2, "⛔ dry-run 把 main_paper 的行删了"
    assert _pending(mod._db, "portfolio_2") == 1, "⛔ dry-run 把 portfolio_2 的行删了"


def test_apply_is_account_scoped(mod, monkeypatch):
    """② --apply ⇒ 只删目标账户；⭐ 另一个账户必须【原样】。"""
    rc = _run(mod, ["--portfolio", "main_paper", "--apply"], monkeypatch)
    assert rc == 0
    assert _pending(mod._db, "main_paper") == 0, "目标账户的 pending 没被删干净"
    assert _pending(mod._db, "portfolio_2") == 1, \
        "⛔⛔ 另一个账户的行被删了 —— 这正是原版脚枪的形态（WHERE 无账户判别）"


def test_non_pending_rows_survive(mod, monkeypatch):
    """③ status != 'pending' 的行，任何情况下都不该被这条路径碰到。

    ⚠ 删完 main_paper 的 2 行后，剩下的应是：
       portfolio_2/pending（⛔ 别漏它 —— 我第一版就漏了，测试当场抓住了）· filled · cancelled
    """
    _run(mod, ["--portfolio", "main_paper", "--apply"], monkeypatch)
    c = sqlite3.connect(mod._db)
    left = c.execute("SELECT status, COUNT(*) FROM pending_orders GROUP BY status").fetchall()
    c.close()
    assert dict(left) == {"pending": 1, "filled": 1, "cancelled": 1}, "行数不对: %r" % (left,)


def test_bare_run_is_refused(mod, monkeypatch):
    """④ 不带 --portfolio ⇒ 必须被拒（⛔ 本脚本不再支持「无判别地删全库」）。"""
    with pytest.raises(SystemExit):
        _run(mod, [], monkeypatch)
    assert _pending(mod._db, "main_paper") == 2, "⛔ 被拒的那次竟然删了行"
    assert _pending(mod._db, "portfolio_2") == 1, "⛔ 被拒的那次竟然删了行"


def test_scheduled_gate_still_blocks(mod, monkeypatch):
    """⑤ 原有的 FINAGENT_SCHEDULED 闸必须【保留】—— ⛔ 别因为它不够就删掉它。"""
    monkeypatch.setenv("FINAGENT_SCHEDULED", "1")
    with pytest.raises(SystemExit):
        _run(mod, ["--portfolio", "main_paper", "--apply"], monkeypatch)
    assert _pending(mod._db, "main_paper") == 2
