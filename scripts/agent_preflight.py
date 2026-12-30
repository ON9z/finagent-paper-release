"""One preflight entry: output-liveness + kill switch.

Red means: an expected event did not produce a status row, or a risk limit was
breached. With ``--halt-on-red`` it also writes a ``HaltTriggered`` event so the
daemon's shadow mirror stops producing decisions for the day.

Usage:
  python -X utf8 scripts/agent_preflight.py --date 2026-11-27
  python -X utf8 scripts/agent_preflight.py --date 2026-11-27 --halt-on-red
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent.decision_ledger import connect, init_schema
from src.agent.kill_switch import check_kill_switch, halt
from scripts.agent_liveness import DEFAULT_STATE, check_liveness

MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def run_preflight(
    state: dict, trade_date: str, *, control_conn: sqlite3.Connection,
    market_conn: sqlite3.Connection, account: str = "agent_paper",
    now: str | None = None, halt_on_red: bool = False,
) -> dict:
    live = check_liveness(state, trade_date)
    ks = check_kill_switch(
        control_conn, account=account, market_conn=market_conn, now=now,
    )
    reasons: list[str] = []
    for e in live["events"]:
        if not e["ok"]:
            reasons.append(
                f"liveness:{e['event']}:ran={e['ran']}:status={e['status']}"
            )
    reasons.extend(ks)
    ok = not reasons
    if not ok and halt_on_red:
        halt(control_conn, ";".join(reasons), scope=account)
    return {
        "trade_date": trade_date,
        "ok": ok,
        "reasons": reasons,
        "liveness": live,
        "kill_switch": ks,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--state-file", default=DEFAULT_STATE)
    ap.add_argument("--db", default=None)
    ap.add_argument("--market-db", default=MARKET_DB)
    ap.add_argument("--account", default="agent_paper")
    ap.add_argument("--now", default=None)
    ap.add_argument("--halt-on-red", action="store_true")
    args = ap.parse_args(argv)

    state_path = Path(args.state_file)
    if not state_path.exists():
        print(json.dumps({"error": f"state file not found: {state_path}"},
                         ensure_ascii=False))
        return 2
    state = json.loads(state_path.read_text(encoding="utf-8"))

    control = connect(args.db) if args.db else connect()
    init_schema(control)
    market = sqlite3.connect(args.market_db, timeout=5)
    market.row_factory = sqlite3.Row
    out = run_preflight(
        state, args.date, control_conn=control, market_conn=market,
        account=args.account, now=args.now, halt_on_red=args.halt_on_red,
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
