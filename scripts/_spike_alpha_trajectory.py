# -*- coding: utf-8 -*-
"""P6 深挖 · alpha 轨迹(分辨「单调衰减」vs「早期虚高→稳定平台」vs「regime 可逆」)。
throwaway, 只读 npz 缓存。
"""
import numpy as np
import pandas as pd
from src.agent import constraint_judge as cj
from src.agent import factor_library as fl

H = 20
FACTORS = ["dt_inst_net", "size", "smart_analyst", "analyst_upside"]


def main():
    for factor in FACTORS:
        direction = fl.factor_direction(factor)
        r, _ = cj._load_daily(factor, direction, H)
        dates = pd.to_datetime(r["date"])
        y = r["excess_net"].to_numpy(dtype=float)
        s = pd.Series(y, index=dates)
        roll = s.rolling(250, min_periods=120).mean()
        print(f"\n===== {factor} 滚动250d均值alpha(×1e4) =====")
        for yr in range(2016, 2027):
            sub = roll[(roll.index.year == yr)]
            if len(sub):
                print(f"  {yr}: {sub.mean()*1e4:+6.1f}  (n={len(sub)})")
        # 分段平台水平: 2018 前 vs 2018-2020 vs 2021-2023 vs 2024+
        for label, lo, hi in [("2016-2017", "2016-01-01", "2017-12-31"),
                              ("2018-2019", "2018-01-01", "2019-12-31"),
                              ("2020-2021", "2020-01-01", "2021-12-31"),
                              ("2022-2023", "2022-01-01", "2023-12-31"),
                              ("2024-2026", "2024-01-01", "2026-12-31")]:
            m = (dates >= pd.Timestamp(lo)) & (dates <= pd.Timestamp(hi))
            if m.sum():
                print(f"  [{label:10s}] 日均={y[m].mean()*1e4:+6.1f}  n={m.sum()}")


if __name__ == "__main__":
    main()
