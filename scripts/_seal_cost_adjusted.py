# -*- coding: utf-8 -*-
"""轻度验证: 涨停封板质量 → 次日开盘→收盘, 扣 Amihud 动态成本后是否仍正。

目的: 唯一正格「连板-炸板 +1.54%」扣成本后是否存活。守 regime 铁律(追高/落刀家族已死)。
成本模型 = factor_backtester 的 BASE_COST + ILLIQ_COST*median_amount/amount 封顶 COST_CAP(单边),
往返 = 2*cost + 印花税0.05%(卖出)。
"""
import sqlite3
import numpy as np
import pandas as pd

MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
BASE_COST, ILLIQ_COST, COST_CAP = 0.001, 0.001, 0.0075
STAMP = 0.0005  # 印花税(卖出)

c = sqlite3.connect(MD)
df = pd.read_sql_query(
    "SELECT code,date,open,high,close,change_pct,amount FROM stock_daily "
    "WHERE close>0 AND open>0 AND amount>0", c)
st = pd.read_sql_query("SELECT code,is_st FROM stocks", c).set_index("code")["is_st"]
c.close()

df["is_st"] = df["code"].map(st).fillna(0).astype(int)

def limit_pct(code, is_st):
    if is_st:
        return 5.0
    if code.startswith(("30", "68", "689")):
        return 20.0
    if code.startswith(("8", "4", "92")):
        return 30.0
    return 10.0

df["lp"] = [limit_pct(r.code, r.is_st) for r in df.itertuples()]
df["pre_close"] = df["close"] / (1 + df["change_pct"] / 100.0)
df["limit_price"] = np.round(df["pre_close"] * (1 + df["lp"] / 100.0), 2)

df = df.sort_values(["code", "date"]).reset_index(drop=True)
df["next_open"] = df.groupby("code")["open"].shift(-1)
df["next_close"] = df.groupby("code")["close"].shift(-1)
df["next_ret"] = (df["next_close"] / df["next_open"] - 1.0) * 100.0
df["prev_limit"] = df.groupby("code")["change_pct"].shift(1) >= (df.groupby("code")["lp"].shift(1) - 0.3)

# Amihud 动态成本(单边): 用当日全市场中位成交额
daily_med = df.groupby("date")["amount"].median()
df["daily_med"] = df["date"].map(daily_med)
df["cost"] = (BASE_COST + ILLIQ_COST * (df["daily_med"] / df["amount"])).clip(upper=COST_CAP)
# 次日开盘买入(按次日成交额估冲击), 近似用当日成交额
df["rt_cost_pct"] = (2 * df["cost"] + STAMP) * 100.0  # 往返成本 %

is_limit = df["change_pct"] >= (df["lp"] - 0.3)
is_yizi = is_limit & (df["open"] >= df["close"] * 0.999)
is_huan = is_limit & ~is_yizi
is_zha = (~is_limit) & (df["high"] >= df["limit_price"] - 0.01)
df["class"] = "other"
df.loc[is_yizi, "class"] = "一字板"
df.loc[is_huan, "class"] = "换手封死"
df.loc[is_zha, "class"] = "炸板"

valid = df.dropna(subset=["next_ret"]).copy()
valid = valid[valid["class"] != "other"]
valid["board"] = np.where(valid["prev_limit"].fillna(False), "连板", "首板")
valid["net_ret"] = valid["next_ret"] - valid["rt_cost_pct"]

print("=== 扣成本后(Amihud 动态成本, 往返) 涨停次日 开盘→收盘 ===")
for b in ["首板", "连板"]:
    for cl in ["一字板", "换手封死", "炸板"]:
        sub = valid[(valid["board"] == b) & (valid["class"] == cl)]
        if len(sub) == 0:
            continue
        g, n, cost = sub["next_ret"].mean(), len(sub), sub["rt_cost_pct"].mean()
        net = sub["net_ret"].mean()
        win = (sub["net_ret"] > 0).mean() * 100
        print(f"  {b}-{cl:4s} n={n:6d} 毛={g:+.2f}% 成本={cost:.2f}% "
              f"净={net:+.2f}% 净胜率={win:.1f}%")

# 关键: 连板-炸板 是否存活
sub = valid[(valid["board"] == "连板") & (valid["class"] == "炸板")]
if len(sub):
    print(f"\n=== 连板-炸板(唯一正格) 明细 ===")
    print(f"  n={len(sub)} 毛={sub['next_ret'].mean():+.2f}% 中位={sub['next_ret'].median():+.2f}% "
          f"成本={sub['rt_cost_pct'].mean():.2f}% 净={sub['net_ret'].mean():+.2f}%")
    print(f"  成交额分布(元): 中位={sub['amount'].median():.0f} 25%={sub['amount'].quantile(0.25):.0f} "
          f"75%={sub['amount'].quantile(0.75):.0f}")
    # 按年看是否 regime 依赖
    sub["yr"] = sub["date"].str[:4]
    print("  分年净收益:")
    for yr, g in sub.groupby("yr"):
        print(f"    {yr}: n={len(g)} 净={g['net_ret'].mean():+.2f}% 毛={g['next_ret'].mean():+.2f}%")
