# -*- coding: utf-8 -*-
"""Paired bootstrap 95% CI for thesis arms (no causal claim)."""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPLITS = ("dev50v3", "test50v3", "holdoutv3")
ARMS = ("single_agent", "unconstrained", "no_constraint",
        "no_feedback", "flat")
B = 2000
SEED = 42


def _records(prefix: str, arm: str) -> dict[str, dict]:
    path = ROOT / "logs" / "thesis" / f"{prefix}-{arm}.json"
    if not path.is_file():
        raise FileNotFoundError(f"missing arm output: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for r in data.get("records") or []:
        tid = str(r.get("task_id"))
        if tid in out:
            raise ValueError(f"{path.name}: duplicate task_id {tid}")
        out[tid] = r
    return out


def _ci(values: list[float]) -> tuple[float, float]:
    rng = random.Random(SEED)
    n = len(values)
    means = []
    for _ in range(B):
        means.append(sum(values[rng.randrange(n)] for _ in range(n)) / n)
    means.sort()
    return means[int(0.025 * B)], means[int(0.975 * B) - 1]


def compare(prefix: str, arm: str) -> dict | None:
    a = _records(prefix, "multi_agent")
    b = _records(prefix, arm)
    if set(a) != set(b):
        raise ValueError(
            f"{prefix}: task sets differ for {arm}; "
            f"missing={sorted(set(a) - set(b))[:3]} "
            f"extra={sorted(set(b) - set(a))[:3]}")
    ids = sorted(a)
    comp = [int(bool(a[i].get("valid"))) - int(bool(b[i].get("valid")))
            for i in ids]
    viol = [len(a[i].get("violations") or []) -
            len(b[i].get("violations") or []) for i in ids]
    c_lo, c_hi = _ci([float(x) for x in comp])
    v_lo, v_hi = _ci([float(x) for x in viol])
    return {"prefix": prefix, "arm": arm, "n_pairs": len(ids),
            "completion_diff": sum(comp) / len(comp),
            "completion_ci": [c_lo, c_hi],
            "violation_diff": sum(viol) / len(viol),
            "violation_ci": [v_lo, v_hi]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "thesis" / "stats"))
    ap.add_argument("--prefix", default=None,
                    help="single split prefix, e.g. dev50v3")
    args = ap.parse_args(argv)
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rows = []
    for prefix in ((args.prefix,) if args.prefix else SPLITS):
        for arm in ARMS:
            got = compare(prefix, arm)
            if got:
                rows.append(got)
    (out / "bootstrap.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    lines = ["# 配对 bootstrap 95% CI（multi_agent − baseline）", "",
             "| split | baseline | n | 完成率差 [95% CI] | 违反数差 [95% CI] |",
             "|---|---|---:|---|---|"]
    for r in rows:
        lines.append(
            f"| {r['prefix']} | {r['arm']} | {r['n_pairs']} | "
            f"{r['completion_diff']:+.2f} "
            f"[{r['completion_ci'][0]:+.2f}, {r['completion_ci'][1]:+.2f}] | "
            f"{r['violation_diff']:+.2f} "
            f"[{r['violation_ci'][0]:+.2f}, {r['violation_ci'][1]:+.2f}] |")
    (out / "bootstrap.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
