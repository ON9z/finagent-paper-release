# -*- coding: utf-8 -*-
"""地域(area)动量探针: 32省市轮动是否有截面α(守 regime 铁律, 一阶裸t, 显著性留给 factor_backtester)。"""
import sqlite3, numpy as np, pandas as pd
MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
N, H = 20, 20
c = sqlite3.connect(MD); c.execute("PRAGMA busy_timeout=5000")
df = pd.read_sql_query("""
    SELECT s.date, st.area AS grp,
           AVG(CASE WHEN s.change_pct BETWEEN -21 AND 21 THEN s.change_pct END) AS ret,
           COUNT(*) AS n
    FROM stock_daily_qfq s JOIN stocks st ON s.code = st.code
    WHERE st.delist_date IS NULL AND st.area IS NOT NULL AND s.change_pct IS NOT NULL
    GROUP BY s.date, st.area
""", c); c.close()
df = df.sort_values(["grp","date"]).reset_index(drop=True)
g = df.groupby("grp")["ret"]
df["mom"] = g.transform(lambda s: s.rolling(N,min_periods=N).sum())
df["fwd"] = g.transform(lambda s: s.rolling(H,min_periods=H).sum().shift(-H))
df["rk"] = df.groupby("date")["mom"].rank(pct=True)
df = df.dropna(subset=["mom","fwd"])
n_g = df.groupby("date")["grp"].nunique().median()
top = df[df["rk"]>=0.8]["fwd"].mean(); bot = df[df["rk"]<=0.2]["fwd"].mean()
print(f"地域数(中位/日)={n_g:.0f} 日期={df['date'].min()}~{df['date'].max()} 观测={len(df)}")
print(f"地域动量 spread(top-bot) fwd{H}日 = {top-bot:+.3f}%  (top{top:+.3f}/bot{bot:+.3f})  ≈年化{(top-bot)*250/H:+.1f}%")
print("分年 spread:")
for yr, sub in df.groupby(df["date"].str[:4]):
    t = sub[sub["rk"]>=0.8]["fwd"].mean(); b = sub[sub["rk"]<=0.2]["fwd"].mean()
    print(f"  {yr}: {t-b:+.3f}%  (top{t:+.3f}/bot{b:+.3f})")
