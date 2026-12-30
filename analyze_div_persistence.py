"""分红持续性验证 — 09-03 用已有 daily_basic_monthly 反推每股分红, 测「连续分红」指标能否分开周期股 vs 稳定股。

核心: 每股分红 DPS = 股息率 × 现价(价格在乘法里消掉, 与股价涨跌无关)。
     股息率取 max(dv_ratio, dv_ttm)——dv_ratio 的 0.0 有假(格力2019), dv_ttm 滚动口径能救。

指标(防御取向, 保守):
  1. n_strong_years: 最近 6 年(2020-2025)里「股息率≥2%」的年数, 要求 ≥5 → 连续真分红。
  2. spike: 最近2年DPS / 最早2年DPS, 要求 ≤3 → 排「象征性分红→周期顶暴涨」的爬坡(冀中能源0.1→1.0)。

用法: python analyze_div_persistence.py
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

MIN_YIELD = 2.0          # 强分红年门槛(股息率 %)
N_LOOKBACK = 6           # 看最近几年
MIN_STRONG_YEARS = 5     # 至少几年强分红
MAX_SPIKE = 3.0          # DPS 爬坡上限


def load_year_end() -> pd.DataFrame:
    """全宇宙年末快照: code, year, dv_ratio, dv_ttm, close。"""
    c = sqlite3.connect(DB)
    df = pd.read_sql_query(
        "SELECT ts_code, trade_date, dv_ratio, dv_ttm, close "
        "FROM daily_basic_monthly WHERE substr(trade_date,6,2)='12'", c)
    c.close()
    df["code"] = df["ts_code"].str.split(".").str[0]
    df["year"] = df["trade_date"].str[:4].astype(int)
    # 反推股息率(取两口径较大者, 救 dv_ratio=0 的假零) 和 每股分红
    dvr = df["dv_ratio"].fillna(0.0)
    dvt = df["dv_ttm"].fillna(0.0)
    df["yield_est"] = np.maximum(dvr, dvt)          # %
    df["dps"] = df["yield_est"] / 100 * df["close"]  # 元/股
    return df[["code", "year", "yield_est", "dps"]]


def persistence(df: pd.DataFrame) -> pd.DataFrame:
    """逐股算 (n_weak, spike, n_data)。n_weak = 最近 min(6,n_data) 年里股息率<2% 的年数。"""
    rows = []
    for code, g in df.groupby("code"):
        g = g.sort_values("year")
        window = g.tail(N_LOOKBACK)  # 最近 min(6, n_data) 年
        n_weak = int((window["yield_est"] < MIN_YIELD).sum())
        # spike: 强分红年按时间取最早2年/最近2年 DPS
        strong = g[g["yield_est"] >= MIN_YIELD].sort_values("year")
        spike = np.nan
        if len(strong) >= 4:
            early = strong["dps"].head(2).mean()
            recent = strong["dps"].tail(2).mean()
            spike = recent / early if early > 0 else np.inf
        rows.append({"code": code, "n_weak": n_weak, "spike": spike,
                     "n_data": int(len(g)), "dps_now": float(strong["dps"].tail(1).iloc[0]) if len(strong) else np.nan})
    return pd.DataFrame(rows)


def verdict(row) -> str:
    if row["n_data"] < 3:
        return "历史不足"
    if row["n_weak"] > 1:
        return "周期嫌疑(分红不连续)"
    if pd.notna(row["spike"]) and row["spike"] > MAX_SPIKE:
        return "周期嫌疑(DPS暴涨)"
    return "持续分红"


def main():
    df = load_year_end()
    p = persistence(df)
    p["verdict"] = p.apply(verdict, axis=1)

    targets = {
        "601919": "中远海控(周期)", "000937": "冀中能源(周期)", "601717": "郑煤机(周期)",
        "600329": "达仁堂(一次性)", "000651": "格力(稳定)", "600900": "长江电力(稳定)",
        "002304": "洋河(崩盘)", "601818": "光大银行(篮子)", "601928": "凤凰传媒(篮子)",
        "601169": "北京银行(篮子)", "000538": "云南白药(篮子)", "001227": "兰州银行(篮子)",
    }
    print(f"== 分红持续性验证 (阈值: 近{N_LOOKBACK}年≥{MIN_STRONG_YEARS}年股息率≥{MIN_YIELD}%, DPS爬坡≤{MAX_SPIKE}x) ==")
    for code, label in targets.items():
        r = p[p["code"] == code]
        if r.empty:
            print(f"  {label} {code}: 无数据")
            continue
        r = r.iloc[0]
        spike_s = f"{r['spike']:.2f}" if pd.notna(r['spike']) else "n/a"
        dps_s = f"{r['dps_now']:.2f}" if pd.notna(r['dps_now']) else "0.00"
        print(f"  {label} {code}: 弱分红年 {r['n_weak']}/{min(r['n_data'], N_LOOKBACK)}  "
              f"spike={spike_s}  当前DPS≈{dps_s}元  → {r['verdict']}")

    # 全宇宙分布
    print(f"\n== 全宇宙 verdict 分布 (n={len(p)}) ==")
    print(p["verdict"].value_counts().to_string())


if __name__ == "__main__":
    main()
