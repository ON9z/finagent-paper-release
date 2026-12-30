# -*- coding: utf-8 -*-
"""回答用户点2: 「动量单纯跑一定fail, 需加减/数学干预修饰」——用板块(申万L2)动量
作为逐股因子跑 factor_backtester 得 net 序列, 再叠加 param_tuner 全部 12 个干预,
看是否有任一干预能把死的原始信号翻正。守「放大器非发生器」定理, 关键看 keep 是否塌缩。

口径与 param_tuner._backtest_factor 完全一致:
  fv = 每只股票继承其 L2 行业的 20 日等权动量(rolling sum, 含当日)
  net = _backtest_series(direction=high, selection=0.10, h=20).excess_net
  w   = _weight(name, param)  (w∈[0,2], 从不为负)
"""
import sqlite3
import sys

import numpy as np
import pandas as pd


def main():

    sys.path.insert(0, ".")

    from src.agent.factor_backtester import FactorBacktester
    from src.agent import param_tuner as pt

    DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
    N, H = 20, 20

    bt = FactorBacktester(horizon=H)
    df = bt._data()["df"].copy()

    # code -> L2 行业
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")
    l2 = dict(c.execute(
        "SELECT code, industry_sw_l2 FROM stocks WHERE industry_sw_l2 IS NOT NULL AND industry_sw_l2 != ''").fetchall())
    c.close()
    df["l2"] = df["code"].map(l2)
    df = df[df["l2"].notna()].copy()

    # 行业日收益 = 等权成员 change_pct 均值; 行业 20 日动量; 逐股继承
    df["chg"] = df["change_pct"].where(df["change_pct"].between(-21, 21))
    ind_ret = df.groupby(["date", "l2"])["chg"].mean().rename("ind_ret").reset_index()
    ind_ret["mom"] = ind_ret.groupby("l2")["ind_ret"].transform(
        lambda s: s.rolling(N, min_periods=N).sum())
    df = df.merge(ind_ret[["date", "l2", "mom"]], on=["date", "l2"], how="left")
    fv = df["mom"]
    df = df.drop(columns=["l2", "chg"])

    r, raw, audit, contract = bt._backtest_series(df, fv, "2016-01-04", "high", 0.10, H,
                                                  neutralize=None)
    if len(r) == 0:
        print("无样本"); sys.exit(1)
    net = r["excess_net"].values
    dates = pd.to_datetime(r["date"])

    raw_mean = net.mean()
    print(f"=== 板块动量(L2) 原始 net 序列 ===")
    print(f"  n={len(net)}  mean={raw_mean:+.4%}  (每{H}日)  "
          f"累计={np.prod(1+net)-1:+.1%}", flush=True)

    market = pt._load_market()
    inp = pt._prep_inputs(net, dates, market)

    print(f"\n=== 12 干预扫描: 各自最优参数的 net / sharpe / keep ===")
    print(f"{'干预':<16}{'dim':<8}{'net':>10}{'sharpe':>9}{'t_nw':>8}{'keep':>7}")
    flipped = []
    for name, spec in pt.INTERVENTIONS.items():
        rows = pt._sweep_net(net, inp, name, H, n=9)
        # 取主指标最优的那一行
        primary, direction = spec["primary"], spec["dir"]
        best = None
        for x, m in rows:
            if not m or m[primary] is None:
                continue
            score = m[primary] if direction == "max" else -m[primary]
            if best is None or score > best[0]:
                best = (score, x, m)
        if best is None:
            print(f"{name:<16}{spec['dim']:<8}{'no_data':>10}")
            continue
        x, m = best[1], best[2]
        flag = "  <-- 翻正" if (m["net"] or 0) > 0 else ""
        print(f"{name:<16}{spec['dim']:<8}{m['net']:>+10.4%}{m['sharpe']:>9}{m['t_nw']:>8}"
              f"{m['keep']:>7}{flag}", flush=True)
        if (m["net"] or 0) > 0:
            flipped.append((name, x, m))

    print(f"\n=== 结论 ===")
    print(f"  原始 net mean = {raw_mean:+.4%} (死)")
    if not flipped:
        print("  12 干预无一翻正: 数学干预=放大器非发生器, 死信号翻不出α。")
    else:
        print(f"  {len(flipped)} 个干预翻正, 但看 keep 是否塌缩(择时追自己的噪声):")
        for name, x, m in flipped:
            print(f"    {name} param={x:.3f} net={m['net']:+.4%} keep={m['keep']} -> "
                  f"{'keep塌缩=退化, 非α' if m['keep'] < 0.5 else '需查'}")


if __name__ == "__main__":
    main()
