"""隔离重放库 + 隔离账户基建（缺陷 5，阶段①第一步）。

目的：重放引擎写交易状态时，绝不能污染真实纸面盘账户
（``main_paper`` / ``portfolio_2`` 所在的 ``market_data.db``）。

做法：
- ``create_replay_db`` 从 ``market_data.db`` 拷贝**精确 schema**（含 ALTER 后新增
  的列、UNIQUE 约束、索引）到独立 ``replay.db``，只拷「交易状态」这几张表，不拷
  行情/资金流/新闻等只读数据。
- 隔离账户用独立名称 ``replay_hunter_<date>`` / ``replay_validator_<date>``，与
  ``main_paper`` / ``portfolio_2`` 零交集。
- ``PaperPortfolio(use_sqlite3=True, db_path=replay.db, name=replay_account)`` 即把
  订单/持仓/成交/快照全部写到隔离库（portfolio.py 已加 ``db_path`` 参数）。

铁律：读历史数据只读真实库，写交易状态只写隔离库。
"""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Optional

MARKET_DATA_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
REPLAY_DIR = r"<EXCLUDED_DATA_ROOT>\database\replay"
DEFAULT_REPLAY_DB = r"<EXCLUDED_DATA_ROOT>\database\replay\replay.db"

# 交易状态写表：重放驱动器 + PaperPortfolio(sqlite3 路径) 会写这些表。
# 行情/资金流/新闻/估值等只读表**不**拷，重放时仍从 market_data.db 读。
REPLAY_WRITE_TABLES = [
    "sim_portfolios",
    "sim_positions",
    "sim_orders",
    "sim_trades",
    "sim_daily_snapshots",
    "strategy_signals",
    "pending_orders",
]


def replay_account_name(account: str, d: Optional[date] = None) -> str:
    """生成隔离账户名。

    ``account`` 取 ``"hunter"`` / ``"validator"``（对应真实盘的 main_paper / portfolio_2）。
    用日期后缀避免与任何真实账户名撞名，也方便按天区分多次重放。
    """
    d = d or date.today()
    return f"replay_{account}_{d.isoformat()}"


def _copy_table_schema(src: sqlite3.Connection, dst: sqlite3.Connection, table: str) -> None:
    """把 ``table`` 的精确 schema 从 src 拷到 dst（列 + 约束 + 索引）。

    采用「原始 CREATE TABLE + 补 ALTER 新增列 + 补索引」三步行：
    - ``sqlite_master.sql`` 给出建表时的原始语句（含 UNIQUE/PK），但这会漏掉
      建表后 ``ALTER TABLE ... ADD COLUMN`` 加的列（如 pending_orders 的 signal_id）。
    - 所以用 ``PRAGMA table_info`` 对列做差集，把源库里多出来的列 ALTER 补上。
    """
    row = src.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    if not row or not row[0]:
        return
    create_sql = row[0]

    # 幂等：已存在则先跳过，避免重复执行 CREATE 报错。
    exists = dst.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    if exists:
        return

    dst.execute(create_sql)

    # 补 ALTER 后新增列（原始 CREATE 语句不含的列）。
    def _cols(conn: sqlite3.Connection) -> dict:
        return {r[1]: r for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}

    src_cols = _cols(src)
    dst_cols = _cols(dst)
    for name, info in src_cols.items():
        if name in dst_cols:
            continue
        _cid, _name, ctype, notnull, dflt, _pk = info
        stmt = f'ALTER TABLE "{table}" ADD COLUMN "{name}" {ctype}'
        if notnull:
            stmt += " NOT NULL"
        if dflt is not None:
            stmt += f" DEFAULT {dflt}"
        dst.execute(stmt)

    # 补索引（性能/唯一性辅助，非关键，失败静默）。
    for _idx_name, idx_sql in src.execute(
        "SELECT name, sql FROM sqlite_master "
        "WHERE type='index' AND tbl_name=? AND sql IS NOT NULL", (table,)
    ).fetchall():
        try:
            dst.execute(idx_sql)
        except Exception:
            pass


def create_replay_db(
    dst_path: Optional[str] = None,
    src_path: Optional[str] = None,
) -> str:
    """创建（或确保存在）隔离重放库，返回其绝对路径。

    - ``dst_path`` 缺省为 ``DEFAULT_REPLAY_DB``（单库多账户，账户名区分各次重放）。
      传 ``replay_<date>.db`` 可做单次隔离库。
    - 只拷 ``REPLAY_WRITE_TABLES`` 的 schema；并预建 ``t1_settlement``（settle_t1
      用到，无模型）。
    """
    dst_path = dst_path or DEFAULT_REPLAY_DB
    src_path = src_path or MARKET_DATA_DB

    Path(dst_path).parent.mkdir(parents=True, exist_ok=True)

    src = sqlite3.connect(src_path)
    try:
        dst = sqlite3.connect(dst_path)
        try:
            dst.execute("PRAGMA journal_mode=WAL")
            for table in REPLAY_WRITE_TABLES:
                _copy_table_schema(src, dst, table)
            dst.execute(
                "CREATE TABLE IF NOT EXISTS t1_settlement("
                "portfolio_id INTEGER, date TEXT, "
                "PRIMARY KEY(portfolio_id, date))"
            )
            dst.commit()
        finally:
            dst.close()
    finally:
        src.close()

    return str(Path(dst_path).resolve())


def ensure_replay_db(dst_path: Optional[str] = None) -> str:
    """幂等包装：库已存在则直接返回路径，否则创建。"""
    dst_path = dst_path or DEFAULT_REPLAY_DB
    if Path(dst_path).exists():
        return str(Path(dst_path).resolve())
    return create_replay_db(dst_path)


if __name__ == "__main__":
    # 自检：创建隔离库并打印各表 schema 摘要。
    p = create_replay_db()
    conn = sqlite3.connect(p)
    try:
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        print("REPLAY_DB:", p)
        print("TABLES:", tables)
        for t in REPLAY_WRITE_TABLES:
            ncols = conn.execute(f"SELECT COUNT(*) FROM pragma_table_info('{t}')").fetchone()[0]
            nrows = conn.execute(f"SELECT COUNT(*) FROM '{t}'").fetchone()[0]
            print(f"  {t}: {ncols} cols, {nrows} rows")
    finally:
        conn.close()
