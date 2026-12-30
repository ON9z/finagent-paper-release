# -*- coding: utf-8 -*-
"""Read-only operator snapshot across research/audit/risk/allocation.

    python -X utf8 -m scripts.ops_status [--fail-on-alert]

Prints one JSON object. Never writes files and never touches web_server.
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

from src.research import strategy_library as lib  # noqa: E402


def _read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _parse_day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _library(root: Path) -> list[dict]:
    path = root / "library" / "strategies.jsonl"
    names = set()
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                names.add(json.loads(line)["name"])
    except (OSError, ValueError, KeyError):
        return []
    out = []
    for name in sorted(names):
        try:
            st = lib.latest(name, root=root)
            s = lib.status(name, int(st["version"]), root=root)
        except Exception as exc:  # noqa: BLE001
            out.append({"name": name, "error": f"{type(exc).__name__}: {exc}"})
            continue
        out.append({"name": name, "version": int(st["version"]),
                    "state": s.get("state"), "reason": s.get("reason")})
    return out


def _nightly(root: Path) -> dict:
    log = root / "FinAgent_Research_Nightly.log"
    last = None
    try:
        lines = [ln for ln in log.read_text(encoding="utf-8").splitlines()
                 if ln.strip()]
        for ln in reversed(lines):
            if "DEFERRED" in ln or "MEMFLOOR" in ln or "ok" in ln:
                last = ln
                break
    except OSError:
        pass
    return {"last_line": last,
            "digest_present": ((root / "panel" / "daily_digest.json").is_file()
                               or (root / "panel" / "digest.json").is_file())}


def _strategy_paper(base: Path, as_of: date) -> dict:
    daily = _read(base / "paper_daily" / f"{as_of.isoformat()}.json") or {}
    accounts = []
    market = Path(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    try:
        import sqlite3
        conn = sqlite3.connect(f"file:{market}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                "SELECT id, name, cash FROM sim_portfolios"
                " WHERE name LIKE 'strategy_paper_%' ORDER BY name").fetchall()
            for r in rows:
                pid = int(r["id"])
                counts = {}
                for table, col in (("sim_orders", "portfolio_id"),
                                   ("sim_trades", "portfolio_id"),
                                   ("sim_positions", "portfolio_id")):
                    try:
                        counts[table] = int(conn.execute(
                            f"SELECT COUNT(*) FROM {table} WHERE {col}=?",
                            (pid,)).fetchone()[0])
                    except sqlite3.Error:
                        counts[table] = None
                accounts.append({"name": r["name"], "cash": r["cash"],
                                 "counts": counts})
        finally:
            conn.close()
    except sqlite3.Error:
        accounts = []
    runs = []
    for p in sorted((_ROOT / "logs" / "strategy").glob("*/runs.jsonl")):
        try:
            lines = [ln for ln in p.read_text(encoding="utf-8").splitlines()
                     if ln.strip()]
            if lines:
                rec = json.loads(lines[-1])
                runs.append({"account": rec.get("account"),
                             "created_at": rec.get("created_at"),
                             "signal_date": rec.get("signal_date"),
                             "execution_date": rec.get("execution_date"),
                             "statuses": sorted({x.get("status")
                                                 for x in (rec.get("execution")
                                                           or {}).get("results") or []})})
        except (OSError, ValueError):
            continue
    return {"daily": daily, "accounts": accounts, "last_runs": runs}


def build_status(*, root: str | Path | None = None,
                 as_of: str | None = None) -> dict:
    base = Path(root) if root else _ROOT / "logs" / "research"
    panel = base / "panel"
    today = _parse_day(as_of) or date.today()
    ops = _read(panel / "ops.json") or {}
    risk = _read(panel / "risk_gate.json") or {}
    allocation = _read(panel / "strategy_allocation.json") or {}
    gate = risk.get("risk_gate") or {}
    gate_day = _parse_day(risk.get("as_of") or gate.get("as_of"))
    tuning = {}
    for p in sorted((base / "digest").glob("tuning_exhausted*.json")):
        payload = _read(p) or {}
        tuning[p.name] = {"validated": payload.get("validated"),
                          "verdicts": payload.get("verdicts"),
                          "reason": payload.get("reason")}
    wrapper = _ROOT / "logs" / "research_tasks" / "FinAgent_Daily_Digest.cmd"
    try:
        wtext = wrapper.read_text(encoding="utf-8", errors="replace")
    except OSError:
        wtext = ""
    status = {
        "as_of": today.isoformat(),
        "digest": {"status": ops.get("digest"), "failed": ops.get("failed"),
                   "warned": ops.get("warned")},
        "library": _library(base),
        "tuning": tuning,
        "risk_gate": {
            "present": bool(risk), "mode": gate.get("mode"),
            "ok": gate.get("ok"), "as_of": gate_day.isoformat() if gate_day else None,
            "age_days": (today - gate_day).days if gate_day else None,
        },
        "allocator": {"status": allocation.get("status"),
                      "reason": allocation.get("reason"),
                      "weights": allocation.get("weights") or {}},
        "research_task": _nightly(base),
        "strategy_paper": _strategy_paper(base, today),
        "strategy_wrapper": {
            "path": str(_ROOT / "logs" / "research_tasks"
                        / "FinAgent_StrategyPaper.cmd"),
            "present": (_ROOT / "logs" / "research_tasks"
                        / "FinAgent_StrategyPaper.cmd").is_file(),
        },
        "digest_wrapper": {
            "notify_on_fail": "--notify --notify-on-fail" in wtext,
            "skill_guard": "scripts.skill_guard" in wtext,
        },
    }
    alerts = []
    if status["digest"]["status"] == "alert":
        alerts.append("digest_alert")
    if gate.get("mode") == "enforce" and gate.get("ok") is False:
        alerts.append("risk_gate_enforce_breach")
    if status["risk_gate"]["age_days"] is not None and status["risk_gate"]["age_days"] > 4:
        alerts.append("risk_gate_stale")
    if any(x.get("state") == "rejected" for x in status["library"]):
        alerts.append("library_rejected_only")
    status["alerts"] = alerts
    return status


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None)
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--fail-on-alert", action="store_true")
    args = ap.parse_args(argv)
    out = build_status(root=args.root, as_of=args.as_of)
    print(json.dumps(out, ensure_ascii=False, sort_keys=True, default=str))
    if args.fail_on_alert and out.get("alerts"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
