"""09-07 观察真实因子的 PBO(CPCV 过拟合概率) 分布 —— 校准未来是否把 PBO 升硬闸。

动机: backtest_overfit.pbo_single 是软信号(observe-first)。要决定 PBO 门槛/是否升硬闸, 得先看
它在真实因子上的分布 —— 已知全死/边缘的因子, PBO 是否均匀地高(→ 无增量) 还是有区分度
(→ 能把「死于过拟合」和「死于覆盖/regime」分开, 则值得升硬闸)。

关键: 直接调 _backtest_series 拿逐日净超额序列, 不调 backtest() —— 避免 _increment_trial_count
把「观察」污染进 DSR 累计搜索 T(纯观察不该计入试验数)。

用法:
  python scripts/pbo_distribution.py
"""
from __future__ import annotations

import json
import sys
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester
from src.agent import factor_library as fl
from src.agent import backtest_overfit as bo

# 代表性子集: 3 活因子(不同死因) + 9 死因子(跨动量/价值/成长/质量/技术/资金流/分析师/事件家族)
OBSERVE = [
    ("size", "low", 20),          # NW-t 翻号(自相关夸大) → 预期高 PBO
    ("analyst_upside", "high", 20),  # regime sign_flip → 预期高 PBO
    ("dt_inst_net", "high", 20),  # 稀疏事件, 覆盖<20% → n 小, PBO 可能 None
    ("ret", "high", 20),          # 动量, 经典死
    ("pe_ttm", "low", 20),        # 价值
    ("pb", "low", 20),
    ("revenue_growth", "high", 20),
    ("roe", "high", 20),
    ("gap", "low", 20),           # 低开=落刀非反转
    ("main_net_flow", "high", 20),
    ("analyst_rating", "low", 20),
    ("insider_net", "high", 20),
]

JSONL = "scripts/_pbo_distribution.jsonl"


def _f(v, nd=4):
    return "NA" if v is None else round(float(v), nd)


def one(bt, df, factor, direction, h):
    since = fl.FACTORS[factor]["available_since"]
    fv = fl.compute_factor(df, factor, None)
    r, raw, audit, contract = bt._backtest_series(df, fv, since, direction, 0.10, h)
    if len(r) == 0:
        return {"factor": factor, "direction": direction, "h": h, "error": "无样本"}
    net = r["excess_net"].values if "excess_net" in r else r["excess"].values
    ov = bo.pbo_single(net)
    sm = FactorBacktester._summ(r, lags=h)
    return {
        "factor": factor, "direction": direction, "h": h,
        "net_per_horizon": _f(sm.get("excess_net_per_horizon"), 6),
        "net_t_nw": _f(sm.get("excess_net_t"), 2),
        "net_t_naive": _f(sm.get("excess_net_t_naive"), 2),
        "n_dates": sm.get("n_dates"),
        "n_eff": sm.get("n_eff"),
        "coverage": _f(sm.get("coverage"), 3),
        "pbo": None if ov is None else ov["pbo"],
        "pbo_n_paths": None if ov is None else ov["n_paths"],
        "oos_pos_frac": None if ov is None else ov["oos_pos_frac"],
    }


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    df = bt._data()["df"]
    print(f"== 数据载入 {time.time()-t0:.0f}s | 行 {len(df)} "
          f"{df['date'].min()} ~ {df['date'].max()} ==", flush=True)

    print(f"{'factor':15s} {'dir':4s} {'h':>2s} {'净超额':>9s} {'net_t_nw':>8s} "
          f"{'net_t_naive':>10s} {'n':>4s} {'n_eff':>5s} {'覆盖':>6s} {'PBO':>5s} "
          f"{'路径':>4s} {'OOS正率':>6s}", flush=True)

    rows = []
    for factor, direction, h in OBSERVE:
        try:
            r = one(bt, df, factor, direction, h)
        except Exception as e:
            r = {"factor": factor, "direction": direction, "h": h,
                 "error": f"{type(e).__name__}: {e}"}
            print(f"{factor:15s} 异常 {type(e).__name__}: {e}", flush=True)
            rows.append(r)
            continue
        rows.append(r)
        print(f"{factor:15s} {direction:4s} {h:>2d} {_f(r.get('net_per_horizon'),6):>9} "
              f"{_f(r.get('net_t_nw'),2):>8} {_f(r.get('net_t_naive'),2):>10} "
              f"{r.get('n_dates') or 'NA':>4} {r.get('n_eff') or 'NA':>5} "
              f"{_f(r.get('coverage'),3):>6} {_f(r.get('pbo'),3):>5} "
              f"{r.get('pbo_n_paths') or 'NA':>4} {_f(r.get('oos_pos_frac'),3):>6}", flush=True)

    with open(JSONL, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # 汇总分布
    pbos = [r["pbo"] for r in rows if isinstance(r.get("pbo"), (int, float))]
    if pbos:
        pbos_sorted = sorted(pbos)
        n = len(pbos)
        print(f"\n== PBO 分布(n={n}) ==", flush=True)
        print(f"  min={pbos_sorted[0]}  q25={pbos_sorted[n//4]}  "
              f"median={pbos_sorted[n//2]}  q75={pbos_sorted[3*n//4]}  max={pbos_sorted[-1]}", flush=True)
        hi = [r["factor"] for r in rows if isinstance(r.get("pbo"), (int, float)) and r["pbo"] > 0.5]
        print(f"  PBO>0.5(过拟合嫌疑): {hi}", flush=True)
    print(f"\n结果落 {JSONL} | 耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
