# -*- coding: utf-8 -*-
"""Paper-account audit: mark-to-market snapshots + TCA + portfolio risk.

    python -X utf8 -m scripts.run_paper_audit --date 2026-12-06
    python -X utf8 -m scripts.run_paper_audit --date 2026-12-06 --no-snapshot

Read-only except for the optional snapshot step (maintain + sim_daily_snapshots).
One account failing never aborts the others.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.agent import paper_risk  # noqa: E402
from src.portfolio import account_audit, attribution  # noqa: E402
from src.simulation import tca  # noqa: E402

DEFAULT_MARKET = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_CONTROL = r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"


def _safe(name: str) -> str:
    return re.sub(r"[^0-9A-Za-z_.-]+", "_", name) or "account"


def _control_funnel(control_db: str | None) -> dict:
    if not control_db:
        return {}
    try:
        conn = sqlite3.connect(f"file:{control_db}?mode=ro", uri=True)
    except sqlite3.Error:
        return {"error": "unreadable"}
    try:
        out = {}
        for et in ("OrderIntent", "OrderSubmitted", "OrderFilled",
                   "OrderRejected"):
            out[et] = int(conn.execute(
                "SELECT COUNT(*) FROM agent_events WHERE event_type=?",
                (et,)).fetchone()[0])
        return {"scope": "global", "events": out}
    except sqlite3.Error:
        return {"error": "unreadable"}
    finally:
        conn.close()


def build_audit(market_db: str, trade_date: str, *,
                control_db: str | None = None,
                accounts: list[str] | None = None,
                snapshot: bool = True,
                out_root: str | Path | None = None) -> dict:
    snapshot_result = (account_audit.snapshot_active(
        market_db, trade_date, dry_run=False) if snapshot else None)
    conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    out: dict = {"as_of": trade_date, "snapshot": snapshot_result,
                 "control": _control_funnel(control_db), "accounts": {},
                 "unknowns": []}
    try:
        names = accounts or account_audit.watched_accounts(conn)
        for name in names:
            try:
                out["accounts"][name] = {
                    "tca": tca.build_tca(conn, name),
                    "risk": paper_risk.build_risk(conn, name, trade_date),
                    "attribution": attribution.build_attribution(conn, name),
                }
            except Exception as exc:  # noqa: BLE001 - isolate accounts
                out["accounts"][name] = {
                    "error": f"{type(exc).__name__}: {exc}"}
                out["unknowns"].append(name)
            else:
                tca_part = out["accounts"][name].get("tca") or {}
                if (tca_part.get("ok") is False
                        and tca_part.get("reason") == "unknown_account"):
                    out["unknowns"].append(name)
    finally:
        conn.close()
    root = Path(out_root) if out_root else (
        Path(__file__).resolve().parents[1] / "logs")
    audit_dir = root / "audit" / trade_date
    audit_dir.mkdir(parents=True, exist_ok=True)
    for name, payload in out["accounts"].items():
        (audit_dir / f"{_safe(name)}.json").write_text(
            json.dumps(payload, ensure_ascii=False, sort_keys=True,
                       default=str) + "\n", encoding="utf-8", newline="\n")
    panel_dir = root / "research" / "panel"
    panel_dir.mkdir(parents=True, exist_ok=True)
    panel = {
        "as_of": trade_date,
        "accounts": {
            name: {
                "tca": (payload.get("tca") or {}).get("summary"),
                "risk": {k: (payload.get("risk") or {}).get(k)
                         for k in ("ok", "nav", "positions",
                                   "gross_exposure", "hhi_nav",
                                   "top5_weight", "var95", "flags")},
                "attribution": {
                    k: (payload.get("attribution") or {}).get(k)
                    for k in ("ok", "reason", "method", "total_return",
                              "benchmark_return", "excess_return",
                              "total_pnl", "residual_pnl", "flags")},
                "error": payload.get("error"),
            }
            for name, payload in out["accounts"].items()},
        "unknowns": out["unknowns"],
    }
    (panel_dir / "paper_accounts.json").write_text(
        json.dumps(panel, ensure_ascii=False, sort_keys=True,
                   default=str) + "\n", encoding="utf-8", newline="\n")
    out["paths"] = {"dir": str(audit_dir),
                    "panel": str(panel_dir / "paper_accounts.json")}
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="paper account audit")
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--market-db", default=DEFAULT_MARKET)
    parser.add_argument("--control-db", default=DEFAULT_CONTROL)
    parser.add_argument("--account", action="append", default=[])
    parser.add_argument("--no-snapshot", action="store_true")
    parser.add_argument("--out-root", default=None)
    args = parser.parse_args(argv)
    out = build_audit(args.market_db, args.date,
                      control_db=args.control_db,
                      accounts=args.account or None,
                      snapshot=not args.no_snapshot,
                      out_root=args.out_root)
    print(json.dumps({"as_of": out["as_of"], "accounts": list(out["accounts"]),
                      "unknowns": out["unknowns"], "paths": out["paths"]},
                     ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
