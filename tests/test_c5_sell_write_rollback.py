"""C5（2026-09-24 用户点名授权）：止损/止盈 SELL 的写块必须「失败也 close + rollback」。

## 为什么要有这个测试（缺陷本体，实测）
`TradingDaemon._check_stop_loss_portfolio_sqlite` 里执行 SELL 的那一段（原先）是**裸写**：
```python
c2 = _sql.connect(...)
c2.execute("UPDATE sim_portfolios ...")   # ← 事务开了
... 4 条 execute ...
c2.commit(); c2.close()                    # ← 只在【成功路径】调用
```
任一条 execute 抛（**盘满** = `database or disk is full` 是最现实的那种）⇒ 异常冒到函数外层
`except` ⇒ **`c2` 永不关闭、写事务一直开着** ⇒ 每 tick 泄漏一连接 + 一未提交写事务 ⇒ 自加剧锁竞争。

## 喂靶设计（关键）
测试库【故意不建最后一条 INSERT 用的表】(`sim_trades`) ⇒ 失败**恰好落在事务已开着的那一刻** ⇒
既证明了「失败时确实有未提交写事务」，又检验了「失败后连接被关」。

⚠ 本测试**只用临时库**（`tmp_path`），⛔ 绝不碰生产库
（依据 `work-style-self-proof-must-not-touch-prod`）。
"""
from __future__ import annotations

import sqlite3

import pytest

from src.agent.trading_daemon import TradingDaemon


class _Stub:
    """只提供该函数真正会碰到的几个成员，⛔ 不构造整个 daemon。"""

    _stop_notified: dict = {}
    _status = {"trades_today": 0}

    @staticmethod
    def _is_limit_down(sym, current, prev_close):   # noqa: D102
        return False

    @staticmethod
    def _record_trade_memory(*a, **k):              # noqa: D102
        return None


def _make_db(path, *, with_trades_table: bool):
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE sim_portfolios (id INTEGER PRIMARY KEY, name TEXT, cash REAL)")
    c.execute("INSERT INTO sim_portfolios VALUES (1, 'main_paper', 10000.0)")
    c.execute("CREATE TABLE sim_positions (portfolio_id INT, symbol TEXT, total_qty INT,"
              " available_qty INT, avg_cost REAL, peak_price REAL, holding_days INT,"
              " realized_pnl REAL, current_price REAL, market_value REAL, unrealized_pnl REAL)")
    c.execute("INSERT INTO sim_positions VALUES (1,'600519',1000,1000,100.0,100.0,3,NULL,90.0,90000.0,-10000.0)")
    c.execute("CREATE TABLE exec_positions (symbol TEXT)")      # 空表 ⇒ 不跳过
    c.execute("CREATE TABLE sim_orders (id INTEGER PRIMARY KEY AUTOINCREMENT, portfolio_id INT,"
              " symbol TEXT, direction TEXT, order_type TEXT, quantity INT, limit_price REAL,"
              " status TEXT, notes TEXT, placed_at TEXT)")
    if with_trades_table:
        c.execute("CREATE TABLE sim_trades (order_id INT, portfolio_id INT, symbol TEXT,"
                  " direction TEXT, quantity INT, price REAL, amount REAL, commission REAL,"
                  " stamp_tax REAL, transfer_fee REAL, total_cost REAL, executed_at TEXT)")
    c.commit()
    c.close()


def _run(tmp_path, monkeypatch, *, with_trades_table: bool):
    """跑一次止损，返回被 connect 出来的连接。

    ⚠ **必须先把 `FAST_TRACK_READ_ONLY` 关掉**，否则函数在 `:2915` 就 `return` 了
    （`paper_broker.py:27` 默认 True 且 `FAST_TRACK_ACCOUNTS` 覆盖两个生产账户）
    ⇒ 测试就**喂不到靶**。⚠ 这本身也是 C5 的定性：**那个写块今天不可达**，
    它是「被一个默认值挡着的**未来路径**」（准则 20；与 `A61④` 同形）。
    """
    db = tmp_path / "t.db"
    _make_db(db, with_trades_table=with_trades_table)
    seen = []
    real_connect = sqlite3.connect

    def _connect(*a, **k):
        c = real_connect(str(db))
        seen.append(c)
        return c

    monkeypatch.setattr(sqlite3, "connect", _connect)
    from src.agent import trading_daemon as td
    monkeypatch.setattr(td, "FAST_TRACK_READ_ONLY", False)   # ← 打开那条未来路径
    # 价格 90（avg_cost 100）⇒ pnl −10% ⇒ 跌破止损线 ⇒ 走写块
    TradingDaemon._check_stop_loss_portfolio_sqlite(
        _Stub(), "main_paper", {"600519": (90.0, 92.0)})
    return seen


def test_failure_still_closes_connection(tmp_path, monkeypatch):
    """⚠ 主判据：最后一条 INSERT 失败（缺表）⇒ **连接必须已被关闭**。

    ⚠ 双向：本测试在**修前**必须红（那时异常冒泡、`c2` 不关）—— 见本文件末的说明。
    """
    seen = _run(tmp_path, monkeypatch, with_trades_table=False)
    assert seen, "根本没走到 connect ⇒ 测试没喂到靶（配置问题，不是通过）"
    c = seen[-1]
    with pytest.raises(sqlite3.ProgrammingError):
        c.execute("SELECT 1")          # 已关的连接再操作 ⇒ ProgrammingError
    # 反向对照：未提交的写【不应】落库（rollback 生效）
    probe = sqlite3.connect(str(tmp_path / "t.db"))
    cash = probe.execute("SELECT cash FROM sim_portfolios WHERE id=1").fetchone()[0]
    probe.close()
    assert cash == 10000.0, f"现金被改了（{cash}）⇒ 未回滚，事务的写泄漏了"


def test_success_path_still_works(tmp_path, monkeypatch):
    """⚠ 反向夹逼：成功路径必须仍然成功（⛔ 别把修复做成"一律失败"）。"""
    seen = _run(tmp_path, monkeypatch, with_trades_table=True)
    assert seen
    probe = sqlite3.connect(str(tmp_path / "t.db"))
    cash = probe.execute("SELECT cash FROM sim_portfolios WHERE id=1").fetchone()[0]
    n_trades = probe.execute("SELECT COUNT(*) FROM sim_trades").fetchone()[0]
    probe.close()
    assert cash > 10000.0, "成功路径没加现金"
    assert n_trades == 1, "成功路径没写成交"
