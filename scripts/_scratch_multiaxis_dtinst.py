# -*- coding: utf-8 -*-
"""P1 验证: dt_inst_net 过 L1 多轴描述层, 复现 #197 波动率/回撤分面。

用新环境编码器(因果扩展分位桶)的 4 干预轴切片 dt_inst_net h=20 净超额,
验证: ①波动率分面 低波 ir > 高波 ir(#197: 0.517 vs 0.224); ②回撤分面 高位 > 危机(#197: 0.525 vs 0.265);
③趋势分面 牛市更强; ④整体 fading(全桶净正)非 sign-flip。
"""
import sys
import numpy as np

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import factor_backtester as fb
from src.agent import factor_library as fl
from src.agent import regime_invariance as ri

H = 20

print(f"== 回测 dt_inst_net h={H} ...", flush=True)
bt = fb.FactorBacktester(horizon=H)
df = bt._data()["df"]
since = fl.FACTORS["dt_inst_net"]["available_since"]
fv = fl.compute_factor(df, "dt_inst_net", None)
r, raw, audit, contract = bt._backtest_series(df, fv, since, "high", 0.10, H)

net = r["excess_net"].to_numpy(dtype=float)
net = net[~np.isnan(net)]
print(f"裸净超额: n={len(net)} mean={100*net.mean():+.3f}% ir={net.mean()/net.std():+.3f}", flush=True)

print("\n" + ri.render_multiaxis(ri.check_multiaxis(r, lags=H, excess_col="excess_net")), flush=True)
