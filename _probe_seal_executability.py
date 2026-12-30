# -*- coding: utf-8 -*-
"""#295 排板成交率数据墙摸底 — 把「成交率假设」做实或诚实标上界。

排板成交机制: 你在涨停价挂买单排队。能否成交取决于:
  - 封板后**炸板(打开)次数**: 炸板=0(封死)你排不到; 炸板>0(打开过)每次打开都是成交机会。
  - 封板时间(seal_min): 越早封板封单越强、排队越长、越难排。
  - 封板资金(seal_money): 越厚越难排。

可用数据(两源分工):
  - 东财 limitup_pool_daily: 有 break_count(炸板次数) + last_limit_time(最后封板), 但只 ~1 月(916行/15日)。
  - THS limitup_pool_ths: 有 seal_money/max_seal_money(封板资金), 6 年(87729行), 但无炸板次数。

回答:
  Q1(核心): 炸板=0(封死, 排不到)的股票, 次日 gap 是不是比炸板>0(排得到)更强? 强多少?
  Q2: THS 封板资金(seal_money)能否代理「排板难度」? 厚封单的秒板是否「最难排但最肥」?
  Q3: 综合 → 打板收益的真实区间(上界=100%排到秒板 vs 只排到炸板>0/尾板)。

只读, 不写任何账本。
"""
import sqlite3, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.0010


def to_min(t):
    try:
        hh, mm = str(t).split(":")[:2]
        return int(hh) * 60 + int(mm)
    except Exception:
        return None


def main():
    conn = sqlite3.connect(DB)
    qfq = pd.read_sql_query(
        "SELECT code, date, open, close FROM stock_daily_qfq WHERE date >= '2020-07-01'", conn)

    # ── Q1: 东财 15 日 break_count vs gap ──
    print("=" * 70)
    print("Q1: 炸板次数(break_count) vs 次日开盘 gap  — 东财 15 日 (2026-08-24~09-11)")
    print("=" * 70)
    em = pd.read_sql_query(
        "SELECT trade_date, code, first_limit_time, break_count, board_height, is_st "
        "FROM limitup_pool_daily WHERE is_st=0", conn) if "is_st" in \
        [c[1] for c in conn.execute("PRAGMA table_info(limitup_pool_daily)").fetchall()] else \
        pd.read_sql_query(
            "SELECT trade_date, code, first_limit_time, break_count, board_height "
            "FROM limitup_pool_daily", conn)

    qfq_s = qfq.sort_values(["code", "date"])
    qfq_s["next_open"] = qfq_s.groupby("code")["open"].shift(-1)
    em["seal_min"] = em["first_limit_time"].map(to_min)
    m = em.merge(qfq_s[["code", "date", "close", "next_open"]],
                 left_on=["code", "trade_date"], right_on=["code", "date"], how="inner")
    m = m.dropna(subset=["next_open"])
    m["gap"] = m["next_open"] / m["close"] - 1.0
    m["gap_net"] = m["gap"] - COST

    print(f"  东财 15 日样本 n={len(m)}")
    print(f"\n  分炸板次数(全涨停):")
    for bc, name in [(0, "炸板=0(封死)"), (1, "炸板=1"), (2, "炸板=2"), (3, "炸板=3+")]:
        sub = m[m["break_count"] == bc] if bc < 3 else m[m["break_count"] >= 3]
        if len(sub) < 10:
            continue
        print(f"    {name:14s} n={len(sub):>4d}  gap净={sub['gap_net'].mean():+.2%}  "
              f"中位={sub['gap_net'].median():+.2%}  低开率={(sub['gap_net']<0).mean():.1%}")

    # 关键: 秒板子集内, 炸板=0 vs >0
    sec = m[m["seal_min"] >= 570]
    print(f"\n  秒板子集(seal_min>=570, 非一字板, n={len(sec)}):")
    for bc, name in [(0, "炸板=0(封死)"), (1, "炸板>=1(打开过)")]:
        sub = sec[sec["break_count"] == bc] if bc == 0 else sec[sec["break_count"] >= 1]
        if len(sub) < 10:
            continue
        print(f"    {name:14s} n={len(sub):>4d}  gap净={sub['gap_net'].mean():+.2%}  "
              f"低开率={(sub['gap_net']<0).mean():.1%}")

    # ── Q2: THS 6 年 seal_money 分桶 vs gap ──
    print("\n" + "=" * 70)
    print("Q2: THS 封板资金(seal_money)分桶 vs 次日 gap — 6 年")
    print("=" * 70)
    ths = pd.read_sql_query(
        "SELECT trade_date, code, limit_up_time, seal_money, max_seal_money, "
        "continue_day_cnt, is_st, is_new FROM limitup_pool_ths", conn)
    conn.close()

    ths["seal_min"] = ths["limit_up_time"].map(to_min)
    t = ths.merge(qfq_s[["code", "date", "close", "next_open"]],
                  left_on=["code", "trade_date"], right_on=["code", "date"], how="inner")
    t = t[(t["is_st"].fillna(0).astype(int) == 0) & (t["is_new"].fillna(0).astype(int) == 0)]
    t = t.dropna(subset=["next_open", "seal_money"])
    t["gap"] = t["next_open"] / t["close"] - 1.0
    t["gap_net"] = t["gap"] - COST
    t["board"] = t["continue_day_cnt"].fillna(1).clip(upper=6)

    print(f"  THS 6 年样本 n={len(t)}")
    # seal_money 分位(封单厚度): 薄/中/厚
    t["seal_q"] = pd.qcut(t["seal_money"], 3, labels=["薄封单", "中封单", "厚封单"])
    print(f"\n  封板资金三分位(全涨停):")
    for q in ["薄封单", "中封单", "厚封单"]:
        sub = t[t["seal_q"] == q]
        print(f"    {q:8s} n={len(sub):>6d}  seal_money中位={sub['seal_money'].median()/1e8:>6.2f}亿  "
              f"gap净={sub['gap_net'].mean():+.2%}  秒板占比={(sub['seal_min']<600).mean():.1%}")

    # 关键: 秒板子集内, 封单厚度 vs gap(厚封单=最难排, 是否最肥?)
    sec_t = t[t["seal_min"] < 600]
    print(f"\n  秒板子集(<10:00, n={len(sec_t)}) 内封单厚度 vs gap:")
    sec_t = sec_t.copy()
    sec_t["seal_q2"] = pd.qcut(sec_t["seal_money"], 3, labels=["薄", "中", "厚"])
    for q in ["薄", "中", "厚"]:
        sub = sec_t[sec_t["seal_q2"] == q]
        print(f"    秒板+{q}封单 n={len(sub):>5d}  gap净={sub['gap_net'].mean():+.2%}  "
              f"封单中位={sub['seal_money'].median()/1e8:.2f}亿")

    # ── Q3: 上界 vs 可交易区间 ──
    print("\n" + "=" * 70)
    print("Q3: 打板收益的真实区间(上界 vs 只排到弱票)")
    print("=" * 70)
    bu = t[t["seal_min"] >= 570]
    all_net = bu["gap_net"].mean()
    sec_net = t[t["seal_min"] < 600]["gap_net"].mean()
    tail_net = t[t["seal_min"] >= 780]["gap_net"].mean()
    mid_net = t[(t["seal_min"] >= 600) & (t["seal_min"] < 780)]["gap_net"].mean()
    print(f"  全涨停(含一字板) gap净: {all_net:+.2%}")
    print(f"  秒板(<10:00) gap净: {sec_net:+.2%}  ← 上界(100%排到秒板)")
    print(f"  早午板(10:00-13:00) gap净: {mid_net:+.2%}")
    print(f"  尾板(>13:00) gap净: {tail_net:+.2%}  ← 下界(只能排到尾板)")

    # 东财 15 日: 炸板=0 秒板占比(排不到的比例)
    if len(sec) > 0:
        sealed_tight = (sec["break_count"] == 0).mean()
        print(f"\n  东财15日: 秒板中「炸板=0(封死, 排不到)」占比 {sealed_tight:.1%}")
        print(f"    → 若秒板里 {sealed_tight:.0%} 排不到, 实际能排到的秒板期望 ≈ "
              f"炸板>0秒板的gap净 {sec[sec['break_count']>=1]['gap_net'].mean() if len(sec[sec['break_count']>=1])>=10 else float('nan'):+.2%}")


if __name__ == "__main__":
    main()
