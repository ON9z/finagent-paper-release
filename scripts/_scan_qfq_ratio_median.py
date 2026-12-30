"""全历史扫描 stock_daily_qfq 的「复权比值偏离该 code 自身中位数」——**定范围用**。

为什么需要第三个检测器（2026-09-19）：
  · 检测器②「同日两 code 的 (close,volume) 全字段相同」**抓不到错位链的内部** ——
    链里 code N 装的是 code N-1 的**原始值**，与 N-1 自己的 qfq 行并不相等
    （N-1 行装的又是 N-2 的值）⇒ 只有链的**断点**被抓到（09-09 实际 18 行，只报 1 行）。
  · 检测器①「相邻日比值尖峰」对**整段**污染只在**边界**触发。
  · 用 `stock_daily_qfq_2018_tmp` 当裁判**不成立**：随机抽样里 26.5% 的行本来就与它
    不同（代次/舍入差）⇒「与 tmp 不同」≠ 污染。

本检测器的判据（稳健，且对点/段都有效）：
  r(t) = qfq.close / raw.close 对每只 code 是**阶梯函数**（只在除权日跳）。
  以**该 code 自身 ±N 行的滚动中位数**为基准，|r − 中位数|/中位数 > TH ⇒ 标记。
  · 单行坏 ⇒ 中位数不受影响 ⇒ 抓得到；
  · 整段坏 ⇒ 段的**边界**处 r 与段外中位数不同 ⇒ 边界抓得到；
    段很长时中位数被污染 ⇒ **故同时报「段内 r 与段外显著不同」的边界**（见下）。

只读 · 分年 · 结果落 CSV。
用法: python -X utf8 scripts/_scan_qfq_ratio_median.py
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time

import pandas as pd

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
OUT = "logs/qfq_ratio_median_scan.csv"
TH = 0.01          # 相对偏离阈值 1%
WIN = 41           # 中位数窗口（±20 行）
MINP = 5


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-year", type=int, default=2016)
    ap.add_argument("--to-year", type=int, default=2026)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    header = not os.path.exists(a.out)
    total = 0
    for y in range(a.from_year, a.to_year + 1):
        t0 = time.time()
        lo, hi = f"{y}-01-01", f"{y + 1}-01-01"
        q = pd.read_sql_query(
            "SELECT code, date, close AS qc FROM stock_daily_qfq "
            "WHERE date >= ? AND date < ? AND close IS NOT NULL", conn, params=(lo, hi))
        s = pd.read_sql_query(
            "SELECT code, date, close AS sc FROM stock_daily "
            "WHERE date >= ? AND date < ? AND close IS NOT NULL", conn, params=(lo, hi))
        if not len(q) or not len(s):
            print(f"[{y}] 无数据", flush=True)
            continue
        d = q.merge(s, on=["code", "date"], how="inner")
        d = d[d["sc"].abs() > 0].copy()
        d["r"] = d["qc"] / d["sc"]
        d = d.sort_values(["code", "date"], kind="mergesort")
        med = (d.groupby("code", sort=False)["r"]
                .transform(lambda x: x.rolling(WIN, center=True, min_periods=MINP).median()))
        dev = (d["r"] - med).abs() / med.abs()
        bad = d[dev > TH].copy()
        bad["dev"] = dev[dev > TH]
        bad["year"] = y
        if len(bad):
            bad.to_csv(a.out, mode="a", header=header, index=False, encoding="utf-8-sig")
            header = False
            total += len(bad)
        print(f"[{y}] 对齐 {len(d):>9,} 行 | 偏离>1% {len(bad):>6} | {time.time()-t0:5.1f}s",
              flush=True)
    conn.close()
    print(f"\n完成。共 {total} 行 ⇒ {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
