"""P5b 估值择时回测(回应盲点2「只测了技术指标，没测估值择时」)。

假设: 红利策略有基本面估值锚(股息率), 慢变量择时应比 MA200 更适合防御——
     股息率 > 历史 80% 分位(便宜)满仓; < 20% 分位(贵)降半仓(余现金@2%)。
     能防 2018 慢熊而不像 MA200 在 2020 闪崩里 whipsaw 吗?

方法:
  1. 股息率 = 滚 12m 总收益/价格收益比 - 1 = (H20269全收益 / H30269价格) 比值年增长。
     H20269 全收益指数收益本身已含分红 → 满仓收益用 H20269, 信号用价格指数 H30269。
  2. 分位 = expanding percentile(全部历史到 t, 无前视)。
  3. 权重 w_t = 0.5 (dy 分位 < 0.20, 贵) 否则 1.0; 信号 lag 1 日(昨收盘信号决定今日仓位)。
  4. 对比: 满仓(无择时) vs 估值择时 vs MA200(见 P4b-2)。

用法: PYTHONIOENCODING=utf-8 python -m src.agent.valuation_timing_backtester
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
CASH_DAILY = 0.02 / 252.0
PCT_CHEAP = 0.80   # 股息率分位高于此 → 满仓(便宜)
PCT_EXPENSIVE = 0.20  # 低于此 → 半仓(贵)


def load(code):
    c = sqlite3.connect(DB)
    df = pd.read_sql_query(
        f"SELECT date, close FROM index_daily WHERE code='{code}' ORDER BY date", c)
    c.close()
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")["close"].rename(code)


def annualize(nav):
    years = (nav.index[-1] - nav.index[0]).days / 365.25
    total = nav.iloc[-1] / nav.iloc[0]
    ann_ret = total ** (1.0 / years) - 1.0
    ret = nav.pct_change().dropna()
    ann_vol = ret.std() * np.sqrt(252.0)
    sharpe = ann_ret / ann_vol if ann_vol > 0 else 0.0
    dd = nav / nav.cummax() - 1.0
    return ann_ret, ann_vol, sharpe, dd.min()


def mdd_in_window(nav, start, end):
    seg = nav.loc[start:end]
    if len(seg) == 0:
        return np.nan
    return (seg / seg.cummax() - 1.0).min()


def report(name, nav):
    a, v, s, m = annualize(nav)
    rows = {
        "2018慢熊": mdd_in_window(nav, "2018-01-01", "2018-12-31"),
        "2020闪崩": mdd_in_window(nav, "2020-01-20", "2020-03-23"),
        "2022": mdd_in_window(nav, "2022-01-01", "2022-10-31"),
        "2024": mdd_in_window(nav, "2024-05-01", "2024-09-30"),
    }
    seg = " | ".join(f"{k} {v:6.1%}" if not np.isnan(v) else f"{k} N/A" for k, v in rows.items())
    print(f"{name:14s} 年化{a:6.2%} 波动{v:5.2%} 夏普{s:5.2f} 全期MDD{m:6.2%}  {seg}")


def main():
    tr = load("H20269")   # 全收益(收益含分红)
    pr = load("H30269")   # 价格(信号)
    df = pd.concat([tr, pr], axis=1).dropna()
    df.columns = ["TR", "PR"]

    # 股息率(滚 12m) = TR 收益因子 / PR 收益因子 - 1
    dy = (df["TR"] / df["TR"].shift(252)) / (df["PR"] / df["PR"].shift(252)) - 1.0
    dy = dy.dropna()

    # expanding percentile(无前视)
    pct = dy.rank(pct=True) / len(dy)  # 全样本 rank 会前视! 改 expanding:
    pct = dy.expanding(min_periods=252).apply(
        lambda x: (x.iloc[-1] >= x).mean(), raw=False)

    # 权重规则: 贵(<20%分位)→半仓, 否则满仓
    weight = pct.where(pct >= PCT_EXPENSIVE, 0.5)
    weight = weight.where(pct <= PCT_CHEAP, 1.0)  # >80% 也满仓(原就满仓)
    # 实际上 weight = 0.5 if pct<0.2 else 1.0
    weight = (pct < PCT_EXPENSIVE).astype(float) * 0.5 + (pct >= PCT_EXPENSIVE).astype(float) * 1.0
    weight = weight.shift(1).fillna(1.0)  # 昨信号决定今日仓位

    # 组合收益
    r_tr = df["TR"].pct_change()
    # 对齐
    w = weight.reindex(r_tr.index).fillna(1.0)
    port_ret = w * r_tr + (1.0 - w) * CASH_DAILY
    port_ret = port_ret.dropna()
    nav_timing = (1.0 + port_ret).cumprod()
    # 满仓基线(同窗口)
    nav_full = (1.0 + r_tr.loc[port_ret.index]).cumprod()

    print(f"窗口 {port_ret.index[0].date()} ~ {port_ret.index[-1].date()}  {len(port_ret)} 交易日")
    print(f"股息率 范围 {dy.min():.2%} ~ {dy.max():.2%} 中位 {dy.median():.2%}")

    # 关键日期的股息率 + 分位(解释 2018 假设)
    print("\n== 关键日期 股息率/分位 ==")
    for d in ["2017-12-29", "2018-01-31", "2018-12-28", "2020-02-03", "2022-10-31", "2024-09-30"]:
        if d in dy.index and d in pct.index:
            print(f"  {d}  股息率 {dy[d]:.2%}  分位 {pct[d]:.0%}")

    # 切换次数
    sw = (weight.diff().abs() > 0).sum()
    print(f"\n估值择时切换次数: {sw}")

    print("\n== 回测对比 ==")
    report("满仓(无择时)", nav_full)
    report("估值择时", nav_timing)

    # 只跑 2018-2026 段(去掉 2007-2017 长历史干扰)
    print("\n== 仅 2018-01 起 ==")
    nav_full2 = nav_full.loc["2018-01-01":]
    nav_timing2 = nav_timing.loc["2018-01-01":]
    report("满仓(2018起)", nav_full2)
    report("估值择时(2018起)", nav_timing2)


if __name__ == "__main__":
    main()
