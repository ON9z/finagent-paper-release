# -*- coding: utf-8 -*-
"""轻度验证 B: 行业中性动量 (industry-neutral momentum) 是否携带 alpha。

行业中性动量 = 个股近N日收益 − 其行业近N日均收益(隔离板块β, 只剩个股特异动量)。
对应用户反思「选对板块选错股最关键」(finagent-reflection-20260827): 去掉板块β后,
个股在行业内的相对强弱是否可预测。守 regime 铁律, 只做一阶探针(全样本+分年)。
"""
import gc
import sqlite3
import numpy as np
import pandas as pd

MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
N, H = 20, 20

c = sqlite3.connect(MD)
c.execute("PRAGMA busy_timeout=5000")
# 一次拉全: (code, date, change_pct, ind), 只留活跃+有分类
df = pd.read_sql_query("""
    SELECT s.code, s.date, s.change_pct AS ret, st.industry_sw_l1 AS ind
    FROM stock_daily_qfq s JOIN stocks st ON s.code = st.code
    WHERE st.delist_date IS NULL AND st.industry_sw_l1 IS NOT NULL
      AND s.change_pct IS NOT NULL
""", c)
c.close()
print(f"加载 {len(df)} 行", flush=True)
df["ret"] = df["ret"].clip(-21, 21)   # 去复权离群

df = df.sort_values(["code", "date"]).reset_index(drop=True)
gcode = df.groupby("code")["ret"]
df["stock_mom"] = gcode.transform(lambda s: s.rolling(N, min_periods=N).sum())
df["fwd"] = gcode.transform(lambda s: s.rolling(H, min_periods=H).sum().shift(-H))
del gcode

# 行业动量 = 当日各成员 stock_mom 的等权均值
df["ind_mom"] = df.groupby(["date", "ind"])["stock_mom"].transform("mean")
df["neutral"] = df["stock_mom"] - df["ind_mom"]

df = df.dropna(subset=["neutral", "fwd"])
# 每日横截面 rank(pct)
df["rk"] = df.groupby("date")["neutral"].rank(pct=True)

n_stk = df.groupby("date")["code"].nunique().median()
print(f"股票数(中位/日)={n_stk:.0f}  日期={df['date'].min()}~{df['date'].max()}  "
      f"观测={len(df)}", flush=True)

top = df[df["rk"] >= 0.8]
bot = df[df["rk"] <= 0.2]
print(f"\n=== 行业中性动量 全样本 (N={N} H={H}, 重叠观测裸t夸大) ===")
print(f"  top(行业内最强)  fwd={top['fwd'].mean():+.3f}%  n={len(top)}")
print(f"  bot(行业内最弱)  fwd={bot['fwd'].mean():+.3f}%  n={len(bot)}")
print(f"  spread(top-bot)  ={top['fwd'].mean()-bot['fwd'].mean():+.3f}%  "
      f"(≈年化 {(top['fwd'].mean()-bot['fwd'].mean())*250/H:+.1f}%)")

print(f"\n=== 分年 spread(top-bot) fwd{H}日% ===")
for yr, gsub in df.groupby(df["date"].str[:4]):
    t = gsub[gsub["rk"] >= 0.8]["fwd"].mean()
    b = gsub[gsub["rk"] <= 0.2]["fwd"].mean()
    print(f"  {yr}: spread={t-b:+.3f}%  (top{t:+.3f}/bot{b:+.3f})")

print(f"\n=== 分位单调性 ===")
df["q"] = (df["rk"] * 5).astype(int).clip(0, 4)
for qq in sorted(df["q"].unique()):
    sub = df[df["q"] == qq]
    print(f"  q{qq}: fwd={sub['fwd'].mean():+.3f}%  n={len(sub)}")
del df
gc.collect()
