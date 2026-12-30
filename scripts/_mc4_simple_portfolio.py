# -*- coding: utf-8 -*-
"""E5：简单组合前向净超额（低波 + 反转 Top10% 等权）。

- 信号 = z(-idio_vol) + z(-ret(20))；行业+规模中性化；Top 10% 等权。
- 成本 = turnover*(2*10bp+illiq)；月度决策；h=10。
- 稳定性：2024–2025 vs 2026；CPCV 式 4 块抽 2 块的 OOS 分布（无拟合参数）。
- 判据：年化净超额≥2% & 净 t≥3 & DSR≥0.95。
- 单进程、一次 prepare；只读本地 DB；不训练、不调 API。
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
from datetime import date, datetime
from itertools import combinations

import numpy as np

ROOT = r"C:/Users/<USER>\finagent"
sys.path.insert(0, ROOT)
sys.path.insert(0, ROOT + r"\scripts")

from _mc4_fwd_eval import eval_score, prepare  # noqa: E402
from src.agent.factor_library import compute_composite  # noqa: E402

CONTRACT_HASH = "2bea312d74e72e0503ab51608d1266fc151dd402a7af1b3a7a8b2affbad61f2b"


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _stats(xs):
    xs = np.asarray([x for x in xs if x is not None and np.isfinite(x)], dtype=float)
    n = len(xs)
    if n == 0:
        return {"n": 0}
    mean = float(xs.mean())
    sd = float(xs.std(ddof=1)) if n > 1 else None
    t = (mean / (sd / math.sqrt(n))) if (sd and sd > 0) else None
    return {"n": n, "mean": mean, "sd": sd, "t": t}


def _max_dd(xs):
    xs = [x for x in xs if x is not None and np.isfinite(x)]
    if not xs:
        return None
    cum = np.cumsum(np.asarray(xs, dtype=float))
    peak = np.maximum.accumulate(cum)
    return float((cum - peak).min())


def _block_oos(rows, n_blocks: int = 4, take: int = 2):
    idx = np.arange(len(rows))
    if len(idx) < n_blocks * 2:
        return {"ok": False, "reason": "too_few_rows", "n": len(rows)}
    blocks = np.array_split(idx, n_blocks)
    vals = []
    for comb in combinations(range(n_blocks), take):
        sel = np.concatenate([blocks[i] for i in comb])
        xs = [rows[i].get("excess_net") for i in sel
              if rows[i].get("excess_net") is not None]
        xs = [x for x in xs if np.isfinite(x)]
        if xs:
            vals.append(float(np.mean(xs)))
    return {"ok": True, "n_blocks": n_blocks, "take": take,
            "n_combinations": len(vals),
            "values": [round(v, 6) for v in vals],
            "frac_positive": (sum(1 for v in vals if v > 0) / len(vals)) if vals else None,
            "min": min(vals) if vals else None, "max": max(vals) if vals else None}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2026-11-30")
    ap.add_argument("--json", default="logs/tmp/_mc4/_simple_portfolio_20261213.json")
    a = ap.parse_args()

    prep = prepare(_d(a.start), _d(a.end), extra_cols=["close", "change_pct", "turnover"],
                   freq="M", h=10, st_mode="none", exclude_signal_limit_up=False)
    components = [{"factor": "idio_vol", "params": {}},
                  {"factor": "ret", "params": {"days": 20}}]
    score = np.asarray(compute_composite(prep.work, components, [-1, -1]),
                       dtype="float64")

    res = eval_score(prep, score, direction=1.0, top_pct=0.10, top_n_min=20, h=10,
                     neutralize="sector,size", n_trials=1, cost=True,
                     min_coverage=0.50)
    rows = res.pop("rows", [])
    good = [r for r in rows if r.get("ok")]
    res_t2 = eval_score(prep, score, direction=1.0, top_pct=0.10, top_n_min=20, h=10,
                        neutralize="sector,size", n_trials=2, cost=True,
                        min_coverage=0.50)
    net = [r.get("excess_net") for r in good]
    ann_net = (res.get("mean_excess_net") * 12.0
               if res.get("mean_excess_net") is not None else None)
    sub = {
        "w2024_2025": _stats([r.get("excess_net") for r in good
                              if str(r.get("date", "")) <= "2025-12-31"]),
        "w2026": _stats([r.get("excess_net") for r in good
                         if str(r.get("date", "")) >= "2026-01-01"]),
    }
    block = _block_oos(good)
    pass_ = bool(ann_net is not None and ann_net >= 0.02
                 and (res.get("t_net") or 0) >= 3.0
                 and (res.get("dsr") or 0) >= 0.95)
    if pass_:
        verdict = "pass"
    elif ann_net is None or ann_net < 0.02:
        verdict = "not_economic"
    elif (res.get("t_net") or 0) < 3.0:
        verdict = "below_t_threshold"
    else:
        verdict = "below_dsr_threshold"

    out = {
        "ok": bool(res.get("ok")),
        "experiment": "E5_simple_portfolio",
        "contract_hash": CONTRACT_HASH,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "interpreter": sys.executable,
        "data": {"start": a.start, "end": a.end, "freq": "M", "h": 10,
                 "n_dates": len(prep.dates)},
        "portfolio": {
            "name": "lowvol+reversal top10 equal weight",
            "components": components, "weights": [-1, -1],
            "neutralize": "sector,size", "n_trials_main": 1,
        },
        "summary": res,
        "dsr_t2_sensitivity": res_t2.get("dsr"),
        "annualized_net": ann_net,
        "max_dd_cum_excess": _max_dd(net),
        "subperiod": sub,
        "block_oos": block,
        "verdict": {"pass": pass_, "label": verdict,
                    "reason": ("年化净超额≥2% & 净 t≥3 & DSR≥0.95" if pass_
                               else "未过绝对门槛；Stage 3 不启动")},
    }
    path = pathlib.Path(a.json)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({
        "ok": out["ok"], "json": str(path), "pass": pass_, "verdict": verdict,
        "n_dates": len(prep.dates), "n_good": len(good),
        "mean_excess_net": res.get("mean_excess_net"),
        "annualized_net": ann_net, "t_net": res.get("t_net"),
        "dsr": res.get("dsr"), "dsr_t2": res_t2.get("dsr"),
        "hit_rate": res.get("hit_rate"), "turnover": res.get("mean_turnover"),
        "max_dd_cum_excess": out["max_dd_cum_excess"],
        "block_frac_positive": block.get("frac_positive"),
    }, ensure_ascii=False))
    return 0 if out["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
