#!/usr/bin/env python
"""研报评级变化(rating_change)事件因子 — 事件研究回测器(妙想 MCP 家族1 的增量信号)。

analyst revision drift 的正确定义: 不是「评级水平」(人人都买入), 而是「评级变化」事件。
调高(upgrade)=分析师上调 → 预期未来上涨; 调低(downgrade)=下调 → 预期下跌。
与 dt_inst_net(龙虎榜机构净买)同属稀疏机构事件家族。

方法(事件研究, 无 look-ahead):
  事件 report_date(盘后) → signal_date(首个 >= report_date 交易日) → 次日开盘买入, 持 T 日收盘卖。
  超额 = 个股 [open(signal+1) -> close(signal+T)] 收益 - 同期全市场等权收益。
  去重: 同股 20 交易日内只取首次事件。
  检验: 平均 CAR + t + 子区间(时间前后半) + 置换(随机股×日) + size 分位 + 调低对照。

用法: python scripts/backtest_rating_change.py [--horizon 5 10 20]
"""
from __future__ import annotations

import argparse
import sqlite3
import sys

import numpy as np
import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
MIN_GAP = 20        # 同股事件最小间隔(交易日), 去重重叠窗口
N_PERM = 500        # 置换次数
SINCE = "2022-07-21"


def load_returns(conn):
    """读全市场日线 -> df[code,date,pos,close,open,total_mv], 加 fwd_ret_T 与 bench_T。"""
    df = pd.read_sql_query(
        "SELECT code, date, open, close, total_mv FROM stock_daily_qfq "
        "WHERE date >= ? ORDER BY date", conn, params=(SINCE,))
    df = df.dropna(subset=["open", "close"])
    dates = sorted(df["date"].unique().tolist())
    pos = {d: i for i, d in enumerate(dates)}
    df["pos"] = df["date"].map(pos)
    return df, dates, pos


def add_forward(df, T):
    """pos 对齐的 forward: fwd_close_T=close@pos+T, fwd_open_1=open@pos+1(停牌 -> NaN)。"""
    fc = df[["code", "pos", "close"]].copy()
    fc["pos"] = fc["pos"] - T
    fc = fc.rename(columns={"close": "fwd_close_T"})
    fo = df[["code", "pos", "open"]].copy()
    fo["pos"] = fo["pos"] - 1
    fo = fo.rename(columns={"open": "fwd_open_1"})
    out = df.merge(fc, on=["code", "pos"], how="left")
    out = out.merge(fo, on=["code", "pos"], how="left")
    out["fwd_ret"] = out["fwd_close_T"] / out["fwd_open_1"] - 1.0
    return out


def load_events(conn, change):
    """rating_change=change 的事件 -> DataFrame[code, report_date, signal_date, signal_pos]。"""
    ev = pd.read_sql_query(
        "SELECT code, report_date FROM analyst_rating WHERE rating_change=?",
        conn, params=(change,))
    if len(ev) == 0:
        return ev
    return ev.drop_duplicates()


def align_signal(ev, dates, pos):
    """report_date -> signal_date(首个 > report_date 交易日=次日, PIT 铁律) -> signal_pos。"""
    darr = pd.to_datetime(np.array(dates))
    rep = pd.to_datetime(ev["report_date"]).values
    idx = np.searchsorted(darr, rep, side="right")  # 盘后→次日可用(PIT 铁律, 同 _available_date) # pit-lint: 已知例外已核(独立审计脚本, 不 import factor_backtester 重依赖)
    idx = np.minimum(idx, len(darr) - 1)
    ev = ev.copy()
    ev["signal_date"] = [dates[int(i)] for i in idx]
    ev["signal_pos"] = np.array([pos[d] for d in ev["signal_date"]])
    return ev


def dedup(ev, min_gap=MIN_GAP):
    """同股 min_gap 交易日内只取首次(按 signal_pos)。"""
    ev = ev.sort_values(["code", "signal_pos"]).reset_index(drop=True)
    keep = np.ones(len(ev), dtype=bool)
    last = {}
    for i, (c, p) in enumerate(zip(ev["code"], ev["signal_pos"])):
        if c in last and p - last[c] < min_gap:
            keep[i] = False
        else:
            last[c] = p
    return ev[keep].reset_index(drop=True)


def _t(x):
    x = np.asarray(x, dtype=float)
    if len(x) < 2 or x.std(ddof=1) == 0:
        return 0.0
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))


def _chunks(x, k=4):
    n = len(x)
    if n < k * 2:
        return [round(float(x.mean()), 5)]
    out = []
    for i in range(k):
        c = x[int(n * i / k):int(n * (i + 1) / k)]
        out.append(round(float(c.mean()), 5))
    return out


def run(conn, df, dates, pos, change, T, n_perm=N_PERM):
    dfT = add_forward(df, T)
    bench = dfT.groupby("pos")["fwd_ret"].mean().rename("bench")
    dfT = dfT.merge(bench, on="pos", how="left")

    ev = load_events(conn, change)
    if len(ev) == 0:
        print(f"[{change}] 无事件", flush=True)
        return
    ev = align_signal(ev, dates, pos)
    ev = dedup(ev)
    m = ev.merge(dfT[["code", "pos", "fwd_ret", "bench", "total_mv"]],
                 left_on=["code", "signal_pos"], right_on=["code", "pos"], how="left")
    m = m.dropna(subset=["fwd_ret", "bench"])
    m["excess"] = m["fwd_ret"] - m["bench"]

    n = len(m)
    if n < 20:
        print(f"[{change} h={T}] 有效事件 {n} <20, 跳过", flush=True)
        return
    car = m["excess"].mean()
    t = _t(m["excess"].values)
    raw_ret = m["fwd_ret"].mean()

    # size 分位: 事件股 total_mv 在全市场当日 total_mv 的百分位(1=最小)
    all_mv = df.dropna(subset=["total_mv"]).groupby("pos")["total_mv"]
    pct = []
    for _, row in m.iterrows():
        day_mv = df[(df["pos"] == row["signal_pos"])]["total_mv"].dropna().values
        if len(day_mv) and not np.isnan(row["total_mv"]):
            pct.append(float((day_mv < row["total_mv"]).mean()))
    size_pct = np.mean(pct) if pct else np.nan

    # 置换: 随机 (code,pos) 对, 从全市场池抽
    pool = dfT[["fwd_ret", "bench"]].dropna()
    pool_ex = (pool["fwd_ret"] - pool["bench"]).values
    obs = m["excess"].values
    rng = np.random.default_rng(42)
    cnt = 0
    for _ in range(n_perm):
        pseudo = rng.choice(pool_ex, size=n, replace=True)
        if abs(pseudo.mean()) >= abs(obs.mean()):
            cnt += 1
    p_perm = (cnt + 1) / (n_perm + 1)

    print(f"[{change} h={T}] 事件={n} 平均CAR={car:+.4f} t={t:+.2f} "
          f"平均原始收益={raw_ret:+.4f} size分位={size_pct:.2f} "
          f"置换p={p_perm:.3f} 子区间={_chunks(m['excess'].values)}", flush=True)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--horizon", type=int, nargs="+", default=[5, 10, 20])
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    conn = sqlite3.connect(DB)
    df, dates, pos = load_returns(conn)
    print(f"全市场 {df['code'].nunique()} 只, 交易日 {len(dates)} 个 ({dates[0]}~{dates[-1]})",
          flush=True)
    for T in args.horizon:
        print(f"--- T={T} ---", flush=True)
        run(conn, df, dates, pos, "调高", T)
        run(conn, df, dates, pos, "调低", T)
    conn.close()


if __name__ == "__main__":
    main()
