"""V3 调参 round 2: 加密扫描(定拐点) + 干预叠加测试(保留 baseline)。

round 1(module_param_sweep.py) 结论: dd_off 拐点在 ~10%(更紧=边界陷阱/样本缩水);
ma_filter 最优 win≈100; kelly(小 f)是唯一救活 size 的旋钮; vol_target/de_risk 弃用。

round 2 做两件事:
  1. 加密扫描 dd_off/kelly/ma_filter 三旋钮的拐点区, 确认是「稳健平台」还是「边界陷阱」。
  2. 叠加测试: 单旋钮 vs 两两叠加 vs 三叠加(权重相乘), 看是否「1+1>2」还是互相冗余。

复用 module_param_sweep 的预计算/权重/指标函数(干预是预计算序列上的权重, 不回测)。
产物: docs/plots/param_round2_{stack,fine}.png + scripts/_param_round2.jsonl
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
sys.path.insert(0, "scripts")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester
from src.agent import factor_library as fl
import module_param_sweep as ms

PLOT_DIR = "docs/plots"
JSONL = "scripts/_param_round2.jsonl"

# 加密扫描区
FINE = {
    "dd_off": [0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.14, 0.16],
    "kelly":  [0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50],
    "ma_filter": [60, 80, 90, 100, 110, 120, 140, 160],
}


def _ratio(inp):
    return np.where(inp["net_roll_var"] > 1e-12,
                    inp["net_roll_mean"] / inp["net_roll_var"], 0.0)


def _build_weights(inp, mode):
    """返回 (w, label)。mode 含叠加组合。"""
    dd = inp["dd"]
    m_prev = inp["m_prev"]
    if mode == "baseline":
        return np.ones(len(dd)), "baseline(满仓)"
    if mode == "dd_off":
        return (dd > -0.10).astype(float), "dd_off@10%"
    if mode == "ma100":
        ma = inp["market"].rolling(100).mean().shift(1).reindex(inp["dates"]).values
        return np.nan_to_num((m_prev > ma).astype(float), nan=0.0), "ma_filter@100"
    if mode == "kelly":
        return np.clip(0.10 * _ratio(inp), 0.0, 2.0), "kelly@0.1"
    # 叠加(权重相乘)
    a, _ = _build_weights(inp, "dd_off")
    b, _ = _build_weights(inp, "ma100")
    c, _ = _build_weights(inp, "kelly")
    if mode == "dd_off_x_ma100":
        return a * b, "dd_off×ma100"
    if mode == "dd_off_x_kelly":
        return a * c, "dd_off×kelly"
    if mode == "ma100_x_kelly":
        return b * c, "ma100×kelly"
    if mode == "all3":
        return a * b * c, "dd_off×ma100×kelly"
    raise ValueError(mode)


STACK_MODES = ["baseline", "dd_off", "ma100", "kelly",
               "dd_off_x_ma100", "dd_off_x_kelly", "ma100_x_kelly", "all3"]


def run_factor(bt, df, market, factor, direction, h) -> dict:
    since = fl.FACTORS[factor]["available_since"]
    fv = fl.compute_factor(df, factor, None)
    r, raw, audit, contract = bt._backtest_series(df, fv, since, direction, 0.10, h)
    if len(r) == 0:
        return {"factor": factor, "error": "无样本"}
    net = r["excess_net"].values if "excess_net" in r else r["excess"].values
    dates = pd.to_datetime(r["date"])
    inp = ms._prep_inputs(net, dates, market)

    out = {"factor": factor, "direction": direction, "h": h, "stack": [], "fine": {}}
    # 1) 叠加测试
    for mode in STACK_MODES:
        w, label = _build_weights(inp, mode)
        mask = w > 0
        traded = net[mask] * w[mask]
        m = ms._metrics(traded, h)
        m["mode"] = label
        m["keep"] = round(float(mask.sum()) / len(net), 3)
        out["stack"].append(m)
        print(f"  [{factor:12s}] {label:18s} sharpe={m['sharpe']} t_nw={m['t_nw']} "
              f"net={m['net']} maxDD={m['max_dd']} keep={m['keep']}", flush=True)
    # 2) 加密扫描
    for name, xs in FINE.items():
        rows = []
        for p in xs:
            w = ms._weight(name, float(p), inp)
            mask = w > 0
            traded = net[mask] * w[mask]
            m = ms._metrics(traded, h)
            m["param"] = float(p)
            m["keep"] = round(float(mask.sum()) / len(net), 3)
            rows.append(m)
        out["fine"][name] = rows
    return out


def _plot(results):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(PLOT_DIR, exist_ok=True)

    # 图1: 叠加测试 分组柱状(sharpe + maxDD)
    fig, axes = plt.subplots(2, 1, figsize=(10, 7))
    for res in results:
        if "stack" not in res:
            continue
        labels = [s["mode"] for s in res["stack"]]
        sharpes = [s["sharpe"] or 0 for s in res["stack"]]
        maxdds = [s["max_dd"] or 0 for s in res["stack"]]
        x = np.arange(len(labels))
        axes[0].bar(x - 0.2, sharpes, 0.4, label=res["factor"])
        axes[1].bar(x - 0.2, maxdds, 0.4, label=res["factor"])
    axes[0].set_ylabel("Sharpe"); axes[0].set_title("干预叠加测试 — Sharpe(越高越好)")
    axes[1].set_ylabel("maxDD(非重叠)"); axes[1].set_title("maxDD(越低越好)")
    for ax in axes:
        ax.set_xticks(x); ax.set_xticklabels(labels, rotation=25, fontsize=8)
        ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(f"{PLOT_DIR}/param_round2_stack.png", dpi=110); plt.close(fig)

    # 图2: 加密扫描 3 旋钮曲线
    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    for i, name in enumerate(["dd_off", "kelly", "ma_filter"]):
        ax = axes[i]
        for res in results:
            if "fine" not in res or name not in res["fine"]:
                continue
            xs = [r["param"] for r in res["fine"][name]]
            ys = [r["sharpe"] or 0 for r in res["fine"][name]]
            ax.plot(xs, ys, marker="o", ms=4, label=res["factor"])
        ax.set_title(name); ax.set_xlabel("参数"); ax.set_ylabel("Sharpe")
        ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(f"{PLOT_DIR}/param_round2_fine.png", dpi=110); plt.close(fig)
    print("  图已存: param_round2_{stack,fine}.png", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--factors", default="dt_inst_net,size")
    ap.add_argument("--h", type=int, default=20)
    args = ap.parse_args()
    factors = [f.strip() for f in args.factors.split(",") if f.strip()]

    t0 = time.time()
    bt = FactorBacktester(horizon=args.h)
    df = bt._data()["df"]
    print(f"== 数据载入 {time.time()-t0:.0f}s ==", flush=True)
    market = ms._load_market()
    DIRECTION = {"dt_inst_net": "high", "size": "low"}

    results = []
    for factor in factors:
        print(f"== {factor} ==", flush=True)
        try:
            res = run_factor(bt, df, market, factor, DIRECTION[factor], args.h)
        except Exception as e:
            res = {"factor": factor, "error": f"{type(e).__name__}: {e}"}
            print(f"  {factor} 异常 {e}", flush=True)
        results.append(res)
        with open(JSONL, "a", encoding="utf-8") as f:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")

    _plot([r for r in results if "error" not in r])
    print(f"\n== 完成 {time.time()-t0:.0f}s ==", flush=True)


if __name__ == "__main__":
    main()
