"""最后一刀(轻量版): analyst_upside 覆盖子集 vs 全市场 漂移检查。

回答 combined_rerun 留下的缺口: analyst_upside 的 test +0.756%(h20) 是「vs 覆盖子集」的超额,
会不会像 dt_inst_net 的龙虎榜子集那样——子集本身 2022 后崩 vs 全市场, 把「垃圾堆里最不臭」当 alpha?

轻量设计(规避前两次大内存脚本被睡眠 kill):
  - 只读 stock_daily_qfq 的 code,date,close(3列~1.5GB), close-to-close h=20 前向收益。
  - 覆盖标记复用 factor_backtester._asof_join_analyst 精确复刻: analyst_tp=最新一份研报的
    max_price 均值(前向填充, 最新研报无目标价则 NaN 覆盖中断)——这是 backtester 26.8% 的口径,
    而非「曾有过目标价就永久覆盖」(那会是 ~73%)。
  - 排序增量(ranking=+0.756% test)已由 backtester 给出, 本脚本只补「子集 vs 市场」这一环。

输出: subset_excess = 覆盖子集等权 fwd - 全市场等权 fwd, 按 full/train(前60%)/test(后40%)/分年。
"""
import sys, sqlite3, time, json

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, r"C:/Users/<USER>\finagent")
import numpy as np
import pandas as pd
from src.agent.factor_backtester import _asof_join_analyst

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = r"C:/Users/<USER>\finagent\scripts\bite_analyst_upside_subset_drift.json"
H = 20

t0 = time.time()
c = sqlite3.connect(DB)
c.execute("PRAGMA busy_timeout=5000")

# 1. 全市场前复权 close(轻量, 只 3 列; date 保持字符串供 _asof_join_analyst 用)
df = pd.read_sql_query(
    "SELECT code, date, close FROM stock_daily_qfq WHERE close>0 ORDER BY code, date", c)
df = df[~df["code"].str.startswith(("5", "1"))].reset_index(drop=True)

# 送转断点守卫(|ret|>30% 且非新股首日 → close 置 NaN), 与 _load_qfq 同
_grp = df.groupby("code", sort=False)["close"]
_prev = _grp.shift(1)
_ret = df["close"] / _prev - 1
_broken = (_ret.abs() > 0.30) & _prev.notna()
if _broken.any():
    df.loc[_broken, "close"] = np.nan

# 2. 前向收益 close[t+H]/close[t]-1 (交易日对齐)
df["fwd"] = df.groupby("code")["close"].shift(-H) / df["close"] - 1.0

# 3. 覆盖标记: 复用 _asof_join_analyst 精确复刻 analyst_tp 前向填充
ar = pd.read_sql_query(
    "SELECT code, report_date, rating_score, max_price, min_price FROM analyst_rating", c)
c.close()
ar = ar.dropna(subset=["rating_score", "max_price"], how="all")
ar = (ar.groupby(["code", "report_date"], as_index=False)
        .agg(analyst_score=("rating_score", "mean"), analyst_tp=("max_price", "mean"))
        .sort_values(["code", "report_date"]))
trading_dates = np.array(sorted(df["date"].unique()))
dt_rep = pd.to_datetime(ar["report_date"]).values
pos = np.searchsorted(trading_dates.astype("datetime64[ns]"), dt_rep, side="right")  # 盘后→次日可用(PIT 铁律) # pit-lint: 已知例外已核(独立漂移审计脚本, 不 import factor_backtester 重依赖)
pos = np.minimum(pos, len(trading_dates) - 1)
ar["signal_date"] = trading_dates[pos]
df = _asof_join_analyst(df, ar)
df["covered"] = df["analyst_tp"] > 0  # 与 _analyst_upside 的 where(tp>0) 一致

cov_frac = df["covered"].mean()
print(f"loaded {len(df)} rows in {time.time()-t0:.0f}s | coverage={cov_frac:.1%} "
      f"(backtester 报 26.8%)", flush=True)

# 4. 逐日子集漂移
rows = []
for dt, g in df.groupby("date", sort=False):
    g = g[g["fwd"].notna()]
    if len(g) < 30:
        continue
    bench_full = g["fwd"].mean()
    g2 = g[g["covered"]]
    if len(g2) < 30:
        continue
    rows.append({
        "date": dt, "year": int(str(dt)[:4]),
        "bench_full": bench_full,
        "subset_mean": g2["fwd"].mean(),
        "subset_excess": g2["fwd"].mean() - bench_full,
        "n_cov": len(g2), "n_all": len(g),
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
years_sub = {y: agg(g["subset_excess"]) for y, g in r.groupby("year")}

a = agg(r["subset_excess"]); at = agg(tr["subset_excess"]); ae = agg(te["subset_excess"])
print("\n=== analyst_upside 覆盖子集 vs 全市场 (close-to-close 毛收益, h=20) ===")
print(f"subset_excess  full {a['excess']:+.5f}(t={a['t']:+.2f}) n={a['n']}")
print(f"               train {at['excess']:+.5f}(t={at['t']:+.2f}) | test {ae['excess']:+.5f}(t={ae['t']:+.2f})")
yr2 = " ".join(f"{y}:{years_sub[y]['excess'] if years_sub[y] else 'nan':+.4f}" for y in sorted(years_sub))
print(f"分年 subset_excess: {yr2}")
print(f"(n_cov/day={r['n_cov'].mean():.0f} n_all/day={r['n_all'].mean():.0f})")

out = {
    "H": H, "note": "close-to-close 毛收益, 覆盖子集等权 - 全市场等权, 未扣成本; 排序增量见 backtester",
    "coverage": round(cov_frac, 4),
    "full": a, "train": at, "test": ae,
    "by_year_subset_excess": years_sub,
}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2, default=str)
print(f"\nsaved {OUT}", flush=True)
