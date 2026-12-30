#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""A3 步骤 2 的【落地】件：把已验证的 PIT 快照表从暂存库搬进生产库。

## 为什么是这个形状（而不是重跑 ingest）

`scripts/finance_pit_ingest.py` 支持 `--allow-prod`，本可以直接写生产。⛔ 但不能：
它的 `--resume` 读的是**目标库**里的 `finance_pit_coverage`，而生产库里那张表还不存在
⇒ `--resume` 会**重拉全部 172 个 (表, as-of)**（又一次 ~5 小时的上游调用 + 一次可能与
暂存库不同的快照）。⭐ 而暂存库那份**已经过了验收**（`--replay-check` 100/100、
`pubDate > as_of` = 0、覆盖表非 ok = 0）⇒ 搬它，⛔ 不重取。

## 为什么只建**新**对象（风险等级最低的一类生产写）

本件只 `CREATE` 三个**不存在**的对象并往里灌数据，⛔ 不碰任何既有表/列/行。
⇒ 回滚 = 三条 `DROP`，**完整且无损**（回滚脚本随本件一起落盘）。

## 为什么按 (表, as-of) 分批提交

生产库是 **WAL** 且有活守护进程在写。一次巨型事务会把写锁持有到分钟级
（本仓教训：`commit()` 的位置 = 写锁持有时长 ⇒ 长事务饿死别的写者）
⇒ 按 (table_name, as_of) 逐块提交，共 172 笔，每笔 ~4.4K 行。

## 用法

    python -X utf8 scripts/finance_pit_land_prod.py --dry-run      # 默认，⛔ 不写
    python -X utf8 scripts/finance_pit_land_prod.py --apply        # 真写

⚠ 验收（本件自己跑，⛔ 不自证）：
  · 双向 `EXCEPT`（stage 有 prod 无 / prod 有 stage 无）都必须为 **0 行**
  · 逐 (表, as-of) 的 `count(*)` 与 `sum(length(payload_json))` 全等
  · 搬完再跑上游那份只读报告 `finance_pit_ingest.py --report --db <prod>`
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ⭐ DDL 只此一份：从 ingest 件 import，⛔ 不在本文件里抄第二份（抄了必然分叉）
from finance_pit_ingest import DDL, INDEX_DDL, COVERAGE_DDL, VIEW_DDL  # noqa: E402

PROD_DEFAULT = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
STAGE_DEFAULT = "logs/tmp/finance_pit_stage.db"

ROLLBACK = """-- A3 步骤2 回滚：删掉本件新建的三个对象（⛔ 不碰任何既有对象）
DROP VIEW  IF EXISTS v_finance_pit_asof_latest;
DROP TABLE IF EXISTS finance_pit;
DROP TABLE IF EXISTS finance_pit_coverage;
"""


def _objects(conn) -> list:
    return sorted(r[0] for r in conn.execute(
        "SELECT type || ':' || name FROM sqlite_master "
        "WHERE name LIKE 'finance_pit%' OR name LIKE 'v_finance_pit%'"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default=STAGE_DEFAULT)
    ap.add_argument("--prod", default=PROD_DEFAULT)
    ap.add_argument("--apply", action="store_true", help="⛔ 不传 = dry-run")
    ap.add_argument("--dry-run", action="store_true", help="显式空跑（与 --apply 互斥）")
    ap.add_argument("--allow-partial", action="store_true",
                    help="允许目标对象已存在（=从被打断处续跑；全件按主键 INSERT OR REPLACE，幂等）")
    ap.add_argument("--rollback-file", default="")
    a = ap.parse_args()
    if a.apply and a.dry_run:
        raise SystemExit("⛔ --apply 与 --dry-run 互斥")

    if os.path.abspath(a.stage) == os.path.abspath(a.prod):
        raise SystemExit("⛔ --stage 与 --prod 是同一个文件")
    for p in (a.stage, a.prod):
        if not os.path.exists(p):
            raise SystemExit("⛔ 文件不存在：%s" % p)

    stg = sqlite3.connect("file:%s?mode=ro" % a.stage, uri=True)
    pairs = stg.execute("SELECT table_name, as_of, count(*) FROM finance_pit "
                        "GROUP BY 1,2 ORDER BY 1,2").fetchall()
    n_cov = stg.execute("SELECT count(*) FROM finance_pit_coverage").fetchone()[0]
    n_all = sum(r[2] for r in pairs)
    print("暂存库：%d 个 (表, as-of) · %d 行 · coverage %d 行" % (len(pairs), n_all, n_cov))

    conn = sqlite3.connect(a.prod)
    conn.execute("PRAGMA busy_timeout=120000")
    before = _objects(conn)
    print("生产库现有相关对象（应为空）：%s" % (before or "（无）"))
    if before and not a.allow_partial:
        raise SystemExit("⛔ 生产库里已经有这些对象了 —— ⛔ 本件只在空位上建，先人工看清楚"
                         "（若那是本件上一次被打断留下的 ⇒ 加 --allow-partial 续跑）")

    if not a.apply:
        print("\n[dry-run] 将执行：CREATE 三个对象 + 按 %d 块灌 %d 行。"
              "加 --apply 才写。" % (len(pairs), n_all))
        conn.close(); stg.close()
        return 0

    rb = a.rollback_file or ("logs/tmp/rollback_finance_pit_%s.sql"
                             % datetime.now().strftime("%Y%m%d-%H%M%S"))
    os.makedirs(os.path.dirname(rb) or ".", exist_ok=True)
    with open(rb, "w", encoding="utf-8", newline="\n") as f:
        f.write(ROLLBACK)
    print("回滚脚本：%s" % rb)

    for ddl in (DDL, COVERAGE_DDL, VIEW_DDL):
        conn.execute(ddl)
    conn.commit()

    conn.execute("ATTACH DATABASE ? AS stg", (os.path.abspath(a.stage),))
    # ⚠ 显式列名 + 两侧列序断言：`SELECT *` 配位置解包(=`INSERT INTO t SELECT *`)是
    #   this repo 记过的实伤形状 —— 上游一 ALTER 加列，位置就静默错位。
    cols = {}
    for t_ in ("finance_pit", "finance_pit_coverage"):
        cs_stg = [r[1] for r in conn.execute("PRAGMA stg.table_info(%s)" % t_)]
        cs_prd = [r[1] for r in conn.execute("PRAGMA main.table_info(%s)" % t_)]
        if cs_stg != cs_prd:
            raise SystemExit("⛔ %s 两侧列不一致：stage=%s prod=%s" % (t_, cs_stg, cs_prd))
        cols[t_] = ", ".join(cs_stg)
        print("  %s 列（两侧一致）：%d 个" % (t_, len(cs_stg)))
    C_FIT, C_COV = cols["finance_pit"], cols["finance_pit_coverage"]

    done = 0
    for i, (t, d, n) in enumerate(pairs, 1):
        conn.execute("INSERT OR REPLACE INTO finance_pit (%s) "
                     "SELECT %s FROM stg.finance_pit WHERE table_name=? AND as_of=?"
                     % (C_FIT, C_FIT), (t, d))
        conn.commit()
        done += n
        if i % 25 == 0 or i == len(pairs):
            print("  ... %d/%d 块  %d/%d 行" % (i, len(pairs), done, n_all))
    conn.execute("INSERT OR REPLACE INTO finance_pit_coverage (%s) "
                 "SELECT %s FROM stg.finance_pit_coverage" % (C_COV, C_COV))
    conn.commit()
    conn.execute(INDEX_DDL)          # ⚠ 数据灌完再建索引（先建会拖慢每一笔插入）
    conn.commit()
    conn.execute("DETACH DATABASE stg")

    # ── 验收：双向 EXCEPT（⛔ 不是抽一行看值）─────────────────────────────
    conn2 = sqlite3.connect(a.prod)
    conn2.execute("PRAGMA busy_timeout=120000")
    conn2.execute("ATTACH DATABASE ? AS stg", (os.path.abspath(a.stage),))
    # ⚠ 列清单 ⛔ **不带括号**：SQLite 的 row-value `(a,b,c)` 只许出现在【比较】里，
    #   当【复合 SELECT（EXCEPT）的结果列】会报 `row value misused`（2026-10-06 实撞）。
    key = "table_name, as_of, code, ingest_seq, payload_hash"
    only_stage = conn2.execute(
        "SELECT count(*) FROM (SELECT %s FROM stg.finance_pit EXCEPT SELECT %s FROM main.finance_pit)"
        % (key, key)).fetchone()[0]
    only_prod = conn2.execute(
        "SELECT count(*) FROM (SELECT %s FROM main.finance_pit EXCEPT SELECT %s FROM stg.finance_pit)"
        % (key, key)).fetchone()[0]
    grp_a = conn2.execute("SELECT table_name, as_of, count(*), sum(length(payload_json)) "
                          "FROM stg.finance_pit GROUP BY 1,2").fetchall()
    grp_b = conn2.execute("SELECT table_name, as_of, count(*), sum(length(payload_json)) "
                          "FROM main.finance_pit GROUP BY 1,2").fetchall()
    cov_a = conn2.execute("SELECT count(*) FROM stg.finance_pit_coverage").fetchone()[0]
    cov_b = conn2.execute("SELECT count(*) FROM main.finance_pit_coverage").fetchone()[0]
    print("\n── 验收 ──")
    print("  双向 EXCEPT：仅暂存有=%d  仅生产有=%d   （两者都必须 0）" % (only_stage, only_prod))
    print("  逐 (表,as-of) 计数+长度是否全等：%s" % ("是" if grp_a == grp_b else "⛔ 否"))
    print("  coverage 行数：暂存=%d 生产=%d %s" % (cov_a, cov_b, "✓" if cov_a == cov_b else "⛔"))
    ok = (only_stage == 0 and only_prod == 0 and grp_a == grp_b and cov_a == cov_b)
    print("  生产库现有相关对象：%s" % (_objects(conn) or "（无）"))
    conn2.close(); conn.close(); stg.close()
    print("\n%s" % ("✅ 落地完成且双向对账通过" if ok else "⛔ 对账不通过 —— 按回滚脚本撤销"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
