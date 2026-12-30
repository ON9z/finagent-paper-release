# -*- coding: utf-8 -*-
"""Aggregate thesis run JSONs into results.md/csv.

Strict by design:
- the pre-registration hash must match;
- all seven arms must be present;
- every arm must cover the same task_id set, with no duplicates;
- the summary is recomputed from ``records`` (a stale/stored summary is
  ignored), so the table cannot drift from the raw runs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts.run_thesis_experiments import summarize  # noqa: E402

PREREG = _ROOT / "docs" / "thesis" / "prereg.md"
HASH = _ROOT / "docs" / "thesis" / "prereg.sha256"
FREEZE = _ROOT / "docs" / "thesis" / "freeze-v3.md"
ARMS = ("quant_only", "multi_agent", "single_agent", "unconstrained",
        "no_constraint", "no_feedback", "flat")
FIELDS = ("tasks", "completion_rate", "accepted_rate",
          "accepted_invalid_rate", "invalid_task_rate",
          "violation_events_per_task", "iterations_mean", "calls_per_task",
          "tokens", "errors")


def _hash_ok() -> bool:
    expected = HASH.read_text(encoding="utf-8").strip()
    actual = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    return bool(expected) and expected == actual


def _freeze_mismatches() -> list[str]:
    """Return files whose frozen sha256 no longer matches."""
    bad = []
    for line in FREEZE.read_text(encoding="utf-8").splitlines():
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        if (len(parts) != 2 or not parts[1] or parts[1] == "sha256"
                or parts[0].startswith("---")):
            continue
        rel, want = parts
        path = _ROOT / rel
        if not path.is_file():
            bad.append(f"{rel}: missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != want:
            bad.append(f"{rel}: hash mismatch")
    return bad


def _load(prefix: str, arm: str) -> dict:
    path = _ROOT / "logs" / "thesis" / f"{prefix}-{arm}.json"
    if not path.is_file():
        raise FileNotFoundError(f"missing arm output: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    recs = data.get("records") or []
    ids = [str(r.get("task_id")) for r in recs]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path.name}: duplicate task_id in records")
    for r in recs:
        if r.get("arm") != arm:
            raise ValueError(f"{path.name}: record arm={r.get('arm')!r}")
    return data


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="dev50v3")
    ap.add_argument("--out-dir", default=str(_ROOT / "docs" / "thesis"))
    args = ap.parse_args(argv)
    if not _hash_ok():
        print("ERROR: prereg hash mismatch; refusing to analyze", file=sys.stderr)
        return 3
    bad = _freeze_mismatches()
    if bad:
        print("ERROR: freeze-v3 mismatch; refusing to analyze: "
              + "; ".join(bad), file=sys.stderr)
        return 5
    runs = {arm: _load(args.prefix, arm) for arm in ARMS}
    sets = {arm: {str(r.get("task_id")) for r in runs[arm].get("records") or []}
            for arm in ARMS}
    base = sets["multi_agent"]
    for arm, got in sets.items():
        if got != base:
            print(f"ERROR: task set mismatch for {arm}: "
                  f"missing={sorted(base - got)[:3]} "
                  f"extra={sorted(got - base)[:3]}", file=sys.stderr)
            return 4
    rows = []
    for arm in ARMS:
        recs = runs[arm]["records"]
        s = summarize(recs, arm)
        rows.append([arm] + [s.get(k) for k in FIELDS])
    header = ["arm"] + list(FIELDS)
    lines = ["# 论文实验结果（v3）", "",
             "| " + " | ".join(header) + " |",
             "|" + "|".join(["---"] * len(header)) + "|"]
    for row in rows:
        vals = []
        for i, value in enumerate(row):
            if i == 0:
                vals.append(str(value))
            elif isinstance(value, float):
                vals.append(f"{value:.4f}")
            else:
                vals.append(str(value if value is not None else ""))
        lines.append("| " + " | ".join(vals) + " |")
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    with open(out / "results.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    print(json.dumps({"ok": True, "rows": len(rows), "tasks": len(base)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
