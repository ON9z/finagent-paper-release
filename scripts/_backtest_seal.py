# -*- coding: utf-8 -*-
"""日线级回测: 涨停股封板质量(一字/换手封死/炸板) → 次日开盘→收盘。

目的:
  1. 重新确认"涨停次日开盘追高 = 负期望"(长窗口)
  2. 回答"某些上市公司除外": 封板质量是否能切出"次日仍正溢价"的子集
  3. 验证 #22 的"炸板"部分(封板时间需分钟分辨率, 单独报告不可行)
"""
import sqlite3
import numpy as np
import pandas as pd

MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = r"C:/Users/<USER>\finagent\scripts\_backtest_seal_out.txt"
L = []
def p(s=""):
    L.append(str(s))

c = sqlite3.connect(MD)
df = pd.read_sql_query(
    "SELECT code,date,open,high,low,close,change_pct FROM stock_daily WHERE close>0 AND open>0",
    c)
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

# 次日开盘→收盘(按 code 排序, shift(-1) 即下一个交易日)
df = df.sort_values(["code", "date"]).reset_index(drop=True)
df["next_open"] = df.groupby("code")["open"].shift(-1)
df["next_close"] = df.groupby("code")["close"].shift(-1)
df["next_date"] = df.groupby("code")["date"].shift(-1)
df["next_ret"] = (df["next_close"] / df["next_open"] - 1.0) * 100.0

# 分类
is_limit = df["change_pct"] >= (df["lp"] - 0.3)          # 涨停(封死)
is_yizi = is_limit & (df["open"] >= df["close"] * 0.999)  # 一字板(开盘即涨停)
is_huan = is_limit & ~is_yizi                             # 换手封死(盘中封板)
is_zha = (~is_limit) & (df["high"] >= df["limit_price"] - 0.01)  # 炸板(触板未封)

df["class"] = "other"
df.loc[is_yizi, "class"] = "一字板"
df.loc[is_huan, "class"] = "换手封死"
df.loc[is_zha, "class"] = "炸板"

# 只统计有次日数据的样本
valid = df.dropna(subset=["next_ret"])

def bucket_report(sub, label):
    n = len(sub)
    if n == 0:
        p(f"  {label}: 无样本")
        return
    ret = sub["next_ret"]
    win = (ret > 0).mean() * 100
    p(f"  {label:6s} n={n:6d}  开盘→收盘均值={ret.mean():+.2f}%  中位={ret.median():+.2f}%  "
      f"胜率={win:.1f}%")

p("=== 全样本: 涨停(封死) 次日开盘→收盘 ===")
bucket_report(valid[valid["class"].isin(["一字板", "换手封死"])], "涨停合计")
p("  按封板质量拆分:")
bucket_report(valid[valid["class"] == "一字板"], "一字板")
bucket_report(valid[valid["class"] == "换手封死"], "换手封死")
bucket_report(valid[valid["class"] == "炸板"], "炸板")

p("\n=== 按连板高度 × 封板质量(换手封死为主, 次日开盘→收盘) ===")
# 连板高度: 前一日是否也涨停
df = df.sort_values(["code", "date"]).reset_index(drop=True)
df["prev_limit"] = df.groupby("code")["change_pct"].shift(1) >= (
    df.groupby("code")["lp"].shift(1) - 0.3)
def board_height(code_date):
    pass

# 简化: 用"前一日是否涨停"二分 首板 vs 连板
valid2 = valid[valid["class"] != "other"].copy()
prev = df[["code", "date", "prev_limit"]].drop_duplicates(["code", "date"])
valid2 = valid2.merge(prev, on=["code", "date"], how="left")
valid2["board"] = np.where(valid2["prev_limit"].fillna(False), "连板", "首板")

for b in ["首板", "连板"]:
    for cl in ["一字板", "换手封死", "炸板"]:
        bucket_report(valid2[(valid2["board"] == b) & (valid2["class"] == cl)],
                      f"{b}-{cl}")

p("\n=== 结论判定 ===")
huan = valid2[(valid2["board"] == "首板") & (valid2["class"] == "换手封死")]
zha = valid2[(valid2["board"] == "首板") & (valid2["class"] == "炸板")]
if len(huan) and len(zha):
    p(f"  首板换手封死 {len(huan)} 样本 均值 {huan['next_ret'].mean():+.2f}%")
    p(f"  首板炸板     {len(zha)} 样本 均值 {zha['next_ret'].mean():+.2f}%")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("done")
