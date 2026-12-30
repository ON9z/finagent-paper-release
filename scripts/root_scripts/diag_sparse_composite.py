"""诊断: 稀疏事件三信号 (dt_inst_net / insider_net / analyst_upside) 组合可行性。

回答三个问题(决定「事件触发式组合」还是「连续加权因子」, 还是根本不可组合):
  1. 覆盖率: 各自日均非空多少只? UNION(任一) / INTERSECTION(全非空) 各多少?
  2. 相关性: 三信号横截面 rank 相关(逐对 pooled Spearman), 是否真的低相关?
  3. 时间/股票重叠: 三信号是否落在同一批股票上?

复用 factor_backtester._load_qfq + factor_library 三因子, 与回测同口径。
"""
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import sqlite3

import numpy as np
import pandas as pd

from src.agent.factor_backtester import _load_qfq
from src.agent.factor_library import _dt_inst_net, _insider_net, _analyst_upside

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main():
    conn = sqlite3.connect(DB, timeout=120)
    conn.execute("PRAGMA busy_timeout=120000")

    t0 = time.time()
    df = _load_qfq(conn)
    print(f"载入 {len(df)} 行, {time.time()-t0:.0f}s", flush=True)

    # 三信号(默认参数: dt_inst_net days=10, insider_net days=20, analyst_upside 无参)
    df["dt_inst"] = _dt_inst_net(df, 10)
    df["insider"] = _insider_net(df, 20)
    df["upside"] = _analyst_upside(df)

    sigs = {"dt_inst_net": "dt_inst", "insider_net": "insider", "analyst_upside": "upside"}

    # ── 1. 覆盖率 ──
    univ = df.groupby("date")["code"].count()
    print("\n== 1. 覆盖率(日均非空 / 占宇宙%) ==", flush=True)
    for name, col in sigs.items():
        nz = df[col].notna()
        cov = nz.groupby(df["date"]).sum()
        pct = (cov / univ * 100.0).mean()
        # 分窗口: 全期 + 近1年
        cov_recent = cov[cov.index >= "2025-09-01"]
        univ_recent = univ[univ.index >= "2025-09-01"]
        pct_recent = (cov_recent / univ_recent * 100.0).mean()
        print(f"  {name:16s} 全期 {cov.mean():6.0f} 只 ({pct:5.1f}%)   近1年 {cov_recent.mean():6.0f} 只 ({pct_recent:5.1f}%)", flush=True)

    # UNION / INTERSECTION
    m = {k: df[v].notna() for k, v in sigs.items()}
    inter = m["dt_inst_net"] & m["insider_net"] & m["analyst_upside"]
    union = m["dt_inst_net"] | m["insider_net"] | m["analyst_upside"]
    inter_d = inter.groupby(df["date"]).sum()
    union_d = union.groupby(df["date"]).sum()
    print(f"  UNION(任一非空)   日均 {union_d.mean():6.0f} 只 ({union_d.mean()/univ.mean()*100:.1f}%)", flush=True)
    print(f"  INTERSECT(三全非空)日均 {inter_d.mean():6.0f} 只 ({inter_d.mean()/univ.mean()*100:.2f}%)", flush=True)
    # 两两交集
    for (a, b) in [("dt_inst_net", "insider_net"), ("dt_inst_net", "analyst_upside"), ("insider_net", "analyst_upside")]:
        ab = (m[a] & m[b]).groupby(df["date"]).sum()
        print(f"    交集 {a}∩{b}: 日均 {ab.mean():6.0f} 只", flush=True)

    # ── 2. 相关性(横截面 rank 百分位, pooled Spearman) ──
    print("\n== 2. 相关性(横截面 rank, pooled) ==", flush=True)
    for col in sigs.values():
        df[col + "_r"] = df.groupby("date")[col].rank(pct=True)
    pairs = [("dt_inst", "insider"), ("dt_inst", "upside"), ("insider", "upside")]
    for a, b in pairs:
        sub = df[[a + "_r", b + "_r"]].dropna()
        r = sub[a + "_r"].corr(sub[b + "_r"])
        print(f"  corr({a:8s}, {b:8s}) = {r:+.3f}  (配对样本 n={len(sub):,})", flush=True)

    # ── 3. 信号方向是否一致(在同一天内, 高 dt_inst 的股票是否也高 upside) ──
    # 用交集内的 rank 相关已覆盖; 补充: 信号各自「多空端」的股票重叠
    print("\n== 3. 重叠结构 ==", flush=True)
    # 各自 top 20% 组(rank>0.8)在交集内的重合率
    top = {k: df[v + "_r"] > 0.8 for k, v in sigs.items()}
    for (a, b) in [("dt_inst_net", "insider_net"), ("dt_inst_net", "analyst_upside")]:
        both = top[a] & top[b]
        na = top[a].sum()
        nb = top[b].sum()
        print(f"  top20% 重合 {a}∩{b}: {both.sum():,} / {a} top={na:,} {b} top={nb:,} (重合率 {both.sum()/max(na,nb)*100:.1f}%)", flush=True)

    conn.close()
    print("\nDONE", flush=True)


if __name__ == "__main__":
    main()
