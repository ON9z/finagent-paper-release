# -*- coding: utf-8 -*-
"""#292 打板策略完整回测: 组合层期望/夏普/回撤 + 可成交率折损。

核心口径: T日收盘后选「3板+ 且非一字板(seal_min>=570)」, 假设 T日涨停价(=close)已打板买入,
T+1 开盘卖(gap = next_open/close - 1 - 成本0.10%)。组合日收益 = 当日全部选中股 gap 等权均值。

回答:
  Q1: seal_min 分桶 vs 次日开盘 gap → 「封板越早越难买但越强」是否成立? 真实可成交段(晚封板)收益多少?
  Q2: 组合策略(每天等权打板全部3板+)的 净值/夏普/最大回撤/分年?
  Q3: 成交率敏感性: 若只能买到午盘/尾盘封板(弱封板), 期望还剩多少?
只读。
"""
import sqlite3, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.0010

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

    m = pool.merge(qfq[["code", "date", "close", "next_open"]],
                   left_on=["code", "trade_date"], right_on=["code", "date"], how="inner")
    m = m[(m["is_st"].fillna(0).astype(int) == 0) & (m["is_new"].fillna(0).astype(int) == 0)]
    m = m.dropna(subset=["next_open"])
    m["board"] = m["continue_day_cnt"].fillna(1).clip(upper=6)
    m["gap"] = m["next_open"] / m["close"] - 1.0
    m["gap_net"] = m["gap"] - COST

    # 只取 3板+
    hi = m[m["board"] >= 3].copy()
    hi["buyable"] = hi["seal_min"] >= 570

    # Q1: seal_min 分桶 vs gap
    print("=== Q1: 3板+ seal_min 分桶 vs 次日开盘 gap(净) ===")
    bins = [(570, 600, "09:30-10:00 秒板"), (600, 660, "10:00-11:00 早板"),
            (660, 780, "11:00-13:00 午板"), (780, 900, "13:00-15:00 尾板")]
    for lo, hi_, name in bins:
        sub = hi[(hi["seal_min"] >= lo) & (hi["seal_min"] < hi_)]
        if len(sub) == 0:
            continue
        print(f"  {name}: n={len(sub):>5d}  gap净={sub['gap_net'].mean():+.2%}  "
              f"低开率={(sub['gap_net']<0).mean():.1%}  (越早封板越难买到)")

    # Q2: 组合策略(上界100%成交, 每天等权全部3板+可买)
    bu = hi[hi["buyable"]].copy()
    daily = bu.groupby("trade_date")["gap_net"].agg(["mean", "count", "std"])
    daily["date"] = pd.to_datetime(daily.index)
    daily = daily.sort_values("date")
    print(f"\n=== Q2: 组合策略(3板+ 可买, 上界100%成交) ===")
    print(f"  交易日 n={len(daily)}, 日均打板股票数={daily['count'].mean():.1f}")
    ret = daily["mean"]
    cum = (1 + ret).prod()
    ann = ret.mean() * 252
    vol = ret.std() * np.sqrt(252)
    sharpe = ann / vol if vol > 0 else 0
    drawdown = (1 + ret).cumprod() / (1 + ret).cumprod().cummax() - 1
    print(f"  日均收益={ret.mean():+.3%}  年化≈{ann:+.1%}  年化波动={vol:.1%}  夏普={sharpe:.2f}")
    print(f"  最大回撤={drawdown.min():.1%}  正收益日占比={(ret>0).mean():.1%}")

    # 分年
    print("  分年(日均收益 / 年化近似):")
    for y, g in daily.groupby(daily["date"].dt.year):
        r = g["mean"]
        print(f"    {y}: 日均={r.mean():+.3%}  年化≈{r.mean()*252:+.1%}  日数={len(g)}  均打板数={g['count'].mean():.1f}")

    # Q3: 成交率敏感性(只能买到晚封板 = 弱封板)
    print(f"\n=== Q3: 成交率敏感性(只能买到某段封板的期望) ===")
    for lo, hi_, name in bins:
        sub = bu[(bu["seal_min"] >= lo) & (bu["seal_min"] < hi_)]
        if len(sub) == 0:
            continue
        # 若只能买到这一段的股票, 组合期望 = 该段 gap 均值
        dd = sub.groupby("trade_date")["gap_net"].mean()
        print(f"  只买 {name}: 日均={dd.mean():+.3%}  年化≈{dd.mean()*252:+.1%}  正日占比={(dd>0).mean():.1%}")

    # 尾部: 单只深跌 vs 组合分散
    print(f"\n=== 分散效应: 单只 3板+ 深跌概率 vs 组合(8只) ===")
    print(f"  单只低开率={ (bu['gap_net']<0).mean():.1%}, 单只深跌<-5%={(bu['gap_net']<-0.05).mean():.1%}")
    print(f"  组合日收益为负占比={(ret<0).mean():.1%}  (每天~{daily['count'].mean():.0f}只分散)")

if __name__ == "__main__":
    main()
