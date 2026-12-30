# -*- coding: utf-8 -*-
"""补充 check: 封板时间 -> 次日收益 的单调性 + 首板/连板交叉 + 可交易性边界。只读。"""
import sqlite3, sys
import pandas as pd
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

conn = sqlite3.connect(DB)
pool = pd.read_sql_query(
    "SELECT trade_date, code, limit_up_time, continue_day_cnt, is_st, is_new FROM limitup_pool_ths", conn)
qfq = pd.read_sql_query(
    "SELECT code, date, close, total_mv FROM stock_daily_qfq "
    "WHERE date >= '2020-07-01' AND code IN (SELECT DISTINCT code FROM limitup_pool_ths)", conn)
conn.close()

qfq = qfq.sort_values(["code", "date"])
qfq["next_ret"] = qfq.groupby("code")["close"].shift(-1) / qfq["close"] - 1

m = pool.merge(qfq[["code", "date", "total_mv", "next_ret"]],
               left_on=["code", "trade_date"], right_on=["code", "date"], how="inner")
def to_min(t):
    try:
        hh, mm = str(t).split(":"); return int(hh)*60+int(mm)
    except Exception:
        return None
m["seal_min"] = m["limit_up_time"].map(to_min)
m = m.dropna(subset=["seal_min", "next_ret"])

# 1) 封板时间分桶 -> 次日收益(单调性)
bins = [0, 565, 570, 600, 660, 780, 840, 870, 900]
labels = ["09:25一字", "09:30-09:40", "09:40-10:00", "10:00-11:00", "11:00-13:00", "13:00-14:00", "14:00-14:30", "14:30-15:00"]
m["bucket"] = pd.cut(m["seal_min"], bins=bins, labels=labels, right=False)
print("=== 封板时间分桶 -> 次日收益(单调性) ===")
g = m.groupby("bucket", observed=True).agg(n=("next_ret","size"), ret=("next_ret","mean"), mv=("total_mv","median"))
print(g.round(4))

# 2) 首板 vs 连板 次日收益(交叉验证"连板高度反向")
m["first_board"] = m["continue_day_cnt"].fillna(1) <= 1
print("\n=== 首板 vs 连板 次日收益 ===")
for fb, gg in m.groupby("first_board"):
    print(f"  {'首板' if fb else '连板'}: n={len(gg)} ret={gg['next_ret'].mean():.4f}")

# 3) 封板时间信号 在首板/连板内是否都成立
print("\n=== 封板时间分桶 x 首板/连板 次日收益 ===")
piv = m.pivot_table(index="bucket", columns="first_board", values="next_ret", aggfunc=["mean","size"], observed=True)
print(piv.round(4))
