"""2路+3路 组合搜索 + 数学×因子效应全表 (用户 09-08 规格)。

在 dt_inst_net 上枚举 2/3 路子集组合(权重相乘, 三护栏过滤), top 组合坐标下降联合调参;
同时把 5 因子 × 12 干预的 1 路效应全表摆出来, 供提炼「数学干预族 × 因子类型」底层规律。

用法(项目根目录):
  python scripts/run_combo_search.py
产出: scripts/_combo_search.json + docs/param-tuner-combo-report.md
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

# 5 个观察因子(方向): dt_inst_net/size/analyst_upside 是活候选,
# insider_net(减持反转弱活口)/smart_analyst(聪明钱×分析师双确认) 是待观察项。
FACTORS = {
    "dt_inst_net": "high",
    "size": "low",
    "analyst_upside": "high",
    "insider_net": "low",
    "smart_analyst": "high",
}
H = 20
JSON_OUT = "scripts/_combo_search.json"
REPORT = "docs/param-tuner-combo-report.md"

DIM_LABEL = {"market": "市场状态", "own": "因子自身"}


def _mrow(m):
    if not m:
        return {}
    return {k: m.get(k) for k in ("sharpe", "max_dd", "t_nw", "net", "keep")}


def _fmt(v, nd=4):
    return "—" if v is None else f"{v:.{nd}f}"


def main():
    market = pt._load_market()
    per_factor = {}
    for f, direction in FACTORS.items():
        net, dates, _, static = pt._backtest_factor(f, direction, H)
        inp = pt._prep_inputs(net, dates, market, H)  # 显式传 H: 自身态 roll_* 需 shift(H) 对齐前向收益(防 look-ahead)
        baseline = pt._eval(net, np.ones(len(net)), H)
        tuned = {}
        for name in pt.INTERVENTIONS:
            tuned[name] = pt.tune(net, inp, name, H)
        per_factor[f] = {"net": net, "dates": dates, "inp": inp,
                         "baseline": baseline, "tuned": tuned, "static": static}
        print(f"[{f}] baseline sharpe={baseline['sharpe']} "
              f"maxDD={baseline['max_dd']} keep={baseline['keep']}", flush=True)

    # ── 2路+3路 组合搜索 (dt_inst_net) ──
    tgt = per_factor["dt_inst_net"]
    combos, cstats = pt.combos(tgt["net"], tgt["inp"], tgt["tuned"], H, ks=(2, 3))
    print(f"\n[combo] dt_inst_net 2/3路: 枚举 {cstats['enumerated']} "
          f"过护栏 {cstats['passed']} "
          f"(拒 keep {cstats['rejected_keep']} / 拒 maxDD {cstats['rejected_maxdd']})",
          flush=True)

    refined = []
    for c in combos[:10]:
        r = pt.coord_descent(tgt["net"], tgt["inp"], c["subset"], H, tgt["tuned"])
        refined.append({"subset": c["subset"],
                        "before": _mrow(c["metrics"]),
                        "after": _mrow(r["metrics"]), "params": r["params"]})

    # ── JSON ──
    out = {
        "asof": date.today().isoformat(), "h": H,
        "factors": {f: {"baseline": _mrow(per_factor[f]["baseline"]),
                        "tuned": {n: {"verdict": per_factor[f]["tuned"][n]["verdict"],
                                      "tuned": per_factor[f]["tuned"][n]["tuned"],
                                      "metrics": _mrow(per_factor[f]["tuned"][n]["metrics"])}
                                  for n in pt.INTERVENTIONS},
                        "static": per_factor[f]["static"]}
                    for f in FACTORS},
        "combo_dt_inst_net": {
            "stats": cstats,
            "top": [{"subset": c["subset"], "dims": c["dims"],
                     "has_boundary": c["has_boundary"],
                     "metrics": _mrow(c["metrics"])} for c in combos[:20]],
            "refined": refined,
        },
    }
    with open(JSON_OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2, default=str)

    _write_report(out, combos, refined, per_factor)
    print(f"\n完成 → {REPORT}", flush=True)


def _write_report(out, combos, refined, per_factor):
    lines = []
    lines.append("# 组合搜索 + 数学×因子效应报告 (run_combo_search)")
    lines.append("")
    lines.append(f"> 生成 {out['asof']} | h={H} | 5 因子 × 12 干预 | dt_inst_net 2路+3路组合")
    lines.append("")
    lines.append("引擎: 权重型干预(叠加在预计算超额序列上, 扫参不回测, 免费)。三护栏: "
                 "拒 boundary / 拒 keep<0.30 / 拒 maxDD 恶化>0.02(相对 baseline)。")
    lines.append("")

    # ── 1路 全表 ──
    lines.append("## 1路: 5因子 × 12干预 效应全表")
    lines.append("")
    lines.append("| 因子 | 干预 | 维度 | tuned | 判定 | sharpe | t_nw | net | maxDD | keep |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for f in FACTORS:
        for name in pt.INTERVENTIONS:
            t = per_factor[f]["tuned"][name]
            m = t.get("metrics")
            dim = DIM_LABEL[pt.INTERVENTIONS[name]["dim"]]
            if m:
                lines.append(f"| {f} | {name} | {dim} | {t['tuned']} | {t['verdict']} "
                             f"| {_fmt(m['sharpe'])} | {_fmt(m['t_nw'],3)} "
                             f"| {_fmt(m['net'],6)} | {_fmt(m['max_dd'])} | {m['keep']} |")
            else:
                lines.append(f"| {f} | {name} | {dim} | {t['tuned']} | {t['verdict']} "
                             f"| — | — | — | — | — |")
    lines.append("")

    # ── baseline 行 ──
    lines.append("### baseline(无叠加)")
    lines.append("")
    lines.append("| 因子 | sharpe | t_nw | net | maxDD | keep |")
    lines.append("|---|---|---|---|---|---|")
    for f in FACTORS:
        b = per_factor[f]["baseline"]
        lines.append(f"| {f} | {_fmt(b['sharpe'])} | {_fmt(b['t_nw'],3)} "
                     f"| {_fmt(b['net'],6)} | {_fmt(b['max_dd'])} | {b['keep']} |")
    lines.append("")

    # ── 组合搜索 ──
    lines.append("## dt_inst_net 2路+3路 组合搜索")
    lines.append("")
    s = out["combo_dt_inst_net"]["stats"]
    lines.append(f"枚举 {s['enumerated']} 个子集(C(12,2)+C(12,3)) → 过护栏 {s['passed']} "
                 f"→ 拒绝 {s['rejected_keep']} 个(keep<0.30) + {s['rejected_maxdd']} 个(maxDD恶化>0.02)。"
                 "带 † 的子集含 boundary 干预(边界陷阱叠进去)。")
    lines.append("")
    lines.append("| # | 子集 | 维度 | sharpe | t_nw | net | maxDD | keep |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for i, c in enumerate(combos[:20], 1):
        m = c["metrics"]
        dims = "×".join(DIM_LABEL[d] for d in c["dims"])
        tag = "†" if c["has_boundary"] else ""
        lines.append(f"| {i} | {'×'.join(c['subset'])}{tag} | {dims} "
                     f"| {_fmt(m['sharpe'])} | {_fmt(m['t_nw'],3)} | {_fmt(m['net'],6)} "
                     f"| {_fmt(m['max_dd'])} | {m['keep']} |")
    lines.append("")

    # ── 坐标下降 ──
    lines.append("## top 组合 坐标下降联合调优")
    lines.append("")
    lines.append("| 子集 | before sharpe/maxDD/keep | after sharpe/maxDD/keep | 调后参数 |")
    lines.append("|---|---|---|---|")
    for r in refined:
        b, a = r["before"], r["after"]
        params = ", ".join(f"{k}={v}" for k, v in r["params"].items())
        lines.append(f"| {'×'.join(r['subset'])} "
                     f"| {_fmt(b.get('sharpe'))}/{_fmt(b.get('max_dd'))}/{b.get('keep')} "
                     f"| {_fmt(a.get('sharpe'))}/{_fmt(a.get('max_dd'))}/{a.get('keep')} "
                     f"| {params} |")
    lines.append("")

    # 规律总结占位(由思考补齐)
    lines.append("## 规律总结")
    lines.append("")
    lines.append("(见对话中的提炼, 已并入本报告)")

    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
