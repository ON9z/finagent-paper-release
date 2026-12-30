"""一次性探针(spike, 用后即删): dt_inst_net 部署组合 ma_filter(115)×kelly(0.05) 的 regime 分面。

目的: 回答「干预带来的 sharpe 提升是结构性(三桶都稳)还是危机顺风(只在危机桶有效)」。
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from src.agent import param_tuner as pt

H = 20
net, dates, market, static = pt._backtest_factor("dt_inst_net", "high", H)
inp = pt._prep_inputs(net, dates, market)

# regime 样本量
labels = inp["regime"]
cnt = {b: int((labels == b).sum()) for b in (0, 1, 2)}
print("regime 样本日数:", {pt.REGIME_NAMES[b]: cnt[b] for b in (0, 1, 2)})
print(f"总日数: {len(net)}, 总持仓(keep)基准 = 100%")


def report(label, w):
    overall = pt._eval(net, w, H)
    print(f"\n=== {label} ===")
    print(f"  整体: sharpe={overall['sharpe']} maxDD={overall['max_dd']} "
          f"t_nw={overall['t_nw']} net={overall['net']} keep={overall['keep']}")
    for b in (0, 1, 2):
        m = pt._eval_regime(net, w, labels, b, H)
        held = int(((w > 0) & (labels == b)).sum())
        if m and m["sharpe"] is not None:
            print(f"  {pt.REGIME_NAMES[b]}: sharpe={m['sharpe']} maxDD={m['max_dd']} "
                  f"t_nw={m['t_nw']} net={m['net']} 持仓日={held}")
        else:
            print(f"  {pt.REGIME_NAMES[b]}: 样本不足(<30日) 持仓日={held}")


w_base = np.ones(len(net))
w_ma = pt._weight("ma_filter", 115.0, inp)
w_kelly = pt._weight("kelly", 0.05, inp)
w_deploy = w_ma * w_kelly

report("裸因子 baseline", w_base)
report("ma_filter(115) 单独", w_ma)
report("kelly(0.05) 单独", w_kelly)
report("部署组合 ma_filter(115)×kelly(0.05)", w_deploy)
