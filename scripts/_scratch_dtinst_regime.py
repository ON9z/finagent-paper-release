# -*- coding: utf-8 -*-
"""#197 dt_inst_net regime 条件化做深。

把 dt_inst_net 的裸 net 序列(h=20, 扣费净超额) 与 6 个市场维度交叉, 回答两个问题:
  1) dt_inst_net 的 alpha 是否集中在某个 regime(牛/低回撤/低波/高宽度/高活跃/北向)?
     若 alpha 只在窄 regime 存在 → 铁律「regime 顺风」坐实, 应降级为「regime 条件因子」。
  2) ma_filter(市场>MA115 才持仓, 已证是唯一真杠杆) 到底在过滤哪些天?
     它只是某 regime 的代理(如「避开回撤危机」), 还是捕捉了正交信息?

口径与 param_tuner._prep_inputs 一致: m_prev = market.shift(1)(保守, 用昨日收盘判当日)。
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
from src.agent import param_tuner as pt

H = 20
MA_WIN = 115

bt = fb.FactorBacktester(horizon=H)
df = bt._data()["df"]
market = pt._load_market()
print(f"df 行数={len(df)} market 行数={len(market)}", flush=True)

since = fl.FACTORS["dt_inst_net"]["available_since"]
fv = fl.compute_factor(df, "dt_inst_net", None)
r, raw, audit, contract = bt._backtest_series(df, fv, since, "high", 0.10, H)

dates = pd.to_datetime(r["date"])
net = r["excess_net"].values  # 扣费净超额(h=20, 按建仓日索引)
print(f"裸 net: n={int((~np.isnan(net)).sum())} mean={100*np.nanmean(net):+.3f}% "
      f"ir={np.nanmean(net)/np.nanstd(net):+.3f}", flush=True)


def _bucket(v, m):
    v = np.asarray(v, dtype=float)[np.asarray(m, dtype=bool)]
    v = v[~np.isnan(v)]
    if len(v) < 20:
        return None
    return {"n": int(len(v)), "mean%": 100 * v.mean(),
            "ir": v.mean() / v.std() if v.std() > 1e-12 else np.nan}


def _terc(v):
    v = np.asarray(v, dtype=float)
    q1, q2 = np.nanquantile(v, 1 / 3), np.nanquantile(v, 2 / 3)
    return np.where(v <= q1, 0, np.where(v <= q2, 1, 2))


# ── 市场维度(全部用「截至 t 已知」的信息) ──────────────────────────────
m_prev = market.reindex(dates, method="ffill").shift(1).values

# 1. MA200 牛熊
bull = ri.ma200_regime(dates, market) == "bull"

# 2. 回撤深度(250 日峰回撤, 0危机/1调整/2高位)
peak = market.rolling(250, min_periods=1).max().shift(1).reindex(dates).values
dd = np.where(peak > 0, m_prev / peak - 1.0, 0.0)
dd_reg = pt._regime_labels(dd)

# 3. 市场波动率(HS300 20 日实现波动, 0低/1中/2高)
ret_m = market.pct_change()
vol20 = ret_m.rolling(20).std().reindex(dates).shift(1).values
vol_reg = _terc(vol20)

# 4. 市场宽度(每日上涨家数占比, 20 日均值, 0低/1中/2高)
up = df[df["change_pct"].notna()][["date", "change_pct"]]
up = up.assign(_dt=pd.to_datetime(up["date"]))
day_up = up.groupby("_dt")["change_pct"].apply(lambda s: (s > 0).mean())
breadth = day_up.reindex(dates).rolling(20, min_periods=5).mean().shift(1).values
breadth_reg = _terc(breadth)

# 5. 成交活跃度(每日成交额中位数, 20 日均值, 0低/1中/2高)
amt = df[df["amount"] > 0][["date", "amount"]]
amt = amt.assign(_dt=pd.to_datetime(amt["date"]))
day_amt = amt.groupby("_dt")["amount"].median()
active = day_amt.reindex(dates).rolling(20, min_periods=5).mean().shift(1).values
active_reg = _terc(active)

# 6. ma_filter(市场 > MA115 才持仓, 参数调优唯一真杠杆)
ma115 = market.rolling(MA_WIN, min_periods=1).mean().shift(1).reindex(dates).values
ma_on = m_prev > ma115

# ── 问题 1: dt_inst_net 裸 alpha 的 regime 分面 ────────────────────────
print("\n=== 问题1: dt_inst_net 裸 net 的 regime 分面(h=20) ===", flush=True)
print(f"  全样本: n={int((~np.isnan(net)).sum())} mean={100*np.nanmean(net):+.3f}%", flush=True)
for lbl, m in [("牛(bull)", bull), ("熊(bear)", ~bull)]:
    b = _bucket(net, m)
    print(f"  MA200 {lbl:8s}: {b}", flush=True)
for lbl, k in [("危机", 0), ("调整", 1), ("高位", 2)]:
    b = _bucket(net, dd_reg == k)
    print(f"  回撤 {lbl:8s}: {b}", flush=True)
for lbl, k in [("低波", 0), ("中波", 1), ("高波", 2)]:
    b = _bucket(net, vol_reg == k)
    print(f"  波动 {lbl:8s}: {b}", flush=True)
for lbl, k in [("低宽", 0), ("中宽", 1), ("高宽", 2)]:
    b = _bucket(net, breadth_reg == k)
    print(f"  宽度 {lbl:8s}: {b}", flush=True)
for lbl, k in [("低活", 0), ("中活", 1), ("高活", 2)]:
    b = _bucket(net, active_reg == k)
    print(f"  活跃 {lbl:8s}: {b}", flush=True)

# ── 问题 2: ma_filter 在过滤什么? ──────────────────────────────────────
print("\n=== 问题2: ma_filter 的作用分解(市场>MA115 才持仓) ===", flush=True)
net_ma = net * np.where(ma_on, 1.0, np.nan)
b_on = _bucket(net, ma_on)
b_off = _bucket(net, ~ma_on)
print(f"  ma_filter ON : {b_on}", flush=True)
print(f"  ma_filter OFF: {b_off}", flush=True)
# ma_filter 与各 regime 桶的重叠(ma_filter 保留的天里, 各桶占比 vs 全样本占比)
print("  ma_filter 保留天数 vs 各 regime 桶(保留率):", flush=True)
for lbl, m in [("牛", bull), ("熊", ~bull)]:
    keep_frac = float(np.nanmean(np.where(m, ma_on.astype(float), np.nan)))
    print(f"    MA200 {lbl:4s}: 保留率={keep_frac:.2f}", flush=True)
for lbl, k in [("危机", 0), ("调整", 1), ("高位", 2)]:
    keep_frac = float(np.nanmean(np.where(dd_reg == k, ma_on.astype(float), np.nan)))
    print(f"    回撤 {lbl:4s}: 保留率={keep_frac:.2f}", flush=True)
for lbl, k in [("低波", 0), ("中波", 1), ("高波", 2)]:
    keep_frac = float(np.nanmean(np.where(vol_reg == k, ma_on.astype(float), np.nan)))
    print(f"    波动 {lbl:4s}: 保留率={keep_frac:.2f}", flush=True)
for lbl, k in [("低宽", 0), ("中宽", 1), ("高宽", 2)]:
    keep_frac = float(np.nanmean(np.where(breadth_reg == k, ma_on.astype(float), np.nan)))
    print(f"    宽度 {lbl:4s}: 保留率={keep_frac:.2f}", flush=True)

# ma_filter ON 的天里, 各 regime 桶内 dt_inst_net 的表现(ma_filter 是否在各桶内再添增量)
print("  ma_filter ON 天里各 regime 桶的 net(看 ma_filter 是否=某桶代理):", flush=True)
for lbl, m in [("牛", bull), ("熊", ~bull)]:
    b = _bucket(net_ma, m)
    print(f"    MA200 {lbl:4s}(ma_on∩): {b}", flush=True)
