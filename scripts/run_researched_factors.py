"""把「全网地毯式 + 开发社区」研究产出的新因子想法喂回 backtest_generated 全闸门回测。

研究轨 record-only, 与 factor_generator 生成的因子同审判(复用 _backtest_series + _finalize + _verdict
全闸门: PBO/permutation/DSR去膨胀/覆盖/缺失机制/数据契约/NW-t)。产出只打印 verdict, 不落库不接线。

候选来自 2026-09-12 两路研究(中文量化社区地毯 + GitHub/qlib/worldquant 社区), 过滤掉 28 已死因子后
的共识新机制。这些是 agent 手写因果代码(非 LLM 生成), 故跳过沙箱/未来函数静态检测(手写代码按
无泄露铁律直接写因果), 只过 backtest_generated 全闸门。

运行(重活, 前台跑, 别后台 OOM):
  python -m scripts.run_researched_factors
  python -m scripts.run_researched_factors --since 2018-01-01 --selection 0.10
"""
from __future__ import annotations

import argparse
import gc
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from src.agent.factor_backtester import FactorBacktester


# ── 因子 compute: **单一实现处已迁到 `src/agent/factor_library.py`** ────────────
# 09-19 订正: 这 11 个因子的 compute 原先**定义在本脚本内** ⇒ 它们只被本脚本看得见,
# `compute_factor`/`factor_researcher`/`param_tuner`/闸门/登记簿全都够不着 ——
# 典型的「双实现」病灶(定义处一份、消费处各写一份)。现已迁进 factor_library 并**登记进
# `FACTORS`**, 本脚本改为 import, 保证全库只有一份定义。
#
# ⚠ 迁移时的两处行为**等价性**已核:
#   ① `_market_mean`: 本脚本原版签名 `(df, s)`, 库内既有版 `(s, df)` —— 只差参数序与
#      `np.asarray(s, dtype=float)` 转换, 语义等价 ⇒ **复用库内那个, 不新增第二份**。
#   ② `_roll_code` 原样迁入库内, 未改逻辑。
# ⚠ 副作用: 迁库后本脚本**不再需要** numpy/pandas 的因子计算部分(保留 import 供 main 用)。
from src.agent import factor_library as fl

# 别名映射: 保留脚本内 `CANDIDATES` 的可读性, **不复制任何实现**
f_max_ret_20 = fl._max_ret_20
f_idio_vol = fl._idio_vol
f_idio_skewness = fl._idio_skewness
f_amihud_illiq = fl._amihud_illiq
f_updown_vol_ratio = fl._updown_vol_ratio
f_accrual_proxy = fl._accrual_proxy
f_asset_growth = fl._asset_growth
f_equity_growth = fl._equity_growth
f_current_ratio = fl._current_ratio
f_quick_ratio = fl._quick_ratio
f_operating_margin = fl._operating_margin


# ── 候选表 ─────────────────────────────────────────────────────────────────────

CANDIDATES: list[dict] = [
    {"name": "max_ret_20", "compute": f_max_ret_20, "direction": "low",
     "why": "MAX彩票效应, A股散户博彩偏好"},
    {"name": "idio_vol", "compute": f_idio_vol, "direction": "low",
     "why": "特质波动率之谜, A股最强文档化异象"},
    {"name": "idio_skewness", "compute": f_idio_skewness, "direction": "low",
     "why": "特质偏度, 控偏度后IVOL之谜消失"},
    {"name": "amihud_illiq", "compute": f_amihud_illiq, "direction": "high",
     "why": "非流动性溢价(价格冲击维度, 换手率之外的流动性第二维)"},
    {"name": "updown_vol_ratio", "compute": f_updown_vol_ratio, "direction": "high",
     "why": "涨日量/跌日量, 聪明钱方向(价×量交互结构)"},
    {"name": "accrual_proxy", "compute": f_accrual_proxy, "direction": "low",
     "why": "应计异象, 盈利质量/持续性维度(28基本面因子唯一缺失)"},
    {"name": "asset_growth", "compute": f_asset_growth, "direction": "low",
     "why": "资产增长效应, 资产负债表独立维度(存量未测列)"},
    {"name": "equity_growth", "compute": f_equity_growth, "direction": "low",
     "why": "净资产增速(存量未测列)"},
    {"name": "current_ratio", "compute": f_current_ratio, "direction": "high",
     "why": "流动比率/财务困境(存量未测列)"},
    {"name": "quick_ratio", "compute": f_quick_ratio, "direction": "high",
     "why": "速动比率/财务困境(存量未测列)"},
    {"name": "operating_margin", "compute": f_operating_margin, "direction": "high",
     "why": "营业利润率/盈利质量(存量未测列)"},
]


def main() -> int:
    ap = argparse.ArgumentParser(description="研究产出因子 → backtest_generated 全闸门回测")
    ap.add_argument("--since", default="2018-01-01", help="回测起点")
    ap.add_argument("--selection", type=float, default=0.10)
    ap.add_argument("--only", default=None, help="只跑单个因子(名字), 用于 OOM 后单点重跑")
    ap.add_argument("--db", default=r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    args = ap.parse_args()

    candidates = [c for c in CANDIDATES if args.only is None or c["name"] == args.only]
    if not candidates:
        print(f"[researched_factors] 未知因子名: {args.only}", flush=True)
        return 2

    bt = FactorBacktester(args.db)
    df = bt._data()["df"]
    print(f"[researched_factors] df shape={df.shape}  since={args.since} selection={args.selection} "
          f"only={args.only}", flush=True)
    print(f"[researched_factors] 列: {[c for c in ('change_pct','amount','volume','eps_diluted','ocfps','bvps','asset_growth','equity_growth','current_ratio','quick_ratio','operating_margin') if c in df.columns]}", flush=True)

    results = []
    for cand in candidates:
        name, fn, direction = cand["name"], cand["compute"], cand["direction"]
        try:
            fv = fn(df)
            res = bt.backtest_generated(fv, name, args.since, direction=direction,
                                        selection=args.selection)
            v = (res.get("verdict") or {}).get("verdict")
            t = (res.get("test") or {}).get("excess_t")
            net = (res.get("test") or {}).get("excess_net_per_horizon")
            cov = (res.get("full") or {}).get("coverage")
            fail = (res.get("verdict") or {}).get("failed_gates")
            results.append((name, direction, v, t, net, cov, fail))
            print(f"  [{name:18s} dir={direction:4s}] verdict={v:7s} test_t={t} net={net} cov={cov} "
                  f"fail={fail}", flush=True)
        except Exception as e:
            results.append((name, direction, "ERROR", None, None, None, str(e)[:120]))
            print(f"  [{name:18s} dir={direction:4s}] ERROR: {str(e)[:160]}", flush=True)
        finally:
            del fv
            gc.collect()

    print("\n=== 研究产出因子回测汇总 ===", flush=True)
    n_pass = sum(1 for r in results if r[2] in ("PASS", "NARROW"))
    for r in results:
        name, direction, v, t, net, cov, fail = r
        mark = "★" if v in ("PASS", "NARROW") else " "
        print(f"  {mark} {name:18s} {direction:4s} {v:7s} t={t} net={net} cov={cov}", flush=True)
    print(f"\n存活 {n_pass}/{len(results)}(PASS/NARROW)。全 FAIL 则继续坐实「免费公开单因子无结构性横截面 alpha」。", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
