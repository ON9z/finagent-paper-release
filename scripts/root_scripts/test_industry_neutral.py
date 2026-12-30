"""行业中性化诊断 — 验证 revenue_growth 的 PASS 是纯个股 alpha 还是行业 tilt。

方法(标准行业中性, Barra 式): 把因子值在每个 (日期, 申万一级行业) 内 demean,
即 f_neutral = f - mean(f | 同日同行业)。这会消掉「高增长行业整体偏高」的跨行业水平差,
只保留行业内相对强弱。然后照常用横截面 rank 选 top 10%, 对比 raw 版。

三个口径(同一回测框架, T+1 入场/涨停剔除/train-test):
  1. raw_all       原始因子, 全宇宙(含「待分类」)
  2. raw_classified 原始因子, 仅已分类股票(与 neutral 同宇宙, 控制变量)
  3. neutral        行业 demean 后因子, 仅已分类股票(核心测试)

若 neutral 的 test 超额/ t 值塌掉(接近 raw_all 的水平), 说明 revenue_growth 的 alpha
主要是行业 tilt(买电子/电力设备), 不是选股; 若仍稳健, 则是真个股信号。
"""
import sys
import sqlite3

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np
import pandas as pd

from src.agent.factor_backtester import FactorBacktester, DB
from src.agent import factor_library as fl


def demean_within_industry(df: pd.DataFrame, fv: pd.Series) -> pd.Series:
    """按 (date, industry) 对因子值 demean, 保留 df.index 对齐。"""
    tmp = pd.DataFrame({"date": df["date"].values, "ind": df["industry"].values,
                        "v": fv.values}, index=df.index)
    m = tmp.groupby(["date", "ind"])["v"].transform("mean")
    return pd.Series((tmp["v"] - m).values, index=df.index)


def run(bt, df, fv, since, h, label):
    r, raw = bt._backtest_series(df, fv, since, "high", 0.10, h)
    if len(r) == 0:
        return None
    res = bt._finalize(r, raw, {"factor": label, "horizon_days": h})
    te = res.get("test", {})
    return {
        "label": label, "h": h,
        "test_excess": te.get("excess_per_horizon"),
        "test_t": te.get("excess_t"),
        "train_excess": res.get("train", {}).get("excess_per_horizon"),
        "sfc": res.get("stability", {}).get("sign_consistent_frac"),
        "p_perm": res.get("p_value_permuted"),
        "n_dates": te.get("n_dates"),
    }


def industry_weights(df: pd.DataFrame, fv: pd.Series, since: str, h: int) -> pd.Series:
    """top 10% 组合在各行业里的平均权重(跨日平均), 量化行业 tilt。"""
    df = df.copy()
    df["f"] = fv.values
    df = df[df["date"] >= since].copy()
    from src.agent.factor_backtester import _add_calendar_aligned_forward, limit_pct
    df = _add_calendar_aligned_forward(df, h)
    df["fwd_ret"] = df["fwd_close"] / df["entry_open"] - 1.0
    lim = np.where(df["is_st"], 5.0, [limit_pct(cd, 0) for cd in df["code"]])
    df = df[df["fwd_ret"].notna() & (df["entry_chg"].fillna(0) < (lim - 0.3))].copy()
    counts = {}
    for d, g in df.groupby("date", sort=False):
        g = g[g["f"].notna()]
        if len(g) < 30:
            continue
        rk = g["f"].rank(pct=True)
        sel = g[rk >= 0.90]
        for ind, n in sel.groupby("industry").size().items():
            counts[ind] = counts.get(ind, 0) + n
    tot = sum(counts.values())
    return pd.Series({k: round(v / tot * 100, 2) for k, v in counts.items()}).sort_values(ascending=False)


def main():
    bt = FactorBacktester(horizon=5)
    df = bt._data()["df"].copy()

    c = sqlite3.connect(DB)
    ind = pd.read_sql_query("SELECT code, industry_sw_l1 FROM stocks", c)
    c.close()
    df = df.merge(ind, on="code", how="left")
    df["industry"] = df["industry_sw_l1"].fillna("待分类")

    since = fl.FACTORS["revenue_growth"]["available_since"]
    fv_all = fl.compute_factor(df, "revenue_growth")

    df_cls = df[df["industry"] != "待分类"].copy()
    fv_cls = fl.compute_factor(df_cls, "revenue_growth")
    fv_neutral = demean_within_industry(df_cls, fv_cls)

    print(f"since={since}  h=5/10/20  direction=high  selection=10%  (test=后40%时间)")
    print(f"universe: all={len(df['code'].unique())}只, classified={len(df_cls['code'].unique())}只, "
          f"待分类={len(df['code'].unique())-len(df_cls['code'].unique())}只")
    print()
    hdr = f"{'口径':<14}{'h':>3} | {'test超额':>10} | {'test t':>8} | {'train超额':>10} | {'sfc':>5} | {'置换p':>7} | {'n_dates':>7}"
    print(hdr)
    print("-" * len(hdr))
    for h in [5, 10, 20]:
        for label, d, fv in [("raw_all", df, fv_all),
                             ("raw_cls", df_cls, fv_cls),
                             ("neutral", df_cls, fv_neutral)]:
            r = run(bt, d, fv, since, h, label)
            if r is None:
                print(f"{label:<14}{h:>3} | 无样本")
                continue
            print(f"{r['label']:<14}{h:>3} | {r['test_excess']*100:>+9.3f}% | "
                  f"{r['test_t']:>+8.2f} | {r['train_excess']*100:>+9.3f}% | "
                  f"{r['sfc']:>5} | {r['p_perm']:>7} | {r['n_dates']:>7}")

    print()
    print("=== top10% 组合行业权重 top10 (跨日平均, h=20) ===")
    print(f"{'raw_all':<12}", dict(industry_weights(df, fv_all, since, 20).head(10).items()))
    print(f"{'neutral':<12}", dict(industry_weights(df_cls, fv_neutral, since, 20).head(10).items()))


if __name__ == "__main__":
    main()
