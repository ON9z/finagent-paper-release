# -*- coding: utf-8 -*-
"""题材识别器探针 —— 捞回被上一轮误杀的"封板时序"价值。

上一轮错误: 把"封板时序"当"直接交易龙头"的信号, 发现龙头买不到就整条线关掉。
本轮纠正: 封板时序的正确用途是"识别龙头 -> 定位最强题材 -> 买题材内买得到的跟风股"。

核心问题: 题材龙头强度(当日早封板占比)高 -> 该题材内"晚封板可买跟风股"次日收益是否更高?
  若成立 = 封板时序作为题材识别器有可交易价值(买强题材的可买跟风股), 捞回成功。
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
    "SELECT trade_date, code, limit_up_time, limit_up_reason, continue_day_cnt FROM limitup_pool_ths", conn)
qfq = pd.read_sql_query(
    "SELECT code, date, close, total_mv FROM stock_daily_qfq "
    "WHERE date >= '2020-07-01' AND code IN (SELECT DISTINCT code FROM limitup_pool_ths)", conn)
conn.close()

def to_min(t):
    try:
        hh, mm = str(t).split(":"); return int(hh)*60+int(mm)
    except Exception:
        return None
pool["seal_min"] = pool["limit_up_time"].map(to_min)
pool = pool.dropna(subset=["seal_min"])

qfq = qfq.sort_values(["code", "date"])
qfq["next_ret"] = qfq.groupby("code")["close"].shift(-1) / qfq["close"] - 1
m = pool.merge(qfq[["code", "date", "total_mv", "next_ret"]],
               left_on=["code", "trade_date"], right_on=["code", "date"], how="inner")
m = m.dropna(subset=["next_ret"])
print(f"合并后样本: {len(m)} 行 / {m['trade_date'].nunique()} 日")

# 题材标签: 涨停原因按 "+" 拆分
m["themes"] = m["limit_up_reason"].fillna("").astype(str).str.split("+")
m["is_early"] = (m["seal_min"] >= 570) & (m["seal_min"] < 600)   # 早封板龙头
m["is_buyable"] = m["seal_min"] >= 600                            # 晚封板可买跟风股

# explode 成 (trade_date, code, theme, is_early, ...) 一行一标签
e = m[["trade_date", "code", "themes", "is_early", "is_buyable", "seal_min", "next_ret", "total_mv"]] \
    .explode("themes")
e["themes"] = e["themes"].str.strip()
e = e[(e["themes"] != "") & (e["themes"].notna())]

# 假题材黑名单(个股事件/非题材), 剔除
BAD = {"ST", "新股", "次新", "次新股", "摘帽", "举牌", "业绩", "业绩增长", "国企改革", "央企",
       "一带一路", "并购", "重组", "股权", "增持", "回购", "定增", "高送转"}
e = e[~e["themes"].str.contains("|".join(BAD), na=False)]

# 题材龙头强度: 每日每题材 早封板占比(至少 3 个涨停才构成"题材")
td = e.groupby(["trade_date", "themes"]).agg(n=("code", "size"), n_early=("is_early", "sum")).reset_index()
td["early_ratio"] = td["n_early"] / td["n"]
td = td[td["n"] >= 3]

# 可买跟风股(晚封板), 归属题材的龙头强度(多标签取 max = 是否身处强龙头题材)
f = e[e["is_buyable"]].merge(td[["trade_date", "themes", "early_ratio"]],
                             on=["trade_date", "themes"], how="inner")
f = f.groupby(["trade_date", "code", "next_ret", "total_mv"]).agg(
    theme_lead=("early_ratio", "max"), n_themes=("themes", "size")).reset_index()
print(f"可买跟风股(有强题材归属): {len(f)} 行")

# 分3桶: 弱/中/强龙头题材
f["q"] = f.groupby("trade_date")["theme_lead"].transform(
    lambda x: pd.qcut(x.rank(method="first"), 3, labels=False, duplicates="drop"))
f = f.dropna(subset=["q"])

print("\n=== 题材龙头强度 -> 可买跟风股次日收益(3桶) ===")
print(f"  弱龙头题材跟风股: ret={f[f['q']==0]['next_ret'].mean():+.4f} (n={len(f[f['q']==0])})")
print(f"  中龙头题材跟风股: ret={f[f['q']==1]['next_ret'].mean():+.4f} (n={len(f[f['q']==1])})")
print(f"  强龙头题材跟风股: ret={f[f['q']==2]['next_ret'].mean():+.4f} (n={len(f[f['q']==2])})")
hi = f[f["q"] == 2]["next_ret"]; lo = f[f["q"] == 0]["next_ret"]
t, p = stats.ttest_ind(hi, lo, equal_var=False)
print(f"  强-弱 差={hi.mean()-lo.mean():+.4f}  t={t:.1f}  p={p:.4f}")

# 每日 Spearman(题材龙头强度 rank -> 跟风股次日收益), 排除小市值, 看 IC
def daily_ic(g):
    if len(g) < 10:
        return np.nan
    return stats.spearmanr(g["theme_lead"], g["next_ret"])[0]
ic = f.groupby("trade_date").apply(daily_ic).dropna()
icir = ic.mean() / ic.std() * np.sqrt(len(ic)) if ic.std() > 0 else np.nan
print(f"\n  每日 Spearman(theme_lead -> 跟风次日收益): IC={ic.mean():.4f}  ICIR={icir:.2f}  n_days={len(ic)}")

# 控制市值: 强题材效应是否只是小票?
f["lnmv"] = np.log(f["total_mv"])
r_pv = stats.spearmanr(f["theme_lead"], f["lnmv"])[0]
print(f"  theme_lead 与 log市值 相关: {r_pv:+.3f} (若强正相关=龙头题材=小票, 需控市值)")

# 分年 IC, 看是否稳定
print("\n=== 分年 IC(theme_lead -> 跟风次日收益) ===")
for y, g in f.groupby(f["trade_date"].str[:4]):
    if len(g) < 200:
        continue
    r = stats.spearmanr(g["theme_lead"], g["next_ret"])[0]
    print(f"  {y}: IC={r:+.4f}  n={len(g)}")
