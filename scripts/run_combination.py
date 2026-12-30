"""组合弱信号叠加检验 (#269) — 把「方向对但单薄」的信号组合, 检验组合是否有 vs_best_single 增量。

薄信号(各自 h20 方向对但单薄, 且都是 β/regime 顺风非纯 α):
  size           小盘β         direction=low  → weight -1
  analyst_upside 分析师上调    direction=high → weight +1
  dt_inst_net    机构净流入    direction=high → weight +1

组合 = Σ weight × cross-sectional-zscore(component), direction=high。
关键输出 vs_best_single.increment = 组合 test 超额 - 最强单分量 test 超额。
增量不显著 ≈ 组合无意义(叠加不产生新 alpha)。

因为三个信号覆盖悬殊(size 稠密 / analyst 17.9% / dt_inst_net 3.7%), 用 nan_zero=True:
缺失分量填 0(缺失=中性不 tilt), 否则 NaN 传播会让组合覆盖坍缩到最稀疏分量(纯机械坍缩, 非真组合)。

三个组合:
  C1 全量:    size(-1) + analyst_upside(+1) + dt_inst_net(+1)
  C2 纯alpha: analyst_upside(+1) + dt_inst_net(+1)   (剔除 size β, 测薄 alpha 是否互补)
  C3 β+α:     size(-1) + analyst_upside(+1)

运行(重活, detach 别 run_in_background, 见 run_combination_detached.bat):
  python -m scripts.run_combination
"""
from __future__ import annotations
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.agent.factor_backtester import FactorBacktester

H = 20
SELECTION = 0.10

SIZE = {"factor": "size", "params": {}}
ANALYST = {"factor": "analyst_upside", "params": {}}
DTINST = {"factor": "dt_inst_net", "params": {"days": 10}}

COMBOS = [
    ("C1_size+analyst+dtinst", [SIZE, ANALYST, DTINST], [-1, 1, 1]),
    ("C2_analyst+dtinst", [ANALYST, DTINST], [1, 1]),
    ("C3_size+analyst", [SIZE, ANALYST], [-1, 1]),
]


def _summary(res: dict) -> str:
    te = res.get("test", {}).get("excess_per_horizon")
    te = f"{te:+.5f}" if te is not None else str(te)
    vsb = res.get("vs_best_single")
    lines = [f"  组合test超额={te}  verdict={res.get('verdict')}"]
    if vsb:
        lines.append(f"  vs_best_single: best={vsb.get('best_factor')}({vsb.get('best_direction')}) "
                     f"best_excess={vsb.get('best_test_excess')} "
                     f"composite_excess={vsb.get('composite_test_excess')} "
                     f"increment={vsb.get('increment')}")
    return "\n".join(lines)


def main() -> int:
    bt = FactorBacktester(horizon=H)
    results = {}
    for name, comps, ws in COMBOS:
        t0 = time.time()
        print(f"\n===== {name} =====", flush=True)
        try:
            res = bt.backtest_composite(comps, ws, direction="high",
                                        selection=SELECTION, horizon=H, nan_zero=True)
            print(f"耗时 {time.time()-t0:.1f}s", flush=True)
            print(_summary(res), flush=True)
            results[name] = res
        except Exception as e:
            import traceback
            print(f"ERROR {name}: {e}", flush=True)
            traceback.print_exc()
            results[name] = {"error": str(e)}

    out = "generated_factors/combination_result.json"
    os.makedirs("generated_factors", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n完整结果 → {out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
