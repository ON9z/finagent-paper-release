# -*- coding: utf-8 -*-
"""复审①续: 连板高度正向信号的可交易性验证 —— 防"又伪证"。

复审①发现连板高度是正向单调(越高越强), 但必须验证不是以下三个坑:
  坑A: 收益全在隔夜跳空(T+1开盘接力负)  -> 不可接力
  坑B: 高连板股封死买不到                 -> 执行墙
  坑C: 高连板=小盘妖股, 是 size β          -> 非独立 alpha
只读。
"""
import sqlite3, sys
import pandas as pd
import numpy as np
from scipy import stats
sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

conn = sqlite3.connect(DB)
pool = pd.read_sql_query(
    "SELECT trade_date, code, limit_up_time, continue_day_cnt, is_st, is_new FROM limitup_pool_ths", conn)
qfq = pd.read_sql_query(
    "SELECT code, date, open, close, total_mv FROM stock_daily_qfq "
    "WHERE date >= '2020-07-01' AND code IN (SELECT DISTINCT code FROM limitup_pool_ths)", conn)
conn.close()

def to_min(t):
    try:
        hh, mm = str(t).split(":"); return int(hh)*60+int(mm)
    except Exception:
        return None
pool["seal_min"] = pool["limit_up_time"].map(to_min)

qfq = qfq.sort_values(["code", "date"])
qfq["next_open"] = qfq.groupby("code")["open"].shift(-1)
qfq["next_close"] = qfq.groupby("code")["close"].shift(-1)
qfq["next2_close"] = qfq.groupby("code")["close"].shift(-2)

m = pool.merge(qfq[["code", "date", "close", "total_mv", "next_open", "next_close", "next2_close"]],
               left_on=["code", "trade_date"], right_on=["code", "date"], how="inner")
m = m[(m["is_st"].fillna(0).astype(int) == 0) & (m["is_new"].fillna(0).astype(int) == 0)]
m["ret_t1"] = m["next_close"] / m["close"] - 1
m["ret_intraday"] = m["next_close"] / m["next_open"] - 1          # T+1开盘买->收盘(日内接力)
m["ret_overnight"] = m["next2_close"] / m["next_open"] - 1        # T+1开盘买->T+2收盘(隔夜)
m["board"] = m["continue_day_cnt"].fillna(1).clip(upper=6)
m = m.dropna(subset=["ret_intraday", "ret_overnight", "total_mv"])

# 坑B: 高连板股可买性(非一字板 seal_min>=570 的占比)
m["buyable_seal"] = m["seal_min"] >= 570
print("=== 坑B: 连板高度 vs 可买封板占比(非一字板) ===")
for b in [1, 2, 3, 4, 5, 6]:
    sub = m[m["board"] == b]
    if len(sub):
        print(f"  {b}板: 可买占比={sub['buyable_seal'].mean():.1%}  (n={len(sub)})")

# 坑A: 高连板股 T+1开盘接力 是否负
print("\n=== 坑A: 连板高度 vs 次日收益构成(ret_t1 / 日内接力 / 隔夜) ===")
g = m.groupby("board").agg(r1=("ret_t1", "mean"), rintra=("ret_intraday", "mean"),
                           rover=("ret_overnight", "mean"), n=("ret_t1", "size"))
print(g.round(4))

# 坑C: 控制市值后, 连板高度(rank) -> 次日收益 的边际(Fama-MacBeth)
def daily_beta(g):
    if len(g) < 10:
        return pd.Series({"b_board": np.nan})
    X = pd.DataFrame({"board": g["board"], "lnmv": np.log(g["total_mv"])})
    X = pd.concat([pd.Series(1.0, index=g.index, name="const"), X], axis=1)
    y = g["ret_t1"]
    X = X.to_numpy(dtype=float); y = y.to_numpy(dtype=float)
    try:
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    except Exception:
        return pd.Series({"b_board": np.nan})
    return pd.Series({"b_board": beta[1]})

fm = m.groupby("trade_date").apply(daily_beta).reset_index().dropna(subset=["b_board"])
b = fm["b_board"]
t = b.mean() / b.std() * np.sqrt(len(b))
print(f"\n=== 坑C: 连板高度边际(控市值) Fama-MacBeth ===")
print(f"  b_board={b.mean():.5f}  t={t:.2f}  n_days={len(b)}  (正=连板高->收益高, 已控市值)")
print(f"  连板 vs log市值 相关: {stats.spearmanr(m['board'], np.log(m['total_mv']))[0]:+.3f}")
