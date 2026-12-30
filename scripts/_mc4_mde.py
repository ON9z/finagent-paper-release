# -*- coding: utf-8 -*-
"""E2：MDE / 成本复现（单频率、单进程；先小窗 smoke，再全窗）。

口径：
- MDE = (z_alpha + z_power) * sigma / sqrt(T)，z=1.96+0.84（双侧 5%，power 80%）。
- sigma 分三种：策略超额（主）、多空、市场等权；T = 有效日期数。
- 面板口径：报 cross-sectional sigma 与 date-cluster SE；naive SE 会低估，不可用。
- 成本复现：gross - net 必须等于 mean(cost_rate)；cost = turnover*(2*base + illiq)。
- 只读本地 DB；不训练、不调 API。
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
from datetime import date, datetime

import numpy as np

ROOT = r"C:/Users/<USER>\finagent"
sys.path.insert(0, ROOT)
sys.path.insert(0, ROOT + r"\scripts")

from _mc4_fwd_eval import (  # noqa: E402
    BASE_COST, COST_CAP, ILLIQ_COEF, eval_score, prepare,
)

Z_ALPHA = 1.959963984540054
Z_POWER = 0.8416212335729143
Z_SUM = Z_ALPHA + Z_POWER
PERIODS_PER_YEAR = {"M": 12.0, "W": 52.0}


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _finite(xs):
    return [float(x) for x in xs if x is not None and np.isfinite(x)]


def _mean(xs):
    return float(np.mean(xs)) if xs else None


def _std(xs):
    return float(np.std(xs, ddof=1)) if len(xs) > 1 else None


def run(prep, seeds: tuple[int, ...], freq: str = "M") -> dict:
    runs = []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        score = rng.standard_normal(len(prep.work))
        res = eval_score(prep, score, n_trials=1)
        rows = [r for r in res.get("rows", []) if r.get("ok")]
        exc = _finite([r.get("excess") for r in rows])
        net = _finite([r.get("excess_net") for r in rows])
        cost = _finite([r.get("cost_rate") for r in rows])
        turn = _finite([r.get("turnover") for r in rows])
        ls = _finite([r.get("ls") for r in rows])
        runs.append({
            "seed": seed,
            "ok": bool(res.get("ok")),
            "T": len(rows),
            "mean_excess": _mean(exc),
            "mean_excess_net": _mean(net),
            "sigma_excess": _std(exc),
            "sigma_ls": _std(ls),
            "mean_cost_rate": _mean(cost),
            "mean_turnover": _mean(turn),
            "gross_minus_net": (None if _mean(exc) is None or _mean(net) is None
                                else _mean(exc) - _mean(net)),
        })

    t_eff = int(np.median([r["T"] for r in runs])) if runs else 0
    sig_exc = _mean([r["sigma_excess"] for r in runs if r["sigma_excess"] is not None])
    sig_ls = _mean([r["sigma_ls"] for r in runs if r["sigma_ls"] is not None])
    mean_cost = _mean([r["mean_cost_rate"] for r in runs
                       if r["mean_cost_rate"] is not None])
    mean_turn = _mean([r["mean_turnover"] for r in runs
                       if r["mean_turnover"] is not None])
    gross_minus_net = _mean([r["gross_minus_net"] for r in runs
                             if r["gross_minus_net"] is not None])

    mde_exc = (Z_SUM * sig_exc / math.sqrt(t_eff)
               if sig_exc is not None and t_eff > 0 else None)
    mde_ls = (Z_SUM * sig_ls / math.sqrt(t_eff)
              if sig_ls is not None and t_eff > 0 else None)

    # 市场等权序列（同日、同宇宙）
    uni = [prep.uni_mean[d] for d in prep.dates if prep.uni_mean[d] is not None]
    sig_mkt = _std(uni)
    mde_mkt = (Z_SUM * sig_mkt / math.sqrt(len(uni))
               if sig_mkt is not None and len(uni) > 1 else None)

    # 面板口径：cross-sectional sigma / naive SE / date-cluster SE
    cs_sigmas, n_stock_dates = [], 0
    for d in prep.dates:
        rec = prep.fwd[d]
        rets = [v["ret"] for v in rec.values() if v["ret"] is not None]
        if len(rets) > 2:
            cs_sigmas.append(float(np.std(rets, ddof=1)))
            n_stock_dates += len(rets)
    sig_cs = _mean(cs_sigmas)
    se_naive = (sig_cs / math.sqrt(n_stock_dates)
                if sig_cs is not None and n_stock_dates > 0 else None)
    se_cluster = (sig_mkt / math.sqrt(len(uni))
                  if sig_mkt is not None and len(uni) > 1 else None)
    mde_panel_cluster = (Z_SUM * se_cluster) if se_cluster is not None else None

    ppy = PERIODS_PER_YEAR.get(freq, 12.0)
    mde_ann = mde_exc * ppy if mde_exc is not None else None
    low_power = bool(mde_ann is not None and mde_ann > 0.04)

    return {
        "runs": runs,
        "mde": {
            "formula": "(1.96+0.84)*sigma/sqrt(T)",
            "z_sum": Z_SUM,
            "T_effective": t_eff,
            "sigma_excess": sig_exc,
            "mde_excess_period": mde_exc,
            "mde_excess_annualized": mde_ann,
            "sigma_ls": sig_ls,
            "mde_ls_period": mde_ls,
            "sigma_market": sig_mkt,
            "mde_market_period": mde_mkt,
            "periods_per_year_assumed": ppy,
            "threshold_annualized": 0.04,
            "low_power": low_power,
            "verdict": "low_power" if low_power else "adequate_power",
        },
        "panel": {
            "n_stock_dates": n_stock_dates,
            "sigma_cross_sectional_avg": sig_cs,
            "se_naive": se_naive,
            "se_date_cluster": se_cluster,
            "mde_date_cluster": mde_panel_cluster,
            "note": "naive SE 低估（横截面相关）；date-cluster SE 才是有效口径",
        },
        "cost": {
            "base_cost": BASE_COST,
            "illiq_coef": ILLIQ_COEF,
            "cost_cap": COST_CAP,
            "mean_cost_rate": mean_cost,
            "mean_turnover": mean_turn,
            "gross_minus_net": gross_minus_net,
            "diff": (None if mean_cost is None or gross_minus_net is None
                     else abs(gross_minus_net - mean_cost)),
            "tolerance": 1e-6,
            "reproduced": bool(mean_cost is not None and gross_minus_net is not None
                               and mean_cost > 0 and gross_minus_net > 0
                               and abs(gross_minus_net - mean_cost) < 1e-6),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2025-01-01")
    ap.add_argument("--end", default="2025-12-31")
    ap.add_argument("--freq", choices=["M", "W"], default="M")
    ap.add_argument("--h", type=int, default=10)
    ap.add_argument("--seeds", default="7,8,9")
    ap.add_argument("--json", default="logs/tmp/_mc4/_mde_20261213.json")
    a = ap.parse_args()
    seeds = tuple(int(x.strip()) for x in a.seeds.split(",") if x.strip())

    prep = prepare(_d(a.start), _d(a.end), freq=a.freq, h=a.h)
    res = run(prep, seeds, a.freq)
    out = {
        "ok": bool(res["cost"]["reproduced"]
                   and res["mde"]["T_effective"] > 0
                   and res["mde"]["mde_excess_period"] is not None),
        "experiment": "E2_mde_cost",
        "contract_hash": "2bea312d74e72e0503ab51608d1266fc151dd402a7af1b3a7a8b2affbad61f2b",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "interpreter": sys.executable,
        "data": {"start": a.start, "end": a.end, "freq": a.freq, "h": a.h,
                 "n_dates": len(prep.dates), "seeds": list(seeds)},
        **res,
    }
    path = pathlib.Path(a.json)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({
        "ok": out["ok"], "json": str(path),
        "freq": a.freq, "n_dates": len(prep.dates),
        "T_effective": res["mde"]["T_effective"],
        "mde_excess_period": res["mde"]["mde_excess_period"],
        "mde_excess_annualized": res["mde"]["mde_excess_annualized"],
        "low_power": res["mde"]["low_power"],
        "cost_reproduced": res["cost"]["reproduced"],
    }, ensure_ascii=False))
    return 0 if out["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
