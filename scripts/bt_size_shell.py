#!/usr/bin/env python
"""剔壳 size 复现(LSY 2019 壳资源假说): 剔除最小 30% 市值后重跑 size, 对比 IC/ICIR/超额/回撤。

为什么: LSY「Size and Value in China」说 A 股最小 30% 是壳资源股(为借壳上市被炒, 与基本面无关),
污染 size 因子(高波动/回撤/反转)。比赛 C 分有 MaxDD 惩罚 + A/B 看 ICIR, 剔壳可能更优。
本脚本在 FinAgent 诚实口径(4年 qfq, T+1 入场, 涨停剔除)下验证「剔壳是否真改善 ICIR 和回撤」。

用法: python scripts/bt_size_shell.py
"""
from __future__ import annotations
import sys, time
import numpy as np
import pandas as pd
sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester, _add_calendar_aligned_forward
from src.analysis.limit_up import limit_pct

H = 10  # 持有期(对齐比赛 10 日调仓)

def spearman(a, b):
    a = pd.Series(a).rank().values
    b = pd.Series(b).rank().values
    if len(a) < 3 or a.std() == 0 or b.std() == 0:
        return np.nan
    return float(np.corrcoef(a, b)[0, 1])

def maxdd(cum: np.ndarray) -> float:
    peak = np.maximum.accumulate(cum)
    return float((cum / peak - 1.0).min())

def summ(name, excess: np.ndarray, ic: np.ndarray):
    t = excess.mean() / excess.std(ddof=1) * np.sqrt(len(excess)) if excess.std(ddof=1) > 0 else 0.0
    icir = ic.mean() / ic.std(ddof=1) if len(ic) > 1 and ic.std(ddof=1) > 0 else 0.0
    cum = np.cumprod(1 + excess)
    print(f"{name:24s} 超额/期={excess.mean():+.4%}  t={t:5.2f}  "
          f"IC={ic.mean():+.4f}  ICIR={icir:+.3f}  |ICIR|={abs(icir):.3f}  "
          f"MaxDD={maxdd(cum):.2%}  波动={excess.std(ddof=1):.3%}", flush=True)

def main():
    bt = FactorBacktester(horizon=H)
    t0 = time.time()
    df = bt._data()["df"]
    print(f"[load] {len(df)} 行 耗时 {time.time()-t0:.0f}s", flush=True)

    # 前向收益(日历对齐 h=10) + 可买过滤
    df = _add_calendar_aligned_forward(df, H)
    df["fwd_ret"] = df["fwd_close"] / df["entry_open"] - 1.0
    lim = np.where(df["is_st"], 5.0, [limit_pct(cd, 0) for cd in df["code"]])
    df = df[df["fwd_ret"].notna() & (df["entry_chg"].fillna(0) < (lim - 0.3))].copy()
    print(f"[prep] 过滤后 {len(df)} 行 耗时 {time.time()-t0:.0f}s", flush=True)

    # 每日横截面市值 rank(0~1, 0=最小) + 十分位
    df["mv_rank"] = df.groupby("date")["total_mv"].rank(pct=True)
    df["decile"] = (np.floor(df["mv_rank"] * 10).astype(int) + 1).clip(1, 10)

    # ── 1. 十分位收益 ──
    print("\n=== 市值十分位平均前向收益(h=10), 1=最小 10=最大 ===", flush=True)
    dec = df.groupby("decile")["fwd_ret"].mean()
    for d in range(1, 11):
        print(f"  decile {d:2d} ({(d-1)*10:2d}~{d*10:3d}%): {dec.get(d, np.nan):+.4%}", flush=True)

    # ── 2. 逐日组合收益(groupby 一次, 避免全表重复扫描) ──
    groups = list(df.groupby("date", sort=False))
    print(f"\n=== 组合对比(超额=组合 - 当日全体等权, n_days={len(groups)}) ===", flush=True)
    ports = {
        "裸size(最小10%)": 1,
        "剔壳size(30~40%)": 4,
        "大盘(最大10%)": 10,
    }
    for name, dc in ports.items():
        exs, ics = [], []
        for _d, g in groups:
            if len(g) < 30:
                continue
            s = g[g["decile"] == dc]
            if len(s) < 5:
                continue
            exs.append(s["fwd_ret"].mean() - g["fwd_ret"].mean())
            ics.append(spearman(g["total_mv"].values, g["fwd_ret"].values))
        summ(name, np.array(exs), np.array(ics))

    # ── 3. 剔壳对 IC/ICIR 的影响 ──
    print("\n=== 剔壳对 IC/ICIR 的影响(核心问题) ===", flush=True)
    for label, minr in [("全宇宙", 0.0), ("剔最小30%(壳)", 0.30), ("剔最小20%", 0.20)]:
        ics = []
        for _d, g in groups:
            g = g[g["mv_rank"] > minr]
            if len(g) < 30:
                continue
            ics.append(spearman(g["total_mv"].values, g["fwd_ret"].values))
        ics = np.array([x for x in ics if x == x])
        icir = ics.mean() / ics.std(ddof=1) if ics.std(ddof=1) > 0 else 0.0
        print(f"  {label:14s} n_days={len(ics):4d}  IC={ics.mean():+.4f}  "
              f"|ICIR|={abs(icir):.3f}  (IC标准差={ics.std(ddof=1):.4f})", flush=True)

if __name__ == "__main__":
    main()
