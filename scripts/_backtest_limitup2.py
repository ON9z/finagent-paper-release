# -*- coding: utf-8 -*-
"""补检: 涨停次日的可成交性(一字板=买不进) + 高开低走率。
若次日一字涨停, 则前日涨停的"次日溢价"不可捕获, 需从收益里剔除。"""
import sqlite3
from collections import defaultdict, Counter

MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = r"C:/Users/<USER>\finagent\scripts\_backtest_limitup2_out.txt"
L = []
def p(s=""):
    L.append(str(s))

def limit_pct(code, is_st):
    if is_st: return 5.0
    if code.startswith(("30","68","689")): return 20.0
    if code.startswith(("8","4","92")): return 30.0
    return 10.0

def is_limit_up(code, is_st, chg):
    if chg is None: return False
    return chg >= limit_pct(code, is_st) - 0.3

c = sqlite3.connect(MD)
c.execute("PRAGMA busy_timeout=5000")
st_map = {r[0]:(r[1] or 0) for r in c.execute("SELECT code,is_st FROM stocks").fetchall()}
rows = c.execute(
    "SELECT code,date,close,open,high,low,change_pct,pre_close FROM stock_daily "
    "WHERE close>0 ORDER BY code,date").fetchall()
c.close()
by_code = defaultdict(list)
for r in rows:
    by_code[r[0]].append(r)

p(f"loaded {len(rows)} rows, {len(by_code)} codes")

# 统计: 涨停日 -> 次日开盘 是否一字涨停(买不进)
stats = defaultdict(lambda: {"n":0, "one_word":0, "gap_up":0, "gap_down":0,
                             "open_ret":[], "close_ret_buyable":[]})
for code, days in by_code.items():
    is_st = st_map.get(code, 0)
    lp = limit_pct(code, is_st)
    for i in range(len(days)):
        _, date_, close, open_, high, low, chg, pre_close = days[i]
        if chg is None or not is_limit_up(code, is_st, chg):
            continue
        if i+1 >= len(days):
            continue
        nxt = days[i+1]
        nxt_open = nxt[3]; nxt_close = nxt[2]; nxt_chg = nxt[6]
        if nxt_open is None or nxt_open <= 0:
            continue
        # 连板高度
        h = 1; j = i-1
        while j >= 0 and days[j][6] is not None and is_limit_up(code, is_st, days[j][6]):
            h += 1; j -= 1
        key = str(h) if h <= 3 else "4+"
        s = stats[key]
        s["n"] += 1
        # 次日一字涨停: open 已经顶到涨停价
        # 用 nxt_chg>=lp-0.3 且 nxt_open==nxt_high(全天一字/接近一字) 近似
        nxt_high = nxt[4]; nxt_low = nxt[5]
        is_one_word = (nxt_open >= nxt_high * 0.999) and (nxt_low >= nxt_open * 0.999) and (nxt_chg is not None and nxt_chg >= lp - 0.3)
        if is_one_word:
            s["one_word"] += 1
        gap = (nxt_open - close) / close * 100
        s["open_ret"].append(gap)
        if gap > 0.5:
            s["gap_up"] += 1
        elif gap < -0.5:
            s["gap_down"] += 1
        # 可成交(非一字)的隔日收盘收益: 假设开盘买入(非一字才能买到)
        if not is_one_word and nxt_close and nxt_close > 0:
            s["close_ret_buyable"].append((nxt_close - nxt_open) / nxt_open * 100)

p(f"\n{'高度':<6}{'样本':>6}{'一字涨停':>9}{'一字率':>8}{'高开':>6}{'低开':>6}{'平均开盘跳空%':>14}{'开盘买→收盘%':>14}{'开盘买胜率':>9}")
for key in ["1","2","3","4+"]:
    s = stats[key]
    n = s["n"]
    if n == 0:
        p(f"{key:<6}{0:>6}  (无样本)")
        continue
    ow = s["one_word"]; owr = ow/n*100
    gu = s["gap_up"]; gd = s["gap_down"]
    o = s["open_ret"]; avg_o = sum(o)/len(o) if o else 0
    cb = s["close_ret_buyable"]
    avg_cb = sum(cb)/len(cb) if cb else 0
    win_cb = sum(1 for x in cb if x>0)/len(cb) if cb else 0
    p(f"{key:<6}{n:>6}{ow:>9}{owr:>7.1f}%{gu:>6}{gd:>6}{avg_o:>+14.2f}{avg_cb:>+14.2f}{win_cb:>9.1%}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("done")
