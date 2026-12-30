"""Output-based liveness: every expected event must have produced a status row.

A process that is alive but produced nothing is red. The source is the
scheduler state file (``_last_run`` + ``_status``), not the PID/port.

Usage:
  python -X utf8 scripts/agent_liveness.py --date 2026-11-27
  python -X utf8 scripts/agent_liveness.py --date 2026-11-27 --state-file <path>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EXPECTED_EVENTS = (
    "pre_market", "auction_collect", "mid_day", "post_market", "evening",
)
DEFAULT_STATE = r"<EXCLUDED_DATA_ROOT>\database\scheduler_state.json"


def check_liveness(
    state: dict, trade_date: str, expected=EXPECTED_EVENTS,
) -> dict:
    last_run = state.get("_last_run", {}) or {}
    status = state.get("_status", {}) or {}
    events = []
    for name in expected:
        ran = str(last_run.get(name, "")) == trade_date
        st = status.get(name, {})
        if not isinstance(st, dict):
            st = {}
        st_date = str(st.get("date", ""))
        st_status = str(st.get("status", ""))
        ok = ran and st_date == trade_date and st_status not in ("failed", "empty")
        events.append({
            "event": name,
            "ran": ran,
            "status_date": st_date,
            "status": st_status,
            "ok": ok,
        })
    return {
        "trade_date": trade_date,
        "ok": all(e["ok"] for e in events),
        "events": events,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--state-file", default=DEFAULT_STATE)
    args = ap.parse_args(argv)
    path = Path(args.state_file)
    if not path.exists():
        print(json.dumps({"error": f"state file not found: {path}"}, ensure_ascii=False))
        return 2
    state = json.loads(path.read_text(encoding="utf-8"))
    out = check_liveness(state, args.date)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
