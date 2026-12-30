#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""A3 非生产准备件 —— 把 zzshare 的 `finance_pit`（真 PIT 财务）落到【非生产】库。

## 为什么有这个脚本

账本 `A3` 的步骤 2-3 = 「建 PIT 表 + 重跑基本面因子」，而它逐字撞本仓硬红线
「⛔ 不写生产库结构」。本仓**既有的**处置协议（`docs/audit-staleness-20260925/
deepseek-anchor-id-and-priority-20261004.md:268`）逐字：

> 「先做非生产准备（可跑脚本 + dry-run 证据 + 回滚 + 目标表/行数/影响报告 +
>   只读校验），然后停下等点名。**动手条件**：只在临时库 / 只读副本 / 本地
>   DuckDB / parquet 上跑；产出迁移脚本、dry-run 日志、回滚脚本、验收查询。
>   **停手条件**：需要连接生产写凭据、执行 DDL/DML、修改生产表/视图/权限时停。」

⇒ ⭐ 本脚本就是那份「非生产准备」。它 **⛔ 拒绝**把 `--db` 指向生产库（见 `_assert_not_prod`）。

## 数据源（一手核过，2026-10-06）

`DataApi.SHORTCUTS['finance_pit']`（从**已安装的包本身**读出，⛔ 不是抄账本散文）：

    ('v3/fundamentals/{table}/pit/{trade_date}', ['table', 'trade_date'],
     finance_data_to_df,
     'Point-in-time 查询：给定交易日，返回每只股票在该日之前最新已发布的财务数据（回测核心）')

⇒ ⭐ **供应商自己的 docstring 就写明 as-of 语义**。
实测 `finance_pit('income','2026-09-30')` = `(5521, 26)`、`('2026-07-01')` = `(5504, 26)`
（与账本 2026-09-17 记的 5,521 / 5,504 **逐个吻合**）。
返回列里带 **`pubDate`（公告日）** 与 **`statDate`（报告期）** ⇒ ⭐ 这正是
`fund_holdings` / `fundamentals` 缺的那个字段，也是 `revenue_growth` 死于其上的那个坑。

## 表形状（长表，⛔ 不是每表一宽表）

各表列数差异极大（`balance` 71 / `income` 26 / `indicator` 18 / `valuation` 12），
且 `finance_pit` 只返回「该 as-of 当天看得到的」，宽表会随源改列而炸。
故落成**长表**，把原始行整体存进 `payload_json`：

    finance_pit(table_name TEXT, as_of TEXT, code TEXT, statDate TEXT,
                pubDate TEXT, payload_json TEXT,
                PRIMARY KEY (table_name, as_of, code))

⭐ 这样 as-of join 只要 `WHERE as_of <= :d GROUP BY code HAVING max(as_of)`，
⛔ 不需要在 DDL 里钉任何财务字段。

## 用法

    python -X utf8 scripts/finance_pit_prep.py --dry-run
    python -X utf8 scripts/finance_pit_prep.py --db logs/tmp/finance_pit_prep.db \\
        --tables income --asof 2026-09-30,2026-07-01
    python -X utf8 scripts/finance_pit_prep.py --rollback-file logs/tmp/rollback.sql

⚠ 本脚本**只读上游、只写 `--db` 指向的那个文件**（默认 `logs/tmp/`，被 git-ignore）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ⛔ 生产库：这些路径**永远**不接受作为 --db（本脚本的全部意义就是不碰它们）。
PROD_DBS = {
    os.path.normcase(os.path.abspath("<EXCLUDED_DATA_ROOT>/database/market_data.db")),
    os.path.normcase(os.path.abspath("<EXCLUDED_DATA_ROOT>/database/agent_memory.db")),
    os.path.normcase(os.path.abspath("<EXCLUDED_DATA_ROOT>/minute_bars.db")),
}

TABLES = ("income", "balance", "cash_flow", "indicator", "valuation")

DDL = """
CREATE TABLE IF NOT EXISTS finance_pit (
    table_name   TEXT NOT NULL,
    as_of        TEXT NOT NULL,
    code         TEXT NOT NULL,
    statDate     TEXT,
    pubDate      TEXT,
    payload_json TEXT NOT NULL,
    ingest_ts    TEXT NOT NULL,          -- ⭐ 顾问 Q1：落地时刻（与 as_of 分开记）
    payload_hash TEXT NOT NULL,          -- ⭐ 顾问 Q1：内容指纹，用于发现源改了值却同名
    PRIMARY KEY (table_name, as_of, code)
)
"""
# ⭐ 顾问 Q1：PK `(table_name, as_of, code)` 不适合按 code 做 as-of join ⇒ 补一条
INDEX_DDL = ("CREATE INDEX IF NOT EXISTS idx_finance_pit_code_asof "
             "ON finance_pit(table_name, code, as_of DESC)")

ACCEPTANCE = [
    ("入库总行数", "SELECT count(*) FROM finance_pit"),
    ("按表 × as-of 分组行数",
     "SELECT table_name, as_of, count(*) FROM finance_pit GROUP BY 1,2 ORDER BY 1,2"),
    ("pubDate 非空率（PIT 锚）",
     "SELECT table_name, sum(pubDate IS NOT NULL AND pubDate<>'')*1.0/count(*) "
     "FROM finance_pit GROUP BY 1"),
    ("无前视抽查：某 as-of 的 max(statDate) 必须 <= 该 as-of 所在报告期",
     "SELECT as_of, max(statDate) FROM finance_pit GROUP BY 1 ORDER BY as_of"),
    # ⭐ 顾问 Q1(c)：覆盖/缺失必须**显式可查**，⛔ 不能靠"没查到=没有"
    ("覆盖：每 as-of 的 code 数（⚠ 稀疏源下必须看这一列，⛔ 别看总数）",
     "SELECT table_name, as_of, count(distinct code) FROM finance_pit GROUP BY 1,2 ORDER BY 2"),
    ("陈旧度：每 as-of 相对 max(pubDate) 的滞后天数",
     "SELECT as_of, max(pubDate), cast(julianday(as_of)-julianday(max(pubDate)) as int) d "
     "FROM finance_pit GROUP BY as_of ORDER BY as_of"),
]


def _assert_not_prod(path: str) -> str:
    """⛔ 把生产库挡在门外。返回规范化后的绝对路径。"""
    ap = os.path.normcase(os.path.abspath(path))
    if ap in PROD_DBS:
        raise SystemExit("⛔ 拒绝：--db 指向生产库 %s。本脚本只写非生产副本。" % path)
    return ap


def _fetch(table: str, asof: str):
    from src.data.sources.zzshare_client import get_api

    api = get_api()
    if api is None:
        raise RuntimeError("zzshare 不可用（get_api() 返回 None）—— ⛔ 不把「打不开」写成「没有」")
    return api.finance_pit(table, asof)


def run(db: str, tables, asofs, dry_run: bool) -> int:
    db_ap = _assert_not_prod(db)
    conn = None if dry_run else sqlite3.connect(db_ap)
    if conn is not None:
        conn.execute(DDL)
        conn.execute(INDEX_DDL)

    total, report = 0, []
    for table in tables:
        for asof in asofs:
            df = _fetch(table, asof)
            n = int(getattr(df, "shape", (0,))[0])
            cols = list(getattr(df, "columns", []))
            ingest_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            rows = []
            if n:
                for rec in df.to_dict("records"):
                    code = str(rec.get("code", ""))
                    payload = json.dumps(rec, ensure_ascii=False, default=str)
                    rows.append((table, asof, code,
                                 rec.get("statDate"), rec.get("pubDate"), payload,
                                 ingest_ts, hashlib.sha256(payload.encode("utf-8")).hexdigest()))
            total += len(rows)
            report.append((table, asof, n, len(cols), "pubDate" in cols, len(rows)))
            if conn is not None and rows:
                conn.executemany(
                    "INSERT OR REPLACE INTO finance_pit VALUES (?,?,?,?,?,?,?,?)", rows)
                conn.commit()
            print("  %-10s as-of %s  fetched=%5d cols=%2d pubDate=%-5s written=%5d"
                  % (table, asof, n, len(cols), "pubDate" in cols, len(rows)))

    if conn is not None:
        print("\n── 验收查询 ──")
        for label, sql in ACCEPTANCE:
            got = conn.execute(sql).fetchall()
            print("  %s: %s" % (label, got[:8]))
        conn.close()
    print("\n%s: fetched_rows=%d  db=%s"
          % ("DRY-RUN（⛔ 未落盘）" if dry_run else "已落盘", total,
             "(none)" if dry_run else db_ap))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="A3 非生产准备件：finance_pit → 非生产库")
    p.add_argument("--db", default="logs/tmp/finance_pit_prep.db")
    p.add_argument("--tables", default="income")
    p.add_argument("--asof", default="2026-09-30,2026-07-01")
    p.add_argument("--dry-run", action="store_true", help="只取数、报行数，⛔ 不落盘")
    p.add_argument("--rollback-file", help="把回滚语句写到这个文件后退出（⛔ 不碰库）")
    a = p.parse_args()

    if a.rollback_file:
        with open(a.rollback_file, "w", encoding="utf-8") as fh:
            fh.write("-- A3 回滚：删掉本准备件建的整张表（⛔ 不触碰任何既有表）\n"
                     "DROP TABLE IF EXISTS finance_pit;\n")
        print("已写回滚脚本: %s" % a.rollback_file)
        return 0

    tables = [t.strip() for t in a.tables.split(",") if t.strip()]
    bad = [t for t in tables if t not in TABLES]
    if bad:
        raise SystemExit("⛔ 未知表名 %s（合法：%s）" % (bad, list(TABLES)))
    asofs = [d.strip() for d in a.asof.split(",") if d.strip()]
    return run(a.db, tables, asofs, a.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
