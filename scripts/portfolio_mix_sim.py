"""组合层模拟(缺陷5): 30% analyst_upside top20 + 50% 红利低波 + 20% 现金 vs 纯防御。

两条腿都在月度频率(月末调仓 → 下一月收益, close-to-close 口径, 同 backtest_dividend_lowvol), 对齐到
共同月份区间(红利低波 daily_basic_monthly 2018+, 分析师 2016+, 取交集 2018+):
  - 红利低波腿: combo = z(股息dv_ttm) - z(波动vol60d), top10% decile 等权(防御底仓, 无成本,
    匹配既有 Sharpe0.62 基线)。
  - analyst腿: analyst_upside top-N 等权, 零售往返成本 0.2%(纯费用无流动性冲击, 同 retail 脚本)。
  - 现金腿: 月 0.16%(≈年 1.9% 逆回购/货基, 现金管理 ¥9517/年)。

诚实标注: 红利低波腿无成本(对防御腿略慷慨, 结论偏保守), analyst 腿扣 0.2%; 两腿均 close-to-close
(无 entry_lag, 同 backtest_dividend_lowvol 既有口径)。生产红利低波底仓是沪5+深3 8只 selector(更集中,
idio 风险更高), 这里用 decile 代理是「防御腿的上限」——若连上限都跑不赢, 结论更强。

用法: python scripts/portfolio_mix_sim.py
"""
import sys
import time
import sqlite3

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, r"C:/Users/<USER>\finagent")

import numpy as np
import pandas as pd
from src.agent.factor_backtester import FactorBacktester
import src.agent.factor_library as fl

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
CASH_MONTH = 0.0016    # 年 ~1.9% 逆回购/货基
RETAIL_COST = 0.002    # analyst 腿 零售往返成本(纯费用)


# ── 红利低波腿 (copy backtest_dividend_lowvol.py) ─────────────────────────
def load_div():
    c = sqlite3.connect(DB)
    dv = pd.read_sql_query(
        "SELECT ts_code, trade_date, dv_ttm, total_mv FROM daily_basic_monthly", c)
    dv["code"] = dv["ts_code"].str.split(".").str[0]
    px = pd.read_sql_query("SELECT code, date, close FROM stock_daily_qfq WHERE close>0", c)
    c.close()
    px = px[~px["code"].str.startswith(("5", "1"))]  # 剔 ETF/基金
    return dv, px


def div_monthly_series(dv, px):
    px = px.copy()
    px["ym"] = px["date"].str[:7]
    mclose = (px.groupby(["code", "ym"])["close"].last().reset_index()
              .sort_values(["code", "ym"]))
    mclose["fwd"] = mclose.groupby("code")["close"].shift(-1) / mclose["close"] - 1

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
    df = df.dropna(subset=["fwd"]).copy()

    df2 = df.dropna(subset=["dv_ttm", "vol"]).copy()
    df2["dv_z"] = df2.groupby("ym")["dv_ttm"].transform(lambda s: (s - s.mean()) / s.std())
    df2["vol_z"] = df2.groupby("ym")["vol"].transform(lambda s: (s - s.mean()) / s.std())
    df2["combo"] = df2["dv_z"] - df2["vol_z"]  # 高股息 + 低波

    out = []
    for ym, g in df2.groupby("ym"):
        if len(g) < 20:
            continue
        g = g.sort_values("combo")
        k = max(1, len(g) // 10)
        top = g.tail(k)["fwd"].mean()
        out.append({"ym": ym, "ret": top})
    return pd.DataFrame(out)


# ── analyst_upside 腿 (month-end frame, 一次加载) ──────────────────────────
def analyst_monthly_frame():
    bt = FactorBacktester(horizon=5)
    print("[analyst] 加载 _data() (11M 行, ~220s)...", flush=True)
    df = bt._data()["df"]
    SINCE = fl.FACTORS["analyst_upside"]["available_since"]
    df = df[df["date"] >= SINCE].copy()
    df["f"] = fl._analyst_upside(df).values
    df["ym"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m")
    d = df.sort_values(["code", "date"])
    me = (d.groupby(["code", "ym"])
           .agg(close=("close", "last"), f=("f", "last"), is_st=("is_st", "last"))
           .reset_index().sort_values(["code", "ym"]))
    me["fwd"] = me.groupby("code")["close"].shift(-1) / me["close"] - 1
    return me


def topN_series(me, N):
    me = me[~me["is_st"].fillna(False).astype(bool)].copy()
    out = []
    for ym, g in me.groupby("ym"):
        g = g[g["f"].notna() & g["fwd"].notna()]
        if len(g) < 30:
            continue
        top = g.nlargest(N, "f")
        out.append({"ym": ym, "ret": top["fwd"].mean() - RETAIL_COST})
    return pd.DataFrame(out)


# ── 统计 ───────────────────────────────────────────────────────────────────
def stats(s):
    s = s.dropna()
    if len(s) < 3 or s.std(ddof=1) == 0:
        return None
    ann_ret = (1 + s).prod() ** (12 / len(s)) - 1
    ann_vol = s.std(ddof=1) * np.sqrt(12)
    mdd = ((1 + s).cumprod() / (1 + s).cumprod().cummax() - 1).min()
    sharpe = s.mean() / s.std(ddof=1) * np.sqrt(12)
    return ann_ret, ann_vol, mdd, sharpe


def report(name, s):
    r = stats(s)
    if r is None:
        print(f"{name:30s} 无样本")
        return
    print(f"{name:30s} 年化 {r[0]:+7.2%}  波动 {r[1]:6.2%}  回撤 {r[2]:+7.1%}  Sharpe {r[3]:+6.2f}")


def main():
    t0 = time.time()
    dv, px = load_div()
    div = div_monthly_series(dv, px).rename(columns={"ret": "div"})
    print(f"[红利低波腿] {len(div)} 个月 ({div['ym'].min()}~{div['ym'].max()}) "
          f"耗时 {time.time()-t0:.0f}s", flush=True)

    me = analyst_monthly_frame()

    for N in (20, 50):
        an = topN_series(me, N).rename(columns={"ret": "an"})
        m = div.merge(an, on="ym", how="inner").sort_values("ym")
        m["cash"] = CASH_MONTH
        print(f"\n=== 组合模拟 (analyst top{N} 30% + 红利低波 50% + 现金 20%) "
              f"共同 {len(m)} 个月 {m['ym'].min()}~{m['ym'].max()} ===")
        report(f"纯防御 100%红利低波", m["div"])
        report("防御+现金 80/20", 0.8 * m["div"] + 0.2 * m["cash"])
        report(f"混合 30/50/20 (top{N})", 0.3 * m["an"] + 0.5 * m["div"] + 0.2 * m["cash"])
        report(f"混合 50/50 (top{N})", 0.5 * m["an"] + 0.5 * m["div"])
        report(f"  └ analyst top{N} 单腿", m["an"])
        report("  └ 红利低波 单腿", m["div"])
    print(f"\n总耗时 {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
