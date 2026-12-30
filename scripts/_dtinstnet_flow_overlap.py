"""#312 预注册前置闸门: dt_inst_net 与资金流追高(main_net_flow_10) 的回避集重叠率。

用户拍板: 预注册 #PR-002 = dt_inst_net 负向回避(选项4)。哈希前先算重叠率:
  >50% → 与 #PR-001 测同一回避闸(冗余);  <20% → 独立维度(值得单独预注册)。

同时量化一个口径缺陷: dt_inst_net 是稀疏因子(覆盖~4%), 「Top20%」有两个歧义口径:
  (a) 顶 20% of 活跃子集 = ~0.8% 市场;  (b) 顶 20% of 全宇宙 = 活跃子集 + 零值并列(病态)。
本脚本报:
  1. dt_inst_net 逐日覆盖分布(确认稀疏度)
  2. 回避集三种口径与 flow 顶20% 的重叠率(|A∩B|/|A|、|A∩B|/|B|、Jaccard 三方向)
  3. 会员效应(活跃子集 vs 全宇宙 未来 h=20 收益), 供判据(c)选口径

用法: python scripts/_dtinstnet_flow_overlap.py  (前台, 数据加载~5min)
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


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    data = bt._data()
    df = data["df"].copy()
    print(f"[load] {len(df)} 行, {time.time()-t0:.0f}s", flush=True)

    since = fl.FACTORS["dt_inst_net"]["available_since"]
    df = df[df["date"] >= since].copy()

    dt_inst = fl.compute_factor(df, "dt_inst_net", {"days": 10})
    flow = fl.compute_factor(df, "main_net_flow", {"days": 10})
    df["dt_inst"] = dt_inst.values
    df["flow"] = flow.values

    # 会员效应: 未来 h=20 收益 (复用 backtester 的 PIT forward)
    h = 20
    df = _add_calendar_aligned_forward(df, h, 1)
    df["fwd_close"] = _sellable_exit_close(df, h)
    df["fwd_ret"] = df["fwd_close"] / df["entry_open"] - 1.0

    rows = []
    for d, g in df.groupby("date", sort=False):
        if len(g) < 30:
            continue
        dt_active = g["dt_inst"].notna()
        flow_ok = g["flow"].notna()
        n_active = int(dt_active.sum())
        n_flow = int(flow_ok.sum())
        n_uni = len(g)
        if n_active < 5 or n_flow < 5:
            continue

        # 回避集 A 三种口径
        A_active = set(g.index[dt_active])                       # 全部活跃子集(~4%)
        A_top20_active = set(g.index[dt_active & (g["dt_inst"].rank(pct=True, method="first") >= 0.8)])  # 顶20% of 活跃
        # 回避集 B: flow 顶20% (稠密)
        B_top20 = set(g.index[flow_ok & (g["flow"].rank(pct=True, method="first") >= 0.8)])

        def jac(a, b):
            u = len(a | b)
            return (len(a & b) / u) if u else 0.0

        # 增量检验: 活跃子集拆「∩flow顶20」(重叠) vs「\flow顶20」(不重叠)
        A_overlap = A_active & B_top20          # 既是机构活跃又是 flow 顶20
        A_nonoverlap = A_active - B_top20       # 机构活跃但非 flow 顶20 (独立部分)
        rows.append({
            "date": d,
            "cov_dt": n_active / n_uni,
            "n_active": n_active,
            # 重叠: dt 活跃 vs flow 顶20
            "inter_actB": len(A_active & B_top20) / max(len(A_active), 1),
            "inter_top20actB": len(A_top20_active & B_top20) / max(len(A_top20_active), 1),
            "jaccard_actB": jac(A_active, B_top20),
            # 会员效应 h=20
            "ret_active": g.loc[dt_active, "fwd_ret"].mean(),
            "ret_inactive": g.loc[~dt_active, "fwd_ret"].mean(),
            "ret_uni": g["fwd_ret"].mean(),
            "ret_flow_top20": g.loc[list(B_top20), "fwd_ret"].mean(),
            # 增量检验 h=20 (独立部分是否也带负 alpha)
            "ret_active_overlap": g.loc[list(A_overlap), "fwd_ret"].mean() if A_overlap else np.nan,
            "ret_active_nonoverlap": g.loc[list(A_nonoverlap), "fwd_ret"].mean() if A_nonoverlap else np.nan,
            "n_overlap": len(A_overlap),
            "n_nonoverlap": len(A_nonoverlap),
        })

    r = pd.DataFrame(rows)
    if len(r) == 0:
        print("无样本"); return
    print(f"\n== 逐日覆盖 dt_inst_net ==\n  均值={r['cov_dt'].mean():.4f}  中位={r['cov_dt'].median():.4f}  "
          f"p5={r['cov_dt'].quantile(0.05):.4f}  p95={r['cov_dt'].quantile(0.95):.4f}")
    print(f"\n== 回避集重叠 (dt_inst_net vs flow顶20%) ==\n"
          f"  |活跃∩flow顶20|/|活跃|      = {r['inter_actB'].mean():.3f}  (std {r['inter_actB'].std():.3f})\n"
          f"  |顶20%活跃∩flow顶20|/|顶20%活跃| = {r['inter_top20actB'].mean():.3f}\n"
          f"  Jaccard(活跃, flow顶20)     = {r['jaccard_actB'].mean():.3f}")
    print(f"\n== 会员效应 h=20 (未来20日平均收益, 每日横截面均值) ==\n"
          f"  活跃子集   = {r['ret_active'].mean()*100:+.3f}%/期\n"
          f"  非活跃子集 = {r['ret_inactive'].mean()*100:+.3f}%/期\n"
          f"  全宇宙     = {r['ret_uni'].mean()*100:+.3f}%/期\n"
          f"  flow顶20%  = {r['ret_flow_top20'].mean()*100:+.3f}%/期")
    # 活跃子集 vs 非活跃的日频配对差 (t 近似)
    diff = r["ret_active"] - r["ret_inactive"]
    print(f"\n  活跃-非活跃 日均差 = {diff.mean()*100:+.3f}%  (日频 std {diff.std()*100:.3f}, n={len(diff)})")

    # 增量检验: 不重叠部分是否独立带负 alpha
    rv = r.dropna(subset=["ret_active_overlap", "ret_active_nonoverlap"])
    ov = rv["ret_active_overlap"] - rv["ret_inactive"]
    nv = rv["ret_active_nonoverlap"] - rv["ret_inactive"]
    print(f"\n== 增量检验 (vs 非活跃, h=20) ==\n"
          f"  活跃∩flow顶20  超额 = {ov.mean()*100:+.3f}%/期  (std {ov.std()*100:.3f}, n={len(ov)})\n"
          f"  活跃\\flow顶20  超额 = {nv.mean()*100:+.3f}%/期  (std {nv.std()*100:.3f}, n={len(nv)})\n"
          f"  → 不重叠部分 独立负alpha {'存在' if nv.mean() < 0 else '不存在(负alpha全来自flow重叠部分)'}")

    r.to_csv("scripts/_dtinstnet_flow_overlap.csv", index=False)
    print(f"\n[写] scripts/_dtinstnet_flow_overlap.csv  ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
