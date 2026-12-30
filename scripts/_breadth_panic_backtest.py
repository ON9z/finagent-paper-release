# -*- coding: utf-8 -*-
"""宽度恐慌触发源回测 — 验证「普跌(up_ratio 崩塌)」是否和「跌停家数 z>2」一样有正向边际。

背景(2026-09-12): 09-11 跌停仅 23 只(z=0.18, panic_extreme 判「正常」)但 88% 个股跌
(up_ratio=10.2%), 三天宽度 35.6%→15.9%→10.2% 崩塌, 是教科书级「普跌恐慌」却被漏判。
故验证: 宽度(涨跌家数)作为恐慌触发源, 极值后 N 日指数是否正向反转。

诚实靶子: up_ratio 极值(左尾, 低=恐慌)后市场是反弹还是继续跌。若反转命中率≈基线或
前向收益为负, 说明「普跌≠拐点」(阴跌可更深), 宽度触发源证伪, 不接线。

点-in-time: 滚动 250 日 z(shift(1) 排当日, 无前视)。市场指数用 index_daily。
用法: python -X utf8 scripts/_breadth_panic_backtest.py
"""
import sqlite3
import sys

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
GEM_20PCT_DATE = "2020-08-24"

# adv/dec 复用 sentiment_extreme_backtester 同口径(涨跌家数, 全 A 除北交所)
_SQL = """
SELECT date,
  SUM(CASE WHEN change_pct > 0 THEN 1 ELSE 0 END) AS adv,
  SUM(CASE WHEN change_pct < 0 THEN 1 ELSE 0 END) AS dec,
  SUM(CASE WHEN (code LIKE '60%' OR code LIKE '00%') AND change_pct <= -9.8 THEN 1 ELSE 0 END) AS ld_main,
  SUM(CASE WHEN code LIKE '688%' AND change_pct <= -19.8 THEN 1 ELSE 0 END) AS ld_star,
  SUM(CASE WHEN code LIKE '30%' AND change_pct <= -19.8 AND date >= ? THEN 1 ELSE 0 END) AS ld_gem20,
  SUM(CASE WHEN code LIKE '30%' AND change_pct <= -9.8 AND date < ? THEN 1 ELSE 0 END) AS ld_gem10
FROM stock_daily
WHERE date >= ? AND (code LIKE '60%' OR code LIKE '00%' OR code LIKE '30%' OR code LIKE '688%')
GROUP BY date ORDER BY date
"""

MARKETS = ["000001", "000300", "000852"]  # 上证 / 沪深300 / 中证1000
HORIZONS = (5, 10, 20)
ROLL = 250


def main():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=60000")
    gd = GEM_20PCT_DATE
    b = pd.read_sql_query(_SQL, c, params=(gd, gd, "2016-01-01"))
    b["limit_down"] = b["ld_main"] + b["ld_star"] + b["ld_gem20"] + b["ld_gem10"]
    b["total"] = b["adv"] + b["dec"]
    b["up_ratio"] = b["adv"] / b["total"].replace(0, np.nan)

    # 各指数收盘(不同 market 独立对齐)
    idx_all = {}
    for m in MARKETS:
        idx = pd.read_sql_query(
            "SELECT date, close FROM index_daily WHERE code=? AND date>=? ORDER BY date",
            c, params=(m, "2016-01-01"))
        idx_all[m] = idx
    c.close()

    # 信号(与指数无关, 算一次): 跌停 z(右尾) + up_ratio z(左尾) + up_ratio 3日崩塌
    for col in ("limit_down", "up_ratio"):
        s = b[col].astype(float)
        mu = s.rolling(ROLL, min_periods=ROLL).mean().shift(1)
        sd = s.rolling(ROLL, min_periods=ROLL).std().shift(1)
        b[f"z_{col}"] = (s - mu) / sd.replace(0, np.nan)
    b["up_ratio_d3"] = b["up_ratio"] - b["up_ratio"].shift(3)

    # 触发源定义 (dict: 名称 -> 布尔 mask 数组)
    triggers = {
        "跌停 z>+2 (基线)": (b["z_limit_down"] > 2).values,
        "宽度 z<-2 (相对极值)": (b["z_up_ratio"] < -2).values,
        "宽度 z<-1.5 (较松)": (b["z_up_ratio"] < -1.5).values,
        "宽度 z<-1.0 (更松)": (b["z_up_ratio"] < -1.0).values,
        "up_ratio<0.10 (绝对普跌)": (b["up_ratio"] < 0.10).values,
        "up_ratio<0.15": (b["up_ratio"] < 0.15).values,
        "up_ratio<0.20": (b["up_ratio"] < 0.20).values,
        "3日宽度崩塌<-0.25": (b["up_ratio_d3"] < -0.25).values,
    }

    dates = b["date"].values
    n = len(b)

    for m in MARKETS:
        idx = idx_all[m]
        # 对齐: 用 breadth 的 date 取 index close
        close_map = dict(zip(idx["date"].values, idx["close"].values))
        close_arr = np.array([close_map.get(d, np.nan) for d in dates])
        print(f"\n===== 市场 {m} | 样本 {n} 天 ({dates[0]}~{dates[-1]}) =====")

        def fwd(i, h):
            j = i + h
            if j >= n or np.isnan(close_arr[i]) or close_arr[i] <= 0 or np.isnan(close_arr[j]):
                return np.nan
            return close_arr[j] / close_arr[i] - 1

        # 基线
        base = {}
        for h in HORIZONS:
            fr = [fwd(i, h) for i in range(n - h)]
            fr = [x for x in fr if not np.isnan(x)]
            base[h] = (np.mean(fr), np.mean([x > 0 for x in fr]))
        hdr = "  " + "".join(f"{'':>10}" for _ in HORIZONS)
        print(f"  {'触发源':<24}" + "".join(f"{h}日前向{'':>4}" for h in HORIZONS) + f"{'n事件':>7}")
        print(f"  {'无条件基线':<24}" + "".join(f"{base[h][0]*100:+8.2f}%" for h in HORIZONS)
              + f"{'':>7}")
        print(f"  {'基线涨概率':<24}" + "".join(f"{base[h][1]*100:8.0f}%" for h in HORIZONS))

        for name, mask in triggers.items():
            idxs = np.where(mask)[0]
            idxs = [i for i in idxs if i < n - HORIZONS[-1]]
            if len(idxs) == 0:
                print(f"  {name:<24}  无事件")
                continue
            row = f"  {name:<24}"
            for h in HORIZONS:
                fr = [x for x in (fwd(i, h) for i in idxs) if not np.isnan(x)]
                row += f"{np.mean(fr)*100:+8.2f}%" if fr else f"{'NaN':>8}"
            row += f"{len(idxs):>7}"
            print(row)
            hit = " / ".join(
                f"{np.mean([x>0 for x in (fwd(i,h) for i in idxs) if not np.isnan(x)])*100:.0f}%"
                for h in HORIZONS)
            print(f"  {'  反转命中率(涨)':<24} {hit}")


if __name__ == "__main__":
    main()
