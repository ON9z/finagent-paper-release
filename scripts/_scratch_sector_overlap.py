# -*- coding: utf-8 -*-
"""验证: 板块内相对强弱(sector_rel_ret)作为负向过滤器, 对现有红利低波篮子的边际价值。

结论铺垫: sector_rel_ret 唯一真值 = 负向过滤器(做多「板块内近期胜者」-1.5% net-of-cost, size中性不缩水);
做多「板块内输家」≈0(无正向 alpha)。问题: 把这个过滤器接进红利低波选股器, 能排除几只股?
若篮子股天然在「输家侧」(低波动高股息=低动量), 过滤器冗余, 坐实「板块因子无可部署选股增量」。
"""
import sys
import sqlite3
import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import dividend_lowvol_selector as dlv

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
LOOKBACK = 20  # 与 sector_rel_ret 的 days 对齐(20 日)

res = dlv.select()
if res.get("error"):
    print("选股器错误:", res["error"])
    sys.exit(1)
asof = res["asof"]
codes = [s["code"] for mkt in ("沪", "深") for s in res[mkt]]
print(f"asof={asof} 篮子={codes}", flush=True)

c = sqlite3.connect(DB)
c.execute("PRAGMA busy_timeout=5000")

# 1) 全市场每只股截至 asof 的 20 日收益
px = pd.read_sql_query(
    "SELECT code, date, close FROM stock_daily_qfq "
    "WHERE close>0 AND date<=? ORDER BY code,date", c, params=(asof,))
px = px[~px["code"].str.startswith(("5", "1"))]  # 去基金/债券
tail21 = px.groupby("code").tail(LOOKBACK + 1)
agg = tail21.groupby("code")["close"].agg(["first", "last"])
agg = agg[agg["first"] > 0]
r20 = (agg["last"] / agg["first"] - 1.0).rename("r20").reset_index()

# 2) 行业映射
stk = pd.read_sql_query("SELECT code, industry_sw_l1 FROM stocks", c)
c.close()
m = r20.merge(stk, on="code", how="left")
m["industry"] = m["industry_sw_l1"].fillna("未知")

# 3) 行业等权 20 日收益(全市场), 算每只 relative = r20 - sec_mean
sec_mean = m.groupby("industry")["r20"].transform("mean")
m["rel"] = m["r20"] - sec_mean
m = m.dropna(subset=["rel"])

# 全市场 relative 分位参考
q90 = m["rel"].quantile(0.90)
med = m["rel"].median()
print(f"\n全市场「板块内相对强弱」分位: 中位={med*100:+.2f}%  top10%阈值={q90*100:+.2f}%", flush=True)

# 4) 篮子每只的 relative + 全市场分位
print(f"\n篮子 {len(codes)} 只的板块内相对强弱(relative>0=近期跑赢板块=会被负向过滤器排除):", flush=True)
n_winner = 0
for s in res["沪"] + res["深"]:
    row = m[m["code"] == s["code"]]
    if row.empty:
        print(f"  {s['code']} {s['name']}: 无20日数据", flush=True)
        continue
    rel = row["rel"].iloc[0]
    pct = float((m["rel"] < rel).mean() * 100)  # 全市场分位
    flag = "★胜者侧" if rel > q90 else ("胜者侧" if rel > med else "输者侧")
    if rel > med:
        n_winner += 1
    print(f"  {s['code']} {s['name']} ({s['industry']}): rel={rel*100:+.2f}% 全市场分位={pct:.0f}%  [{flag}]", flush=True)

print(f"\n结论: {n_winner}/{len(codes)} 只落在「胜者侧」(>全市场中位), "
      f"{sum(1 for _ in res['沪']+res['深']) - n_winner} 只在输者侧。", flush=True)
