"""#212 spike (throwaway): 早期数据(2016-17 高 alpha)真实性证伪.

一次性审计脚本, 不接任何管线。回答六个问题:
  Q1 覆盖: 龙虎榜机构席位逐年覆盖多少股票? 2016-17 是否异常稀疏?
  Q2 幸存者: 2016-17 有机构席位的股票里, 多少已退市? 退市票在 dragon_tiger_seat 里是否缺失?
             (核心假设: 09-02 龙虎榜回补走东财, 可能只返回「现存股票」的历史龙虎榜 → 退市赢家缺失 → 幸存者偏误)
  Q3 规模: stock_daily_qfq 逐年股票数(宇宙规模 2016 是否偏小)
  Q4 超额: dt_inst_net 逐年 excess_net(复用 npz 缓存, 无重载)
  Q5 集中度: 2016-17 龙虎榜机构席位 inst_net 的 top 名单 + 集中度
  Q6 指数: 沪深300/中证500 逐年收益(2016-17 是否本身就是强 beta 年)

结论落 docs/early-data-authenticity-audit.md, 区分「数据伪影」vs「真实 regime」。
"""
from __future__ import annotations
import json
import os
import sqlite3
import sys

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, "C:/Users/<USER>/finagent")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
YEARS = [str(y) for y in range(2016, 2026)]


def q(sql, db=DB):
    c = sqlite3.connect(db)
    c.execute("PRAGMA busy_timeout=5000")
    try:
        return pd.read_sql_query(sql, c)
    finally:
        c.close()


def section(t: str):
    print("\n" + "=" * 70)
    print(t)
    print("=" * 70)


# ── Q1 龙虎榜机构席位覆盖 + Q3 宇宙规模 ─────────────────────────────────────
section("Q1/Q3  逐年覆盖: 龙虎榜机构席位 distinct code vs 宇宙 distinct code")
cov = q("SELECT substr(date,1,4) yr, COUNT(DISTINCT code) n "
        "FROM dragon_tiger_seat WHERE seat_type='机构' GROUP BY yr")
uni = q("SELECT substr(date,1,4) yr, COUNT(DISTINCT code) n "
        "FROM stock_daily_qfq WHERE close>0 GROUP BY yr")
cov = cov.set_index("yr")["n"].to_dict()
uni = uni.set_index("yr")["n"].to_dict()
print(f"{'年':<6}{'机构席位覆盖':>12}{'宇宙规模':>10}{'覆盖率%':>10}")
for y in YEARS:
    c = cov.get(y, 0)
    u = uni.get(y, 0)
    print(f"{y:<6}{c:>12}{u:>10}{100.0*c/u if u else 0:>10.1f}")

# ── Q2 幸存者: 2016-17 机构席位股 vs 退市 ───────────────────────────────────
section("Q2  幸存者: 2016-17 有机构席位的股票 → 退市状态")
dt_codes = q("SELECT DISTINCT code FROM dragon_tiger_seat "
             "WHERE seat_type='机构' AND substr(date,1,4) IN ('2016','2017')")["code"].tolist()
delist = q("SELECT code, delist_date FROM stocks "
           "WHERE delist_date IS NOT NULL AND delist_date!=''")
delist_map = dict(zip(delist["code"], delist["delist_date"].str[:10]))
delisted_dt = [c for c in dt_codes if c in delist_map]
# 宇宙里 2016-17 也在交易的退市股(它们该在 2016-17 有价格, 但龙虎榜回补是否覆盖?)
uni_1617 = q("SELECT DISTINCT code FROM stock_daily_qfq "
             "WHERE close>0 AND substr(date,1,4) IN ('2016','2017')")["code"].tolist()
delisted_in_uni_1617 = [c for c in uni_1617 if c in delist_map]
print(f"2016-17 龙虎榜机构席位股数: {len(dt_codes)}")
print(f"  其中已退市: {len(delisted_dt)} ({100.0*len(delisted_dt)/len(dt_codes):.1f}%)")
print(f"2016-17 宇宙(stock_daily_qfq)股数: {len(uni_1617)}")
print(f"  其中已退市: {len(delisted_in_uni_1617)} ({100.0*len(delisted_in_uni_1617)/len(uni_1617):.1f}%)")
print(f"  → 关键比: 龙虎榜退市占比 {len(delisted_dt)/max(1,len(dt_codes)):.3f} vs "
      f"宇宙退市占比 {len(delisted_in_uni_1617)/max(1,len(uni_1617)):.3f}")
print("  (若龙虎榜退市占比 << 宇宙退市占比, 说明回补缺失退市股 = 幸存者偏误)")

# 退市年份分布(全库)
section("退市年份分布(全库 stocks.delist_date)")
dy = q("SELECT substr(delist_date,1,4) yr, COUNT(*) n FROM stocks "
       "WHERE delist_date IS NOT NULL AND delist_date!='' GROUP BY yr ORDER BY yr")
print(dy.to_string(index=False))

# ── Q4 dt_inst_net 逐年超额(复用 npz 缓存) ──────────────────────────────────
section("Q4  dt_inst_net 逐年 excess_net(复用 npz 缓存, 无重载)")
try:
    import src.agent.param_tuner as pt
    net, dates, market, static = pt._backtest_factor("dt_inst_net", "high", 20)
    net = np.asarray(net, dtype=float)
    yr = pd.Series(pd.to_datetime(dates).year, index=range(len(net)))
    print(f"总观察数={len(net)} (前向 h=20 超额, 重叠窗口), 缓存 static 摘要:")
    for k in ("excess_ann", "sharpe", "t", "nw_t", "coverage", "n_obs"):
        if k in static:
            print(f"  {k}={static[k]}")
    print(f"\n{'年':<6}{'n':>6}{'均值超额%':>12}{'年化夏普':>10}{'正占比%':>10}")
    for y in YEARS:
        m = yr.values == int(y)
        if m.sum() == 0:
            continue
        seg = net[m]
        seg = seg[~np.isnan(seg)]
        if len(seg) < 20:
            continue
        mean = seg.mean() * 100
        sharpe = (seg.mean() / seg.std(ddof=1)) * np.sqrt(252 / 20) if seg.std(ddof=1) > 1e-12 else 0
        pos = (seg > 0).mean() * 100
        print(f"{y:<6}{len(seg):>6}{mean:>12.3f}{sharpe:>10.2f}{pos:>10.1f}")
except Exception as e:
    print(f"Q4 失败: {e}")

# ── Q5 集中度: 2016-17 龙虎榜机构席位 inst_net 的 top 名单 ──────────────────
section("Q5  集中度: 2016-17 龙虎榜机构席位 inst_net 分布")
inst = q("SELECT code, SUM(net) inst_net, COUNT(*) n_days FROM dragon_tiger_seat "
         "WHERE seat_type='机构' AND substr(date,1,4) IN ('2016','2017') GROUP BY code")
inst = inst.sort_values("inst_net", ascending=False)
total_net = inst["inst_net"].sum()
print(f"2016-17 机构席位净买入合计: {total_net/1e8:.1f} 亿元, 涉及 {len(inst)} 只股票")
print(f"top5 占比: {inst['inst_net'].head(5).sum()/total_net*100:.1f}%")
print(f"top20 占比: {inst['inst_net'].head(20).sum()/total_net*100:.1f}%")
print("top10 名单(净买入, 亿元):")
for _, r in inst.head(10).iterrows():
    nm = q(f"SELECT name FROM stocks WHERE code='{r['code']}'")["name"].iloc[0] if len(
        q(f"SELECT name FROM stocks WHERE code='{r['code']}'")) else "?"
    print(f"  {r['code']} {nm:<12} {r['inst_net']/1e8:>8.1f} 亿元 ({r['n_days']} 交易日有席位)")

# ── Q6 指数对照 ─────────────────────────────────────────────────────────────
section("Q6  指数逐年收益(沪深300 / 中证500)")
for code, name in [("000300", "沪深300"), ("000905", "中证500")]:
    idx = q(f"SELECT date, close FROM index_daily WHERE code='{code}' AND close>0 ORDER BY date")
    idx["date"] = pd.to_datetime(idx["date"])
    idx = idx.set_index("date")
    ann = idx["close"].resample("YE").last()
    ann = ann.pct_change() * 100
    print(f"{name}: " + "  ".join(f"{y}:{ann.loc[ann.index.year==int(y)].iloc[0]:+.1f}%"
                                   for y in YEARS if (ann.index.year == int(y)).any()))

print("\n" + "=" * 70)
print("审计完成。结论需人工对照: 若 2016-17 超额高 且 覆盖率低 且 退市占比显著低于宇宙 → 数据伪影(幸存者偏误);")
print("若 2016-17 超额高 且 覆盖/退市占比与宇宙一致 且 集中度不高 → 真实 regime。")
