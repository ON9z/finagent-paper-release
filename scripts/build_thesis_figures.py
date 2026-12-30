# -*- coding: utf-8 -*-
"""Generate the four thesis diagrams (PNG) with matplotlib."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "thesis" / "figures"
FONT = "C:/Windows/Fonts/simhei.ttf"
if Path(FONT).exists():
    font_manager.fontManager.addfont(FONT)
    plt.rcParams["font.family"] = font_manager.FontProperties(fname=FONT).get_name()
plt.rcParams["axes.unicode_minus"] = False


def _box(ax, x, y, w, h, text, color="#E8F0FE"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                linewidth=1.2, edgecolor="#334155", facecolor=color))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=11)


def _arrow(ax, x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                 mutation_scale=14, linewidth=1.4, color="#334155"))


def architecture():
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.set_xlim(0, 10); ax.set_ylim(0, 4.8); ax.axis("off")
    _box(ax, 0.2, 2.0, 1.5, 0.8, "PIT 数据视图")
    _box(ax, 2.1, 2.0, 1.6, 0.8, "信息提取\nAgent")
    _box(ax, 4.1, 2.0, 1.6, 0.8, "候选生成\nAgent")
    _box(ax, 6.1, 2.0, 1.6, 0.8, "约束校验\nAgent")
    _box(ax, 8.1, 2.0, 1.6, 0.8, "ACCEPT /\nREJECT", "#DCFCE7")
    _box(ax, 4.1, 0.5, 1.6, 0.8, "反馈调度\nAgent", "#FEF3C7")
    _box(ax, 6.1, 0.5, 1.6, 0.8, "REPAIR\n确定性修复", "#FEF3C7")
    for x1, x2 in ((1.7, 2.1), (3.7, 4.1), (5.7, 6.1), (7.7, 8.1)):
        _arrow(ax, x1, 2.4, x2, 2.4)
    _arrow(ax, 6.9, 2.0, 4.9, 1.3)
    _arrow(ax, 5.7, 0.9, 6.1, 0.9)
    _arrow(ax, 7.7, 0.9, 7.7, 2.0)
    _arrow(ax, 4.1, 1.3, 4.1, 2.0)
    ax.text(5.0, 3.4, "确定性 Chair：生成 → 校验 → 反馈 → 修正（最多 3 轮）",
            ha="center", fontsize=12, color="#0F172A")
    fig.tight_layout()
    fig.savefig(OUT / "architecture.png", dpi=180)
    plt.close(fig)


def fsm():
    fig, ax = plt.subplots(figsize=(10, 4.2))
    ax.set_xlim(0, 10); ax.set_ylim(0, 4.2); ax.axis("off")
    pts = [(0.2, 2.7, "IDLE"), (1.7, 2.7, "EXTRACT"), (3.2, 2.7, "GENERATE"),
           (4.7, 2.7, "VALIDATE"), (6.4, 2.7, "ACCEPT"),
           (4.7, 1.1, "FEEDBACK"), (6.2, 1.1, "REPAIR"),
           (7.9, 1.1, "REJECT/HALT")]
    for x, y, label in pts:
        _box(ax, x, y, 1.25, 0.7, label, "#DCFCE7" if "ACCEPT" in label or "REJECT" in label else "#E8F0FE")
    for x1, x2 in ((1.45, 1.7), (2.95, 3.2), (4.45, 4.7)):
        _arrow(ax, x1, 3.05, x2, 3.05)
    _arrow(ax, 5.95, 2.85, 6.4, 2.85)
    _arrow(ax, 5.95, 2.6, 5.3, 1.8)
    _arrow(ax, 4.7, 1.45, 6.2, 1.45)
    _arrow(ax, 6.2, 1.45, 4.7, 1.45)
    _arrow(ax, 7.45, 1.45, 7.9, 1.45)
    _arrow(ax, 5.3, 1.8, 5.3, 2.7)
    ax.text(5, 3.8, "FSM：无校验不得 ACCEPT；迭代达 K 必 REJECT", ha="center", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / "fsm.png", dpi=180)
    plt.close(fig)


def control_loop():
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.set_xlim(0, 9); ax.set_ylim(0, 3.8); ax.axis("off")
    _box(ax, 0.2, 1.8, 1.5, 0.8, "约束/目标")
    _box(ax, 3.0, 1.8, 1.8, 0.8, "反馈调度\n（控制器）")
    _box(ax, 5.8, 1.8, 1.8, 0.8, "候选/修复\n（执行器）")
    _box(ax, 5.8, 0.4, 1.8, 0.8, "约束校验\n（传感器）")
    _arrow(ax, 1.7, 2.2, 3.0, 2.2)
    _arrow(ax, 4.8, 2.2, 5.8, 2.2)
    _arrow(ax, 6.7, 1.8, 6.7, 1.2)
    _arrow(ax, 5.8, 0.8, 3.9, 0.8)
    _arrow(ax, 3.0, 1.2, 3.0, 1.8)
    ax.text(3.9, 0.25, "误差 e = violations", ha="center", fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "control_loop.png", dpi=180)
    plt.close(fig)


def experiment_flow():
    fig, ax = plt.subplots(figsize=(10, 3.6))
    ax.set_xlim(0, 10); ax.set_ylim(0, 3.6); ax.axis("off")
    _box(ax, 0.2, 1.5, 2.0, 0.8, "PIT 快照\nDev / Test / Holdout")
    _box(ax, 2.8, 1.5, 2.0, 0.8, "7 个臂\n顺序执行")
    _box(ax, 5.4, 1.5, 2.0, 0.8, "指标\n完成/违反/迭代/成本")
    _box(ax, 7.9, 1.5, 1.8, 0.8, "冻结分析\n结果 JSON/CSV")
    for x1, x2 in ((2.2, 2.8), (4.8, 5.4), (7.4, 7.9)):
        _arrow(ax, x1, 1.9, x2, 1.9)
    ax.text(5, 3.0, "预注册 → 运行 → 分析；holdout 只开一次", ha="center", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / "experiment_flow.png", dpi=180)
    plt.close(fig)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    architecture(); fsm(); control_loop(); experiment_flow()
    print("generated", sorted(p.name for p in OUT.glob("*.png")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
