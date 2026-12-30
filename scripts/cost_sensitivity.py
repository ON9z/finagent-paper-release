"""成本假阴性敏感性重判 (#260)。

背景: 成本模型曾高估 ~2× 已修 ([[finagent-cost-model-correction]])。但「cost_kill」死因的因子
可能被(仍偏高的)成本误杀成假阴性——毛 alpha 薄但真实, 被成本吃掉后 net 转负。本脚本对 cost_kill
嫌疑因子在成本 ±50% 下重判。

关键化简: 成本模型 `cost_i = scale*(BASE + ILLIQ*median/amount_i)`, 且**选股只依赖因子排名、
与成本无关**。故净超额序列 `excess_net_i = excess_i - scale*cost_top_i` 对 scale 是**线性**的。
于是只需**每个 (factor,h) 跑一次**基线, 取逐日 excess/cost_top, 再解析式缩放成本到任意档——
不必对每个成本档重跑整个回测(省掉 permutation/regime/CPCV 等与成本无关的昂贵步骤)。

判定:
  - net 在 0.5× 成本下翻正(且 |NW t| 站得住) → 假阴性嫌疑(薄 alpha 被高估成本误杀), 记复活簿复查。
  - net 在 1.5× 成本下仍显著正 → 成本不敏感, 非 cost_kill(真 alpha 或 β)。
  - net 在 0.5× 下仍负/不显著 → 真死(连便宜成本都救不活)。

候选: size(h5/h10, 记忆「动态成本下 h5/h10 净转负仅 h20 活」), analyst_upside(h20,
「成本修正后 h20 活但仍是β」)。direction: size=low, analyst_upside=high。neutralize=None
隔离纯成本敏感性(中性化是另一维 beta_disguise, 见 #168)。

用法(项目根目录):
  python scripts/cost_sensitivity.py
产: scripts/_cost_sensitivity.json (逐因子写, 中断可续)
"""
from __future__ import annotations

import json
import sys
from datetime import date

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
from src.agent.factor_backtester import FactorBacktester, _series_t
from src.agent import factor_library as fl

CANDIDATES = [
    ("size", "low", 5,  "cost_kill: 动态成本下 h5 净转负"),
    ("size", "low", 10, "cost_kill: 动态成本下 h10 净转负(仅 h20 活)"),
    ("analyst_upside", "high", 20, "cost_kill: 成本修正后 h20 活但仍 β"),
]
SCALES = [0.5, 1.0, 1.5]
JSON_OUT = "scripts/_cost_sensitivity.json"


def _f(x, nd=4):
    return "—" if x is None else f"{x:.{nd}f}"


def main() -> None:
    bt = FactorBacktester()
    data = bt._data()
    df = data["df"]
    print(f"数据加载完成: {len(df):,} 行。成本敏感性重判 {len(CANDIDATES)} 配置 × {len(SCALES)} 档\n")
    print(f"{'因子':<16}{'h':>3} | {'成本档':>6} {'毛超额':>9} {'净超额':>9} {'净t(NW)':>8} {'成本top':>9}")
    print("-" * 78)

    out = {"asof": date.today().isoformat(), "cost_model": "cost_i=scale*(BASE+ILLIQ*median/amt), 净序列=excess-scale*cost_top 线性缩放",
           "candidates": []}
    for factor, direction, h, note in CANDIDATES:
        since = fl.FACTORS[factor]["available_since"]
        fv = fl.compute_factor(df, factor, None)
        r, _, _, _ = bt._backtest_series(df, fv, since, direction, 0.10, h,
                                         neutralize=None, cost_scale=1.0)
        if len(r) == 0:
            print(f"  [err] {factor} h{h}: 无样本")
            continue
        excess = r["excess"].to_numpy(dtype=float)
        cost_top = r["cost_top"].to_numpy(dtype=float)
        gross = float(excess.mean())
        per = {"factor": factor, "direction": direction, "horizon": h, "note": note,
               "n_dates": int(len(r)), "scales": {}}
        for s in SCALES:
            net = excess - s * cost_top
            net_mean = float(net.mean())
            nw_t, naive_t = _series_t(net, lags=h)
            per["scales"][str(s)] = {"gross": gross, "net": net_mean,
                                     "net_t_nw": float(nw_t), "net_t_naive": float(naive_t),
                                     "cost_top": float(cost_top.mean() * s)}
            print(f"{factor:<16}{h:>3} | {s:>6.1f} {_f(gross):>9} {_f(net_mean):>9} {_f(nw_t,2):>8} {_f(cost_top.mean()*s):>9}")
            sys.stdout.flush()
        out["candidates"].append(per)
        with open(JSON_OUT, "w", encoding="utf-8") as f:  # 逐因子落盘, 中断可续
            json.dump(out, f, ensure_ascii=False, indent=2)

    # 落结论
    print(f"\n=== 结论 ===")
    for r in out["candidates"]:
        s05 = r["scales"]["0.5"]; s10 = r["scales"]["1.0"]; s15 = r["scales"]["1.5"]
        label = f"{r['factor']} h{r['horizon']}"
        if s05["net"] > 0 and s05["net_t_nw"] >= 2.0 and s10["net"] <= 0:
            print(f"  {label:<22} ⚠ 假阴性嫌疑: 0.5×成本净转正({s05['net']:.4f}, tNW={_f(s05['net_t_nw'],2)}) 但 1.0× 转负 → 成本敏感, 记复活簿复查")
        elif s15["net"] > 0 and s15["net_t_nw"] >= 2.0:
            print(f"  {label:<22} ✅ 成本稳健: 1.5×成本仍净正({s15['net']:.4f}, tNW={_f(s15['net_t_nw'],2)}) → 非 cost_kill")
        elif s05["net"] <= 0:
            print(f"  {label:<22} ✗ 真死: 0.5×成本仍净负({s05['net']:.4f}) → 连便宜成本都救不活")
        else:
            print(f"  {label:<22} — 边界: 0.5×正({s05['net']:.4f},tNW={_f(s05['net_t_nw'],2)}) 但 1.0×负({s10['net']:.4f}) → 假阴性嫌疑待查")
    print(f"\n结果落 {JSON_OUT}")


if __name__ == "__main__":
    main()
