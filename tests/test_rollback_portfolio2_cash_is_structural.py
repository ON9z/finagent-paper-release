# -*- coding: utf-8 -*-
"""`scripts/rollback_portfolio2_cash.py` —— **先证它在副本上是对的，再让它碰生产**。

## 为什么单写这个测试（⚠ 这是 2026-09-26 那次事故的直接教训）

上次事故的根因不是"手滑"，是**流程**：我把库路径**硬编码在函数体内** ⇒
`monkeypatch` 完全无效 ⇒ 我以为在测副本，**实际连的是生产库**，跑了 3 次。

⇒ ⭐ 所以本文件钉两件：
1. **`DB` 必须是【模块级常量】** ⇒ 可注入 ⇒ **能在副本上验**（⛔ 不是在函数体内）；
2. ⭐ **可在副本上验的东西，⛔ 不许直接在生产上试** —— 本文件**从不连生产库**。

## 它验什么（⚠ 每条都在**临时副本**上）

① dry-run ⛔ 一行都不改
② `--apply` ⭐ 恰好改 1 行、且值到位
③ ⭐⭐ **再跑一次什么都不做** —— 这是「结构性幂等」的自证
   （⚠ 不是"靠人记得别跑第二遍"，而是**前置断言 ① 必然不成立**）
④ ⚠ **目标值不在权威源里 ⇒ 拒绝执行**（⛔ 脚本不猜）
⑤ ⚠ **当前值不是 `EXPECT_BEFORE` ⇒ 拒绝执行**（⭐ 同 ③，但用【别的】输入驱动）
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_SCRIPT = _ROOT / "scripts" / "rollback_portfolio2_cash.py"


def _load():
    spec = importlib.util.spec_from_file_location("rbp2", _SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)          # ⚠ 只 import，⛔ 不调 main
    return m


@pytest.fixture
def mod(tmp_path, monkeypatch):
    """⭐ 把 `DB` 指向**临时副本** —— ⭐ 这正是「模块级常量」换来的可测性。"""
    m = _load()
    db = tmp_path / "copy.db"
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE sim_portfolios (id INTEGER PRIMARY KEY, name TEXT, initial_capital REAL, cash REAL)")
    c.execute("CREATE TABLE sim_daily_snapshots (id INTEGER PRIMARY KEY, portfolio_id INTEGER, date TEXT, "
              "total_value REAL, cash REAL, positions_value REAL, cumulative_pnl REAL)")
    c.execute("INSERT INTO sim_portfolios VALUES (1,'main_paper',50000.0,46651.96)")
    c.execute("INSERT INTO sim_portfolios VALUES (2,'portfolio_2',500000.0,?)", (m.EXPECT_BEFORE,))
    for d in ("2026-09-23", "2026-09-24"):
        c.execute("INSERT INTO sim_daily_snapshots (portfolio_id,date,total_value,cash,positions_value,cumulative_pnl)"
                  " VALUES (2,?,?,?,0.0,9954.59)", (d, m.EXPECT_AFTER, m.EXPECT_AFTER))
    c.commit(); c.close()
    monkeypatch.setattr(m, "DB", str(db))
    return m, db


def _cash(db):
    c = sqlite3.connect(str(db)); v = c.execute("SELECT cash FROM sim_portfolios WHERE id=2").fetchone()[0]; c.close()
    return v


# ── ⓪ ⚠ 前置：这条脚本【可注入】才谈得上下面全部 ─────────────────────────
def test_db_is_a_module_level_constant_not_hardcoded_in_the_function():
    """⚠⚠ 本仓 `HANDOFF §1 第 12 条` 逐字：「读**模块级常量**⇒那些注入手段有效 ✓；
    ⛔ **硬编码** ⇒ ⚠ **一律无效**」。⭐ 上次事故正是后者。

    ⚠ 判据是**形状**（`DB` 在模块顶层、且 `main` 读它）—— ⛔ 挡不住"换个名字再硬编码"。
    """
    import ast
    src = _SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(src)
    top = {t.id for n in tree.body if isinstance(n, ast.Assign)
           for t in n.targets if isinstance(t, ast.Name)}
    assert "DB" in top, "⛔ `DB` 不在模块顶层 ⇒ 不可注入 ⇒ 本测试全部不成立（且正是上次事故的形状）"
    # ⚠ 反向：函数体内【不许】再出现一个字面量路径
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name == "main":
            for s in ast.walk(n):
                if isinstance(s, ast.Constant) and isinstance(s.value, str) \
                   and ".db" in s.value.lower() and "\\\\" in s.value:
                    raise AssertionError("⛔ `main` 里出现了字面量库路径 %r ⇒ 注入会失效" % s.value)


# ── ① dry-run ⛔ 一行都不改 ────────────────────────────────────────────
def test_dry_run_changes_nothing(mod):
    m, db = mod
    before = _cash(db)
    assert m.main([]) == 0
    assert _cash(db) == before, "⛔ dry-run 改了库"


# ── ② --apply 恰好改 1 行、值到位 ──────────────────────────────────────
def test_apply_moves_the_value(mod):
    m, db = mod
    assert m.main(["--apply"]) == 0
    assert _cash(db) == m.EXPECT_AFTER, "⛔ 回滚后值不对"


# ── ③ ⭐⭐ 结构性幂等：再跑一次什么都不做（本文件最要紧的一条）──────────
def test_second_run_is_a_no_op_and_does_not_touch_cash(mod):
    m, db = mod
    m.main(["--apply"])
    v1 = _cash(db)
    assert m.main(["--apply"]) == 0
    assert _cash(db) == v1, "⛔⛔ 第二次跑又动了现金 ⇒ 没有结构性幂等（那正是 #64 的脚枪形状）"


# ── ④ ⚠ 目标值不在权威源里 ⇒ 拒绝执行（⛔ 脚本不猜）──────────────────────
def test_refuses_when_authority_disagrees(mod):
    m, db = mod
    c = sqlite3.connect(str(db))
    c.execute("UPDATE sim_daily_snapshots SET cash=1.0, total_value=1.0")   # ⚠ 权威源被改坏
    c.commit(); c.close()
    before = _cash(db)
    assert m.main(["--apply"]) == 0
    assert _cash(db) == before, "⛔ 权威源不支持目标值，却还是改了库"


# ── ⑤ ⚠ 当前值不是 EXPECT_BEFORE ⇒ 拒绝（用【别的】输入驱动同一条断言）──
def test_refuses_when_current_value_is_unexpected(mod):
    m, db = mod
    c = sqlite3.connect(str(db))
    c.execute("UPDATE sim_portfolios SET cash=123.0 WHERE id=2")            # ⚠ 有别人动过
    c.commit(); c.close()
    assert m.main(["--apply"]) == 0
    assert _cash(db) == 123.0, "⛔ 当前值出乎意料，却还是改了库 ⇒ 会静默覆盖别人的改动"


# ── ⑥ ⚠ 边界锁：本文件的夹具必须真的指向 tmp（⛔ 不是生产）──────────────
def test_fixture_points_at_tmp_not_production(mod):
    m, db = mod
    assert "FinAgentData" not in str(db), "⛔ 夹具指向了数据目录 ⇒ 复核本文件会不会碰生产"
    assert Path(str(db)).exists()
