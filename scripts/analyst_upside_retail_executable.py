"""零售可执行性重验: analyst_upside 集中化, 一次回答四问(缺陷1/2/3 + 零售成本)。

对 N ∈ {5,10,20,50} + decile(top10%), h=20:
  A. 成本三口径净超额: 动态(现诚实bar) vs 零售0.2%(无流动性冲击, 纯费用) vs 零售0.3%(含最低佣金/滑点)
  B. 缺陷1 最小交易单位(一手100股): 500k账户, 每只预算=500k/N, 用 close_nom(真实价, 非前复权)
     过滤买不起一手的票, 报告被滤掉比例 + 可执行子集净(零售)超额
  C. 缺陷2 行业集中: top-N 每日最大单行业只数 + 加「单行业≤2只」上限后的净(零售)超额
  D. 缺陷3 换手率: top-N 名单在 t vs t+20 的重叠率(1-重叠=换手)

口径: 毛 excess = top_ret - bench_ret; 净 = (top_ret - cost) - bench_ret。h=20(信号唯一活horizon)。
动态成本与 backtester 一致(BASE+ILLIQ*median/amount, cap 1.5%)。零售成本=flat(0.2% 或 0.3%)。
"""
import sys, time, json

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, r"C:/Users/<USER>\finagent")
import numpy as np
import pandas as pd
from src.agent.factor_backtester import (
    FactorBacktester, _add_calendar_aligned_forward, _sellable_exit_close,
    BASE_COST, ILLIQ_COST, COST_CAP,
)
from src.analysis.limit_up import limit_pct
import src.agent.factor_library as fl

OUT = r"C:/Users/<USER>\finagent\scripts\analyst_upside_retail_executable.json"
H = 20
Ns = [5, 10, 20, 50]  # 固定 N + "decile"(top10% 基线)
ACCOUNT = 500_000      # 鳄鱼账户规模
SECTOR_CAP = 2         # 缺陷2: 单行业上限只数
RETAIL_COST = 0.002    # 零售往返成本(纯费用, 无流动性冲击)
RETAIL_COST_HI = 0.003 # 零售+最低佣金/滑点

t0 = time.time()
bt = FactorBacktester(horizon=5)
df = bt._data()["df"]
SINCE = fl.FACTORS["analyst_upside"]["available_since"]
df = df.copy()
df["f"] = fl._analyst_upside(df).values
df = df[df["date"] >= SINCE].copy()
print(f"loaded {len(df)} rows in {time.time()-t0:.0f}s", flush=True)

dfa = _add_calendar_aligned_forward(df, H, entry_lag=1)
dfa["fwd_close"] = _sellable_exit_close(dfa, H)
dfa["fwd_ret"] = dfa["fwd_close"] / dfa["entry_open"] - 1.0
lim = np.where(dfa["is_st"], 5.0, [limit_pct(cd, 0) for cd in dfa["code"]])
buyable = dfa["entry_chg"].fillna(0) < (lim - 0.3)
dfa = dfa[dfa["fwd_ret"].notna() & buyable].copy()
amt = dfa["amount"].where(dfa["amount"] > 0)
daily_med = dfa.groupby("date")["amount"].transform("median")
dfa["cost_dyn"] = (BASE_COST + ILLIQ_COST * (daily_med / amt)).clip(upper=COST_CAP)

# 交易日序 + pos(用于换手率: t vs t+h)
dates = sorted(dfa["date"].unique().tolist())
pos_of = {d: i for i, d in enumerate(dates)}


def stat(s):
    s = s.dropna()
    if len(s) == 0:
        return None
    m = float(s.mean()); sd = float(s.std(ddof=1))
    t = m / sd * np.sqrt(len(s)) if sd > 0 else 0.0
    return (m, t, int(len(s)))


def sector_capped(g, N, cap):
    """每行业最多 cap 只, 再取全局 top N。"""
    g = g.copy()
    g["_ind_rank"] = g.groupby("industry")["f"].rank(ascending=False, method="first")
    cand = g[g["_ind_rank"] <= cap]
    return cand.nlargest(N, "f")


def run_one(sel_mode):
    """sel_mode: int N = 固定 top N; str 'decile' = top10%."""
    rows = []
    turnover_pairs = []   # (overlap) per 相邻重平衡日
    topN_codes = {}       # pos -> set(codes) 供换手
    sector_max = []       # 每日 top-N 最大单行业只数
    for d, g in dfa.groupby("date", sort=False):
        g = g[g["f"].notna()]
        if len(g) < 30:
            continue
        bench = g["fwd_ret"].mean()
        if sel_mode == "decile":
            rk = g["f"].rank(pct=True)
            sel = g[rk >= 0.9]
            N = len(sel)
        else:
            sel = g.nlargest(sel_mode, "f")
            N = sel_mode
        if len(sel) < 5:
            continue
        top_gross = sel["fwd_ret"].mean()
        # 缺陷1: 最小交易单位, budget = 500k / N, close_nom 真实价
        budget = ACCOUNT / max(N, 1)
        exec_mask = sel["close_nom"].notna() & (sel["close_nom"] * 100 <= budget)
        sel_exec = sel[exec_mask]
        # 缺陷2: 单行业 <= SECTOR_CAP
        sel_cap = sector_capped(g, N, SECTOR_CAP) if N >= SECTOR_CAP else sel
        # 缺陷3: 行业集中度量(top-N 最大单行业只数)
        if len(sel):
            sector_max.append(int(sel["industry"].value_counts().max()))
        # 换手率: 记录 top-N 代码集合(pos)
        p = pos_of[d]
        topN_codes[p] = set(sel["code"])
        rows.append({
            "date": d, "pos": p, "year": str(d)[:4], "N": N,
            "excess": top_gross - bench,
            "net_dyn": (top_gross - sel["cost_dyn"].mean()) - bench,
            "net_retail": (top_gross - RETAIL_COST) - bench,
            "net_retail_hi": (top_gross - RETAIL_COST_HI) - bench,
            "net_minlot": (sel_exec["fwd_ret"].mean() - RETAIL_COST) - bench if len(sel_exec) >= 5 else np.nan,
            "net_sectorcap": (sel_cap["fwd_ret"].mean() - RETAIL_COST) - bench if len(sel_cap) >= 5 else np.nan,
            "n_sel": len(sel), "n_exec": len(sel_exec),
        })
    r = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    # 换手率: 相邻重平衡日 (pos vs pos+H) 的代码重叠
    overlaps = []
    for p, codes in topN_codes.items():
        q = p + H
        if q in topN_codes:
            both = codes & topN_codes[q]
            overlaps.append(len(both) / max(len(codes), 1))
    turnover = 1.0 - (float(np.mean(overlaps)) if overlaps else 0.0)
    split = int(len(r) * 0.6)
    tr, te = r.iloc[:split], r.iloc[split:]
    sm_max = float(np.mean(sector_max)) if sector_max else 0.0
    return {
        "full_net_dyn": stat(r["net_dyn"]), "test_net_dyn": stat(te["net_dyn"]),
        "test_net_retail": stat(te["net_retail"]), "test_net_retail_hi": stat(te["net_retail_hi"]),
        "test_net_minlot": stat(te["net_minlot"]), "test_net_sectorcap": stat(te["net_sectorcap"]),
        "test_gross": stat(te["excess"]),
        "turnover": round(turnover, 3), "sector_max_avg": round(sm_max, 2),
        "avg_n": round(float(r["N"].mean()), 1), "avg_n_exec": round(float(r["n_exec"].mean()), 1),
        "exec_drop_rate": round(float(1.0 - r["n_exec"].sum() / r["n_sel"].sum()), 3),
    }


def fmt(s):
    return f"{s[0]:+.4f}(t={s[1]:+.2f})" if s else "   -"


print(f"\n=== analyst_upside 零售可执行性 (h={H}, 500k账户) ===")
out = {}
for mode in Ns + ["decile"]:
    t1 = time.time()
    res = run_one(mode)
    label = f"top{mode}" if mode != "decile" else "top10%"
    out[label] = res
    print(f"\n[{label:8s}] 换手={res['turnover']:.0%} 行业集中(max单行业均={res['sector_max_avg']:.1f}只) "
          f"可执行{res['avg_n_exec']:.0f}/{res['avg_n']:.0f}只(滤掉{res['exec_drop_rate']:.0%})", flush=True)
    print(f"   毛test       {fmt(res['test_gross'])}")
    print(f"   净动态test   {fmt(res['test_net_dyn'])}   (净full {fmt(res['full_net_dyn'])})")
    print(f"   净零售0.2%test {fmt(res['test_net_retail'])}")
    print(f"   净零售0.3%test {fmt(res['test_net_retail_hi'])}")
    print(f"   净+一手test  {fmt(res['test_net_minlot'])}")
    print(f"   净+行业cap2  {fmt(res['test_net_sectorcap'])}", flush=True)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print(f"\nsaved {OUT} (耗时 {time.time()-t0:.0f}s)", flush=True)
