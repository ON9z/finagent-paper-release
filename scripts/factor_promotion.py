# -*- coding: utf-8 -*-
"""Factor promotion chain and the near-miss report.

The rule is unchanged: only a 10-gate PASS may go live, and only a human may
promote it. This script does not manufacture a PASS; with the current library
it produces the **near-miss** table (how close each factor came, which gate
stopped it) and refuses promotion.

    python -X utf8 -m scripts.factor_promotion near-miss
    python -X utf8 -m scripts.factor_promotion promote --factor X \
        --approver alice --reviewer bob --replay replay.json
    python -X utf8 -m scripts.factor_promotion demote --factor X \
        --reason "coverage collapse" --approver alice
    python -X utf8 -m scripts.factor_promotion data-gaps
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.agent import factor_registry as fr
from src.agent.preregistry import Preregistry

MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "logs" / "factor_promotion_audit.jsonl"
STATE = ROOT / "logs" / "factor_promotion_state.json"
COOLDOWN_HOURS = 24


def _ro(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _metrics(row) -> dict:
    try:
        return json.loads(row["metrics"]) if row["metrics"] else {}
    except (TypeError, ValueError):
        return {}


def _verdict(metrics: dict) -> tuple[str, list[str], int, int]:
    v = metrics.get("verdict")
    if isinstance(v, dict):
        name = str(v.get("verdict") or "")
        failed = [str(x) for x in (v.get("failed_gates") or [])]
        gates = v.get("gates") or []
        passed = sum(1 for g in gates if g.get("pass"))
        return name, failed, passed, len(gates)
    return str(v or ""), [], 0, 0


def near_miss(market_db: str = MARKET_DB, *, limit: int = 30) -> dict:
    conn = _ro(market_db)
    try:
        rows = conn.execute(
            "SELECT id, name, factor, status, metrics, horizon_days, direction"
            " FROM factor_hypotheses ORDER BY id DESC").fetchall()
    except sqlite3.Error as exc:
        return {"ok": False, "reason": f"factor_hypotheses unreadable: {exc}",
                "rows": []}
    finally:
        conn.close()
    latest: dict[str, dict] = {}
    for row in rows:
        factor = str(row["factor"])
        if factor in latest:
            continue
        verdict, failed, passed, total = _verdict(_metrics(row))
        latest[factor] = {
            "id": row["id"], "name": row["name"], "factor": factor,
            "status": row["status"], "verdict": verdict,
            "failed_gates": failed, "passed": passed, "total": total,
            "horizon": row["horizon_days"], "direction": row["direction"],
        }
    ranked = sorted(latest.values(),
                    key=lambda r: (-r["passed"], len(r["failed_gates"]),
                                   r["factor"]))[:limit]
    return {"ok": True, "rows": ranked,
            "n_factors": len(latest),
            "n_pass": sum(1 for r in ranked if r["verdict"] == "PASS")}


def write_near_miss(result: dict, out: Path) -> None:
    lines = ["# Factor near-miss report", "",
             f"factors={result['n_factors']}  PASS={result['n_pass']}", "",
             "| factor | verdict | gates passed | failed gates |",
             "|---|---|---|---|"]
    for row in result["rows"]:
        failed = ", ".join(row["failed_gates"]) or "—"
        lines.append(f"| {row['factor']} | {row['verdict'] or '—'} | "
                     f"{row['passed']}/{row['total']} | {failed} |")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def _latest_for(factor: str, market_db: str) -> dict | None:
    conn = _ro(market_db)
    try:
        row = conn.execute(
            "SELECT id, factor, metrics FROM factor_hypotheses WHERE factor=?"
            " ORDER BY id DESC LIMIT 1", (factor,)).fetchone()
    except sqlite3.Error:
        return None
    finally:
        conn.close()
    if not row:
        return None
    metrics = _metrics(row)
    verdict, failed, passed, total = _verdict(metrics)
    return {"id": row["id"], "verdict": verdict,
            "failed_gates": failed, "passed": passed, "total": total}


def _cooldown_until(factor: str) -> str | None:
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    entry = state.get(factor) or {}
    until = entry.get("demoted_until") or entry.get("demoted_at")
    return str(until) if until else None


def _in_cooldown(factor: str, now: datetime) -> bool:
    until = _cooldown_until(factor)
    if not until:
        return False
    try:
        ts = datetime.fromisoformat(until)
    except ValueError:
        return False
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return now < ts


def _audit(record: dict) -> None:
    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    with open(AUDIT, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def promote(factor: str, *, approver: str, reviewer: str, replay_path: str,
            market_db: str = MARKET_DB) -> dict:
    if not approver or not reviewer:
        return {"ok": False, "reason": "approver_and_reviewer_required"}
    if approver == reviewer:
        return {"ok": False, "reason": "two_distinct_humans_required"}
    now = datetime.now(timezone.utc)
    if _in_cooldown(factor, now):
        return {"ok": False, "reason": "cooldown",
                "until": _cooldown_until(factor)}
    latest = _latest_for(factor, market_db)
    if not latest or latest["verdict"] != "PASS":
        return {"ok": False, "reason": "not_pass",
                "detail": latest or "no hypothesis"}
    prereg = [e for e in Preregistry().entries() if e.get("factor") == factor]
    if not prereg:
        return {"ok": False, "reason": "prereg_missing"}
    try:
        replay = json.loads(Path(replay_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"ok": False, "reason": f"replay_unreadable:{type(exc).__name__}"}
    old = replay.get("old") or {}
    new = replay.get("new") or {}
    try:
        old_sr = float(old.get("net_sharpe"))
        new_sr = float(new.get("net_sharpe"))
    except (TypeError, ValueError):
        return {"ok": False, "reason": "replay_net_sharpe_missing"}
    if not (new_sr > old_sr and new_sr > 0):
        return {"ok": False, "reason": "replay_not_better",
                "old": old_sr, "new": new_sr}
    if replay.get("holdout") is not True:
        return {"ok": False, "reason": "replay_holdout_not_verified"}
    migrated = fr.register(
        factor, "live", who=f"human:{approver}+{reviewer}",
        why=f"10-gate PASS + replay {old_sr:.3f}->{new_sr:.3f} + holdout",
        note="phase4 promotion", human_approved=True)
    _audit({"event": "promote", "factor": factor, "approver": approver,
            "reviewer": reviewer, "replay": replay,
            "at": now.isoformat(timespec="seconds")})
    return {"ok": True, "migrated": migrated}


def demote(factor: str, *, reason: str, approver: str) -> dict:
    if not approver or not reason:
        return {"ok": False, "reason": "approver_and_reason_required"}
    now = datetime.now(timezone.utc)
    migrated = fr.register(factor, "observing", who=f"human:{approver}",
                           why=reason, note="phase4 demotion")
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    state[factor] = {"demoted_at": now.isoformat(timespec="seconds"),
                     "demoted_until": (now + timedelta(hours=COOLDOWN_HOURS)
                                       ).isoformat(timespec="seconds"),
                     "reason": reason}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, sort_keys=True) + "\n",
                     encoding="utf-8", newline="\n")
    _audit({"event": "demote", "factor": factor, "approver": approver,
            "reason": reason, "at": now.isoformat(timespec="seconds")})
    return {"ok": True, "migrated": migrated}


def check_live() -> dict:
    """Demote a live factor on an observation breach (0 live today: no-op)."""
    states = fr.states()
    live = [name for name, row in states.items()
            if str(row.get("state")) == "live"]
    demoted = []
    for factor in live:
        # The observation ledger is the forward record; a missing table is a
        # reason to look, not to silently pass.
        try:
            conn = _ro(MARKET_DB)
            try:
                rows = conn.execute(
                    "SELECT pnl FROM observation_factor_pnl WHERE factor=?"
                    " ORDER BY date DESC LIMIT 20", (factor,)).fetchall()
            finally:
                conn.close()
        except sqlite3.Error:
            demoted.append({"factor": factor, "status": "unchecked_no_ledger"})
            continue
        values = [float(r[0]) for r in rows if r[0] is not None]
        if values and sum(values) < 0:
            demote(factor, reason="observation_pnl_negative", approver="auto")
            demoted.append({"factor": factor, "status": "demoted"})
    return {"ok": True, "live": live, "demoted": demoted}


def data_gaps(market_db: str = MARKET_DB, out: Path | None = None) -> dict:
    conn = _ro(market_db)
    gaps = {}
    try:
        for table, date_col in (
                ("apocdata_announcements", "ann_date"),
                ("valuation_baostock_hist", "date"),
                ("margin_trading", "date"),
                ("news_articles", "publish_time")):
            try:
                row = conn.execute(
                    f"SELECT MAX({date_col}), COUNT(*) FROM {table}").fetchone()
                gaps[table] = {"max_date": row[0], "rows": row[1]}
            except sqlite3.Error as exc:
                gaps[table] = {"error": str(exc)}
    finally:
        conn.close()
    target = out or (ROOT / "docs" / f"data-gaps-{datetime.now().date()}.md")
    lines = ["# Data gaps (measured)", ""]
    for table, info in gaps.items():
        lines.append(f"- {table}: {info}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return {"ok": True, "gaps": gaps, "path": str(target)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="factor promotion chain")
    sub = parser.add_subparsers(dest="cmd", required=True)
    nm = sub.add_parser("near-miss")
    nm.add_argument("--market-db", default=MARKET_DB)
    nm.add_argument("--out", default=None)
    pr = sub.add_parser("promote")
    pr.add_argument("--factor", required=True)
    pr.add_argument("--approver", required=True)
    pr.add_argument("--reviewer", required=True)
    pr.add_argument("--replay", required=True)
    dm = sub.add_parser("demote")
    dm.add_argument("--factor", required=True)
    dm.add_argument("--reason", required=True)
    dm.add_argument("--approver", required=True)
    sub.add_parser("check")
    dg = sub.add_parser("data-gaps")
    dg.add_argument("--market-db", default=MARKET_DB)
    args = parser.parse_args(argv)

    if args.cmd == "near-miss":
        result = near_miss(args.market_db)
        if not result.get("ok"):
            print(json.dumps(result, ensure_ascii=False))
            return 2
        out = Path(args.out) if args.out else (
            ROOT / "docs" / f"factor-near-miss-{datetime.now().date()}.md")
        write_near_miss(result, out)
        print(json.dumps({"ok": True, "factors": result["n_factors"],
                          "pass": result["n_pass"], "out": str(out)},
                         ensure_ascii=False))
        return 0
    if args.cmd == "promote":
        result = promote(args.factor, approver=args.approver,
                         reviewer=args.reviewer, replay_path=args.replay)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("ok") else 1
    if args.cmd == "demote":
        result = demote(args.factor, reason=args.reason,
                        approver=args.approver)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("ok") else 1
    if args.cmd == "check":
        result = check_live()
        print(json.dumps(result, ensure_ascii=False))
        return 0
    result = data_gaps(args.market_db)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
