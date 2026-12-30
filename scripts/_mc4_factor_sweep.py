# -*- coding: utf-8 -*-
"""因子普查：同一测试件（PIT 宇宙 + 前向 + 成本 + DSR）逐因子跑一遍。

设计（2026-12-12，用户点名「什么维度、什么方面、切合实际」）：
- 方向：factor_library.FACTOR_DIRECTION（单一事实源），参数取默认值；
- 每个因子跑 **两个变体**：raw（原始 z）与 neu（行业+规模代理中性化）；
  主排名用 neu；raw 作「有多少是行业/规模暴露」的诊断；
- 覆盖率闸 50%（估值字段 2026 断供 ⇒ 估值类只能落在 2024–2025，n_dates 会显示）；
- 分两段窗口报 IC：2024–2025 / 2026（稳定性），不把两段混成一个数；
- 每个因子的两个变体都进 T ledger；DSR 的 T = 因子数（主排名）/ 2×因子数（含 raw）。

维度族（family）用于分组报告，不参与判决。
输出 logs/tmp/_mc4/_factor_sweep.json。
"""
from __future__ import annotations

import json
import math
import sys
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\scripts")

from src.agent.factor_library import FACTOR_DIRECTION, FACTORS, compute_factor  # noqa: E402
from _mc4_fwd_eval import eval_score, prepare  # noqa: E402

PRICE_INPUTS = {"close", "high", "low", "open", "pre_close", "close_nom", "volume",
                "amount", "change_pct", "turnover", "total_mv", "pe_ttm", "pb",
                "ps_ttm", "pcf_ncf", "industry"}
FLOW_INPUTS = {"inst_net", "insider_net", "block_amt", "block_wp", "block_inst_net",
               "main_net", "super_large", "large", "analyst_score", "analyst_tp",
               "upgrade", "downgrade", "holder_change", "amount"}

FAMILY = {
    "ret": "动量", "rel_ret": "动量", "sector_ret": "动量",
    "sector_rel_ret": "动量", "close_pos": "动量", "gap": "反转",
    "max_ret_20": "反转",
    "idio_vol": "波动", "idio_skewness": "波动", "ret_vol": "波动",
    "amihud_illiq": "流动", "turnover_avg": "流动", "turnover_zscore": "流动",
    "vol_ratio": "流动", "updown_vol_ratio": "流动",
    "pe_ttm": "估值", "pb": "估值", "ps_ttm": "估值", "pcf_ncf": "估值",
    "bm_ttm": "估值", "sp_ttm": "估值", "bm_lf": "估值", "ev_ebit_lyr": "估值",
    "size": "规模",
    "dt_inst_net": "资金流", "main_net_flow": "资金流", "super_large_flow": "资金流",
    "moneyflow_surge": "资金流", "block_premium": "事件", "block_inst_net": "事件",
    "insider_net": "事件",
    "analyst_rating": "分析师", "analyst_upside": "分析师", "rating_upgrade": "分析师",
    "smart_analyst": "分析师", "holder_change": "持有人",
    "roe": "质量", "roa": "质量", "net_margin": "质量", "operating_margin": "质量",
    "current_ratio": "质量", "quick_ratio": "质量", "debt_to_asset": "质量",
    "accrual_proxy": "质量", "asset_growth": "质量", "equity_growth": "质量",
    "revenue_growth": "成长", "profit_growth": "成长",
}


def family_of(name: str) -> str:
    if name in FAMILY:
        return FAMILY[name]
    if name.startswith("fpit_"):
        return "PIT财务"
    return "其他"


def tier_of(inputs: set[str]) -> str:
    if inputs <= PRICE_INPUTS:
        return "price"
    if inputs <= (PRICE_INPUTS | FLOW_INPUTS):
        return "flow"
    return "fund"


def default_params(name: str) -> dict:
    return {k: spec.get("default") for k, spec in FACTORS[name]["params"].items()}


def window_stats(rows: list[dict], lo: str, hi: str) -> dict:
    sel = [r for r in rows if r.get("ok") and lo <= r["date"] <= hi]
    if not sel:
        return {"n": 0}
    exc = np.array([r["excess"] for r in sel], dtype=float)
    net = np.array([r["excess_net"] for r in sel], dtype=float)
    ics = np.array([r["ic"] for r in sel if r["ic"] is not None], dtype=float)
    n = len(sel)
    sd = exc.std(ddof=1)
    sdn = net.std(ddof=1)
    return {
        "n": n,
        "mean_ic": round(float(ics.mean()), 5) if len(ics) else None,
        "ic_ir": round(float(ics.mean() / ics.std(ddof=1)), 3)
        if len(ics) > 1 and ics.std(ddof=1) > 0 else None,
        "mean_excess": round(float(exc.mean()), 6),
        "t_excess": round(float(exc.mean() / (sd / math.sqrt(n))), 3)
        if n > 1 and sd > 0 else None,
        "mean_excess_net": round(float(net.mean()), 6),
        "t_net": round(float(net.mean() / (sdn / math.sqrt(n))), 3)
        if n > 1 and sdn > 0 else None,
    }


def main() -> int:
    start, end = date(2024, 1, 1), date(2026, 11, 30)
    names = [n for n in FACTORS if n in FACTOR_DIRECTION]
    only = [x.strip() for x in sys.argv[sys.argv.index("--only") + 1].split(",")
            ] if "--only" in sys.argv else []
    if only:
        names = [n for n in names if n in only]
    tiers: dict[str, list[str]] = {}
    for n in names:
        tiers.setdefault(tier_of(set(FACTORS[n].get("inputs", []))), []).append(n)
    print({k: len(v) for k, v in tiers.items()}, flush=True)

    # T = 搜索空间（全部登记方向的因子），⛔ 不随 --only 的块大小变化
    n_trials = len([n for n in FACTORS if n in FACTOR_DIRECTION])
    results = []
    for tier, group in tiers.items():
        cols = sorted({c for n in group for c in FACTORS[n].get("inputs", [])
                       if c != "industry"})
        print(f"=== tier {tier} factors={len(group)} cols={len(cols)} ===", flush=True)
        prep = prepare(start, end, extra_cols=cols, freq="M", h=10,
                       st_mode="none", exclude_signal_limit_up=False)
        work = prep.work
        for name in group:
            try:
                s = compute_factor(work, name, default_params(name))
                score = pd.Series(s).to_numpy(dtype="float64")
            except Exception as e:  # noqa: BLE001
                results.append({"factor": name, "tier": tier,
                                "family": family_of(name), "ok": False,
                                "reason": f"{type(e).__name__}:{e}"})
                print("ERR", name, type(e).__name__, str(e)[:80], flush=True)
                continue
            direction = 1.0 if FACTOR_DIRECTION[name] == "high" else -1.0
            rec = {"factor": name, "tier": tier, "family": family_of(name),
                   "direction": FACTOR_DIRECTION[name]}
            for variant, neu in (("raw", ""), ("neu", "sector,size")):
                summ = eval_score(prep, score, direction=direction, top_pct=0.10,
                                  top_n_min=20, h=10,
                                  neutralize=neu,
                                  n_trials=(n_trials if variant == "neu"
                                            else 2 * n_trials),
                                  cost=True, min_coverage=0.50)
                if not summ.get("ok"):
                    rec[variant] = {"ok": False, "reason": summ.get("reason")}
                    continue
                rows = summ.pop("rows")
                cov = [r.get("coverage") for r in rows if r.get("ok")]
                rec[variant] = {
                    **{k: summ.get(k) for k in
                       ("n_dates", "min_coverage", "mean_excess", "t_excess",
                        "mean_excess_net", "t_net", "hit_rate", "mean_ic",
                        "ic_ir", "mean_turnover", "dsr", "t3", "reason_counts",
                        "mean_ls", "t_ls", "layers_mean", "mono_rho")},
                    "coverage_mean": round(float(np.mean(cov)), 4) if cov else None,
                    "w2024_25": window_stats(rows, "2024-01-01", "2025-12-31"),
                    "w2026": window_stats(rows, "2026-01-01", "2026-11-30"),
                }
            results.append(rec)
            with open("logs/tmp/_mc4/_factor_sweep_partial.jsonl", "a",
                      encoding="utf-8") as pf:
                pf.write(json.dumps(rec, ensure_ascii=False) + "\n")
            neu = rec.get("neu", {})
            print(f"{name:24s} {rec['family']:5s} neu IC={neu.get('mean_ic')} "
                  f"t={neu.get('t_excess')} net_t={neu.get('t_net')} "
                  f"DSR={neu.get('dsr')} n={neu.get('n_dates')}", flush=True)
        del prep, work

    ok = [r for r in results if isinstance(r.get("neu"), dict)
          and r["neu"].get("n_dates")]
    ok.sort(key=lambda r: (r["neu"]["mean_ic"] is None, -(r["neu"]["mean_ic"] or -9)))
    out = "logs/tmp/_mc4/_factor_sweep.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"n_trials": n_trials, "results": results,
                   "ranking_by_neu_ic": [r["factor"] for r in ok]},
                  f, ensure_ascii=False, indent=1)
    with open("logs/tmp/_mc4/_trial_ledger.jsonl", "a", encoding="utf-8") as f:
        for r in results:
            for variant in ("raw", "neu"):
                v = r.get(variant)
                if isinstance(v, dict) and v.get("n_dates"):
                    f.write(json.dumps({"at": "2026-12-12", "kind": "factor_sweep",
                                        "factor": r["factor"], "variant": variant,
                                        "n_trials": n_trials,
                                        "mean_ic": v.get("mean_ic"),
                                        "t_excess": v.get("t_excess"),
                                        "t_net": v.get("t_net"),
                                        "dsr": v.get("dsr")},
                                       ensure_ascii=False) + "\n")
    top = [(r["factor"], r["family"], r["neu"].get("mean_ic"),
            r["neu"].get("t_excess"), r["neu"].get("t_net"),
            r["neu"].get("dsr")) for r in ok[:15]]
    print("TOP15", json.dumps(top, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
