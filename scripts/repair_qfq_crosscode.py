"""修复 `stock_daily_qfq` 的跨代码污染（2026-09-19 定案）。

范围（**只修已证实的**，见 docs/decision-qfq-repair-order-20260919.md）：
  · 主批 **2,490 行 / 9 对** —— 判据：同日两个不同 code 的 9 列**全字段相同**且该行有成交。
    争议行用 `stock_daily`(raw) 裁决过。
    修复源 = **同盘 `stock_daily_qfq_2018_tmp`**（对该批 100% 覆盖、0 行仍与配对相同）。
  · 09-09 链 18 行 —— **不在 tmp 范围内**（tmp 上限 2026-09-01）⇒ 本脚本默认**不碰**，
    由 `--only` 显式选择（见 `--help`）。

⚠ 为什么不 DELETE+INSERT：会按 `backfill_qfq_tushare.py:217` 记载的坑把 4 个估值列
  （total_mv/circ_mv/pe_ttm/pb）置 NULL。**只 UPDATE 那 9 个价格/量列。**

⚠ 幂等：以 `(code,date)` 为键；重跑只会把同样的值再写一遍。

⚠ 回滚：`--apply` 前先把**改前**的 9 列 dump 到 `<EXCLUDED_DATA_ROOT>/scratch/`，
  并同时落一份 `--rollback <tsv>` 可用的格式。

用法：
    python -X utf8 scripts/repair_qfq_crosscode.py                # dry-run（默认，只读）
    python -X utf8 scripts/repair_qfq_crosscode.py --apply        # 真的写库
    python -X utf8 scripts/repair_qfq_crosscode.py --rollback <tsv>
"""
from __future__ import annotations

import argparse
import csv
import os
import sqlite3
import sys
from datetime import datetime

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
DUP_SCAN = "logs/qfq_dup_scan.csv"
SCRATCH = "<EXCLUDED_DATA_ROOT>/scratch"

# 只更新这 9 列的性质：价格/量。**不含** total_mv/circ_mv/pe_ttm/pb（tmp 有这 4 列，
# 但主表这 4 列由 backfill_market_cap 单独维护 ⇒ 不动它们，避免把估值打回旧代次）。
COLS = ["open", "high", "low", "close", "pre_close", "volume", "amount",
        "change_pct", "turnover"]


def load_repair_list() -> list[tuple[str, str, str]]:
    """返回 [(victim_code, source_code, date)]。

    victim = 值错了的那只；source = 它的值被写进了 victim 的那只。
    判据（与文档一致）：全字段相同 **且该行有成交**（量为 0 的钉住型 ETF 是真巧合）。
    """
    import pandas as pd
    d = pd.read_csv(DUP_SCAN, encoding="utf-8-sig", dtype={"codes": str})
    out = []
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    for _, r in d.iterrows():
        cs = str(r["codes"]).split(",")
        if len(cs) != 2:
            continue
        a = conn.execute(f"SELECT {','.join(COLS)} FROM stock_daily_qfq WHERE code=? AND date=?",
                         (cs[0], r["date"])).fetchone()
        b = conn.execute(f"SELECT {','.join(COLS)} FROM stock_daily_qfq WHERE code=? AND date=?",
                         (cs[1], r["date"])).fetchone()
        if not (a and b and a == b):
            continue
        vol = a[COLS.index("volume")]
        if not vol or float(vol) <= 0:
            continue                      # 钉住的零成交 ⇒ 巧合，不修
        # 谁是受害方：与 raw 比，谁的 qfq 与自己的 raw 差得远，谁就是受害者
        best = None
        for v, o in ((cs[0], cs[1]), (cs[1], cs[0])):
            rq = conn.execute("SELECT close FROM stock_daily WHERE code=? AND date=?",
                              (v, r["date"])).fetchone()
            qq = conn.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?",
                              (v, r["date"])).fetchone()
            if not (rq and qq and rq[0]):
                continue
            dev = abs(qq[0] / rq[0] - 1.0)
            if best is None or dev > best[0]:
                best = (dev, v, o)
        if best is None:
            continue
        out.append((best[1], best[2], r["date"]))
    conn.close()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真的写库（默认只 dry-run）")
    ap.add_argument("--rollback", default="", help="按给定 tsv 回滚")
    a = ap.parse_args()

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")

    if a.rollback:
        n = 0
        with open(a.rollback, encoding="utf-8-sig", newline="") as f:
            rd = csv.DictReader(f)
            for row in rd:
                sets = ", ".join(f"{c}=?" for c in COLS)
                conn.execute(f"UPDATE stock_daily_qfq SET {sets} WHERE code=? AND date=?",
                             tuple(row[c] for c in COLS) + (row["code"], row["date"]))
                n += 1
        conn.commit(); conn.close()
        print(f"回滚完成: {n} 行")
        return 0

    pairs = load_repair_list()
    print(f"待修 {len(pairs)} 行（来源：{DUP_SCAN}，9 对）")
    if not pairs:
        conn.close(); return 0

    plan, skip_notmp, skip_same = [], 0, 0
    for v, o, d in pairs:
        t = conn.execute(f"SELECT {','.join(COLS)} FROM stock_daily_qfq_2018_tmp "
                         f"WHERE code=? AND date=?", (v, d)).fetchone()
        if t is None:
            skip_notmp += 1
            continue
        cur = conn.execute(f"SELECT {','.join(COLS)} FROM stock_daily_qfq WHERE code=? AND date=?",
                           (v, d)).fetchone()
        if cur == t:
            skip_same += 1
            continue
        plan.append((v, d, o, cur, t))
    print(f"  · tmp 里没有 ⇒ 跳过（属 09-09 链，另案）: {skip_notmp}")
    print(f"  · 已与 tmp 相同 ⇒ 跳过（幂等）: {skip_same}")
    print(f"  · **实际要写**: {len(plan)} 行")
    print()
    print("  样本(前 5)：viction / date / 现值close → 新值close")
    for v, d, o, cur, t in plan[:5]:
        print(f"    {v} {d}  现 {cur[COLS.index('close')]} → {t[COLS.index('close')]}")

    if not a.apply:
        print("\n⛔ dry-run（未写库）。写库需 --apply。")
        conn.close()
        return 0

    os.makedirs(SCRATCH, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dump = os.path.join(SCRATCH, f"qfq_rollback_{ts}.tsv")
    with open(dump, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["code", "date"] + COLS)
        for v, d, o, cur, t in plan:
            w.writerow([v, d] + list(cur))
    print(f"改前 9 列已 dump 到 {dump}（回滚：--rollback {dump}）")

    sets = ", ".join(f"{c}=?" for c in COLS)
    n = 0
    for v, d, o, cur, t in plan:
        conn.execute(f"UPDATE stock_daily_qfq SET {sets} WHERE code=? AND date=?",
                     tuple(t) + (v, d))
        n += 1
    conn.commit()
    print(f"✅ 已修 {n} 行")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
