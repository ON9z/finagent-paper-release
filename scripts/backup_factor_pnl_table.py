# -*- coding: utf-8 -*-
"""合规的表级备份: **显式 DDL + INSERT SELECT**（不是 CREATE TABLE AS SELECT）。

存在理由（用户 2026-09-17 评审 #6）:
  早先用 `ATTACH + CREATE TABLE AS SELECT` 做的「逻辑备份」**丢失了 DDL 约束** ——
  实测：备份里 `factor TEXT`（无 NOT NULL）、`index_list = []`（无主键/无索引），
  而主表是 `factor TEXT NOT NULL … PRIMARY KEY (factor,date)`。
  ⇒ 作为「数据物证」够用，作为「可恢复备份」**不完整**。本脚本修正这一点。

用法:
    python scripts/backup_factor_pnl_table.py <源库路径> <目标库路径>
例:
    python scripts/backup_factor_pnl_table.py <EXCLUDED_DATA_ROOT>/database/market_data.db out.db
"""
from __future__ import annotations

import os
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

TABLE = "observation_factor_pnl"

# 主表 DDL（与 market_data.db 实测一致；含 NOT NULL 与复合主键）
DDL = f"""CREATE TABLE {TABLE} (
            factor TEXT NOT NULL,
            date TEXT NOT NULL,
            net REAL,
            weights TEXT,
            w_final REAL,
            weighted REAL,
            cum_nav REAL,
            PRIMARY KEY (factor, date)
        )"""


def backup(src_path: str, dst_path: str) -> int:
    if os.path.exists(dst_path):
        os.remove(dst_path)
    c = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True, timeout=300)
    c.execute("ATTACH DATABASE ? AS nb", (dst_path,))
    c.execute(f"CREATE TABLE nb.{TABLE} ({DDL.split('(', 1)[1]}")
    # ⚠⚠ 2026-09-27 加（账本 `129` 的 K1「设计已定但未实现」）：**必须在 SELECT * 之前**取源列序。
    #   理由：下一行的 `INSERT ... SELECT *` 是**按位置**搬的 —— 源序 ≠ 目标(手写 DDL)序 ⇒ **静默串列**，
    #   而两侧**列数相同**时连行数都对得上 ⇒ 下面原有的验收(主键/NOT NULL/索引/quick_check)**一条都抓不到**。
    #   ⇒ 那是本仓「**单向守卫**」（准则 18）：它只挡「列数不对」，对「列序不对」失明。
    # ⚠ schema 前缀要放在 **pragma 名之前**：`PRAGMA main.table_info(T)` ✅
    #   ⛔ `PRAGMA table_info(main.T)` 会 `OperationalError: near ".": syntax error`
    #   （⚠ 我在端到端实跑时踩到 —— AST 自证只测了比对逻辑，⛔ 测不到取数这一行）。
    src_cols = [r[1] for r in c.execute(f"PRAGMA main.table_info({TABLE})").fetchall()]
    c.execute(f"INSERT INTO nb.{TABLE} SELECT * FROM main.{TABLE}")
    c.commit()
    n = c.execute(f"SELECT COUNT(*) FROM nb.{TABLE}").fetchone()[0]
    c.execute("DETACH DATABASE nb")
    c.close()

    # 验收: DDL / 索引 / 行数 / integrity
    v = sqlite3.connect(f"file:{dst_path}?mode=ro", uri=True, timeout=60)
    ddl = v.execute(
        f"SELECT sql FROM sqlite_master WHERE name='{TABLE}' AND type='table'").fetchone()[0]
    idx = v.execute(f"PRAGMA index_list({TABLE})").fetchall()
    qk = v.execute("PRAGMA quick_check").fetchone()[0]
    # ⚠ 不用 `pragma_table_info(...)` 表值函数 —— 本机 sqlite3 版本对它报 `near "notnull"`。
    # 改用 `PRAGMA table_info` 逐行取 notnull 标志(r[3])。
    _ti = v.execute(f"PRAGMA table_info({TABLE})").fetchall()
    nn = sum(1 for r in _ti if r[3] == 1)
    dst_cols = [r[1] for r in _ti]
    v.close()

    # ⚠⚠ 2026-09-27 加：**列序比对**（账本 `129`；普查 `recon-classwide` 点名的「单向守卫」）。
    #   ⭐ **双向夹逼**（准则 5）—— 只查「名字集合」对「顺序错但成员相同」失明，
    #      而**那正是 `INSERT ... SELECT *` 的耦合面**（列数相同 ⇒ 行数也会对得上 ⇒ 旧验收抓不到）。
    same_set = set(src_cols) == set(dst_cols)
    same_order = src_cols == dst_cols
    if not same_set:
        print(f"    ⛔ 列集合不同 —— 源 {src_cols!r} vs 目标 {dst_cols!r}")
    elif not same_order:
        print("    ⛔⛔ **列序不同 ⇒ SELECT * 已经静默串列**（列数相同、行数也对得上 ⇒ 旧验收抓不到）")
        print(f"        源序   = {src_cols!r}")
        print(f"        目标序 = {dst_cols!r}")
    ok = (("PRIMARY KEY" in ddl) and ("NOT NULL" in ddl) and len(idx) >= 1 and qk == "ok"
          and same_set and same_order)
    print(f"  {os.path.basename(dst_path)}")
    print(f"    行数={n:,}  NOT NULL 列={nn}  索引数={len(idx)}  quick_check={qk}")
    print(f"    DDL 含主键={'PRIMARY KEY' in ddl}  含 NOT NULL={'NOT NULL' in ddl}")
    print(f"    列序一致={same_order}  列集合一致={same_set}")
    print(f"    ⇒ {'✅ 合规' if ok else '❌ 不合规'}")
    return n if ok else -1


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    print(f"源: {src}\n目标: {dst}")
    return 0 if backup(src, dst) >= 0 else 1


if __name__ == "__main__":
    sys.exit(main())
