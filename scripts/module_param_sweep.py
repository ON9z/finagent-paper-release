"""V3 参数扫描器: 连续数学参数 → XY 曲线 → 读曲线调参(PID/F1 式, 不断重复)。

与 module_factor_grid.py 的差异: 那里是「离散干预分类」对比; 这里 x 轴是**连续参数**, y 轴是指标,
画曲线看「指标如何随参数连续变化」, 用于推断最优参数区、加密扫描、迭代调参。

干预(全部参数化, 只用昨日信息, 无前视):
  dd_off(thr)    回撤离场硬阈值:   w = (市场回撤 > -thr) ? 1 : 0
  de_risk(k)     回撤自适应降仓(CP软降): w = clip(1 + k*回撤, 0, 1)   (回撤越深越降仓)
  vol_target(tv) 波动率目标:        w = clip(tv / 已实现年化波动, 0, 2)
  ma_filter(win) MA趋势过滤:        w = (收盘 > MA(win)) ? 1 : 0
  kelly(f)       分数凯利:          w = clip(f * 近期超额均值/近期超额方差, 0, 2)

关键: 干预是叠加在「预计算超额序列」上的权重, 不回测 → 扫 N 个参数点几乎免费(一次回测后每个点
只是乘权重+算指标), 所以「扫→看→调→再看」能快速迭代。

用法:
  python scripts/module_param_sweep.py [--factors dt_inst_net,size] [--h 20]
产物:
  docs/plots/param_sweep_{干预名}.png   (x=参数, 多因子曲线叠加, 4 指标子图)
  scripts/_param_sweep.jsonl            (每因子×干预×参数点一行, 断点续跑)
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
from src.agent import regime_invariance as ri
from src.simulation.execution_ledger import DB

HS300 = "000300"
PLOT_DIR = "docs/plots"
JSONL = "scripts/_param_sweep.jsonl"

# ── 扫描定义: 每个干预 = 一个连续参数 + 采样点 ──────────────────────────────
SWEEPS = {
    "dd_off":     {"label": "回撤离场阈值 thr",        "x": np.linspace(0.00, 0.60, 31)},
    "de_risk":    {"label": "降仓斜率 k",              "x": np.linspace(0.0, 10.0, 21)},
    "vol_target": {"label": "目标年化波动 tv",          "x": np.linspace(0.05, 0.40, 21)},
    "ma_filter":  {"label": "MA 窗口(日)",             "x": [20, 40, 60, 80, 100, 150, 200, 250, 300, 400]},
    "kelly":      {"label": "凯利分数 f",              "x": np.linspace(0.1, 2.0, 20)},
}


# ── 数据 ────────────────────────────────────────────────────────────────────
def _load_market() -> pd.Series:
    conn = sqlite3.connect(DB)
    try:
        df = pd.read_sql_query(
            "SELECT date, close FROM index_daily WHERE code=? AND close>0 ORDER BY date",
            conn, params=(HS300,))
    finally:
        conn.close()
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")["close"]


def _prep_inputs(net: np.ndarray, dates: pd.DatetimeIndex, market: pd.Series) -> dict:
    """预计算各干预需要的昨日信息(市场回撤/波动/收盘/因子自身滚动边)。"""
    m_prev = market.reindex(dates, method="ffill").shift(1)
    peak = market.rolling(250, min_periods=1).max().shift(1).reindex(dates)
    dd = (m_prev / peak - 1.0).fillna(0.0).values          # <=0, 0=在近期高点
    rets = market.pct_change()
    ann_vol = (rets.rolling(60).std().shift(1) * np.sqrt(252)).reindex(dates).values
    s = pd.Series(net, index=dates)
    net_roll_mean = s.rolling(60, min_periods=20).mean().shift(1).values
    net_roll_var = s.rolling(60, min_periods=20).var().shift(1).values
    return {"dd": dd, "ann_vol": ann_vol, "m_prev": m_prev.values,
            "net_roll_mean": net_roll_mean, "net_roll_var": net_roll_var,
            "market": market, "dates": dates}


# ── 权重函数(参数化) ────────────────────────────────────────────────────────
def _weight(name: str, p: float, inp: dict) -> np.ndarray:
    if name == "dd_off":
        return (inp["dd"] > -p).astype(float)
    if name == "de_risk":
        return np.clip(1.0 + p * inp["dd"], 0.0, 1.0)
    if name == "vol_target":
        av = np.where(inp["ann_vol"] > 1e-9, inp["ann_vol"], np.nan)
        return np.clip(np.nan_to_num(p / av, nan=0.0), 0.0, 2.0)
    if name == "ma_filter":
        ma = inp["market"].rolling(int(p)).mean().shift(1).reindex(inp["dates"]).values
        w = (inp["m_prev"] > ma).astype(float)
        return np.nan_to_num(w, nan=0.0)
    if name == "kelly":
        ratio = np.where(inp["net_roll_var"] > 1e-12,
                         inp["net_roll_mean"] / inp["net_roll_var"], 0.0)
        return np.clip(p * ratio, 0.0, 2.0)
    raise ValueError(name)


# ── 指标(非重叠回撤口径, 同 module_factor_grid) ─────────────────────────────
def _metrics(values: np.ndarray, h: int) -> dict:
    v = np.asarray(values, dtype=float)
    v = v[~np.isnan(v)]
    n = len(v)
    if n < 30:
        return {"net": None, "t_nw": None, "sharpe": None, "max_dd": None}
    mean = float(v.mean())
    std = float(v.std(ddof=1))
    t_nw, _ = ri.newey_west_t(v, h)
    nonoverlap = v[::max(1, h)]
    max_dd = None
    if len(nonoverlap) >= 2:
        nav = np.cumprod(1.0 + nonoverlap)
        max_dd = float((1.0 - nav / np.maximum.accumulate(nav)).max())
    return {"net": round(mean, 6), "t_nw": round(t_nw, 3),
            "sharpe": round(mean / std, 3) if std > 0 else None,
            "max_dd": None if max_dd is None else round(max_dd, 4)}


def sweep_factor(bt, df, market, factor, direction, h) -> dict:
    since = fl.FACTORS[factor]["available_since"]
    fv = fl.compute_factor(df, factor, None)
    r, raw, audit, contract = bt._backtest_series(df, fv, since, direction, 0.10, h)
    if len(r) == 0:
        return {"factor": factor, "error": "无样本"}
    net = r["excess_net"].values if "excess_net" in r else r["excess"].values
    dates = pd.to_datetime(r["date"])
    inp = _prep_inputs(net, dates, market)
    base = _metrics(net, h)
    out = {"factor": factor, "direction": direction, "h": h,
           "baseline": base, "sweeps": {}}
    for name, spec in SWEEPS.items():
        rows = []
        for p in spec["x"]:
            w = _weight(name, float(p), inp)
            mask = w > 0
            traded = net[mask] * w[mask]
            m = _metrics(traded, h)
            m["param"] = float(p)
            m["keep"] = round(float(mask.sum()) / len(net), 3)
            rows.append(m)
        out["sweeps"][name] = {"label": spec["label"], "rows": rows}
        # 打印该干预的最优点(按 sharpe) 供快速读
        best = max([r_ for r_ in rows if r_["sharpe"] is not None],
                   key=lambda r_: r_["sharpe"], default=None)
        if best:
            print(f"  {factor:14s} {name:11s} 最佳sharpe@{best['param']:.3f}="
                  f"{best['sharpe']} (net={best['net']} maxDD={best['max_dd']}) "
                  f"baseline sharpe={base['sharpe']}", flush=True)
    return out


# ── 绘图: x=参数, 多因子曲线叠加, 4 指标子图 ────────────────────────────────
def _plot(results: list[dict]) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(PLOT_DIR, exist_ok=True)

    # 收集: {干预名: {因子: (x[], {net[],t_nw[],sharpe[],max_dd[]})}}
    data = {}
    labels = {}
    for res in results:
        if "sweeps" not in res:
            continue
        for name, spec in res["sweeps"].items():
            data.setdefault(name, {})
            labels[name] = spec["label"]
            rows = spec["rows"]
            x = [r["param"] for r in rows]
            data[name][res["factor"]] = (
                x,
                {k: [r[k] for r in rows] for k in ("net", "t_nw", "sharpe", "max_dd")},
                res["baseline"],
            )

    metrics = [("net", "净超额(每h)"), ("t_nw", "NW-t"), ("sharpe", "Sharpe"), ("max_dd", "maxDD(非重叠)")]
    for name, factor_map in data.items():
        fig, axes = plt.subplots(4, 1, figsize=(8, 12), sharex=True)
        fig.suptitle(f"参数扫描: {labels[name]}  (x={labels[name]})", fontsize=13)
        for i, (mk, mlabel) in enumerate(metrics):
            ax = axes[i]
            for fi, (factor, (x, curves, base)) in enumerate(factor_map.items()):
                y = curves[mk]
                ax.plot(x, y, marker="o", ms=3, lw=1.4, label=factor)
                if base.get(mk) is not None:
                    ax.axhline(base[mk], color=plt.cm.tab10(fi), ls="--", lw=0.8, alpha=0.5)
            ax.set_ylabel(mlabel)
            ax.grid(alpha=0.3)
            if i == 0:
                ax.legend(fontsize=8, ncol=2)
        axes[-1].set_xlabel(labels[name])
        fig.tight_layout()
        fig.savefig(f"{PLOT_DIR}/param_sweep_{name}.png", dpi=110)
        plt.close(fig)
        print(f"  图已存: {PLOT_DIR}/param_sweep_{name}.png", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--factors", default="dt_inst_net,size")
    ap.add_argument("--h", type=int, default=20)
    args = ap.parse_args()
    factors = [f.strip() for f in args.factors.split(",") if f.strip()]

    t0 = time.time()
    bt = FactorBacktester(horizon=args.h)
    df = bt._data()["df"]
    print(f"== 数据载入 {time.time()-t0:.0f}s | 行 {len(df)} ==", flush=True)
    market = _load_market()

    DIRECTION = {"dt_inst_net": "high", "size": "low", "analyst_upside": "high",
                 "ret": "high", "pe_ttm": "low", "revenue_growth": "high",
                 "gap": "low", "main_net_flow": "high"}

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
            res = sweep_factor(bt, df, market, factor, DIRECTION[factor], args.h)
        except Exception as e:
            res = {"factor": factor, "error": f"{type(e).__name__}: {e}"}
            print(f"  {factor} 异常 {e}", flush=True)
        results.append(res)
        with open(JSONL, "a", encoding="utf-8") as f:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")

    _plot([r for r in results if "error" not in r])
    print(f"\n== 完成 {len(results)} 因子, 耗时 {time.time()-t0:.0f}s ==", flush=True)


if __name__ == "__main__":
    main()
