"""Append-only decision/order event ledger.

Hard invariants
---------------
1. ``agent_events`` is append-only: SQLite triggers reject UPDATE/DELETE.
2. Idempotency is per ORDER, not per event: ``agent_order_keys`` holds one row
   per key; ``OrderIntent``/``OrderSubmitted``/``OrderFilled`` share the key in
   their payload without colliding.
3. Projections are derived and can be rebuilt from events at any time.

The module never opens the production DB by itself in tests; callers inject
``conn`` or ``db_path``.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# The control-plane event ledger lives in its own DB so that adding it cannot
# change the production market DB schema. ``AGENT_EVENTS_DB`` overrides it.
CONTROL_DB = os.environ.get(
    "AGENT_EVENTS_DB", r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"
)
DEFAULT_DB = CONTROL_DB

EVENT_TYPES = frozenset({
    "DecisionProposed", "DecisionRevised", "EvidenceSnapshot", "RiskChecked",
    "GateEvaluated", "OrderIntent", "OrderSubmitted", "OrderFilled",
    "OrderRejected", "OrderCancelled", "OutcomeAttributed", "LessonEmitted",
    "LessonActivated", "LessonRetired", "ApprovalGranted", "ApprovalDenied", "HaltTriggered",
    "RunStarted", "RunStepDone", "RunFailed",
    "RiskStateChanged",
    "Prediction", "PredictionScored",
})


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    if db_path is None:
        db_path = DEFAULT_DB
    conn = sqlite3.connect(str(db_path), timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_events (
    event_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ts             TEXT NOT NULL,
    decision_id    TEXT,
    event_type     TEXT NOT NULL,
    payload_json   TEXT NOT NULL,
    actor          TEXT NOT NULL,
    schema_version INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_agent_events_decision
    ON agent_events(decision_id, event_id);
CREATE INDEX IF NOT EXISTS idx_agent_events_type_ts
    ON agent_events(event_type, ts);

CREATE TRIGGER IF NOT EXISTS agent_events_no_update
BEFORE UPDATE ON agent_events
BEGIN
    SELECT RAISE(ABORT, 'agent_events is append-only: UPDATE rejected');
END;

CREATE TRIGGER IF NOT EXISTS agent_events_no_delete
BEFORE DELETE ON agent_events
BEGIN
    SELECT RAISE(ABORT, 'agent_events is append-only: DELETE rejected');
END;

CREATE TABLE IF NOT EXISTS agent_order_keys (
    idempotency_key TEXT PRIMARY KEY,
    decision_id     TEXT NOT NULL,
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_decision_projection (
    decision_id       TEXT PRIMARY KEY,
    account           TEXT,
    stage             TEXT,
    symbol            TEXT,
    intent            TEXT,
    hypothesis        TEXT,
    confidence        REAL,
    confidence_source TEXT,
    risk_json         TEXT,
    gates_json        TEXT NOT NULL DEFAULT '[]',
    action_json       TEXT,
    outcome_json      TEXT,
    last_event_id     INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_order_projection (
    order_id        TEXT PRIMARY KEY,
    decision_id     TEXT NOT NULL,
    account         TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    status          TEXT NOT NULL,
    fill_json       TEXT,
    last_event_id   INTEGER NOT NULL
);

-- Stable-key dedupe tables. ``message_id`` and ``effect_id`` are business
-- keys: retries reuse them unchanged; only attempt counters may vary.
CREATE TABLE IF NOT EXISTS consumer_inbox (
    message_id TEXT PRIMARY KEY,
    consumer   TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'claimed',
    error      TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS effect_keys (
    effect_id  TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,
    ref        TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def append_event(
    conn: sqlite3.Connection,
    event_type: str,
    payload: dict[str, Any],
    *,
    decision_id: str | None = None,
    actor: str = "system",
    ts: str | None = None,
) -> int:
    if event_type not in EVENT_TYPES:
        raise ValueError(f"unknown event_type: {event_type!r}")
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")
    cur = conn.execute(
        "INSERT INTO agent_events(ts, decision_id, event_type, payload_json, actor)"
        " VALUES(?,?,?,?,?)",
        (ts or utc_now(), decision_id, event_type,
         json.dumps(payload, ensure_ascii=False, sort_keys=True), actor),
    )
    conn.commit()
    return int(cur.lastrowid)


def reserve_order_key(conn: sqlite3.Connection, key: str, decision_id: str) -> bool:
    """Insert the key once. True = reserved now; False = already used."""
    if not key:
        raise ValueError("idempotency key must be non-empty")
    cur = conn.execute(
        "INSERT OR IGNORE INTO agent_order_keys(idempotency_key, decision_id, created_at)"
        " VALUES(?,?,?)",
        (key, decision_id, utc_now()),
    )
    conn.commit()
    return cur.rowcount == 1


def iter_events(
    conn: sqlite3.Connection,
    *,
    decision_id: str | None = None,
    event_type: str | None = None,
) -> list[sqlite3.Row]:
    sql = "SELECT * FROM agent_events WHERE 1=1"
    args: list[Any] = []
    if decision_id is not None:
        sql += " AND decision_id=?"
        args.append(decision_id)
    if event_type is not None:
        sql += " AND event_type=?"
        args.append(event_type)
    sql += " ORDER BY event_id"
    return list(conn.execute(sql, args))


def rebuild_projections(conn: sqlite3.Connection) -> None:
    """Fold all events into the two projection tables. Idempotent."""
    conn.execute("DELETE FROM agent_decision_projection")
    conn.execute("DELETE FROM agent_order_projection")

    decisions: dict[str, dict[str, Any]] = {}
    orders: dict[str, dict[str, Any]] = {}

    for row in conn.execute("SELECT * FROM agent_events ORDER BY event_id"):
        eid = int(row["event_id"])
        etype = str(row["event_type"])
        did = row["decision_id"]
        payload = json.loads(row["payload_json"])

        if did:
            d = decisions.setdefault(did, {
                "decision_id": did, "account": None, "stage": None,
                "symbol": None, "intent": None, "hypothesis": None,
                "confidence": None, "confidence_source": None,
                "risk_json": None, "gates": [], "action_json": None,
                "outcome_json": None, "last_event_id": eid,
            })
            d["last_event_id"] = eid

            if etype == "DecisionProposed":
                for k in ("account", "stage", "symbol", "intent",
                          "hypothesis", "confidence", "confidence_source"):
                    if k in payload:
                        d[k] = payload[k]
            elif etype == "RiskChecked":
                d["risk_json"] = json.dumps(payload, ensure_ascii=False, sort_keys=True)
            elif etype == "GateEvaluated":
                d["gates"].append(payload)
            elif etype in ("OrderIntent", "OrderSubmitted"):
                d["action_json"] = json.dumps(payload, ensure_ascii=False, sort_keys=True)
            elif etype == "OutcomeAttributed":
                d["outcome_json"] = json.dumps(payload, ensure_ascii=False, sort_keys=True)

        if etype in ("OrderSubmitted", "OrderFilled", "OrderRejected", "OrderCancelled"):
            oid = str(payload.get("order_id") or payload.get("idempotency_key") or "")
            if oid:
                o = orders.setdefault(oid, {
                    "order_id": oid, "decision_id": did or "",
                    "account": payload.get("account", ""),
                    "idempotency_key": payload.get("idempotency_key", ""),
                    "status": "SUBMITTED", "fill_json": None,
                    "last_event_id": eid,
                })
                o["last_event_id"] = eid
                if etype == "OrderFilled":
                    o["status"] = "FILLED"
                    o["fill_json"] = json.dumps(payload, ensure_ascii=False, sort_keys=True)
                elif etype == "OrderRejected":
                    o["status"] = "REJECTED"
                elif etype == "OrderCancelled":
                    o["status"] = "CANCELLED"

    for d in decisions.values():
        conn.execute(
            "INSERT INTO agent_decision_projection("
            "decision_id, account, stage, symbol, intent, hypothesis, confidence,"
            " confidence_source, risk_json, gates_json, action_json, outcome_json,"
            " last_event_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (d["decision_id"], d["account"], d["stage"], d["symbol"], d["intent"],
             d["hypothesis"], d["confidence"], d["confidence_source"],
             d["risk_json"], json.dumps(d["gates"], ensure_ascii=False),
             d["action_json"], d["outcome_json"], d["last_event_id"]),
        )
    for o in orders.values():
        conn.execute(
            "INSERT INTO agent_order_projection("
            "order_id, decision_id, account, idempotency_key, status, fill_json,"
            " last_event_id) VALUES(?,?,?,?,?,?,?)",
            (o["order_id"], o["decision_id"], o["account"], o["idempotency_key"],
             o["status"], o["fill_json"], o["last_event_id"]),
        )
    conn.commit()


def project_decisions(conn: sqlite3.Connection) -> dict[str, dict]:
    """Return the current projection; rebuild first so it can never be stale."""
    rebuild_projections(conn)
    out: dict[str, dict] = {}
    for row in conn.execute("SELECT * FROM agent_decision_projection"):
        d = dict(row)
        d["gates"] = json.loads(d.pop("gates_json") or "[]")
        out[d["decision_id"]] = d
    return out
