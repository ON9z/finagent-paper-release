"""V3 研究: 模块(数学干预) × 因子 排列组合网格 + 绘图 + 根因诊断。

动机 (用户 09-07): 因子过拟合/回撤大/收益低 → 尝试「排列组合 module × 因子」, 通过绘图
思考为什么会这样, 加大数学干预。本脚本对每个代表性因子, 叠加 4 种市场状态驱动的数学干预
(时序过滤/仓位缩放), 测每个组合的 (净超额 / 显著性 / Sharpe / maxDD / CVaR95 / PBO),
画 Sharpe-vs-maxDD 散点 + 因子×干预热力图, 诊断「为什么死」。

干预(全部点内时间, 无前视, 由 000300 市场状态驱动, 非因子自身噪声):
  baseline      — 恒满仓(基准)
  ma200_bull    — 仅当昨日收盘 > 昨日 MA200(牛市)才持有
  vol_target    — 仓位 ∝ 目标年化波动/已实现年化波动(高波动降仓, 风险平价式)
  dd_off        — 市场自运行高点回撤 >10% 时离场(回撤叠加)

指标(全部在「干预允许交易的日子」上算, 与 baseline 同口径):
  net_mean / net_t_nw(重叠窗口 NW t) / sharpe / max_dd / cvar95 / pbo / keep_frac

用法:
  python scripts/module_factor_grid.py [--factors size,ret,...] [--h 20]
产物:
  scripts/_module_factor_grid.jsonl    (每因子×干预一行, 断点续跑)
  scripts/_module_factor_grid_raw.npz  (原始逐日净超额序列, 供重画免重跑)
  docs/plots/module_factor_grid_*.png  (3 张图)
  docs/module-factor-grid-report.md    (结论 + 根因诊断)
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester
from src.agent import factor_library as fl
from src.agent import backtest_overfit as bo
from src.agent import regime_invariance as ri
from src.simulation.execution_ledger import DB

# ── 常量 ────────────────────────────────────────────────────────────────────
HS300 = "000300"
TARGET_ANN_VOL = 0.20    # vol_target 目标年化波动
DRAW_OFF = 0.10          # dd_off: 市场回撤超过此值离场
VOL_WIN = 60             # vol_target 已实现波动窗口(交易日)
MA_WIN = 200             # ma200 窗口
INTERVENTIONS = ("baseline", "ma200_bull", "vol_target", "dd_off")

JSONL = "scripts/_module_factor_grid.jsonl"
RAW_NPZ = "scripts/_module_factor_grid_raw.npz"
PLOT_DIR = "docs/plots"
REPORT = "docs/module-factor-grid-report.md"


# ── 数据 ────────────────────────────────────────────────────────────────────
def _load_market(end: str) -> pd.Series:
    conn = sqlite3.connect(DB)
    try:
        df = pd.read_sql_query(
            "SELECT date, close FROM index_daily WHERE code=? AND close>0 ORDER BY date",
            conn, params=(HS300,))
    finally:
        conn.close()
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")["close"]


def _intervention_weights(dates: pd.DatetimeIndex, market: pd.Series, mode: str) -> np.ndarray:
    """按市场状态给每个信号日一个持仓权重 w∈[0,2]。昨日信息(shift(1)), 无前视。"""
    m_prev = market.reindex(dates, method="ffill").shift(1)  # 昨日收盘
    if mode == "baseline":
        return np.ones(len(dates))
    if mode == "ma200_bull":
        ma200 = market.rolling(MA_WIN).mean().shift(1).reindex(dates)
        w = (m_prev > ma200).astype(float)
        return w.fillna(0.0).values
    if mode == "vol_target":
        rets = market.pct_change()
        ann_vol = rets.rolling(VOL_WIN).std().shift(1) * np.sqrt(252)
        w = TARGET_ANN_VOL / ann_vol.reindex(dates)
        return w.clip(0.0, 2.0).fillna(0.0).values
    if mode == "dd_off":
        # 用滚动 250 日峰值(近期高点)判回撤, 不用全历史 cummax —— 否则被 2007 历史峰值卡死
        peak = market.rolling(250, min_periods=1).max().shift(1).reindex(dates)
        dd = m_prev / peak - 1.0
        w = (dd > -DRAW_OFF).astype(float)
        return w.fillna(0.0).values
    raise ValueError(mode)


# ── 指标 ────────────────────────────────────────────────────────────────────
def _metrics(values: np.ndarray, lags: int) -> dict:
    """在「允许交易的日子」序列上算指标。values 已剔除 w=0 的日子(且已乘回权重幅度)。

    max_dd 用非重叠窗口(每 h 日取一次)的累计净值 —— 重叠窗口 cumprod 会虚增回撤(同 t 统计
    的自相关问题)。worst/neg_frac 给最差单窗与负窗占比(不依赖累计口径)。
    """
    v = np.asarray(values, dtype=float)
    v = v[~np.isnan(v)]
    n = len(v)
    if n < 30:
        return {"n": n, "net_mean": None, "net_t_nw": None, "sharpe": None,
                "max_dd": None, "cvar95": None, "pbo": None,
                "worst": None, "neg_frac": None}
    mean = float(v.mean())
    std = float(v.std(ddof=1))
    t_nw, _ = ri.newey_west_t(v, lags)
    step = max(1, int(lags))
    nonoverlap = v[::step]
    if len(nonoverlap) >= 2:
        nav = np.cumprod(1.0 + nonoverlap)
        max_dd = float((1.0 - nav / np.maximum.accumulate(nav)).max())
    else:
        max_dd = None
    var95 = float(np.percentile(v, 5))
    tail = v[v <= var95]
    cvar95 = float(tail.mean()) if len(tail) else var95
    ov = bo.pbo_single(v)
    return {"n": n, "net_mean": round(mean, 6), "net_t_nw": round(t_nw, 3),
            "sharpe": round(mean / std, 3) if std > 0 else None,
            "max_dd": None if max_dd is None else round(max_dd, 4),
            "cvar95": round(cvar95, 6), "worst": round(float(v.min()), 4),
            "neg_frac": round(float((v < 0).mean()), 3),
            "pbo": None if ov is None else ov["pbo"]}


# ── 单因子回测 → 干预网格 ───────────────────────────────────────────────────
def grid_one(bt, df, market, factor, direction, h) -> dict:
    since = fl.FACTORS[factor]["available_since"]
    fv = fl.compute_factor(df, factor, None)
    r, raw, audit, contract = bt._backtest_series(df, fv, since, direction, 0.10, h)
    if len(r) == 0:
        return {"factor": factor, "error": "无样本"}
    net = r["excess_net"].values if "excess_net" in r else r["excess"].values
    dates = pd.to_datetime(r["date"])
    out = {"factor": factor, "direction": direction, "h": h,
           "n_total": int(len(r)), "interventions": []}
    for mode in INTERVENTIONS:
        w = _intervention_weights(dates, market, mode)
        mask = w > 0
        traded = net[mask] * w[mask]  # 乘回权重幅度(vol_target 是连续缩放, 不能只留掩码)
        keep = float(mask.sum()) / len(net)
        m = _metrics(traded, h)
        m["keep_frac"] = round(keep, 3)
        out["interventions"].append({"mode": mode, **m})
        print(f"    {factor:14s} {mode:12s} keep={keep:.2f} net={m['net_mean']} "
              f"t_nw={m['net_t_nw']} sharpe={m['sharpe']} maxDD={m['max_dd']} "
              f"worst={m['worst']} cvar95={m['cvar95']} pbo={m['pbo']}", flush=True)
    return out


# ── 绘图 ────────────────────────────────────────────────────────────────────
def _plot(results: list[dict]) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    os.makedirs(PLOT_DIR, exist_ok=True)
    rows = []
    for res in results:
        for it in res.get("interventions", []):
            if it.get("sharpe") is None or it.get("max_dd") is None:
                continue
            rows.append({"factor": res["factor"], "mode": it["mode"],
                         "sharpe": it["sharpe"], "max_dd": it["max_dd"],
                         "net_mean": it["net_mean"], "pbo": it["pbo"]})
    if not rows:
        return
    R = pd.DataFrame(rows)
    factors = sorted(R["factor"].unique())
    modes = list(INTERVENTIONS)
    colors = plt.cm.tab10(np.linspace(0, 1, len(factors)))
    markers = {"baseline": "o", "ma200_bull": "s", "vol_target": "^", "dd_off": "D"}

    # 图1: Sharpe vs max_dd 散点
    fig, ax = plt.subplots(figsize=(9, 6))
    for fi, f in enumerate(factors):
        sub = R[R["factor"] == f]
        for m in modes:
            s = sub[sub["mode"] == m]
            if not s.empty:
                ax.scatter(s["sharpe"], s["max_dd"], c=[colors[fi]],
                           marker=markers[m], s=90,
                           label=f if m == "baseline" else None)
    ax.axhline(0, color="gray", lw=0.6)
    ax.axvline(0, color="gray", lw=0.6)
    ax.set_xlabel("Sharpe (per-horizon)")
    ax.set_ylabel("Max Drawdown (lower = better)")
    ax.set_title("Factor x Intervention: Sharpe vs MaxDD")
    ax.invert_yaxis()
    f_legend = ax.legend(loc="upper left", fontsize=8, title="factor")
    ax.add_artist(f_legend)
    m_handles = [plt.Line2D([], [], marker=markers[m], color="gray", ls="",
                            label=m, markersize=8) for m in modes]
    ax.legend(handles=m_handles, loc="upper right", fontsize=8, title="intervention")
    fig.tight_layout()
    fig.savefig(f"{PLOT_DIR}/module_factor_grid_scatter.png", dpi=110)
    plt.close(fig)

    # 图2/3: 热力图 factor × intervention
    for metric in ("sharpe", "max_dd"):
        piv = R.pivot_table(index="factor", columns="mode", values=metric)
        piv = piv.reindex(columns=modes)
        fig, ax = plt.subplots(figsize=(7, 4.5))
        im = ax.imshow(piv.values, cmap="RdYlGn" if metric == "sharpe" else "RdYlGn_r",
                       aspect="auto")
        ax.set_xticks(range(len(modes)))
        ax.set_xticklabels(modes, rotation=20)
        ax.set_yticks(range(len(piv.index)))
        ax.set_yticklabels(piv.index)
        for i in range(piv.shape[0]):
            for j in range(piv.shape[1]):
                v = piv.values[i, j]
                if not np.isnan(v):
                    ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8)
        ax.set_title(f"Factor x Intervention: {metric}")
        fig.colorbar(im, ax=ax)
        fig.tight_layout()
        fig.savefig(f"{PLOT_DIR}/module_factor_grid_{metric}.png", dpi=110)
        plt.close(fig)


def _report(results: list[dict]) -> str:
    lines = ["# 模块 × 因子 排列组合网格 — 根因诊断", "",
             f"生成时间 {time.strftime('%Y-%m-%d %H:%M:%S')}　干预={list(INTERVENTIONS)}", ""]
    for res in results:
        lines.append(f"## {res['factor']} ({res['direction']}, h={res['h']}, n={res.get('n_total')})")
        for it in res.get("interventions", []):
            lines.append(f"- {it['mode']:12s}: net={it.get('net_mean')} t_nw={it.get('net_t_nw')} "
                         f"Sharpe={it.get('sharpe')} maxDD={it.get('max_dd')} "
                         f"CVaR95={it.get('cvar95')} PBO={it.get('pbo')} keep={it.get('keep_frac')}")
        lines.append("")
    lines.append("---")
    lines.append("图: docs/plots/module_factor_grid_{scatter,sharpe,max_dd}.png")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--factors", default="size,analyst_upside,dt_inst_net,ret,pe_ttm,revenue_growth,gap,main_net_flow")
    ap.add_argument("--h", type=int, default=20)
    args = ap.parse_args()
    factors = [f.strip() for f in args.factors.split(",") if f.strip()]

    t0 = time.time()
    bt = FactorBacktester(horizon=args.h)
    df = bt._data()["df"]
    print(f"== 数据载入 {time.time()-t0:.0f}s | 行 {len(df)} ==", flush=True)
    market = _load_market(df["date"].max())
    print(f"== 市场序列 {len(market)} 日 ==", flush=True)

    DIRECTION = {"size": "low", "analyst_upside": "high", "dt_inst_net": "high",
                 "ret": "high", "pe_ttm": "low", "revenue_growth": "high",
                 "gap": "low", "main_net_flow": "high"}

    # 断点续跑
    done = {}
    if os.path.exists(JSONL):
        with open(JSONL, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if "error" not in r:
                    done[r["factor"]] = r

    results = []
    for factor in factors:
        if factor in done:
            results.append(done[factor])
            print(f"== {factor} 已缓存, 跳过 ==", flush=True)
            continue
        print(f"== {factor} ==", flush=True)
        try:
            res = grid_one(bt, df, market, factor, DIRECTION[factor], args.h)
        except Exception as e:
            res = {"factor": factor, "error": f"{type(e).__name__}: {e}"}
            print(f"  {factor} 异常 {e}", flush=True)
        results.append(res)
        with open(JSONL, "a", encoding="utf-8") as f:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")

    ok = [r for r in results if "error" not in r]
    _plot(ok)
    text = _report(ok)
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"\n== 完成 {len(ok)} 因子, 耗时 {time.time()-t0:.0f}s ==", flush=True)
    print(f"图: {PLOT_DIR}/module_factor_grid_*.png | 报告: {REPORT}", flush=True)


if __name__ == "__main__":
    main()
