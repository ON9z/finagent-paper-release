"""V3 自动调参 CLI + 绘图 + 报告 (task #137)。

调用 src/agent/param_tuner.py 的 run() 编排:
  回测一次 → 逐干预 tune(粗扫→三分类→尖峰二分) → 贪心叠加+增量归因 → 多因子交叉平台区。

产物:
  docs/plots/param_tuner_curves.png         响应面(每干预一双轴 sharpe+maxDD + 平台阴影)
  docs/plots/param_tuner_stack_curves.png   开关对比累计收益曲线(baseline vs 叠加)
  docs/plots/param_tuner_attribution.png    增量归因柱状
  scripts/_param_tuner.json                 完整结构化结果(供观察层配置复用)
  docs/param-tuner-report.md                自动报告

用法:
  python scripts/run_param_tuner.py [--factors dt_inst_net,size,analyst_upside] [--h 20]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import param_tuner as pt

PLOT_DIR = "docs/plots"
JSON_OUT = "scripts/_param_tuner.json"
REPORT = "docs/param-tuner-report.md"

DIRECTIONS = {"dt_inst_net": "high", "size": "low", "analyst_upside": "high",
              "ret": "high", "pe_ttm": "low", "revenue_growth": "high",
              "gap": "low", "main_net_flow": "high"}


# ── 绘图 ────────────────────────────────────────────────────────────────────
def _plateau_mask(t: dict) -> np.ndarray:
    """从 tune_result 的 rows 重算平台区 mask(主指标平滑后 >= max - tol)。"""
    name = t["name"]
    primary = t["primary"]
    direction = pt.INTERVENTIONS[name]["dir"]
    tol = pt.TOL[primary]
    xs = np.array([r[0] for r in t["rows"]])
    vals = np.array([r[1][primary] if r[1] and r[1][primary] is not None else np.nan
                     for r in t["rows"]])
    obj = vals if direction == "max" else -vals
    s = pd.Series(obj).rolling(3, min_periods=1, center=True).mean().values
    best = np.nanmax(s)
    return s >= (best - tol)


def _plot_curves(res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(PLOT_DIR, exist_ok=True)

    names = list(pt.INTERVENTIONS)
    ncols = 3
    nrows = int(np.ceil(len(names) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(16, 3.4 * nrows))
    fig.suptitle("V3 自动调参响应面 — 每干预一双轴 (Sharpe 左 / maxDD 右) + 平台阴影",
                 fontsize=14)
    colors = plt.cm.tab10(np.linspace(0, 1, max(len(res["factors"]), 1)))
    flat = np.ravel(axes)
    for ax, name in zip(flat, names):
        spec = pt.INTERVENTIONS[name]
        ax2 = ax.twinx()
        for fi, f in enumerate(res["factors"]):
            pf = res["per_factor"][f]
            t = pf["tuned"][name]
            xs = [r[0] for r in t["rows"]]
            sharpes = [r[1]["sharpe"] for r in t["rows"]]
            maxdds = [r[1]["max_dd"] for r in t["rows"]]
            c = colors[fi]
            ax.plot(xs, sharpes, marker="o", ms=3, lw=1.4, color=c, label=f"{f} sharpe")
            ax2.plot(xs, maxdds, marker="x", ms=3, lw=1.0, ls="--", color=c, alpha=0.6)
            if name in pf["stack"]["selected"]:
                tuned = pf["tuned"][name].get("tuned")
                if tuned is not None:
                    ax.axvline(tuned, color=c, ls="--", lw=1.0, alpha=0.9)
        # 平台阴影(用主指标; 每个因子各自平台, 取并集画一个浅带)
        pmask = np.zeros(len(xs), dtype=bool)
        for f in res["factors"]:
            pmask |= _plateau_mask(res["per_factor"][f]["tuned"][name])
        if pmask.any():
            ax.axvspan(min(xs), max(xs), color="green", alpha=0.04)
            for i, x in enumerate(xs):
                if pmask[i]:
                    ax.axvspan(xs[max(0, i - 1)], xs[min(len(xs) - 1, i + 1)],
                               color="green", alpha=0.12)
        ax.set_title(f"{name} [{spec['dim']}] 主={spec['primary']}({spec['dir']})", fontsize=10)
        ax.grid(alpha=0.25)
        if name in ("dd_off", "de_risk", "own_dd_off"):
            ax.set_ylim(top=max(0.05, max([r[1]["sharpe"] or 0 for r in t["rows"]])))
    for ax in flat[len(names):]:
        ax.set_visible(False)
    flat[0].legend(loc="upper left", fontsize=8)
    flat[0].set_ylabel("Sharpe")
    flat[ncols - 1].set_ylabel("maxDD")
    for ax in flat[(nrows - 1) * ncols:]:
        ax.set_xlabel("参数")
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    fig.savefig(f"{PLOT_DIR}/param_tuner_curves.png", dpi=110)
    plt.close(fig)
    print(f"  图已存: {PLOT_DIR}/param_tuner_curves.png", flush=True)


def _plot_stack_curves(res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(PLOT_DIR, exist_ok=True)

    fig, axes = plt.subplots(len(res["factors"]), 1, figsize=(12, 3.5 * len(res["factors"])),
                             squeeze=False)
    fig.suptitle("开关对比 — baseline vs 最优叠加 累计收益曲线(完整长度, 零权重期持平)", fontsize=14)
    for axrow, f in zip(axes, res["factors"]):
        ax = axrow[0]
        pf = res["per_factor"][f]
        dates = pf["dates"]
        base_nav = pt._nav_curve(pf["net"], np.ones(len(pf["net"])))
        final_nav = pt._nav_curve(pf["net"], pf["stack"]["final_w"])
        ax.plot(dates, base_nav, lw=1.2, label=f"baseline (sharpe={pf['baseline']['sharpe']})")
        stack_label = "×".join(pf["stack"]["selected"]) or "(无叠加)"
        ax.plot(dates, final_nav, lw=1.5, label=f"叠加 {stack_label} (sharpe={pf['stack']['final']['sharpe']})")
        ax.set_yscale("log")
        ax.set_title(f"{f} — 累计超额 NAV (log)", fontsize=11)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=9)
    axes[-1][0].set_xlabel("日期")
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    fig.savefig(f"{PLOT_DIR}/param_tuner_stack_curves.png", dpi=110)
    plt.close(fig)
    print(f"  图已存: {PLOT_DIR}/param_tuner_stack_curves.png", flush=True)


def _plot_attribution(res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(PLOT_DIR, exist_ok=True)

    fig, ax = plt.subplots(figsize=(10, 4))
    fig.suptitle("增量归因 — 每个叠加层的 Sharpe 边际贡献(累积)", fontsize=13)
    offset = 0
    ticks, ticklabels = [], []
    colors = plt.cm.tab10(np.linspace(0, 1, len(res["factors"])))
    for fi, f in enumerate(res["factors"]):
        att = res["per_factor"][f]["stack"]["attribution"]
        base_s = res["per_factor"][f]["baseline"]["sharpe"] or 0
        cum = base_s
        for j, a in enumerate(att):
            x = offset + j
            ax.bar(x, a["sharpe_delta"], bottom=0, color=colors[fi], alpha=0.7,
                   label=f if j == 0 else None)
            ax.text(x, cum + a["sharpe_delta"] + 0.005, f"{a['cum_sharpe']:.2f}",
                    ha="center", fontsize=7)
            cum = a["cum_sharpe"] or cum
            ticks.append(x)
            ticklabels.append(f"{f}\n{a['layer']}")
        # baseline 参考线
        ax.axhline(base_s, ls="--", lw=0.7, color=colors[fi], alpha=0.5)
        offset += len(att) + 1
    ax.set_xticks(ticks)
    ax.set_xticklabels(ticklabels, fontsize=8)
    ax.set_ylabel("Sharpe 边际增量")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(fontsize=9, loc="upper left")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(f"{PLOT_DIR}/param_tuner_attribution.png", dpi=110)
    plt.close(fig)
    print(f"  图已存: {PLOT_DIR}/param_tuner_attribution.png", flush=True)


def _showcase(pf: dict) -> list:
    """选出要展示的干预: 贪心选中的优先; 无选中时退取 plateau 判定中平台占比最高者(展示
    「聚合看起来是平台、分 regime 却漂移」的负样本, 落实 regime 铁律)。"""
    names = pf["stack"]["selected"]
    if names:
        return names
    best, best_frac = None, -1.0
    for name, t in pf["tuned"].items():
        if t.get("verdict") == "plateau" and (t.get("plateau_frac") or 0) > best_frac:
            best, best_frac = name, t["plateau_frac"]
    return [best] if best else []


def _plot_regime_facets(res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(PLOT_DIR, exist_ok=True)

    factors = res["factors"]
    h = res["h"]
    n_show = max(1, max(len(_showcase(res["per_factor"][f])) for f in factors))
    fig = plt.figure(figsize=(3.4 * (1 + n_show), 3.0 * len(factors)))
    gs = fig.add_gridspec(len(factors), 1 + n_show, width_ratios=[1.2] + [1.0] * n_show)
    fig.suptitle("Regime 分面 — 平台是否随市场回撤深度翻转?(铁律: 只在单桶有平台=regime 顺风)",
                 fontsize=13)
    for fi, f in enumerate(factors):
        pf = res["per_factor"][f]
        net = pf["net"]
        regime = pf["inp"]["regime"]
        base_w = np.ones(len(net))
        final_w = pf["stack"]["final_w"]
        ax = fig.add_subplot(gs[fi, 0])
        xs = np.arange(3)
        base_s, fin_s = [], []
        for b in (0, 1, 2):
            bm = pt._eval_regime(net, base_w, regime, b, h)
            fm = pt._eval_regime(net, final_w, regime, b, h)
            base_s.append((bm or {}).get("sharpe"))
            fin_s.append((fm or {}).get("sharpe"))
        w = 0.36
        ax.bar(xs - w / 2, [s if s is not None else 0 for s in base_s], w,
               label="baseline", color="tab:gray")
        ax.bar(xs + w / 2, [s if s is not None else 0 for s in fin_s], w,
               label="叠加", color="tab:blue")
        ax.set_xticks(xs); ax.set_xticklabels(["危机", "调整", "高位"], fontsize=8)
        ax.set_ylabel("Sharpe"); ax.set_title(f"{f} 归因", fontsize=10)
        ax.grid(axis="y", alpha=0.25); ax.legend(fontsize=8)
        for j, name in enumerate(_showcase(pf)[:n_show]):
            ax = fig.add_subplot(gs[fi, 1 + j])
            spec = pt.INTERVENTIONS[name]
            xs = np.linspace(spec["lo"], spec["hi"], 9)
            tuned = pf["tuned"][name].get("tuned")
            for b, c in zip((0, 1, 2), ("tab:red", "tab:orange", "tab:green")):
                ys = []
                for x in xs:
                    wv = pt._weight(name, float(x), pf["inp"])
                    mm = pt._eval_regime(net, wv, regime, b, h)
                    ys.append((mm or {}).get("sharpe"))
                ax.plot(xs, ys, marker="o", ms=3, lw=1.3, color=c,
                        label=pt.REGIME_NAMES[b].split("(")[0])
            if tuned is not None:
                ax.axvline(tuned, color="black", ls="--", lw=0.8)
            ax.set_title(f"{f} {name} regime曲线", fontsize=9)
            ax.grid(alpha=0.25)
            if j == 0:
                ax.legend(fontsize=7, loc="best")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(f"{PLOT_DIR}/param_tuner_regime_facets.png", dpi=110)
    plt.close(fig)
    print(f"  图已存: {PLOT_DIR}/param_tuner_regime_facets.png", flush=True)


def _plot_zoom(res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(PLOT_DIR, exist_ok=True)

    factors = res["factors"]
    h = res["h"]
    panels = [(f, name) for f in factors for name in _showcase(res["per_factor"][f])]
    if not panels:
        return
    fig, axes = plt.subplots(len(panels), 1, figsize=(10, 3.0 * len(panels)), squeeze=False)
    fig.suptitle("候选区间局部放大 + 拐点/平台边界标注(加密再扫, 看参数敏感性)", fontsize=14)
    for row, (f, name) in enumerate(panels):
        ax = axes[row][0]
        pf = res["per_factor"][f]
        net = pf["net"]; inp = pf["inp"]
        spec = pt.INTERVENTIONS[name]
        tuned = pf["tuned"][name].get("tuned")
        if tuned is None:
            continue
        half = 0.30 * (spec["hi"] - spec["lo"])
        lo = max(spec["lo"], tuned - half); hi = min(spec["hi"], tuned + half)
        xs = np.linspace(lo, hi, 15)
        sharpes, maxdds = [], []
        for x in xs:
            m = pt._eval(net, pt._weight(name, float(x), inp), h)
            v = m.get("sharpe"); sharpes.append(v if v is not None else np.nan)
            v = m.get("max_dd"); maxdds.append(v if v is not None else np.nan)
        sharpes = np.array(sharpes, dtype=float); maxdds = np.array(maxdds, dtype=float)
        ax2 = ax.twinx()
        ax.plot(xs, sharpes, "o-", ms=3, lw=1.4, color="tab:blue", label="sharpe")
        ax2.plot(xs, maxdds, "x--", ms=3, lw=1.0, color="tab:red", alpha=0.7, label="maxDD")
        primary = spec["primary"]; direction = spec["dir"]; tol = pt.TOL[primary]
        vals = sharpes if primary == "sharpe" else maxdds
        obj = vals if direction == "max" else -vals
        s = pd.Series(obj).rolling(3, min_periods=1, center=True).mean().values
        best_i = int(np.nanargmax(s))
        plat = np.where(s >= s[best_i] - tol)[0]
        if len(plat):
            ax.axvspan(xs[plat[0]], xs[plat[-1]], color="green", alpha=0.12)
            ax.annotate(f"平台[{xs[plat[0]]:.2f},{xs[plat[-1]]:.2f}]",
                        xy=(xs[best_i], vals[best_i]), xytext=(0.02, 0.95),
                        textcoords="axes fraction", fontsize=7, color="green")
        d = np.diff(s)
        for i in range(1, len(d)):
            if (d[i - 1] >= 0 > d[i]) or (d[i - 1] <= 0 < d[i]):
                ax.plot(xs[i], vals[i], "v", color="purple", ms=5)
        ax.axvline(tuned, color="black", ls="--", lw=0.8)
        ax.annotate(f"tuned={tuned:.3f}", xy=(tuned, vals[best_i]), xytext=(0.02, 0.85),
                    textcoords="axes fraction", fontsize=7, color="black")
        ax.set_title(f"{f} {name} — 局部放大(斜率/拐点/平台边界)", fontsize=10)
        ax.grid(alpha=0.25); ax.set_xlabel("参数")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(f"{PLOT_DIR}/param_tuner_zoom.png", dpi=110)
    plt.close(fig)
    print(f"  图已存: {PLOT_DIR}/param_tuner_zoom.png", flush=True)


def _plot_heatmaps(res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(PLOT_DIR, exist_ok=True)

    factors = res["factors"]
    h = res["h"]
    pairs = [(f, pf["stack"]["selected"][:2]) for f in factors
             if len((pf := res["per_factor"][f])["stack"]["selected"]) >= 2]
    if not pairs:
        return
    fig, axes = plt.subplots(1, len(pairs), figsize=(5.5 * len(pairs), 4.6), squeeze=False)
    fig.suptitle("2D 参数交互热力图(仅疑似交互对: 贪心选中的前两个叠加层)", fontsize=13)
    for axrow, (f, pair) in zip(axes, pairs):
        ax = axrow[0]
        pf = res["per_factor"][f]; net = pf["net"]; inp = pf["inp"]
        n1, n2 = pair
        s1, s2 = pt.INTERVENTIONS[n1], pt.INTERVENTIONS[n2]
        xs = np.linspace(s1["lo"], s1["hi"], 15)
        ys = np.linspace(s2["lo"], s2["hi"], 15)
        Z = np.zeros((len(ys), len(xs)))
        for i, y in enumerate(ys):
            for j, x in enumerate(xs):
                w = pt._weight(n1, float(x), inp) * pt._weight(n2, float(y), inp)
                m = pt._eval(net, w, h)
                Z[i, j] = m.get("sharpe") or 0.0
        im = ax.imshow(Z, aspect="auto", origin="lower",
                       extent=[xs[0], xs[-1], ys[0], ys[-1]], cmap="viridis")
        t1 = pf["tuned"][n1].get("tuned"); t2 = pf["tuned"][n2].get("tuned")
        if t1 is not None and t2 is not None:
            ax.axvline(t1, color="red", ls="--", lw=1.0)
            ax.axhline(t2, color="red", ls="--", lw=1.0)
            ax.plot(t1, t2, "rx", ms=8)
        ax.set_title(f"{f}: {n1} × {n2} → sharpe", fontsize=10)
        ax.set_xlabel(n1); ax.set_ylabel(n2)
        fig.colorbar(im, ax=ax)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(f"{PLOT_DIR}/param_tuner_heatmap.png", dpi=110)
    plt.close(fig)
    print(f"  图已存: {PLOT_DIR}/param_tuner_heatmap.png", flush=True)


def _math_matrix(res: dict, primary: str, invert: bool) -> np.ndarray:
    """「数学 × 因子 → 效应」矩阵: 每个 (干预, 因子) 的主指标 Δ(相对 baseline)。

    invert=True 用于 maxDD(负 Δ=回撤改善), 统一成正=变好, 供热力图/报告复用。"""
    names = list(pt.INTERVENTIONS)
    factors = res["factors"]
    M = np.zeros((len(names), len(factors)))
    for i, name in enumerate(names):
        for j, f in enumerate(factors):
            t = res["per_factor"][f]["tuned"][name]
            base = res["per_factor"][f]["baseline"]
            tv = (t.get("metrics") or {}).get(primary)
            bv = base.get(primary)
            if tv is None or bv is None:
                M[i, j] = np.nan
                continue
            d = tv - bv
            M[i, j] = -d if invert else d
    return M


def _plot_math_matrix(res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(PLOT_DIR, exist_ok=True)

    names = list(pt.INTERVENTIONS)
    factors = res["factors"]
    Ms = _math_matrix(res, "sharpe", False)   # 正=sharpe 提升
    Md = _math_matrix(res, "max_dd", True)    # 正=回撤改善
    fig, axes = plt.subplots(1, 2, figsize=(4.5 + 3.2 * len(factors), 3.0 + 0.55 * len(names)))
    for ax, M, title in ((axes[0], Ms, "Δsharpe(绿=↑)"), (axes[1], Md, "ΔmaxDD(绿=↓)")):
        vmax = float(np.nanmax(np.abs(M))) or 1.0
        im = ax.imshow(M, aspect="auto", cmap="RdYlGn", vmin=-vmax, vmax=vmax)
        ax.set_xticks(range(len(factors))); ax.set_xticklabels(factors)
        ax.set_yticks(range(len(names))); ax.set_yticklabels(names, fontsize=8)
        for i in range(len(names)):
            for j in range(len(factors)):
                v = M[i, j]
                if np.isnan(v):
                    txt = "-"
                else:
                    txt = f"{v:+.2f}"
                    t = res["per_factor"][factors[j]]["tuned"][names[i]]
                    if t.get("verdict") == "boundary":
                        txt += "*"
                    elif (t.get("metrics") or {}).get("keep", 1.0) < 0.3:
                        txt += "†"
                ax.text(j, i, txt, ha="center", va="center", fontsize=6.5)
        ax.set_title(title, fontsize=11)
        fig.colorbar(im, ax=ax, fraction=0.04)
    fig.suptitle("数学 × 因子 → 效应矩阵(*=边界陷阱护栏拒 †=keep<30%)", fontsize=12)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(f"{PLOT_DIR}/param_tuner_math_matrix.png", dpi=110)
    plt.close(fig)
    print(f"  图已存: {PLOT_DIR}/param_tuner_math_matrix.png", flush=True)


# ── 报告 ────────────────────────────────────────────────────────────────────
def _fmt_metrics(m: dict) -> str:
    return (f"sharpe={m.get('sharpe')} t_nw={m.get('t_nw')} "
            f"net={m.get('net')} maxDD={m.get('max_dd')} keep={m.get('keep')}")


def _chk(c) -> str:
    return "✓" if c is True else ("✗" if c is False else "-")


def _write_report(res: dict) -> None:
    lines = []
    lines.append("# V3 自动调参报告 (param_tuner)")
    lines.append("")
    lines.append(f"> 生成 {date.today().isoformat()} | 因子 {', '.join(res['factors'])} | h={res['h']}")
    lines.append("")
    lines.append("引擎把「手动看曲线调参」固化为算法: 回测一次 → 逐干预 tune(粗扫→平台/尖峰/边界三分类")
    lines.append("→局部加密+收敛判定)→贪心叠加+增量归因→多因子交集平台区。干预是叠加在预计算超额序列上的仓位权重,")
    lines.append("扫参数免费, 所以「扫→看→调→再看」能快速迭代。")
    lines.append("")
    lines.append("## 静态性能指标(金融数据层面 — 不随权重叠加变化)")
    lines.append("")
    lines.append("动态指标(sharpe/maxDD/t_nw/net/keep)是加权 P&L 序列的性质, 随叠加变; 静态指标是因子篮子")
    lines.append("本身的性质, 回测一次就定。调参前先看静态: 覆盖<20% / 缺失偏ST>2x / 缺失偏市值<0.6或>1.6 /")
    lines.append("缺失集中单一行业>0.5 都是红旗(与 factor_backtester gate8/9 同阈值), 红旗因子叠加什么数学都是假阳。")
    lines.append("")
    lines.append("| 因子 | 覆盖率 mean(min/σ) | 广度 mean(min) | IC mean(IR) | 缺失偏倚 市值/ST/行业 |")
    lines.append("|---|---|---|---|---|")
    def _s(x):
        return "-" if x is None else str(x)
    for f in res["factors"]:
        s = res["per_factor"][f]["static"]
        cov = (f"{s.get('coverage_mean')}({s.get('coverage_min')}/{s.get('coverage_std')})"
               if s.get("coverage_mean") is not None else "-")
        breadth = (f"{s.get('breadth_mean')}({s.get('breadth_min')})"
                   if s.get("breadth_mean") is not None else "-")
        ic = (f"{s.get('ic_mean')}({s.get('ic_ir')})" if s.get("ic_mean") is not None else "-")
        bias = (f"{_s(s.get('missing_size_ratio'))}/{_s(s.get('missing_st_ratio'))}/"
                f"{_s(s.get('missing_ind_top_rate'))}")
        lines.append(f"| {f} | {cov} | {breadth} | {ic} | {bias} |")
    lines.append("")
    lines.append(f"## 逐因子调参结果({len(pt.INTERVENTIONS)} 干预)")
    lines.append("")
    lines.append("| 因子 | 干预 | 维度 | 最优参数 | 判定 | 平台占比 | sharpe | t_nw | net | maxDD | keep | 收敛 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for f in res["factors"]:
        pf = res["per_factor"][f]
        for name, t in pf["tuned"].items():
            m = t["metrics"]
            lines.append(f"| {f} | {name} | {t['dim']} | {t['tuned']} | {t['verdict']} | "
                         f"{t['plateau_frac']} | {m['sharpe']} | {m['t_nw']} | {m['net']} | "
                         f"{m['max_dd']} | {m['keep']} | {_chk(t.get('converged'))} |")
    lines.append("")
    lines.append("## 多候选保留 + 收敛判定(用户 09-07 规格)")
    lines.append("")
    lines.append("平台/尖峰在候选邻域加密再扫(代替旧固定黄金二分), 用收敛标准(Sharpe<0.02 且 maxDD<0.5%)判断")
    lines.append("参数是否已收敛; 平台内保留 3 候选(最优/平台中心/最小干预), 观察期可盯 3 个而非 1 个。")
    lines.append("")
    lines.append("| 因子 | 干预 | tuned | 收敛 | 候选(2-3) |")
    lines.append("|---|---|---|---|---|")
    for f in res["factors"]:
        pf = res["per_factor"][f]
        for name in _showcase(pf):
            t = pf["tuned"][name]
            if not t.get("candidates"):
                continue
            cand = " / ".join(f"{c['param']}({c['note']})" for c in t["candidates"])
            lines.append(f"| {f} | {name} | {t['tuned']} | {_chk(t.get('converged'))} | {cand} |")
    lines.append("")
    lines.append("## 数学 × 因子 → 效应矩阵(不同数学对不同因子的影响)")
    lines.append("")
    lines.append("行=12 干预(数学), 列=因子, 格=Δsharpe/ΔmaxDD(相对 baseline, maxDD 负=回撤改善)。")
    lines.append("*=边界陷阱(护栏拒, 样本缩水) †=keep<30%。")
    lines.append("")
    _names = list(pt.INTERVENTIONS)
    lines.append("| 干预 | " + " | ".join(res["factors"]) + " |")
    lines.append("|---|" + "---|" * len(res["factors"]))
    _Ms = _math_matrix(res, "sharpe", False)
    _Md = _math_matrix(res, "max_dd", False)
    for _i, _name in enumerate(_names):
        _cells = []
        for _j, _f in enumerate(res["factors"]):
            _s, _d = _Ms[_i, _j], _Md[_i, _j]
            if np.isnan(_s):
                _cells.append("-")
                continue
            _txt = f"{_s:+.2f}/{_d:+.2f}"
            _t = res["per_factor"][_f]["tuned"][_name]
            if _t.get("verdict") == "boundary":
                _txt += "*"
            elif (_t.get("metrics") or {}).get("keep", 1.0) < 0.3:
                _txt += "†"
            _cells.append(_txt)
        lines.append("| " + _name + " | " + " | ".join(_cells) + " |")
    lines.append("")
    lines.append("## 最优叠加(保留 baseline + 可选叠加层)")
    lines.append("")
    lines.append("| 因子 | baseline | 叠加层 | final |")
    lines.append("|---|---|---|---|")
    for f in res["factors"]:
        pf = res["per_factor"][f]
        s = pf["stack"]
        lines.append(f"| {f} | {_fmt_metrics(s['baseline'])} | "
                     f"{'×'.join(s['selected']) or '(无)'} | {_fmt_metrics(s['final'])} |")
    lines.append("")
    lines.append("### 增量归因")
    lines.append("")
    for f in res["factors"]:
        att = res["per_factor"][f]["stack"]["attribution"]
        if not att:
            lines.append(f"- {f}: 无干预叠加收益达阈值(观察期保持 baseline)。")
            continue
        for a in att:
            lines.append(f"- {f} +{a['layer']}: sharpe +{a['sharpe_delta']} "
                         f"(累积 {a['cum_sharpe']}), maxDD {a['maxdd_delta']:+}, keep {a['keep']}")
    lines.append("")
    lines.append("### 拒绝的边界陷阱(贪心护栏)")
    lines.append("")
    lines.append("以下干预被判 `boundary`(单调逼近参数边界)或叠加后 keep 缩水, 被贪心叠加拒绝——")
    lines.append("它们是样本缩水/窄 regime 窗口, 不是稳健平台:")
    lines.append("")
    for f in res["factors"]:
        rej = res["per_factor"][f]["stack"].get("rejected", {})
        if rej:
            lines.append(f"- {f}: " + ", ".join(f"{n}({r})" for n, r in rej.items()))
    lines.append("")
    lines.append("## 多因子交集平台区(落实 regime 铁律)")
    lines.append("")
    for name, cp in res["cross_plateau"].items():
        if cp["count"] == 0:
            lines.append(f"- **{name}**: 无交集平台(各因子最优区不重叠 → 该干预对这批因子非通用, 谨慎)。")
        else:
            lo, hi = min(cp["common_plateau"]), max(cp["common_plateau"])
            lines.append(f"- **{name}**: 交集平台 {cp['count']} 点, 区间 [{lo:.3f}, {hi:.3f}] "
                         f"(各因子主指标都在各自 max-tol 内 → 通用稳健区)。")
    lines.append("")
    lines.append("## 观察期纪律")
    lines.append("")
    lines.append("- 本报告是**观察层配置**(非实盘): 叠加层在纸面观察 1-3 月, 确认与回测一致才可进执行轨。")
    lines.append("- 三分类读法: `plateau`=参数不敏感(安全, 可跨 regime); `peak`=窄尖峰(regime 敏感, 观察期")
    lines.append("  重点盯它是否随 regime 翻转); `boundary`=最优在参数边界(单调逼近, 警惕样本缩水陷阱, 看 keep)。")
    lines.append("- 铁律: 数学干预是放大器不是发生器; 只接受结构性因子(如 dt_inst_net)的稳健平台提升。")
    lines.append("")
    lines.append("关联 [[finagent-param-tuning-round2]] [[finagent-module-factor-grid]] "
                "[[finagent-regime-dependence-verdict]] [[finagent-pbo-cpcv-gate]]。")
    lines.append("")
    lines.append("图: `docs/plots/param_tuner_{curves,stack_curves,attribution}.png`。")
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"  报告已存: {REPORT}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--factors", default="dt_inst_net,size,analyst_upside")
    ap.add_argument("--h", type=int, default=20)
    ap.add_argument("--n", type=int, default=9)
    args = ap.parse_args()
    factors = [f.strip() for f in args.factors.split(",") if f.strip()]
    directions = {f: DIRECTIONS.get(f, "high") for f in factors}

    t0 = time.time()
    print(f"== V3 自动调参: {factors} h={args.h} ==", flush=True)
    res = pt.run(factors, directions, h=args.h, n=args.n)

    # 结果落盘(供观察层配置复用)
    serializable = {
        "h": res["h"], "factors": res["factors"],
        "per_factor": {f: {
            "static": res["per_factor"][f]["static"],
            "baseline": res["per_factor"][f]["baseline"],
            "tuned": {name: {k: v for k, v in t.items() if k != "rows"}
                      for name, t in res["per_factor"][f]["tuned"].items()},
            "stack": {k: v for k, v in res["per_factor"][f]["stack"].items()
                      if k != "final_w"},
        } for f in res["factors"]},
        "cross_plateau": res["cross_plateau"],
    }
    with open(JSON_OUT, "w", encoding="utf-8") as f:
        json.dump(serializable, f, ensure_ascii=False, indent=2, default=str)
    print(f"  结果已存: {JSON_OUT}", flush=True)

    _plot_curves(res)
    _plot_stack_curves(res)
    _plot_attribution(res)
    _plot_regime_facets(res)
    _plot_zoom(res)
    _plot_heatmaps(res)
    _plot_math_matrix(res)
    _write_report(res)
    print(f"\n== 完成 {time.time()-t0:.0f}s ==", flush=True)


if __name__ == "__main__":
    main()
