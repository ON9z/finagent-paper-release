# -*- coding: utf-8 -*-
"""#4③ 增量问题：`#29 板块内胜者追高`(_check_sector_winner) 相对 #24~#28+#30 是否【增量】。

口径（与 src/analysis/chase_filters.py 逐条对齐，⛔ 不改那条链）：
  在**当日全市场股票**上，**独立**求每个过滤器的拒绝集（⛔ 不按 OR 链短路，否则看不见重叠），
  再算 #29 与「其余过滤器并集」的重叠：
    R29         = #29 拒绝集
    Rothers     = #24/#25/#26/#27/#28/#30 任一拒绝
    R29_only    = R29 \ Rothers   ← ⭐ 这就是 **#29 的边际拒绝数**（OR 链里它真正新增的）
    R29_and_oth = R29 ∩ Rothers   ← #29 抓到但前面已会挡的（重叠）
  ⇒ 判据：R29_only / |R29| 高 ⇒ **增量**；≈0 ⇒ **冗余**（判据不成立）。
⚠ 只读，⛔ 不写任何库。
"""
import sqlite3, math, sys
import pandas as pd
import numpy as np

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
c = sqlite3.connect(DB)

# ---- 最近 25 个交易日（覆盖 #24 的 20 日 + #29 的 11 日）----
dts = [r[0] for r in c.execute(
    "SELECT DISTINCT date FROM stock_daily WHERE close>0 ORDER BY date DESC LIMIT 25").fetchall()]
dts = sorted(dts)
if len(dts) < 20:
    print("交易日不足:", len(dts)); sys.exit(2)
asof = dts[-1]
print(f"asof={asof}  窗口 {dts[0]}..{dts[-1]} ({len(dts)} 日)", flush=True)

ph = ",".join("?" * len(dts))
sd = pd.read_sql_query(
    f"SELECT code,date,change_pct,close FROM stock_daily WHERE date IN ({ph}) "
    f"AND close>0 AND change_pct IS NOT NULL AND change_pct>-90 AND change_pct<90",
    c, params=dts)
ind = pd.read_sql_query("SELECT code, industry_sw_l1 FROM stocks", c)
val = pd.read_sql_query(
    "SELECT symbol AS code, pe_ttm, date FROM valuation_daily WHERE pe_ttm IS NOT NULL", c)
valb = pd.read_sql_query(
    "SELECT symbol AS code, pe_ttm, date FROM valuation_baostock_daily WHERE pe_ttm IS NOT NULL", c)
mf = pd.read_sql_query(
    "SELECT symbol AS code, date, main_net FROM money_flow_daily WHERE main_net IS NOT NULL", c)
etf = pd.read_sql_query(
    "SELECT symbol AS code, premium_rate FROM etf_premium_nav_daily "
    "WHERE basis='NAV' AND premium_rate IS NOT NULL", c)
c.close()

# 只保留在 asof 有数据的股票 = 当日可交易宇宙
universe = set(sd[sd["date"] == asof]["code"])
print(f"当日宇宙={len(universe)} 只", flush=True)

sd = sd.sort_values(["code", "date"])
grp = {k: v for k, v in sd.groupby("code")}

# ---- 各过滤器拒绝集（独立求）----
R24 = set(); R25 = set(); R26 = set(); R27 = set(); R28 = set(); R29 = set(); R30 = set()

# 估值 & 资金流：取每 symbol 最新
val_last = val.sort_values("date").groupby("code")["pe_ttm"].last().to_dict()
valb_last = valb.sort_values("date").groupby("code")["pe_ttm"].last().to_dict()
mf_last = {k: v.sort_values("date").tail(5)["main_net"].tolist()
           for k, v in mf.groupby("code")}
etf_last = etf.groupby("code")["premium_rate"].last().to_dict()

# #29 前置：按行业的近 11 日累计（skip 最早一天）—— 与 _check_sector_winner 同口径
d11 = dts[-11:] if len(dts) >= 11 else dts
sd11 = sd[sd["date"].isin(d11)]
indmap = ind.set_index("code")["industry_sw_l1"].to_dict()

def sector_winner(sym):
    indn = indmap.get(sym)
    if not indn or indn in ("", "未知"):
        return None
    sub = sd11[sd11["code"].map(indmap) == indn]
    per = {}
    for code, dt, chg in zip(sub["code"], sub["date"], sub["change_pct"]):
        per.setdefault(code, []).append((dt, chg))
    cums = []; self_cum = None
    for code, pairs in per.items():
        if len(pairs) < 3:
            continue
        pairs = sorted(pairs)
        cum = sum(math.log(1.0 + chg / 100.0) for _, chg in pairs[1:])
        cums.append(cum)
        if code == sym:
            self_cum = cum
    if len(cums) >= 5 and self_cum is not None:
        rel = (self_cum - sum(cums) / len(cums)) * 100.0
        if rel >= 11.0:
            return rel
    return None

for sym in universe:
    v = grp.get(sym)
    if v is not None and len(v) >= 20:
        chg = v.sort_values("date", ascending=False)["change_pct"].tolist()[:20]
        lr = [math.log(1.0 + r / 100.0) for r in chg]
        tr5 = math.exp(sum(lr[:5])) - 1.0
        tr20 = math.exp(sum(lr)) - 1.0
        day = chg[0]
        if tr5 >= 0.15 and tr20 >= 0.30: R24.add(sym)
        if 1.5 <= day <= 3.0 and tr5 < 0: R25.add(sym)
    pe = val_last.get(sym, valb_last.get(sym))
    if pe is not None and (pe < 0 or pe > 200): R26.add(sym)
    mfl = mf_last.get(sym, [])
    if sym[0] in ("5", "1"):
        pr = etf_last.get(sym)
        if pr is not None and pr > 5.0: R28.add(sym)
    else:
        if len(mfl) >= 3 and sum(mfl) < -15.0 and mfl[0] < 0: R27.add(sym)
    if sym[0] not in ("5", "1") and len(mfl) >= 3:
        if sum(mfl) / len(mfl) > 8.0: R30.add(sym)
    if sector_winner(sym) is not None: R29.add(sym)

Rothers = R24 | R25 | R26 | R27 | R28 | R30

def pct(a, b): return f"{a/ b*100:.1f}%" if b else "n/a"

print("\n=== 各自拒绝数（独立求，⛔ 未短路）===")
for nm, S in [("#24 多日动量尾段", R24), ("#25 温和逆势", R25), ("#26 基本面", R26),
              ("#27 主力净流出", R27), ("#28 ETF溢价", R28), ("#30 资金流追高", R30),
              ("#29 板块内胜者", R29)]:
    print(f"  {nm:14} n={len(S)}")

only29 = R29 - Rothers
both = R29 & Rothers
print("\n=== #29 vs 其余并集 ===")
print(f"  |R29|            = {len(R29)}")
print(f"  |Rothers|        = {len(Rothers)}  (#24/25/26/27/28/30 并)")
print(f"  R29 ∩ Rothers    = {len(both)}   ({pct(len(both), len(R29))} of R29)")
print(f"  ⭐ R29 \\ Rothers  = {len(only29)}   ({pct(len(only29), len(R29))} of R29)  ← #29 边际")
print(f"  Rothers \\ R29    = {len(Rothers - R29)}")
# 逐对重叠率（R29 里有多少也被某个单闸抓到）
print("\n=== R29 被各单闸单独抓到的比例 ===")
for nm, S in [("#24", R24), ("#25", R25), ("#26", R26), ("#27", R27), ("#28", R28), ("#30", R30)]:
    print(f"  {nm:5} 抓到 {len(R29 & S)}/{len(R29)} = {pct(len(R29 & S), len(R29))}")

print(f"\n示例 R29\\Rothers（前 12）: {sorted(only29)[:12]}")
print("\nDONE")
