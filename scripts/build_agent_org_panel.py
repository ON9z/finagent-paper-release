# -*- coding: utf-8 -*-
"""Export a sanitized, read-only view of the shadow agent org.

    py -3.11 -m scripts.build_agent_org_panel [--db ...] [--out ...]

Reads ``agent_events.db`` in read-only mode and writes ``panel/agents.json``.
Artifact payloads are never copied: only type/agent/time and a one-line
summary built from whitelisted fields.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.agent import org_roles  # noqa: E402

DEFAULT_DB = os.environ.get(
    "AGENT_EVENTS_DB", r"<EXCLUDED_DATA_ROOT>\database\agent_events.db")
PANEL = _ROOT / "logs" / "research" / "panel"


def _ro(path: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def _roles() -> list[dict]:
    out = []
    waves = (("wave1", org_roles.WAVE1_ROLES),
             ("wave2", org_roles.WAVE2_ROLES),
             ("wave3", org_roles.WAVE3_ROLES))
    for wave, roles in waves:
        for role, meta in sorted(roles.items()):
            out.append({
                "wave": wave, "role": role,
                "llm": bool(meta.get("llm")),
                "authority": list(meta.get("authority") or []),
                "critical": role in org_roles.CRITICAL_AGENTS,
            })
    return out


def _clip(value: object, limit: int = 60) -> str:
    text = "" if value is None else str(value)
    return text[:limit]


def _summary(kind: str, payload: dict) -> tuple[str, dict]:
    """Return (legacy English line, structured parts for localization)."""
    try:
        if kind == "DecisionProposal":
            side, symbol = payload.get("side"), payload.get("symbol")
            quantity = payload.get("quantity")
            return (f"{side} {symbol} x{quantity}",
                    {"kind": "decision", "side": side, "symbol": symbol,
                     "quantity": quantity})
        if kind == "Critique":
            objections = payload.get("deterministic_objections") or []
            flag = "objection" if payload.get("objection") else "no_objection"
            return (f"objections={len(objections)};{flag}",
                    {"kind": "critique", "objections": len(objections),
                     "objection": bool(payload.get("objection"))})
        if kind in ("RiskVerdict", "ComplianceVerdict"):
            checks = payload.get("checks") or []
            failed = [c.get("name") for c in checks if not c.get("ok")]
            return (f"{payload.get('verdict')} ({len(checks)} checks, "
                    f"{len(failed)} failed)",
                    {"kind": "verdict", "verdict": payload.get("verdict"),
                     "checks": len(checks), "failed": len(failed)})
        if kind == "ExecutionReport":
            reason = payload.get("reason")
            return (f"success={payload.get('success')} reason={reason}",
                    {"kind": "execution", "success": payload.get("success"),
                     "reason": _clip(reason)})
        if kind in ("ResearchBrief", "MacroBrief", "EventDigest",
                    "LearningReport", "MetaAuditReport", "StressReport",
                    "DataHealthReport", "RegimeState", "DailyReport",
                    "Reconciliation"):
            note = _clip(payload.get("note") or payload.get("reason") or "")
            return (f"ok={payload.get('ok')} note={note}",
                    {"kind": "report", "ok": payload.get("ok"),
                     "note": note})
        if kind == "StrategyCandidate":
            raw_kind = payload.get("kind")
            return (f"active={payload.get('active')} kind={raw_kind}",
                    {"kind": "strategy", "active": payload.get("active"),
                     "strategy_kind": _clip(raw_kind)})
    except Exception:  # noqa: BLE001
        return "", {}
    return "", {}


def build(db_path: str = DEFAULT_DB) -> dict:
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn = _ro(db_path)
    try:
        accounts = [{"name": n, "mode": m, "enabled": bool(e)}
                    for n, m, e in conn.execute(
                        "SELECT name, mode, enabled FROM agent_accounts"
                        " ORDER BY name")]
        sync = [{"trade_date": d, "sync": s, "total": total,
                 "done": done, "last": last}
                for d, s, total, done, last in conn.execute(
                    "SELECT trade_date, sync, COUNT(*),"
                    " SUM(CASE WHEN status='done' THEN 1 ELSE 0 END),"
                    " MAX(updated_at) FROM org_agenda"
                    " GROUP BY trade_date, sync"
                    " ORDER BY trade_date DESC, sync LIMIT 15")]
        decisions = [{"decision_id": d, "account": a, "stage": st,
                      "symbol": sym, "intent": it,
                      "confidence": None if c is None else round(float(c), 4),
                      "confidence_source": cs}
                     for d, a, st, sym, it, c, cs in conn.execute(
                         "SELECT decision_id, account, stage, symbol, intent,"
                         " confidence, confidence_source"
                         " FROM agent_decision_projection"
                         " ORDER BY rowid DESC LIMIT 25")]
        counts = {t: n for t, n in conn.execute(
            "SELECT type, COUNT(*) FROM agent_artifacts GROUP BY type"
            " ORDER BY COUNT(*) DESC")}
        latest = [{"type": t, "agent": a, "as_of": z}
                  for t, a, z in conn.execute(
                      "SELECT type, agent_id, as_of FROM agent_artifacts"
                      " ORDER BY rowid DESC LIMIT 10")]
        lesson_status = {s: n for s, n in conn.execute(
            "SELECT status, COUNT(*) FROM agent_lessons GROUP BY status")}
        lessons_count = sum(lesson_status.values())
        lessons_latest = [{"symbol": sym, "feature": f,
                           "magnitude": None if m is None else round(float(m), 5),
                           "status": s, "created_at": c}
                          for sym, f, m, s, c in conn.execute(
                              "SELECT symbol, feature, magnitude, status,"
                              " created_at FROM agent_lessons"
                              " ORDER BY rowid DESC LIMIT 5")]
        orders = {s: n for s, n in conn.execute(
            "SELECT status, COUNT(*) FROM agent_order_projection"
            " GROUP BY status")}

        last = conn.execute(
            "SELECT trade_date, sync FROM org_agenda"
            " ORDER BY trade_date DESC, rowid DESC LIMIT 1").fetchone()
        trail = {}
        if last:
            trade_date, sync_name = str(last[0]), str(last[1])
            agenda = [{"step": int(no), "agent": ag, "status": st}
                      for no, ag, st in conn.execute(
                          "SELECT step_no, agent, status FROM org_agenda"
                          " WHERE trade_date=? AND sync=? ORDER BY step_no",
                          (trade_date, sync_name))]
            arts = {}
            for step, agent, kind, payload in conn.execute(
                    "SELECT effect_id, agent_id, type, payload_json"
                    " FROM agent_artifacts WHERE effect_id LIKE ?",
                    (f"{trade_date}:{sync_name}:%",)):
                try:
                    no = int(str(step).split(":")[2])
                except (IndexError, ValueError):
                    continue
                try:
                    data = json.loads(payload or "{}")
                except ValueError:
                    data = {}
                summary, parts = _summary(kind, data)
                arts[(no, agent)] = {"type": kind, "summary": summary,
                                     "summary_parts": parts}
            steps = []
            for item in agenda:
                art = arts.get((item["step"], item["agent"])) or {}
                steps.append({"step": item["step"], "agent": item["agent"],
                              "type": art.get("type") or "",
                              "summary": art.get("summary") or "",
                              "summary_parts": art.get("summary_parts") or {},
                              "status": item["status"]})
            trail = {"trade_date": trade_date, "sync": sync_name,
                     "steps": steps}
    finally:
        conn.close()
    as_of = max((s["trade_date"] for s in sync), default=None)
    return {"generated_at": generated, "as_of": as_of,
            "accounts": accounts, "teams": _roles(), "sync": sync,
            "trail": trail, "decisions": decisions,
            "artifacts": {"counts": counts, "latest": latest},
            "lessons": {"count": lessons_count,
                        "by_status": lesson_status,
                        "latest": lessons_latest},
            "orders": {"count": sum(orders.values()),
                       "status_counts": orders}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="export shadow agent org panel")
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--out", default=str(PANEL / "agents.json"))
    args = ap.parse_args(argv)
    try:
        payload = build(args.db)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": type(exc).__name__,
                          "detail": str(exc)[:160]}, ensure_ascii=False))
        return 2
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1,
                              sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, out)
    print(json.dumps({"ok": True, "out": str(out), "as_of": payload["as_of"],
                      "roles": len(payload["teams"]),
                      "trail_steps": len(trail_steps(payload))},
                     ensure_ascii=False))
    return 0


def trail_steps(payload: dict) -> list:
    return (payload.get("trail") or {}).get("steps") or []


if __name__ == "__main__":
    raise SystemExit(main())
