"""最后一刀: analyst_upside(修复后) vs 全市场 + sub-period。

补 combined_rerun 的缺口: Part A 只报了 vs 分析师覆盖子集(26.8%大盘股)的 excess,
没查「覆盖子集本身 2022 后是否崩 vs 全市场」——这正是 dt_inst_net 的死法(龙虎榜子集崩)。
本脚本对 analyst_upside(修复后=close_nom 分母)做 Part B 同款分解:
  subset_excess = 覆盖子集 vs 全市场 (子集本身是否跑赢市场?)
  ranking       = top decile vs 覆盖子集 (排序增量)
  top_excess    = top decile vs 全市场 (净扣费, 可下真金白银的诚实口径)
按 full / train(前60%) / test(后40%) / 分年 拆。
"""
import sys, os, sqlite3, time, json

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

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = r"C:/Users/<USER>\finagent\scripts\bite_analyst_upside_vs_market.json"

t0 = time.time()
bt = FactorBacktester(horizon=5)
df = bt._data()["df"]
c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")
nom = pd.read_sql_query("SELECT code, date, close AS close_nom FROM stock_daily", c)
c.close()
df = df.merge(nom, on=["code", "date"], how="left")
SINCE = fl.FACTORS["analyst_upside"]["available_since"]
df = df[df["date"] >= SINCE].copy()
# 修复后因子: (tp 未复权 - close_nom 未复权) / close_nom
tp = df["analyst_tp"].where(df["analyst_tp"] > 0)
df["f"] = (tp - df["close_nom"]) / df["close_nom"]
print(f"loaded {len(df)} rows in {time.time()-t0:.0f}s", flush=True)

out = {}
for h in [5, 10, 20]:
    t1 = time.time()
    dfa = _add_calendar_aligned_forward(df, h, entry_lag=1)
    dfa["fwd_close"] = _sellable_exit_close(dfa, h)
    dfa["fwd_ret"] = dfa["fwd_close"] / dfa["entry_open"] - 1.0
    lim = np.where(dfa["is_st"], 5.0, [limit_pct(cd, 0) for cd in dfa["code"]])
    buyable = dfa["entry_chg"].fillna(0) < (lim - 0.3)
    dfa = dfa[dfa["fwd_ret"].notna() & buyable].copy()
    amt = dfa["amount"].where(dfa["amount"] > 0)
    daily_med = dfa.groupby("date")["amount"].transform("median")
    dfa["cost"] = (BASE_COST + ILLIQ_COST * (daily_med / amt)).clip(upper=COST_CAP)

    rows = []
    for dt, g in dfa.groupby("date", sort=False):
        if len(g) < 30:
            continue
        bench_full = g["fwd_ret"].mean()
        g2 = g[g["f"].notna()]
        if len(g2) < 30:
            continue
        rk = g2["f"].rank(pct=True)
        top = g2[rk >= 0.9]
        top_net = top["fwd_ret"].mean() - top["cost"].mean() if len(top) else np.nan
        rows.append({
            "date": dt, "year": str(dt)[:4],
            "bench_full": bench_full,
            "subset_excess": g2["fwd_ret"].mean() - bench_full,
            "ranking": top_net - (g2["fwd_ret"].mean() - g2["cost"].mean()),
            "top_excess": top_net - bench_full,
            "n_cov": len(g2), "n_top": len(top),
        })
    r = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)

    def agg(s):
        s = s.dropna()
        if len(s) == 0:
            return None
        m = s.mean(); sd = s.std(ddof=1)
        t = m / sd * np.sqrt(len(s)) if sd > 0 else 0.0
        return {"excess": round(m, 5), "t": round(t, 3), "n": int(len(s))}

    split = int(len(r) * 0.6)
    tr, te = r.iloc[:split], r.iloc[split:]
    years = {y: agg(g["top_excess"]) for y, g in r.groupby("year")}
    out[f"h{h}"] = {
        "full_top": agg(r["top_excess"]),
        "train_top": agg(tr["top_excess"]),
        "test_top": agg(te["top_excess"]),
        "full_subset": agg(r["subset_excess"]),
        "train_subset": agg(tr["subset_excess"]),
        "test_subset": agg(te["subset_excess"]),
        "full_ranking": agg(r["ranking"]),
        "test_ranking": agg(te["ranking"]),
        "by_year_top": years,
    }
    print(f"  h={h:2d} | top_excess: full {agg(r['top_excess'])['excess']:+.5f}(t={agg(r['top_excess'])['t']:+.2f}) "
          f"| train {agg(tr['top_excess'])['excess']:+.5f} | test {agg(te['top_excess'])['excess']:+.5f}(t={agg(te['top_excess'])['t']:+.2f})")
    print(f"       subset_excess: full {agg(r['subset_excess'])['excess']:+.5f} | train {agg(tr['subset_excess'])['excess']:+.5f} | test {agg(te['subset_excess'])['excess']:+.5f}(t={agg(te['subset_excess'])['t']:+.2f})")
    print(f"       ranking: full {agg(r['ranking'])['excess']:+.5f} | test {agg(te['ranking'])['excess']:+.5f}(t={agg(te['ranking'])['t']:+.2f})")
    yr = " ".join(f"{y}:{years[y]['excess'] if years[y] else 'nan':+.4f}" for y in sorted(years))
    print(f"       分年 top_excess: {yr}")
    print(f"       (n_cov/day={r['n_cov'].mean():.0f} n_top/day={r['n_top'].mean():.0f})")
    print(f"  h={h} done in {time.time()-t1:.0f}s", flush=True)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print(f"\nsaved {OUT}", flush=True)
