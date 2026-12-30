# -*- coding: utf-8 -*-
"""Close the gap between factor_hypotheses verdicts and factor_registry.

Default is a dry run. ``--apply``:
- calls ``factor_registry.record_verdict(factor, "FAIL", ...)`` for each pending
  hypothesis whose stored verdict is FAIL (FAIL -> dead is the safe direction);
- marks the hypothesis row rejected (via ``factor_researcher.set_status``).

Never promotes, never touches execution accounts.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def _verdict(metrics: dict) -> str | None:
    v = (metrics or {}).get("verdict")
    if isinstance(v, dict):
        v = v.get("verdict")
    return str(v) if v else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)
    from src.agent import factor_registry as fr
    from src.agent import factor_researcher as fres

    c = sqlite3.connect(args.db)
    c.row_factory = sqlite3.Row
    rows = c.execute(
        "SELECT id, factor, metrics FROM factor_hypotheses"
        " WHERE status='pending' ORDER BY id").fetchall()
    c.close()
    states = fr.states()
    pending, skipped, orphan_fail = [], [], []
    seen = set()
    for r in rows:
        try:
            metrics = json.loads(r["metrics"]) if r["metrics"] else {}
        except ValueError:
            metrics = {}
        v = _verdict(metrics)
        factor = str(r["factor"])
        if v != "FAIL":
            skipped.append({"id": r["id"], "factor": factor,
                            "reason": f"verdict={v}"})
            continue
        if factor not in states:
            skipped.append({"id": r["id"], "factor": factor,
                            "reason": "not_in_registry"})
            orphan_fail.append({"id": int(r["id"]), "factor": factor})
            continue
        state = states[factor]["state"]
        action = ("record_fail" if state == "untested"
                  else "keep_existing_state")
        pending.append({"id": int(r["id"]), "factor": factor,
                        "registry_state": state, "action": action})
        if action == "record_fail":
            seen.add(factor)
    out = {"pending_fail": pending, "orphan_fail": orphan_fail,
           "skipped": skipped, "factors": sorted(seen), "applied": [],
           "dry_run": not args.apply}
    if args.apply:
        for factor in sorted(seen):
            res = fr.record_verdict(
                factor, "FAIL", "auto:sync_factor_registry",
                "pending hypothesis carries verdict=FAIL; syncing registry",
                note="synced from factor_hypotheses")
            out["applied"].append(res)
        for p in pending + orphan_fail:
            fres.set_status(p["id"], "rejected",
                            reason="verdict=FAIL synced to factor_registry")
    print(json.dumps(out, ensure_ascii=False, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
