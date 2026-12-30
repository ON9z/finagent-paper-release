"""第1步: analyst_upside 集中化重验 — top 5/10/20/50 只 vs top-decile 基线。

反面①: backtest 的 +0.756%(h20 test) 是「top 10% ≈ 114 只」的理论值, 500k 账户等权=¥4300/只
不可交易。真部署只能选 top 5-20 只。本脚本验证「集中化是否杀 alpha」:

对每个固定 N ∈ {5,10,20,50} 和基线(top 10% decile):
  逐日取 analyst_upside 最高的 N 只(或 top 10%), 算毛/净超额 vs 覆盖子集均值,
  按 full / train(前60%) / test(后40%) 报 mean / t / win_rate / avg n_sel。

口径: 毛 excess = top_ret - bench_ret; 净 excess_net = (top_ret - cost_top) - bench_ret(可下真金白银)。
h=20(信号唯一活的 horizon)。成本=动态成本(BASE+ILLIQ, 与 backtester 一致)。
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

OUT = r"C:/Users/<USER>\finagent\scripts\analyst_upside_concentration.json"
H = 20
Ns = [5, 10, 20, 50]  # 固定 N 只 + "decile"(top 10% 基线)

t0 = time.time()
bt = FactorBacktester(horizon=5)
df = bt._data()["df"]
SINCE = fl.FACTORS["analyst_upside"]["available_since"]
df = df.copy()
df["f"] = fl._analyst_upside(df).values
df = df[df["date"] >= SINCE].copy()
print(f"loaded {len(df)} rows in {time.time()-t0:.0f}s", flush=True)

# 前向收益 + 动态成本(与 _backtest_series 一致)
dfa = _add_calendar_aligned_forward(df, H, entry_lag=1)
dfa["fwd_close"] = _sellable_exit_close(dfa, H)
dfa["fwd_ret"] = dfa["fwd_close"] / dfa["entry_open"] - 1.0
lim = np.where(dfa["is_st"], 5.0, [limit_pct(cd, 0) for cd in dfa["code"]])
buyable = dfa["entry_chg"].fillna(0) < (lim - 0.3)
dfa = dfa[dfa["fwd_ret"].notna() & buyable].copy()
amt = dfa["amount"].where(dfa["amount"] > 0)
daily_med = dfa.groupby("date")["amount"].transform("median")
dfa["cost"] = (BASE_COST + ILLIQ_COST * (daily_med / amt)).clip(upper=COST_CAP)

def agg(s):
    s = s.dropna()
    if len(s) == 0:
        return None
    m = s.mean(); sd = s.std(ddof=1)
    t = m / sd * np.sqrt(len(s)) if sd > 0 else 0.0
    return {"excess": round(m, 5), "t": round(t, 3), "n": int(len(s))}

def run_one(sel_mode):
    """sel_mode: int N = 固定取 top N 只; str 'decile' = top 10%."""
    rows = []
    for dt, g in dfa.groupby("date", sort=False):
        g = g[g["f"].notna()]
        if len(g) < 30:
            continue
        bench = g["fwd_ret"].mean()
        if sel_mode == "decile":
            rk = g["f"].rank(pct=True)
            sel = g[rk >= 0.9]
        else:
            sel = g.nlargest(sel_mode, "f")
        if len(sel) < 5:
            continue
        top_gross = sel["fwd_ret"].mean()
        top_net = top_gross - sel["cost"].mean()
        rows.append({
            "date": dt, "year": str(dt)[:4],
            "excess": top_gross - bench,
            "excess_net": top_net - bench,
            "n_sel": len(sel),
        })
    r = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    split = int(len(r) * 0.6)
    tr, te = r.iloc[:split], r.iloc[split:]
    win = (r["excess_net"] > 0).mean()
    return {
        "full_gross": agg(r["excess"]), "full_net": agg(r["excess_net"]),
        "train_net": agg(tr["excess_net"]), "test_net": agg(te["excess_net"]),
        "test_gross": agg(te["excess"]),
        "win_rate": round(float(win), 3), "n_sel_avg": round(float(r["n_sel"].mean()), 1),
    }

print(f"\n=== analyst_upside 集中化 (h={H}, 净=扣动态成本) ===")
out = {}
for mode in Ns + ["decile"]:
    t1 = time.time()
    res = run_one(mode)
    label = f"top{mode}" if mode != "decile" else "top10%(基线)"
    out[label] = res
    fg = res["full_net"]; tn = res["test_net"]; tg = res["test_gross"]
    print(f"  {label:14s} | 净 full {fg['excess']:+.5f}(t={fg['t']:+.2f}) "
          f"| 净 train {res['train_net']['excess']:+.5f} | 净 test {tn['excess']:+.5f}(t={tn['t']:+.2f}) "
          f"| 毛 test {tg['excess']:+.5f} | 胜率 {res['win_rate']:.1%} | n={res['n_sel_avg']:.0f}只/日", flush=True)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print(f"\nsaved {OUT}", flush=True)
