# -*- coding: utf-8 -*-
"""Read-only evidence check for the first strategy-paper fill.

    py -3.11 -m scripts.verify_paper_fill --date 2026-12-08 --json

``filled`` is true only when the paper DB shows new trades, non-zero positions,
a submitted order, and the expected decision prefix. A task exit code, an
``execution.ok`` flag, or a run record alone is not evidence of a fill.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import date, datetime, time
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
MARKET_DB = Path(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _runs(path: Path) -> list[dict]:
    out = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def _entry_for(items: object, account: str) -> dict | None:
    for item in items or []:
        if isinstance(item, dict) and str(item.get("account") or "") == account:
            return item
    return None


def _prefix(account: str, day: str) -> str:
    short = account
    if short.startswith("strategy_paper_"):
        short = short[len("strategy_paper_"):]
    return f"{day}:strategy_{short}:"


def evaluate(*, day: str, account: str, market_db: str | Path,
             logs_root: str | Path, portfolio: int = 5,
             now: datetime | None = None) -> dict:
    day = str(day)
    if not day:
        raise ValueError("day")
    now = now or datetime.now()
    market_db = Path(market_db)
    logs_root = Path(logs_root)
    baseline = _read_json(logs_root / "research" / "paper_fill_baseline.json")
    paper_daily = _read_json(logs_root / "research" / "paper_daily"
                             / f"{day}.json")
    runs_path = logs_root / "strategy" / account / "runs.jsonl"
    runs = _runs(runs_path)
    reasons: list[str] = []
    conflicts: list[str] = []

    baseline_trades = baseline.get("sim_trades")
    baseline_positions = baseline.get("sim_positions")
    baseline_date = baseline.get("date")
    baseline_ok = isinstance(baseline_trades, int)
    if baseline_ok and baseline_date not in (None, day):
        baseline_ok = False
        reasons.append("baseline_wrong_date")
    if not baseline_ok:
        baseline_trades = 0
        reasons.append("baseline_missing")

    current_trades = current_positions = trades_today = 0
    submitted_orders = 0
    try:
        conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
        try:
            row = conn.execute(
                "SELECT COUNT(*) FROM sim_trades WHERE portfolio_id=?"
                " AND date(executed_at)=?", (portfolio, day)).fetchone()
            trades_today = int(row[0] if row else 0)
            row = conn.execute(
                "SELECT COUNT(*) FROM sim_trades WHERE portfolio_id=?",
                (portfolio,)).fetchone()
            current_trades = int(row[0] if row else 0)
            row = conn.execute(
                "SELECT COUNT(*) FROM sim_positions WHERE portfolio_id=?"
                " AND total_qty>0", (portfolio,)).fetchone()
            current_positions = int(row[0] if row else 0)
            prefix = _prefix(account, day)
            row = conn.execute(
                "SELECT COUNT(*) FROM sim_orders WHERE portfolio_id=?"
                " AND LOWER(status) IN ('submitted','filled')"
                " AND substr(decision_id,1,?)=?",
                (portfolio, len(prefix), prefix)).fetchone()
            submitted_orders = int(row[0] if row else 0)
        finally:
            conn.close()
    except sqlite3.Error:
        reasons.append("market_db_unreadable")

    run_submitted = 0
    run_skipped = 0
    for run in runs:
        created = str(run.get("created_at") or "")
        signal = str(run.get("signal_date") or "")
        if day not in created and signal != day:
            continue
        execution = run.get("execution") or {}
        try:
            run_submitted += int(execution.get("submitted") or 0)
        except (TypeError, ValueError):
            pass
        for result in execution.get("results") or []:
            status = str(result.get("status") or "").lower()
            if status in ("submitted", "filled"):
                run_submitted += 1
            elif status in ("skipped_no_live_price", "skipped_no_bar",
                            "late_execution"):
                run_skipped += 1

    paper_ran = paper_daily.get("ran") or []
    paper_skipped = paper_daily.get("skipped") or []
    ran_entry = _entry_for(paper_ran, account)
    skipped_entry = _entry_for(paper_skipped, account)
    if paper_daily:
        if ran_entry is not None:
            paper_label = "ran"
        elif skipped_entry is not None:
            paper_label = "skipped"
        else:
            paper_label = "unknown"
    else:
        paper_label = "missing"
        reasons.append("paper_daily_missing")
    paper_account_entry = ran_entry or skipped_entry
    if paper_label == "ran" and trades_today == 0:
        conflicts.append("paper_daily_ran_but_no_trades")
    if paper_label == "skipped" and trades_today > 0:
        conflicts.append("paper_daily_skipped_but_trades_exist")

    new_trades = current_trades - baseline_trades
    filled = bool(
        new_trades > 0 and trades_today > 0 and current_positions > 0
        and submitted_orders > 0 and run_submitted > 0
    )
    if new_trades <= 0:
        reasons.append("no_new_trades")
    if trades_today <= 0:
        reasons.append("no_trades_today")
    if current_positions <= 0:
        reasons.append("no_positions")
    if submitted_orders <= 0:
        reasons.append("no_submitted_order")
    if run_submitted <= 0:
        reasons.append("no_run_submitted")

    before_10 = now.time() < time(10, 0)
    skip_text = json.dumps(paper_daily, ensure_ascii=False)
    retry_reason = ("late_execution" in skip_text
                    or "no_live_price" in skip_text
                    or run_skipped > 0)
    already_retried = any(run.get("retry_of") for run in runs)
    retry_eligible = bool(not filled and before_10 and retry_reason
                          and not already_retried)
    return {
        "day": day,
        "account": account,
        "filled": filled,
        "paper_label": paper_label,
        "paper_account_entry": paper_account_entry,
        "evidence": {
            "baseline_trades": baseline_trades if baseline_ok else None,
            "baseline_positions": baseline_positions if baseline_ok else None,
            "current_trades": current_trades,
            "new_trades": new_trades,
            "trades_today": trades_today,
            "positions": current_positions,
            "submitted_orders": submitted_orders,
            "run_submitted": run_submitted,
            "run_skipped": run_skipped,
            "decision_prefix": _prefix(account, day),
        },
        "conflicts": conflicts,
        "reasons": sorted(set(reasons)),
        "retry_eligible": retry_eligible,
        "evaluated_at": now.isoformat(timespec="seconds"),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="verify first paper fill")
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--account", default="strategy_paper_observing2_pilot_v2")
    ap.add_argument("--portfolio", type=int, default=5)
    ap.add_argument("--market-db", default=str(MARKET_DB))
    ap.add_argument("--logs-root", default=str(_ROOT / "logs"))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        out = evaluate(day=args.date, account=args.account,
                       market_db=args.market_db, logs_root=args.logs_root,
                       portfolio=args.portfolio)
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2
    print(json.dumps(out, ensure_ascii=False, sort_keys=True))
    return 0 if out["filled"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
