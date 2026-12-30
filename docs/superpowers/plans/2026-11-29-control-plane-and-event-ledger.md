# Control Plane & Event Ledger Implementation Plan

> **Progress (2026-11-29):** Tasks 1–7 complete. `27 passed` under Python 3.11.9 + pytest 9.1.1. No commit (repo rule: 未点名不提交). All new files are untracked; no existing tracked file was modified.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立「唯一 OrderGateway + append-only 决策/订单事件账本 + PIT 快照 + 最小日报/对账」的控制面，使后续接线无法绕过。

**Architecture:** 新增四个独立模块（`decision_ledger` / `agent_registry` / `pit_snapshot` / `order_gateway`），全部接受注入的 `sqlite3.Connection`，测试用 `tmp_path`，不动生产库。事件表禁 UPDATE/DELETE；幂等键放在独立的 `agent_order_keys`；订单只能经 gateway 提交；旁路用 AST 普查守住。

**Tech Stack:** Python 3.14（仓库 `python`）、SQLite（WAL）、pytest、标准库 `sqlite3/json/dataclasses/enum/ast`。

**Spec:** `docs/superpowers/specs/2026-11-29-finagent-complete-agent-design.md`

## Global Constraints

- 运行一律 `python -X utf8` / `pytest -q -X utf8`（仓库 3.14 口径）。
- **测试不得写生产库**：所有新模块接收 `conn` 或 `db_path`；测试只用 `tmp_path`。
- **事件表 append-only**：任何 UPDATE/DELETE 必须由 SQLite trigger 拒绝；修正用补偿事件。
- **幂等键按订单唯一**，不按事件唯一；键表 = `agent_order_keys`。
- **未知账户拒绝**；`real` 模式在本计划一律拒绝；`paper_research` 账户默认拒绝下单。
- **不提交 git**，除非用户点名。计划中的「Checkpoint」= `git status --short` + `git diff --stat`，不 `git add`、不 `git commit`。
- ⛔ 不碰：`evals/frozen/**`、`mc4_*` 评分逻辑、`MECH-FROZEN`、`docs/dead-factor-regime-symmetry*`、`generated_factors/accrual_neut.json`。
- 不打印任何凭据；不读 `.env` 值。
- 新模块遵循仓库风格：模块 docstring、`from __future__ import annotations`、`src.utils.logging_config.get_logger`。

---

## File Structure

| 文件 | 职责 |
|---|---|
| `src/agent/decision_ledger.py` | 事件表/键表/投影/重放校验；唯一写入口 `append_event` |
| `src/agent/agent_registry.py` | 账户注册表与模式；未知账户/禁用账户异常 |
| `src/agent/pit_snapshot.py` | 数据快照登记与新鲜度判定 |
| `src/agent/order_gateway.py` | `OrderIntent`/`OrderResult`/`OrderGateway.submit`；校验顺序与事件写入 |
| `scripts/agent_order_bypass_census.py` | AST 扫 `place_order` 类调用点，与基线比对 |
| `scripts/agent_day_report.py` | 从事件 + `sim_*` 生成最小日报，做对账 |
| `tests/test_agent_events_append_only.py` | 事件不可变、幂等键、投影折叠 |
| `tests/test_agent_registry.py` | 账户注册/未知账户/禁用 |
| `tests/test_pit_snapshot_freshness.py` | 快照登记/新鲜度边界 |
| `tests/test_order_gateway_contract.py` | 校验顺序/幂等/成功路径 |
| `tests/test_agent_order_bypass_census.py` | 新旁路会让测试红 |
| `tests/test_agent_day_report.py` | 日报字段与对账 |
| `docs/agent-order-bypass-baseline.json` | 现有调用点基线（生成物，随 Task 5 落盘） |

---

## Task 1: Append-only 事件账本

**Files:**
- Create: `src/agent/decision_ledger.py`
- Test: `tests/test_agent_events_append_only.py`

**Interfaces:**
- Produces:
  - `connect(db_path: str | Path = DEFAULT_DB) -> sqlite3.Connection`
  - `init_schema(conn: sqlite3.Connection) -> None`
  - `append_event(conn, event_type: str, payload: dict, *, decision_id: str | None = None, actor: str = "system", ts: str | None = None) -> int`
  - `reserve_order_key(conn, key: str, decision_id: str) -> bool`
  - `iter_events(conn, *, decision_id: str | None = None, event_type: str | None = None) -> list[sqlite3.Row]`
  - `rebuild_projections(conn) -> None`
  - `project_decisions(conn) -> dict[str, dict]`
  - `EVENT_TYPES: frozenset[str]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_agent_events_append_only.py
from __future__ import annotations

import sqlite3
import pytest

from src.agent.decision_ledger import (
    append_event, connect, init_schema, project_decisions,
    rebuild_projections, reserve_order_key,
)


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    yield c
    c.close()


def test_update_event_is_rejected(conn):
    eid = append_event(
        conn, "DecisionProposed",
        {"account": "agent_paper", "symbol": "000001", "intent": "BUY"},
        decision_id="d1",
    )
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE agent_events SET event_type='X' WHERE event_id=?", (eid,))


def test_delete_event_is_rejected(conn):
    eid = append_event(conn, "DecisionProposed", {"symbol": "000001"}, decision_id="d1")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM agent_events WHERE event_id=?", (eid,))


def test_order_key_is_reserved_once(conn):
    assert reserve_order_key(conn, "k-1", "d1") is True
    assert reserve_order_key(conn, "k-1", "d1") is False


def test_unknown_event_type_is_rejected(conn):
    with pytest.raises(ValueError):
        append_event(conn, "NotAnEvent", {}, decision_id="d1")


def test_projection_folds_decision_and_gates(conn):
    append_event(
        conn, "DecisionProposed",
        {"account": "agent_paper", "stage": "postmarket", "symbol": "000001",
         "intent": "BUY", "hypothesis": "test", "confidence": 0.7,
         "confidence_source": "rule"},
        decision_id="d1",
    )
    append_event(conn, "GateEvaluated",
                 {"gate": "st", "passed": True, "reason": ""}, decision_id="d1")
    append_event(conn, "GateEvaluated",
                 {"gate": "chase", "passed": False, "reason": "too_hot"}, decision_id="d1")
    rebuild_projections(conn)
    p = project_decisions(conn)["d1"]
    assert p["intent"] == "BUY"
    assert p["confidence_source"] == "rule"
    assert [g["gate"] for g in p["gates"]] == ["st", "chase"]
    assert p["gates"][1]["passed"] is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -X utf8 -m pytest -q tests/test_agent_events_append_only.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.agent.decision_ledger'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/decision_ledger.py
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
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

EVENT_TYPES = frozenset({
    "DecisionProposed", "DecisionRevised", "EvidenceSnapshot", "RiskChecked",
    "GateEvaluated", "OrderIntent", "OrderSubmitted", "OrderFilled",
    "OrderRejected", "OrderCancelled", "OutcomeAttributed", "LessonEmitted",
    "LessonRetired", "ApprovalGranted", "ApprovalDenied", "HaltTriggered",
    "RunStarted", "RunStepDone", "RunFailed",
})


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(db_path: str | Path = DEFAULT_DB) -> sqlite3.Connection:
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -X utf8 -m pytest -q tests/test_agent_events_append_only.py`
Expected: PASS (5 passed)

- [ ] **Step 5: Checkpoint (no commit)**

Run: `git status --short src/agent/decision_ledger.py tests/test_agent_events_append_only.py`
Expected: two untracked files only. ⛔ Do not `git add` / `git commit` unless the user names it.

---

## Task 2: 账户注册表

**Files:**
- Create: `src/agent/agent_registry.py`
- Test: `tests/test_agent_registry.py`

**Interfaces:**
- Produces:
  - `ACCOUNT_MODES: frozenset[str]`
  - `class UnknownAccount(LookupError)`, `class AccountDisabled(PermissionError)`
  - `init_schema(conn) -> None`
  - `register_account(conn, name: str, mode: str, initial_capital: float, *, enabled: bool = False, notes: str = "") -> None`
  - `get_account(conn, name: str) -> dict`
  - `set_enabled(conn, name: str, enabled: bool) -> None`
  - `seed_defaults(conn) -> None`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_agent_registry.py
from __future__ import annotations

import pytest

from src.agent.agent_registry import (
    AccountDisabled, UnknownAccount, get_account, init_schema,
    register_account, seed_defaults, set_enabled,
)
from src.agent.decision_ledger import connect


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    yield c
    c.close()


def test_register_and_get(conn):
    register_account(conn, "agent_paper", "paper_agent", 100_000.0, enabled=True)
    a = get_account(conn, "agent_paper")
    assert a["mode"] == "paper_agent"
    assert a["enabled"] == 1
    assert a["initial_capital"] == 100_000.0


def test_unknown_account_raises(conn):
    with pytest.raises(UnknownAccount):
        get_account(conn, "nope")


def test_invalid_mode_rejected(conn):
    with pytest.raises(ValueError):
        register_account(conn, "x", "yolo", 1.0)


def test_seed_defaults_keeps_research_read_only(conn):
    seed_defaults(conn)
    assert get_account(conn, "main_paper")["mode"] == "paper_research"
    assert get_account(conn, "portfolio_2")["enabled"] == 0
    assert get_account(conn, "agent_paper")["enabled"] == 0


def test_set_enabled(conn):
    register_account(conn, "agent_paper", "paper_agent", 1.0, enabled=False)
    set_enabled(conn, "agent_paper", True)
    assert get_account(conn, "agent_paper")["enabled"] == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -X utf8 -m pytest -q tests/test_agent_registry.py`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/agent_registry.py
"""Explicit account registry for the order gateway.

Replaces the old denylist (``FAST_TRACK_ACCOUNTS``) with an allowlist:
unknown accounts are rejected, and every account carries an explicit mode.
"""
from __future__ import annotations

import sqlite3

ACCOUNT_MODES = frozenset({"paper_agent", "paper_research", "real"})


class UnknownAccount(LookupError):
    pass


class AccountDisabled(PermissionError):
    pass


_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_accounts (
    name            TEXT PRIMARY KEY,
    mode            TEXT NOT NULL CHECK (mode IN ('paper_agent','paper_research','real')),
    enabled         INTEGER NOT NULL DEFAULT 0,
    initial_capital REAL NOT NULL,
    notes           TEXT NOT NULL DEFAULT ''
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def register_account(
    conn: sqlite3.Connection, name: str, mode: str, initial_capital: float,
    *, enabled: bool = False, notes: str = "",
) -> None:
    if mode not in ACCOUNT_MODES:
        raise ValueError(f"invalid account mode: {mode!r}")
    conn.execute(
        "INSERT INTO agent_accounts(name, mode, enabled, initial_capital, notes)"
        " VALUES(?,?,?,?,?)"
        " ON CONFLICT(name) DO UPDATE SET mode=excluded.mode,"
        " enabled=excluded.enabled, initial_capital=excluded.initial_capital,"
        " notes=excluded.notes",
        (name, mode, 1 if enabled else 0, float(initial_capital), notes),
    )
    conn.commit()


def get_account(conn: sqlite3.Connection, name: str) -> dict:
    row = conn.execute("SELECT * FROM agent_accounts WHERE name=?", (name,)).fetchone()
    if row is None:
        raise UnknownAccount(f"account not registered: {name!r}")
    return dict(row)


def set_enabled(conn: sqlite3.Connection, name: str, enabled: bool) -> None:
    get_account(conn, name)
    conn.execute("UPDATE agent_accounts SET enabled=? WHERE name=?",
                 (1 if enabled else 0, name))
    conn.commit()


def seed_defaults(conn: sqlite3.Connection) -> None:
    """Seed the three known accounts; all start disabled."""
    register_account(conn, "main_paper", "paper_research", 50_000.0,
                     enabled=False, notes="猎豹研究轨：只产信号")
    register_account(conn, "portfolio_2", "paper_research", 500_000.0,
                     enabled=False, notes="鳄鱼研究轨：只产信号")
    register_account(conn, "agent_paper", "paper_agent", 100_000.0,
                     enabled=False, notes="完全体纸面账户：P1 前保持禁用")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -X utf8 -m pytest -q tests/test_agent_registry.py`
Expected: PASS (5 passed)

- [ ] **Step 5: Checkpoint (no commit)**

Run: `git status --short src/agent/agent_registry.py tests/test_agent_registry.py`

---

## Task 3: PIT 快照与新鲜度

**Files:**
- Create: `src/agent/pit_snapshot.py`
- Test: `tests/test_pit_snapshot_freshness.py`

**Interfaces:**
- Produces:
  - `class SnapshotNotFound(LookupError)`
  - `init_schema(conn) -> None`
  - `register_snapshot(conn, source: str, event_time: str, ingest_time: str, payload_ref: str, *, content_hash: str = "", snapshot_id: str | None = None) -> str`
  - `get_snapshot(conn, snapshot_id: str) -> dict`
  - `is_fresh(snapshot: dict, max_age_seconds: int, *, now: str | None = None) -> bool`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_pit_snapshot_freshness.py
from __future__ import annotations

import pytest

from src.agent.decision_ledger import connect
from src.agent.pit_snapshot import (
    SnapshotNotFound, get_snapshot, init_schema, is_fresh, register_snapshot,
)


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    yield c
    c.close()


def test_register_and_get(conn):
    sid = register_snapshot(
        conn, "sina", "2026-11-29T09:30:00+08:00", "2026-11-29T09:30:05+08:00",
        "quotes:2026-11-29", content_hash="abc",
    )
    s = get_snapshot(conn, sid)
    assert s["source"] == "sina"
    assert s["content_hash"] == "abc"


def test_unknown_snapshot_raises(conn):
    with pytest.raises(SnapshotNotFound):
        get_snapshot(conn, "nope")


def test_freshness_boundary(conn):
    sid = register_snapshot(
        conn, "sina", "2026-11-29T09:30:00+08:00", "2026-11-29T09:30:00+08:00",
        "quotes:1",
    )
    s = get_snapshot(conn, sid)
    assert is_fresh(s, 60, now="2026-11-29T09:31:00+08:00") is True
    assert is_fresh(s, 60, now="2026-11-29T09:31:01+08:00") is False


def test_naive_time_is_rejected(conn):
    with pytest.raises(ValueError):
        register_snapshot(conn, "sina", "2026-11-29T09:30:00", "2026-11-29T09:30:00", "x")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -X utf8 -m pytest -q tests/test_pit_snapshot_freshness.py`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/pit_snapshot.py
"""Point-in-time data snapshots.

A decision may only cite a snapshot registered here; replay uses the snapshot
reference, never today's live tables. All timestamps must carry a timezone.
"""
from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime

from src.agent.decision_ledger import utc_now


class SnapshotNotFound(LookupError):
    pass


_SCHEMA = """
CREATE TABLE IF NOT EXISTS data_snapshots (
    snapshot_id  TEXT PRIMARY KEY,
    source       TEXT NOT NULL,
    event_time   TEXT NOT NULL,
    ingest_time  TEXT NOT NULL,
    content_hash TEXT NOT NULL DEFAULT '',
    payload_ref  TEXT NOT NULL,
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_data_snapshots_source_time
    ON data_snapshots(source, event_time);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def _require_tz(value: str, field: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError(f"{field} must include a timezone: {value!r}")
    return dt


def register_snapshot(
    conn: sqlite3.Connection, source: str, event_time: str, ingest_time: str,
    payload_ref: str, *, content_hash: str = "", snapshot_id: str | None = None,
) -> str:
    _require_tz(event_time, "event_time")
    _require_tz(ingest_time, "ingest_time")
    sid = snapshot_id or f"snap-{uuid.uuid4().hex}"
    conn.execute(
        "INSERT INTO data_snapshots(snapshot_id, source, event_time, ingest_time,"
        " content_hash, payload_ref, created_at) VALUES(?,?,?,?,?,?,?)",
        (sid, source, event_time, ingest_time, content_hash, payload_ref, utc_now()),
    )
    conn.commit()
    return sid


def get_snapshot(conn: sqlite3.Connection, snapshot_id: str) -> dict:
    row = conn.execute("SELECT * FROM data_snapshots WHERE snapshot_id=?",
                       (snapshot_id,)).fetchone()
    if row is None:
        raise SnapshotNotFound(f"snapshot not found: {snapshot_id!r}")
    return dict(row)


def is_fresh(snapshot: dict, max_age_seconds: int, *, now: str | None = None) -> bool:
    if max_age_seconds < 0:
        raise ValueError("max_age_seconds must be >= 0")
    event_dt = _require_tz(str(snapshot["event_time"]), "event_time")
    now_dt = _require_tz(now, "now") if now else datetime.now(event_dt.tzinfo)
    return (now_dt - event_dt).total_seconds() <= max_age_seconds
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -X utf8 -m pytest -q tests/test_pit_snapshot_freshness.py`
Expected: PASS (4 passed)

- [ ] **Step 5: Checkpoint (no commit)**

Run: `git status --short src/agent/pit_snapshot.py tests/test_pit_snapshot_freshness.py`

---

## Task 4: OrderGateway 契约

**Files:**
- Create: `src/agent/order_gateway.py`
- Test: `tests/test_order_gateway_contract.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) OrderIntent`
  - `@dataclass(frozen=True) OrderResult`
  - `class BrokerProtocol(Protocol)` with `place_order(**kwargs) -> dict`
  - `class RiskChecker(Protocol)` with `check(conn, intent) -> tuple[bool, str]`
  - `class AllowAllRisk`
  - `class OrderGateway` with `__init__(conn, broker_factory, *, risk_checker=None, max_snapshot_age_seconds=900, now_fn=utc_now)` and `submit(intent) -> OrderResult`
  - `RejectReason` string constants

- [ ] **Step 1: Write the failing test**

```python
# tests/test_order_gateway_contract.py
from __future__ import annotations

import pytest

from src.agent.agent_registry import init_schema as init_accounts, register_account, seed_defaults
from src.agent.decision_ledger import (
    append_event, connect, init_schema, iter_events, reserve_order_key,
)
from src.agent.order_gateway import OrderGateway, OrderIntent
from src.agent.pit_snapshot import init_schema as init_snapshots, register_snapshot


class FakeBroker:
    def __init__(self):
        self.calls = []

    def place_order(self, **kwargs):
        self.calls.append(kwargs)
        return {"success": True, "order_id": 7, "status": "FILLED", "reason": ""}


@pytest.fixture()
def env(tmp_path):
    conn = connect(tmp_path / "events.db")
    init_schema(conn)
    init_accounts(conn)
    init_snapshots(conn)
    seed_defaults(conn)
    register_account(conn, "agent_paper", "paper_agent", 100_000.0, enabled=True)
    sid = register_snapshot(
        conn, "sina", "2026-11-29T09:30:00+08:00", "2026-11-29T09:30:00+08:00",
        "quotes:1",
    )
    append_event(conn, "DecisionProposed",
                 {"account": "agent_paper", "symbol": "000001", "intent": "BUY"},
                 decision_id="d1")
    broker = FakeBroker()
    gw = OrderGateway(conn, lambda account: broker,
                      now_fn=lambda: "2026-11-29T09:30:30+08:00")
    return conn, gw, broker, sid


def make_intent(sid, **over):
    base = dict(
        decision_id="d1", account="agent_paper", symbol="000001", side="BUY",
        quantity=100, data_snapshot_id=sid,
        expires_at="2026-11-29T09:35:00+08:00", idempotency_key="k1",
    )
    base.update(over)
    return OrderIntent(**base)


def test_unknown_account_rejected(env):
    conn, gw, broker, sid = env
    r = gw.submit(make_intent(sid, account="nope"))
    assert r.success is False and "unknown_account" in r.reason
    assert broker.calls == []


def test_missing_decision_rejected(env):
    conn, gw, broker, sid = env
    r = gw.submit(make_intent(sid, decision_id="d-missing"))
    assert r.success is False and "decision_not_found" in r.reason


def test_stale_snapshot_rejected(env):
    conn, gw, broker, sid = env
    conn.execute("UPDATE data_snapshots SET event_time='2026-11-29T09:00:00+08:00'"
                 " WHERE snapshot_id=?", (sid,))
    conn.commit()
    r = gw.submit(make_intent(sid))
    assert r.success is False and "stale_snapshot" in r.reason


def test_expired_rejected(env):
    conn, gw, broker, sid = env
    r = gw.submit(make_intent(sid, expires_at="2026-11-29T09:29:00+08:00"))
    assert r.success is False and "expired" in r.reason


def test_duplicate_key_rejected_and_broker_called_once(env):
    conn, gw, broker, sid = env
    r1 = gw.submit(make_intent(sid))
    r2 = gw.submit(make_intent(sid))
    assert r1.success is True
    assert r2.success is False and "duplicate_key" in r2.reason
    assert len(broker.calls) == 1


def test_success_writes_submitted_and_filled(env):
    conn, gw, broker, sid = env
    r = gw.submit(make_intent(sid))
    assert r.success is True and r.status == "FILLED"
    types = [row["event_type"] for row in iter_events(conn, decision_id="d1")]
    assert "OrderSubmitted" in types and "OrderFilled" in types
    assert len(broker.calls) == 1


def test_paper_research_account_rejected(env):
    conn, gw, broker, sid = env
    r = gw.submit(make_intent(sid, account="main_paper", idempotency_key="k2"))
    assert r.success is False and "account_disabled" in r.reason


def test_real_mode_rejected(env):
    conn, gw, broker, sid = env
    register_account(conn, "real_acct", "real", 1.0, enabled=True)
    r = gw.submit(make_intent(sid, account="real_acct", idempotency_key="k3"))
    assert r.success is False and "real_trading_disabled" in r.reason
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -X utf8 -m pytest -q tests/test_order_gateway_contract.py`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/order_gateway.py
"""The only path through which a paper order may be submitted.

Validation order is fixed and observable:
account -> mode -> decision -> snapshot -> expiry -> idempotency -> risk ->
submit -> fill/reject.

LLM code never imports this module's ``submit`` with an order it built itself;
LLM output is a proposal, not an order.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from src.agent.agent_registry import (
    AccountDisabled, UnknownAccount, get_account,
)
from src.agent.decision_ledger import append_event, reserve_order_key, utc_now
from src.agent.pit_snapshot import SnapshotNotFound, get_snapshot, is_fresh
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

REAL_TRADING_ENABLED = False

UNKNOWN_ACCOUNT = "unknown_account"
ACCOUNT_DISABLED = "account_disabled"
REAL_TRADING_DISABLED = "real_trading_disabled"
DECISION_NOT_FOUND = "decision_not_found"
MISSING_SNAPSHOT = "missing_snapshot"
STALE_SNAPSHOT = "stale_snapshot"
EXPIRED = "expired"
DUPLICATE_KEY = "duplicate_key"
RISK_REJECTED = "risk_rejected"
INVALID_INTENT = "invalid_intent"


@dataclass(frozen=True)
class OrderIntent:
    decision_id: str
    account: str
    symbol: str
    side: str
    quantity: int
    data_snapshot_id: str
    expires_at: str
    idempotency_key: str
    order_type: str = "MARKET"
    limit_price: float | None = None
    notes: str = ""


@dataclass(frozen=True)
class OrderResult:
    success: bool
    status: str
    order_id: str
    reason: str


class BrokerProtocol(Protocol):
    def place_order(self, **kwargs) -> dict: ...


class RiskChecker(Protocol):
    def check(self, conn: sqlite3.Connection, intent: OrderIntent) -> tuple[bool, str]: ...


class AllowAllRisk:
    def check(self, conn: sqlite3.Connection, intent: OrderIntent) -> tuple[bool, str]:
        return True, ""


def _parse_tz(value: str, field: str) -> datetime:
    try:
        dt = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field} must be ISO-8601: {value!r}") from exc
    if dt.tzinfo is None:
        raise ValueError(f"{field} must include a timezone: {value!r}")
    return dt


def _reject(conn, intent, reason: str, detail: str = "") -> OrderResult:
    append_event(conn, "OrderRejected", {
        "decision_id": intent.decision_id, "account": intent.account,
        "symbol": intent.symbol, "reason": reason, "detail": detail,
        "idempotency_key": intent.idempotency_key,
    }, decision_id=intent.decision_id, actor="order_gateway")
    return OrderResult(False, "REJECTED", "", reason)


class OrderGateway:
    def __init__(
        self, conn: sqlite3.Connection, broker_factory,
        *, risk_checker: RiskChecker | None = None,
        max_snapshot_age_seconds: int = 900, now_fn=utc_now,
    ):
        self._conn = conn
        self._broker_factory = broker_factory
        self._risk = risk_checker or AllowAllRisk()
        self._max_age = int(max_snapshot_age_seconds)
        self._now = now_fn

    def submit(self, intent: OrderIntent) -> OrderResult:
        if intent.side not in ("BUY", "SELL") or int(intent.quantity) <= 0:
            return _reject(self._conn, intent, INVALID_INTENT,
                           "side must be BUY/SELL and quantity > 0")

        try:
            account = get_account(self._conn, intent.account)
        except UnknownAccount:
            return _reject(self._conn, intent, UNKNOWN_ACCOUNT, intent.account)

        if account["mode"] == "real":
            if not REAL_TRADING_ENABLED:
                return _reject(self._conn, intent, REAL_TRADING_DISABLED, "")
        elif account["mode"] == "paper_research" or not int(account["enabled"]):
            return _reject(self._conn, intent, ACCOUNT_DISABLED,
                           f"mode={account['mode']} enabled={account['enabled']}")

        row = self._conn.execute(
            "SELECT 1 FROM agent_events WHERE decision_id=? AND event_type='DecisionProposed'"
            " LIMIT 1", (intent.decision_id,),
        ).fetchone()
        if row is None:
            return _reject(self._conn, intent, DECISION_NOT_FOUND, intent.decision_id)

        if not intent.data_snapshot_id:
            return _reject(self._conn, intent, MISSING_SNAPSHOT, "")
        try:
            snap = get_snapshot(self._conn, intent.data_snapshot_id)
        except SnapshotNotFound:
            return _reject(self._conn, intent, MISSING_SNAPSHOT, intent.data_snapshot_id)
        if not is_fresh(snap, self._max_age, now=self._now()):
            return _reject(self._conn, intent, STALE_SNAPSHOT, snap["event_time"])

        try:
            expires = _parse_tz(intent.expires_at, "expires_at")
            now = _parse_tz(self._now(), "now")
        except ValueError as exc:
            return _reject(self._conn, intent, INVALID_INTENT, str(exc))
        if now > expires:
            return _reject(self._conn, intent, EXPIRED, intent.expires_at)

        if not reserve_order_key(self._conn, intent.idempotency_key, intent.decision_id):
            return _reject(self._conn, intent, DUPLICATE_KEY, intent.idempotency_key)

        ok, why = self._risk.check(self._conn, intent)
        append_event(self._conn, "RiskChecked", {
            "passed": ok, "reason": why,
        }, decision_id=intent.decision_id, actor="risk")
        if not ok:
            return _reject(self._conn, intent, RISK_REJECTED, why)

        append_event(self._conn, "OrderIntent", {
            "decision_id": intent.decision_id, "account": intent.account,
            "symbol": intent.symbol, "side": intent.side,
            "quantity": intent.quantity, "order_type": intent.order_type,
            "limit_price": intent.limit_price, "idempotency_key": intent.idempotency_key,
        }, decision_id=intent.decision_id, actor="order_gateway")

        append_event(self._conn, "OrderSubmitted", {
            "decision_id": intent.decision_id, "account": intent.account,
            "symbol": intent.symbol, "side": intent.side,
            "quantity": intent.quantity, "order_type": intent.order_type,
            "limit_price": intent.limit_price, "idempotency_key": intent.idempotency_key,
        }, decision_id=intent.decision_id, actor="order_gateway")

        broker = self._broker_factory(intent.account)
        try:
            raw = broker.place_order(
                symbol=intent.symbol, direction=intent.side,
                quantity=intent.quantity, order_type=intent.order_type,
                limit_price=intent.limit_price, notes=intent.notes,
            )
        except Exception as exc:  # broker failure must be visible, not silent
            logger.exception("broker.place_order failed")
            append_event(self._conn, "OrderRejected", {
                "decision_id": intent.decision_id, "account": intent.account,
                "symbol": intent.symbol, "reason": "broker_exception",
                "detail": repr(exc), "idempotency_key": intent.idempotency_key,
            }, decision_id=intent.decision_id, actor="order_gateway")
            return OrderResult(False, "REJECTED", "", f"broker_exception: {exc!r}")

        order_id = str(raw.get("order_id", ""))
        if raw.get("success"):
            append_event(self._conn, "OrderFilled", {
                "decision_id": intent.decision_id, "account": intent.account,
                "symbol": intent.symbol, "order_id": order_id,
                "status": raw.get("status", "FILLED"),
                "idempotency_key": intent.idempotency_key,
                "raw": raw,
            }, decision_id=intent.decision_id, actor="broker")
            return OrderResult(True, raw.get("status", "FILLED"), order_id, "")

        append_event(self._conn, "OrderRejected", {
            "decision_id": intent.decision_id, "account": intent.account,
            "symbol": intent.symbol, "order_id": order_id,
            "reason": raw.get("reason", "broker_rejected"),
            "idempotency_key": intent.idempotency_key,
        }, decision_id=intent.decision_id, actor="broker")
        return OrderResult(False, raw.get("status", "REJECTED"), order_id,
                           raw.get("reason", "broker_rejected"))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -X utf8 -m pytest -q tests/test_order_gateway_contract.py`
Expected: PASS (8 passed)

- [ ] **Step 5: Checkpoint (no commit)**

Run: `git status --short src/agent/order_gateway.py tests/test_order_gateway_contract.py`

---

## Task 5: 旁路普查（AST）

**Files:**
- Create: `scripts/agent_order_bypass_census.py`
- Create: `docs/agent-order-bypass-baseline.json`（生成物）
- Test: `tests/test_agent_order_bypass_census.py`

**Interfaces:**
- Produces:
  - `scan(root: Path) -> list[dict]`；每项 `{id, file, line, function, call}`
  - `load_baseline(path: Path) -> set[str]`
  - `main(argv) -> int`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_agent_order_bypass_census.py
from __future__ import annotations

from pathlib import Path

from scripts.agent_order_bypass_census import load_baseline, scan

ROOT = Path(__file__).resolve().parents[1]


def test_baseline_exists_and_covers_current_tree():
    baseline = load_baseline(ROOT / "docs/agent-order-bypass-baseline.json")
    sites = scan(ROOT / "src")
    assert sites, "scan found no order call sites; the scanner is blind"
    new = [s for s in sites if s["id"] not in baseline]
    assert new == [], f"new order call sites must be routed or baselined: {new}"


def test_scanner_finds_known_daemon_site():
    sites = scan(ROOT / "src")
    assert any("trading_daemon.py" in s["file"] for s in sites)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -X utf8 -m pytest -q tests/test_agent_order_bypass_census.py`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# scripts/agent_order_bypass_census.py
"""AST census of every order-submission call site.

The OrderGateway contract is only as strong as its weakest bypass. This scanner
fails when a new ``place_order`` / ``place_batch_orders`` / ``place_limit_order``
call appears outside the recorded baseline.

Usage:
  python -X utf8 scripts/agent_order_bypass_census.py --write-baseline
  python -X utf8 scripts/agent_order_bypass_census.py --check
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

TARGETS = {"place_order", "place_batch_orders", "place_limit_order"}
SKIP_DIRS = {"__pycache__", ".git", ".venv", "venv", "build", "dist"}


def _iter_py(root: Path):
    for path in sorted(root.rglob("*.py")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def scan(root: Path) -> list[dict]:
    out: list[dict] = []
    for path in _iter_py(root):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        rel = path.as_posix()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not isinstance(func, ast.Attribute) or func.attr not in TARGETS:
                continue
            func_name = "<module>"
            for parent in ast.walk(tree):
                if isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if parent.lineno <= node.lineno <= (parent.end_lineno or parent.lineno):
                        func_name = parent.name
                        break
            out.append({
                "id": f"{rel}:{node.lineno}:{func.attr}",
                "file": rel, "line": node.lineno,
                "function": func_name, "call": func.attr,
            })
    return out


def load_baseline(path: Path) -> set[str]:
    if not path.exists():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return {item["id"] for item in data.get("sites", [])}


def write_baseline(sites: list[dict], path: Path) -> None:
    path.write_text(json.dumps({"sites": sites}, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="src")
    ap.add_argument("--baseline", default="docs/agent-order-bypass-baseline.json")
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    baseline_path = Path(args.baseline)
    sites = scan(root)
    if args.write_baseline:
        write_baseline(sites, baseline_path)
        print(f"wrote {len(sites)} sites to {baseline_path}")
        return 0
    baseline = load_baseline(baseline_path)
    new = [s for s in sites if s["id"] not in baseline]
    for s in new:
        print(f"NEW ORDER SITE: {s['id']} in {s['function']}()")
    print(f"sites={len(sites)} baseline={len(baseline)} new={len(new)}")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Generate the baseline and run tests**

```bash
python -X utf8 scripts/agent_order_bypass_census.py --write-baseline
python -X utf8 -m pytest -q tests/test_agent_order_bypass_census.py
```
Expected: baseline written；PASS (2 passed)

- [ ] **Step 5: Prove the guard bites**

Temporarily add a new call to a scratch copy (do **not** modify tracked files):

```bash
python -X utf8 - <<'PY'
from pathlib import Path
p=Path("logs/tmp/_bypass_probe.py"); p.write_text("class B:\n    def place_order(self, **kw): pass\nb=B(); b.place_order(symbol='x')\n", encoding="utf-8")
PY
python -X utf8 scripts/agent_order_bypass_census.py --root logs/tmp --baseline docs/agent-order-bypass-baseline.json
```
Expected: exit 1 + `NEW ORDER SITE: logs/tmp/_bypass_probe.py...`. Then delete the scratch file.

- [ ] **Step 6: Checkpoint (no commit)**

Run: `git status --short scripts/agent_order_bypass_census.py docs/agent-order-bypass-baseline.json tests/test_agent_order_bypass_census.py`

---

## Task 6: 最小日报与对账

**Files:**
- Create: `scripts/agent_day_report.py`
- Test: `tests/test_agent_day_report.py`

**Interfaces:**
- Produces:
  - `build_report(conn, trade_date: str, account: str = "agent_paper") -> dict`
  - `reconcile(conn, trade_date: str, account: str = "agent_paper") -> list[str]`
  - `main(argv) -> int`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_agent_day_report.py
from __future__ import annotations

import pytest

from src.agent.decision_ledger import (
    append_event, connect, init_schema, reserve_order_key,
)
from scripts.agent_day_report import build_report, reconcile


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    c.execute("CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL)")
    c.execute("CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,"
              " symbol TEXT, direction TEXT, quantity REAL, price REAL, executed_at TEXT)")
    c.execute("CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,"
              " symbol TEXT, total_qty REAL)")
    c.execute("INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000.0)")
    c.commit()
    yield c
    c.close()


def test_empty_day_report_is_zero_not_missing(conn):
    r = build_report(conn, "2026-11-29")
    assert r["trade_date"] == "2026-11-29"
    assert r["account"] == "agent_paper"
    assert r["decisions"] == 0
    assert r["orders_filled"] == 0


def test_filled_order_counted_and_reconciled(conn):
    append_event(conn, "DecisionProposed", {"account": "agent_paper", "symbol": "000001"},
                 decision_id="d1", ts="2026-11-29T09:30:00+08:00")
    reserve_order_key(conn, "k1", "d1")
    append_event(conn, "OrderFilled", {
        "decision_id": "d1", "account": "agent_paper", "symbol": "000001",
        "order_id": "7", "idempotency_key": "k1", "quantity": 100,
    }, decision_id="d1", ts="2026-11-29T09:31:00+08:00")
    conn.execute("INSERT INTO sim_trades VALUES(1,3,'000001','BUY',100,10.0,"
                 "'2026-11-29T09:31:00+08:00')")
    conn.commit()
    r = build_report(conn, "2026-11-29")
    assert r["decisions"] == 1
    assert r["orders_filled"] == 1
    assert reconcile(conn, "2026-11-29") == []


def test_reconcile_reports_mismatch(conn):
    append_event(conn, "DecisionProposed", {"account": "agent_paper", "symbol": "000001"},
                 decision_id="d1", ts="2026-11-29T09:30:00+08:00")
    append_event(conn, "OrderFilled", {
        "decision_id": "d1", "account": "agent_paper", "symbol": "000001",
        "order_id": "7", "idempotency_key": "k1", "quantity": 100,
    }, decision_id="d1", ts="2026-11-29T09:31:00+08:00")
    conn.commit()
    problems = reconcile(conn, "2026-11-29")
    assert any("sim_trades" in p for p in problems)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -X utf8 -m pytest -q tests/test_agent_day_report.py`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# scripts/agent_day_report.py
"""Minimal DB-derived daily report + event-vs-broker reconciliation.

Reads only the DB (events + sim_*), never logs. Exit 2 when reconciliation
fails, so the scheduler/watchdog can turn it red.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from src.agent.decision_ledger import (
    connect, project_decisions, rebuild_projections,
)

DEFAULT_ACCOUNT = "agent_paper"


def _day_prefix(trade_date: str) -> str:
    return trade_date


def build_report(conn: sqlite3.Connection, trade_date: str,
                 account: str = DEFAULT_ACCOUNT) -> dict:
    rebuild_projections(conn)
    decisions = project_decisions(conn)
    day_decisions = {
        k: v for k, v in decisions.items()
        if (v.get("account") == account)
        and str(v.get("last_event_id") or "") != ""
    }
    # event timestamps are authoritative for the day filter
    day_ids = {row["decision_id"] for row in conn.execute(
        "SELECT DISTINCT decision_id FROM agent_events"
        " WHERE decision_id IS NOT NULL AND ts LIKE ?", (f"{trade_date}%",)
    )}
    day_decisions = {k: v for k, v in day_decisions.items() if k in day_ids}

    filled = conn.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type='OrderFilled'"
        " AND ts LIKE ? AND json_extract(payload_json,'$.account')=?",
        (f"{trade_date}%", account),
    ).fetchone()[0]
    rejected = conn.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type='OrderRejected'"
        " AND ts LIKE ? AND json_extract(payload_json,'$.account')=?",
        (f"{trade_date}%", account),
    ).fetchone()[0]
    lessons = conn.execute(
        "SELECT COUNT(*) FROM agent_events WHERE event_type='LessonEmitted'"
        " AND ts LIKE ?", (f"{trade_date}%",),
    ).fetchone()[0]

    portfolio = conn.execute("SELECT id, cash FROM sim_portfolios WHERE name=?",
                             (account,)).fetchone()
    cash = float(portfolio["cash"]) if portfolio else None
    positions = conn.execute(
        "SELECT COUNT(*) FROM sim_positions WHERE portfolio_id=? AND total_qty>0",
        (portfolio["id"],),
    ).fetchone()[0] if portfolio else 0

    return {
        "trade_date": trade_date,
        "account": account,
        "decisions": len(day_decisions),
        "orders_filled": int(filled),
        "orders_rejected": int(rejected),
        "lessons": int(lessons),
        "cash": cash,
        "positions": int(positions),
        "reconcile": reconcile(conn, trade_date, account),
    }


def reconcile(conn: sqlite3.Connection, trade_date: str,
              account: str = DEFAULT_ACCOUNT) -> list[str]:
    """Compare event-derived fills against sim_trades for the account/day."""
    portfolio = conn.execute("SELECT id FROM sim_portfolios WHERE name=?",
                             (account,)).fetchone()
    if portfolio is None:
        return [f"sim_portfolios missing account={account}"]
    pid = portfolio["id"]
    problems: list[str] = []
    ev = conn.execute(
        "SELECT json_extract(payload_json,'$.symbol') AS symbol,"
        "       SUM(CAST(json_extract(payload_json,'$.quantity') AS INTEGER)) AS qty"
        " FROM agent_events WHERE event_type='OrderFilled' AND ts LIKE ?"
        "   AND json_extract(payload_json,'$.account')=?"
        " GROUP BY symbol", (f"{trade_date}%", account),
    ).fetchall()
    tr = conn.execute(
        "SELECT symbol, SUM(quantity) AS qty FROM sim_trades"
        " WHERE portfolio_id=? AND executed_at LIKE ? GROUP BY symbol",
        (pid, f"{trade_date}%"),
    ).fetchall()
    ev_map = {r["symbol"]: int(r["qty"] or 0) for r in ev}
    tr_map = {r["symbol"]: int(r["qty"] or 0) for r in tr}
    for symbol in sorted(set(ev_map) | set(tr_map)):
        if ev_map.get(symbol, 0) != tr_map.get(symbol, 0):
            problems.append(
                f"sim_trades mismatch {symbol}: events={ev_map.get(symbol,0)}"
                f" sim={tr_map.get(symbol,0)}"
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--account", default=DEFAULT_ACCOUNT)
    ap.add_argument("--db", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    conn = connect(args.db) if args.db else connect()
    report = build_report(conn, args.date, args.account)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 2 if report["reconcile"] else 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -X utf8 -m pytest -q tests/test_agent_day_report.py`
Expected: PASS (3 passed)

- [ ] **Step 5: Checkpoint (no commit)**

Run: `git status --short scripts/agent_day_report.py tests/test_agent_day_report.py`

---

## Task 7: 全量回归与自审

- [ ] **Step 1: Run the new tests together**

```bash
python -X utf8 -m pytest -q \
  tests/test_agent_events_append_only.py \
  tests/test_agent_registry.py \
  tests/test_pit_snapshot_freshness.py \
  tests/test_order_gateway_contract.py \
  tests/test_agent_order_bypass_census.py \
  tests/test_agent_day_report.py
```
Expected: all pass.

- [ ] **Step 2: Prove the append-only guard on a known-bad sample**

```bash
python -X utf8 - <<'PY'
import sqlite3, tempfile, pathlib
from src.agent.decision_ledger import connect, init_schema, append_event
p = pathlib.Path(tempfile.mkdtemp())/"x.db"
c = connect(p); init_schema(c)
eid = append_event(c, "DecisionProposed", {"symbol":"x"}, decision_id="d")
try:
    c.execute("UPDATE agent_events SET actor='bad' WHERE event_id=?", (eid,)); c.commit()
    print("FAIL: update allowed")
except sqlite3.DatabaseError as e:
    print("OK: update rejected ->", e)
PY
```
Expected: `OK: update rejected ...`

- [ ] **Step 3: Checkpoint (no commit)**

Run: `git status --short`

---

## Coverage against the spec

| Spec section | Covered by |
|---|---|
| §5.1 OrderGateway + account registry | Task 2, Task 4 |
| §5.2 append-only event ledger + projections | Task 1 |
| §5.3 PIT snapshots + freshness | Task 3 |
| §5.8 minimal daily report / observability | Task 6 |
| §6 I1–I4, I6 | Tasks 1/2/3/4 |
| §6 I1 bypass guard | Task 5 |

**Not covered here (later plans):**

- Plan 2: wire `orchestrator` + `trading_daemon` to gateway; `sim_orders.decision_id` migration; create `agent_paper` in `sim_portfolios`; shadow mode.
- Plan 3: `agent_lessons` + consumer + two-arm replay + four baselines.
- Plan 4: durable daily cycle + output-based liveness + kill switch + 20-day run.
- Plan 5: ledger state machine + 132/90 normalization + weekly audit.

---

## Self-review notes

- Idempotency key is per order, not per event (fixed before writing tasks).
- `agent_events` has no `idempotency_key` column; the key lives in payloads + `agent_order_keys`.
- Tests inject `tmp_path`; no production DB writes.
- The bypass census has a positive control (Task 5 Step 5): a scratch file must turn it red.
- Commit steps are deliberately absent; the repo forbids self-authorized commits.
