"""Part C: PBO/CPCV 扩到组合选择 (task #150) — 组合胜者过 CPCV。

组合搜索(2/3路)枚举了 C(12,2)+C(12,3)=286 个子集 → 选出的最优组合带「look-elsewhere」选择偏置,
其 sharpe 被多重比较抬高(286 次抽样挑最大)。这里把组合层胜者(以及 baseline + 结构赢家
ma_filter×kelly)的**加权超额序列**喂进 pbo_single(单策略 CPCV 变体), 报 PBO(样本外翻号概率)。

回答「需要更新最严标准吗」: 若组合胜者 PBO 远高于结构赢家, 说明组合搜索的胜者只是「286 次抽样
的最幸运者」, 应把 CPCV 也设为组合候选的必经闸门, 而非只看单次回测 sharpe。

用法(项目根目录):
  python scripts/run_combo_pbo.py
产出: scripts/_combo_pbo.json + docs/param-tuner-combo-pbo.md
"""
from __future__ import annotations

import json
import sys
from datetime import date

import numpy as np

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import param_tuner as pt
from src.agent.backtest_overfit import pbo_single

H = 20
FACTOR = "dt_inst_net"
DIR = "high"
N_TOP = 10
JSON_OUT = "scripts/_combo_pbo.json"
REPORT = "docs/param-tuner-combo-pbo.md"


def _pnl(net: np.ndarray, w: np.ndarray) -> np.ndarray:
    """策略完整长度每日 P&L: 空仓期(w=0)=0, 尾部未走完(NaN)=0。与追踪器口径一致。"""
    return np.nan_to_num(net, nan=0.0) * w


def _candidate(net, inp, name, w) -> dict:
    """跑 pbo_single(CPCV), 返回 {name, keep, pbo 或 None}。"""
    pnl = _pnl(net, w)
    pbo = pbo_single(pnl, n_blocks=6, n_test_blocks=2, embargo=H)
    keep = round(float((w > 0).sum()) / max(len(net), 1), 3)
    if not pbo:
        return {"name": name, "keep": keep, "pbo": None,
                "oos_mean_excess": None, "oos_pos_frac": None, "n_paths": 0}
    return {"name": name, "keep": keep, **pbo}


def main():
    # 读缓存(不 refresh, 组合搜索用的是同一份冻结序列); 扫参/组合/权重全是免费的。
    net, dates, market, _ = pt._backtest_factor(FACTOR, DIR, H)
    inp = pt._prep_inputs(net, dates, market, H)  # 显式传 H: 自身态 roll_* 需 shift(H) 对齐前向收益(防 look-ahead)
    tuned = {n: pt.tune(net, inp, n, H) for n in pt.INTERVENTIONS}
    combos, cstats = pt.combos(net, inp, tuned, H, ks=(2, 3))

    cands = []
    # baseline: 裸因子(w=1)
    cands.append(_candidate(net, inp, "baseline(裸因子)", np.ones(len(net))))
    # 结构赢家: ma_filter(115) × kelly(0.05) (冻结观察配置)
    w = pt._weight("ma_filter", 115.0, inp) * pt._weight("kelly", 0.05, inp)
    cands.append(_candidate(net, inp, "ma_filter(115)×kelly(0.05) [结构赢家]", w))
    # 组合搜索 top-N
    for c in combos[:N_TOP]:
        w = np.ones(len(net))
        for n in c["subset"]:
            w = w * pt._weight(n, c["params"][n], inp)
        tag = " †boundary" if c["has_boundary"] else ""
        cands.append(_candidate(net, inp, "×".join(c["subset"]) + tag, w))

    # 排序: 结构赢家/基线在前, 组合按 PBO 升序(越低越稳健)排
    head = cands[:2]
    tail = sorted(cands[2:], key=lambda x: (x["pbo"] is None, x["pbo"]))
    ordered = head + tail

    print(f"[PBO] dt_inst_net 组合选择 CPCV (n={len(net)}, h={H}, embargo={H}, C(6,2)=15路径)")
    print(f"{'候选':<42s} {'PBO':>5s} {'OOS均值':>10s} {'OOS正占比':>9s} {'keep':>6s}")
    for c in ordered:
        if c["pbo"] is None:
            print(f"{c['name']:<42s}   N/A   {'—':>10s} {'—':>9s} {c['keep']:>6.2f}")
        else:
            print(f"{c['name']:<42s} {c['pbo']:>5.2f} {c['oos_mean_excess']:>10.6f} "
                  f"{c['oos_pos_frac']:>9.2f} {c['keep']:>6.2f}")
    print(f"\n组合搜索: 枚举 {cstats['enumerated']} 过护栏 {cstats['passed']} "
          f"(拒 keep {cstats['rejected_keep']} / 拒 maxDD {cstats['rejected_maxdd']})")

    out = {
        "asof": date.today().isoformat(), "factor": FACTOR, "h": H,
        "n": int(len(net)),
        "combo_stats": cstats,
        "candidates": ordered,
    }
    with open(JSON_OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2, default=str)
    _write_report(out, ordered)
    print(f"\n完成 → {REPORT}", flush=True)


def _write_report(out, ordered):
    lines = []
    lines.append("# 组合选择 CPCV 过拟合体检 (run_combo_pbo)")
    lines.append("")
    lines.append(f"> 生成 {out['asof']} | dt_inst_net h={out['h']} | n={out['n']} | "
                 "pbo_single(6块取2测, embargo=20, C(6,2)=15路径)")
    lines.append("")
    lines.append("口径: 把每条候选策略的**完整长度每日 P&L**(net×w, 空仓=0)喂进单策略 CPCV。"
                 "PBO=15 条重切路径里「OOS 超额≤0 或 IS/OOS 翻号」的占比, 越接近 1 越像过拟合。")
    lines.append("")
    lines.append("| 候选 | PBO | OOS均值超额 | OOS正占比 | keep |")
    lines.append("|---|---|---|---|---|")
    for c in ordered:
        if c["pbo"] is None:
            lines.append(f"| {c['name']} | N/A | — | — | {c['keep']} |")
        else:
            lines.append(f"| {c['name']} | {c['pbo']:.2f} | {c['oos_mean_excess']:.6f} "
                         f"| {c['oos_pos_frac']:.2f} | {c['keep']} |")
    lines.append("")
    lines.append("## 结论")
    lines.append("")
    lines.append("(见对话中的判定: 结构赢家 vs 组合胜者的 PBO 对比, 决定是否把 CPCV 设为组合候选闸门)")
    lines.append("")
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
