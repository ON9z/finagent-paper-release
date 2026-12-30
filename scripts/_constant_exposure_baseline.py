"""#5 恒定暴露基准: 回答 ma_filter 的改善是「降暴露」还是「加价值(择时)」。

三臂对比(dt_inst_net, h=20):
  A 裸因子   w=1                    (100% 暴露, 无择时)
  B 恒定暴露  w=c (c=ma_filter keep) (纯降暴露, 无择时 —— 常年固定 c 仓位)
  C ma_filter(115)                  (择时, 平均暴露≈c)

口径: Sharpe 对恒定缩放不变(mean/std 同乘 c 消掉), 所以 B 的 sharpe 应==A。故:
  - C 超过 A/B 的 sharpe 增量 = 100% 择时加价值, 与降暴露无关。
  - B 相对 A 的 maxDD/net 降幅 = 纯降暴露贡献; C 相对 B 再降 = 择时也护回撤。
另画恒定暴露前沿(c=0.1..1.0)看「同样的 sharpe, 降暴露能拿到多少 maxDD」。
"""
import sys
import numpy as np

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from src.agent import param_tuner as pt

H = 20

net, dates, market, static = pt._backtest_factor("dt_inst_net", "high", H)
if not dates.is_monotonic_increasing:
    idx = np.argsort(dates.values)
    net = net[idx]
    dates = dates[idx]
inp = pt._prep_inputs(net, dates, market)

def show(label, w):
    ev = pt._eval(net, w, H)
    print(f"  {label:28} sharpe={ev['sharpe']}  maxDD={ev['max_dd']}  "
          f"net={ev['net']}  t_nw={ev['t_nw']}  keep={ev['keep']}")
    return ev

print("=== 三臂对比 (dt_inst_net h=20) ===")
A = show("A 裸 w=1", np.ones(len(net)))
w_ma = pt._weight("ma_filter", 115.0, inp)
C = show("C ma_filter(115) 择时", w_ma)
c = C["keep"]                      # 与 ma_filter 同平均暴露的恒定基准
B = show(f"B 恒定 c={c:.3f}(纯降暴露)", np.full(len(net), c))

print("\n=== 分解 ===")
print(f"  Sharpe 增量 C−A = {C['sharpe'] - A['sharpe']:+.4f} (B−A = {B['sharpe'] - A['sharpe']:+.4f} ≈ 0, 坐实 scale 不变)")
print(f"    → sharpe 增量 100% 来自择时(加价值), 降暴露贡献 ≈ 0")
print(f"  maxDD: 裸={A['max_dd']} → 恒定降暴露={B['max_dd']} (纯降暴露) → ma_filter={C['max_dd']}")
print(f"    → 降暴露解释了 A→B 的部分({B['max_dd']}), 择时再压到 {C['max_dd']}")
print(f"  net(单日均值): 裸={A['net']} → 恒定={B['net']} (按 c 缩) → ma_filter={C['net']}")

print("\n=== 恒定暴露前沿 (纯降暴露能拿到什么) ===")
print(f"  {'c':>5} {'sharpe':>8} {'maxDD':>8} {'net(单日%)':>10}")
for cc in [0.1, 0.3, 0.5, 0.7, 0.9, 1.0]:
    ev = pt._eval(net, np.full(len(net), cc), H)
    print(f"  {cc:5.2f} {ev['sharpe']:8.4f} {ev['max_dd']:8.4f} {ev['net']*100:10.4f}")
print(f"\n  对照: ma_filter 在 keep={c:.3f} 时 sharpe={C['sharpe']}, maxDD={C['max_dd']}")
print(f"  → 同样的 maxDD 水平, 纯降暴露只给 sharpe={A['sharpe']}, ma_filter 给 {C['sharpe']}")
