# -*- coding: utf-8 -*-
"""Run validated strategy versions into their paper accounts, once per day.

    python -X utf8 -m scripts.run_strategy_paper_daily --paper

Only ``strategy_library`` versions whose exact ledger verdict is PASS/WEAK_PASS
are attempted. A zero-fill previous run may retry once. No fill is invented when
the live minute bar is missing.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import strategy_library as lib  # noqa: E402
from src.research import strategy_paper as sp  # noqa: E402

DEFAULT_MARKET = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_CONTROL = r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"
DEFAULT_MINUTE = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"


def _names(root: Path) -> list[str]:
    path = root / "library" / "strategies.jsonl"
    names = set()
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                names.add(str(json.loads(line)["name"]))
    except (OSError, ValueError, KeyError):
        return []
    return sorted(names)


def run(*, root: str | Path | None = None, as_of: str | None = None,
        paper: bool = False, market_db: str = DEFAULT_MARKET,
        control_db: str = DEFAULT_CONTROL, minute_db: str = DEFAULT_MINUTE,
        free_floor_mb: float = 900.0) -> dict:
    import psutil
    free = psutil.virtual_memory().available / 1e6
    today = as_of or date.today().isoformat()
    base = Path(root) if root else _ROOT / "logs" / "research"
    report = {"as_of": today, "paper": paper, "available_mb": round(free, 1),
              "floor_mb": free_floor_mb, "attempted": 0, "ran": [],
              "duplicate": [], "skipped": [], "errors": []}
    if free < free_floor_mb:
        report["skipped"].append({"reason": "memory_floor",
                                  "available_mb": round(free, 1)})
        return report
    for name in _names(base):
        try:
            entry = lib.latest(name, root=base)
            st = lib.status(name, int(entry["version"]), root=base)
        except Exception as exc:  # noqa: BLE001
            report["errors"].append({"name": name,
                                     "reason": f"{type(exc).__name__}: {exc}"})
            continue
        if st.get("state") != "validated":
            report["skipped"].append({"name": name,
                                       "version": entry.get("version"),
                                       "reason": f"state={st.get('state')}"})
            continue
        report["attempted"] += 1
        try:
            out = sp.run(name, int(entry["version"]), as_of=today,
                         execution_date=today,
                         paper=paper, market_db=market_db,
                         control_db=control_db, minute_db=minute_db,
                         root=base, retry_unfilled=True,
                         accepted_fill_deviation=False,
                         now=datetime.now())
        except Exception as exc:  # noqa: BLE001
            report["errors"].append({"name": name,
                                     "version": entry.get("version"),
                                     "reason": f"{type(exc).__name__}: {exc}"})
            continue
        rec = {"name": name, "version": int(entry["version"]),
               "account": out.get("account"), "ok": out.get("ok"),
               "reason": out.get("reason"), "run_id": out.get("run_id")}
        if out.get("duplicate"):
            report["duplicate"].append(rec)
        elif out.get("ok"):
            report["ran"].append(rec)
        else:
            report["skipped"].append(rec)
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--paper", action="store_true")
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--root", default=None)
    ap.add_argument("--market-db", default=DEFAULT_MARKET)
    ap.add_argument("--control-db", default=DEFAULT_CONTROL)
    ap.add_argument("--minute-db", default=DEFAULT_MINUTE)
    ap.add_argument("--free-floor-mb", type=float, default=900.0)
    args = ap.parse_args(argv)
    report = run(root=args.root, as_of=args.as_of, paper=args.paper,
                 market_db=args.market_db, control_db=args.control_db,
                 minute_db=args.minute_db,
                 free_floor_mb=args.free_floor_mb)
    out = Path(args.root) if args.root else _ROOT / "logs" / "research"
    d = out / "paper_daily"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{report['as_of']}.json").write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
