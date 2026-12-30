"""全历史扫描 stock_daily_qfq 的「错位 / 单行污染」。

背景（2026-09-19）：
  在 2026-09-09 发现 002910–002930 共 19 行的 qfq_close **等于上一只代码的 raw_close**
  ⇒ 整段错位一个代码。另有 8 行孤立缺陷（单日被复权、邻居没有）。
  当时只扫了 2026-06-01 之后 ⇒ **必须扫全历史**（2016 起）才知道真实范围。

为什么要 pandas 而不是 SQL：
  同等的 LAG/LEAD CTE 在 SQLite 上跑 96k 行要 95s（查询计划差）；
  分年 + 向量化在同样数据上是秒级到十几秒级。

检出两类：
  A) 错位型 SHIFT —— qfq 值恰好等于**同日另一只代码**的 raw 值（最强证据）
  B) 尖峰型 SPIKE —— 复权比值 r=qfq/raw 与本代码前后两日的 r 都偏离 >阈值
     （r 应是阶梯函数：只在除权日跳一次 ⇒ 单日偏离两头 = 异常）

只读（mode=ro）· 不写任何业务库 · 结果落 CSV，可续（已扫过的年份跳过）。

用法:
    python scripts/_scan_qfq_shift.py --from-year 2016 --to-year 2026
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time

import numpy as np
import pandas as pd

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
DEFAULT_OUT = "logs/qfq_shift_scan.csv"
SPIKE_TH = 0.02  # r 与前后日相对偏离 >2% 记为尖峰


def _connect() -> sqlite3.Connection:
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def _load_year(conn: sqlite3.Connection, y: int) -> pd.DataFrame:
    """取一年 qfq 与 raw 的 (code,date) 对齐表。"""
    lo, hi = f"{y}-01-01", f"{y + 1}-01-01"
    q = pd.read_sql_query(
        "SELECT code, date, close AS qc, volume AS qv, turnover AS qt "
        "FROM stock_daily_qfq WHERE date >= ? AND date < ?", conn, params=(lo, hi))
    s = pd.read_sql_query(
        "SELECT code, date, close AS sc, volume AS sv "
        "FROM stock_daily WHERE date >= ? AND date < ?", conn, params=(lo, hi))
    if not len(q) or not len(s):
        return pd.DataFrame()
    return q.merge(s, on=["code", "date"], how="inner")


def _scan_year(df: pd.DataFrame, y: int) -> pd.DataFrame:
    """返回该年的异常行。"""
    df = df.copy()
    ok = df["qc"].notna() & df["sc"].notna() & (df["sc"].abs() > 0)
    df = df[ok]
    if not len(df):
        return pd.DataFrame()
    df["r"] = df["qc"] / df["sc"]
    df = df.sort_values(["code", "date"], kind="mergesort")
    g = df.groupby("code", sort=False)["r"]
    df["rp"] = g.shift(1)
    df["rn"] = g.shift(-1)
    m = (df["rp"].notna() & df["rn"].notna()
         & ((df["r"] - df["rp"]).abs() / df["rp"].abs() > SPIKE_TH)
         & ((df["r"] - df["rn"]).abs() / df["rn"].abs() > SPIKE_TH))
    out = df[m].copy()
    if not len(out):
        return out

    # 错位特征：qfq 值是否等于同日「别的 code」的 raw 值（在 code 序 ±3 邻域内找）
    today = df[["date", "code", "sc"]]
    by_date = {d: sub.sort_values("code") for d, sub in today.groupby("date", sort=False)}
    shift_src = []
    for _, row in out.iterrows():
        sub = by_date.get(row["date"])
        src = ""
        if sub is not None:
            arr_c = sub["code"].to_numpy()
            arr_s = sub["sc"].to_numpy()
            pos = int(np.searchsorted(arr_c, row["code"]))
            lo, hi = max(0, pos - 3), min(len(arr_c), pos + 4)
            for j in range(lo, hi):
                if arr_c[j] != row["code"] and abs(arr_s[j] - row["qc"]) < 1e-9:
                    src = arr_c[j]
                    break
        shift_src.append(src)
    out["shift_src"] = shift_src
    out["year"] = y
    # 同类相邻行(002910..)整体错位时, 每行都能找到来源; 起首那一行常找不到 ⇒ 也算错位
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-year", type=int, default=2016)
    ap.add_argument("--to-year", type=int, default=2026)
    ap.add_argument("--out", default=DEFAULT_OUT)
    a = ap.parse_args()

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    done: set[int] = set()
    header = not os.path.exists(a.out)
    if not header:
        try:
            done = set(pd.read_csv(a.out, usecols=["year"])["year"].unique().tolist())
        except Exception:
            pass
        print(f"[续跑] 已有文件，跳过已扫年份: {sorted(done)}")

    conn = _connect()
    total = 0
    for y in range(a.from_year, a.to_year + 1):
        if y in done:
            continue
        t0 = time.time()
        df = _load_year(conn, y)
        if not len(df):
            print(f"[{y}] 无数据"); continue
        bad = _scan_year(df, y)
        if len(bad):
            bad.to_csv(a.out, mode="a", header=header, index=False,
                       encoding="utf-8-sig")
            header = False
            total += len(bad)
        n_shift = int((bad["shift_src"].astype(str) != "").sum()) if len(bad) else 0
        print(f"[{y}] 对齐 {len(df):>9,} 行 | 异常 {len(bad):>5} | 其中错位型 {n_shift:>4} "
              f"| {time.time()-t0:5.1f}s", flush=True)
    conn.close()
    print(f"\n完成。本次新增异常 {total} 行 ⇒ {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
