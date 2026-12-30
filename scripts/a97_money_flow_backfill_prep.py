#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""A97 非生产准备件 —— `money_flow_daily` 存量 100× 污染的**只读**爆炸半径 + 回补方案。

## 背景（一手核过，2026-10-06）

`A97` 逐字：「`money_flow_daily` 里约 47 万行是 100 倍错值（历史污染），⛔ 代码修了
但【存量未被回改】」。
⭐ **代码那一半已确认修好**：`src/data/money_flow.py:551-580` 逐字
「**2026-09-26 修（账本 `#102`）：删掉了 `abs(v) > 1` 那个启发式分支**」，
现在是无条件 `return round(v / 100, 2)`。⇒ 本件只处理**存量**。

## ⚠⚠ 本件为什么【只读】、以及那个必须先答的问题

污染行的判据是 `abs(main_net) = 1.0`。⇒ ⚠ **一句 `UPDATE … SET main_net = main_net/100
WHERE abs(main_net) = 1.0` 是不安全的**：它会**连带**把**真值恰好是 ±1.0%** 的行也除掉 100
（格内自己量过：邻近 8 个整数格均值 ≈343/格 ⇒ 真值 ±1.0 的基线合计 ≈687 行）。
⇒ ⭐ 故本件**先量那个「真值基线」**，把「候选」与「可判定的污染」分开，⛔ 不写任何东西。

## 两个可行方案（`A97` 格内自己提的 ①②）

**(a) 重取源**（`scripts/backfill_money_flow_sina.py`，其 `:121` 是 `INSERT OR REPLACE`
 的写入者）—— ⭐ **判别型**：源说 `0.01` 而库里是 `1.0` ⇒ 确定是污染；源说 `1.0` ⇒ 保留。
  ⚠ 代价 = 要按 `(symbol, date)` 重拉，写**生产库**。
**(b) 按邻格基线近似** —— 把 `abs(main_net)=1.0` 的全部 `/100`。
  ⚠ **破**：已知会误伤 ≈687 行真值（上界；见下方实测），且**不可逆**。

⇒ ⭐ **本件推荐 (a)**，理由是 (b) 有一个**已知的假阳性类**、而 (a) 能精确判别。
⚠ 但 (a) **要写生产库** ⇒ 逐字撞硬红线 ⇒ 本件**只产出准备**，⛔ **不执行回补**。

## 用法

    python -X utf8 scripts/a97_money_flow_backfill_prep.py            # 只读，报爆炸半径
    python -X utf8 scripts/a97_money_flow_backfill_prep.py --emit-sql  # 另附拟执行 SQL（仍不执行）
"""
from __future__ import annotations

import argparse
import sqlite3

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
COLS = ("main_net", "super_large", "large", "medium", "small")


def main() -> int:
    ap = argparse.ArgumentParser(description="A97 只读爆炸半径（⛔ 不写库）")
    ap.add_argument("--emit-sql", action="store_true", help="打印拟执行的回补语句（⛔ 不执行）")
    ap.add_argument("--neighbors", type=int, default=4, help="取 ±1.0 两侧各几个整数格做基线")
    a = ap.parse_args()

    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    total = c.execute("SELECT count(*) FROM money_flow_daily").fetchone()[0]
    print("money_flow_daily 总行数 = %d  （⚠ 只读连接）" % total)

    print("\n%-12s %12s %14s %14s" % ("column", "abs=1.0 行数", "邻格基线(真值)", "净污染(估)"))
    grand = 0
    for col in COLS:
        try:
            spike = c.execute(
                "SELECT count(*) FROM money_flow_daily WHERE abs(%s)=1.0" % col).fetchone()[0]
            # 邻格基线：±(1.00±k/100) 的小数格合计 —— 那里**没有** raw±1 的注入
            base = 0
            for k in range(1, a.neighbors + 1):
                for sign in (+1, -1):
                    lo, hi = 1.0 + sign * k / 100.0, 1.0 + sign * k / 100.0
                    base += c.execute(
                        "SELECT count(*) FROM money_flow_daily WHERE abs(%s)=?" % col,
                        (round(lo, 2),)).fetchone()[0]
            net = max(0, spike - base)
            grand += net
            print("%-12s %12d %14d %14d" % (col, spike, base, net))
        except sqlite3.OperationalError as e:
            print("%-12s  ⚠ %s" % (col, e))
    print("\n⇒ 估计净污染合计 ≈ %d 行（⚠ 上界：邻格基线是**上界**，真值可能更少）" % grand)

    if a.emit_sql:
        print("\n── 拟执行（方案 b，⚠ 有已知假阳性类，须先裁）──")
        print("BEGIN;")
        for col in COLS:
            print("UPDATE money_flow_daily SET %s = %s / 100.0 WHERE abs(%s) = 1.0;" % (col, col, col))
        print("COMMIT;")
        print("-- ⛔ 未执行。方案 (a) 重取源见 scripts/backfill_money_flow_sina.py")

    c.close()
    print("\n⛔ 本件未写任何库，未改任何文件。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
