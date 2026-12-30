"""P0 因子族合成层: 同族多代理等权合成 → 走全闸门 → 对比「家族得分 vs 最强单代理」。

背景: FinAgent 32 因子覆盖 7 维度, 但全是单代理各自回测, 从未做过「维度→因子族→合成得分」。
本脚本补这一层: 把同族代理按方向统一后等权合成一个通用因子得分, 再过 backtest_generated
全闸门(零新造), 关键测度 = 家族得分 vs 最强单代理的 net/t/DSR, 而非「更平滑」。

合成规则(对应框架「方向统一→去极值→标准化→中性化→加权」, 中性化交给 backtest_generated 内部):
  1. 每个代理 compute_factor → 当日横截面 z-score;
  2. 方向统一: 代理 direction == 族 direction → +z, 否则 -z;
  3. 等权平均(逐行 NaN-aware, 忽略缺失代理);
  4. 家族得分 → backtest_generated(direction=族方向)。

诚实边界:
  - 用等权, 不用 IC 加权/PCA/ML(ML 已证伪 [[finagent-ml-no-alpha-conclusion-20260828]])。
  - 合成只能降噪, 不能造 alpha; 若单代理 IC≈0, 合成只得到「更平滑的零 alpha」, 净闸门会拦。
  - value_core(pe+pb) 全历史恒定构成; value_full 加入 ps_ttm/pcf_ncf(2025-08 起才有) 构成漂移, 单列。

运行: python -m scripts.backtest_factor_families
"""
from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from src.agent import factor_library as fl
from src.agent.factor_backtester import FactorBacktester

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2018-01-01"
SELECTION = 0.10
HORIZON = 5
OUT = os.path.join(os.path.dirname(__file__), "..", "generated_factors",
                  "factor_families_result.json")

# 族: 方向统一目标 + 代理清单(方向来自 factor_direction 单一事实源)
FAMILIES = {
    "value_core": {"direction": "low", "proxies": ["pe_ttm", "pb"]},
    "value_full": {"direction": "low", "proxies": ["pe_ttm", "pb", "ps_ttm", "pcf_ncf"]},
    "quality":    {"direction": "high", "proxies": ["roe", "roa", "net_margin",
                                                     "revenue_growth", "profit_growth",
                                                     "debt_to_asset"]},
    "lowvol":     {"direction": "high", "proxies": ["ret_vol", "vol_ratio"]},
}


def _cs_zscore(s: pd.Series, df: pd.DataFrame) -> pd.Series:
    """当日横截面 z-score, 保留 df.index(无跨日泄露)。"""
    s = s.reindex(df.index)
    tmp = pd.DataFrame({"date": df["date"].values, "v": np.asarray(s, dtype=float)},
                       index=df.index)
    mu = tmp.groupby("date")["v"].transform("mean")
    sd = tmp.groupby("date")["v"].transform("std")
    return (tmp["v"] - mu) / sd


def _pick(res: dict) -> tuple:
    test = res.get("test") or {}
    full = res.get("full") or {}
    v = res.get("verdict") or {}
    return (test.get("excess_t"), test.get("excess_net_per_horizon"),
            full.get("coverage"), v.get("dsr"), v.get("verdict"))


def _fmt(x):
    return "—" if x is None else f"{x:+.4f}"


def main() -> int:
    t0 = time.time()
    bt = FactorBacktester(DB)
    df = bt._data()["df"]
    print(f"[family] df shape={df.shape} 用时 {time.time() - t0:.0f}s", flush=True)

    rows = []
    for fam, cfg in FAMILIES.items():
        fam_dir = cfg["direction"]
        proxies = cfg["proxies"]
        print(f"\n=== 族 {fam} (direction={fam_dir}, 代理={proxies}) ===", flush=True)

        # 1. 单代理各自回测(规范路径 backtest, 用 factor_direction 单一事实源)
        single = {}
        for p in proxies:
            pd_ = fl.factor_direction(p)
            res = bt.backtest(p, direction=pd_, selection=SELECTION,
                              horizon=HORIZON, available_since=SINCE)
            t, net, cov, dsr, verdict = _pick(res)
            single[p] = {"t": t, "net": net, "cov": cov, "dsr": dsr,
                         "verdict": verdict, "direction": pd_}
            print(f"  [单代理] {p:16s}({pd_}) t={_fmt(t)} net={_fmt(net)} "
                  f"cov={_fmt(cov)} dsr={_fmt(dsr)} verdict={verdict}", flush=True)

        # 2. 合成家族得分: 方向统一 + 等权平均
        contribs = []
        na = {}
        for p in proxies:
            fv = fl.compute_factor(df, p)
            z = _cs_zscore(fv, df)
            sign = 1 if fl.factor_direction(p) == fam_dir else -1
            contribs.append(sign * z)
            na[p] = float(z.isna().mean())
        zmat = pd.concat(contribs, axis=1)
        fam_score = zmat.mean(axis=1, skipna=True)

        res = bt.backtest_generated(fam_score, f"family_{fam}", SINCE,
                                    direction=fam_dir, selection=SELECTION,
                                    horizon=HORIZON)
        t, net, cov, dsr, verdict = _pick(res)
        best = max(single.values(), key=lambda x: (x["net"] or -1e9))
        best_name = max(single, key=lambda k: (single[k]["net"] or -1e9))
        print(f"  [家族] {fam:16s}     t={_fmt(t)} net={_fmt(net)} "
              f"cov={_fmt(cov)} dsr={_fmt(dsr)} verdict={verdict}", flush=True)
        print(f"  [对比] 最强单代理 {best_name}(net={_fmt(best['net'])}) "
              f"vs 家族(net={_fmt(net)}) → 家族净增量={_fmt((net or 0) - (best['net'] or 0))}",
              flush=True)

        rows.append({
            "family": fam, "direction": fam_dir, "proxies": proxies,
            "proxy_na_frac": na,
            "single": single,
            "family_result": {"t": t, "net": net, "cov": cov, "dsr": dsr, "verdict": verdict},
            "best_single": {"name": best_name, "net": best["net"]},
            "net_increment": (net or 0.0) - (best["net"] or 0.0),
        })
        del zmat, fam_score

    print("\n=== 因子族合成 汇总 ===", flush=True)
    for r in rows:
        fam = r["family_result"]
        b = r["best_single"]
        print(f"{r['family']:12s} 家族net={_fmt(fam['net'])} (verdict={fam['verdict']}) "
              f"| 最强单代理 {b['name']} net={_fmt(b['net'])} "
              f"| 家族净增量={_fmt(r['net_increment'])}", flush=True)

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"since": SINCE, "selection": SELECTION, "horizon": HORIZON,
                   "rows": rows}, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n结果 → {OUT} 总用时 {time.time() - t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
