"""组合弱信号检验 (L6 范式纠正) — 用 backtest_composite 检验「非死因子」的组合是否有增量。

背景(纠正上一轮审计的过度诊断): 上一轮把「单因子崇拜」列为缺陷。但代码考古发现:
  - 组合基础设施已存在: factor_backtester.backtest_composite(components, weights) 已内建
    vs_best_single 增量(组合 test 超额 - 最强单分量 test 超额), 增量不显著 = 组合无意义。
  - param_tuner 的 run_combo_search/_combo_* 是「数学干预组合」(vol_target/own_ma/kelly),
    不是「因子组合」——两者不是一回事(干预组合是放大器非发生器, 记忆已记)。
  - 因子组合(backtest_composite) 从没在「非 truly_dead」候选上系统跑过, 跑的全是 28 死因子
    → 组合被 size β 支配、无增量。

本脚本补齐这个空: 对「非死」候选(β=size/analyst_upside, regime_tailwind=dt_inst_net,
data_defect=revenue_growth, 弱尾风=roe/rating_upgrade/insider_net/smart_analyst) 做两两/三路组合,
报 vs_best_single 增量, 落结论。

结论先行(诚实): 若增量≈0, 根因不是「没做组合」而是「没有独立弱 alpha 信号可组合」——
应转向结构套利(见 docs/revenue-source-map.md), 而非继续组合死因子。若某组合增量显著
(increment>0 且 t_nw 站得住), 则登记进 factor_resurrection_registry 升候选。

用法(项目根目录):
  python scripts/combination_search.py [--pairs] [--triples] [--horizon 20]
产: scripts/_combination_search.json
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester
from src.agent import factor_library as fl

# 非 truly_dead 候选(方向用 factor_library 默认)。排除 28 死因子。
CANDIDATES = {
    "size": "low",             # beta_disguise: 小盘β
    "analyst_upside": "high",  # beta_disguise: 动量β+费用
    "dt_inst_net": "high",     # regime_tailwind: 横截面alpha但DSR fail
    "revenue_growth": "high",  # data_defect: PIT look-ahead 马甲
    "roe": "high",             # 弱尾风(回撤轴单桶 t≈2.3)
    "rating_upgrade": "high",  # 弱尾风
    "insider_net": "high",     # 减持反转弱活口
    "smart_analyst": "high",   # 聪明钱×分析师(待观察)
}
_DIR = {"high": 1, "low": -1}
JSON_OUT = "scripts/_combination_search.json"


def _fmt(x, nd=4):
    return "—" if x is None else f"{x:.{nd}f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", action="store_true", default=True)
    ap.add_argument("--triples", action="store_true")
    ap.add_argument("--horizon", type=int, default=20)
    a = ap.parse_args()

    bt = FactorBacktester(horizon=a.horizon)
    data = bt._data()
    df = data["df"]

    # 高相关因子对(|r|≥0.7)提示冗余, 但组合仍跑——报出来让读者知道增量可能来自冗余。
    redundant = {tuple(sorted(p)) for p in fl.factor_corr_pairs(df, threshold=0.7) if p[0] in CANDIDATES and p[1] in CANDIDATES}

    names = list(CANDIDATES)
    combos: list[tuple[str, str, list[int]]] = []
    if a.pairs:
        for f1, f2 in itertools.combinations(names, 2):
            combos.append((f"{f1}+{f2}", "", [_DIR[CANDIDATES[f1]], _DIR[CANDIDATES[f2]]]))
    if a.triples:
        for f1, f2, f3 in itertools.combinations(names, 3):
            combos.append((f"{f1}+{f2}+{f3}", "", [_DIR[CANDIDATES[f1]], _DIR[CANDIDATES[f2]], _DIR[CANDIDATES[f3]]]))

    print(f"候选 {len(names)} 个, 组合 {len(combos)} 条, horizon={a.horizon}, 冗余对 {len(redundant)}")
    results = []
    for label, _, weights in combos:
        comps = [{"factor": f, "params": None} for f in label.split("+")]
        try:
            res = bt.backtest_composite(comps, weights, selection=0.10, horizon=a.horizon)
        except Exception as e:
            print(f"  [err] {label}: {e}")
            continue
        if res.get("error"):
            print(f"  [skip] {label}: {res['error']}")
            continue
        inc = (res.get("vs_best_single") or {}).get("increment")
        excess = res.get("test", {}).get("excess_per_horizon")
        nw = res.get("test", {}).get("excess_t_nw") or res.get("test", {}).get("excess_t")
        verdict = res.get("verdict")
        best = (res.get("vs_best_single") or {}).get("best_factor")
        flag = "REDUNDANT" if tuple(sorted(label.split("+"))) in redundant else ""
        results.append({"label": label, "increment": inc, "excess": excess, "t_nw": nw,
                        "verdict": verdict, "best_single": best, "redundant": flag})
        print(f"  {label:<40} 增量={_fmt(inc)} 超额={_fmt(excess)} t_nw={_fmt(nw)} 判决={verdict} 最强单={best} {flag}")

    results.sort(key=lambda r: (r["increment"] is None, -(r["increment"] or 0)))
    out = {"asof": str(__import__("datetime").date.today()), "horizon": a.horizon,
           "candidates": CANDIDATES, "redundant_pairs": sorted(redundant), "results": results}
    with open(JSON_OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # 落结论
    incs = [r["increment"] for r in results if r["increment"] is not None]
    print(f"\n=== 结论 ===")
    if incs:
        best_inc = max(incs)
        print(f"最大组合增量 = {best_inc:.4f} (组合超额 - 最强单分量超额)")
        print("→ 增量>0且显著 = 组合有价值, 登记进复活簿; 增量≈0 = 根因是「无独立弱信号可组合」非「没做组合」。")
    print(f"结果落 {JSON_OUT}")


if __name__ == "__main__":
    main()
