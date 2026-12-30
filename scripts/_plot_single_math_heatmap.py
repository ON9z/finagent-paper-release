"""#5 可视化: 12 干预 × 23 死因子 单数学效应热力图。

图1: Δsharpe 热力图(行=因子按基线 sharpe 排序, 列=12 干预), 色阶=Δsharpe(绿=改善/红=恶化),
     每格标注 verdict 首字母(B=boundary/P=peak/◇=plateau)。
图2: 每干预 Δsharpe(均值) vs 正效应因子数, 揭示「谁在真改善 vs 谁在集中/少亏」。

读 _single_math_effects.json, 输出 scripts/_single_math_heatmap.png。
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import param_tuner as pt

OUT = "scripts/_single_math_heatmap.png"
DATA = "scripts/_single_math_effects.json"

# 列顺序(市场维在前, 因子自身维在后)
COLS = ["dd_off", "de_risk", "ma_filter", "vol_target", "vol_band",
        "ema_filter", "state_switch", "kelly", "own_vol_target",
        "own_dd_off", "own_ma", "shrink_kelly"]
DIM = {c: "market" for c in ["dd_off", "de_risk", "ma_filter", "vol_target",
                            "vol_band", "ema_filter", "state_switch"]}
DIM.update({c: "own" for c in ["kelly", "own_vol_target", "own_dd_off",
                               "own_ma", "shrink_kelly"]})
V_LBL = {"boundary": "B", "peak": "P", "plateau": "◇", "no_data": "-"}


def main():
    d = json.load(open(DATA, encoding="utf-8"))
    factors = list(d.keys())
    factors.sort(key=lambda n: d[n]["baseline_sharpe"])

    ds = np.full((len(factors), len(COLS)), np.nan)
    vs = np.full((len(factors), len(COLS)), "", dtype=object)
    ks = np.full((len(factors), len(COLS)), np.nan)
    for i, f in enumerate(factors):
        for j, c in enumerate(COLS):
            rec = d[f]["iv"][c]
            ds[i, j] = rec["dsharpe"] if rec["dsharpe"] is not None else np.nan
            vs[i, j] = V_LBL.get(rec["verdict"], "?")
            ks[i, j] = rec["keep"] if rec["keep"] is not None else np.nan

    fig, axes = plt.subplots(2, 1, figsize=(14, 15),
                             gridspec_kw={"height_ratios": [3, 1]})

    # ── 图1: Δsharpe 热力图 ──
    ax = axes[0]
    vmax = np.nanmax(np.abs(ds))
    im = ax.imshow(ds, cmap="RdYlGn", aspect="auto", vmin=-vmax, vmax=vmax)
    ax.set_xticks(range(len(COLS)))
    ax.set_xticklabels(COLS, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(factors)))
    ax.set_yticklabels([f"{f} ({d[f]['baseline_sharpe']:+.2f})" for f in factors],
                       fontsize=7)
    # 市场维/自身维分隔竖线
    k = sum(1 for c in COLS if DIM[c] == "market")
    ax.axvline(k - 0.5, color="black", lw=1.2)
    ax.text((k - 1) / 2, -1.2, "市场状态维", ha="center", fontsize=9)
    ax.text(k + (len(COLS) - k - 1) / 2, -1.2, "因子自身维", ha="center", fontsize=9)
    for i in range(len(factors)):
        for j in range(len(COLS)):
            txt = vs[i, j]
            ax.text(j, i, txt, ha="center", va="center", fontsize=6,
                    color="black" if not np.isnan(ds[i, j]) else "gray")
    ax.set_title("12 干预 × 23 已证伪因子: Δsharpe(绿=改善/红=恶化), 格内=verdict(B边界/P尖峰/◇平台)")
    fig.colorbar(im, ax=ax, fraction=0.02, label="Δsharpe")

    # ── 图2: 每干预 Δsharpe 均值(条) + 正效应因子数(点) ──
    ax2 = axes[1]
    mean_d = np.nanmean(ds, axis=0)
    pos = (ds > 0).sum(axis=0)
    x = np.arange(len(COLS))
    ax2.bar(x, mean_d, color=["tab:blue" if DIM[c] == "market" else "tab:orange"
                              for c in COLS], alpha=0.7, label="Δsharpe 均值")
    ax2.set_xticks(x)
    ax2.set_xticklabels(COLS, rotation=45, ha="right", fontsize=8)
    ax2.set_ylabel("Δsharpe 均值")
    ax2.axhline(0, color="black", lw=0.8)
    ax2b = ax2.twinx()
    ax2b.plot(x, pos, "ko-", label="正效应因子数/23")
    ax2b.set_ylabel("正效应因子数", color="black")
    ax2b.set_ylim(0, 23)
    ax2.set_title("每干预: Δsharpe 均值(柱) vs 正效应因子数(黑点) —— 高均值+高正数=真普适改善; "
                  "均值高但靠 boundary/peak = 集中/少亏")
    ax2.legend(loc="upper left", fontsize=8)
    ax2b.legend(loc="upper right", fontsize=8)

    plt.tight_layout()
    plt.savefig(OUT, dpi=110, bbox_inches="tight")
    print(f"完成 → {OUT}", flush=True)


if __name__ == "__main__":
    main()
