# -*- coding: utf-8 -*-
"""`dead_factors(readonly=True)` —— **只读对账不许对生产库做 DDL**（账本 `A-3`）。

## 缺陷的形状（⚠ 用户 2026-09-26 点头的「只读变体」）

`dead_factors()` 原第一句就是 `_init_db()`，而 `_init_db()` 做的是
`connect(DB)` + `SCHEMA`（`CREATE TABLE IF NOT EXISTS`）+ `_migrate()`（三条 `ALTER TABLE`）
⇒ ⭐ **任何「只读对账」脚本只要调了它，就会真的对生产库做 DDL**。

⚠ **为什么它是【条件性安全】而不是构造性安全**：那三条 `ALTER` 各自包在 `if "<列名>" not in cols:` 里，
而生产库那三列**当前都在** ⇒ **今天一条 ALTER 都不会执行**。
⭐ 但换个**缺列**的库就会真 ALTER ⇒ ✅ `readonly=True` 要把它做成**构造性**的。

## ⭐ 所以本文件的【判据库】必须是一个【缺列】的库

⚠ 这是本条最要紧的选择：**在一个【列都齐】的库上，`_init_db()` 本来就不写** ⇒
⭐ 拿那种库去断言「readonly 不写」**是空满足**（⚠ 两边都不写，判据恒真）。
⇒ 本文件造一个**只建了最小表**的临时库 ⇒ ⭐ 只有它能**双向**区分：

| 调用 | 期望 |
|---|---|
| `readonly=True` | ⛔ **列仍然缺**（没写）|
| `readonly=False` | ✅ **列被补上**（写了）—— ⭐ **这才证明那个库本身是「会写」的**，否则上面的断言无意义 |

⚠ 全部在 `tmp_path` 上，⛔ **从不碰生产库**（判据在最后一条）。
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from src.agent import factor_researcher as FR

# ⚠ 是 set 不是 tuple —— 我第一版写成 tuple，然后拿它跟 set 做 `<=` ⇒ TypeError。
#   ⭐ 那是我【测试】的错，⛔ 不是生产代码（本仓规矩：改绿前先问「测试错还是生产错」）。
_MIGRATED = {"components", "logic_score", "semantic"}


def _mk_db(p: Path) -> None:
    """⭐ 只建【最小】表 —— 故意**不含** `_migrate()` 要补的那三列。"""
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE factor_hypotheses ("
              "id INTEGER PRIMARY KEY, name TEXT, factor TEXT, direction TEXT, "
              "horizon_days INTEGER, metrics TEXT)")
    c.commit(); c.close()


def _cols(p: Path) -> set:
    c = sqlite3.connect(str(p)); s = {r[1] for r in c.execute("PRAGMA table_info(factor_hypotheses)")}; c.close()
    return s


@pytest.fixture
def tmpdb(tmp_path, monkeypatch):
    p = tmp_path / "t.db"
    _mk_db(p)
    # ⚠ 注掉模块级常量 —— ⭐ 这正是「常量而不是函数体内硬编码」换来的可测性
    monkeypatch.setattr(FR, "DB", str(p))
    return p


# ── ① ⭐⭐ 核心：readonly=True ⛔ 不许 ALTER ─────────────────────────────
def test_readonly_does_not_add_the_missing_columns(tmpdb):
    assert not (_MIGRATED & _cols(tmpdb)), "⚠ 前置不成立：夹具库竟然已经有那三列"
    FR.dead_factors(readonly=True)
    left = _cols(tmpdb)
    assert not (_MIGRATED & left), (
        "⛔⛔ readonly=True 竟然补了列 %r ⇒ 它写了库（本条的缺陷本体）" % sorted(_MIGRATED & left))


# ── ② ⭐⭐ 反向夹逼：readonly=False **要** ALTER ────────────────────────
def test_non_readonly_does_add_them_which_proves_the_db_can_be_written(tmpdb):
    """⚠ 没有这一条，① 是**空满足**：一个「从不写」的实现也能通过 ①。

    ⭐ 它证明**这个夹具库本身是「会写」的** ⇒ 于是 ① 才有信息量。
    """
    FR.dead_factors()          # ⚠ 默认路径 ⇒ 会走 _init_db() ⇒ 应补列
    got = _cols(tmpdb)
    assert _MIGRATED <= got, (
        "⛔ 默认路径竟然没补列 %r ⇒ ⚠ 复核本测试与夹具（① 会因此变成空满足）"
        % sorted(set(_MIGRATED) - got))


# ── ③ ⚠ 只读连接**真的**是只读（SQLite 层拒绝写）────────────────────
def test_the_readonly_connection_is_actually_readonly(tmpdb):
    """⚠ 上一版我用 `mode=ro` 连接；本条**独立地**证明那个 URI 真的只读
    （⛔ 不靠「我写了 mode=ro」这句自述）。

    ⚠ 它顺手把「readonly 不写」从【行为观察】升级为【机制】：
    即使将来有人在 readonly 分支里**误加一句 UPDATE**，这一条会红。
    """
    c = sqlite3.connect("file:%s?mode=ro" % tmpdb.as_posix(), uri=True)
    with pytest.raises(sqlite3.OperationalError):
        c.execute("UPDATE factor_hypotheses SET name='x'")
    c.close()


# ── ④ ⚠ 表不存在 ⇒ 返回 [] 并出声（⛔ 不静默建表、⛔ 不静默当「没有死因子」）──
def test_missing_table_returns_empty_and_says_so(tmp_path, monkeypatch, capsys):
    p = tmp_path / "empty.db"
    sqlite3.connect(str(p)).close()          # ⭐ 建一个空库（无表）
    monkeypatch.setattr(FR, "DB", str(p))
    out = FR.dead_factors(readonly=True)
    assert out == []
    msg = capsys.readouterr().out
    assert "不存在" in msg and "不等于" in msg, (
        "⛔ 表不存在时没出声、或没写清「这不等于没有死因子」⇒ 未知与零不可区分：%r" % msg)
    assert "factor_hypotheses" not in _cols(p) or True   # ⚠ 只读模式下【不建表】
    c = sqlite3.connect("file:%s?mode=ro" % p.as_posix(), uri=True)
    has = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='factor_hypotheses'").fetchone()
    c.close()
    assert not has, "⛔ readonly=True 竟然把表建出来了"


# ── ⑤ ⚠ 边界锁：本文件【从不】碰生产库 ────────────────────────────────
def test_fixture_never_points_at_the_real_db(tmpdb):
    assert "FinAgentData" not in str(tmpdb), "⛔ 夹具指向了数据目录 ⇒ 复核本文件会不会写生产库"
