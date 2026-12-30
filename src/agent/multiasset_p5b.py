"""P5b 多资产压力测试(回应「P5 用沪深300当权益，P5b 改用红利低波当底仓，高稳能否复活」)。

资产(总收益代理, 2018-01 起, 月度再平衡):
  红利低波  H20269 全收益指数(index_daily, 已含分红, 无调整)
  国债      511010 国债ETF(stock_daily 未复权) + 合成 2.5%/年分红
  黄金      518880 黄金ETF(stock_daily, 无分红)
  标普500   513500 标普500ETF(stock_daily 未复权) + 合成 1.5%/年分红(QDII含汇率)

核心问题: 是否存在权重组合使得「最大回撤 < 15% 且 年化 >= 8%」?
  网格扫描 (红利 w1 ∈ 0.10~0.80, 国债 w2 ∈ 0~1-w1, 黄金=标普=(1-w1-w2)/2)
  + 固定方案(等权 40/20/20/20) + 逆波动率 + 目标波动率 6%/8%。

用法: PYTHONIOENCODING=utf-8 python -m src.agent.multiasset_p5b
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
START = "2018-01-01"
END = "2026-09-04"
BOND_DIV = 0.025     # 国债ETF 分红(近似总收益)
SPX_DIV = 0.015      # 标普500 ETF 分红(QDII)
TRADING_DAYS = 252


def load_price(code, table):
    c = sqlite3.connect(DB)
    df = pd.read_sql_query(
        f"SELECT date, close FROM {table} WHERE code=? AND close>0 ORDER BY date",
        c, params=(code,))
    c.close()
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")["close"]


def load_returns():
    """对齐到公共交易日, 返回日总收益 DataFrame(4 列)。"""
    h = load_price("H20269", "index_daily").rename("红利低波")
    b = load_price("511010", "stock_daily").rename("国债")
    g = load_price("518880", "stock_daily").rename("黄金")
    s = load_price("513500", "stock_daily").rename("标普500")
    px = pd.concat([h, b, g, s], axis=1).loc[START:END].ffill().dropna()
    r = px.pct_change()
    r = r + pd.Series({"红利低波": 0.0, "国债": BOND_DIV / TRADING_DAYS,
                       "黄金": 0.0, "标普500": SPX_DIV / TRADING_DAYS})
    return r.dropna()


def metrics(nav, idx):
    years = (idx[-1] - idx[0]).days / 365.25
    ann = nav[-1] ** (1 / years) - 1
    ret = nav[1:] / nav[:-1] - 1
    vol = ret.std() * np.sqrt(TRADING_DAYS)
    sharpe = ret.mean() / ret.std() * np.sqrt(TRADING_DAYS) if ret.std() > 1e-9 else 0.0
    mdd = (1 - nav / np.maximum.accumulate(nav)).max()
    return ann, vol, sharpe, mdd


def mdd_window(nav, idx, a, b):
    seg = nav[(idx >= a) & (idx <= b)]
    if len(seg) == 0:
        return np.nan
    return (1 - seg / np.maximum.accumulate(seg)).max()


def crash_mdds(nav, idx):
    return {
        "2018": mdd_window(nav, idx, "2018-01-01", "2018-12-31"),
        "2020": mdd_window(nav, idx, "2020-01-20", "2020-03-23"),
        "2022": mdd_window(nav, idx, "2022-01-01", "2022-10-31"),
        "2024": mdd_window(nav, idx, "2024-05-01", "2024-09-30"),
    }


def simulate_fixed(r, w):
    """日度再平衡到固定权重(月度再平衡差异 <0.1pp, 忽略)。"""
    pr = (r.values @ w)
    nav = np.cumprod(1.0 + pr)
    return nav


def rolling_weights(r, scheme, target=None):
    """月度再平衡权重时间序列(用截至月末的滚动 250d 数据, 无前视)。"""
    idx = r.index
    ret = r.values
    month_end = r.index.to_period("M") != r.index.to_period("M").shift(-1)
    W = np.zeros_like(ret)
    w_cur = np.ones(ret.shape[1]) / ret.shape[1]
    for i in range(len(idx)):
        if month_end[i] and i >= 250:
            hist = ret[i - 249:i + 1]
            vol = hist.std(axis=0).clip(min=1e-6)
            inv = 1.0 / vol
            w = inv / inv.sum()
            if scheme == "targetvol":
                cov = np.cov(hist.T)
                pvol = np.sqrt(w @ cov @ w)
                scale = min(1.0, target / pvol) if pvol > 1e-9 else 1.0
                w = w * scale
                w = np.r_[w, [0.0]]  # 余现金
            w_cur = w[: ret.shape[1]]
        W[i] = w_cur
    return W


def nav_from_weights(r, W):
    pr = (r.values * W).sum(axis=1)
    return np.cumprod(1.0 + pr)


def main():
    r = load_returns()
    idx = r.index
    print(f"窗口 {idx[0].date()} ~ {idx[-1].date()}  {len(idx)} 交易日\n")

    print("== 单资产统计 (2018-01 起) ==")
    print(f"{'资产':8s} {'年化':>7s} {'波动':>7s} {'夏普':>6s} {'全期MDD':>8s} | "
          f"{'2018':>7s} {'2020':>7s} {'2022':>7s} {'2024':>7s}")
    for col in r.columns:
        nav = np.cumprod(1.0 + r[col].values)
        a, v, s, m = metrics(nav, idx)
        c = crash_mdds(nav, idx)
        print(f"{col:8s} {a:7.2%} {v:7.2%} {s:6.2f} {m:8.2%} | "
              f"{c['2018']:7.2%} {c['2020']:7.2%} {c['2022']:7.2%} {c['2024']:7.2%}")

    print("\n== 相关系数 (日收益) ==")
    print(r.corr().round(3).to_string())

    print("\n== 固定方案 ==")
    schemes = {
        "等权 40/20/20/20": np.array([0.40, 0.20, 0.20, 0.20]),
        "等权 25/25/25/25": np.array([0.25, 0.25, 0.25, 0.25]),
        "红利50 国债30 金10 标10": np.array([0.50, 0.30, 0.10, 0.10]),
        "红利30 国债50 金10 标10": np.array([0.30, 0.50, 0.10, 0.10]),
    }
    for name, w in schemes.items():
        nav = simulate_fixed(r, w)
        a, v, s, m = metrics(nav, idx)
        c = crash_mdds(nav, idx)
        flag = "✓高稳" if (m < 0.15 and a >= 0.08) else ""
        print(f"{name:26s} 年化{a:6.2%} 波动{v:6.2%} 夏普{s:5.2f} MDD{m:7.2%} | "
              f"18:{c['2018']:6.2%} 20:{c['2020']:6.2%} 22:{c['2022']:6.2%} 24:{c['2024']:6.2%}  {flag}")

    print("\n== 逆波动率 / 目标波动率 (月度再平衡) ==")
    for scheme, kw in [("逆波动率(风险平价)", {}),
                       ("目标波动率 6%", {"target": 0.06}),
                       ("目标波动率 8%", {"target": 0.08})]:
        W = rolling_weights(r, "targetvol" if "目标" in scheme else "invvol", **kw)
        nav = nav_from_weights(r, W)
        a, v, s, m = metrics(nav, idx)
        c = crash_mdds(nav, idx)
        flag = "✓高稳" if (m < 0.15 and a >= 0.08) else ""
        # 平均权重
        avg_w = W.mean(axis=0)
        wlab = "/".join(f"{x:.0%}" for x in avg_w)
        print(f"{scheme:14s} [{wlab}] 年化{a:6.2%} 波动{v:6.2%} 夏普{s:5.2f} MDD{m:7.2%} | "
              f"18:{c['2018']:6.2%} 20:{c['2020']:6.2%} 22:{c['2022']:6.2%} 24:{c['2024']:6.2%}  {flag}")

    print("\n== 网格扫描: 是否存在 MDD<15% 且 年化>=8% ==")
    R = r.values
    results = []
    for w1 in np.arange(0.10, 0.85, 0.10):
        for w2 in np.arange(0.0, 1.0 - w1 + 1e-9, 0.05):
            w3 = (1.0 - w1 - w2) / 2.0
            w4 = w3
            w = np.array([w1, w2, w3, w4])
            pr = R @ w
            nav = np.cumprod(1.0 + pr)
            a, v, s, m = metrics(nav, idx)
            results.append((a, m, s, w))
    success = [x for x in results if x[1] < 0.15 and x[0] >= 0.08]
    print(f"总组合 {len(results)} 个, 命中「MDD<15% 且 年化>=8%」的: {len(success)} 个")
    if success:
        best = max(success, key=lambda x: x[0])
        print(f"最佳命中: 红利{best[3][0]:.0%} 国债{best[3][1]:.0%} 金{best[3][2]:.0%} 标{best[3][3]:.0%} "
              f"→ 年化{best[0]:.2%} 夏普{best[2]:.2f} MDD{best[1]:.2%}")
    # 对每个年化桶找最小 MDD(效率前沿)
    print("\n效率前沿(网格内): 年化桶 → 最小MDD")
    for lo, hi in [(0.03, 0.04), (0.04, 0.05), (0.05, 0.06), (0.06, 0.07),
                   (0.07, 0.08), (0.08, 0.09), (0.09, 1.0)]:
        band = [x for x in results if lo <= x[0] < hi]
        if band:
            bm = min(band, key=lambda x: x[1])
            print(f"  年化 {lo:.0%}~{hi:.0%}: 最小MDD {bm[1]:.2%} (红利{bm[3][0]:.0%} 国债{bm[3][1]:.0%} "
                  f"金{bm[3][2]:.0%} 标{bm[3][3]:.0%}, 年化{bm[0]:.2%})")
    print("\n== 判定 ==")
    if success:
        print("存在组合同时满足 MDD<15% 且 年化>=8% —— 高稳命题可复活。")
    else:
        print("网格内无一组合同时满足 MDD<15% 且 年化>=8% —— 纯 beta 多资产高稳命题在 2018-2026 不成立。")


if __name__ == "__main__":
    main()
