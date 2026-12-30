# -*- coding: utf-8 -*-
"""#292 打板策略评估: 连板高度正向 alpha 的真实变现口径。

复审已证「T日涨停买入(打板)→T+1收盘」ret_t1 连板越高越强(t=16.78)。但打板策略的真实退出通常是
「T+1开盘卖赚高开」, 不是「持有到收盘」。本探针测打板策略的完整经济模型:

  入场: T日涨停、非一字板(seal_min>=570) → 涨停价买入(≈T日收盘 close)
  退出A(次日开盘卖): 收益 = next_open/close - 1  (开盘跳空, 打板核心)
  退出B(次日收盘卖): 收益 = next_close/close - 1  (ret_t1, 复审已测)
  成本: 往返 0.10%(佣金双边+印花税单边+过户), 从收益扣

回答:
  Q1: 分连板高度, 退出A(开盘卖)的收益/中位/低开率(打板失败率)是多少?
  Q2: 打板收益分年是否稳定? (非 regime 依赖)
  Q3: 可成交性: seal_min 分布(一字板 vs 非一字板 vs 尾盘秒板)
  Q4: 断板尾部风险: 低开(<0)与深跌(<-5%)占比
只读, 不写任何账本。
"""
import sqlite3, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

COST = 0.0010  # 往返成本 0.10%

def main():
    conn = sqlite3.connect(DB)
    pool = pd.read_sql_query(
        "SELECT trade_date, code, limit_up_time, continue_day_cnt, is_st, is_new FROM limitup_pool_ths", conn)
    qfq = pd.read_sql_query(
        "SELECT code, date, open, close FROM stock_daily_qfq "
        "WHERE date >= '2020-07-01' AND code IN (SELECT DISTINCT code FROM limitup_pool_ths)", conn)
    conn.close()

    def to_min(t):
        try:
            hh, mm = str(t).split(":"); return int(hh)*60+int(mm)
        except Exception:
            return None
    pool["seal_min"] = pool["limit_up_time"].map(to_min)

    qfq = qfq.sort_values(["code", "date"])
    qfq["next_open"] = qfq.groupby("code")["open"].shift(-1)
    qfq["next_close"] = qfq.groupby("code")["close"].shift(-1)

    m = pool.merge(qfq[["code", "date", "close", "next_open", "next_close"]],
                   left_on=["code", "trade_date"], right_on=["code", "date"], how="inner")
    m = m[(m["is_st"].fillna(0).astype(int) == 0) & (m["is_new"].fillna(0).astype(int) == 0)]
    m = m.dropna(subset=["next_open", "next_close"])
    m["board"] = m["continue_day_cnt"].fillna(1).clip(upper=6)

    # 退出A: 次日开盘卖(打板核心), 扣成本
    m["gap"] = m["next_open"] / m["close"] - 1.0        # 开盘跳空(毛)
    m["gap_net"] = m["gap"] - COST                      # 扣往返成本
    # 退出B: 次日收盘卖
    m["ret_t1"] = m["next_close"] / m["close"] - 1.0
    m["ret_t1_net"] = m["ret_t1"] - COST

    # 可成交性: 一字板(seal_min<570)买不到, 非一字板(>=570)可排板
    m["buyable"] = m["seal_min"] >= 570

    print("=== Q3: seal_min 分布(可成交性) ===")
    print(f"  一字板(seal_min<570, 买不到): {(m['seal_min']<570).mean():.1%}")
    print(f"  非一字板(seal_min>=570, 可排板): {(m['seal_min']>=570).mean():.1%}")
    print(f"  早盘封板(570~630): {((m['seal_min']>=570)&(m['seal_min']<=630)).mean():.1%}")
    print(f"  午盘/尾盘封板(>630): {(m['seal_min']>630).mean():.1%}")

    print("\n=== Q1/Q4: 分连板高度 打板收益(退出A 开盘卖, 扣成本0.10%) ===")
    print(f"  {'板数':>5s} {'n':>6s} {'开盘卖净':>9s} {'中位':>7s} {'低开率':>7s} {'深跌<-5%':>8s} {'可买占比':>7s}")
    for b in [1, 2, 3, 4, 5, 6]:
        sub = m[m["board"] == b]
        if len(sub) == 0:
            continue
        gap_net = sub["gap_net"]
        print(f"  {b:>4d}板 {len(sub):>6d} {gap_net.mean():>+8.2%} {gap_net.median():>+6.2%} "
              f"{(gap_net<0).mean():>6.1%} {(gap_net<-0.05).mean():>7.1%} {sub['buyable'].mean():>6.1%}")

    print("\n=== Q1': 对比退出A(开盘卖) vs 退出B(收盘卖) 净收益 ===")
    for b in [1, 2, 3, 4, 5, 6]:
        sub = m[m["board"] == b]
        if len(sub) == 0:
            continue
        print(f"  {b}板: 开盘卖净={sub['gap_net'].mean():+.2%}  收盘卖净={sub['ret_t1_net'].mean():+.2%}")

    print("\n=== Q2: 打板收益(退出A 开盘卖净) 分年稳定性 ===")
    m["year"] = m["trade_date"].str[:4]
    for y, g in m.groupby("year"):
        if len(g) < 200:
            continue
        print(f"  {y}: 开盘卖净={g['gap_net'].mean():+.2%}  低开率={(g['gap_net']<0).mean():.1%}  n={len(g)}")

    # 高连板(3板+) 作为打板标的的分年
    print("\n=== Q2': 3板+ 打板(开盘卖净) 分年 ===")
    hi = m[m["board"] >= 3]
    for y, g in hi.groupby("year"):
        if len(g) < 30:
            continue
        print(f"  {y}: 开盘卖净={g['gap_net'].mean():+.2%}  低开率={(g['gap_net']<0).mean():.1%}  n={len(g)}")

if __name__ == "__main__":
    main()
