"""#6 可视化: 干预效应签名 —— 耦合矩阵热力图 + 6 指标归一化响应曲线(带 plateau 带)。

图1(上): 耦合矩阵热力图(12 干预 × 6 指标)。色 = 按指标列归一化的 signed swing(方向×幅度),
         绿=参数↑指标↑, 红=参数↑指标↓; 颜色深浅=「谁是该指标的主杠杆」(列内 max=1)。
         格内数字 = 原始 signed swing(绝对量)。直接回答「超带时拧哪颗螺丝、往哪拧」。
图2(下): 12 干预 × 归一化响应曲线(4×3)。每 panel 把 6 指标曲线归一化到 [0,1] 叠画,
         看「哪些指标随滑块共动(耦合) vs 分叉(解耦)」; 主指标加粗 + plateau 带(合理带/死区)阴影。

读 scripts/_intervention_signature.json, 输出 scripts/_intervention_signature.png。
用法: python scripts/_plot_intervention_signature.py dt_inst_net
"""
from __future__ import annotations

import json
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

METRICS = ["sharpe", "max_dd", "keep", "turnover", "net", "t_nw"]
METRIC_CN = {"sharpe": "sharpe", "max_dd": "maxDD", "keep": "keep",
             "turnover": "换手", "net": "net", "t_nw": "t_nw"}


def main():
    factor = sys.argv[1] if len(sys.argv) > 1 else "dt_inst_net"
    d = json.load(open("scripts/_intervention_signature.json", encoding="utf-8"))
    fd = d["factors"][factor]
    sigs = fd["interventions"]
    names = list(sigs.keys())

    fig = plt.figure(figsize=(14, 17))
    gs = GridSpec(2, 1, height_ratios=[1, 2.6], hspace=0.35, figure=fig)

    # ── 图1: 耦合矩阵热力图 ──
    ax = fig.add_subplot(gs[0])
    mat = np.zeros((len(names), len(METRICS)))
    for i, n in enumerate(names):
        for j, k in enumerate(METRICS):
            v = fd["coupling"][i][k]
            mat[i, j] = 0.0 if v is None else v
    col_max = np.abs(mat).max(axis=0)
    col_max[col_max == 0] = 1.0
    norm = mat / col_max
    im = ax.imshow(norm, cmap="RdYlGn", aspect="auto", vmin=-1, vmax=1)
    ax.set_xticks(range(len(METRICS)))
    ax.set_xticklabels([METRIC_CN[k] for k in METRICS], fontsize=9)
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels([f"{n}({sigs[n]['dim'][:1]})" for n in names], fontsize=8)
    for i in range(len(names)):
        for j, k in enumerate(METRICS):
            v = fd["coupling"][i][k]
            ax.text(j, i, "" if v is None else f"{v:+.3f}", ha="center", va="center",
                    fontsize=7)
    ax.set_title(f"{factor} 耦合矩阵: 12 干预 × 6 指标 signed swing "
                 f"(绿=参数↑指标↑, 红=参数↑指标↓; 颜色=列内归一化, 数字=原始量)", fontsize=10)
    fig.colorbar(im, ax=ax, fraction=0.02, label="列内归一化 signed swing")

    # ── 图2: 归一化响应曲线(4×3), 嵌套在 gs[1] 内避免与热力图重叠 ──
    gs_bot = gs[1].subgridspec(3, 4, hspace=0.55, wspace=0.35)
    legend_drawn = False
    for j, n in enumerate(names):
        ax = fig.add_subplot(gs_bot[j // 4, j % 4])
        s = sigs[n]
        xs = np.array(s["xs"])
        prim = s["primary"]
        for k in METRICS:
            y = np.array(s["curves"][k], dtype=float)
            finite = np.isfinite(y)
            if finite.sum() < 2:
                continue
            lo, hi = float(np.nanmin(y)), float(np.nanmax(y))
            yn = (y - lo) / (hi - lo) if hi > lo else np.full_like(y, 0.5)
            ax.plot(xs, yn, lw=2.0 if k == prim else 1.0,
                    alpha=1.0 if k == prim else 0.5, label=METRIC_CN[k])
        band = s["plateau_band"]
        if band:
            ax.axvspan(band[0], band[1], color="gray", alpha=0.18)
        ax.set_title(f"{n}({s['dim']}) 主={prim} 带[{s['plateau_frac']:.0%}]", fontsize=8)
        ax.tick_params(labelsize=6)
        ax.set_ylabel("归一化", fontsize=7)
        if not legend_drawn:
            h, l = ax.get_legend_handles_labels()
            fig.legend(h, l, loc="upper right", ncol=2, fontsize=8, frameon=False,
                       bbox_to_anchor=(1.0, 0.46))
            legend_drawn = True

    out = "scripts/_intervention_signature.png"
    plt.savefig(out, dpi=110, bbox_inches="tight")
    print(f"完成 → {out}", flush=True)


if __name__ == "__main__":
    main()
