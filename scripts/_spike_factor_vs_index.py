"""#213 spike (throwaway): 因子超额 vs 指数增强基准.

核心问题: factor_backtester 的 bench_ret = 「因子覆盖稀疏子集」的等权均值(对 dt_inst_net 是
「近20日有机构席位」的 ~3.7% 事件股), 不是可投资的指数。所以 excess=top_ret-bench_ret 只是
**子集内横截面 rank**, 不回答「因子是否跑赢指数」。本脚本:
  1. 跑一次 dt_inst_net h=20 全量回测, 拿逐日 top_ret / bench_ret。
  2. 算 HS300(000300) + 中证1000(000852, 小盘代理) 的同期前向 h=20 收益。
  3. 逐年对比: top_ret vs 指数 vs bench_ret; 核心指标 = (top_ret - 指数收益)。
  4. 结论: 因子是否真「增强」了可投资的指数基准, 还是只是「小盘/事件股 baseline 差」的马甲。

内存: 单因子一次回测, 前台 + gc, 不后台(OOM)。
"""
from __future__ import annotations
import gc
import sqlite3
import sys

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, "C:/Users/<USER>/finagent")

from src.agent import factor_backtester as fb
from src.agent import factor_library as fl

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
H = 20
YEARS = [str(y) for y in range(2016, 2026)]


def q(sql, db=DB):
    c = sqlite3.connect(db)
    c.execute("PRAGMA busy_timeout=5000")
    try:
        return pd.read_sql_query(sql, c)
    finally:
        c.close()


def index_forward(code: str, h: int) -> pd.Series:
    """指数前向 h 日收益(按 t 索引): close[t+h]/close[t]-1(指数无 open 则 close-to-close 近似)。"""
    cols = [r[1] for r in q(f"PRAGMA table_info(index_daily)").values]
    sel = "date"
    if "open" in cols:
        sel += ", open"
    sel += ", close"
    idx = q(f"SELECT {sel} FROM index_daily WHERE code='{code}' AND close>0 ORDER BY date")
    if len(idx) == 0:
        return pd.Series(dtype=float)
    idx["date"] = pd.to_datetime(idx["date"])
    idx = idx.drop_duplicates("date").set_index("date").sort_index()
    if "open" in cols:
        # 对齐股票口径: 入场 open[t+1], 出场 close[t+h]
        entry = idx["open"].shift(-1)
        exit_ = idx["close"].shift(-h)
        return exit_ / entry - 1.0
    return idx["close"].shift(-h) / idx["close"] - 1.0


print("加载因子回测 dt_inst_net h=20 ...", flush=True)
bt = fb.FactorBacktester(horizon=H)
df = bt._data()["df"]
fv = fl.compute_factor(df, "dt_inst_net", None)
since = fl.FACTORS["dt_inst_net"]["available_since"]
r, raw, audit, contract = bt._backtest_series(df, fv, since, "high", 0.10, H)
del df, fv, raw, audit, contract
gc.collect()

r = r.copy()
r["date"] = pd.to_datetime(r["date"])
r = r.sort_values("date").reset_index(drop=True)
print(f"逐日观测: {len(r)}, 列: {list(r.columns)}")

hs300 = index_forward("000300", H)
csi1000 = index_forward("000852", H)
r["hs300_ret"] = r["date"].map(hs300)
r["csi1000_ret"] = r["date"].map(csi1000)
r["ex_vs_hs300"] = r["top_ret"] - r["hs300_ret"]
r["ex_vs_csi1000"] = r["top_ret"] - r["csi1000_ret"]
r["yr"] = r["date"].dt.year

print(f"\n{'年':<6}{'n':>5}{'top_ret%':>10}{'bench_ret%':>11}{'HS300%':>8}"
      f"{'top-HS300%':>11}{'CSI1000%':>9}{'top-CSI1000%':>13}")
for y in YEARS:
    seg = r[r["yr"] == int(y)]
    if len(seg) < 20:
        continue
    def m(c):
        return seg[c].mean() * 100
    print(f"{y:<6}{len(seg):>5}{m('top_ret'):>10.2f}{m('bench_ret'):>11.2f}{m('hs300_ret'):>8.2f}"
          f"{m('ex_vs_hs300'):>11.2f}{m('csi1000_ret'):>9.2f}{m('ex_vs_csi1000'):>13.2f}")

# 全期 + NW t(重叠窗口校正) 判 top_ret vs 指数是否显著
print("\n=== 全期汇总: top_ret vs 指数(前向 h=20, 重叠窗口) ===")
for col, name in [("ex_vs_hs300", "top_ret − HS300"), ("ex_vs_csi1000", "top_ret − CSI1000"),
                  ("excess_net", "top_ret − bench_ret(净, 原口径)")]:
    x = r[col].dropna().values
    if len(x) < 30:
        print(f"{name}: 数据不足")
        continue
    mean_pct = x.mean() * 100
    std = x.std(ddof=1)  # raw 单位
    # 重叠窗口有效样本: n_eff/n ≈ 6.5%(h=20, 见 DSR _n_eff 记忆), 粗 t = mean/(std/sqrt(n_eff))
    n_eff = len(x) * 0.065
    t_adj = (x.mean()) / (std / np.sqrt(n_eff)) if std > 0 else 0
    win = (x > 0).mean() * 100
    print(f"{name:<30} 均值 {mean_pct:+.3f}%  std {std*100:.2f}%  近似t(重叠校正) {t_adj:+.2f}  正占比 {win:.1f}%")

print("\n=== 判断 ===")
print("若 top_ret − HS300 长期为正且逐年稳健 → 因子真跑赢指数(真增强)。")
print("若 top_ret − HS300 ≈ 0 而 excess(top_ret−bench_ret) 显著 → 超额是小盘/事件股 baseline 差的马甲, 非真 alpha。")
print("若 top_ret − CSI1000 < 0 而 −HS300 > 0 → 因子是「大盘相对小盘」的 β, 非选股 alpha。")
