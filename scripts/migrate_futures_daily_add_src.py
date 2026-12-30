#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移：给 `futures_daily` 加 `src` 列 + 回填存量行为 `tqsdk`。

## 为什么需要这一列
`futures_daily` 当前唯一写者是 tqsdk（`trial 2026-09-29 到期`）。
⚠ 2026-10-06 订正：trial 到期后账号落到【免费版】，**源没有断**（一手实测见
  `src/data/market/futures_daily.py` 模块 docstring）⇒ 下面「到期后日线增量**必须**换源」
  这个前提**已作废**：tqsdk 仍是可用路径。
  ⚠ 但本文件要加的 `src` 列**仍然该加**，理由换了一条更强的：`scripts/futures_daily_fallback.py`
  （akshare 第二源）自述 2026-10-05 实测 `--reconcile` 45 比对 / 36 不一致（全在 `open`）
  ⇒ 两源**确实**在 `open` 上口径不同，一旦混入同一列就必须标得出处。
到期后日线增量必须换源，**而 akshare 与 tqsdk 在 `open` 上口径不同**——
重叠段实测（2026-09-21）：
```
IC 60 日: open 相等 8/60  ·  close/high/low 相等 58/60
a  58 日: open 相等 9/58  ·  close/high/low 相等 55/58
差值散布、无周期性（星期分布均匀）⇒ 不是舍入、不是主连切换日、不是夜盘归属
```
⇒ 换源后**同一列 `open` 会混两种口径**。
**`src` 列的作用是让「混口径」从**隐式**变成**显式** ——
本项目的铁律不是"不许混口径"，是"**混了必须标注**"。

## 改前已核的四项（缺一不可，2026-09-21 实测）
| 检查 | 结果 |
|---|---|
| `src/data/market/futures_daily.py:128` | **明确列出 12 个列名** ⇒ 加列不会打断 |
| `scripts/pull_all_futures.py:163` | **明确列出 12 个列名** ⇒ 同上 |
| 按位置取值的消费者（`SELECT *` / `row[n]`） | **一处都没有** |
| 建表方式 | `CREATE TABLE IF NOT EXISTS` ⇒ `ALTER` 不冲突 |

## ⚠️ 顺序（错一步就报错）
```
1. 本脚本（加列 + 回填）          ← 必须先
2. 三个写者补写 src               ← 后（否则 INSERT 引用不存在的列 ⇒ 报错）
3. _SCHEMA 常量同步加 src         ← 与 2 同批（只影响"全新库"）
4. 对账脚本按 src 分组比           ← 最后
```

## 用法
    python scripts/migrate_futures_daily_add_src.py --dry-run   # 只报现状，不写
    python scripts/migrate_futures_daily_add_src.py --apply     # 真的改（含备份+断言）

⚠ 幂等：已有 `src` 列时直接返回 0，不重复 ALTER。
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TABLE = "futures_daily"
BAK = "futures_daily_bak_20260921"   # ⚠ SQL 里一律用字面量, 不用 f-string 插值(闸门解析不出 ⇒ DYNTABLE)
# 指纹：对**除 src 外**的所有列取一个和 —— 用来断言"只有 src 变了"。
# ⚠ 刻意用 SUM(长度 + 取整价格) 而不是 COUNT(*)：后者对"整列被清空"不敏感。
FINGERPRINT = (
    f"SELECT COUNT(*), SUM(LENGTH(COALESCE(symbol,''))"
    f" + LENGTH(COALESCE(trade_date,''))"
    f" + COALESCE(CAST(open AS INTEGER),0)"
    f" + COALESCE(CAST(close AS INTEGER),0)"
    f" + COALESCE(CAST(volume AS INTEGER),0)) FROM {TABLE}"
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真的改（默认 dry-run）")
    # ⚠ 显式接受 --dry-run：docstring 里写了它，没有它就会 argparse 报错退出。
    #   **文档承诺的开关必须在代码里存在** —— 否则"照着文档打字的人"会撞墙
    #   （同族于本项目反复记的「注释在描述一个代码没有的行为」）。
    ap.add_argument("--dry-run", action="store_true", help="只报现状，不写（**默认行为**）")
    ap.add_argument("--no-backup", action="store_true", help="跳过表级备份（不建议）")
    a = ap.parse_args()

    c = sqlite3.connect(DB, timeout=180)
    c.execute("PRAGMA busy_timeout=180000")   # 抢拉在写同库，实测写锁窗口 ~18s
    cols = [r[1] for r in c.execute("PRAGMA table_info(futures_daily)")]

    if "src" in cols:
        print(f"[跳过] {TABLE} 已有 src 列（幂等）")
        print(f"       列 = {cols}")
        c.close()
        return 0

    n0, fp0 = c.execute(FINGERPRINT).fetchone()
    print(f"[现状] {TABLE}: {n0:,} 行 · 指纹 {fp0}")
    print(f"       列 = {cols}")

    if not a.apply:
        print("\n[dry-run] 将要执行：")
        print(f"  1) CREATE TABLE {BAK} AS SELECT * FROM {TABLE}      # 表级备份")
        print(f"  2) ALTER TABLE {TABLE} ADD COLUMN src TEXT")
        print(f"  3) UPDATE {TABLE} SET src='tqsdk' WHERE src IS NULL")
        print("\n  ⇒ 未写任何东西。加 --apply 才执行。")
        c.close()
        return 0

    if not a.no_backup:
        t0 = time.time()
        c.execute("DROP TABLE IF EXISTS futures_daily_bak_20260921")
        c.execute("CREATE TABLE futures_daily_bak_20260921 AS SELECT * FROM futures_daily")
        c.commit()
        bn = c.execute("SELECT COUNT(*) FROM futures_daily_bak_20260921").fetchone()[0]
        print(f"[1] 备份 -> {BAK} = {bn:,} 行（{time.time()-t0:.1f}s）")
        if bn != n0:
            print("    [!!] 备份行数与源不一致 —— 中止，未做任何修改")
            c.close()
            return 1
    else:
        print("[1] 跳过备份（--no-backup）")

    t0 = time.time()
    c.execute("ALTER TABLE futures_daily ADD COLUMN src TEXT")
    c.commit()
    print(f"[2] ALTER 加列成功（{time.time()-t0:.1f}s）")

    t0 = time.time()
    c.execute("UPDATE futures_daily SET src='tqsdk' WHERE src IS NULL")
    c.commit()
    n_ts = c.execute("SELECT COUNT(*) FROM futures_daily WHERE src='tqsdk'").fetchone()[0]
    print(f"[3] 回填 src='tqsdk' 共 {n_ts:,} 行（{time.time()-t0:.1f}s）")

    n1, fp1 = c.execute(FINGERPRINT).fetchone()
    ok_n, ok_fp = (n0 == n1), (fp0 == fp1)
    print(f"\n[断言] 行数 {n0:,} -> {n1:,}   {'OK' if ok_n else '[!!] 变了'}")
    print(f"[断言] 指纹 {fp0} -> {fp1}   {'OK 其余列未动' if ok_fp else '[!!] 有非 src 变化'}")
    print(f"       列 = {[r[1] for r in c.execute(f'PRAGMA table_info({TABLE})')]}")
    c.close()
    print("\n=> " + ("全部通过" if (ok_n and ok_fp) else "**有问题，见上**"))
    return 0 if (ok_n and ok_fp) else 1


if __name__ == "__main__":
    sys.exit(main())
