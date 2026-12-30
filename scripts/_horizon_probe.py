"""一次性探针(spike, 用后即删): dt_inst_net 趋势闸跨持仓周期 h 的鲁棒性。

问题: ma_filter(115)×kelly(0.05) 是在 h=20 上选的, 换 h=10/60 后这闸还站得住吗?
若趋势闸是市场级过滤器(与持仓周期正交), 三个 h 应都给出一致的 ma_filter 窗口与相似改善。
"""
import sys
import numpy as np

sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from src.agent import param_tuner as pt

for h in (10, 20, 60):
    print(f"\n{'='*60}\nH = {h}")
    net, dates, market, static = pt._backtest_factor("dt_inst_net", "high", h)
    inp = pt._prep_inputs(net, dates, market)

    def ev(w):
        return pt._eval(net, w, h)

    base = ev(np.ones(len(net)))
    print(f"  裸因子: sharpe={base['sharpe']} maxDD={base['max_dd']} "
          f"net={base['net']} t_nw={base['t_nw']}")

    # ma_filter 单独调优
    mf = pt.tune(net, inp, "ma_filter", h)
    k = pt.tune(net, inp, "kelly", h)
    print(f"  ma_filter 调优: 最优={mf['tuned']} 判定={mf['verdict']} "
          f"sharpe={mf['metrics']['sharpe']} maxDD={mf['metrics']['max_dd']} "
          f"net={mf['metrics']['net']} keep={mf['metrics']['keep']}")
    print(f"  kelly 调优: 最优={k['tuned']} 判定={k['verdict']} "
          f"sharpe={k['metrics']['sharpe']} maxDD={k['metrics']['max_dd']} "
          f"net={k['metrics']['net']} keep={k['metrics']['keep']}")

    # 部署组合 ma_filter(最优)×kelly(最优)
    w = pt._weight("ma_filter", mf["tuned"], inp) * pt._weight("kelly", k["tuned"], inp)
    combo = ev(w)
    print(f"  组合 ma_filter×kelly: sharpe={combo['sharpe']} maxDD={combo['max_dd']} "
          f"net={combo['net']} keep={combo['keep']}")
