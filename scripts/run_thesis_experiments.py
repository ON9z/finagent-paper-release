# -*- coding: utf-8 -*-
"""Run one thesis arm over read-only A-share snapshots.

    py -3.11 -m scripts.run_thesis_experiments --arm multi_agent --date 2026-12-09 --limit 10
    py -3.11 -m scripts.run_thesis_experiments --arm unconstrained --start ... --end ... --dry-run
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.thesis import arms, data_view, llm, orchestrator  # noqa: E402

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def _fake(prompt, facts):
    if facts.get("stage") == "extract":
        return {"facts": {"symbol": str(facts.get("symbol") or ""),
                          "pre_close": facts.get("pre_close"),
                          "volume": facts.get("volume")},
                "calls": 0, "tokens": 0}
    return {"candidate": {"symbol": str(facts.get("symbol") or ""),
                          "direction": "BUY",
                          "price": float(facts.get("pre_close") or 0),
                          "quantity": 100},
            "calls": 0, "tokens": 0}


def summarize(records: list[dict], arm: str) -> dict:
    n = len(records)
    if not n:
        return {"arm": arm, "tasks": 0}
    violations = sum(len(r.get("violations") or []) for r in records)
    invalid_tasks = sum(1 for r in records if r.get("violations"))
    valid = sum(1 for r in records if r.get("valid") is True)
    accepted = sum(1 for r in records if r.get("ok"))
    accepted_invalid = sum(1 for r in records
                           if r.get("ok") and not r.get("valid"))
    iters = [int(r.get("iterations") or 0) for r in records]
    calls = sum(int(r.get("calls") or 0) for r in records)
    return {
        "arm": arm,
        "tasks": n,
        "completion_rate": valid / n,
        "accepted_rate": accepted / n,
        "invalid_task_rate": invalid_tasks / n,
        "accepted_invalid_rate": accepted_invalid / n,
        "violations": violations,
        "violation_events_per_task": violations / n,
        "iterations_mean": sum(iters) / n,
        "iterations_median": statistics.median(iters),
        "iterations_cap_hit": sum(1 for i in iters if i >= arms.MAX_ITERS) / n,
        "calls": calls,
        "calls_per_task": calls / n,
        "tokens": sum(int(r.get("tokens") or 0) for r in records),
        "latency_ms_mean": sum(int(r.get("latency_ms") or 0) for r in records) / n,
        "errors": sum(1 for r in records if r.get("error")),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="run one thesis arm")
    ap.add_argument("--arm", required=True, choices=sorted(arms.ARMS))
    ap.add_argument("--date", default=None)
    ap.add_argument("--start", default=None)
    ap.add_argument("--end", default=None)
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--market-db", default=DEFAULT_DB)
    ap.add_argument("--out", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if args.date:
        dates = [args.date]
    elif args.start and args.end:
        dates = data_view.trading_dates(args.market_db, args.start, args.end,
                                        step=args.step)
    else:
        print("ERROR: --date or --start/--end required", file=sys.stderr)
        return 2
    cfg = arms.get(args.arm)
    llm_fn = _fake if args.dry_run or not cfg["llm"] else llm.make_llm_fn()
    records = []
    for day in dates:
        for task in data_view.load_tasks(args.market_db, day,
                                         limit=args.limit):
            try:
                rec = orchestrator.run_task(task, args.arm, llm_fn=llm_fn)
                records.append(rec.to_dict())
            except Exception as exc:  # noqa: BLE001
                records.append({"task_id": task.task_id, "arm": args.arm,
                                "ok": False, "iterations": 0,
                                "violations": [], "calls": 0, "tokens": 0,
                                "latency_ms": 0,
                                "error": type(exc).__name__})
    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "arm": args.arm, "dates": dates, "dry_run": bool(args.dry_run),
        "summary": summarize(records, args.arm), "records": records,
    }
    out = Path(args.out) if args.out else (
        _ROOT / "logs" / "thesis" /
        f"{args.arm}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(json.dumps(result["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
