"""#2 补满: 把 2/3路组合搜索 + 坐标下降 + 持久化 覆盖到全部 5 因子(除已完成的 dt_inst_net)。

run_combo_search.py 只对 dt_inst_net 做了完整 2/3路组合(枚举 286 子集 + 坐标下降 + JSON + 报告);
_combo_remaining_factors.py 对其余 4 因子(size/analyst_upside/insider_net/smart_analyst)只枚举打印
top5 —— 无坐标下降、无持久化, 结果只活在 stdout 里。本脚本把 4 因子补到与 dt_inst_net 同级:
枚举 C(12,2)+C(12,3) → 三护栏(拒 keep<0.30 / 拒 maxDD 恶化>0.02 / boundary 标记) → 坐标下降 →
落 JSON(_combo_all_factors.json) + 追加报告(docs/param-tuner-combo-report.md)。

数据源: 复用 scripts/_rawseries_*.npz 缓存(_backtest_factor 无 refresh), 扫参不回测, 秒级。
单扫 tuned 参数从 _combo_search.json 读(与 dt_inst_net 同一套, 保证跨因子可比)。

用法(项目根目录):
  python scripts/_combo_all_factors.py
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

H = 20
FACTORS = {"size": "low", "analyst_upside": "high",
           "insider_net": "low", "smart_analyst": "high"}
JSON_OUT = "scripts/_combo_all_factors.json"
REPORT = "docs/param-tuner-combo-report.md"
TOP_K = 8        # 每个因子枚举后进入坐标下降的组合数


def _mrow(m):
    if not m:
        return {}
    return {k: m.get(k) for k in ("sharpe", "max_dd", "t_nw", "net", "keep")}


def _fmt(v, nd=4):
    return "—" if v is None else f"{v:.{nd}f}"


def main():
    market = pt._load_market()
    data = json.load(open("scripts/_combo_search.json", encoding="utf-8"))
    out = {"asof": date.today().isoformat(), "h": H, "factors": {}}

    for f, direction in FACTORS.items():
        net, dates, _, _ = pt._backtest_factor(f, direction, H)
        if not dates.is_monotonic_increasing:
            idx = np.argsort(dates.values)
            net, dates = net[idx], dates[idx]
        inp = pt._prep_inputs(net, dates, market)
        baseline = pt._eval(net, np.ones(len(net)), H)
        tuned = {name: {"tuned": t.get("tuned"), "verdict": t.get("verdict")}
                 for name, t in data["factors"][f]["tuned"].items()}
        combos, stats = pt.combos(net, inp, tuned, H, ks=(2, 3))

        refined = []
        for c in combos[:TOP_K]:
            r = pt.coord_descent(net, inp, c["subset"], H, tuned)
            refined.append({"subset": c["subset"], "has_boundary": c["has_boundary"],
                            "before": _mrow(c["metrics"]),
                            "after": _mrow(r["metrics"]), "params": r["params"]})

        out["factors"][f] = {
            "baseline": _mrow(baseline),
            "stats": stats,
            "top": [{"subset": c["subset"], "dims": c["dims"],
                     "has_boundary": c["has_boundary"],
                     "metrics": _mrow(c["metrics"])} for c in combos[:TOP_K]],
            "refined": refined,
        }

        print(f"\n=== {f}  baseline sharpe={baseline['sharpe']} "
              f"maxDD={baseline['max_dd']} keep={baseline['keep']} ===", flush=True)
        print(f"  枚举 {stats['enumerated']} 过护栏 {stats['passed']} "
              f"(拒keep {stats['rejected_keep']} / 拒maxDD {stats['rejected_maxdd']})")
        for c in combos[:TOP_K]:
            m = c["metrics"]
            tag = "†boundary" if c["has_boundary"] else "   plateau"
            print(f"  {'×'.join(c['subset']):28s} {tag:11s} sharpe={m['sharpe']} "
                  f"maxDD={m['max_dd']} keep={m['keep']} t_nw={m['t_nw']}")
        for r in refined:
            b, a = r["before"], r["after"]
            if (a.get("sharpe") is not None and b.get("sharpe") is not None
                    and (abs(a["sharpe"] - b["sharpe"]) > 1e-4
                         or abs(a.get("max_dd", 0) - b.get("max_dd", 0)) > 1e-4)):
                print(f"    调后 {'×'.join(r['subset'])}: "
                      f"{_fmt(b['sharpe'])}→{_fmt(a['sharpe'])} / "
                      f"maxDD {_fmt(b['max_dd'])}→{_fmt(a['max_dd'])}")

    with open(JSON_OUT, "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, indent=2, default=str)
    _append_report(out)
    print(f"\n完成 → {JSON_OUT} + {REPORT}", flush=True)


def _append_report(out):
    """追加 4 因子 2/3路组合结果到报告(只追加不覆盖, 保留 dt_inst_net 既有段落)。"""
    lines = ["", "", "## 其余 4 因子 2路+3路 组合搜索(补满, {})".format(out["asof"]), ""]
    lines.append("与 dt_inst_net 同级: 枚举 C(12,2)+C(12,3) → 三护栏 → 坐标下降。"
                 "单扫 tuned 参数与 dt_inst_net 同一套(读 _combo_search.json), 保证跨因子可比。")
    lines.append("")
    for f in FACTORS:
        d = out["factors"][f]
        lines.append(f"### {f}(baseline sharpe={_fmt(d['baseline']['sharpe'])} "
                     f"maxDD={_fmt(d['baseline']['max_dd'])})")
        lines.append("")
        s = d["stats"]
        lines.append(f"枚举 {s['enumerated']} → 过护栏 {s['passed']} "
                     f"(拒keep {s['rejected_keep']} / 拒maxDD {s['rejected_maxdd']})。")
        lines.append("")
        lines.append("| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for i, r in enumerate(d["refined"], 1):
            m = r["before"]
            tag = "†" if r["has_boundary"] else ""
            a = r["after"]
            lines.append(f"| {i} | {'×'.join(r['subset'])}{tag} "
                         f"| {_fmt(m['sharpe'])} | {_fmt(m['t_nw'],3)} | {_fmt(m['net'],6)} "
                         f"| {_fmt(m['max_dd'])} | {m['keep']} "
                         f"| {_fmt(a['sharpe'])}/{_fmt(a['max_dd'])} |")
        lines.append("")
    with open(REPORT, "a", encoding="utf-8") as fp:
        fp.write("\n".join(lines))


if __name__ == "__main__":
    main()
