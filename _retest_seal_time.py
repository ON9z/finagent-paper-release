# -*- coding: utf-8 -*-
"""重测封板时序 —— 纠正上一轮的"单变量 + 单一执行方式"过度证伪。

上一轮错误: 只看早/晚封板均值差(单变量), 且只测"T日打板"(买不到早封板)就宣布不可交易。
本轮纠正:
  1) 多因素边际: 次日收益 ~ 封板时间(连续) + log市值 + 连板数, Fama-MacBeth 取封板时间边际系数。
  2) 枚举执行方式(信号有效后看怎么变现):
       a) 次日开盘接力(日内): T+1 开盘买 -> T+1 收盘卖
       b) 次日开盘接力(隔夜): T+1 开盘买 -> T+2 收盘卖
     早封板 vs 晚封板, 哪个执行方式有正收益。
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
    "SELECT trade_date, code, limit_up_time, continue_day_cnt FROM limitup_pool_ths", conn)
qfq = pd.read_sql_query(
    "SELECT code, date, open, close, total_mv, turnover FROM stock_daily_qfq "
    "WHERE date >= '2020-07-01' AND code IN (SELECT DISTINCT code FROM limitup_pool_ths)", conn)
conn.close()

def to_min(t):
    try:
        hh, mm = str(t).split(":"); return int(hh)*60+int(mm)
    except Exception:
        return None
pool["seal_min"] = pool["limit_up_time"].map(to_min)

# qfq 前向价
qfq = qfq.sort_values(["code", "date"])
qfq["next_open"] = qfq.groupby("code")["open"].shift(-1)     # T+1 开盘
qfq["next_close"] = qfq.groupby("code")["close"].shift(-1)   # T+1 收盘
qfq["next2_close"] = qfq.groupby("code")["close"].shift(-2)  # T+2 收盘

m = pool.merge(qfq[["code", "date", "close", "total_mv", "turnover", "next_open", "next_close", "next2_close"]],
               left_on=["code", "trade_date"], right_on=["code", "date"], how="inner")
m = m.dropna(subset=["seal_min", "next_close"])
m = m[m["seal_min"] >= 570].copy()  # 可买封板(排除一字板)

# 执行方式收益
m["ret_t1"] = m["next_close"] / m["close"] - 1                    # T日收盘->T+1收盘(上轮口径)
m["ret_intraday"] = m["next_close"] / m["next_open"] - 1          # T+1开盘买->T+1收盘卖(日内接力)
m["ret_overnight"] = m["next2_close"] / m["next_open"] - 1        # T+1开盘买->T+2收盘卖(隔夜接力)
m = m.dropna(subset=["ret_intraday", "ret_overnight", "total_mv"])

# ---- 1) 多因素边际: 每日横截面 ret_t1 ~ seal_rank + log_mv + board, Fama-MacBeth ----
def daily_beta(g):
    if len(g) < 10:
        return pd.Series({"b_seal": np.nan, "b_seal_std": np.nan})
    X = pd.DataFrame({
        "seal": g["seal_min"].rank(pct=True),     # 0=早封板, 1=晚封板
        "lnmv": np.log(g["total_mv"]),
        "board": g["continue_day_cnt"].fillna(1),
    })
    X = pd.concat([pd.Series(1.0, index=g.index, name="const"), X], axis=1)
    y = g["ret_t1"]
    X = X.to_numpy(dtype=float); y = y.to_numpy(dtype=float)
    try:
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    except Exception:
        return pd.Series({"b_seal": np.nan, "b_seal_std": np.nan})
    return pd.Series({"b_seal": beta[1], "b_seal_std": np.nan})

fm = m.groupby("trade_date").apply(daily_beta).reset_index().dropna(subset=["b_seal"])
b_seal = fm["b_seal"]
t_seal = b_seal.mean() / b_seal.std() * np.sqrt(len(b_seal))
print(f"=== 多因素边际(Fama-MacBeth): ret_t1 ~ 封板时间 + log市值 + 连板 ===")
print(f"  封板时间边际系数(rank) b_seal = {b_seal.mean():.4f}  t = {t_seal:.2f}  n_days={len(b_seal)}")
print(f"  (b_seal 为负 = 封板早 -> 次日收益高, 且已控制市值+连板)")

# ---- 2) 执行方式: 早封板 vs 晚封板 的 日内/隔夜 接力收益 ----
m["early"] = m["seal_min"] < 600  # 09:30-09:40 早封板
print("\n=== 执行方式枚举: 早封板 vs 晚封板 次日接力收益 ===")
for col, name in [("ret_t1", "T日收盘->T+1收盘(上轮)"),
                  ("ret_intraday", "T+1开盘买->T+1收盘(日内接力)"),
                  ("ret_overnight", "T+1开盘买->T+2收盘(隔夜接力)")]:
    e = m[m["early"]][col]; l = m[~m["early"]][col]
    t, p = stats.ttest_ind(e, l, equal_var=False)
    print(f"  {name:32s} 早={e.mean():+.4f}(n={len(e)}) 晚={l.mean():+.4f}(n={len(l)}) 差={e.mean()-l.mean():+.4f} t={t:.1f} p={p:.3f}")

# 关键: 早封板的日内/隔夜接力, 绝对收益是否为正(可交易性)
print("\n=== 早封板股各执行方式的绝对收益(是否可交易) ===")
early = m[m["early"]]
for col, name in [("ret_intraday", "日内接力"), ("ret_overnight", "隔夜接力"), ("ret_t1", "T日收盘持有")]:
    s = early[col].dropna()
    t, p = stats.ttest_1samp(s, 0)
    print(f"  早封板 {name:10s} 均值={s.mean():+.4f}  t={t:.1f} p={p:.3f} 中位数={s.median():+.4f}")
