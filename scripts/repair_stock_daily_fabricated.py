"""删除 `stock_daily` 里 000829 的伪造行（2026-09-19 定案）。

## 怎么定的案（**用独立源，不用本库的派生表**）

`stock_daily` 里 `000748 ↔ 000829` 有 44 天的 bar 字段逐字段相同（含 amount）。
但 n 两代 qfq 表（`stock_daily_qfq` / `_2018_tmp`）**都派生自同一份 raw** ⇒ 判不了谁是受害者。
⇒ 直接向 **baostock 独立拉取** 2016-03-01~2016-11-01：

    000748  → 152 行, 2016-03-10 ~ 2016-10-31, 值 31.39/28.25/25.43/22.89/23.19…
              与库存**逐日一致** ⇒ **真实**
    000829  → 113 行, 2016-04-18 ~ 2016-09-28, 值 13.44/14.78/16.26/14.63/14.01…
              与库存**完全不同** ⇒ 库存那段是**伪造的**

**自洽性核对**：库存 000829 raw 在 03-10~10-31 有 157 行，真实只有 113 行
⇒ 多出的**正好 44 行**，且全部落在真实交易窗口之外（伪造段 = 03-10~04-15 与 09-29~10-31）。
`stock_daily_qfq` 里 000829 在那 44 天**一行都没有** ⇒ **删除不会造成跨表不一致** ✓

## 所以修法是 DELETE，不是改值

那 44 天 000829 **根本没有交易** ⇒ 不存在「正确的值」，只存在「不该有的行」。
（这也解释了另一处观察：`000748` 的 qfq 只存在于该窗口 —— 它在那段是唯一在交易的。）

⚠ 默认 dry-run；`--apply` 才写库；删除前把整行 dump 到 scratch 供回滚（含 `id`）。
用法: python -X utf8 scripts/repair_stock_daily_fabricated.py [--apply]
"""
from __future__ import annotations

import argparse
import csv
import os
import sqlite3
import sys
from datetime import datetime

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
SCRATCH = "<EXCLUDED_DATA_ROOT>/scratch"
DUP_SCAN = "logs/stock_daily_dup_scan.csv"
VICTIM = "000829"
BAR = ["open", "high", "low", "close", "pre_close", "volume", "amount", "change_pct"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--rollback", default="")
    a = ap.parse_args()
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")

    if a.rollback:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(stock_daily)")]
        n = 0
        with open(a.rollback, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                ph = ",".join("?" * len(cols))
                conn.execute(f"INSERT OR IGNORE INTO stock_daily ({','.join(cols)}) VALUES ({ph})",
                             tuple(row[c] for c in cols))
                n += 1
        conn.commit(); conn.close()
        print(f"回滚完成: 恢复 {n} 行")
        return 0

    import pandas as pd
    d = pd.read_csv(DUP_SCAN, encoding="utf-8-sig", dtype={"codes": str})
    dates = sorted(str(x) for x in d[d["codes"].astype(str).str.contains(VICTIM)]["date"])
    print(f"候选（重复组）日期 = {len(dates)} 天：{dates[0]} ~ {dates[-1]}")

    # 复核：每一天都必须①两 code 的 bar 字段逐字段相同 ②victim 的 qfq 表里没有该行
    plan = []
    for dt in dates:
        x = conn.execute(f"SELECT {','.join(BAR)} FROM stock_daily WHERE code=? AND date=?",
                         ("000748", dt)).fetchone()
        y = conn.execute(f"SELECT {','.join(BAR)} FROM stock_daily WHERE code=? AND date=?",
                         (VICTIM, dt)).fetchone()
        q = conn.execute("SELECT 1 FROM stock_daily_qfq WHERE code=? AND date=?",
                         (VICTIM, dt)).fetchone()
        if not (x and y and x == y):
            print(f"  · {dt} 跳过：bar 字段其实不同（不该删）"); continue
        if q:
            print(f"  · {dt} 跳过：qfq 表里 000829 **有**该行 ⇒ 可能真在交易，需人工核"); continue
        plan.append(dt)
    print(f"\n**将删除 {len(plan)} 行**（000829，%s ~ %s）" % (plan[0], plan[-1]) if plan else "\n无可删项")

    if not plan:
        conn.close(); return 0
    if not a.apply:
        print("⛔ dry-run（未写库）。写库需 --apply。")
        conn.close(); return 0

    cols = [r[1] for r in conn.execute("PRAGMA table_info(stock_daily)")]
    os.makedirs(SCRATCH, exist_ok=True)
    dump = os.path.join(SCRATCH, f"stock_daily_000829_{datetime.now():%Y%m%d_%H%M%S}.tsv")
    with open(dump, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t"); w.writerow(cols)
        for dt in plan:
            r = conn.execute(f"SELECT {','.join(cols)} FROM stock_daily WHERE code=? AND date=?",
                             (VICTIM, dt)).fetchone()
            if r:
                w.writerow(r)
    print(f"删除前整行已 dump 到 {dump}（回滚：--rollback {dump}）")

    n = 0
    for dt in plan:
        cur = conn.execute("DELETE FROM stock_daily WHERE code=? AND date=?", (VICTIM, dt))
        n += cur.rowcount
    conn.commit()
    print(f"✅ 已删除 {n} 行")
    conn.close(); return 0


if __name__ == "__main__":
    sys.exit(main())
