"""裂缝1 咬: dt_inst_net 的 alpha 是「成员资格」还是「排序」?

当前 backtester 的 bench_ret = 覆盖子集均值(龙虎榜+机构, 约 -0.64% 负收益),
不是全市场等权(见 factor_backtester._backtest_series L764: g 已 f.notna() 过滤)。
所以 +1.13% 超额 = top_decile vs 龙虎榜子集均值, 被负基准放大。

本脚本把 dt_inst_net 的前向收益拆成 6 组, 对全市场等权(真基准)重估:
  bench_full    = 全市场等权 fwd_ret
  bench_subset  = 覆盖子集(龙虎榜+机构)等权 fwd_ret
  net_buy       = factor>0 (机构净买) 等权 fwd_ret
  net_sell      = factor<0 (机构净卖) 等权 fwd_ret
  top_decile    = rank>=0.9 等权 fwd_ret
  bot_decile    = rank<=0.1 等权 fwd_ret

回答裂缝1: 等权买成员(net_buy vs 全市场)是否净超额不缩水? 排序(top vs net_buy)是否还有增量?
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
    _load_qfq, _load_st_codes, _load_delist, _load_industry,
    _add_calendar_aligned_forward, _sellable_exit_close,
    BASE_COST, ILLIQ_COST, COST_CAP, _spearman,
)
from src.analysis.limit_up import limit_pct
import src.agent.factor_library as fl

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = fl.FACTORS["dt_inst_net"]["available_since"]  # 2016-01-04

t0 = time.time()
c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")
df = _load_qfq(c)
st = _load_st_codes(c); dl = _load_delist(c); ind = _load_industry(c)
c.close()
df["is_st"] = df["code"].isin(st)
df["delist"] = df["code"].map(dl).fillna("9999-12-31")
df["industry"] = df["code"].map(ind).fillna("未知")
df = df[df["date"] < df["delist"]].copy()
df = df[df["date"] >= SINCE].copy()
print(f"loaded {len(df)} rows in {time.time()-t0:.0f}s", flush=True)

DAYS = [5, 10, 20]
H = [5, 10, 20]

# 因子(每股, 与 h 无关), 直接在 df 上加列(位置对齐安全: 同 df 顺序)
for d in DAYS:
    df[f"f{d}"] = fl._dt_inst_net(df, d).values

results = {}
for h in H:
    t1 = time.time()
    dfa = _add_calendar_aligned_forward(df, h, entry_lag=1)
    dfa["fwd_close"] = _sellable_exit_close(dfa, h)
    dfa["fwd_ret"] = dfa["fwd_close"] / dfa["entry_open"] - 1.0
    lim = np.where(dfa["is_st"], 5.0, [limit_pct(cd, 0) for cd in dfa["code"]])
    buyable = dfa["entry_chg"].fillna(0) < (lim - 0.3)
    dfa = dfa[dfa["fwd_ret"].notna() & buyable].copy()
    # 动态成本(买入组扣除, 同 backtester 缺陷3b)
    amt = dfa["amount"].where(dfa["amount"] > 0)
    daily_med = dfa.groupby("date")["amount"].transform("median")
    dfa["cost"] = (BASE_COST + ILLIQ_COST * (daily_med / amt)).clip(upper=COST_CAP)

    for d in DAYS:
        rows = []
        for dt, g in dfa.groupby("date", sort=False):
            if len(g) < 30:
                continue
            bench_full = g["fwd_ret"].mean()
            g2 = g[g[f"f{d}"].notna()]
            if len(g2) < 10:
                continue
            rk = g2[f"f{d}"].rank(pct=True)
            nb = g2[g2[f"f{d}"] > 0]
            ns = g2[g2[f"f{d}"] < 0]
            top = g2[rk >= 0.9]
            bot = g2[rk <= 0.1]
            rows.append({
                "date": dt,
                "bench_full": bench_full,
                "bench_subset": g2["fwd_ret"].mean(),
                "net_buy": nb["fwd_ret"].mean() if len(nb) else np.nan,
                "net_buy_cost": nb["cost"].mean() if len(nb) else np.nan,
                "net_sell": ns["fwd_ret"].mean() if len(ns) else np.nan,
                "top": top["fwd_ret"].mean() if len(top) else np.nan,
                "top_cost": top["cost"].mean() if len(top) else np.nan,
                "bot": bot["fwd_ret"].mean() if len(bot) else np.nan,
                "n_subset": len(g2), "n_buy": len(nb), "n_top": len(top),
                "ic": _spearman(g2[f"f{d}"].values, g2["fwd_ret"].values),
            })
        results[(d, h)] = pd.DataFrame(rows)
    print(f"  h={h} done in {time.time()-t1:.0f}s", flush=True)


def stat(s):
    s = s.dropna()
    if len(s) == 0:
        return float("nan"), float("nan"), 0
    m = s.mean(); sd = s.std(ddof=1)
    t = m / sd * np.sqrt(len(s)) if sd > 0 else 0.0
    return m, t, len(s)


print("\n=== dt_inst_net 裂缝1 分解 (vs 全市场等权) ===")
print("membership = net_buy(净) - bench_full | ranking = top(净) - net_buy(净) | top_excess = top(净) - bench_full")
out = {}
for (d, h), r in sorted(results.items()):
    if len(r) == 0:
        continue
    nb_net = r["net_buy"] - r["net_buy_cost"]
    top_net = r["top"] - r["top_cost"]
    mb = nb_net - r["bench_full"]
    rk = top_net - nb_net
    topx = top_net - r["bench_full"]
    subx = r["bench_subset"] - r["bench_full"]
    mm, mt, mn = stat(mb); rm, rt, _ = stat(rk); tm, tt, _ = stat(topx); sm, st_, _ = stat(subx)
    line = (f"d={d:2d} h={h:2d} | membership {mm:+.3f}% t={mt:+.2f}(n={mn}) | "
            f"ranking {rm:+.3f}% t={rt:+.2f} | top_excess {tm:+.3f}% t={tt:+.2f} | "
            f"subset_vs_mkt {sm:+.3f}% t={st_:+.2f} | ic={r['ic'].mean():+.4f} | "
            f"n_subset/day={r['n_subset'].mean():.0f} n_buy/day={r['n_buy'].mean():.0f} n_top/day={r['n_top'].mean():.0f}")
    print(line)
    print(f"       毛收益: full={r['bench_full'].mean():+.3f}% subset={r['bench_subset'].mean():+.3f}% "
          f"buy={r['net_buy'].mean():+.3f}% sell={r['net_sell'].mean():+.3f}% "
          f"top={r['top'].mean():+.3f}% bot={r['bot'].mean():+.3f}%")
    out[f"{d}_{h}"] = {
        "membership_excess": round(mm, 5), "membership_t": round(mt, 3),
        "ranking_excess": round(rm, 5), "ranking_t": round(rt, 3),
        "top_excess": round(tm, 5), "top_t": round(tt, 3),
        "subset_vs_mkt": round(sm, 5),
        "ic_mean": round(float(r["ic"].mean()), 5),
        "gross_full": round(float(r["bench_full"].mean()), 5),
        "gross_subset": round(float(r["bench_subset"].mean()), 5),
        "gross_buy": round(float(r["net_buy"].mean()), 5),
        "gross_sell": round(float(r["net_sell"].mean()), 5),
        "gross_top": round(float(r["top"].mean()), 5),
        "gross_bot": round(float(r["bot"].mean()), 5),
    }

with open(r"C:/Users/<USER>\finagent\scripts\bite_dt_inst_net_membership.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print("\nsaved bite_dt_inst_net_membership.json", flush=True)
