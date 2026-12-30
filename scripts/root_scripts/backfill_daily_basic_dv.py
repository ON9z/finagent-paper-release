"""红利因子数据回补 — 09-03 用 tushare daily_basic 的 dv_ttm(股息率TTM) 建月度面板。

背景: 红利低波是「不输给市场」的典型载体(真实现金流+防御), 但库里无股息数据。
探明 daily_basic 有 dv_ttm/dv_ratio(股息率), 批量按 trade_date 拉(1日期=1调用),
2018+ 覆盖 ~66%(无分红/无数据股为 NaN)。这比逐股 dividend 循环(5000调用)便宜 50 倍。

本脚本拉月度调仓日(每月最后一个交易日, 2018-2026)的全市场 daily_basic, 存到
market_data.db 的 daily_basic_monthly 表, 供 factor_backtester 测红利/低波因子。

用法: python backfill_daily_basic_dv.py
"""
from __future__ import annotations

import os
import sys
import time

import pandas as pd
import sqlite3

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.utils.env_boot import load_env_for

load_env_for(__file__)
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

FIELDS = "ts_code,trade_date,close,dv_ttm,dv_ratio,pe_ttm,pb,ps_ttm,total_mv,circ_mv,turnover_rate"


def month_end_trade_dates() -> list[str]:
    """2018-01 ~ 2026-08 每月最后一个交易日(用 stock_daily 的日期去重后按月取 max)。

    stock_daily.date 是 ISO 格式 '2018-01-04'(见记忆 finagent-qfq-date-format-bug,
    全库统一 ISO), 不是 YYYYMMDD。返回 ISO 日期列表。
    """
    c = sqlite3.connect(DB)
    rows = c.execute(
        "SELECT DISTINCT date FROM stock_daily WHERE date BETWEEN '2018-01-01' AND '2026-08-31' "
        "ORDER BY date").fetchall()
    c.close()
    dates = [r[0] for r in rows]
    # 按月取最后一个(ISO: '2018-01-31' 的月份键 = 前 7 位)
    last = {}
    for d in dates:
        last[d[:7]] = d
    return sorted(last.values())


def backfill(force: bool = False) -> int:
    import tushare as ts
    ts.set_token(os.getenv("TUSHARE_TOKEN", ""))
    pro = ts.pro_api()

    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=30000")
    c.execute("""CREATE TABLE IF NOT EXISTS daily_basic_monthly (
        ts_code TEXT, trade_date TEXT, close REAL, dv_ttm REAL, dv_ratio REAL,
        pe_ttm REAL, pb REAL, ps_ttm REAL, total_mv REAL, circ_mv REAL, turnover_rate REAL,
        PRIMARY KEY (ts_code, trade_date))""")
    have = set(r[0] for r in c.execute(
        "SELECT DISTINCT trade_date FROM daily_basic_monthly").fetchall())

    dates = [d for d in month_end_trade_dates() if d not in have or force]
    print(f"[backfill] 需拉 {len(dates)} 个月末 (已缓存跳过 {len(have)})", flush=True)

    n_ins = 0
    for i, d in enumerate(dates):
        ymd = d.replace("-", "")  # tushare trade_date 要 YYYYMMDD
        for attempt in range(3):
            try:
                df = pro.daily_basic(trade_date=ymd, fields=FIELDS)
                if df is None or len(df) == 0:
                    break
                # 存 ISO 日期(与 stock_daily.date 对齐, 便于 factor_backtester join)
                rows = [(r.ts_code, d, r.close, r.dv_ttm, r.dv_ratio,
                         r.pe_ttm, r.pb, r.ps_ttm, r.total_mv, r.circ_mv, r.turnover_rate)
                        for r in df.itertuples()]
                c.executemany(
                    "INSERT OR REPLACE INTO daily_basic_monthly VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    rows)
                c.commit()
                n_ins += len(rows)
                print(f"  {i+1}/{len(dates)} {d}: {len(rows)}行 (dv_ttm非空 "
                      f"{df['dv_ttm'].notna().sum()})", flush=True)
                break
            except Exception as e:
                if attempt == 2:
                    print(f"  {d} FAIL: {str(e)[:80]}", flush=True)
                time.sleep(2 + attempt * 3)
        time.sleep(0.6)  # tushare 限频
    c.close()
    return n_ins


def main():
    n = backfill()
    c = sqlite3.connect(DB)
    cnt = c.execute("SELECT COUNT(*), COUNT(DISTINCT trade_date) FROM daily_basic_monthly").fetchone()
    dv = c.execute("SELECT COUNT(*) FROM daily_basic_monthly WHERE dv_ttm IS NOT NULL").fetchone()[0]
    c.close()
    print(f"[done] 本次新增 {n} 行; 表总计 {cnt[0]} 行 / {cnt[1]} 月末, dv_ttm非空 {dv}", flush=True)


if __name__ == "__main__":
    main()
