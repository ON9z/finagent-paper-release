# -*- coding: utf-8 -*-
"""#198 板块因子遗漏清单重审(是否真死)。

补三块遗漏: ①lookback 窗口扫描 5/10/20/60/120; ②选股比例 5%/10%/20%; ③权重方案(等权/市值权/逆波动率)。
结论 gate 铁律: 只要任一 (窗口×比例×权重×方向) 组合出「净正且 NW t>=2」, 板块因子的死亡结论就要撤回重审。

口径与 factor_backtester 一致: 入场 open[t+1](T+1), 出场 close[t+h], 扣 Amihud 动态成本; net=扣费超额。
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import factor_backtester as fb
from src.agent import factor_library as fl
from src.agent import regime_invariance as ri

H = 20
LOOKBACKS = [5, 10, 20, 60, 120]
SELECTIONS = [0.05, 0.10, 0.20]

# 直接用原始计算函数绕过 params 校验(days>60 的 120 扫描需要)
_COMPUTE = {"sector_ret": fl._sector_ret, "sector_rel_ret": fl._sector_rel_ret}

bt = fb.FactorBacktester(horizon=H)
df = bt._data()["df"]
print(f"df 行数={len(df)}", flush=True)


def _net_stats(excess_net, lags=H):
    v = np.asarray(excess_net, dtype=float)
    v = v[~np.isnan(v)]
    if len(v) < 20:
        return None
    t, _ = ri.newey_west_t(v, lags)
    return {"n": int(len(v)), "mean%": 100 * v.mean(), "ir": v.mean() / v.std(),
            "nw_t": t}


def _backtest(factor, direction, days, selection):
    since = fl.FACTORS[factor]["available_since"]
    fv = _COMPUTE[factor](df, days)
    r, raw, audit, contract = bt._backtest_series(df, fv, since, direction, selection, H)
    return _net_stats(r["excess_net"].values)


# ── ① lookback 扫描(selection=0.10) ────────────────────────────────────
print("\n=== ① lookback 窗口扫描 (selection=0.10, h=20) ===", flush=True)
for factor in ("sector_ret", "sector_rel_ret"):
    for direction in ("high", "low"):
        print(f"\n{factor} [{direction}]:", flush=True)
        for d in LOOKBACKS:
            s = _backtest(factor, direction, d, 0.10)
            if s:
                print(f"  days={d:3d}: n={s['n']:4d} net={s['mean%']:+6.3f}% ir={s['ir']:+6.3f} NWt={s['nw_t']:+6.2f}",
                      flush=True)
            else:
                print(f"  days={d:3d}: 样本不足", flush=True)

# ── ② selection 扫描(days=默认: sector_ret=20, sector_rel_ret=10) ──────
print("\n=== ② selection 比例扫描 (h=20) ===", flush=True)
for factor, dd in (("sector_ret", 20), ("sector_rel_ret", 10)):
    for direction in ("high", "low"):
        print(f"\n{factor} [{direction}] days={dd}:", flush=True)
        for sel in SELECTIONS:
            s = _backtest(factor, direction, dd, sel)
            if s:
                print(f"  sel={sel:4.2f}: n={s['n']:4d} net={s['mean%']:+6.3f}% ir={s['ir']:+6.3f} NWt={s['nw_t']:+6.2f}",
                      flush=True)
            else:
                print(f"  sel={sel:4.2f}: 样本不足", flush=True)


# ── ③ 权重方案(市值权 / 逆波动率) ─────────────────────────────────────
# _backtest_series 只支持等权, 这里重写一个最小带权回测(复用模块级对齐函数)。
def _weighted_backtest(factor, direction, days, selection, weight_col):
    since = fl.FACTORS[factor]["available_since"]
    fv = _COMPUTE[factor](df, days)
    d = df.copy()
    d["f"] = fv.values
    d = d[d["date"] >= since].copy()
    d = fb._add_calendar_aligned_forward(d, H, 1)
    d["fwd_close"] = fb._sellable_exit_close(d, H)
    d["fwd_ret"] = d["fwd_close"] / d["entry_open"] - 1.0
    lim = np.where(d["is_st"], 5.0, [fb.limit_pct(cd, 0) for cd in d["code"]])
    buyable = d["entry_chg"].fillna(0) < (lim - 0.3)
    d = d[d["fwd_ret"].notna() & buyable].copy()
    amt = d["amount"].where(d["amount"] > 0)
    daily_med = d.groupby("date")["amount"].transform("median")
    d["cost"] = (fb.BASE_COST + fb.ILLIQ_COST * (daily_med / amt)).clip(upper=fb.COST_CAP)
    rows = []
    for dt, g in d.groupby("date", sort=False):
        if len(g) < 30:
            continue
        g = g[g["f"].notna()]
        if len(g) < 30:
            continue
        rk = g["f"].rank(pct=True, method="first")
        mask = (rk >= 1 - selection).values if direction == "high" else (rk <= selection).values
        sel = g[mask]
        if len(sel) < 5:
            continue
        w = sel[weight_col].astype(float)
        w = w.clip(lower=0).replace(0, np.nan)
        if w.notna().sum() < 3 or w.notna().sum() == 0:
            continue
        w = w.fillna(w.mean())
        w = w / w.sum()
        top = float((sel["fwd_ret"] * w).sum())
        bench = float(g["fwd_ret"].mean())
        cost_top = float((sel["cost"] * w).sum())
        rows.append((top - bench, (top - cost_top) - bench))
    if not rows:
        return None
    excess = np.array([r[0] for r in rows])
    net = np.array([r[1] for r in rows])
    t, _ = ri.newey_west_t(net, H)
    return {"n": len(net), "net%": 100 * net.mean(), "ir": net.mean() / net.std(), "nw_t": t,
            "gross%": 100 * excess.mean()}


# 逆波动率权重: 个股 20 日实现波动(1/vol)
_grp = df.groupby("code", sort=False)["close"]
df["_ret1"] = _grp.pct_change()
df["_vol20"] = df.groupby("code", sort=False)["_ret1"].transform(
    lambda s: s.rolling(20, min_periods=10).std())

print("\n=== ③ 权重方案 (h=20, selection=0.10) ===", flush=True)
for factor, dd in (("sector_ret", 20), ("sector_rel_ret", 10)):
    for direction in ("high", "low"):
        print(f"\n{factor} [{direction}] days={dd}:", flush=True)
        for wname, wcol in (("等权", None), ("市值权", "total_mv"), ("逆波动率", "_vol20_inv")):
            if wcol == "_vol20_inv":
                df["_vol20_inv"] = 1.0 / df["_vol20"].replace(0, np.nan)
            if wcol is None:
                s = _backtest(factor, direction, dd, 0.10)
                label = f"  等权     : " + (f"net={s['mean%']:+6.3f}% NWt={s['nw_t']:+6.2f}" if s else "样本不足")
            else:
                s = _weighted_backtest(factor, direction, dd, 0.10, wcol)
                label = f"  {wname}: " + (f"net={s['net%']:+6.3f}% NWt={s['nw_t']:+6.2f} (毛={s['gross%']:+6.3f}%)" if s else "样本不足")
            print(label, flush=True)
