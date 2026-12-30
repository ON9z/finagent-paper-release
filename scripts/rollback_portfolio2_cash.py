#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""回滚 `portfolio_2` 的现金偏差（**一次性**；用户 2026-09-26 逐条授权）。

## 这是什么

2026-09-26 我做自证时**误写生产库 3 次**，`portfolio_2.cash` 被加了 **59,498.01**
（`509954.59` → `569452.6000000001`）。本脚本把它退回去。

## ⚠⚠ 为什么单写一个脚本，⛔ 不直接 `UPDATE`

因为**上一次事故的根因**就是「路径怎么决定」 —— 本仓 `HANDOFF §1 第 12 条` 逐字：
> ⛔⛔ **跑任何脚本之前，先问：它靠什么决定【连哪个库 / 写哪个路径】？**
> ① 读 **模块级常量 / 环境变量 / 参数** ⇒ 那些注入手段有效 ✓

⇒ ⭐ 所以这里 `DB` 是**模块级常量**（可 `monkeypatch` ⇒ **可测**），⛔ 不写进函数体内。
⚠ 并且脚本**把解析后的绝对路径打印出来** —— ⭐ 让「它连的是哪个库」在输出里**看得见**。

## ⭐⭐ 结构性安全：它**不可能**重复跑

两次**前置断言**，任一不成立就退出且**一行都不改**：

    ① 当前 cash 必须【恰好等于】`EXPECT_BEFORE`（= 事故后的值，已落盘在
       `<EXCLUDED_DATA_ROOT>/backup/rollback_portfolio2_cash_*.tsv`）
    ② 权威快照（`sim_daily_snapshots`，连续 8 个交易日）必须是 `EXPECT_AFTER`

⇒ ⭐ 第一次跑完之后 ① 就不成立 ⇒ **再跑一次什么都不做**（不是靠"人记得别跑第二遍"）。
⚠ 这条是照 `rollback_300438.py` 的 `#64` 加固学的：**幂等要做成结构性保证**。

## 权威源（⛔ 不是"我记的数"）

`sim_daily_snapshots` 里 `portfolio_id=2` 连续 8 个交易日（2026-09-17…09-24）
`cash = total_value = 509954.59`、`positions_value = 0`、`cumulative_pnl = 9954.59`。

⚠ **一条我未核的**：`sim_trades` 里 `portfolio_id=2` 的**净现金流 = 0**
（`coalesce(sum(case when direction='BUY' then -amount else amount end),0)`），
而 `sim_trades.portfolio_id` 的实际取值是**整数 `1`/`2`**，⛔ 不是字符串 `portfolio_2`。
⇒ ⭐ 所以「`500000 → 509954.59` 那 `+9954.59` 从哪来」**我未能从成交解释**。
⚠ 但**这不影响本脚本**：本脚本的目标是**回到权威快照记录的那个值**，
⛔ 不是"算出一个正确的值"。⚠ 那 `9954.59` 的来源**另案**（已记在决策页）。

## 用法

    python -X utf8 scripts/rollback_portfolio2_cash.py            # 预览（⛔ 默认不改）
    python -X utf8 scripts/rollback_portfolio2_cash.py --apply    # 真的执行

⚠ 手动运维脚本：⛔ 禁止接入调度（与 `rollback_300438.py` 同规矩）。
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

# ⚠ 模块级常量 ⇒ ⭐ 可注入 ⇒ 可测（⛔ 不放进函数体内 —— 那正是上次事故的根因）
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PORTFOLIO_ID = 2
EXPECT_BEFORE = 569452.6000000001     # ⚠ 事故后的值（已落盘留档）
EXPECT_AFTER = 509954.59              # ⭐ 权威快照的值
SNAP_AUTHORITY = ("select cash, total_value, positions_value from sim_daily_snapshots "
                  "where portfolio_id=? order by date desc limit 1")


def _survey(c) -> tuple:
    cur = c.execute("select cash, initial_capital from sim_portfolios where id=?", (PORTFOLIO_ID,)).fetchone()
    snap = c.execute(SNAP_AUTHORITY, (PORTFOLIO_ID,)).fetchone()
    return cur, snap


def main(argv=None) -> int:
    if os.environ.get("FINAGENT_SCHEDULED") == "1":
        raise SystemExit("⚠ 手动运维脚本，禁止接入调度运行（FINAGENT_SCHEDULED=1）")

    ap = argparse.ArgumentParser(description="回滚 portfolio_2 现金偏差（一次性；结构性幂等）")
    ap.add_argument("--apply", action="store_true", help="真的执行。⛔ 不加就只有预览。")
    a = ap.parse_args(argv)

    # ⭐ 把「它连的是哪个库」打印出来 —— 让目标在输出里看得见
    resolved = Path(DB)
    print("=== 目标 ===")
    print("  DB（模块常量 DB，可注入）=", DB)
    print("  解析为绝对路径            =", resolved.resolve())
    print("  存在 =", resolved.exists(), "| 字节 =", resolved.stat().st_size if resolved.exists() else "-")
    print("  ⚠ 若解析结果不是【生产库】，⛔ 停手，别按 --apply")

    c = sqlite3.connect(str(resolved))
    try:
        cur, snap = _survey(c)
        if cur is None:
            raise SystemExit("⛔ 找不到 portfolio_id=%s 的行" % PORTFOLIO_ID)
        cash, initial = cur
        print("\n=== 现状 ===")
        print("  sim_portfolios    cash = %r  (initial=%r)" % (cash, initial))
        print("  sim_daily_snapshots 最新 =", snap)

        # ── 前置断言 ①（⭐ 结构性防重跑：跑过一次之后它就不成立）──────────────
        if cash != EXPECT_BEFORE:
            print("\n[前置断言 ① 不成立] 当前 cash=%r ≠ EXPECT_BEFORE=%r" % (cash, EXPECT_BEFORE))
            print("⛔ **本脚本不改任何行。** ⚠ 两种可能：")
            print("   · 已经跑过了（⭐ 那正是本条要达到的效果）⇒ 结束")
            print("   · 有别的写者动过它 ⇒ ⚠ **先查清楚再谈回滚**，⛔ 别硬来")
            print("   → 想强行跑 ⇒ 得显式改 EXPECT_BEFORE（那是一次**决策**，⛔ 不是顺手）")
            return 0
        # ── 前置断言 ②：权威快照必须支持这个目标值 ─────────────────────────
        if not snap or snap[0] != EXPECT_AFTER:
            print("\n[前置断言 ② 不成立] 权威快照 cash=%r ≠ EXPECT_AFTER=%r"
                  % (snap[0] if snap else None, EXPECT_AFTER))
            print("⛔ **本脚本不改任何行** —— ⭐ 目标值与权威源不符时，⛔ 脚本不猜（同 #64 的教训）")
            return 0

        print("\n=== 将要发生 ===")
        print("  cash:  %r  →  %r   （差 %+r）" % (cash, EXPECT_AFTER, EXPECT_AFTER - cash))
        print("  影响行数: 1 行 / 1 列（sim_portfolios.id=%s 的 cash）" % PORTFOLIO_ID)

        if not a.apply:
            print("\n[dry-run] ⛔ **未改任何行。** 确认后加 `--apply`。")
            return 0

        c.execute("BEGIN")
        n = c.execute("UPDATE sim_portfolios SET cash=? WHERE id=? AND cash=?",
                      (EXPECT_AFTER, PORTFOLIO_ID, EXPECT_BEFORE)).rowcount
        if n != 1:
            c.rollback()
            raise SystemExit("⛔ 更新影响 %d 行（应恰好 1）⇒ 已回滚" % n)
        c.commit()

        after, snap2 = _survey(c)
        print("\n=== 回滚后 ===")
        print("  cash = %r" % after[0])
        assert after[0] == EXPECT_AFTER, "⛔ 回滚后对不上"
        print("  ✅ 回滚完成（影响 %d 行）；权威快照 %r" % (n, snap2[0]))
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
