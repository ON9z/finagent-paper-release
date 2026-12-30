# -*- coding: utf-8 -*-
"""复审①: 连板高度反向 —— 是"反向信号被叫死"还是"真死"?

记忆 claim: 连板高度反向(≥3板越高越亏), 被定案为"死"。
复审问题: 连板数精细分桶 -> 次日/5日收益, 是否单调反向(可执行: 回避高连板/做多首板)?
  若单调反向 = 反向选股信号, 应捞回(归"反向可执行", 非死)。
  若 ≈0 或乱跳 = 真死。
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
    "SELECT code, date, close FROM stock_daily_qfq "
    "WHERE date >= '2020-07-01' AND code IN (SELECT DISTINCT code FROM limitup_pool_ths)", conn)
conn.close()

qfq = qfq.sort_values(["code", "date"])
qfq["ret_t1"] = qfq.groupby("code")["close"].shift(-1) / qfq["close"] - 1
qfq["ret_t5"] = qfq.groupby("code")["close"].shift(-5) / qfq["close"] - 1
qfq["ret_t20"] = qfq.groupby("code")["close"].shift(-20) / qfq["close"] - 1

m = pool.merge(qfq[["code", "date", "ret_t1", "ret_t5", "ret_t20"]],
               left_on=["code", "trade_date"], right_on=["code", "date"], how="inner")
# 剔除 ST/新股(它们涨停规则不同, 5% 涨停)
m = m[(m["is_st"].fillna(0).astype(int) == 0) & (m["is_new"].fillna(0).astype(int) == 0)]
m["board"] = m["continue_day_cnt"].fillna(1).clip(upper=6)

def bucket_label(b):
    return f"{int(b)}板" if b < 6 else "6板+"

m["blabel"] = m["board"].map(bucket_label)
order = ["1板", "2板", "3板", "4板", "5板", "6板+"]
print("=== 连板高度分桶 -> 次日/5日/20日收益 ===")
g = m.groupby("blabel", observed=True).agg(
    n=("ret_t1", "size"), r1=("ret_t1", "mean"), r5=("ret_t5", "mean"), r20=("ret_t20", "mean"))
g = g.reindex(order)
print(g.round(4))

# 单调性: 连板数(连续) vs 收益 Spearman
print("\n=== 连板数(连续) vs 收益 Spearman ===")
for col, name in [("ret_t1", "次日"), ("ret_t5", "5日"), ("ret_t20", "20日")]:
    sub = m.dropna(subset=[col])
    r, p = stats.spearmanr(sub["board"], sub[col])
    print(f"  board -> {name}: r={r:+.4f}  p={p:.4f}  n={len(sub)}")

# 首板 vs 3板+ 的收益差(可执行口径: 回避高连板)
print("\n=== 首板 vs 3板+ 收益差(可执行: 做多首板/回避高连板) ===")
for col, name in [("ret_t1", "次日"), ("ret_t5", "5日"), ("ret_t20", "20日")]:
    f = m[m["board"] == 1][col].dropna(); h = m[m["board"] >= 3][col].dropna()
    t, p = stats.ttest_ind(f, h, equal_var=False)
    print(f"  {name}: 首板={f.mean():+.4f}  3板+={h.mean():+.4f}  差={f.mean()-h.mean():+.4f}  t={t:.1f}  p={p:.3f}")

# 分年: 反向信号是否稳定
print("\n=== 分年 board->次日 收益 Spearman ===")
for y, gg in m.groupby(m["trade_date"].str[:4]):
    sub = gg.dropna(subset=["ret_t1"])
    if len(sub) < 200:
        continue
    r, p = stats.spearmanr(sub["board"], sub["ret_t1"])
    print(f"  {y}: r={r:+.4f}  n={len(sub)}")
