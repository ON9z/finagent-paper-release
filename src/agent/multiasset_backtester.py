"""P5 多资产风险平价/目标波动率回测 — first cut (09-06).

回答: 「高稳」能否靠低相关资产组合(债券/黄金/海外)实现, 而非单个资产或择时?
      能否把最大回撤压到 12-15%、年化 8-10%?
      对比三种权重: 等权 / 逆波动率(风险平价) / 目标波动率 7%(剩余现金@2%)。

诚实口径(必须报告, 不可省略):
  - stock_daily 是未复权 close: 国债ETF/沪深300 的分红未计入(各低估 ~2-3%/年),
    故债券与权益 sleeve 的收益/回撤偏保守(真值更好)。
  - 黄金/标普/恒生 2018-2026 处于大牛/主升浪, 回测收益含 regime 顺风, 不可外推
    (与「红利价值 rally」同一类 recency 陷阱)。
  - QDII(标普/恒生)用场内价(已含溢价), 贴近纸面账户可执行价。

用法: PYTHONIOENCODING=utf-8 python -m src.agent.multiasset_backtester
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

ASSETS = {
    "510300": "沪深300ETF",
    "511010": "国债ETF",
    "518880": "黄金ETF",
    "513500": "标普500ETF",
    "159920": "恒生ETF",
}

CASH_DAILY = 0.02 / 252.0
VOL_TARGET = 0.07
VOL_WIN = 60


def load_close(code):
    c = sqlite3.connect(DB)
    df = pd.read_sql_query(
        f"SELECT date, close FROM stock_daily WHERE code='{code}' ORDER BY date", c)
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
    mdd = dd.min()
    return ann_ret, ann_vol, sharpe, mdd


def mdd_in_window(nav, start, end):
    seg = nav.loc[start:end]
    if len(seg) == 0:
        return np.nan
    return (seg / seg.cummax() - 1.0).min()


def month_end_dates(idx):
    """每个自然月的最后一个交易日。"""
    s = pd.Series(range(len(idx)), index=idx)
    last = s.groupby(idx.to_period("M")).max()
    return idx[last.values]


def simulate(ret, target_weights):
    """按目标权重(重平衡日设定、期间漂移)模拟组合净值。含现金(逆回购 2%/年)。"""
    pos = target_weights.iloc[0].values.copy()
    cash = 1.0 - pos.sum()
    nav_series = []
    for i in range(len(ret)):
        pos = pos * (1.0 + ret.iloc[i].values)
        cash = cash * (1.0 + CASH_DAILY)
        nav = pos.sum() + cash
        nav_series.append(nav)
        if i + 1 < len(ret):
            if not np.allclose(target_weights.iloc[i + 1].values,
                               target_weights.iloc[i].values):
                pos = target_weights.iloc[i + 1].values * nav
                cash = (1.0 - target_weights.iloc[i + 1].sum()) * nav
    return pd.Series(nav_series, index=ret.index)


def build_targets(ret, mode, rebal_dates):
    """构造目标权重矩阵(mode: equal / invvol / targetvol)。"""
    n = len(ret.columns)
    tw = pd.DataFrame(0.0, index=ret.index, columns=ret.columns)
    rbal_idx = [ret.index.get_loc(d) for d in rebal_dates]

    for rbi in rbal_idx:
        if mode in ("equal", "eq_targetvol"):
            w = pd.Series(1.0 / n, index=ret.columns)
        else:  # invvol / targetvol
            window = ret.iloc[max(0, rbi - VOL_WIN):rbi]
            vol = window.std()
            vol = vol.replace(0, np.nan)
            if vol.notna().sum() == 0:
                w = pd.Series(1.0 / n, index=ret.columns)
            else:
                inv = (1.0 / vol).fillna(0.0)
                if inv.sum() == 0:
                    inv = pd.Series(1.0 / n, index=ret.columns)
                w = inv / inv.sum()
        if mode in ("targetvol", "eq_targetvol"):
            # 组合波动率 → 缩放 risky 总权重到 VOL_TARGET, 余下现金
            window = ret.iloc[max(0, rbi - VOL_WIN):rbi]
            port_ret = (window * w).sum(axis=1)
            sigma = port_ret.std() * np.sqrt(252.0)
            if sigma > VOL_TARGET and sigma > 0:
                w = w * (VOL_TARGET / sigma)
        tw.iloc[rbi] = w.values
    # 重平衡日之间 ffill(目标权重保持不变, 漂移由 simulate 处理)
    tw = tw.replace(0, np.nan).ffill().fillna(1.0 / n)
    return tw


def report(name, nav):
    a, v, s, m = annualize(nav)
    rows = {
        "2018慢熊": mdd_in_window(nav, "2018-01-01", "2018-12-31"),
        "2020闪崩": mdd_in_window(nav, "2020-01-20", "2020-03-23"),
        "2022": mdd_in_window(nav, "2022-01-01", "2022-10-31"),
        "2024": mdd_in_window(nav, "2024-05-01", "2024-09-30"),
    }
    seg = " | ".join(f"{k} {v:6.1%}" if not np.isnan(v) else f"{k}  N/A" for k, v in rows.items())
    print(f"{name:16s} 年化{a:6.2%} 波动{v:5.2%} 夏普{s:5.2f} 全期MDD{m:6.2%}  {seg}")
    return m


def main():
    closes = {k: load_close(k) for k in ASSETS}
    px = pd.DataFrame(closes).sort_index()
    px = px.loc["2018-02-28":].dropna()
    ret = px.pct_change().dropna()

    print(f"窗口 {ret.index[0].date()} ~ {ret.index[-1].date()}  {len(ret)} 交易日")
    print("\n== 单资产统计 (未复权, 分红未计入) ==")
    for col in ret.columns:
        nav = (1 + ret[col]).cumprod()
        a, v, s, m = annualize(nav)
        print(f"  {ASSETS[col]:6s} {col}  年化{a:6.2%} 波动{v:5.2%} 夏普{s:5.2f} MDD{m:6.2%}")

    print("\n== 相关系数(日收益) ==")
    print(ret.corr().round(2).to_string())

    rebal = month_end_dates(ret.index)

    print("\n== 组合回测 (月度再平衡) ==")
    for mode in ["equal", "invvol", "targetvol", "eq_targetvol"]:
        tw = build_targets(ret, mode, rebal)
        nav = simulate(ret, tw)
        report(mode, nav)

    # 逆波动率组合的权重分解(重平衡末日), 揭示为何 return 低: 债券占主导
    print("\n== 逆波动率组合 权重分解(最后一个重平衡日) ==")
    tw = build_targets(ret, "invvol", rebal)
    last = tw.iloc[-1]
    for col in ret.columns:
        print(f"  {ASSETS[col]:6s} {last[col]:6.1%}")

    # 红利低波作权益 sleeve 的对照(用 index_daily 全收益 H20269)
    print("\n== 对照: 单资产净值(未复权) 2018/2020 回撤 ==")
    for col in ret.columns:
        nav = (1 + ret[col]).cumprod()
        d18 = mdd_in_window(nav, "2018-01-01", "2018-12-31")
        d20 = mdd_in_window(nav, "2020-01-20", "2020-03-23")
        print(f"  {ASSETS[col]:6s} 2018 {d18:6.2%}  2020 {d20:6.2%}")


if __name__ == "__main__":
    main()
