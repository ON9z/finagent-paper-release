"""回补 index_daily 近期缺口(只插缺失行, 不动已存数据)。

背景(09-07): 09-04(周五) 那次 DB 锁毒化 session, 盘后整条链报
'transaction has been rolled back', 导致 6 大指数 09-04 缺库; 且日采 pipeline 的
major_idx 漏了 000852(中证1000), 致其 08-31 起整周缺库。

做法: 用 sina 源(ak.stock_zh_index_daily)拉全历史, 只对 >= start_date 的「缺失」日期
INSERT, 已有行一律不动(保留 amount/pe/pb 等 sina 日线不提供的字段)。
幂等: 重跑无副作用。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 指数代码 → sina symbol(与 backfill_index_daily.py 一致)
MAJOR_INDICES = {
    "000001": "sh000001",  # 上证综指
    "000016": "sh000016",  # 上证50
    "000300": "sh000300",  # 沪深300
    "000688": "sh000688",  # 科创50
    "000852": "sh000852",  # 中证1000
    "399001": "sz399001",  # 深证成指
    "399006": "sz399006",  # 创业板指
}


def fetch_sina(symbol: str) -> pd.DataFrame:
    import akshare as ak
    raw = ak.stock_zh_index_daily(symbol=symbol)
    df = raw.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    for c in ("open", "high", "low", "close", "volume"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values("date").reset_index(drop=True)
    df["pre_close"] = df["close"].shift(1)
    df["change_pct"] = df["close"].pct_change() * 100.0
    return df


def main(start_date: str = "2026-08-28") -> int:
    conn = sqlite3.connect(DB)
    total_ins = 0
    for code, sym in MAJOR_INDICES.items():
        try:
            df = fetch_sina(sym)
        except Exception as e:  # noqa: BLE001
            print(f"[FAIL] {code} ({sym}): {e}", file=sys.stderr)
            continue
        sub = df[df["date"] >= start_date]
        if sub.empty:
            print(f"{code} ({sym}): {start_date} 起无数据")
            continue
        existing = {r[0] for r in conn.execute(
            "SELECT date FROM index_daily WHERE code=? AND date>=?", (code, start_date))}
        ins = 0
        for _, r in sub.iterrows():
            d = r["date"]
            if d in existing:
                continue  # 已有行不动(保留 amount/pe/pb)
            conn.execute(
                "INSERT OR IGNORE INTO index_daily"
                "(code, date, open, high, low, close, pre_close, volume, amount, change_pct, pe, pb)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (code, d, r["open"], r["high"], r["low"], r["close"], r["pre_close"],
                 r["volume"], None, r["change_pct"], None, None))
            ins += 1
        conn.commit()
        missing = [d for d in sub["date"] if d not in existing]
        print(f"{code} ({sym}): 补 {ins} 行 {missing}")
        total_ins += ins
    conn.close()
    print(f"合计补 {total_ins} 行")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
