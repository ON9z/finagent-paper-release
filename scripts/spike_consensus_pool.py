"""P1 spike: 机构共识池 PIT 构建端到端验证 + 覆盖/β换壳自检。

承接用户「机构共识池内有质量过滤的动量」出路 + 「提前磨掉 PIT 披露日对齐」。
本脚本只做「共识池构建正确性」验证, 不做动量×共识的因子回测(等 fund_holdings 回补完)。

验证:
  1. look-ahead 审计: available(披露截止日) 严格晚于 quarter_end, 违规数=0。
  2. 覆盖演化: 逐月共识池占可交易宇宙比例 + 平均 n_funds(数据回补 43% 时应显式告警)。
  3. n_funds 分布: 0/1/2/3/5/10+ 基金覆盖的股票数。
  4. β 换壳自检: 共识池 vs 非池的总市值/换手对比(池天然向大盘低波倾斜, 必须 neutralize)。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from src.agent.consensus_pool import (build_consensus_snapshots, load_holdings,
                                      lookahead_audit, pool_on)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
N_MIN = 3


def _size_skew(db: str, asof: pd.Timestamp, pool: set[str]):
    """共识池 vs 非池: 平均总市值(万元)+平均换手。池向大盘低波倾斜 = β 换壳信号。"""
    c = __import__("sqlite3").connect(db, timeout=30)
    df = pd.read_sql_query(
        "SELECT code, total_mv, turnover FROM stock_daily_qfq WHERE date = ?", c,
        params=(asof.strftime("%Y-%m-%d"),))
    c.close()
    if df.empty:
        return None
    df["in_pool"] = df["code"].astype(str).isin(pool)
    g = df.groupby("in_pool").agg(
        n=("code", "size"),
        avg_mv=("total_mv", "mean"),
        med_mv=("total_mv", "median"),
        avg_to=("turnover", "mean"))
    return g


def main() -> int:
    print("== 1. 载入 + look-ahead 审计 ==", flush=True)
    h = load_holdings(DB)
    viol, total = lookahead_audit(h)
    print(f"持仓行 {total:,} | 基金 {h['fund_code'].nunique():,} | 股票 {h['stock_code'].nunique():,} "
          f"| 季度 {h['quarter'].nunique()} | look-ahead 违规 {viol} (必须=0)", flush=True)
    if viol:
        print("⚠ look-ahead 违规非零, 停止", flush=True)
        return 1

    print("\n== 2. 共识池覆盖演化 (n_min=%d, 月频快照) ==" % N_MIN, flush=True)
    snaps = build_consensus_snapshots(DB, n_min=N_MIN, sample_every=20)
    c = __import__("sqlite3").connect(DB, timeout=30)
    uni_n = c.execute("SELECT COUNT(DISTINCT code) FROM stock_daily_qfq").fetchone()[0]
    c.close()
    print(f"{'date':12s} {'池大小':>7s} {'占宇宙%':>8s} {'平均n_funds':>12s} {'中位sum_mv(万)':>14s}")
    for d, s in snaps.items():
        if s.empty:
            print(f"{d.date()!s:12s} {'0':>7s} {'0.0%':>8s}")
            continue
        print(f"{d.date()!s:12s} {len(s):>7d} {len(s)/uni_n*100:>7.1f}% "
              f"{s['n_funds'].mean():>12.2f} {s['sum_mv'].median():>14.0f}")

    print("\n== 3. 最新快照 n_funds 分布 ==", flush=True)
    last_d = max(snaps)
    s = snaps[last_d]
    bins = [(1, "1"), (2, "2"), (3, "3"), (5, "5"), (10, "10+")]
    for lo, lab in bins:
        n = int((s["n_funds"] >= lo).sum())
        print(f"  n_funds ≥ {lab:>3s}: {n:>5d} 只")
    print(f"  共识池(≥{N_MIN})共 {len(s):,} 只, 前10:")
    top = s.sort_values("n_funds", ascending=False).head(10)
    # 回填股票名(fund_holdings.stock_name, 共识池股票必在持仓表内)
    c = __import__("sqlite3").connect(DB, timeout=30)
    names = {r[0]: r[1] for r in c.execute(
        "SELECT DISTINCT stock_code, stock_name FROM fund_holdings "
        "WHERE stock_name IS NOT NULL AND stock_code IN (%s)" %
        ",".join("?" * len(top)), tuple(top["stock_code"])).fetchall()}
    c.close()
    for _, r in top.iterrows():
        print(f"    {r['stock_code']} {names.get(r['stock_code'], '?'):8s} "
              f"n={int(r['n_funds']):3d} sum_mv={r['sum_mv']:,.0f}万")

    print("\n== 4. β 换壳自检 (最新交易日 共识池 vs 非池) ==", flush=True)
    c = __import__("sqlite3").connect(DB, timeout=30)
    last_td = c.execute("SELECT MAX(date) FROM stock_daily_qfq").fetchone()[0]
    c.close()
    pool = pool_on(h, pd.Timestamp(last_td), n_min=N_MIN)
    sk = _size_skew(DB, pd.Timestamp(last_td), pool)
    if sk is not None:
        for in_pool, r in sk.iterrows():
            tag = "共识池内" if in_pool else "共识池外"
            print(f"  {tag}: n={int(r['n']):5d} 均值总市值={r['avg_mv']/1e4:,.0f}亿 "
                  f"中位={r['med_mv']/1e4:,.0f}亿 换手={r['avg_to']:.4f}")
        print("  → 若共识池内总市值/换手显著偏离, 即 β 换壳, 动量×共识必须 neutralize sector,size")

    print("\n[spike] 完成", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
