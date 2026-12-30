# -*- coding: utf-8 -*-
"""校准大盘风控阀阈值: 全市场主力净流入序列 → 连续流出天数分布 / 主力加速度分布。"""
import sqlite3
from collections import Counter

MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = r"C:/Users/<USER>\finagent\scripts\_probe_flow_out.txt"
L = []
def p(s=""):
    L.append(str(s))

c = sqlite3.connect(MD)
c.execute("PRAGMA busy_timeout=5000")
rows = c.execute("""
    SELECT mf.date, ROUND(SUM(mf.main_net/100.0 * sd.amount)/1e8,1)
    FROM money_flow_daily mf JOIN stock_daily sd ON mf.symbol=sd.code AND mf.date=sd.date
    WHERE sd.amount>0 GROUP BY mf.date ORDER BY mf.date ASC
""").fetchall()
c.close()

dates = [r[0] for r in rows]
flows = [r[1] for r in rows]  # 亿元
p(f"共 {len(rows)} 个交易日的全市场主力净流入(亿)")

# 连续流出天数分布
outflow_runs = Counter()
run = 0
for f in flows:
    if f < 0:
        run += 1
    else:
        if run > 0:
            outflow_runs[run] += 1
        run = 0
if run > 0:
    outflow_runs[run] += 1
p("\n连续流出天数分布 (连续净流出<0的天数):")
for k in sorted(outflow_runs):
    p(f"  {k}天: {outflow_runs[k]} 次")

# 主力加速度 = 昨日 - 前日
p("\n主力加速度(昨日-前日, 亿)分布:")
acc = []
for i in range(1, len(flows)):
    acc.append(flows[i] - flows[i-1])
acc_sorted = sorted(acc)
def q(pct):
    return acc_sorted[int(len(acc_sorted) * pct)]
p(f"  min={min(acc):.0f}, 10%={q(0.1):.0f}, 25%={q(0.25):.0f}, 中位={q(0.5):.0f}, 75%={q(0.75):.0f}, 90%={q(0.9):.0f}, max={max(acc):.0f}")

# 最近30天序列(倒序), 看实际触发
p("\n最近30个交易日主力净流入(亿) + 连续流出天数:")
run = 0
for d, f in list(zip(dates, flows))[::-1][:30]:
    run = run + 1 if f < 0 else 0
    p(f"  {d}: {f:>+8.0f}亿  连续流出{run}天")

# 模拟 level 触发次数(阈值: 连续流出>=3 => level2, >=5 => level3, 连续流出1-2=>level1)
p("\n模拟风控等级触发次数(全历史):")
level_cnt = Counter()
run = 0
for f in flows:
    if f < 0:
        run += 1
    else:
        run = 0
    if run >= 5: level_cnt[3] += 1
    elif run >= 3: level_cnt[2] += 1
    elif run >= 1: level_cnt[1] += 1
    else: level_cnt[0] += 1
for lv in [0,1,2,3]:
    p(f"  level {lv}: {level_cnt[lv]} 天 ({level_cnt[lv]/len(flows)*100:.1f}%)")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("done")
