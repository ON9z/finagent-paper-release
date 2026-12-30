# -*- coding: utf-8 -*-
"""验证: 全市场主力净流入/主力加速度 是否预测次日大盘涨跌, 校准风控阈值。"""
import sqlite3
from collections import Counter

MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = r"C:/Users/<USER>\finagent\scripts\_probe_flow_predict_out.txt"
L = []
def p(s=""):
    L.append(str(s))

c = sqlite3.connect(MD)
c.execute("PRAGMA busy_timeout=5000")

# 全市场主力净流入序列
flows_rows = c.execute("""
    SELECT mf.date, ROUND(SUM(mf.main_net/100.0 * sd.amount)/1e8,1)
    FROM money_flow_daily mf JOIN stock_daily sd ON mf.symbol=sd.code AND mf.date=sd.date
    WHERE sd.amount>0 GROUP BY mf.date ORDER BY mf.date ASC
""").fetchall()
# 上证指数次日收益
idx = {r[0]: r[1] for r in c.execute(
    "SELECT date, close FROM index_daily WHERE code='000001' ORDER BY date").fetchall()}
c.close()

dates = [r[0] for r in flows_rows]
flows = [r[1] for r in flows_rows]

# 构建 (date, flow, acc, next_day_idx_ret)
samples = []  # (flow, acc, next_ret)
for i in range(len(flows) - 1):
    d = dates[i]
    acc = flows[i] - flows[i-1] if i >= 1 else 0.0
    # 次日指数收益: 找到 dates[i] 之后第一个交易日
    nxt = dates[i+1]
    if nxt in idx and d in idx:
        cur_close = idx[d]
        nxt_close = idx[nxt]
        if cur_close and nxt_close and cur_close > 0:
            nxt_ret = (nxt_close - cur_close) / cur_close * 100
            samples.append((flows[i], acc, nxt_ret))

p(f"有效样本(有次日指数): {len(samples)}")

def bucket_by(sel, label):
    p(f"\n===== {label} → 次日上证收益 =====")
    for lo, hi, name in sel:
        ss = [s for s in samples if lo <= s[0] < hi] if label.startswith("主力净流入") else [s for s in samples if lo <= s[1] < hi]
        if not ss:
            continue
        n = len(ss)
        avg = sum(s[2] for s in ss)/n
        win = sum(1 for s in ss if s[2] > 0)/n
        p(f"  {name:<18} n={n:>3}  次日上证均{avg:+.2f}%  上涨率{win:.0%}")

# 主力净流入额分桶
bucket_by([(-10000,-500,"<-500亿"),(-500,-100,"-500~-100"),(-100,0,"-100~0"),(0,100,"0~+100"),(100,500,"+100~+500"),(500,10000,">+500亿")], "主力净流入")

# 主力加速度分桶
bucket_by([(-10000,-1500,"<-1500"),(-1500,-1000,"-1500~-1000"),(-1000,-500,"-1000~-500"),(-500,0,"-500~0"),(0,500,"0~+500"),(500,10000,">+500")], "主力加速度")

# 相关性
p("\n===== 皮尔逊相关 =====")
import math
def corr(xs, ys):
    n = len(xs)
    mx = sum(xs)/n; my = sum(ys)/n
    cov = sum((x-mx)*(y-my) for x,y in zip(xs,ys))
    vx = math.sqrt(sum((x-mx)**2 for x in xs))
    vy = math.sqrt(sum((y-my)**2 for y in ys))
    return cov/(vx*vy) if vx and vy else 0
fs = [s[0] for s in samples]
accs = [s[1] for s in samples]
rets = [s[2] for s in samples]
p(f"  corr(主力净流入, 次日收益) = {corr(fs, rets):+.3f}")
p(f"  corr(主力加速度, 次日收益) = {corr(accs, rets):+.3f}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("done")
