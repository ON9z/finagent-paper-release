#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""`money_flow_daily` **口径边界**的只读诊断 —— 逐月打印两种口径的行数与占比。

## 为什么有这个脚本

本仓规矩：**写命令，⛔ 别写数字**（人手维护的数必然腐烂）。
`src/data/money_flow.py` 把口径边界记成了**实测快照常量**
（`MONEY_FLOW_CALIBER_LEGACY_LAST_CLEAN_DATE` / `..._RAMP_END_DATE`），
⚠ 那些常量会随新数据腐烂 ⇒ **本脚本是它们的重算通路**。
边界一旦移动，跑一次这里就能看见，⛔ 不用去改常量再赌。

## 它判什么

逐行取 `money_flow_daily`，把每一行喂给 **`src.data.money_flow.money_flow_caliber()`**
—— ⭐ **判据只有一份实现**（本仓 `work-style-flip-same-caliber`：
两个消费者各自复制一份判据 ⇒ 必然漂移）。本脚本**不自己判**，只做汇总。

⚠ 因此**逐月占比之和 = 总行数**，⛔ 没有第二个口径。

## 纪律

* **只读**：`file:...?mode=ro`（URI 只读）—— ⛔ 本脚本**没有任何写面**（无 INSERT/UPDATE/DDL）。
* **不在 import 期连库**（本仓守卫 `test_no_import_time_db_writes`）：连库全在 `main()` 里。
* ⛔ 不打印任何凭据（本脚本不读 `.env`、不打印环境变量）。

## 用法

    python -X utf8 scripts/money_flow_caliber_audit.py              # 逐月表
    python -X utf8 scripts/money_flow_caliber_audit.py --by-year    # 逐年表
    python -X utf8 scripts/money_flow_caliber_audit.py --samples    # 每口径给 3 行原始样本

⚠ 退出码：**恒 0**（它是诊断，不是闸门）。边界是否「对」由读它的人判。
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from collections import OrderedDict
from pathlib import Path

# ⚠ 从仓根导入 `src.*`（⛔ 不靠调用者的 cwd）—— 本仓有条教训：
#   「写进脚本的派生命令，自己必须先原样跑一遍」；`sys.path.insert(0, ".")`
#   在从别处调用时会静默失效（看起来像「模块不存在」）。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DB_RO_URI = "file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
BATCH = 200_000


def _iter_rows(cur):
    """流式取全表（⚠ 只取判据需要的 6 列，⛔ 不用 SELECT *）。"""
    cur.execute("SELECT date, main_net, super_large, large, medium, small "
                "FROM money_flow_daily")
    while True:
        chunk = cur.fetchmany(BATCH)
        if not chunk:
            return
        for r in chunk:
            yield r


def collect(conn):
    """逐行分类并汇总。返回 (per_bucket, samples)。"""
    from src.data.money_flow import money_flow_caliber

    per = OrderedDict()
    samples = {}
    for date, m, s, lg, md, sm in _iter_rows(conn.cursor()):
        key = (date or "")[:7]            # YYYY-MM
        cal = money_flow_caliber(m, s, lg, md, sm)
        b = per.setdefault(key, {"n": 0, "whole": 0, "decimal": 0, "missing": 0,
                                 "exotic": 0, "unknown": 0})
        b["n"] += 1
        b[cal.split("_")[0] if cal != "unknown" else "unknown"] = \
            b.get(cal.split("_")[0] if cal != "unknown" else "unknown", 0) + 1
        if len(samples.setdefault(cal, [])) < 3:
            samples[cal].append((date, m, s, lg, md, sm))
    return per, samples


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--by-year", action="store_true", help="按年汇总(默认按月)")
    ap.add_argument("--samples", action="store_true", help="每个口径给 3 行原始样本")
    args = ap.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    conn = sqlite3.connect(DB_RO_URI, uri=True)   # ⚠ uri=True + mode=ro ⇒ 只读
    try:
        per, samples = collect(conn)
    finally:
        conn.close()

    if args.by_year:
        rolled = OrderedDict()
        for k, v in per.items():
            y = k[:4]
            b = rolled.setdefault(y, {"n": 0, "whole": 0, "decimal": 0, "unknown": 0,
                                      "missing": 0, "exotic": 0})
            for f in ("n", "whole", "decimal", "missing", "exotic", "unknown"):
                b[f] = b.get(f, 0) + v.get(f, 0)
        per = rolled
        label = "year"
    else:
        label = "month"

    print("money_flow_daily 口径边界（只读 mode=ro）")
    print("口径名: whole = `whole_pct_quantized`(整百分点) · decimal = `decimal_pct`(0.01 精度)")
    print("        missing = 五值有缺值(2026-10-07 置 NULL 造出) · exotic = 主力三列0 而中/小非0")
    print()
    print("%-8s %12s %12s %9s %12s %9s %9s %9s %9s" % (
        label, "rows", "whole", "whole%", "decimal", "dec%",
        "missing", "exotic", "unknown"))
    tot = {"n": 0, "whole": 0, "decimal": 0, "missing": 0, "exotic": 0, "unknown": 0}
    for k, v in per.items():
        n = v["n"] or 1
        print("%-8s %12s %12s %8.2f%% %12s %8.2f%% %9s %9s %9s" % (
            k, format(v["n"], ","), format(v.get("whole", 0), ","),
            100.0 * v.get("whole", 0) / n,
            format(v.get("decimal", 0), ","), 100.0 * v.get("decimal", 0) / n,
            format(v.get("missing", 0), ","), format(v.get("exotic", 0), ","),
            format(v.get("unknown", 0), ",")))
        for f in tot:
            tot[f] += v.get(f, 0)
    print()
    print("合计 %s 行 · whole=%s (%.2f%%) · decimal=%s (%.2f%%) · missing=%s · exotic=%s · unknown=%s (%.2f%%)" % (
        format(tot["n"], ","), format(tot["whole"], ","), 100.0 * tot["whole"] / max(tot["n"], 1),
        format(tot["decimal"], ","), 100.0 * tot["decimal"] / max(tot["n"], 1),
        format(tot["missing"], ","), format(tot["exotic"], ","),
        format(tot["unknown"], ","), 100.0 * tot["unknown"] / max(tot["n"], 1)))

    if args.samples:
        print()
        for cal, rows in samples.items():
            print("[%s] 样本:" % cal)
            for r in rows:
                print("   ", r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
