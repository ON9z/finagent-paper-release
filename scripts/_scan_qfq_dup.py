"""全历史扫描 stock_daily_qfq 的「整段写成另一只代码」。

为什么换检测器（2026-09-19）：
  第一版检测器（复权比值单日尖峰）**原理上只能抓到污染段的边界**：
  若 000668 从 2022-07-21 起整段装的是 000665 的数据，段内 r=qfq/raw 是平滑变化的，
  只有**进入/离开**那段的那一天会让 r 突然跳变 ⇒ 106 行的段只报出边界的若干行。
  ⇒ 严重低估范围。

本检测器的判据（决定性且廉价）：
  **同一天内，两个不同 code 的 (close, volume) 完全相同** ⇒ 真实市场不可能巧合。
  这正是「整段写成另一只代码」的直接指纹。

只读 · 分年 · 结果落 CSV。
用法: python scripts/_scan_qfq_dup.py --from-year 2016 --to-year 2026
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time

import pandas as pd

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
DEFAULT_OUT = "logs/qfq_dup_scan.csv"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-year", type=int, default=2016)
    ap.add_argument("--to-year", type=int, default=2026)
    ap.add_argument("--out", default=DEFAULT_OUT)
    # ⚠ 2026-09-19 泛化：同一检测器对**任意** 有 (code,date,close,volume) 的表都适用。
    #   本来只写死 stock_daily_qfq；但 `stock_daily`（不复权）被查出**同型污染**
    #   （000748 与 000829 在 44 天全字段逐字段相同）⇒ 泛化后可直接复用，不写第二份。
    ap.add_argument("--table", default="stock_daily_qfq",
                    help="要扫的表（须有 code/date/close/volume 四列）")
    a = ap.parse_args()
    table = a.table
    assert table.replace("_", "").isalnum(), f"表名可疑: {table!r}"

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    header = not os.path.exists(a.out)
    total = 0

    for y in range(a.from_year, a.to_year + 1):
        t0 = time.time()
        lo, hi = f"{y}-01-01", f"{y + 1}-01-01"
        df = pd.read_sql_query(
            f"SELECT code, date, close, volume FROM {table} "
            "WHERE date >= ? AND date < ? AND close IS NOT NULL AND volume IS NOT NULL",
            conn, params=(lo, hi))
        if not len(df):
            print(f"[{y}] 无数据", flush=True)
            continue
        # 同 (date, close, volume) 出现 ≥2 个不同 code ⇒ 嫌疑
        grp = df.groupby(["date", "close", "volume"], sort=False)["code"].agg(
            ["nunique", "size", lambda s: ",".join(sorted(s.unique()))])
        grp.columns = ["n_codes", "n_rows", "codes"]
        bad = grp[grp["n_codes"] > 1].reset_index()
        if len(bad):
            bad["year"] = y
            bad.to_csv(a.out, mode="a", header=header, index=False, encoding="utf-8-sig")
            header = False
            total += len(bad)
        n_code = bad["n_codes"].sum() - len(bad) if len(bad) else 0
        print(f"[{y}] qfq {len(df):>9,} 行 | 重复组 {len(bad):>5} | 涉及 {n_code:>5} code 行 "
              f"| {time.time()-t0:5.1f}s", flush=True)

    conn.close()
    print(f"\n完成。重复组 {total} ⇒ {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
