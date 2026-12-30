# -*- coding: utf-8 -*-
"""连板高度 + 筹码乖离率 回测: 验证「黄金规则」阈值。

从 stock_daily 识别所有涨停日, 计算:
  - 连板高度(连续涨停天数)
  - 首板(连板=1) 60日VWAP乖离率
  - 连板(连板>=2) 昨日成交均价乖离率
然后按分桶统计次日收益(隔日开盘溢价 + 隔日收盘收益 + 胜率)。

输出 UTF-8 文件, 避免 GBK 乱码。
"""
import sqlite3
from collections import defaultdict

MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = r"C:/Users/<USER>\finagent\scripts\_backtest_limitup_out.txt"
L = []

def p(s=""):
    L.append(str(s))

def limit_pct(code, is_st):
    if is_st:
        return 5.0
    if code.startswith(("30", "68", "689")):
        return 20.0
    if code.startswith(("8", "4", "92")):
        return 30.0
    return 10.0

def is_limit_up(code, is_st, chg):
    if chg is None:
        return False
    lp = limit_pct(code, is_st)
    return chg >= lp - 0.3  # 容忍四舍五入(9.7%→10%板)

c = sqlite3.connect(MD)
c.execute("PRAGMA busy_timeout=5000")

# is_st map
st_map = {r[0]: (r[1] or 0) for r in c.execute("SELECT code, is_st FROM stocks").fetchall()}

# 载入所有日线(close>0 且 amount>0), 按 code 分组按 date 排序
rows = c.execute(
    "SELECT code, date, close, open, change_pct, amount, volume, high, low "
    "FROM stock_daily WHERE close>0 AND amount>0 ORDER BY code, date"
).fetchall()
c.close()

p(f"loaded {len(rows)} daily rows")

# 组装 per-code 有序列表
by_code = defaultdict(list)
for r in rows:
    by_code[r[0]].append(r)

# 分析
results = []  # (code, date, board_height, vwap60_dev, prev_vwap_dev, next_open_ret, next_close_ret)
for code, days in by_code.items():
    is_st = st_map.get(code, 0)
    # 计算逐日 VWAP = amount/volume (成交均价)
    for i in range(len(days)):
        code_, date_, close, open_, chg, amount, volume, high, low = days[i]
        if chg is None:
            continue
        if not is_limit_up(code, is_st, chg):
            continue
        # 连板高度: 往前数连续涨停
        h = 1
        j = i - 1
        while j >= 0:
            prev_chg = days[j][4]
            if prev_chg is not None and is_limit_up(code, is_st, prev_chg):
                h += 1
                j -= 1
            else:
                break
        # 60日VWAP乖离率(仅首板有意义, 但都算)
        vwap60_dev = None
        start = max(0, i - 60)
        if i - start >= 20:  # 至少20个前交易日
            amt_sum = 0.0
            vol_sum = 0.0
            for k in range(start, i):
                a = days[k][5]
                v = days[k][6]
                if a and v and v > 0:
                    amt_sum += a
                    vol_sum += v
            if vol_sum > 0:
                vwap60 = amt_sum / vol_sum
                vwap60_dev = (close - vwap60) / vwap60 * 100
        # 昨日成交均价乖离率
        prev_vwap_dev = None
        if i >= 1:
            pa, pv = days[i-1][5], days[i-1][6]
            if pa and pv and pv > 0:
                prev_vwap = pa / pv
                prev_vwap_dev = (close - prev_vwap) / prev_vwap * 100
        # 次日收益(隔日开盘 & 收盘)
        next_open_ret = None
        next_close_ret = None
        if i + 1 < len(days):
            nxt = days[i+1]
            nxt_open = nxt[3]
            nxt_close = nxt[2]
            if nxt_open and nxt_open > 0:
                next_open_ret = (nxt_open - close) / close * 100
            if nxt_close and nxt_close > 0:
                next_close_ret = (nxt_close - close) / close * 100
        results.append((code, date_, h, vwap60_dev, prev_vwap_dev, next_open_ret, next_close_ret))

p(f"涨停日样本: {len(results)}")

def bucket_stats(samples, key_fn, buckets, label_fn=None):
    """按 key 分桶统计次日收益。samples 元素含 (next_open_ret, next_close_ret, ...)。"""
    p(f"\n===== {label_fn or ''} =====")
    p(f"{'桶':<16} {'样本':>6} {'隔日开盘%':>10} {'隔日收盘%':>10} {'收盘胜率':>8}")
    for lo, hi in buckets:
        sel = [s for s in samples if key_fn(s) is not None and lo <= key_fn(s) < hi]
        if not sel:
            continue
        n = len(sel)
        o = [s[5] for s in sel if s[5] is not None]
        cl = [s[6] for s in sel if s[6] is not None]
        avg_o = sum(o)/len(o) if o else 0
        avg_cl = sum(cl)/len(cl) if cl else 0
        win = sum(1 for x in cl if x > 0)/len(cl) if cl else 0
        lo_s = f"{lo:+.0f}" if isinstance(lo, int) else f"{lo:+.1f}"
        hi_s = f"{hi:+.0f}" if isinstance(hi, int) else f"{hi:+.1f}"
        p(f"[{lo_s},{hi_s}) {'':<3} {n:>6} {avg_o:>+10.2f} {avg_cl:>+10.2f} {win:>8.1%}")

# 1. 按连板高度分桶
def h_key(s): return s[2]
p("\n########## 1. 连板高度 → 次日收益 ##########")
height_buckets = [(1,2),(2,3),(3,4),(4,5),(5,6),(6,99)]
bucket_stats(results, h_key, height_buckets, "连板高度")

# 2. 首板(连板=1) 60日VWAP乖离率
first_board = [s for s in results if s[2] == 1]
def vwap60_key(s): return s[3]
p("\n########## 2. 首板 60日VWAP乖离率 → 次日收益 ##########")
vwap_buckets = [(-100,0),(0,5),(5,8),(8,12),(12,18),(18,100)]
bucket_stats(first_board, vwap60_key, vwap_buckets, "首板60日VWAP乖离率%")

# 3. 连板(连板>=2) 昨日均价乖离率
relay = [s for s in results if s[2] >= 2]
def prev_vwap_key(s): return s[4]
p("\n########## 3. 连板 昨日成交均价乖离率 → 次日收益 ##########")
relay_buckets = [(-100,5),(5,8),(8,12),(12,100)]
bucket_stats(relay, prev_vwap_key, relay_buckets, "连板昨日均价乖离率%")

# 4. 连板高度 完整分布
p("\n########## 4. 连板高度分布 ##########")
from collections import Counter
hc = Counter(s[2] for s in results)
for h in sorted(hc):
    p(f"  高度{h}: {hc[h]}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("done")
