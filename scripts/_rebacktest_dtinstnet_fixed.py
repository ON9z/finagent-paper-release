"""#312 窗口错位修复后重跑 dt_inst_net（分母 shift(1) 对齐分子）。

修复: factor_library._dt_inst_net / _block_inst_net 的 denominator 从
  amount.rolling(days).sum()               # 窗口 [t-N+1, t]
改为
  amount.shift(1).rolling(days).sum()      # 窗口 [t-N, t-1] 与分子 inst_net.shift(1).rolling(N) 对齐
（block_premium 本已 num/den 均 shift(1) 正确; smart_analyst 经 _dt_inst_net 继承修复）。

本脚本重跑 dt_inst_net h∈{5,10,20}（days=10 默认），打印修复后 test 指标，与修复前
(_rebacktest_dtinstnet_result.json, 分母未 shift) 对照，供「改问叠加层 + 预注册冻结」定基线。

用法: python scripts/_rebacktest_dtinstnet_fixed.py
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

FACTOR = "dt_inst_net"
PARAMS = {"days": 10}
DIRECTION = "high"
HORIZONS = [5, 10, 20]


def _f(v, nd=4):
    return "NA" if v is None else round(float(v), nd)


def main():
    bt = FactorBacktester(horizon=20)
    out = {"factor": FACTOR, "params": PARAMS, "direction": DIRECTION,
           "fix": "denominator shift(1) aligned to numerator (#312)", "horizons": {}}

    for h in HORIZONS:
        t0 = time.time()
        res = bt.backtest(FACTOR, PARAMS, direction=DIRECTION, horizon=h)
        te = res.get("test", {}) or {}
        vd = res.get("verdict", {}) or {}
        row = {
            "excess_per_horizon": _f(te.get("excess_per_horizon")),
            "excess_t_nw": _f(te.get("excess_t")),
            "excess_t_naive": _f(te.get("excess_t_naive")),
            "excess_net_per_horizon": _f(te.get("excess_net_per_horizon")),
            "excess_net_t_nw": _f(te.get("excess_net_t")),
            "excess_net_t_naive": _f(te.get("excess_net_t_naive")),
            "ic_mean": _f(te.get("ic_mean")),
            "ic_ir": _f(te.get("ic_ir")),
            "coverage": _f(te.get("coverage")),
            "n_eff": te.get("n_eff"),
            "verdict": vd.get("verdict"),
            "failed_gates": vd.get("failed_gates", []),
            "dsr": _f(vd.get("dsr")),
            "regime_warning": bool(vd.get("regime_warning")),
            "secs": round(time.time() - t0, 1),
        }
        out["horizons"][h] = row
        print(f"h={h:>2}  test超额={row['excess_per_horizon']}  net={row['excess_net_per_horizon']} "
              f"netNWt={row['excess_net_t_nw']}  IC={row['ic_ir']}  cov={row['coverage']} "
              f"verdict={row['verdict']}  failed={row['failed_gates']}  {row['secs']}s", flush=True)

    with open("scripts/_rebacktest_dtinstnet_fixed_result.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2, default=str)
    print("\n== 已写 scripts/_rebacktest_dtinstnet_fixed_result.json ==")


if __name__ == "__main__":
    main()
