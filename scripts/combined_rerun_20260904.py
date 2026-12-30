"""「一起重跑」09-04: 两个收尾一起跑, 出「可下真金白银」定案。

Part A (Task #56): analyst_upside 复权口径修复对比
  旧口径(buggy) = (tp 未复权 − close_qfq 前复权)/close_qfq  → 高股息/早期年份 upside 被系统性高估
  新口径(fixed) = (tp 未复权 − close_nom 未复权)/close_nom   → 同坐标系相减
  跑 h=5/10/20, 报 full+test 超额/t/ic/覆盖, 看「仅 h20 活 t=9.68」修后是否还活(红利β马甲嫌疑)。

Part B: dt_inst_net d=5 的 sub-period 稳定性(退化验证)
  top_excess(vs 全市场, 净扣费) / membership / ranking 按 full + train(前60%) + test(后40%) + 分年,
  回答「+0.9% 是 2016-2020 历史红利还是近年仍活」。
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
    FactorBacktester, _load_qfq, _load_st_codes, _load_delist, _load_industry,
    _add_calendar_aligned_forward, _sellable_exit_close,
    BASE_COST, ILLIQ_COST, COST_CAP, _spearman,
)
from src.analysis.limit_up import limit_pct
import src.agent.factor_library as fl

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = r"C:/Users/<USER>\finagent\scripts\combined_rerun_20260904.json"

t0 = time.time()
bt = FactorBacktester(horizon=5)
data = bt._data()
df = data["df"]
# 未复权 close(修复 analyst_upside 分母用)
c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")
nom = pd.read_sql_query("SELECT code, date, close AS close_nom FROM stock_daily", c)
c.close()
df = df.merge(nom, on=["code", "date"], how="left")
print(f"loaded {len(df)} rows in {time.time()-t0:.0f}s", flush=True)

# ────────────────────────────────────────────────────────────────
# Part A: analyst_upside 复权修复对比
# ────────────────────────────────────────────────────────────────
SINCE_A = fl.FACTORS["analyst_upside"]["available_since"]

def _upside(d, close_col):
    tp = d["analyst_tp"].where(d["analyst_tp"] > 0)
    return (tp - d[close_col]) / d[close_col]

print("\n=== Part A: analyst_upside 复权修复 (buggy=close_qfq vs fixed=close_nom) ===")
partA = {}
for h in [5, 10, 20]:
    for label, col in [("buggy", "close"), ("fixed", "close_nom")]:
        fv = _upside(df, col)
        r, raw, audit, contract = bt._backtest_series(df, fv, SINCE_A, "high", 0.10, h)
        if len(r) == 0:
            print(f"  h={h} {label}: 无样本")
            continue
        summ = bt._summarize_rows(r, raw)
        te = summ["test"]; fu = summ["full"]
        partA[f"{label}_h{h}"] = {
            "full_excess": round(fu.get("excess_per_horizon", 0), 5),
            "full_t": round(fu.get("excess_t", 0), 3),
            "test_excess": round(te.get("excess_per_horizon", 0), 5),
            "test_t": round(te.get("excess_t", 0), 3),
            "test_ic": round(te.get("ic_mean", 0) or 0, 5),
            "coverage": round(fu.get("coverage", 0) or 0, 4),
            "n_dates": fu.get("n_dates"),
        }
        print(f"  h={h:2d} {label:5s} | full {fu.get('excess_per_horizon',0):+.5f} (t={fu.get('excess_t',0):+.2f}) "
              f"| test {te.get('excess_per_horizon',0):+.5f} (t={te.get('excess_t',0):+.2f}) "
              f"| ic={te.get('ic_mean',0):+.4f} | cov={fu.get('coverage',0):.1%} | n={fu.get('n_dates')}")
    # 修复前后 test 超额差
    b = partA.get(f"buggy_h{h}", {}).get("test_excess")
    f_ = partA.get(f"fixed_h{h}", {}).get("test_excess")
    if b is not None and f_ is not None:
        print(f"       → 修复净变化: test 超额 {b:+.5f} → {f_:+.5f} (Δ {f_-b:+.5f})")

# ────────────────────────────────────────────────────────────────
# Part B: dt_inst_net d=5 sub-period 稳定性
# ────────────────────────────────────────────────────────────────
print("\n=== Part B: dt_inst_net d=5 sub-period (top_excess vs 全市场, 净扣费) ===")
df["f5"] = fl._dt_inst_net(df, 5).values
partB = {}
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
        g2 = g[g["f5"].notna()]
        if len(g2) < 10:
            continue
        rk = g2["f5"].rank(pct=True)
        nb = g2[g2["f5"] > 0]
        top = g2[rk >= 0.9]
        nb_net = nb["fwd_ret"].mean() - nb["cost"].mean() if len(nb) else np.nan
        top_net = top["fwd_ret"].mean() - top["cost"].mean() if len(top) else np.nan
        rows.append({
            "date": dt, "year": str(dt)[:4],
            "bench_full": bench_full,
            "membership": nb_net - bench_full,
            "ranking": top_net - nb_net,
            "top_excess": top_net - bench_full,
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
    partB[f"h{h}"] = {
        "full": agg(r["top_excess"]),
        "train": agg(tr["top_excess"]),
        "test": agg(te["top_excess"]),
        "full_membership": agg(r["membership"]),
        "full_ranking": agg(r["ranking"]),
        "by_year_top_excess": years,
    }
    yr = " ".join(f"{y}:{years[y]['excess'] if years[y] else 'nan':+.4f}" for y in sorted(years))
    print(f"  h={h:2d} | top_excess: full {agg(r['top_excess'])['excess']:+.5f}(t={agg(r['top_excess'])['t']:+.2f}) "
          f"| train {agg(tr['top_excess'])['excess']:+.5f}(t={agg(tr['top_excess'])['t']:+.2f}) "
          f"| test {agg(te['top_excess'])['excess']:+.5f}(t={agg(te['top_excess'])['t']:+.2f})")
    print(f"       分年 top_excess: {yr}")
    print(f"       (membership full {agg(r['membership'])['excess']:+.5f} | ranking full {agg(r['ranking'])['excess']:+.5f})")
    print(f"  h={h} done in {time.time()-t1:.0f}s", flush=True)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump({"partA": partA, "partB": partB}, f, ensure_ascii=False, indent=2)
print(f"\nsaved {OUT}", flush=True)
