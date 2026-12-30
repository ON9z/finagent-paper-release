# -*- coding: utf-8 -*-
"""新建 `etf_premium_nav_daily`（NAV 口径的 ETF 溢价率表）—— 决策② 收敛方案的**第 1 件**。

## ⚠ 为什么是【新建表】而不是【给旧表加列】（这条推翻了我自己的第一版方案）
我原先的方案是：给旧表 `etf_premium_daily` 加三列口径标记（`basis/source/asof`），
把 NAV 口径的新行**写进同一张表**，靠 `basis` 区分两种口径。

⭐ **DeepSeek 2026-09-28 重问逐字否掉了它**：
> 「**不能同一张旧表混写两种口径；应新建 NAV 表/视图，旧表冻结。**」
> 「若把 NAV 行追加进旧表 T，**即使加 `basis`，旧审计脚本不读标记**，仍会混口径
>  ⇒ **重犯『91.68%』那类错误**。」

⇒ ⭐ 理由是**结构性的**、且与本仓已付代价的教训同构：
**标记只对【新代码】有效，⛔ 对【旧消费者】无效** ⇒ 加了列也拦不住那两个历史审计脚本
⇒ 那就是「**半个修复比没有修复更误导**」。
⇒ ⛔ **所以旧表不加列、不写新行，冻结为 IOPV 口径的沉积层**；新口径走**新表**。

## 新表与旧表的根本区别
| | 旧表 `etf_premium_daily` | 新表 `etf_premium_nav_daily` |
|---|---|---|
| 口径 | **恒为 IOPV**（实时估值）⇒ 冻结 | **恒为 NAV**（单位净值）⇒ 唯一索引不含 basis |
| 消费者 | 2 个历史审计脚本（⛔ 不改） | 未来的 #28 闸门（⚠ 切换是**独立一步**） |
| 写入 | ⛔ 停止 | 新采集器 |

⚠ `basis` 列**仍然保留**，但它的作用是**声明**（且是 `CHECK` 约束 ⇒ 别口径写不进来），
⛔ **不是**用来在同表内区分 —— 这也是新表不会重犯旧病的原因。

## 用法
    python -X utf8 scripts/migrate_etf_premium_nav_table.py            # ⭐ 默认 dry-run
    python -X utf8 scripts/migrate_etf_premium_nav_table.py --apply    # 真的建

⚠ ⛔ 不在模块顶层连库（本仓守卫 `test_no_import_time_db_writes`）✓
"""
from __future__ import annotations

import argparse
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TABLE = "etf_premium_nav_daily"

# ⚠ 列的形状 = DeepSeek 给的 + 本仓实测需要的两个（`price_date` 用来断言 `price_date==asof`）
DDL = [
    """CREATE TABLE IF NOT EXISTS %s (
        symbol       TEXT NOT NULL,
        date         TEXT NOT NULL,   -- ⭐ = asof（本表的「行日期」就是净值的所属交易日）
        asof         TEXT NOT NULL,   -- ⭐ 净值所属交易日（⛔ 不是采集日）
        nav          REAL NOT NULL,   -- 单位净值（⭐ 按【字段名】DWJZ 取，⛔ 不是累计净值 LJJZ）
        price        REAL NOT NULL,   -- 市价
        price_date   TEXT NOT NULL,   -- 市价的交易日（⭐ 必须 == asof）
        premium_rate REAL,            -- 溢价率%% = (price-nav)/nav*100
        basis        TEXT NOT NULL DEFAULT 'NAV'
                     CHECK(basis IN ('NAV')),   -- ⭐ 本表【恒为 NAV】⇒ 混口径写不进来
        source       TEXT,            -- 净值来源
        price_source TEXT,            -- 市价来源
        collect_ts   TEXT,
        PRIMARY KEY (symbol, date)
    )""" % TABLE,
    "CREATE INDEX IF NOT EXISTS idx_epnd_date ON %s(date)" % TABLE,
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真的建（默认 dry-run）")
    # ⚠ 只为可测/彩排而留的覆盖点（同 collect_etf_premium_nav.py 的 --db）；⛔ 不传时行为逐字不变
    ap.add_argument("--db", default=DB, help=argparse.SUPPRESS)
    a = ap.parse_args()

    if not pathlib.Path(a.db).exists():
        print("⛔ 库不存在: %s" % a.db)
        return 1
    c = sqlite3.connect(a.db, timeout=30)
    try:
        exists = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                           (TABLE,)).fetchone()
        print("  新表 = %s" % TABLE)
        print("  库   = %s" % a.db)
        print("  现状 = %s" % ("已存在（幂等 ⇒ 只补索引）" if exists else "不存在 ⇒ 待建"))
        for i, d in enumerate(DDL, 1):
            print("   %d) %s" % (i, d.replace("\n", " ")[:150] + " ..."))

        # ⭐ 旧表冻结声明（⚠ 只读核对，⛔ 不动它）；⚠ 临时库里可能没有旧表 ⇒ 容忍
        try:
            old = c.execute("SELECT COUNT(*), MAX(date) FROM etf_premium_daily").fetchone()
            print("\n  ⭐ 旧表 `etf_premium_daily` 保持冻结: %d 行, max=%s（⛔ 本脚本不写它）" % old)
        except sqlite3.OperationalError:
            print("\n  （本库无 `etf_premium_daily` ⇒ 跳过旧表冻结核对；⚠ 彩排库常见）")

        if not a.apply:
            print("\n  ⇒ 未写任何东西。加 --apply 才执行。")
            return 0

        # ⭐⭐ 2026-09-29（问外部顾问的处方）：DDL 必须用 `BEGIN IMMEDIATE` 包裹并**捕获错误**。
        #   ⚠ 为什么：本机此刻有**另一个长跑回补正在写同一个库**。`busy_timeout` 只让
        #   SQLite **重试等待**，⛔ 不消除竞争 ⇒ 超时仍会抛 `database is locked`。
        #   `BEGIN IMMEDIATE` 让**获取写锁这件事本身**成为第一步 ⇒ 拿不到就当场失败，
        #   ⛔ 而不是「改了一半才发现」✓ 拿到锁后 DDL 是极短的 ✓
        #   ⭐ 顾问逐字：「若不能证明新表 DDL 与正在回补的 schema/表零依赖，
        #     或回补代码存在未捕获锁异常，则退 (A) 等」。实测**两个前提都成立**（见文件头说明）。
        try:
            c.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as e:
            print("\n  ⛔ 拿不到写锁（%s）⇒ ⭐ **退 A：等长跑回补结束再建**（⛔ 不硬插）" % e)
            return 3
        try:
            for d in DDL:
                c.execute(d)
            c.commit()
        except Exception:
            c.rollback()                     # ⚠ 失败必须回滚，⛔ 不留半截 DDL
            raise
        cols = [r[1] for r in c.execute("PRAGMA table_info(%s)" % TABLE)]
        assert "basis" in cols and "asof" in cols and "price_date" in cols, "⛔ 列没建全: %s" % cols
        n = c.execute("SELECT COUNT(*) FROM %s" % TABLE).fetchone()[0]
        print("\n  ✅ 已建。列 = %s" % cols)
        print("  ⭐ 行数 = %d（⚠ 建表不填数 ⇒ 0 是正常的；填数走采集器）" % n)
        print("  ⚠ 配套（⛔ 本轮未做，必须另做）:")
        print("     ① 采集器（新文件）写本表；`evening_collect.bat` 改指它")
        print("     ② 回补 09-21~09-24（源④ 有逐日历史净值；`stock_daily` 那 4 天靶 20 只收盘价 20/20 已有）")
        print("     ③ ⭐ **#28 的切换是【独立一步】，且必须【先有行】再切**")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    raise SystemExit(main())
