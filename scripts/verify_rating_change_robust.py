#!/usr/bin/env python
"""rating_change「调高 h=5 做多」稳健性深化(妙想家族1真信号, 单点POC→可交付)。

四道稳健性(逐道剔除伪影, 看剩余 CAR/t 是否仍显著):
  R1 扣费: CAR - ROUNDTRIP_COST(0.003 双边) 后是否仍正。
  R2 调高/调低同日冲突: 同股同日既有调高又有调低(多券商分歧), 剔除。
  R3 龙虎榜机构净买重叠: 调高 signal_date 当日同股也在龙虎榜机构净买名单 → 剔除
     (排除「信号其实是龙虎榜 dt_inst_net 的马甲」)。
  R4 事件聚集日: 同日调高事件数 > 阈值 → 剔除(系统性事件日, 事件不独立)。

用法: python scripts/verify_rating_change_robust.py [--horizon 5] [--crowd 5]
"""
from __future__ import annotations

import argparse
import sqlite3
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, r"C:/Users/<USER>/finagent")
sys.path.insert(0, r"C:/Users/<USER>/finagent/scripts")
from backtest_rating_change import (
    load_returns, add_forward, align_signal, dedup, load_events, _t, DB,
)

ROUNDTRIP = 0.003


def report(tag, m):
    car = m["excess"].mean()
    t = _t(m["excess"].values)
    net = car - ROUNDTRIP
    print(f"  {tag:<28} n={len(m):>5}  CAR={car:+.4f}  t={t:+.2f}  "
          f"扣费后={net:+.4f}  {'✅仍正' if net > 0 else '❌转负'}",
          flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--horizon", type=int, default=5)
    ap.add_argument("--crowd", type=int, default=5)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    conn = sqlite3.connect(DB)
    df, dates, pos = load_returns(conn)
    T = args.horizon
    dfT = add_forward(df, T)
    bench = dfT.groupby("pos")["fwd_ret"].mean().rename("bench")
    dfT = dfT.merge(bench, on="pos", how="left")

    # 调高事件
    up = load_events(conn, "调高")
    up = align_signal(up, dates, pos)
    up = dedup(up)

    # 调低事件(查冲突)
    down = load_events(conn, "调低")
    down = align_signal(down, dates, pos)
    down = dedup(down)
    down_set = set(zip(down["code"], down["signal_date"]))

    # 龙虎榜机构净买(date, code)
    dt = pd.read_sql_query(
        "SELECT date, code FROM dragon_tiger_seat WHERE seat_type='机构'", conn)
    dt_set = set(zip(dt["date"], dt["code"]))

    m = up.merge(dfT[["code", "pos", "fwd_ret", "bench", "total_mv"]],
                 left_on=["code", "signal_pos"], right_on=["code", "pos"], how="left")
    m = m.dropna(subset=["fwd_ret", "bench"])
    m["excess"] = m["fwd_ret"] - m["bench"]

    m["conflict"] = [(c, d) in down_set for c, d in zip(m["code"], m["signal_date"])]
    m["dt_overlap"] = [(d, c) in dt_set for d, c in zip(m["signal_date"], m["code"])]
    day_cnt = m.groupby("signal_date")["signal_date"].transform("size")
    m["crowded"] = day_cnt > args.crowd

    print(f"调高 h={T} 稳健性深化(全量 {len(m)} 事件):", flush=True)
    report("R0 全量", m)
    report("R1 扣费(全量)", m)

    m1 = m[~m["conflict"]]
    print(f"\nR2 剔除调高调低同日冲突({int(m['conflict'].sum())} 事件):", flush=True)
    report("  R2 剔冲突后", m1)

    m2 = m[~m["dt_overlap"]]
    print(f"\nR3 剔除龙虎榜机构净买重叠({int(m['dt_overlap'].sum())} 事件):", flush=True)
    report("  R3 剔龙虎榜后", m2)

    m3 = m[~m["crowded"]]
    print(f"\nR4 剔除事件聚集日(同日>{args.crowd}个, {int(m['crowded'].sum())} 事件):", flush=True)
    report("  R4 剔聚集日后", m3)

    # 全部叠加剔除(最纯净集)
    mclean = m[~(m["conflict"] | m["dt_overlap"] | m["crowded"])]
    print(f"\n全叠加(最纯净集):", flush=True)
    report("  纯净集", mclean)

    # 事件日聚集分布(前10拥挤日)
    day_dist = m.groupby("signal_date").size().sort_values(ascending=False).head(10)
    print("\n最拥挤的10个事件日(同日调高数):", flush=True)
    for d, c in day_dist.items():
        print(f"  {d}: {c} 个", flush=True)

    conn.close()


if __name__ == "__main__":
    main()
