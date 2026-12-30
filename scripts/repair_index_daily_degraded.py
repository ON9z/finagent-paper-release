"""修复 `index_daily` 里被「退化快照」覆盖的 OHLC（2026-09-19 定案）。

## 缺陷

`sina_client.get_index_quotes()`（**指数实时快照**）**没有今开/最高/最低**，实测返回
`open == prev_close` 且 `high == low == price`。而 `src/data/pipeline.py` 的指数步骤
把它**直接覆盖**进 `index_daily` ⇒ 盖掉 `fetch_index_daily`(akshare) 写对的真 OHLC。

**受影响：7 只 / 93 行 / 2026-08-31 ~ 2026-09-18**，正好是 pipeline 里 `major_idx` 那 7 个：
`000001 000016 000300 000688 000852 399001 399006`。

（写入侧已在 `5540f08` 堵住 ⇒ 不会再产生新的。）

## 本脚本

对每只受影响 code，走**真路径** `AKShareClient.get_index_daily` 重拉该区间，
把 **open/high/low**（以及 pre_close）写回 —— ⚠ **只在源值「非退化」时写**
（判据 `high != low`），否则跳过并计数，避免用一个退化值换掉另一个。

⚠ **不动 `close`/`volume`/`amount`/`change_pct`**：实测库里这几列是对的，
而 akshare 的 sina 降级路径把 `amount` 置 None ⇒ 写它会**丢数据**。

默认 dry-run；`--apply` 才写库；改前 dump 到 scratch 供回滚。
用法: python -X utf8 scripts/repair_index_daily_degraded.py [--apply]
"""
from __future__ import annotations

import argparse
import csv
import os
import sqlite3
import sys
from datetime import datetime

sys.path.insert(0, ".")
DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
SCRATCH = "<EXCLUDED_DATA_ROOT>/scratch"
SINCE = "2026-08-01"
FIX_COLS = ["open", "high", "low", "close", "pre_close"]
# ⚠ `close` 也必须一起来（2026-09-19 实测教训）：只取 open/high/low 而保留快照的 `close`
#   会让两者**小数位不同**（源 3 位 vs 快照 4 位）⇒ `close` 比 `high` 大 0.0002
#   ⇒ 反而**制造** `high < max(open,close)` 违反（实测 3 行）。
#   同源同位数 ⇒ 行内自洽。`volume`/`amount`/`change_pct` 仍**不动**（akshare 的 sina
#   降级路径把 amount 置 None ⇒ 写它会丢数据）。


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--rollback", default="")
    a = ap.parse_args()
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")

    if a.rollback:
        n = 0
        with open(a.rollback, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                sets = ", ".join(f"{c}=?" for c in FIX_COLS)
                conn.execute(f"UPDATE index_daily SET {sets} WHERE code=? AND date=?",
                             tuple(row[c] for c in FIX_COLS) + (row["code"], row["date"]))
                n += 1
        conn.commit(); conn.close()
        print(f"回滚完成: {n} 行")
        return 0

    aff = conn.execute(
        "SELECT code, COUNT(*) FROM index_daily "
        "WHERE date>=? AND high=low AND low=close GROUP BY code ORDER BY code", (SINCE,)).fetchall()
    print(f"受影响: {len(aff)} 只 / {sum(n for _, n in aff)} 行")
    if not aff:
        conn.close(); return 0

    from src.data.sources.akshare_client import AKShareClient
    client = AKShareClient()

    plan, skipped_degraded, no_src = [], 0, 0
    for code, _n in aff:
        lo, hi = conn.execute(
            "SELECT MIN(date), MAX(date) FROM index_daily "
            "WHERE code=? AND date>=? AND high=low AND low=close", (code, SINCE)).fetchone()
        df = client.get_index_daily(code, lo.replace("-", ""), hi.replace("-", ""))
        if df is None or not len(df):
            print(f"  · {code}: 真源无数据 ⇒ 跳过 {lo}~{hi}")
            no_src += 1
            continue
        src = {str(r["date"])[:10]: r for _, r in df.iterrows()}
        for date, in conn.execute(
                "SELECT date FROM index_daily WHERE code=? AND date>=? AND date<=? "
                "AND high=low AND low=close ORDER BY date", (code, lo, hi)):
            r = src.get(date)
            if r is None:
                no_src += 1
                continue
            sh, sl = float(r["high"]), float(r["low"])
            if sh == sl:                      # 源也退化 ⇒ 不换
                skipped_degraded += 1
                continue
            cur = conn.execute(
                f"SELECT {','.join(FIX_COLS)} FROM index_daily WHERE code=? AND date=?",
                (code, date)).fetchone()
            new = (float(r["open"]), sh, sl, float(r["close"]),
                   float(r["pre_close"]) if r.get("pre_close") is not None else cur[4])
            plan.append((code, date, cur, new))

    print(f"\n**待写 {len(plan)} 行**（源退化跳过 {skipped_degraded} · 源无该行 {no_src}）")
    for code, date, cur, new in plan[:6]:
        print(f"   {code} {date}  O {cur[0]}→{new[0]:.3f}  H {cur[1]}→{new[1]:.3f} "
              f"L {cur[2]}→{new[2]:.3f}")
    if not a.apply:
        print("\n⛔ dry-run（未写库）。写库需 --apply。")
        conn.close(); return 0

    os.makedirs(SCRATCH, exist_ok=True)
    dump = os.path.join(SCRATCH, f"index_daily_rollback_{datetime.now():%Y%m%d_%H%M%S}.tsv")
    with open(dump, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t"); w.writerow(["code", "date"] + FIX_COLS)
        for code, date, cur, new in plan:
            w.writerow([code, date] + list(cur))
    print(f"改前已 dump 到 {dump}")
    sets = ", ".join(f"{c}=?" for c in FIX_COLS)
    for code, date, cur, new in plan:
        conn.execute(f"UPDATE index_daily SET {sets} WHERE code=? AND date=?",
                     tuple(new) + (code, date))
    conn.commit()
    print(f"✅ 已修 {len(plan)} 行")
    conn.close(); return 0


if __name__ == "__main__":
    sys.exit(main())
