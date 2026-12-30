"""`take_snapshot` 的 INSERT 列清单必须覆盖 `sim_daily_snapshots` 的全部 NOT NULL 列（#84）。

存在理由:
  `portfolio.py:825` 的 INSERT **漏了 `cumulative_pnl` 与 `num_trades_today`**，
  而这两列是 **NOT NULL 且无默认值** ⇒ 该语句**必抛** `IntegrityError`（已用同 DDL 临时库复现）。

  真实影响面（活跃路径）: `trading_daemon.py:1699` 的 `portfolio.take_snapshot(today)`
  处于 `with PaperPortfolio(use_sqlite3=True, ...)` 体内 ⇒ **每次必抛**、被上层 except 吞掉。
  且它在 **L1703 `_record_trade_memory` 之前** ⇒ **猎豹盘中每笔成交的成交记忆全丢**。

本测试**不连生产库**：用 `PRAGMA` 取 DDL 的 NOT NULL 列集，再从源码里提取 INSERT 列清单，
断言 `NOT NULL ⊆ 列清单`。**这种方式的好处**：schema 变了、或 INSERT 又漏列，测试都会红。

TDD 状态: 现在应 **FAIL（红）** —— INSERT 清单确实缺 2 列。
"""
from __future__ import annotations

import re
import sqlite3
import tempfile
from pathlib import Path

import pytest

_PORTFOLIO = Path(__file__).resolve().parent.parent / "src" / "simulation" / "portfolio.py"

# 与 market_data.db 实测一致的 DDL（含 NOT NULL；无额外索引/触发器）
_DDL = """
CREATE TABLE sim_daily_snapshots(
 id INTEGER PRIMARY KEY AUTOINCREMENT, portfolio_id INTEGER NOT NULL, date DATE NOT NULL,
 total_value FLOAT NOT NULL, cash FLOAT NOT NULL, positions_value FLOAT NOT NULL,
 daily_pnl FLOAT NOT NULL, cumulative_pnl FLOAT NOT NULL, daily_return FLOAT,
 cumulative_return FLOAT, sharpe_rolling FLOAT, max_drawdown FLOAT, num_positions INTEGER,
 num_trades_today INTEGER NOT NULL, turnover_rate FLOAT, source TEXT)
"""


def _notnull_cols() -> set:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "t.db"
        c = sqlite3.connect(p)
        c.execute(_DDL)
        nn = {r[1] for r in c.execute("PRAGMA table_info(sim_daily_snapshots)") if r[3] == 1}
        c.close()
    return nn


def _insert_columns() -> set:
    """从源码里抽出 `INSERT OR REPLACE INTO sim_daily_snapshots(...)` 的列清单。"""
    src = _PORTFOLIO.read_text(encoding="utf-8")
    m = re.search(
        r"INSERT\s+OR\s+REPLACE\s+INTO\s+sim_daily_snapshots\s*\(([^)]*)\)", src, re.I | re.S)
    if not m:
        pytest.fail("未找到 take_snapshot 的 INSERT 语句（源码结构变了？）")
    return {c.strip() for c in m.group(1).split(",") if c.strip()}


def test_insert_covers_all_notnull_columns():
    """核心断言: NOT NULL 列必须**全部**出现在 INSERT 列清单里。"""
    nn = _notnull_cols()
    cols = _insert_columns()
    missing = nn - cols
    assert not missing, (
        f"INSERT 漏了 NOT NULL 列: {sorted(missing)}\n"
        f"⇒ #84 未修 ⇒ 该语句必抛 IntegrityError ⇒ 连带吞掉 _record_trade_memory")


def test_insert_columns_actually_exist_in_schema():
    """反向: INSERT 里不得出现 schema 没有的列（防改错名）。"""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "t.db"
        c = sqlite3.connect(p)
        c.execute(_DDL)
        exist = {r[1] for r in c.execute("PRAGMA table_info(sim_daily_snapshots)")}
        c.close()
    bogus = _insert_columns() - exist
    assert not bogus, f"INSERT 引用了不存在的列: {sorted(bogus)}"


def test_reproduce_the_original_integrity_error():
    """复现原缺陷: **缺列** 的 INSERT 在同 DDL 上必抛 IntegrityError。

    这是「本测试有区分力」的证据 —— 若将来有人把列删回去, 此测试仍能红。
    """
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "t.db"
        c = sqlite3.connect(p)
        c.execute(_DDL)
        with pytest.raises(sqlite3.IntegrityError) as ei:
            c.execute(
                "INSERT OR REPLACE INTO sim_daily_snapshots(portfolio_id,date,total_value,cash,"
                "positions_value,daily_pnl,daily_return,cumulative_return,num_positions) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (1, "2099-01-01", 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0))
        assert "cumulative_pnl" in str(ei.value) or "NOT NULL" in str(ei.value)
        c.close()
