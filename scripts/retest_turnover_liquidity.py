"""降换手 + 短腿剔除 重测 (#271 FM 回归「信号真但成本/不对称吃掉」的下一步)。

针对 FM 里最强且「毛正净负」的两个因子:
  - idio_vol(low): FM IC -0.0966 最强, 但多空长腿(低波大盘票)只跟市场, alpha 在高波小票崩塌短腿。
  - amihud_illiq(high): 独立流动性溢价(正交 IC +0.0379), 付费来源=不流动性本身→成本吃掉。

测试用户清单第 5 步「降低换手(延长持有)+短腿剔除」能否让净超额活到净层:
  1. 降换手: horizon ∈ {5, 20, 40, 60}, 持有越久换手越低→成本摊薄。
  2. 短腿剔除: 排除「持续最不流动」的底部 20%(按个股中位日成交额), 把 amihud 多仓从
     「最贵不可交易的极端不流动尾」移到「次不流动但可交易」。
复用 run_researched_factors 的 compute 函数 + backtest_generated 全闸门(零新造)。

运行: python -m scripts.retest_turnover_liquidity
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from src.agent.factor_backtester import FactorBacktester

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2018-01-01"
HORIZONS = [5, 20, 40, 60]
SELECTION = 0.10
OUT = os.path.join(os.path.dirname(__file__), "..", "generated_factors", "retest_turnover_result.json")

# 只重测 FM 里最强的两个「毛正净负」因子
TARGETS = ["idio_vol", "amihud_illiq"]


def _load_compute():
    p = os.path.join(os.path.dirname(__file__), "run_researched_factors.py")
    spec = importlib.util.spec_from_file_location("run_researched_factors", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return {c["name"]: (c["compute"], c["direction"]) for c in m.CANDIDATES}


def main() -> int:
    t0 = time.time()
    fn_by_name = _load_compute()
    bt = FactorBacktester(DB)
    df = bt._data()["df"]
    print(f"[retest] df shape={df.shape} 用时 {time.time() - t0:.0f}s", flush=True)

    # 短腿剔除: 个股中位日成交额全样本 bottom 20% = 「持续最不流动」尾
    med_amt = df.groupby("code")["amount"].median()
    thr = float(med_amt.quantile(0.20))
    illiquid_codes = set(med_amt[med_amt < thr].index)
    print(f"[retest] 短腿剔除阈值(个股中位成交额 20% 分位)={thr:.0f}元, 剔除 {len(illiquid_codes)} 只",
          flush=True)

    rows = []
    for name in TARGETS:
        fn, direction = fn_by_name[name]
        fv = fn(df)
        fv = pd.Series(np.asarray(fv, dtype=float), index=df.index)
        print(f"[retest] {name}({direction}) NaN 占比 {fv.isna().mean():.1%}", flush=True)

        # 1. 降换手: horizon 扫描
        for h in HORIZONS:
            res = bt.backtest_generated(fv, name, SINCE, direction=direction,
                                        selection=SELECTION, horizon=h)
            test = res.get("test") or {}
            full = res.get("full") or {}
            v = res.get("verdict") or {}
            rows.append({
                "factor": name, "direction": direction, "horizon": h,
                "selection": SELECTION, "excl_illiquid": False,
                "test_t": test.get("excess_t"), "gross": test.get("excess_per_horizon"),
                "net": test.get("excess_net_per_horizon"),
                "cov": full.get("coverage"), "dsr": v.get("dsr"),
                "verdict": v.get("verdict"),
            })
            print(f"  [{name:14s} h={h:2d}] t={test.get('excess_t')} "
                  f"gross={test.get('excess_per_horizon')} net={test.get('excess_net_per_horizon')} "
                  f"cov={full.get('coverage')} dsr={v.get('dsr')} verdict={v.get('verdict')}",
                  flush=True)

        # 2. 短腿剔除(排除最不流动 20% 尾) @ h=40 代表档
        fv_excl = fv.copy()
        fv_excl[df["code"].isin(illiquid_codes)] = np.nan
        res = bt.backtest_generated(fv_excl, name, SINCE, direction=direction,
                                    selection=SELECTION, horizon=40)
        test = res.get("test") or {}
        full = res.get("full") or {}
        v = res.get("verdict") or {}
        rows.append({
            "factor": name, "direction": direction, "horizon": 40,
            "selection": SELECTION, "excl_illiquid": True,
            "test_t": test.get("excess_t"), "gross": test.get("excess_per_horizon"),
            "net": test.get("excess_net_per_horizon"),
            "cov": full.get("coverage"), "dsr": v.get("dsr"),
            "verdict": v.get("verdict"),
        })
        print(f"  [{name:14s} h=40 剔除尾] t={test.get('excess_t')} "
              f"gross={test.get('excess_per_horizon')} net={test.get('excess_net_per_horizon')} "
              f"cov={full.get('coverage')} verdict={v.get('verdict')}", flush=True)

        del fv, fv_excl

    print("\n=== 降换手 + 短腿剔除 重测汇总 ===", flush=True)
    hdr = f"{'factor':14s} {'h':>3s} {'剔尾':>4s} {'test_t':>7s} {'gross':>8s} {'net':>8s} {'cov':>6s} {'verdict':>8s}"
    print(hdr, flush=True)
    for r in rows:
        print(f"{r['factor']:14s} {r['horizon']:3d} {'Y' if r['excl_illiquid'] else '-':>4s} "
              f"{_f(r['test_t']):>7s} {_f(r['gross']):>8s} {_f(r['net']):>8s} "
              f"{_f(r['cov']):>6s} {str(r['verdict']):>8s}", flush=True)

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"since": SINCE, "selection": SELECTION,
                   "illiquid_thr": thr, "n_illiquid_excluded": len(illiquid_codes),
                   "rows": rows}, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n结果 → {OUT} 总用时 {time.time() - t0:.0f}s", flush=True)
    return 0


def _f(x):
    return "—" if x is None else f"{x:+.4f}"


if __name__ == "__main__":
    sys.exit(main())
