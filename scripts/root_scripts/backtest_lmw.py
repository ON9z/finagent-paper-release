"""09-03 LMW (Lo-Mamaysky-Wang 2000) K线形态识别评估。

问题: 经典 K 线形态(锤子线/射击之星/十字星/吞没/孕线/晨昏星)在 A 股是否有预测力?
方法: 事件研究 + 横截面超额。形态在 t 日收盘可观测 → 做多(看涨形态)/做空(看跌形态),
      前向 h 日收益 = close[t+h]/close[t]-1(乐观 MOC 入场, 无 look-ahead; 若此口径都证伪则必然死)。
      每日超额 = 形态股当日均前向收益 - 全市场均前向收益, 跨日 t 检验。
      同时报形态股绝对前向收益与「期望方向」是否一致。

注: LMW 原文的核回归只是 1960s 噪声数据的预处理, 对 A 股干净 OHLC 非必需, 略去(形态定义才是实质)。
用法: python backtest_lmw.py
"""
import sys
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd

from src.agent.factor_backtester import FactorBacktester

# (形态, 期望方向: +1 看涨 / -1 看跌 / 0 不确定)
PATTERNS = [
    ("hammer",        +1, "锤子线 看涨反转"),
    ("shooting_star", -1, "射击之星 看跌反转"),
    ("doji",           0, "十字星 方向不定"),
    ("bull_engulf",   +1, "看涨吞没"),
    ("bear_engulf",   -1, "看跌吞没"),
    ("bull_harami",   +1, "看涨孕线"),
    ("bear_harami",   -1, "看跌孕线"),
    ("morning_star",  +1, "早晨之星"),
    ("evening_star",  -1, "黄昏之星"),
]
HORIZONS = [1, 5, 10]


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values(["code", "date"]).reset_index(drop=True)
    g = df.groupby("code", sort=False)
    df["body"] = (df["close"] - df["open"]).abs()
    df["rng"] = (df["high"] - df["low"])
    hi = df[["open", "close"]].max(axis=1)
    lo = df[["open", "close"]].min(axis=1)
    df["upper"] = df["high"] - hi
    df["lower"] = lo - df["low"]
    df["bull"] = (df["close"] > df["open"]).astype(int)
    df["bear"] = (df["close"] < df["open"]).astype(int)
    for k in ["open", "close", "body", "bull", "bear"]:
        df[f"p1_{k}"] = g[k].shift(1)
    df["p2_open"] = g["open"].shift(2)
    df["p2_close"] = g["close"].shift(2)
    df["p2_body"] = g["body"].shift(2)
    df["p2_bear"] = g["bear"].shift(2)
    return df


def add_patterns(df: pd.DataFrame) -> pd.DataFrame:
    eps = 1e-9
    # 单日
    df["hammer"] = (df["lower"] >= 2 * df["body"]) & (df["upper"] <= 0.3 * df["rng"]) & (df["body"] > eps) & (df["lower"] > eps)
    df["shooting_star"] = (df["upper"] >= 2 * df["body"]) & (df["lower"] <= 0.3 * df["rng"]) & (df["body"] > eps) & (df["upper"] > eps)
    df["doji"] = (df["body"] <= 0.1 * df["rng"]) & (df["rng"] > eps)
    # 两日: 吞没(今天实体完全包住昨天实体)
    df["bull_engulf"] = (df["bull"] == 1) & (df["p1_bull"] == 0) & (df["open"] <= df["p1_close"]) & (df["close"] >= df["p1_open"])
    df["bear_engulf"] = (df["bear"] == 1) & (df["p1_bear"] == 0) & (df["open"] >= df["p1_close"]) & (df["close"] <= df["p1_open"])
    # 两日: 孕线(今天实体在昨天实体之内, 反向)
    df["bull_harami"] = (df["bull"] == 1) & (df["p1_bull"] == 0) & (df["open"] >= df["p1_close"]) & (df["close"] <= df["p1_open"])
    df["bear_harami"] = (df["bear"] == 1) & (df["p1_bear"] == 0) & (df["open"] <= df["p1_close"]) & (df["close"] >= df["p1_open"])
    # 三日: 晨星/昏星(大阴→小实体→大阳收回; 昏星镜像)
    mid1 = (df["p2_open"] + df["p2_close"]) / 2
    df["morning_star"] = (df["p2_bear"] == 1) & (df["p1_body"] <= 0.3 * df["p2_body"]) & (df["bull"] == 1) & (df["close"] > mid1) & (df["body"] >= 0.5 * df["p2_body"])
    df["evening_star"] = (df["p2_bear"] == 0) & (df["p1_body"] <= 0.3 * df["p2_body"]) & (df["bear"] == 1) & (df["close"] < mid1) & (df["body"] >= 0.5 * df["p2_body"])
    for p, _d, _n in PATTERNS:
        df[p] = df[p].fillna(False)
    return df


def spread_test(df: pd.DataFrame, pat: str, fwd: str):
    m = df[df[pat]]
    if len(m) == 0:
        return None
    pat_mean = m.groupby("date")[fwd].mean()
    all_mean = df.groupby("date")[fwd].mean()
    ex = pat_mean - all_mean
    ex = ex.dropna()
    n = len(ex)
    if n < 10:
        return dict(n=n, n_stock=len(m), pat_ret=float(m[fwd].mean()),
                    excess=None, t=None)
    sd = ex.std(ddof=1)
    t = ex.mean() / sd * np.sqrt(n) if sd > 0 else 0.0
    return dict(n=n, n_stock=len(m), pat_ret=float(m[fwd].mean()),
                excess=float(ex.mean()), t=float(t))


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    df = bt._data()["df"]
    print(f"数据 {len(df)} 行 | {df['date'].min()} ~ {df['date'].max()} "
          f"| 载入 {time.time()-t0:.0f}s", flush=True)

    df = add_features(df)
    df = add_patterns(df)
    print(f"特征/形态构造完成 {time.time()-t0:.0f}s", flush=True)

    # 前向收益列
    g = df.groupby("code", sort=False)
    for h in HORIZONS:
        df[f"fwd{h}"] = g["close"].shift(-h) / df["close"] - 1

    for p, expect, note in PATTERNS:
        print(f"\n== {p:14s} [{note}]  期望方向 {'看涨' if expect>0 else ('看跌' if expect<0 else '不定')} ==")
        print(f"  {'h':>2s} {'形态股数':>8s} {'日均天数':>6s} {'形态股绝对收益':>10s} {'日均超额':>8s} {'t':>6s} {'方向一致?'}")
        for h in HORIZONS:
            r = spread_test(df, p, f"fwd{h}")
            if r is None:
                print(f"  {h:>2d}  无样本")
                continue
            ex = r["excess"]
            t = r["t"]
            pat_ret = r["pat_ret"]
            if ex is None:
                line = f"  {h:>2d} {r['n_stock']:>8d} {r['n']:>6d} {pat_ret:>10.4f}  样本不足"
            else:
                # 方向一致性: 期望看涨→超额>0; 看跌→超额<0; 不定→看 |t|
                if expect > 0:
                    ok = ex > 0
                elif expect < 0:
                    ok = ex < 0
                else:
                    ok = t >= 2
                line = (f"  {h:>2d} {r['n_stock']:>8d} {r['n']:>6d} {pat_ret:>10.4f} "
                        f"{ex:>8.4f} {t:>6.2f} {'✓' if ok else '✗'}")
            print(line)

    print(f"\n总耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
