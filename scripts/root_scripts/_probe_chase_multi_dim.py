# -*- coding: utf-8 -*-
"""#297 追涨回避闸多维度 — 确定「板块内胜者」「资金流追高」两个维度的阈值。

背景(见 [[finagent-overfalsification-review]] 贯穿机制):
  A股追涨4维系统性负α(价格/资金流/板块内相对强弱/连板)。chase_filters 只覆盖价格(#24)+资金流流出(#27),
  缺「板块内胜者追高」(sector_rel_ret high NWt-8.4) 和「资金流追高」(main_net_flow high t≈-8~-12)。

本探针只读: 用最近交易日, 算两个维度的横截面分布, 确定「top 5%/10%」对应阈值, 供 chase_filters
落绝对阈值。不写任何账本。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")
import sqlite3
import numpy as np

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
conn = sqlite3.connect(DB)

# 最近交易日
latest = conn.execute("SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()[0]
print(f"最近交易日: {latest}")

# ── 1. 板块内相对强弱 sector_rel_ret_10d = 个股近10日累计收益 - 同行业近10日等权累计收益 ──
# 近 11 个交易日的 change_pct(算 10 段累计), 行业分类 stocks.industry_sw_l1
dates = [r[0] for r in conn.execute(
    "SELECT DISTINCT date FROM stock_daily WHERE date<=? AND close>0 "
    "ORDER BY date DESC LIMIT 11", (latest,)).fetchall()]
dates.sort()
print(f"\n近11个交易日: {dates[0]} ... {dates[-1]}")

rows = conn.execute(
    "SELECT code, date, change_pct FROM stock_daily "
    "WHERE date IN ({}) AND close>0 AND change_pct IS NOT NULL "
    "AND change_pct>-90 AND change_pct<90".format(",".join("?" for _ in dates)),
    dates).fetchall()

ind = {r[0]: r[1] for r in conn.execute(
    "SELECT code, industry_sw_l1 FROM stocks WHERE industry_sw_l1 IS NOT NULL "
    "AND industry_sw_l1 != '' AND industry_sw_l1 != '未知'").fetchall()}

# 累计收益: 每只股票近10段 change_pct 累加(对数)
import math
from collections import defaultdict
per_code = defaultdict(dict)
for code, d, chg in rows:
    per_code[code][d] = chg

rel_ret = {}   # code -> 板块内相对强弱(10日累计, 对数%)
ret10 = {}     # code -> 个股10日累计(对数%)
sector_ret = {}  # code -> 同板块10日等权累计
# 先算个股累计 + 分组板块等权
code_cum = {}
for code, dmap in per_code.items():
    ds = sorted(dmap.keys())
    if len(ds) < 2:
        continue
    # 用最后一段作为「近10日」(含 latest)
    cum = 0.0
    for i in range(1, len(ds)):
        cum += math.log(1.0 + dmap[ds[i]] / 100.0)
    code_cum[code] = cum

# 板块等权
ind_cum = defaultdict(list)
for code, cum in code_cum.items():
    if code in ind:
        ind_cum[ind[code]].append(cum)
ind_mean = {k: np.mean(v) for k, v in ind_cum.items()}

for code, cum in code_cum.items():
    if code in ind:
        ret10[code] = cum
        rel_ret[code] = cum - ind_mean[ind[code]]

rel = np.array(list(rel_ret.values()))
ret = np.array(list(ret10.values()))
print(f"\n=== 板块内相对强弱 sector_rel_ret(近10日对数累计, n={len(rel)}) ===")
for p in [50, 75, 90, 95, 97.5, 99]:
    v = np.percentile(rel, p)
    print(f"  p{p:<5} = {v*100:+.1f}%")

print(f"\n=== 个股10日累计收益 ret10(对照, n={len(ret)}) ===")
for p in [50, 75, 90, 95, 97.5, 99]:
    v = np.percentile(ret, p)
    print(f"  p{p:<5} = {v*100:+.1f}%")

# ── 2. 资金流追高 main_net 近5日均值分布 ──
mfrows = conn.execute(
    "SELECT symbol, date, main_net FROM money_flow_daily "
    "WHERE main_net IS NOT NULL AND date<=? "
    "AND symbol NOT LIKE '5%' AND symbol NOT LIKE '1%'".format(),
    (latest,)).fetchall() if False else None

# 更稳: 只查最近5日
mfdates = [r[0] for r in conn.execute(
    "SELECT DISTINCT date FROM money_flow_daily WHERE date<=? AND main_net IS NOT NULL "
    "ORDER BY date DESC LIMIT 5", (latest,)).fetchall()]
mfdates.sort()
print(f"\nmoney_flow 近5日: {mfdates[0]} ... {mfdates[-1]}")
mf = defaultdict(list)
for r in conn.execute(
    "SELECT symbol, date, main_net FROM money_flow_daily "
    "WHERE date IN ({}) AND main_net IS NOT NULL".format(",".join("?" for _ in mfdates)),
    mfdates).fetchall():
    mf[r[0]].append(r[2])
# 只保留股票(非ETF/基金)
mf_stock = {s: np.mean(v) for s, v in mf.items() if not s.startswith(("5", "1"))}
mf_arr = np.array(list(mf_stock.values()))
print(f"\n=== 主力净流入 main_net 近5日均值(n={len(mf_arr)}, 股票) ===")
for p in [50, 75, 90, 95, 97.5, 99]:
    v = np.percentile(mf_arr, p)
    print(f"  p{p:<5} = {v:+.1f}%")

conn.close()
print("\n完成(只读, 未写任何表)")
