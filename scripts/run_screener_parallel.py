# -*- coding: utf-8 -*-
"""Run the validated three-factor screen on a parallel rail.

Never writes logs/selection/latest.json; the default screener/basket is untouched.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.selection import screener  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--spec", default=str(
        _ROOT / "logs" / "research" / "inputs" / "validated3f_screen.json"))
    ap.add_argument("--db", default=None)
    ap.add_argument("--out-root", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    spec["as_of"] = args.date
    out = (Path(args.out_root) if args.out_root
           else _ROOT / "logs" / "selection_validated3f")
    panel_dir = out / "panel"
    result = screener.run_screen(
        spec, market_db=args.db, out_dir=str(out), panel_dir=str(panel_dir),
        dry_run=args.dry_run, registry_gate=False)
    states = screener.registry_states(
        args.db or r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
        [t["factor"] for t in spec["score"]["terms"]])
    summary = {
        "as_of": result.get("as_of"), "ok": result.get("ok"),
        "reason": result.get("reason"), "spec_hash": result.get("spec_hash"),
        "rows": len(result.get("rows") or []),
        "coverage": (result.get("meta") or {}).get("coverage"),
        "term_coverage": (result.get("meta") or {}).get("term_coverage"),
        "analyst_report_max_date": (result.get("meta") or {}).get(
            "analyst_report_max_date"),
        "registry_states": states,
        "top10": [r.get("symbol") for r in (result.get("rows") or [])[:10]],
        "note": "parallel rail; logs/selection and basket default untouched",
    }
    if not args.dry_run:
        panel = _ROOT / "logs" / "research" / "panel"
        panel.mkdir(parents=True, exist_ok=True)
        (panel / "validated3f_selection.json").write_text(
            json.dumps(summary, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
