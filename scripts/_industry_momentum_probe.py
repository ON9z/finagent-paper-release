# -*- coding: utf-8 -*-
"""轻度验证: 申万L1「行业动量」(板块轮动) 是否携带 alpha。

守 regime 铁律: 只做诚实一阶探针(全样本 + 分年), 不宣称显著性(日频重叠观测裸 t 会夸大,
真实显著性须 Newey-West + 10闸门, 留给 factor_backtester 若探针为正)。

测试 A: 行业级动量(Moskowitz-Grinblatt A股版)
  - 每日行业收益 = 等权成员 change_pct 均值(剪裁 ±21% 去复权离群)
  - mom = 近 N 日累计收益; 每日横截面 rank → 分位
  - fwd = 未来 H 日累计收益
  - 报告 top 分位 vs bottom 分位 的 fwd 差(spread), 全样本 + 分年(regime 检查)
"""
import sqlite3
import numpy as np
import pandas as pd

MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
N, H = 20, 20   # 动量窗口 / 持有期

c = sqlite3.connect(MD)
c.execute("PRAGMA busy_timeout=5000")
# 行业日收益(等权成员 change_pct 均值, SQL 端轻量, 不把 11M 行拉进 pandas)
df = pd.read_sql_query("""
    SELECT s.date, st.industry_sw_l1 AS ind,
           AVG(CASE WHEN s.change_pct BETWEEN -21 AND 21 THEN s.change_pct END) AS ind_ret,
           COUNT(*) AS n
    FROM stock_daily_qfq s JOIN stocks st ON s.code = st.code
    WHERE st.delist_date IS NULL AND st.industry_sw_l1 IS NOT NULL
      AND s.change_pct IS NOT NULL
    GROUP BY s.date, st.industry_sw_l1
""", c)
c.close()

df = df.sort_values(["ind", "date"]).reset_index(drop=True)
g = df.groupby("ind")["ind_ret"]
df["mom"] = g.transform(lambda s: s.rolling(N, min_periods=N).sum())
# fwd[t] = 未来 H 日累计收益 = rolling(H).sum().shift(-H)
df["fwd"] = g.transform(lambda s: s.rolling(H, min_periods=H).sum().shift(-H))

# 每日行业横截面 rank(pct): 0~1
df["rk"] = df.groupby("date")["mom"].rank(pct=True)
df = df.dropna(subset=["mom", "fwd"])

n_ind = df.groupby("date")["ind"].nunique().median()
print(f"行业数(中位/日)={n_ind:.0f}  日期={df['date'].min()}~{df['date'].max()}  "
      f"观测={len(df)}  N={N} H={H}", flush=True)

top = df[df["rk"] >= 0.8]
bot = df[df["rk"] <= 0.2]
mid = df[(df["rk"] > 0.2) & (df["rk"] < 0.8)]

def ann(x):
    return x * (250.0 / H)   # 简单年化(H 日重叠)

print(f"\n=== 行业动量 全样本 (H={H} 日, 重叠观测, 裸 t 会夸大) ===")
print(f"  top(动量最强行业)  fwd均值={top['fwd'].mean():+.3f}%  n={len(top)}")
print(f"  bot(动量最弱行业)  fwd均值={bot['fwd'].mean():+.3f}%  n={len(bot)}")
print(f"  spread(top-bot)     ={top['fwd'].mean()-bot['fwd'].mean():+.3f}%  "
      f"(≈年化 {(top['fwd'].mean()-bot['fwd'].mean())*250/H:+.1f}%)")
print(f"  mid(中间60%)        fwd均值={mid['fwd'].mean():+.3f}%")

# 分年(regime 检查: 是否集中在某主题年)
print(f"\n=== 分年 spread(top-bot) fwd{H}日% ===")
for yr, gsub in df.groupby(df["date"].str[:4]):
    t = gsub[gsub["rk"] >= 0.8]["fwd"].mean()
    b = gsub[gsub["rk"] <= 0.2]["fwd"].mean()
    print(f"  {yr}: spread={t-b:+.3f}%  (top{t:+.3f}/bot{b:+.3f})")

# 反转检验: 动量最强行业是否次年反转(均值回归)?
print(f"\n=== 反转检验: 用 mom 排序后, 分位对应的 fwd 是否单调 ===")
df["q"] = pd.qcut(df["rk"], 5, labels=False) if df["rk"].nunique() > 5 else np.floor(df["rk"]*5).clip(0,4)
for qq in sorted(df["q"].unique()):
    sub = df[df["q"] == qq]
    print(f"  q{int(qq)}({sub['rk'].min():.2f}~{sub['rk'].max():.2f}): fwd={sub['fwd'].mean():+.3f}%  n={len(sub)}")
