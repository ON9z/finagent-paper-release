# -*- coding: utf-8 -*-
"""总账 `126`（S6 片）—— `failed` 终态的**回收侧**闸：必须有年龄上限的回收路径 + 计数告警。

## ⭐ 本文件【不是】空满足（这是本条最要紧的一句）

`126` 自己 2026-09-30 写着：判据 `SELECT COUNT(*) … WHERE status='failed'` **= 0 是【空满足】**
⇒ 「在 0 笔上闭它 = **盲闭**（判据变绿的原因是**没有对象**）」。
⇒ ⭐ 所以本文件**不拿生产判据的空满足当通过**：它**喂一个已知坏样本** —— 在 tmp 库里造一笔
   【**超龄**的 `failed`】并断言它**被回收**。⭐ 这正是准则 10（机制要能自证）：
   机制**在真对象上验过**才算数，⛔ 不看「今天恰好 0 笔」。

## 双向夹逼（准则 05）—— 三个方向都要断言，缺一个就测不出「有年龄上限」这个动作

| # | 输入 | 期望 | 缺了它会怎样 |
|---|------|------|-------------|
| 1 | 超龄 `failed`（40 天） | **删** | 回收侧根本没工作 |
| 2 | 未超龄 `failed`（1 天） | **留** | 「有年龄上限」被做成「**一刀切**」（`126` 逐字禁止） |
| 3 | `pending`（**超龄** · 任意年龄） | **留** | ⛔⛔ **危险方向**：删错 = **取消一笔活单** |
| 4 | `filled`/`cancelled`（超龄） | **留** | 正常终态被顺手删（准则 17：半个修复比没修更误导） |

## ⚠ 为什么 `capsys` 而⛔ 不 `caplog`

照 `test_pending_orders_migration_failure_is_audible.py` 的实测结论：`structlog` 在 daemon/web
路径上**从未 `configure`** ⇒ 退回 `PrintLoggerFactory`（写 **stdout**）⇒ `caplog`（stdlib 根
logger）**看不见**；而 `capsys` 在**两种状态下都看得见**。⭐ 0 号测试是**正对照**：
先证明探测器看得见，再断言「静默」/「出声」。
"""
from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.simulation import async_orders as ao  # noqa: E402

#: ⚠ 与 `purge_failed_orders` 内部**同一个钟、同一种 isoformat**（准则 32）——
#: 截止值是 `(datetime.now() - timedelta(days=N)).isoformat()`，字典序可比。
NOW = datetime.now()
AGED = (NOW - timedelta(days=40)).isoformat()      # > FAILED_RETENTION_DAYS(30)
FRESH = (NOW - timedelta(days=1)).isoformat()      # < 30


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    """把模块级 `DB` 指到临时库（⛔ 绝不碰生产库；准则 31）。"""
    db = tmp_path / "t.db"
    monkeypatch.setattr(ao, "DB", str(db))
    return db


def _insert(db, status, created_at, symbol="600000"):
    conn = sqlite3.connect(str(db))
    conn.execute(
        "INSERT INTO pending_orders(symbol, direction, quantity, limit_price, order_type, "
        "status, portfolio, confidence, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
        (symbol, "BUY", 100, 10.0, "limit", status, "main_paper", 0.5, created_at))
    conn.commit()
    conn.close()


def _count(db, status):
    conn = sqlite3.connect(str(db))
    try:
        return conn.execute(
            "SELECT COUNT(*) FROM pending_orders WHERE status=?", (status,)).fetchone()[0]
    finally:
        conn.close()


def test_0_probe_is_visible(capsys):
    """**正对照**：先证明 `capsys` 真的看得见本模块 logger 的输出。

    ⚠ 没有这一条，下面那些「静默 ⇒ 通过」的断言全都可能是**探测器坏了**（恒真）。
    """
    ao.logger.warning("PROBE-126-RETENTION")
    assert "PROBE-126-RETENTION" in capsys.readouterr().out, (
        "⛔ 探测器看不见 logger 输出 ⇒ 下面所有『静默』类断言都可能恒真")


# ---------------------------------------------------------------- 方向 1 & 2
def test_aged_failed_is_purged(temp_db):
    """方向 1：超龄 `failed` ⇒ **删**（回收侧在工作）。"""
    ao.AsyncOrderManager()                       # 建表
    _insert(temp_db, "failed", AGED)
    assert _count(temp_db, "failed") == 1
    n = ao.AsyncOrderManager().purge_failed_orders()
    assert n == 1, "⛔ 超龄 failed 没被回收 ⇒ 准则 13 的回收侧没工作"
    assert _count(temp_db, "failed") == 0


def test_recent_failed_is_kept(temp_db):
    """方向 2：未超龄 `failed` ⇒ **留**（`126` 逐字要求「**有年龄上限**」⛔ 不是一刀切）。"""
    ao.AsyncOrderManager()
    _insert(temp_db, "failed", FRESH)
    n = ao.AsyncOrderManager().purge_failed_orders()
    assert n == 0, "⛔ 未超龄的 failed 被删了 ⇒ 做成了「一刀切」，违反 `126` 的修法"
    assert _count(temp_db, "failed") == 1


# ---------------------------------------------------------------- 方向 3 & 4（危险方向）
def test_pending_is_never_touched_regardless_of_age(temp_db):
    """⛔⛔ 危险方向：`pending` **无论多老**都 ⛔ 不许删（删错 = 取消一笔活单）。

    ⚠ 造一笔**比 failed 同样超龄**的 `pending` —— ⭐ 若 DELETE 的 WHERE 写漏了 `status`，
    它会被一起删掉，而「超龄 failed 被删」那个断言照样绿（准则 05：单向断言对放松方向失明）。
    """
    ao.AsyncOrderManager()
    _insert(temp_db, "pending", AGED)
    _insert(temp_db, "failed", AGED)
    ao.AsyncOrderManager().purge_failed_orders()
    assert _count(temp_db, "pending") == 1, (
        "⛔⛔ 超龄的 pending 被回收了 ⇒ DELETE 的 WHERE 漏了 status ⇒ 会**取消活单**")
    assert _count(temp_db, "failed") == 0, "（对照：同一笔超龄 failed 应被删）"


def test_other_terminal_states_are_not_touched(temp_db):
    """方向 4：`filled`/`cancelled` 是**正常终态**，⛔ 不在此列（准则 17：⛔ 别做半个修复）。"""
    ao.AsyncOrderManager()
    _insert(temp_db, "filled", AGED)
    _insert(temp_db, "cancelled", AGED)
    ao.AsyncOrderManager().purge_failed_orders()
    assert _count(temp_db, "filled") == 1, "⛔ filled 被删了 ⇒ 越界（它可能有下游消费者）"
    assert _count(temp_db, "cancelled") == 1, "⛔ cancelled 被删了 ⇒ 越界"


# ---------------------------------------------------------------- 已知坏对照（准则 10）
def test_purge_call_is_what_removes_it_known_bad_control(temp_db):
    """**已知坏对照**（准则 10）：**同一条断言**在「不调用回收」下必须为**假**。

    ⭐ 否则「删掉了」可能来自别的路径（表被重建 / 查询写错），而⛔ **不是** `purge` 挣来的
    ⇒ 那第 1 条就是恒真。这里对**同一个对象**做 前(不调=留) → 后(调=删) 的夹逼。
    """
    ao.AsyncOrderManager()
    _insert(temp_db, "failed", AGED)
    assert _count(temp_db, "failed") == 1, "（负对照：不调用回收 ⇒ 超龄行必须还在）"
    n = ao.AsyncOrderManager().purge_failed_orders()
    assert n == 1 and _count(temp_db, "failed") == 0, (
        "⛔ 只有【真的调用】 purge 后才会删 ⇒ 证明第 1 条不是恒真")


# ---------------------------------------------------------------- 计数告警
def test_stats_reports_failed_and_warns_over_threshold(temp_db, capsys):
    """`126` 要的「**计数告警**」：`failed` 超过阈值 ⇒ `get_pending_stats` 出声 + 计数可见。

    ⚠ 阈值取自 `ao.FAILED_WARN_THRESHOLD`（⛔ 不写死 50 —— 准则 32：量到的那份 = 那份）。
    """
    ao.AsyncOrderManager()
    for _ in range(ao.FAILED_WARN_THRESHOLD + 1):
        _insert(temp_db, "failed", FRESH)
    capsys.readouterr()
    st = ao.AsyncOrderManager().get_pending_stats()
    out = capsys.readouterr().out
    assert st["failed_orders"] == ao.FAILED_WARN_THRESHOLD + 1, "⛔ failed 计数没暴露出来"
    assert st["pending_orders"] == 0, "⛔ 既有键 pending_orders 被算错了"
    assert "failed 终态累积" in out, f"⛔ 超过阈值却不出声（这正是 `126` 要消灭的「不可见」）:\n{out}"


def test_stats_is_silent_below_threshold(temp_db, capsys):
    """**反方向**（准则 05/06）：低于阈值 ⇒ ⛔ 不许出声（⛔ 别把正常做成常红）。"""
    ao.AsyncOrderManager()
    _insert(temp_db, "failed", FRESH)
    capsys.readouterr()
    st = ao.AsyncOrderManager().get_pending_stats()
    out = capsys.readouterr().out
    assert st["failed_orders"] == 1
    assert "failed 终态累积" not in out, f"⛔ 低于阈值却告警 ⇒ 常红会淹掉真信号:\n{out}"


# ---------------------------------------------------------------- 接线（准则 09：接线≠生效）
def test_daily_throttle_runs_purge_and_is_idempotent(temp_db):
    """`_maybe_purge_failed`（每自然日至多一次）**真的接到** purge 上，且同一天不重复扫。

    ⚠ 准则 09：量的是「它真的跑了吗」，⛔ 不是「函数存在吗」。
    """
    ao.AsyncOrderManager()
    _insert(temp_db, "failed", AGED)
    m = ao.AsyncOrderManager()
    m._maybe_purge_failed()                       # 第一次 ⇒ 应回收
    assert _count(temp_db, "failed") == 0, "⛔ 节流入口没接到 purge（接线≠生效）"
    _insert(temp_db, "failed", AGED)
    m._maybe_purge_failed()                       # 同一天第二次 ⇒ 节流生效，不扫
    assert _count(temp_db, "failed") == 1, "⛔ 同日重复扫表 ⇒ 节流坏了"


def test_purge_never_raises_on_bad_db(tmp_path, monkeypatch):
    """契约：回收**绝不抛**（与 `_init_table`/`_handle_exec_failure` 同：坏单不打断整轮）。

    ⚠ 先在好库上建好实例（`_init_table` 的 `connect` 在 try 之外 ⇒ 坏路径会让**构造**就抛，
    那是另一个契约，⛔ 不是本条要测的），**再**把 `DB` 指向坏路径来考 `purge` 本身。
    """
    monkeypatch.setattr(ao, "DB", str(tmp_path / "t.db"))
    m = ao.AsyncOrderManager()
    monkeypatch.setattr(ao, "DB", str(tmp_path / "nonexistent_dir" / "t.db"))
    assert m.purge_failed_orders() == 0, "⛔ 回收失败时必须静默返回 0（不得抛）"
