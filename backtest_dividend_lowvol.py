"""红利低波 缩水试测 — 09-03 用刚回补的 daily_basic_monthly(dv_ttm) 做月度调仓快测。

缩水试测(同可转债): 先看有没有信号, 有信号再进 factor_backtester 走 10 闸门全流程。
本脚本只做月度调仓、等权、无成本(诚实标注), 用两把尺子:
  1. 超额尺: 高/低股息、低/高波、红利低波组合, 前向月收益 vs 低组 / vs 等权市场。
  2. 不输给市场尺: Sharpe + 最大回撤 vs 等权市场(防御策略跑平大盘但回撤减半 = 胜利)。

数据: stock_daily_qfq(含退市+北交所, 诚实宇宙) + daily_basic_monthly(dv_ttm, 2018+)。
无 lookahead: 月末因子值 → 下一月前向收益。

用法: python backtest_dividend_lowvol.py
"""
from __future__ import annotations

import sqlite3
import sys

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    c = sqlite3.connect(DB)
    dv = pd.read_sql_query(
        "SELECT ts_code, trade_date, dv_ttm, total_mv, turnover_rate FROM daily_basic_monthly", c)
    dv["code"] = dv["ts_code"].str.split(".").str[0]
    px = pd.read_sql_query("SELECT code, date, close FROM stock_daily_qfq WHERE close>0", c)
    c.close()
    px = px[~px["code"].str.startswith(("5", "1"))]  # 剔 ETF/基金
    return dv, px


def monthly_frame(dv: pd.DataFrame, px: pd.DataFrame) -> pd.DataFrame:
    """每月末每只股: close, 前向月收益 fwd, dv_ttm, 60日已实现波动 vol, 市值。"""
    px = px.copy()
    px["ym"] = px["date"].str[:7]
    # 月末收盘
    mclose = px.groupby(["code", "ym"])["close"].last().reset_index()
    mclose = mclose.sort_values(["code", "ym"])
    mclose["fwd"] = mclose.groupby("code")["close"].shift(-1) / mclose["close"] - 1

    # 60 日已实现波动(月末取值)
    px = px.sort_values(["code", "date"])
    px["ret"] = px.groupby("code")["close"].pct_change()
    px["vol"] = px.groupby("code")["ret"].transform(lambda s: s.rolling(60).std())
    vol = px.groupby(["code", px["date"].str[:7]])["vol"].last().reset_index()
    vol.columns = ["code", "ym", "vol"]

    dv = dv[["code", "trade_date", "dv_ttm", "total_mv"]].copy()
    dv["ym"] = dv["trade_date"].str[:7]
    dv = dv.drop_duplicates(["code", "ym"])

    df = mclose.merge(dv[["code", "ym", "dv_ttm", "total_mv"]], on=["code", "ym"], how="left")
    df = df.merge(vol, on=["code", "ym"], how="left")
    return df.dropna(subset=["fwd"])


def decile_test(df: pd.DataFrame, col: str, direction: str = "high",
                n: int = 10) -> pd.DataFrame:
    """每月按 col 分组, 取 top/bottom 1/n, 算等权前向月收益。返回月度收益序列。"""
    df = df.dropna(subset=[col])
    out = []
    for ym, g in df.groupby("ym"):
        if len(g) < n * 2:
            continue
        g = g.sort_values(col)
        k = max(1, len(g) // n)
        if direction == "high":
            top = g.tail(k)["fwd"].mean()
            bot = g.head(k)["fwd"].mean()
        else:
            top = g.head(k)["fwd"].mean()  # 低值组(如低波)
            bot = g.tail(k)["fwd"].mean()
        mkt = g["fwd"].mean()
        out.append({"ym": ym, "top": top, "bottom": bot, "excess": top - bot,
                    "vs_mkt": top - mkt, "mkt": mkt, "n": len(g)})
    return pd.DataFrame(out)


def sharpe_dd(s: pd.Series) -> tuple[float, float]:
    s = s.dropna()
    if len(s) < 3 or s.std() == 0:
        return np.nan, np.nan
    sharpe = s.mean() / s.std() * np.sqrt(12)  # 月频年化
    cum = (1 + s).cumprod()
    dd = (cum / cum.cummax() - 1).min()
    return sharpe, dd


def report(name: str, r: pd.DataFrame) -> None:
    if r.empty:
        print(f"{name}: 无样本")
        return
    t = r["excess"].mean() / (r["excess"].std() / np.sqrt(len(r))) if r["excess"].std() > 0 else np.nan
    sh_top, dd_top = sharpe_dd(r["top"])
    sh_mkt, dd_mkt = sharpe_dd(r["mkt"])
    print(f"\n=== {name} ({len(r)}个月) ===")
    print(f"  高组月均 {r['top'].mean():+.3%}  低组月均 {r['bottom'].mean():+.3%}  "
          f"超额 {r['excess'].mean():+.3%}  t={t:+.2f}")
    print(f"  高组 vs 等权市场: 超额 {r['vs_mkt'].mean():+.3%}")
    print(f"  高组 Sharpe(年化) {sh_top:+.2f} / 最大回撤 {dd_top:+.1%} | "
          f"市场 Sharpe {sh_mkt:+.2f} / 回撤 {dd_mkt:+.1%}")


def regime(name: str, r: pd.DataFrame) -> None:
    print(f"  -- {name} 超额 按年份 --")
    r = r.copy()
    r["yr"] = r["ym"].str[:4]
    for yr, g in r.groupby("yr"):
        t = g["excess"].mean() / (g["excess"].std() / np.sqrt(len(g))) if g["excess"].std() > 0 else np.nan
        print(f"    {yr}: 超额 {g['excess'].mean():+.3%}  t={t:+.2f} (n={len(g)})")


def main():
    dv, px = load()
    df = monthly_frame(dv, px)
    print(f"[data] {len(df)} 月样本, {df['code'].nunique()} 只, {df['ym'].nunique()} 个月, "
          f"dv_ttm 覆盖 {df['dv_ttm'].notna().mean():.0%}, vol 覆盖 {df['vol'].notna().mean():.0%}")

    # 红利: 高股息
    r_div = decile_test(df, "dv_ttm", "high")
    report("红利(高股息 top10% vs bottom10%)", r_div)
    regime("红利", r_div)

    # 低波: 低波动
    r_vol = decile_test(df, "vol", "low")
    report("低波(低波动 top10% vs 高波动)", r_vol)
    regime("低波", r_vol)

    # 红利低波组合: zscore(dv_ttm) - zscore(vol)
    df2 = df.dropna(subset=["dv_ttm", "vol"]).copy()
    df2["dv_z"] = df2.groupby("ym")["dv_ttm"].transform(lambda s: (s - s.mean()) / s.std())
    df2["vol_z"] = df2.groupby("ym")["vol"].transform(lambda s: (s - s.mean()) / s.std())
    df2["combo"] = df2["dv_z"] - df2["vol_z"]  # 高股息 + 低波
    r_combo = decile_test(df2, "combo", "high")
    report("红利低波组合(z(股息)-z(波动) top10%)", r_combo)
    regime("红利低波组合", r_combo)


if __name__ == "__main__":
    main()
