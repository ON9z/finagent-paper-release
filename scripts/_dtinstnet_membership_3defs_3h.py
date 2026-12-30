"""#312 收口: dt_inst_net 三口径 × 三horizon 会员效应完整对比(供 superseding 证据)。

三口径(均不冻结):
  1. notna() = 龙虎榜可见性(任何机构活动, 净买OR净卖)
  2. >0      = 机构净买入(inst_net>0)
  3. <0      = 机构净卖出(inst_net<0)

每口径: 会员效应(该子集 vs 其余) h∈{5,10,20} + NW-t + 慢漂移签名 + 经济意义(年化改善)。

慢漂移签名 = h5≤0 且 h10≤0 且 h20≤0 且 |h5|≤|h10|≤|h20|。
经济意义 = 覆盖 × |h20会员效应| × (244/20) 年化。

用法: python scripts/_dtinstnet_membership_3defs_3h.py  (前台, 数据加载~5min)
"""
from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester, _add_calendar_aligned_forward, _sellable_exit_close
from src.agent import factor_library as fl


def nw_t(x: np.ndarray):
    """返回 (mean, std, rho_1, VIF, N_eff, t_naive, t_nw)"""
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 30:
        return None
    mu = x.mean()
    sd = x.std(ddof=1)
    xc = x - mu
    rho = []
    for k in range(1, 21):
        den = np.sum(xc**2)
        rho.append(np.sum(xc[k:] * xc[:-k]) / den if den else 0.0)
    rho = np.array(rho)
    L = 20
    w = 1.0 - np.arange(1, L + 1) / (L + 1)
    VIF = 1.0 + 2.0 * np.sum(w * rho)
    n_eff = n / VIF
    t_naive = mu / (sd / np.sqrt(n))
    t_nw = mu / (sd / np.sqrt(n_eff))
    return dict(n=n, mu=mu, sd=sd, rho1=rho[0], VIF=VIF, n_eff=n_eff, t_naive=t_naive, t_nw=t_nw)


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    data = bt._data()
    df = data["df"].copy()
    print(f"[load] {len(df)} 行, {time.time()-t0:.0f}s", flush=True)

    since = fl.FACTORS["dt_inst_net"]["available_since"]
    df = df[df["date"] >= since].copy()
    dt_inst = fl.compute_factor(df, "dt_inst_net", {"days": 10})
    df["dt_inst"] = dt_inst.values

    defs = [
        ("notna() 可见性", df["dt_inst"].notna()),
        (">0 净买入", df["dt_inst"] > 0),
        ("<0 净卖出", df["dt_inst"] < 0),
    ]

    print("\n== 覆盖分布 ==")
    for name, mask in defs:
        cov = mask.groupby(df["date"]).mean()
        print(f"  {name:16s} 均值={cov.mean()*100:.2f}%  中位={cov.median()*100:.2f}%  "
              f"p5={cov.quantile(0.05)*100:.2f}%  p95={cov.quantile(0.95)*100:.2f}%")

    # 每口径 × 每 horizon 会员效应
    results = {}
    for name, mask in defs:
        results[name] = {}
        for h in (5, 10, 20):
            d = _add_calendar_aligned_forward(df, h, 1)
            d["fwd_close"] = _sellable_exit_close(d, h)
            d["fwd_ret"] = d["fwd_close"] / d["entry_open"] - 1.0
            active = mask.reindex(d.index) if len(mask) != len(d) else mask
            # mask 基于 df 的 dt_inst, 与 d 同长度同索引(都从 df 派生), 直接对齐
            ga = d[active].groupby("date")["fwd_ret"].mean()
            gi = d[~active].groupby("date")["fwd_ret"].mean()
            diff = (ga - gi).dropna()
            s = nw_t(diff.values)
            results[name][h] = s

    print("\n== 三口径 × 三horizon 会员效应(活跃 − 其余) ==")
    print(f"{'口径':16s} {'h5 会员效应':>12s} {'h10':>10s} {'h20':>10s} "
          f"{'NW-t(h5)':>10s} {'NW-t(h10)':>10s} {'NW-t(h20)':>10s} {'慢漂移':>6s}")
    for name, _ in defs:
        r = results[name]
        m5 = r[5]["mu"] * 100
        m10 = r[10]["mu"] * 100
        m20 = r[20]["mu"] * 100
        t5 = r[5]["t_nw"]
        t10 = r[10]["t_nw"]
        t20 = r[20]["t_nw"]
        # 慢漂移: h5≤0 且 |h5|≤|h10|≤|h20|
        slow = (m5 <= 0 and abs(m5) <= abs(m10) <= abs(m20))
        print(f"{name:16s} {m5:+10.3f}% {m10:+10.3f}% {m20:+10.3f}% "
              f"{t5:>10.2f} {t10:>10.2f} {t20:>10.2f} {'✓' if slow else '✗'}")

    print("\n== 经济意义(h20 年化改善, 粗) ==")
    for name, mask in defs:
        cov = mask.groupby(df["date"]).mean().mean()
        m20 = results[name][20]["mu"]
        ann = cov * abs(m20) * (244 / 20) * 100
        print(f"  {name:16s} 覆盖{cov*100:.2f}% × |{m20*100:.2f}%| × 12.2 = {ann:+.2f}%/年")

    print(f"\n[done] {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
