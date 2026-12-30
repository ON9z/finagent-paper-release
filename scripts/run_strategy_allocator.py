# -*- coding: utf-8 -*-
"""Shadow strategy allocation across ``strategy_paper_*`` accounts.

    python -X utf8 -m scripts.run_strategy_allocator --date 2026-12-07

Never submits orders or moves cash. No eligible strategy is a valid, explicit state.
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

from src.portfolio.allocator import build_allocation  # noqa: E402

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--out-root", default=None)
    ap.add_argument("--min-days", type=int, default=20)
    ap.add_argument("--max-single", type=float, default=0.40)
    ap.add_argument("--research-root", default=None)
    ap.add_argument("--ledger-db", default=None)
    ap.add_argument("--allow-weak-pass", action="store_true")
    ap.add_argument("--weak-cap", type=float, default=0.20)
    ap.add_argument("--no-verdict-gate", action="store_true")
    args = ap.parse_args(argv)
    root = (Path(args.out_root) if args.out_root
            else _ROOT / "logs" / "research" / "allocator")
    report = build_allocation(
        args.db, as_of=args.date, min_days=args.min_days,
        max_single=args.max_single, out_dir=root,
        research_root=args.research_root, ledger_db=args.ledger_db,
        require_verdict=not args.no_verdict_gate,
        allow_weak_pass=args.allow_weak_pass, weak_cap=args.weak_cap)
    print(json.dumps({k: report.get(k) for k in
                      ("as_of", "status", "weights", "rejected",
                       "weak_pass", "promotion")},
                     ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
