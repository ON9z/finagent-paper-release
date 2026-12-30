"""Read-only ledger truth report + proposed state machine.

It never edits the ledger. It classifies every row into
``closed / open / third_state / unknown / not_todo`` using the repository's own
parser (``scripts/backlog_status.py``) and proposes the next state:

  closed -> closed | open -> open | third_state -> investigating
  unknown -> investigating | not_todo -> not_todo

Usage:
  python -X utf8 scripts/ledger_truth.py
  python -X utf8 scripts/ledger_truth.py --csv logs/tmp/ledger_truth.csv
  python -X utf8 scripts/ledger_truth.py --ledger <path> --full
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.backlog_status as backlog_status
from scripts.backlog_status import _is_third_state, _state_of, parse


def classify_item(item: dict) -> str:
    if _is_third_state(item):
        return "third_state"
    state = _state_of(str(item.get("status", "")))
    if state == "done":
        return "closed"
    if state == "open":
        return "open"
    if state == "not_todo":
        return "not_todo"
    return "unknown"


def proposed_state(item: dict) -> str:
    return {
        "closed": "closed",
        "open": "open",
        "third_state": "investigating",
        "unknown": "investigating",
        "not_todo": "not_todo",
    }[classify_item(item)]


def build_report(data: dict) -> dict:
    counts = {
        "closed": 0, "open": 0, "third_state": 0,
        "unknown": 0, "not_todo": 0, "total": 0,
    }
    items: list[dict] = []
    section_counts: dict[str, dict[str, int]] = {}
    for sec in data.get("sections", []):
        title = str(sec.get("title", ""))
        sc = section_counts.setdefault(title, {})
        for it in sec.get("items", []):
            cls = classify_item(it)
            counts[cls] += 1
            counts["total"] += 1
            sc[cls] = sc.get(cls, 0) + 1
            items.append({
                "uid": it.get("uid"),
                "section": title,
                "id": it.get("id"),
                "desc": str(it.get("desc", ""))[:200],
                "state": cls,
                "proposed": proposed_state(it),
                "status_from": it.get("status_from"),
                "status_head": str(it.get("status", ""))[:40],
            })
    covered = (counts["closed"] + counts["open"] + counts["third_state"]
               + counts["unknown"] + counts["not_todo"])
    return {
        "counts": counts,
        "coverage_ok": covered == counts["total"],
        "sections": section_counts,
        "items": items,
    }


def write_csv(report: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["uid", "section", "id", "state", "proposed", "status_from", "desc"])
        for it in report["items"]:
            w.writerow([it["uid"], it["section"], it["id"], it["state"],
                        it["proposed"], it["status_from"], it["desc"]])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", default=None)
    ap.add_argument("--csv", default=None)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--non-closed-only", action="store_true",
                    help="only open/third_state/unknown (the actionable rows)")
    args = ap.parse_args(argv)
    if args.ledger:
        backlog_status.BACKLOG = Path(args.ledger)
    data = parse()
    if "error" in data:
        print(data["error"])
        return 1
    report = build_report(data)
    items = report["items"]
    if args.non_closed_only:
        items = [it for it in items
                 if it["state"] in ("open", "third_state", "unknown")]
    out = {
        "counts": report["counts"],
        "coverage_ok": report["coverage_ok"],
        "sections": report["sections"],
    }
    if args.full or args.non_closed_only:
        out["items"] = items
        out["actionable"] = len(items)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if args.csv:
        write_csv({"items": items}, Path(args.csv))
        print(f"csv={args.csv} rows={len(items)}", file=sys.stderr)
    return 0 if report["coverage_ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
