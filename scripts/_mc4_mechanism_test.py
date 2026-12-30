# -*- coding: utf-8 -*-
"""E3：H1–H6 六条机制紧凑检验（⛔ 不跑 61 因子全量）。

用法：
  # 逐条跑（每条一个进程，省内存）
  python -X utf8 scripts/_mc4_mechanism_test.py --only H1 --json logs/tmp/_mc4/_mech_H1.json
  ...
  # 合并 BH/PBO/总体判决
  python -X utf8 scripts/_mc4_mechanism_test.py --combine --json logs/tmp/_mc4/_mechanism_test_20261213.json

口径：
- 主判决 = neu（行业+规模中性化）；raw 作诊断。
- n_trials=6（预注册搜索空间）。
- BH q=0.1；DSR≥0.95；净 t≥3；block bootstrap + Newey-West 作稳健性；PBO 用 CSCV。
- 覆盖率<50% 或 n_dates=0 ⇒ 该条 undecidable，不进 BH 家族（但列出）。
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

from _mc4_fwd_eval import eval_score, prepare  # noqa: E402
from src.agent.factor_library import (  # noqa: E402
    FACTORS, FACTOR_DIRECTION, compute_composite, compute_factor,
)

CONTRACT_HASH = "2bea312d74e72e0503ab51608d1266fc151dd402a7af1b3a7a8b2affbad61f2b"

HYPOTHESES = {
    "H1": {
        "name": "短周期反转", "kind": "factor", "factor": "ret",
        "params": {"days": 5}, "direction": -1.0, "horizon": 10,
    },
    "H2": {
        "name": "低波溢价", "kind": "factor", "factor": "idio_vol",
        "params": {}, "direction": -1.0, "horizon": 10,
    },
    "H3": {
        "name": "异常换手负向", "kind": "factor", "factor": "turnover_zscore",
        "params": {"days": 20}, "direction": -1.0, "horizon": 10,
    },
    "H4": {
        "name": "质量/成长中长端", "kind": "composite",
        "components": [{"factor": "roe", "params": {}},
                       {"factor": "revenue_growth", "params": {}}],
        "weights": [1, 1], "direction": 1.0, "horizon": 20,
    },
    "H5": {
        "name": "资金流事件条件子集", "kind": "composite",
        "components": [{"factor": "dt_inst_net", "params": {}},
                       {"factor": "main_net_flow", "params": {}},
                       {"factor": "block_premium", "params": {}},
                       {"factor": "insider_net", "params": {}}],
        "weights": [1, 1, 1, 1], "direction": 1.0, "horizon": 10,
    },
    "H6": {
        "name": "分析师修正慢扩散", "kind": "composite",
        "components": [{"factor": "rating_upgrade", "params": {}},
                       {"factor": "analyst_upside", "params": {}}],
        "weights": [1, 1], "direction": 1.0, "horizon": 20,
    },
}


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _inputs(hid: str) -> list[str]:
    h = HYPOTHESES[hid]
    names = ([h["factor"]] if h["kind"] == "factor"
             else [c["factor"] for c in h["components"]])
    cols = set()
    for n in names:
        cols.update(FACTORS[n].get("inputs", []))
    cols.discard("industry")
    return sorted(cols)


def _score(work, hid: str) -> np.ndarray:
    h = HYPOTHESES[hid]
    if h["kind"] == "factor":
        s = compute_factor(work, h["factor"], h["params"])
    else:
        s = compute_composite(work, h["components"], h["weights"])
    return np.asarray(s, dtype="float64")


def run_one(hid: str, start: date, end: date, freq: str) -> dict:
    h = HYPOTHESES[hid]
    cols = _inputs(hid)
    prep = prepare(start, end, extra_cols=cols, freq=freq, h=h["horizon"],
                   st_mode="none", exclude_signal_limit_up=False)
    score = _score(prep.work, hid)
    out = {"id": hid, "name": h["name"], "direction": h["direction"],
           "direction_note": "-1 = 做多因子低值；+1 = 做多因子高值",
           "horizon": h["horizon"], "inputs": cols, "variants": {}}
    for variant, neu in (("raw", ""), ("neu", "sector,size")):
        res = eval_score(prep, score, direction=h["direction"],
                         top_pct=0.10, top_n_min=20, h=h["horizon"],
                         neutralize=neu, n_trials=6, cost=True,
                         min_coverage=0.50)
        rows = res.pop("rows", [])
        good = [r for r in rows if r.get("ok")]
        cov = [r.get("coverage") for r in good if r.get("coverage") is not None]
        out["variants"][variant] = {
            **res,
            "coverage_mean": (round(float(np.mean(cov)), 4) if cov else None),
            "n_rows_ok": len(good),
        }
        if variant == "neu":
            out["rows_neu"] = [
                {"date": r.get("date"), "excess": r.get("excess"),
                 "excess_net": r.get("excess_net"), "coverage": r.get("coverage")}
                for r in good
            ]
    return out


def _pvalue(t, n):
    if t is None or n is None or n < 2:
        return None
    try:
        from scipy import stats  # type: ignore
        return float(2.0 * stats.t.sf(abs(float(t)), df=n - 1)), "t"
    except Exception:  # noqa: BLE001
        return float(math.erfc(abs(float(t)) / math.sqrt(2.0))), "normal"


def _bh(pvals: dict, q: float = 0.1) -> dict:
    items = [(k, v) for k, v in pvals.items() if v is not None]
    items.sort(key=lambda kv: kv[1])
    m = len(items)
    thresh, sig = 0.0, []
    for i, (k, p) in enumerate(items, start=1):
        if m > 0 and p <= (i / m) * q:
            thresh = p
    sig = [k for k, p in items if thresh > 0 and p <= thresh]
    return {"m": m, "q": q, "sorted": items, "threshold": thresh,
            "significant": sig}


def _block_bootstrap(xs, L: int, n_boot: int = 1000, seed: int = 7) -> dict:
    xs = np.asarray([x for x in xs if x is not None and np.isfinite(x)], dtype=float)
    T = len(xs)
    if T < 4:
        return {"ok": False, "reason": "too_short", "T": T}
    L = max(2, min(int(L), T // 2))
    rng = np.random.default_rng(seed)
    n_blocks = int(math.ceil(T / L))
    means = []
    for _ in range(n_boot):
        idx = []
        for _ in range(n_blocks):
            s = int(rng.integers(0, T))
            idx.extend([(s + j) % T for j in range(L)])
        means.append(float(np.mean(xs[idx[:T]])))
    means = np.asarray(means)
    return {"ok": True, "T": T, "L": L, "n_boot": n_boot,
            "mean": float(np.mean(xs)),
            "ci95": [float(np.quantile(means, 0.025)),
                     float(np.quantile(means, 0.975))]}


def _newey_west(xs, lag: int) -> dict:
    xs = np.asarray([x for x in xs if x is not None and np.isfinite(x)], dtype=float)
    T = len(xs)
    if T < 4:
        return {"ok": False, "reason": "too_short", "T": T}
    mu = float(np.mean(xs))
    e = xs - mu
    var0 = float(np.dot(e, e) / T)
    s = var0
    lag = max(0, min(int(lag), T - 2))
    for l in range(1, lag + 1):
        w = 1.0 - l / (lag + 1.0)
        cov = float(np.dot(e[l:], e[:-l]) / T)
        s += 2.0 * w * cov
    s = max(s, 1e-18)
    se = math.sqrt(s / T)
    return {"ok": True, "T": T, "lag": lag, "mean": mu, "se_nw": se,
            "t_nw": mu / se if se > 0 else None}


def _pbo(rows_by_h: dict, net_key: str = "excess_net") -> dict:
    """简化 CSCV：按日期交集对齐；S=8（T>=32）或 4；IS 选最优，看 OOS 排名。"""
    series = {}
    for hid, rows in rows_by_h.items():
        series[hid] = {r["date"]: r[net_key] for r in rows
                       if r.get(net_key) is not None}
    if len(series) < 2:
        return {"ok": False, "reason": "lt2_strategies"}
    common = sorted(set.intersection(*[set(v) for v in series.values()]))
    T = len(common)
    if T < 16:
        return {"ok": False, "reason": "lt16_common_dates", "T": T}
    X = np.array([[series[h][d] for h in series] for d in common], dtype=float)
    S = 8 if T >= 32 else 4
    blocks = np.array_split(np.arange(T), S)
    from itertools import combinations
    counts, total = 0, 0
    for is_idx in combinations(range(S), S // 2):
        oos_idx = [i for i in range(S) if i not in is_idx]
        is_rows = np.concatenate([blocks[i] for i in is_idx])
        oos_rows = np.concatenate([blocks[i] for i in oos_idx])
        is_mean = X[is_rows].mean(axis=0)
        oos_mean = X[oos_rows].mean(axis=0)
        best = int(np.argmax(is_mean))
        # OOS rank: 1 = worst; > median = overfit
        rank = int(np.argsort(np.argsort(oos_mean))[best]) + 1
        total += 1
        if rank <= len(series) / 2.0:
            counts += 1
    return {"ok": True, "T": T, "S": S, "n_strategies": len(series),
            "combinations": total, "pbo": counts / total if total else None}


def combine(prefix: str, out_path: str) -> dict:
    items = {}
    for hid in HYPOTHESES:
        p = pathlib.Path(prefix.replace("{id}", hid))
        if p.exists():
            items[hid] = json.loads(p.read_text(encoding="utf-8"))
    details = {}
    rows_by_h = {}
    for hid, rec in items.items():
        neu = rec.get("variants", {}).get("neu", {})
        t = neu.get("t_net")
        n = neu.get("n_dates")
        pv = _pvalue(t, n)
        p, method = pv if pv is not None else (None, "unmeasurable")
        rows = rec.get("rows_neu", [])
        rows_by_h[hid] = rows
        details[hid] = {
            "name": rec.get("name"), "direction": rec.get("direction"),
            "horizon": rec.get("horizon"),
            "n_dates": n, "coverage_mean": neu.get("coverage_mean"),
            "mean_ic": neu.get("mean_ic"), "mean_excess_net": neu.get("mean_excess_net"),
            "t_net": t, "dsr": neu.get("dsr"), "p_value": p,
            "p_method": method,
            "measurable": bool(n and n > 0 and neu.get("coverage_mean") is not None
                               and neu.get("coverage_mean") >= 0.50),
            "block_bootstrap": (_block_bootstrap(
                [r.get("excess") for r in rows],
                L=max(20, int(rec.get("horizon") or 10) + 1)) if rows else None),
            "newey_west": (_newey_west(
                [r.get("excess") for r in rows],
                lag=int(rec.get("horizon") or 10)) if rows else None),
        }
    # 不可测（覆盖率<50%/n_dates=0）不进 BH 家族；但仍列在 details 里。
    bh_pvals = {h: d["p_value"] for h, d in details.items() if d["measurable"]}
    rows_by_h = {h: r for h, r in rows_by_h.items()
                 if details[h]["measurable"]}
    bh = _bh(bh_pvals, q=0.1)
    passed = [h for h in details
              if h in bh["significant"]
              and (details[h]["dsr"] or 0) >= 0.95
              and (details[h]["t_net"] or 0) >= 3.0]
    pbo = _pbo(rows_by_h)
    verdict = ("pass" if passed else
               ("no_mechanism_passed" if any(d["measurable"] for d in details.values())
                else "undecidable"))
    out = {
        "ok": True,
        "experiment": "E3_mechanism_test",
        "contract_hash": CONTRACT_HASH,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "interpreter": sys.executable,
        "hypotheses": details,
        "bh": {"m": bh["m"], "q": bh["q"], "threshold": bh["threshold"],
               "sorted": bh["sorted"], "significant": bh["significant"]},
        "pbo": pbo,
        "passed": passed,
        "verdict": verdict,
        "note": "61 因子全量不跑；只 H1-H6；n_trials=6",
    }
    path = pathlib.Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": True, "json": str(path), "verdict": verdict,
                      "passed": passed, "bh_significant": bh["significant"],
                      "pbo": pbo.get("pbo")}, ensure_ascii=False))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--prefix", default="logs/tmp/_mc4/_mech_{id}.json")
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2026-11-30")
    ap.add_argument("--freq", choices=["M", "W"], default="M")
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    if a.combine:
        return 0 if combine(a.prefix, a.json or
                             "logs/tmp/_mc4/_mechanism_test_20261213.json").get("ok") else 2

    hid = (a.only or "").strip().upper()
    if hid not in HYPOTHESES:
        print(f"⛔ --only 需要 H1..H6，得 {a.only!r}")
        return 3
    rec = run_one(hid, _d(a.start), _d(a.end), a.freq)
    out = a.json or f"logs/tmp/_mc4/_mech_{hid}.json"
    path = pathlib.Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    neu = rec["variants"]["neu"]
    print(json.dumps({
        "id": hid, "name": rec["name"], "json": str(path),
        "n_dates": neu.get("n_dates"), "coverage": neu.get("coverage_mean"),
        "mean_ic": neu.get("mean_ic"), "mean_excess_net": neu.get("mean_excess_net"),
        "t_net": neu.get("t_net"), "dsr": neu.get("dsr"),
        "ok": neu.get("ok"),
    }, ensure_ascii=False))
    return 0 if rec else 2


if __name__ == "__main__":
    raise SystemExit(main())
