# -*- coding: utf-8 -*-
"""amihud 复审收尾: 微盘β尾部风险量化 —— 2024-02 微盘崩盘情景(close-to-close 版)。

复审结论把 amihud 判「窄而真/条件化候选」, 唯一真风险=「微盘β/2024-02崩盘」。
上一版用 h=40 前向收益把「崩盘」和「崩盘后反弹」混在一起(bench +157% 是反弹混入), 且 prod 连乘
放大了微盘极端前向收益。本版绕开 backtester, 直接用 close-to-close 次日收益(change_pct shift(-1))
精确测「崩盘期间 amihud 多仓每天亏多少」, 无反弹混入、无前视。

回答三个问题:
  Q1: amihud 多仓(高 amihud 股)在 2024-01~02 崩盘窗口累计亏多少? vs 全市场 / vs 小盘β?
  Q2: 崩盘亏损是「一次性尾部」还是「常年伴随」?(分年)
  Q3: 崩盘窗口 amihud 多仓的「次日收益」逐周怎么走的?
只读, 不写任何账本。
"""
import sqlite3, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import numpy as np
from src.agent.factor_backtester import FactorBacktester
import importlib.util

sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

def main():
    bt = FactorBacktester(DB)
    df = bt._data()["df"].copy()

    # 单位检查(数据标度硬闸)
    print("=== 单位检查 ===", flush=True)
    print(f"  change_pct: med={df['change_pct'].median():.4f}  abs_med={df['change_pct'].abs().median():.4f}", flush=True)
    print(f"  amount:     med={df['amount'].median():.0f}  (元? 万元?)", flush=True)
    print(f"  total_mv:   med={df['total_mv'].median():.0f}", flush=True)

    # change_pct 归一化成「分数」(0.01=1%): 若中位 |change_pct|>1 则是百分数, /100
    scale = 100.0 if df["change_pct"].abs().median() > 1 else 1.0
    chg = df["change_pct"] / scale

    # 次日收盘收益(close[t+1]/close[t]-1): 持仓 mark-to-market
    df = df.sort_values(["code", "date"])
    df["next_chg"] = df.groupby("code")["change_pct"].shift(-1) / scale

    # amihud 因子(20日 mean |change_pct|/amount), rank 后单位无关
    amt = df["amount"].where(df["amount"] > 0)
    df["amihud"] = (chg.abs() / amt).groupby(df["code"]).transform(
        lambda s: s.rolling(20, min_periods=10).mean())

    # 市值(log)用于小盘β基准
    df["logmv"] = np.log(df["total_mv"].where(df["total_mv"] > 0))

    # 每日: amihud 多仓 = amihud rank top 10%; 小盘β = 市值 bottom 20%
    rows = []
    for d, g in df.groupby("date", sort=False):
        g = g[g["amihud"].notna() & g["next_chg"].notna()]
        if len(g) < 30:
            continue
        top = g.nlargest(int(len(g) * 0.10), "amihud")
        small = g.nsmallest(int(len(g) * 0.20), "logmv")
        rows.append({
            "date": d,
            "amihud_ret": top["next_chg"].mean(),
            "bench_ret": g["next_chg"].mean(),
            "small_ret": small["next_chg"].mean(),
            "amihud_logmv_med": top["logmv"].median(),
        })
    r = pd.DataFrame(rows)
    r["date"] = pd.to_datetime(r["date"])
    r = r.sort_values("date").reset_index(drop=True)

    print(f"\n[probe] 逐日序列 n_days={len(r)}  "
          f"amihud多仓 log市值中位={r['amihud_logmv_med'].median():.1f} (万元)", flush=True)

    def seg(wl, wu, name):
        sub = r[(r["date"] >= wl) & (r["date"] <= wu)]
        if len(sub) == 0:
            return
        a = (1 + sub["amihud_ret"]).prod() - 1
        b = (1 + sub["bench_ret"]).prod() - 1
        s = (1 + sub["small_ret"]).prod() - 1
        print(f"\n=== {name}  (n_days={len(sub)}) ===", flush=True)
        print(f"  amihud多仓 累计: {a:+.2%}", flush=True)
        print(f"  全市场     累计: {b:+.2%}", flush=True)
        print(f"  小盘β(bottom20%)累计: {s:+.2%}", flush=True)
        print(f"  amihud vs 全市场 差: {a-b:+.2%}  (负=比市场崩得更狠)", flush=True)

    seg("2024-01-02", "2024-02-08", "2024-01-02~02-08 微盘踩踏")
    seg("2024-02-19", "2024-03-08", "2024-02-19~03-08 崩盘后反弹")
    seg("2018-01-01", "2023-12-31", "2018~2023 非崩盘常态")

    print("\n=== amihud 多仓 分年 (累计=prod(1+daily)-1) ===", flush=True)
    r["year"] = r["date"].dt.year
    for y, g in r.groupby("year"):
        a = (1 + g["amihud_ret"]).prod() - 1
        b = (1 + g["bench_ret"]).prod() - 1
        print(f"  {y}: amihud={a:+.2%}  全市场={b:+.2%}  差={a-b:+.2%}  n={len(g)}", flush=True)

    print("\n=== 2024-01~02 逐周 (amihud vs 全市场 vs 小盘) ===", flush=True)
    cr = r[(r["date"] >= "2024-01-01") & (r["date"] <= "2024-03-01")].copy()
    cr["wk"] = cr["date"].dt.to_period("W")
    for wk, g in cr.groupby("wk"):
        a = (1 + g["amihud_ret"]).prod() - 1
        b = (1 + g["bench_ret"]).prod() - 1
        s = (1 + g["small_ret"]).prod() - 1
        print(f"  {wk}: amihud={a:+.2%}  全市场={b:+.2%}  小盘={s:+.2%}", flush=True)

if __name__ == "__main__":
    main()
