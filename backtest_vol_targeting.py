"""09-03 非量化②: 波动率目标(vol targeting)在 A 股的诚实回测。

问题: 把仓位按「目标年化波动率 / 已实现波动率」反向缩放, 能否提升 Sharpe / 降最大回撤?
(非量化 alpha 的「仓位」分支, 不是选股, 零新数据。)

方法(无泄露):
  每交易日 t 收盘, 用 [t-L+1, t] 的日收益算已实现年化波动率 σ_t;
  设仓位权重 w_t = target_σ / σ_t, 应用到 t+1 的收益(1 日滞后, 收盘后决策次日生效)。
  w_t 封顶(leverage cap): 只降杠杆 cap=1.0, 或允许加杠杆 cap=2.0。
  对比 满仓(buy-and-hold) vs vol-targeted 的 Sharpe / 最大回撤 / CAGR / 平均杠杆,
  并分子区间(逐年)看 regime 敏感性(平静牛市是否被拖累 = Alpha Architect 反面)。

指数: 上证指数(1990)/沪深300(2002)/中证1000(2014,小盘)/创业板指(2010)。
用法: python backtest_vol_targeting.py
"""
import sys
import sqlite3

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ANN = 252


def load_index(code: str) -> pd.Series:
    c = sqlite3.connect(DB)
    df = pd.read_sql_query(
        "SELECT date, close FROM index_daily WHERE code=? ORDER BY date", c, params=(code,))
    c.close()
    df["ret"] = df["close"].pct_change()
    df = df.dropna(subset=["ret"]).reset_index(drop=True)
    return df


def ann_vol(x: np.ndarray) -> float:
    return float(np.std(x, ddof=1) * np.sqrt(ANN)) if len(x) > 1 else np.nan


def sharpe(r: np.ndarray) -> float:
    if len(r) < 2 or np.std(r, ddof=1) == 0:
        return np.nan
    return float(np.mean(r) / np.std(r, ddof=1) * np.sqrt(ANN))


def max_dd(r: np.ndarray) -> float:
    cum = np.cumprod(1 + r)
    peak = np.maximum.accumulate(cum)
    return float(((cum - peak) / peak).min())


def cagr(r: np.ndarray) -> float:
    cum = np.cumprod(1 + r)[-1]
    n = len(r)
    return float(cum ** (ANN / n) - 1)


def vol_target(r: np.ndarray, lookback: int, target: float, cap: float) -> pd.DataFrame:
    """r 为日收益序列。返回 DataFrame[ret, w, vtarget], w 用 t 收盘已知 σ 决定, 作用 t+1。"""
    n = len(r)
    w = np.ones(n) * np.nan
    vtarget = np.ones(n) * np.nan
    for t in range(lookback, n):  # t 收盘, 已知 [t-lookback, t-1] 的收益
        window = r[t - lookback:t]
        sigma = ann_vol(window)
        if sigma is None or sigma <= 0 or np.isnan(sigma):
            continue
        w[t] = min(cap, target / sigma)
        vtarget[t] = w[t] * r[t]
    out = pd.DataFrame({"ret": r, "w": w, "vtarget": vtarget})
    return out


def summarize(label: str, r: np.ndarray, w: np.ndarray = None):
    r = r[~np.isnan(r)]
    s = sharpe(r)
    dd = max_dd(r)
    cg = cagr(r)
    vol = ann_vol(r)
    line = (f"  {label:28s} Sharpe={s:6.2f}  CAGR={cg:7.2%}  vol={vol:6.2%}  "
            f"maxDD={dd:7.2%}  n={len(r)}")
    if w is not None:
        ww = w[~np.isnan(w)]
        line += f"  avgLev={ww.mean():.2f} (min={ww.min():.2f} max={ww.max():.2f})"
    return line


def yearly_cagr(r: np.ndarray, w: np.ndarray, cap: float) -> None:
    """逐年 CAGR: 满仓 vs vol-targeted, 看平静牛市是否被拖累。"""
    vt = np.where(~np.isnan(w), w * r, np.nan)
    df = pd.DataFrame({"r": r, "vt": vt})
    df["year"] = df.index // ANN  # 粗略按年切分(交易日近似)
    # 用真实年份更好: 依赖 load 的 date。这里用按 252 天分块近似。
    print(f"    逐年(每252交易日一块) CAGR  满仓 vs voltarget(上限{cap}x):")
    for i in range(0, len(df), ANN):
        ch = df.iloc[i:i + ANN]
        if len(ch) < 50:
            continue
        rb = np.prod(1 + ch["r"]) - 1
        vb = np.prod(1 + ch["vt"]) - 1
        print(f"      block{i // ANN:02d}: 满仓 {rb:7.2%}  voltarget {vb:7.2%}  "
              f"(差 {vb - rb:+.2%})")


def main():
    targets = [0.12, 0.15, 0.20]  # 目标年化波动率
    lookbacks = [20, 60]
    for code, name in [("000001", "上证指数"), ("000300", "沪深300"),
                       ("000852", "中证1000"), ("399006", "创业板指")]:
        df = load_index(code)
        r = df["ret"].to_numpy()
        print(f"\n{'=' * 90}\n{name} ({code})  {df['date'].min()}~{df['date'].max()}  {len(r)} 交易日")
        print(summarize("满仓 buy-and-hold", r))

        # 只降杠杆 (FinAgent 实际可做: position_multiplier <= 1)
        for lb in lookbacks:
            for tg in targets:
                d = vol_target(r, lb, tg, cap=1.0)
                vt = d["vtarget"].to_numpy()
                mask = ~np.isnan(vt)
                print(summarize(f"vol-target tg={tg:.0%} L={lb} cap1", vt[mask], d["w"].to_numpy()[mask]))

        # 允许加杠杆 (学术上限, 观察完整曲线)
        d = vol_target(r, 60, 0.15, cap=2.0)
        vt = d["vtarget"].to_numpy()
        mask = ~np.isnan(vt)
        print(summarize("vol-target tg=15% L=60 cap2", vt[mask], d["w"].to_numpy()[mask]))

        yearly_cagr(r, vol_target(r, 60, 0.15, cap=1.0)["w"].to_numpy(), 1.0)


if __name__ == "__main__":
    main()
