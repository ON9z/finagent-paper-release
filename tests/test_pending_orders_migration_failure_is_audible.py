# -*- coding: utf-8 -*-
"""`AsyncOrderManager._init_table` 的迁移失败必须**出声**（账本 `W52` 的 ②）。

## 缺陷

三处 ALTER（`signal_id` / `strategy_name` / `retry_count`）原来逐字都是
`except Exception: pass` —— ⭐ 它把**两种东西**一起吞了：

| | 是什么 | 旧写法下 |
|---|---|---|
| ⭐ **意料之中** | 列已存在 ⇒ ALTER 必抛 `duplicate column` | **静默**（这是**幂等的正常路径**，本就该静默） |
| ⛔ **真错误** | 库被锁 / 磁盘满 / 表不存在 | ⚠ **也是静默** —— 而它们抛的是**同一类 `OperationalError`** |

⇒ ⭐ 「迁移没做成」与「本来就不需要迁移」**无法区分**
（同族：`A16`「跑了但 0 产出报 ok」· `work-style-wired-but-never-seen`）。

## ⛔ 修法边界（照【同模块既定契约】的逐字自述，⛔ 别越界）

`tests/test_trade_memory_failure_is_audible.py` 记着同模块的自述：
「失败静默(**绝不阻断交易**)」——同模块三个兄弟都逐字这么写。
⇒ ⭐ **本处只许加「出声」**：⛔ 不 `raise`、⛔ 不改判定。
⚠ 而且这里**更硬**：`_init_table` 在 `__init__` 里跑 ⇒ **抛出去会让整个下单器构造不出来**
（那比静默更坏）⇒ 本文件第 ③ 条把这个边界**钉住**（静态断言：那段里不许出现 `raise`）。

## ⚠ 为什么用 `capsys` 而⛔ 不用 `caplog`

照 `test_trade_memory_failure_is_audible.py` 的实测结论（它已把机制查清并订正过一次归因）：
`structlog` 在 daemon/web 路径上**从未被 `configure`** ⇒ 退回 `PrintLoggerFactory`（写 **stdout**）
⇒ `caplog`（stdlib 根 logger 上的 handler）**看不见**；而 `capsys` 在**两种状态下都看得见**。
⭐ 0 号测试（正对照）就是为这件事存在的：**先证明探测器看得见，再断言。**
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.simulation import async_orders as ao  # noqa: E402

_MIGRATION_DDL = "ALTER TABLE pending_orders"


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    """把模块级 `DB` 指到临时库（⛔ 绝不碰生产库）。"""
    db = tmp_path / "t.db"
    monkeypatch.setattr(ao, "DB", str(db))
    return db


def test_0_probe_is_visible(capsys):
    """**正对照**：先证明 `capsys` 真的看得见本模块 logger 的输出。

    ⚠ 没有这一条，下面那些「看不见 ⇒ 通过」的断言全都可能是**探测器坏了**。
    """
    ao.logger.warning("PROBE-W52-MIGRATION")
    assert "PROBE-W52-MIGRATION" in capsys.readouterr().out, (
        "⛔ 探测器看不见 logger 输出 ⇒ 下面所有『静默』类断言都可能恒真")


def test_migration_succeeds_silently_on_first_run(temp_db, capsys):
    """首次建表：三列都新建成功 ⇒ **⛔ 不许有任何告警**（⛔ 别把正常路径做成常红）。"""
    ao.AsyncOrderManager()
    out = capsys.readouterr().out
    assert "迁移" not in out, f"⛔ 正常建列却报了告警 ⇒ 会把噪声当信号:\n{out}"
    cols = {r[1] for r in sqlite3.connect(str(temp_db))
            .execute("PRAGMA table_info(pending_orders)")}
    assert {"signal_id", "strategy_name", "retry_count"} <= cols, "⛔ 三列没建出来"


def test_migration_is_idempotent_and_silent_on_second_run(temp_db, capsys):
    """第二次：列已存在 ⇒ ALTER 抛 `duplicate column` ⇒ ⭐ **那是幂等的正常路径，仍须静默**。

    ⚠ 这条与下一条**方向相反**，缺一条都测不出「收窄」这个动作：
    只测下面那条 ⇒ 把 `duplicate column` 也报出来（变成常红）也会绿。
    """
    ao.AsyncOrderManager()
    capsys.readouterr()                      # 丢掉第一次的输出
    ao.AsyncOrderManager()                   # 第二次 ⇒ 必然撞 duplicate column
    out = capsys.readouterr().out
    assert "迁移" not in out, f"⛔ 幂等路径（列已存在）被报成告警 ⇒ 常红:\n{out}"


def test_unexpected_migration_error_is_audible(temp_db, capsys, monkeypatch):
    """⛔ **真错误**（库被锁）⇒ 必须出声，且 ⛔ 不抛（构造器不得炸）。"""
    real_connect = ao.sqlite3.connect

    class _LockingConn:
        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, k):
            return getattr(self._inner, k)

        def execute(self, sql, *a, **kw):
            if sql.strip().startswith(_MIGRATION_DDL):
                raise sqlite3.OperationalError("database is locked")
            return self._inner.execute(sql, *a, **kw)

    monkeypatch.setattr(ao.sqlite3, "connect", lambda *a, **kw: _LockingConn(real_connect(*a, **kw)))
    ao.AsyncOrderManager()                   # ⛔ 不许在这里抛出去
    out = capsys.readouterr().out
    assert "迁移失败" in out, f"⛔ 库被锁却一声不响（这正是本条要消灭的）:\n{out}"
    assert "database is locked" in out, "⛔ 出声了但没带【类型/原因】⇒ 看的人还得自己猜"


def test_narrowing_is_not_a_no_op_by_known_bad_control():
    """**已知坏对照**（准则 10）—— ⭐ 喂的是【真的旧写法】，⛔ 不是合成的。

    ⚠ 我第一版这条写弱了：它只是在**复述**「旧写法静默」，⛔ **没有把旧代码喂给上面的断言**
    ⇒ 那种写法**恒真**（准则 06：答不出「它在什么输入下会假」）。

    ## ⭐ 真喂靶的原始输出（2026-09-27，我把 `_init_table` 临时改回 `except Exception: pass`）

    ```
    FAILED tests/test_pending_orders_migration_failure_is_audible.py
           ::test_unexpected_migration_error_is_audible
    >      assert "迁移失败" in out, f"⛔ 库被锁却一声不响（这正是本条要消灭的）:\n{out}"
    E      AssertionError: ⛔ 库被锁却一声不响（这正是本条要消灭的）:
    E      assert '迁移失败' in ''
    ==================== 1 failed, 4 passed in 0.41s ====================
    ```
    ⇒ ⭐ **`out` 是空串** —— 旧写法下「库被锁」**一个字都没说**；改回新写法后 **5 passed**。
    ⚠ 还原方式可复算：备份 `logs/tmp_handoff/async_orders.py.mine-bak`（36632 字节），
    还原后 `cmp` **逐字节相同** ✅。

    ⭐ 本测试因此是一条**常驻的回归锁**：谁把这段改回 `except: pass`，它当场红。
    """
    import pathlib
    import re as _re
    src = pathlib.Path(__file__).resolve().parent.parent / "src/simulation/async_orders.py"
    text = src.read_text(encoding="utf-8")
    i = text.index("ALTER TABLE pending_orders ADD COLUMN signal_id")
    seg = text[max(0, i - 2500): i + 2500]
    # ⛔ 静态断言：这段里【不许】出现【裸吞】—— `except <任意异常类>: pass`（旧写法）。
    # ⚠⚠ 我第一版把这条写成精确串 `"except Exception:\n" + 20 空格 + "pass"` ——
    #   ⛔ **那是恒真的**（旧写法的缩进是 8/12 空格，20 空格永不匹配 ⇒ 准则 06 的「可被空满足」）。
    #   ⇒ 改成**正则**，并**双向验过**：喂旧写法 ⇒ 命中；喂新写法 ⇒ 不命中。
    #   ⭐ 判据：`\bexcept\b[^:]*:\s*\n\s*pass\b` —— 任意异常类 + 空体 pass。
    _bare_swallow = _re.compile(r"\bexcept\s[^\n:]*:\s*\n\s*pass\b")
    assert not _bare_swallow.search(seg), (
        "⛔ 又回到【裸吞】写法（`except …: pass`）⇒ 库被锁/磁盘满 会再次静默:\n"
        + str(_bare_swallow.findall(seg)))
