# -*- coding: utf-8 -*-
"""Plan and (optionally) execute a paper basket rebalance.

    python -X utf8 -m scripts.run_basket_rebalance --date 2026-12-04 --dry-run
    python -X utf8 -m scripts.run_basket_rebalance --date 2026-12-04 --paper

``--dry-run`` is the default: it plans (and records the plan) but submits
nothing. ``--paper`` submits to the dedicated ``basket_paper`` account only.
``--live`` is refused: real money is out of scope.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from src.portfolio import basket

DEFAULT_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_CONTROL_DB = r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"
DEFAULT_MINUTE_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="paper basket rebalance")
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--paper", action="store_true",
                        help="submit to basket_paper (default: dry-run)")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--market-db", default=DEFAULT_MARKET_DB)
    parser.add_argument("--control-db", default=DEFAULT_CONTROL_DB)
    parser.add_argument("--minute-bars-db", default=DEFAULT_MINUTE_DB)
    parser.add_argument("--selection-root", default=None)
    parser.add_argument("--top", type=int, default=None)
    parser.add_argument("--cash-floor", type=float, default=None)
    args = parser.parse_args(argv)

    if args.live:
        print("ERROR: --live 拒绝：本路径只做纸面（basket_paper）", file=sys.stderr)
        return 2
    config = {}
    if args.top is not None:
        config["top_n"] = args.top
    if args.cash_floor is not None:
        config["cash_floor"] = args.cash_floor

    built = basket.plan(args.date, market_db=args.market_db,
                        control_db=args.control_db,
                        selection_root=args.selection_root,
                        config=config or None,
                        provision=bool(args.paper))
    root = Path(__file__).resolve().parents[1] / "logs" / "basket"
    root.mkdir(parents=True, exist_ok=True)
    plan_path = root / f"{args.date}.plan.json"
    plan_path.write_text(json.dumps(built, ensure_ascii=False, sort_keys=True) + "\n",
                         encoding="utf-8", newline="\n")
    panel_dir = root.parent / "research" / "panel"
    panel_dir.mkdir(parents=True, exist_ok=True)
    (panel_dir / "risk_gate.json").write_text(json.dumps({
        "as_of": args.date, "account": "basket_paper",
        "risk_gate": built.get("risk_gate")}, ensure_ascii=False,
        sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    try:
        basket.record_artifact(args.control_db, "BasketPlan", built)
    except Exception as exc:  # noqa: BLE001 - the plan file is authoritative
        print(f"[basket] artifact skipped: {type(exc).__name__}: {exc}",
              file=sys.stderr)
    print(json.dumps({"ok": built.get("ok"), "reason": built.get("reason"),
                      "legs": len(built.get("legs") or []),
                      "equity": built.get("equity"),
                      "cash": built.get("cash")}, ensure_ascii=False))
    if not built.get("ok"):
        return 1
    if not args.paper:
        return 0

    gate_mode = ((built.get("risk_gate") or {}).get("mode"))
    report = basket.execute_plan(
        built, market_db=args.market_db, control_db=args.control_db,
        trade_date=args.date, minute_db=args.minute_bars_db,
        required_sources=({"minute_bars": 900, "daemon_signal": 900}
                          if gate_mode == "enforce" else None))
    report_path = root / f"{args.date}.report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n",
                           encoding="utf-8", newline="\n")
    try:
        basket.record_artifact(args.control_db, "BasketReport", report)
    except Exception as exc:  # noqa: BLE001
        print(f"[basket] report artifact skipped: {type(exc).__name__}: {exc}",
              file=sys.stderr)
    print(json.dumps({"executed": report.get("ok"),
                      "legs": report.get("legs"),
                      "results": report.get("results")}, ensure_ascii=False))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
