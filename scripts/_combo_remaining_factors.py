"""#2 补缺口: 把 2/3路组合搜索覆盖到其余 4 因子(size/analyst_upside/insider_net/smart_analyst)。

run_combo_search.py 只对 dt_inst_net 跑了 2/3路组合(枚举 286 子集), 其余 4 因子未覆盖。
本脚本复用 _combo_search.json 里已算好的单扫 tuned 参数, 对每因子枚举 C(12,2)+C(12,3)
组合(权重相乘, 三护栏), 判「是否有 2/3路协同能造出单扫造不出的结构」。
"""
import sys
import json

import numpy as np

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from src.agent import param_tuner as pt

H = 20
FACTORS = {"size": "low", "analyst_upside": "high",
           "insider_net": "low", "smart_analyst": "high"}
data = json.load(open("scripts/_combo_search.json", encoding="utf-8"))
market = pt._load_market()

for f, direction in FACTORS.items():
    net, dates, _, _ = pt._backtest_factor(f, direction, H)
    if not dates.is_monotonic_increasing:
        idx = np.argsort(dates.values)
        net, dates = net[idx], dates[idx]
    inp = pt._prep_inputs(net, dates, market)
    baseline = pt._eval(net, np.ones(len(net)), H)
    tuned = {name: {"tuned": t.get("tuned"), "verdict": t.get("verdict")}
             for name, t in data["factors"][f]["tuned"].items()}
    combos, stats = pt.combos(net, inp, tuned, H, ks=(2, 3))
    print(f"\n=== {f}  baseline sharpe={baseline['sharpe']} maxDD={baseline['max_dd']} "
          f"keep={baseline['keep']} ===")
    print(f"  枚举 {stats['enumerated']} 过护栏 {stats['passed']} "
          f"(拒keep {stats['rejected_keep']} / 拒maxDD {stats['rejected_maxdd']})")
    for c in combos[:5]:
        m = c["metrics"]
        tag = "†boundary" if c["has_boundary"] else ""
        print(f"  top: {'×'.join(c['subset']):24s} {tag:10s} sharpe={m['sharpe']} "
              f"maxDD={m['max_dd']} keep={m['keep']} t_nw={m['t_nw']}")
