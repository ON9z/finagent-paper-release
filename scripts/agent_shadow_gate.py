"""Shadow readiness gate: N consecutive trading days, decisions but no fills.

Exit 0 only when every expected trading day has at least one
``DecisionProposed`` for the account, zero ``OrderFilled`` and zero
``HaltTriggered``. Exit 1 otherwise.

Usage:
  python -X utf8 scripts/agent_shadow_gate.py --min-days 5
  python -X utf8 scripts/agent_shadow_gate.py --end-date 2026-11-27 --json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent.decision_ledger import connect, init_schema


def check_shadow_days(
    conn, *, min_days: int = 5, end_date: str | None = None,
    calendar=None, account: str = "agent_paper",
) -> dict:
    if calendar is None:
        from src.utils.calendar import get_calendar
        calendar = get_calendar()
    end = date.fromisoformat(end_date) if end_date else date.today()

    expected: list[date] = []
    d = end
    guard = 0
    while len(expected) < min_days and guard < 60:
        if calendar.is_trading_day(d):
            expected.append(d)
        d -= timedelta(days=1)
        guard += 1
    expected = sorted(expected)

    rows = conn.execute(
        "SELECT substr(ts,1,10) AS day, event_type, COUNT(*) AS n"
        " FROM agent_events"
        " WHERE ts LIKE '20%'"
        "   AND (json_extract(payload_json,'$.account')=? OR event_type='HaltTriggered')"
        " GROUP BY day, event_type", (account,),
    ).fetchall()
    by_day: dict[str, dict[str, int]] = {}
    for r in rows:
        by_day.setdefault(str(r["day"]), {})[str(r["event_type"])] = int(r["n"])

    days = []
    for d in expected:
        key = d.isoformat()
        counts = by_day.get(key, {})
        decisions = counts.get("DecisionProposed", 0)
        fills = counts.get("OrderFilled", 0)
        halts = counts.get("HaltTriggered", 0)
        days.append({
            "date": key,
            "decisions": decisions,
            "fills": fills,
            "halts": halts,
            "clean": decisions > 0 and fills == 0 and halts == 0,
        })

    return {
        "ready": len(days) == min_days and all(x["clean"] for x in days),
        "required": min_days,
        "account": account,
        "days": days,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=None)
    ap.add_argument("--min-days", type=int, default=5)
    ap.add_argument("--end-date", default=None)
    ap.add_argument("--account", default="agent_paper")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    conn = connect(args.db) if args.db else connect()
    init_schema(conn)
    out = check_shadow_days(
        conn, min_days=args.min_days, end_date=args.end_date,
        account=args.account,
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
