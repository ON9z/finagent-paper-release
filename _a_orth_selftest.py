import sys, numpy as np, pandas as pd
sys.path.insert(0,'C:/Users/<USER>/finagent')
from scripts.run_accrual_orth import xs_rank_corr, pooled_rank_corr, DOMINANCE_R

rng = np.random.default_rng(7)
nd, ns = 200, 300
dates = np.repeat(np.arange(nd), ns)
# 带日期水平结构的 acc(模拟真实基本面因子的「报告期/季度」水平漂移)
acc = rng.standard_normal(nd*ns) + 3.0*np.repeat(rng.normal(0,1,nd), ns)
mono  = acc*3.0 + 1.0
noise = rng.standard_normal(nd*ns)
# T3: 同一天内把 acc 打乱(保留值域与日期水平, 只毁掉日内次序)
shuf = acc.copy()
for d in range(nd):
    sl = slice(d*ns,(d+1)*ns); shuf[sl] = rng.permutation(shuf[sl])

def show(tag,b):
    x = xs_rank_corr(acc,b,dates,nd); p = pooled_rank_corr(acc,b)
    print(f"{tag:30s} xs_med={x['r_median']:+.4f}  pooled={p['r']:+.4f}")
    return x,p
def flag(x,p): return abs(x['r_median'])>=DOMINANCE_R or abs(p['r'])>=DOMINANCE_R

x1,p1=show("mono (判据应红)",mono)
x2,p2=show("noise (判据应绿)",noise)
x3,p3=show("day-shuffle (两口径应分歧)",shuf)

assert abs(x1['r_median']-1.0)<1e-6 and flag(x1,p1), "mono 必须被标支配"
assert not flag(x2,p2), "noise 不该被标支配"
assert abs(x3['r_median'])<0.05, f"日-shuffle 的日内相关应为 0, 得 {x3['r_median']}"
assert abs(p3['r'])>0.5, f"日-shuffle 的池化相关应显著>0(日期水平结构), 得 {p3['r']}"
print("\nOK  判据双向夹逼 + 两口径确实不是同一件事")
