# -*- coding: utf-8 -*-
"""轻度验证: 申万 L2「行业动量」是否在细粒度(131行业)下翻盘(Test A 在 L1 是死, spread -0.10%)。

关键问题: L1(32行业)无截面α, 是否 L2(131行业)更细粒度能抓到轮动? 半导体(180只)单列案例。

守 regime 铁律: 只做一阶探针(全样本+分年), 裸 t 会夸大, 显著性留给 factor_backtester。
"""
import sqlite3
import numpy as np
import pandas as pd

MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
N, H = 20, 20

c = sqlite3.connect(MD)
c.execute("PRAGMA busy_timeout=5000")
# 行业日收益(等权成员 change_pct 均值, SQL 端轻量)
df = pd.read_sql_query("""
    SELECT s.date, st.industry_sw_l2 AS ind,
           AVG(CASE WHEN s.change_pct BETWEEN -21 AND 21 THEN s.change_pct END) AS ind_ret,
           COUNT(*) AS n
    FROM stock_daily_qfq s JOIN stocks st ON s.code = st.code
    WHERE st.delist_date IS NULL AND st.industry_sw_l2 IS NOT NULL
      AND s.change_pct IS NOT NULL
    GROUP BY s.date, st.industry_sw_l2
""", c)
c.close()

df = df.sort_values(["ind", "date"]).reset_index(drop=True)
g = df.groupby("ind")["ind_ret"]
df["mom"] = g.transform(lambda s: s.rolling(N, min_periods=N).sum())
df["fwd"] = g.transform(lambda s: s.rolling(H, min_periods=H).sum().shift(-H))
df["rk"] = df.groupby("date")["mom"].rank(pct=True)
df = df.dropna(subset=["mom", "fwd"])

n_ind = df.groupby("date")["ind"].nunique().median()
print(f"L2行业数(中位/日)={n_ind:.0f}  日期={df['date'].min()}~{df['date'].max()}  "
      f"观测={len(df)}  N={N} H={H}", flush=True)

top = df[df["rk"] >= 0.8]
bot = df[df["rk"] <= 0.2]
def ann(x): return x * (250.0 / H)
print(f"\n=== L2 行业动量 全样本 ===")
print(f"  top fwd={top['fwd'].mean():+.3f}%  bot fwd={bot['fwd'].mean():+.3f}%  "
      f"spread={top['fwd'].mean()-bot['fwd'].mean():+.3f}%  "
      f"(≈年化 {ann(top['fwd'].mean()-bot['fwd'].mean()):+.1f}%)")

print(f"\n=== 分年 spread(top-bot) fwd{H}日% ===")
for yr, gsub in df.groupby(df["date"].str[:4]):
    t = gsub[gsub["rk"] >= 0.8]["fwd"].mean()
    b = gsub[gsub["rk"] <= 0.2]["fwd"].mean()
    print(f"  {yr}: spread={t-b:+.3f}%  (top{t:+.3f}/bot{b:+.3f})")

# 半导体案例: 半导体自身动量 → 自身未来收益(时间序列自相关), 及相对全市场强弱
print(f"\n=== 半导体案例 (ind='半导体') ===")
semi = df[df["ind"] == "半导体"].copy()
if len(semi):
    # 半导体动量分位(在半导体自身时间序列内) → 未来收益
    semi["semi_rk"] = semi["mom"].rank(pct=True)
    s_top = semi[semi["semi_rk"] >= 0.8]["fwd"].mean()
    s_bot = semi[semi["semi_rk"] <= 0.2]["fwd"].mean()
    print(f"  半导体自身动量 20日: top fwd={s_top:+.3f}%  bot fwd={s_bot:+.3f}%  "
          f"spread={s_top-s_bot:+.3f}% (时序自相关)")
    # 半导体在全L2行业里的动量 rank → 未来收益(截面: 半导体这个'行业'的相对动量是否有预测力)
    semi["cross_rk"] = df[df["ind"]=="半导体"].groupby("date")["mom"].rank(pct=True) if False else semi["rk"]
    c_hi = semi[semi["rk"] >= 0.8]["fwd"].mean()
    c_lo = semi[semi["rk"] <= 0.2]["fwd"].mean()
    print(f"  半导体在L2截面的相对动量: 高位时 fwd={c_hi:+.3f}%  低位时 fwd={c_lo:+.3f}%  "
          f"(n_hi={len(semi[semi['rk']>=0.8])}/n_lo={len(semi[semi['rk']<=0.2])})")
