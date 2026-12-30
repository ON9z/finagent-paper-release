"""P1 spike: T+1 日内/隔夜收益反转机制验证(用户动因分析 Layer 1)。

验证主张: A股 T+1 导致日内收益与隔夜收益强反转, 传统「12-1 总收益动量」把两者加总 →
总动量在源头被净掉。

定义(全用日线 OHLC, 无分钟线依赖, 用 close_{t-1} 而非 pre_close 使分解精确):
  intraday_t      = close_t / open_t - 1                    # 日内(开盘→收盘)
  overnight_t     = open_t / close_{t-1} - 1                # 隔夜(昨收→今开)
  total_t         = close_t / close_{t-1} - 1               # 总收益 = (1+overnight)(1+intraday)-1
  overnight_next_t= open_{t+1} / close_t - 1                # 今收→明开(下一段隔夜)
  total_next_t    = close_{t+1} / close_t - 1               # 前向总收益

问题(只测横截面 rank IC 的符号, 不是可交易 alpha 判定):
  Q1 反转: IC(intraday_t, overnight_next_t) 显著为负?  (日内赢家→隔夜折价)
  Q2 净掉: IC(intraday_t,total_next) 与 IC(overnight_t,total_next) 反号, 总动量 IC≈0?
  Q3 成分: 日内/隔夜收益 与 换手率 的符号(投机 vs 稳健)?
"""
from __future__ import annotations

import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2018-01-01"
GUARD = 0.30  # |ret|>30% 视为送转断点, 置 NaN (对齐 _load_qfq)


def _ic(a: pd.Series, b: pd.Series, date: pd.Series) -> pd.Series:
    """逐日横截面 spearman IC。"""
    tmp = pd.DataFrame({"d": date.values, "a": a.to_numpy(), "b": b.to_numpy()})
    tmp = tmp.dropna()
    return tmp.groupby("d").apply(lambda x: x["a"].corr(x["b"], method="spearman"))


def _report(label: str, ics: pd.Series):
    n = int(ics.notna().sum())
    if n < 30:
        print(f"  {label:34s} 样本不足 n={n}")
        return
    mu = float(ics.mean())
    sd = float(ics.std(ddof=1))
    t = mu / (sd / np.sqrt(n)) if sd > 0 else float("nan")
    pos = float((ics > 0).mean())
    print(f"  {label:34s} n={n:5d}  meanIC={mu:+.4f}  t={t:+6.2f}  正号占比={pos:.2f}")


def main() -> int:
    c = sqlite3.connect(DB)
    df = pd.read_sql_query(
        "SELECT code, date, open, close, turnover FROM stock_daily_qfq "
        "WHERE close > 0 AND date >= ? AND substr(code,1,1) NOT IN ('5','1') "
        "ORDER BY code, date", c, params=(SINCE,))
    c.close()
    print(f"[spike] 载入 {len(df):,} 行 (since={SINCE})")

    g = df.groupby("code", sort=False)
    df["close_prev"] = g["close"].shift(1)
    df["open_next"] = g["open"].shift(-1)
    df["close_next"] = g["close"].shift(-1)

    df["intraday"] = df["close"] / df["open"] - 1.0
    df["overnight"] = df["open"] / df["close_prev"] - 1.0
    df["total"] = df["close"] / df["close_prev"] - 1.0
    df["overnight_next"] = df["open_next"] / df["close"] - 1.0
    df["total_next"] = df["close_next"] / df["close"] - 1.0

    # 送转断点守卫: 任一段 |ret|>30% 视整行为断点, 剔除
    for col in ["intraday", "overnight", "total", "overnight_next", "total_next"]:
        df.loc[df[col].abs() > GUARD, col] = np.nan
    df = df[df[["intraday", "overnight", "total", "overnight_next", "total_next"]]
            .notna().all(axis=1)].copy()
    print(f"[spike] 守卫后有效样本 {len(df):,} 行")

    date = df["date"]
    print("\n== Q1 反转 (T+1 日内→隔夜) ==")
    _report("IC(intraday_t, overnight_next_t)", _ic(df["intraday"], df["overnight_next"], date))

    print("\n== Q2 净掉 (日内/隔夜/总 动量 → 前向总收益) ==")
    _report("IC(intraday_t, total_next_t)", _ic(df["intraday"], df["total_next"], date))
    _report("IC(overnight_t, total_next_t)", _ic(df["overnight"], df["total_next"], date))
    _report("IC(total_t, total_next_t)", _ic(df["total"], df["total_next"], date))

    print("\n== Q3 成分 (收益段 vs 换手率) ==")
    _report("IC(intraday_t, turnover_t)", _ic(df["intraday"], df["turnover"], date))
    _report("IC(overnight_t, turnover_t)", _ic(df["overnight"], df["turnover"], date))
    _report("IC(turnover_t, total_next_t)", _ic(df["turnover"], df["total_next"], date))
    return 0


if __name__ == "__main__":
    sys.exit(main())
