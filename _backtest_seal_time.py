# -*- coding: utf-8 -*-
"""诊断性回测: 封板时间(龙头强度) vs 次日收益 —— 领先题材核心主张的第一环。

核心问题: 涨停股里, 封板越早(龙头越强), 次日收益是否越高?
  若连全市场层面"封板时序 -> 次日收益"都无单调信号, 则"题材内最早封板龙头"这一领先
  主张的"次日延续"环节就断了, 封板时序这条线可关, 不必再等 PIT/盘中数据。

口径(防伪证):
  - 只比"可买封板"(>=09:30, 排除 09:25 一字板/秒板买不到)。
  - 次日收益 = T+1 收盘 / T日涨停收盘 - 1 (即追板次日收益)。
  - 市值中性化: 每日 next_ret ~ log(total_mv) OLS 残差再算 IC, 排除"早封板=大票"的 size β。
  - 分年 + 规避 2023-07~2024-04 THS 污染段(系统性缺口)。
只读, 不写账本。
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
n_code = pool["code"].nunique()
print(f"涨停池: {len(pool)} 行 / {n_code} 只 / {pool['trade_date'].nunique()} 日")
qfq = pd.read_sql_query(
    "SELECT code, date, close, pre_close, total_mv FROM stock_daily_qfq "
    "WHERE date >= '2020-07-01' AND code IN (SELECT DISTINCT code FROM limitup_pool_ths)", conn)
conn.close()
print(f"qfq 读取: {len(qfq)} 行")

# 次日收益(T+1 交易日)
qfq = qfq.sort_values(["code", "date"])
qfq["next_ret"] = qfq.groupby("code")["close"].shift(-1) / qfq["close"] - 1

m = pool.merge(qfq[["code", "date", "total_mv", "next_ret"]],
               left_on=["code", "trade_date"], right_on=["code", "date"], how="inner")

def to_min(t):
    try:
        hh, mm = str(t).split(":")
        return int(hh) * 60 + int(mm)
    except Exception:
        return None

m["seal_min"] = m["limit_up_time"].map(to_min)
m = m.dropna(subset=["seal_min"])
buy = m[m["seal_min"] >= 570].copy()  # 09:30 = 570
print(f"可买封板(>=09:30): {len(buy)} 行 / {buy['trade_date'].nunique()} 日")

# ---- 每日横截面: 封板时间 rank vs 次日收益 的 Spearman IC ----
def daily_ic(g):
    if len(g) < 5:
        return pd.Series({"ic": np.nan, "n": len(g)})
    ic = stats.spearmanr(g["seal_min"].rank(), g["next_ret"])[0]
    return pd.Series({"ic": ic, "n": len(g)})

ic = buy.groupby("trade_date").apply(daily_ic).reset_index()

# ---- 市值中性化 IC ----
def daily_ic_resid(g):
    g = g.dropna(subset=["total_mv", "next_ret"])
    if len(g) < 5:
        return pd.Series({"ic_resid": np.nan})
    x = np.log(g["total_mv"]); y = g["next_ret"]
    xc = x - x.mean()
    if xc.var() == 0:
        return pd.Series({"ic_resid": np.nan})
    beta = (xc * y).sum() / (xc * xc).sum()
    resid = y - beta * x
    r = stats.spearmanr(g["seal_min"].rank(), resid)[0]
    return pd.Series({"ic_resid": r})

ic2 = buy.groupby("trade_date").apply(daily_ic_resid).reset_index()
ic = ic.merge(ic2, on="trade_date", how="left").dropna(subset=["ic"])
ic["year"] = ic["trade_date"].str[:4]
ic["seg"] = np.where((ic["trade_date"] >= "2023-07-01") & (ic["trade_date"] <= "2024-04-30"),
                     "polluted", "clean")

def icir(s):
    return s.mean() / s.std() * np.sqrt(len(s)) if s.std() > 0 else np.nan

print("\n=== 封板时间 -> 次日收益 IC(全样本) ===")
print(f"毛 IC 日均 {ic['ic'].mean():.4f}  ICIR={icir(ic['ic']):.2f}  n={len(ic)}")
print(f"市值中性化 IC 日均 {ic['ic_resid'].mean():.4f}  ICIR={icir(ic['ic_resid']):.2f}")

print("\n=== 分年毛 IC ===")
for y, g in ic.groupby("year"):
    print(f"  {y}: IC={g['ic'].mean():.4f}  resid={g['ic_resid'].mean():.4f}  n={len(g)}")

print("\n=== 污染段 vs 干净段 ===")
for s, g in ic.groupby("seg"):
    print(f"  {s}: IC={g['ic'].mean():.4f}  resid_IC={g['ic_resid'].mean():.4f}  n={len(g)}")

# ---- 早 1/3 vs 晚 1/3 的次日收益(直观) ----
b2 = buy.dropna(subset=["next_ret", "total_mv"]).copy()
b2["q"] = b2.groupby("trade_date")["seal_min"].transform(
    lambda x: pd.qcut(x.rank(method="first"), 3, labels=False))
if b2["q"].notna().any():
    early = b2[b2["q"] == 0]; late = b2[b2["q"] == 2]
    print("\n=== 早1/3 vs 晚1/3 次日收益 ===")
    print(f"  早封板: {early['next_ret'].mean():.4f} (n={len(early)})  晚封板: {late['next_ret'].mean():.4f} (n={len(late)})  差: {early['next_ret'].mean()-late['next_ret'].mean():.4f}")
    t, p = stats.ttest_ind(early["next_ret"], late["next_ret"], equal_var=False)
    print(f"  独立 t: {t:.2f}  p={p:.4f}")
    print(f"  全样本次日收益均值: {b2['next_ret'].mean():.4f}  (涨停次日整体 = 已知'不追'的负/弱)")
