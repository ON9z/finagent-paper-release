#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""`money_flow_daily` **存量口径回补**的写后判据（总账 `A97`；只读，**退出码是真判决**）。

## 为什么有这个脚本（⛔ 不是又写一把尺子）

`A97` 原先声明的判据住在 `logs/tmp/_345/verify_after_write.py` —— ⚠ 那有两处结构性毛病：

1. **它自算了一套口径函数**（`cal()`），⛔ 不是仓里的 `money_flow_caliber()` ⇒
   两处各自计算、必然漂移（本仓 `work-style-flip-same-caliber`）。实测两者**连返回值的
   字面都不一样**（它写 `"DECIMAL"`，真常量是 `"decimal_pct"`）⇒ ⛔ 两者算出的数不可比。
2. **它对 `NULL` 会崩**（`_is_int(None)` ⇒ `TypeError`）⇒ 那份判据**跑不完**，
   而 `logs/tmp/` **在 `.gitignore` 里** ⇒ 判据**不在仓内**（本仓：不在自动通路上的断言 = 不存在）。
3. **它断言的是一个写死的数**（`a == 18033`）—— ⚠ 那个数由**上面那套另一口径 + 另一天的库状态**
   算出 ⇒ 换到真口径上**必然不符**（准则 32）。

⇒ 本脚本：

* **判据只有一份实现** —— 逐行喂给 `src.data.money_flow.money_flow_caliber()`，本文件**不自己判**。
* **⛔ 不硬编任何期望行数**（那些数会随库增长而腐烂，见下）。
* **断言形状 = 下界 + 分母**（本仓：数出来的闸必须断言下界，且报告里必须打出分母）。

## 它判什么

* **A（后置条件，最强）**：`--backup` 点名的那批行，写后**必须一行都不再是** `whole_pct_quantized`
  ⇒ ⭐ 这才是「那批修好了」的直接断言（⛔ 不是「窗口总数变了多少」）。
* **B（下界，防闸变哑）**：窗口内 `口径 != decimal_pct` 的行数**不得低于** `--floor`
  ⇒ 若本脚本哪天读到 0，那是**它自己瞎了**，不是「天下太平」。
* **C（分母，永远打印）**：窗口总行 + 各口径明细 —— ⛔ 没有分母的计数不许当结论读。

## ⚠ 一条必须传下去的读数纪律（`A97` 2026-10-07 的 18,147 / 18,033 是怎么来的）

那两个数出自 `logs/tmp/_close/probe_a_scope.py` 的**另一套口径**，且是**那一天**的库状态。
本脚本今天（2026-10-09）用真口径实测：窗口 `date>='2026-05-01'` **总行 714,106**，
`decimal_pct` 696,015，非 decimal **18,091**（exotic 15,161 / unknown 1,493 / missing 996 /
whole_pct_quantized 441）—— ⚠ 而 10-07 那次的总量是 **703,687**（685,540 + 18,147）⇒
**库还在长**。⇒ ⭐ **跨日期 + 跨口径的两个数，只能叫「口径变化」，⛔ 不许相减当「减少了多少」**。

## 用法

    "C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 \
        scripts/verify_money_flow_backfill.py \
        --backup logs/tmp/_345/a97_sina_backup.json --floor 17000

⚠ **必须点名 Python311**（裸 `python` 是 3.14，`src.data.money_flow` 会 `ModuleNotFoundError`）。
退出码：**0 = 通过 · 1 = 断言不成立 · 2 = 输入缺失/读不了（⛔ 判不了 ≠ 通过）**。

## 纪律

* **只读**：`file:...?mode=ro`（URI 只读）· ⛔ 无任何 INSERT/UPDATE/DDL。
* **不在 import 期连库**（本仓守卫 `test_no_import_time_db_writes`）。
* ⛔ 不打印任何凭据（不读 `.env`、不打印环境变量）。
"""
from __future__ import annotations

import argparse
import io
import json
import sqlite3
import sys
from collections import Counter

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
WINDOW_START = "2026-05-01"
# ⭐ 只改「旧口径签名」那一种：`whole_pct_quantized`。另两态（exotic / missing）是**真值/缺值**，
#   ⛔ 不是本笔要动的对象（见 A97 ⑦㈠㈡）。
OLD_CALIBER = "whole_pct_quantized"


def _cal():
    """⭐ 判据只有一份实现：仓里那个纯函数（⛔ 本文件不自算）。"""
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
    from src.data.money_flow import money_flow_caliber
    return money_flow_caliber


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="A97 存量口径回补的写后判据（只读）")
    ap.add_argument("--backup", default="logs/tmp/_345/a97_sina_backup.json",
                    help="写前备份 JSON（含 rows[].symbol/date）；缺了 ⇒ 退出码 2，⛔ 不假装通过")
    ap.add_argument("--db", default=DB)
    ap.add_argument("--window-start", default=WINDOW_START)
    ap.add_argument("--floor", type=int, default=17000,
                    help="窗口内非 decimal_pct 行数的下界（② 防闸变哑）")
    a = ap.parse_args(argv)

    cal = _cal()

    try:
        bk = json.loads(io.open(a.backup, encoding="utf-8").read())
        keys = [(r["symbol"], r["date"]) for r in bk["rows"]]
    except Exception as e:                                   # noqa: BLE001
        sys.stderr.write("⛔ 读不到备份 %s：%s\n⇒ 判不了（⛔ 不是通过）\n" % (a.backup, e))
        return 2
    if not keys:
        sys.stderr.write("⛔ 备份里 0 行 —— 判不了（⛔ 不是通过）\n")
        return 2

    conn = sqlite3.connect("file:%s?mode=ro" % a.db, uri=True)
    try:
        # ── A：那批行写后必须不再落回旧口径 ──────────────────────────────
        cnt = Counter()
        missing_rows = 0
        for s_, d_ in keys:
            cur = conn.execute(
                "SELECT main_net,super_large,large,medium,small FROM money_flow_daily "
                "WHERE symbol=? AND date=?", (s_, d_)).fetchone()
            if cur is None:
                missing_rows += 1
                cnt["行不存在"] += 1
                continue
            cnt[cal(*cur)] += 1
        print("A  这批行的写后口径（分母 = %d）" % len(keys))
        for k, v in sorted(cnt.items(), key=lambda kv: -kv[1]):
            print("     %-22s %6d" % (k, v))
        if missing_rows:
            print("     ⚠ 行不存在 = %d（⚠ 与「口径对了」不是一回事）" % missing_rows)
        a_ok = (cnt.get(OLD_CALIBER, 0) == 0 and missing_rows == 0)

        # ── B/C：窗口层（分母 + 下界） ────────────────────────────────
        rows = conn.execute(
            "SELECT main_net,super_large,large,medium,small FROM money_flow_daily "
            "WHERE date>=?", (a.window_start,)).fetchall()
        w = Counter(cal(*r) for r in rows)
        non_dec = sum(v for k, v in w.items() if k != "decimal_pct")
        print("\nB/C 窗口 date>=%s（分母 = %d 行）" % (a.window_start, len(rows)))
        for k, v in sorted(w.items(), key=lambda kv: -kv[1]):
            print("     %-22s %8d  (%.2f%%)" % (k, v, 100.0 * v / max(1, len(rows))))
        print("     口径 != decimal_pct 合计 = %d（下界 %d）" % (non_dec, a.floor))
        b_ok = (len(rows) > 0 and non_dec >= a.floor)
    finally:
        conn.close()

    ok = a_ok and b_ok
    print("\n判决: %s" % ("✅ 通过" if ok else "⛔ 不成立"))
    if not a_ok:
        print("   ⛔ A：这批行里仍有 %d 行是 %s（或 %d 行不存在）"
              % (cnt.get(OLD_CALIBER, 0), OLD_CALIBER, missing_rows))
    if not b_ok:
        print("   ⛔ B：窗口非 decimal 行数 %d < 下界 %d ⇒ 先怀疑【量具坏了】，⛔ 别读成好消息"
              % (non_dec, a.floor))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
