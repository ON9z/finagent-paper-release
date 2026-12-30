# FinAgent O0 真相与组织运行时 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 先把 shadow 的「时间真、净值真、订单不重、风险可解释」做成可复跑的底座（O0a），再在其上建消息总线/工件/Chair/worker pool（O0b），为 15 部门分波激活提供运行时。

**Architecture:** 控制面独立在 `agent_events.db`；所有写走单写者短事务；消息/工件/订单用稳定业务键 + `consumer_inbox`/`client_order_id` 唯一约束做幂等；PIT 的 `event_time` 用数据自身时间；风险三态 NORMAL/REDUCE_ONLY/HALT_ALL，默认失败进 REDUCE_ONLY；LLM 只经 `llm_client`，训练/蒸馏不在此计划（MC-4 隔壁窗口）。

**Tech Stack:** Python 3.11（`C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe`）、SQLite 3.45.1、Pydantic 2.13.4、pytest 9.1.1。

**Spec:** `docs/superpowers/specs/2026-11-30-finagent-agent-org-design.md`

## Global Constraints

- 解释器一律 **Python311**：`C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe -m pytest`；系统 `python`（3.14）缺 structlog/pytest，不用。
- 测试一律用**临时 DB**（`tmp_path`）；不得读/写 `<EXCLUDED_DATA_ROOT>\database\agent_events.db` 生产库。
- **提交 git：未获用户点名不提交**（仓库硬规矩）。每个任务的「Commit」步骤先只 `git add` + `git diff --cached --stat`；用户授权后才 `git commit`。
- 不改其他窗口在飞文件；必须改 `orchestrator.py` / `trading_daemon.py` 时，先 `git diff -- <path>` 记录现状，只做最小替换。
- 每个新守卫必须附**已知坏样本**测试，证明它会红；只证明「好样本会绿」不算。
- **MC-4 训练/蒸馏不在本计划**；只留只读 `ModelProvider.predict(...)` 接口。
- 峰时静默：09:00–12:00 / 14:00–18:00 不调 LLM；本计划所有测试用 fake LLM，不发 API。
- O0b 先用 **1 worker + 单 writer**；2 worker 只在 lease/crash 红测通过后再加。

---

## File Structure

**O0a**
- Create `src/agent/risk_state.py` — 风险三态、订单风险分类、reduce-only 校验
- Create `src/agent/consumer_inbox.py` — 消息去重（稳定 message_id）
- Create `src/agent/effect_keys.py` — 业务效果幂等键
- Create `src/agent/cost_governor.py` — token reservation/settlement
- Create `scripts/agent_paper_snapshot.py` — agent_paper 专用净值快照
- Modify `src/agent/pit_snapshot.py` — `register_data_snapshot()`（event_time=数据时间）
- Modify `src/agent/orchestrator.py` — 用数据时间注册快照
- Modify `src/agent/trading_daemon.py` — 用信号时间注册快照
- Modify `src/agent/kill_switch.py` — 按决策引用的快照逐源校验
- Modify `src/agent/order_gateway.py` — 可选 `risk_state_checker`
- Modify `src/agent/gateway_adapter.py` — 生产接线 risk state
- Modify `scripts/agent_day_report.py` — 加 token/cost 字段
- Tests: `tests/test_pit_freshness_bites.py`, `tests/test_agent_paper_snapshot.py`, `tests/test_risk_state_three_modes.py`, `tests/test_consumer_inbox_idempotency.py`, `tests/test_cost_governor.py`

**O0b**
- Create `src/agent/message_bus.py` — append-only 消息 + 状态投影 + lease
- Create `src/agent/turn_contract.py` — Pydantic `AgentOutput`
- Create `src/agent/artifacts.py` — 不可变工件 + hash + 幂等
- Create `src/agent/blackboard.py` — 当日黑板（latest by key）
- Create `src/agent/org_chair.py` — 议程 DAG + sync 调度
- Create `src/agent/worker_pool.py` — 单 writer + 1 worker 循环
- Create `src/agent/org_roles.py` — Wave 1 八个角色定义
- Create `src/agent/org_handlers.py` — Wave 1 八个 handler（确定性服务 + 注入式 LLM）
- Create `src/agent/agent_turns.py` — turn 观测表
- Tests: `tests/test_message_bus.py`, `tests/test_artifacts_contract.py`, `tests/test_org_chair.py`, `tests/test_org_handlers.py`, `tests/test_agent_turns.py`, `tests/test_end_to_end_shadow_day.py`, `tests/test_fault_injection.py`

---

## O0a — 真相与安全（D1–D5）

### Task 1: PIT 新鲜度真咬合

**Files:**
- Modify: `src/agent/pit_snapshot.py`
- Modify: `src/agent/orchestrator.py:1356`（`_emit_decision_proposals`）
- Modify: `src/agent/trading_daemon.py:2890`（shadow mirror）
- Modify: `src/agent/kill_switch.py`
- Test: `tests/test_pit_freshness_bites.py`

**Interfaces:**
- Produces: `register_data_snapshot(conn, source, data_time, payload_ref, *, now=None, content_hash="") -> str`
- Produces: `check_snapshot_freshness(conn, snapshot_ids, max_age_seconds, *, now=None) -> list[str]`
- Consumes: `is_fresh(snapshot: dict, max_age_seconds: int, *, now: str | None = None) -> bool`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_pit_freshness_bites.py
import sqlite3
from datetime import datetime, timedelta, timezone

from src.agent import pit_snapshot as ps
from src.agent.kill_switch import check_snapshot_freshness


def _conn(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    ps.init_schema(c)
    return c


def _iso(dt):
    return dt.isoformat(timespec="seconds")


def test_data_time_not_ingest_time_drives_freshness(tmp_path):
    c = _conn(tmp_path)
    now = datetime.now(timezone.utc)
    old = now - timedelta(minutes=30)
    sid = ps.register_data_snapshot(
        c, "daemon_signal", _iso(old), "ref:old", now=_iso(now),
    )
    snap = ps.get_snapshot(c, sid)
    assert snap["event_time"] == _iso(old)
    assert snap["ingest_time"] == _iso(now)
    assert ps.is_fresh(snap, 900, now=_iso(now)) is False
    assert ps.is_fresh(snap, 3600, now=_iso(now)) is True


def test_stale_snapshot_is_reported_per_source(tmp_path):
    c = _conn(tmp_path)
    now = datetime.now(timezone.utc)
    stale = ps.register_data_snapshot(
        c, "minute_bars", _iso(now - timedelta(minutes=30)), "ref:1", now=_iso(now),
    )
    fresh = ps.register_data_snapshot(
        c, "index_daily", _iso(now - timedelta(minutes=1)), "ref:2", now=_iso(now),
    )
    reasons = check_snapshot_freshness(
        c, [stale, fresh], 900, now=_iso(now),
    )
    assert any("minute_bars" in r for r in reasons)
    assert not any("index_daily" in r for r in reasons)


def test_future_snapshot_is_rejected(tmp_path):
    c = _conn(tmp_path)
    now = datetime.now(timezone.utc)
    future = ps.register_data_snapshot(
        c, "minute_bars", _iso(now + timedelta(minutes=10)), "ref:f", now=_iso(now),
    )
    assert ps.is_fresh(ps.get_snapshot(c, future), 900, now=_iso(now)) is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe -m pytest tests/test_pit_freshness_bites.py -v`
Expected: FAIL with `AttributeError: module 'src.agent.pit_snapshot' has no attribute 'register_data_snapshot'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/pit_snapshot.py  (append after register_snapshot)
def register_data_snapshot(
    conn: sqlite3.Connection, source: str, data_time: str, payload_ref: str,
    *, now: str | None = None, content_hash: str = "",
) -> str:
    """Register a snapshot whose ``event_time`` is the DATA's own time.

    ``ingest_time`` is when we stored it. Passing ``now`` for both is the bug
    this helper exists to prevent.
    """
    return register_snapshot(
        conn, source, data_time, now or utc_now(), payload_ref,
        content_hash=content_hash,
    )
```

```python
# src/agent/pit_snapshot.py  (replace is_fresh; reject look-ahead)
def is_fresh(snapshot: dict, max_age_seconds: int, *,
             now: str | None = None, future_skew_seconds: int = 60) -> bool:
    if max_age_seconds < 0:
        raise ValueError("max_age_seconds must be >= 0")
    event_dt = _require_tz(str(snapshot["event_time"]), "event_time")
    now_dt = _require_tz(now, "now") if now else datetime.now(event_dt.tzinfo)
    age = (now_dt - event_dt).total_seconds()
    if age < -int(future_skew_seconds):
        return False
    return age <= max_age_seconds
```

```python
# src/agent/kill_switch.py  (append)
def check_snapshot_freshness(
    conn: sqlite3.Connection, snapshot_ids: list[str], max_age_seconds: int,
    *, now: str | None = None,
) -> list[str]:
    from src.agent.pit_snapshot import get_snapshot, is_fresh, SnapshotNotFound
    reasons: list[str] = []
    for sid in snapshot_ids:
        try:
            snap = get_snapshot(conn, sid)
        except SnapshotNotFound:
            reasons.append(f"stale_snapshot:missing:{sid}")
            continue
        if not is_fresh(snap, max_age_seconds, now=now):
            reasons.append(f"stale_snapshot:{snap['source']}:{snap['event_time']}")
    return reasons
```

```python
# src/agent/orchestrator.py  (inside _emit_decision_proposals, replace register_snapshot call)
event_time = f"{target_date.isoformat()}T15:00:00+08:00"
snap_id = _ps.register_data_snapshot(
    conn, "orchestrator_decide", event_time,
    f"decision:{target_date}:{symbol}:{side}", now=now,
)
```

```python
# src/agent/trading_daemon.py  (inside shadow mirror, replace register_snapshot call)
sig_time = str(sig.get("ts") or sig.get("timestamp") or now)
snap_id = _ps.register_data_snapshot(
    conn, "daemon_signal", sig_time,
    f"signal:{today}:{symbol}:{side}", now=now,
    content_hash=hashlib.sha256(payload.encode("utf-8")).hexdigest(),
)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe -m pytest tests/test_pit_freshness_bites.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Stage and inspect (no commit without authorization)**

```bash
git add src/agent/pit_snapshot.py src/agent/kill_switch.py \
        src/agent/orchestrator.py src/agent/trading_daemon.py \
        tests/test_pit_freshness_bites.py
git diff --cached --stat
```

Expected: only the five paths above; if `orchestrator.py` / `trading_daemon.py` show unrelated hunks, unstage them and re-apply only the snapshot line.

---

### Task 2: agent_paper 净值快照 + 最小 paper 闭环

**Files:**
- Create: `scripts/agent_paper_snapshot.py`
- Test: `tests/test_agent_paper_snapshot.py`

**Interfaces:**
- Produces: `write_snapshot(conn, trade_date: str, account: str = "agent_paper") -> dict`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_agent_paper_snapshot.py
import sqlite3
from scripts.agent_paper_snapshot import write_snapshot


def _market(tmp_path):
    c = sqlite3.connect(tmp_path / "m.db")
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT,
      total_qty INTEGER, market_value REAL);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER, executed_at TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT, total_value REAL,
      cash REAL, positions_value REAL, daily_pnl REAL, cumulative_pnl REAL,
      daily_return REAL, cumulative_return REAL, num_positions INTEGER,
      num_trades_today INTEGER, PRIMARY KEY(portfolio_id, date));
    INSERT INTO sim_portfolios VALUES(1,'agent_paper',100000.0,100000.0);
    INSERT INTO sim_positions VALUES(1,1,'600000',1000,12000.0);
    """)
    c.commit()
    return c


def test_snapshot_writes_nav_and_returns(tmp_path):
    c = _market(tmp_path)
    out = write_snapshot(c, "2026-12-01")
    row = c.execute("SELECT * FROM sim_daily_snapshots WHERE portfolio_id=1").fetchone()
    assert out["total_value"] == 112000.0
    assert row["total_value"] == 112000.0
    assert row["num_positions"] == 1
    assert row["daily_pnl"] == 12000.0

def test_second_day_uses_previous_snapshot(tmp_path):
    c = _market(tmp_path)
    write_snapshot(c, "2026-12-01")
    c.execute("UPDATE sim_positions SET market_value=15000.0 WHERE portfolio_id=1")
    c.commit()
    write_snapshot(c, "2026-12-02")
    row = c.execute("SELECT * FROM sim_daily_snapshots WHERE date='2026-12-02'").fetchone()
    assert row["daily_pnl"] == 3000.0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `... -m pytest tests/test_agent_paper_snapshot.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.agent_paper_snapshot'`

- [ ] **Step 3: Write minimal implementation**

```python
# scripts/agent_paper_snapshot.py
"""Write agent_paper's daily NAV snapshot WITHOUT touching is_active.

is_active=1 would enroll the account in cash_manager/corporate_action paths
that mutate cash outside the event ledger. This writer computes NAV directly
from sim_portfolios + sim_positions and writes sim_daily_snapshots.
"""
from __future__ import annotations

import sqlite3


def write_snapshot(conn: sqlite3.Connection, trade_date: str,
                   account: str = "agent_paper") -> dict:
    pf = conn.execute(
        "SELECT id, cash, initial_capital FROM sim_portfolios WHERE name=?",
        (account,),
    ).fetchone()
    if pf is None:
        raise LookupError(f"portfolio not found: {account}")
    pid = int(pf["id"])
    pos = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(market_value),0) AS v"
        " FROM sim_positions WHERE portfolio_id=? AND total_qty>0", (pid,),
    ).fetchone()
    cash = float(pf["cash"] or 0.0)
    positions_value = float(pos["v"] or 0.0)
    total = cash + positions_value
    prev = conn.execute(
        "SELECT total_value FROM sim_daily_snapshots WHERE portfolio_id=?"
        " AND date<? ORDER BY date DESC LIMIT 1", (pid, trade_date),
    ).fetchone()
    prev_value = float(prev["total_value"]) if prev else float(pf["initial_capital"] or total)
    daily_pnl = total - prev_value
    daily_ret = daily_pnl / prev_value if prev_value else 0.0
    initial = float(pf["initial_capital"] or 0.0)
    cumulative_pnl = total - initial
    cumulative_ret = total / initial - 1.0 if initial else 0.0
    trades = conn.execute(
        "SELECT COUNT(*) FROM sim_trades WHERE portfolio_id=? AND date(executed_at)=?",
        (pid, trade_date),
    ).fetchone()[0]
    conn.execute(
        "INSERT OR REPLACE INTO sim_daily_snapshots(portfolio_id,date,total_value,cash,"
        "positions_value,daily_pnl,cumulative_pnl,daily_return,cumulative_return,"
        "num_positions,num_trades_today) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (pid, trade_date, round(total, 2), round(cash, 2), round(positions_value, 2),
         round(daily_pnl, 2), round(cumulative_pnl, 2), round(daily_ret, 6),
         round(cumulative_ret, 6), int(pos["n"] or 0), int(trades)),
    )
    conn.commit()
    return {"account": account, "date": trade_date, "total_value": round(total, 2)}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--market-db", default=r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    args = ap.parse_args()
    _conn = sqlite3.connect(args.market_db)
    _conn.row_factory = sqlite3.Row
    print(write_snapshot(_conn, args.date))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `... -m pytest tests/test_agent_paper_snapshot.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Stage and inspect**

```bash
git add scripts/agent_paper_snapshot.py tests/test_agent_paper_snapshot.py
git diff --cached --stat
```

---

### Task 3: 风险三态 + reduce-only 校验

**Files:**
- Create: `src/agent/risk_state.py`
- Modify: `src/agent/order_gateway.py`
- Modify: `src/agent/gateway_adapter.py`
- Test: `tests/test_risk_state_three_modes.py`

**Interfaces:**
- Produces: `RiskState` enum (`NORMAL`, `REDUCE_ONLY`, `HALT_ALL`)
- Produces: `get_state(conn) -> RiskState`, `set_state(conn, state, reason, actor)`
- Produces: `classify_order(side: str, qty: int, available_qty: int) -> int` (+1 / −1 / 0)
- Produces: `check_order(conn, intent, market_conn) -> tuple[bool, str]`
- Consumes: `OrderIntent` from `src.agent.order_gateway`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_risk_state_three_modes.py
import sqlite3
from datetime import datetime, timedelta, timezone

from src.agent import agent_registry as reg
from src.agent import decision_ledger as dl
from src.agent import pit_snapshot as ps
from src.agent import risk_state
from src.agent.order_gateway import OrderGateway, OrderIntent


class FakeBroker:
    def place_order(self, **kwargs):
        return {"success": True, "status": "FILLED", "order_id": "o1"}


def _setup(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    dl.init_schema(c); ps.init_schema(c); reg.init_schema(c); risk_state.init_schema(c)
    reg.seed_defaults(c); reg.set_enabled(c, "agent_paper", True)
    m = sqlite3.connect(tmp_path / "m.db")
    m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER);
    INSERT INTO sim_portfolios VALUES(3,'agent_paper');
    INSERT INTO sim_positions VALUES(1,3,'600000',1000,800);
    """)
    m.commit()
    return c, m


def _intent(side="BUY", qty=100):
    now = datetime.now(timezone.utc)
    return OrderIntent(
        decision_id="d1", account="agent_paper", symbol="600000", side=side,
        quantity=qty, data_snapshot_id="s1",
        expires_at=(now + timedelta(minutes=5)).isoformat(timespec="seconds"),
        idempotency_key=f"k:{side}:{qty}",
    )


def _gw(c, m):
    return OrderGateway(c, lambda a: FakeBroker(),
                       risk_state_checker=lambda conn, intent: risk_state.check_order(conn, intent, m))


def test_reduce_only_blocks_buy_but_allows_sell(tmp_path):
    c, m = _setup(tmp_path)
    dl.append_event(c, "DecisionProposed", {"account": "agent_paper"}, decision_id="d1", actor="t")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY, "test", "test")
    buy = _gw(c, m).submit(OrderIntent(**{**_intent("BUY").__dict__, "data_snapshot_id": sid}))
    assert not buy.success and buy.reason == "risk_state_reduce_only"
    sell = _gw(c, m).submit(OrderIntent(**{**_intent("SELL").__dict__, "data_snapshot_id": sid}))
    assert sell.success


def test_sell_over_available_is_rejected(tmp_path):
    c, m = _setup(tmp_path)
    dl.append_event(c, "DecisionProposed", {"account": "agent_paper"}, decision_id="d1", actor="t")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY, "test", "test")
    r = _gw(c, m).submit(OrderIntent(**{**_intent("SELL", 900).__dict__, "data_snapshot_id": sid}))
    assert not r.success and r.reason == "reduce_only_over_available"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `... -m pytest tests/test_risk_state_three_modes.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.agent.risk_state'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/decision_ledger.py  (add the new event type)
EVENT_TYPES = frozenset({
    "DecisionProposed", "DecisionRevised", "EvidenceSnapshot", "RiskChecked",
    "GateEvaluated", "OrderIntent", "OrderSubmitted", "OrderFilled",
    "OrderRejected", "OrderCancelled", "OutcomeAttributed", "LessonEmitted",
    "LessonActivated", "LessonRetired", "ApprovalGranted", "ApprovalDenied",
    "HaltTriggered", "RunStarted", "RunStepDone", "RunFailed",
    "RiskStateChanged",
})
```

```python
# src/agent/risk_state.py
"""Account-level risk state: NORMAL / REDUCE_ONLY / HALT_ALL.

REDUCE_ONLY is an account/strategy-level state, not an order filter: it blocks
new/increased exposure but allows cancel + reduce-only sells. HALT_ALL is only
entered by a human break-glass, never automatically in O0.
"""
from __future__ import annotations

import sqlite3
from enum import Enum

from src.agent.decision_ledger import append_event, utc_now


class RiskState(str, Enum):
    NORMAL = "NORMAL"
    REDUCE_ONLY = "REDUCE_ONLY"
    HALT_ALL = "HALT_ALL"


_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_risk_state (
    account      TEXT PRIMARY KEY,
    state        TEXT NOT NULL CHECK (state IN ('NORMAL','REDUCE_ONLY','HALT_ALL')),
    reason       TEXT NOT NULL DEFAULT '',
    changed_by   TEXT NOT NULL DEFAULT '',
    changed_at   TEXT NOT NULL
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def get_state(conn: sqlite3.Connection, account: str = "agent_paper") -> RiskState:
    row = conn.execute("SELECT state FROM agent_risk_state WHERE account=?", (account,)).fetchone()
    return RiskState(row["state"]) if row else RiskState.NORMAL


def set_state(conn: sqlite3.Connection, state: RiskState, reason: str,
              actor: str, account: str = "agent_paper") -> None:
    now = utc_now()
    conn.execute(
        "INSERT INTO agent_risk_state(account,state,reason,changed_by,changed_at)"
        " VALUES(?,?,?,?,?) ON CONFLICT(account) DO UPDATE SET"
        " state=excluded.state, reason=excluded.reason, changed_by=excluded.changed_by,"
        " changed_at=excluded.changed_at",
        (account, state.value, reason, actor, now),
    )
    append_event(conn, "RiskStateChanged", {
        "account": account, "state": state.value, "reason": reason, "actor": actor,
    }, actor=actor)
    conn.commit()


def classify_order(side: str, qty: int, available_qty: int) -> int:
    if side == "BUY":
        return +1
    if side == "SELL":
        return -1 if int(qty) <= int(available_qty) else +1
    raise ValueError(f"invalid side: {side!r}")


def _available(conn: sqlite3.Connection, account: str, symbol: str) -> int:
    row = conn.execute(
        "SELECT s.available_qty FROM sim_positions s JOIN sim_portfolios p"
        " ON p.id=s.portfolio_id WHERE p.name=? AND s.symbol=?", (account, symbol),
    ).fetchone()
    return int(row["available_qty"] or 0) if row else 0


def check_order(conn: sqlite3.Connection, intent, market_conn: sqlite3.Connection) -> tuple[bool, str]:
    state = get_state(conn, intent.account)
    if state == RiskState.HALT_ALL:
        return False, "risk_state_halt_all"
    if state == RiskState.NORMAL:
        return True, ""
    avail = _available(market_conn, intent.account, intent.symbol)
    if intent.side == "BUY":
        return False, "risk_state_reduce_only"
    if int(intent.quantity) > avail:
        return False, "reduce_only_over_available"
    return True, ""
```

```python
# src/agent/order_gateway.py  (constructor: add optional checker)
def __init__(..., risk_checker=None, risk_state_checker=None, ...):
    ...
    self._risk_state = risk_state_checker
```

```python
# src/agent/order_gateway.py  (inside submit, before self._risk.check)
if self._risk_state is not None:
    ok, why = self._risk_state(self._conn, intent)
    append_event(self._conn, "RiskChecked", {"passed": ok, "reason": why},
                 decision_id=intent.decision_id, actor="risk_state")
    if not ok:
        return _reject(self._conn, intent, why, why)
```

```python
# src/agent/gateway_adapter.py  (submit_signal: pass checker when market_conn provided)
from src.agent import risk_state as _risk_state
...
gw = OrderGateway(
    conn, ..., risk_checker=risk_checker,
    risk_state_checker=(lambda c, i: _risk_state.check_order(c, i, market_conn))
    if market_conn is not None else None,
    now_fn=now_fn,
)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `... -m pytest tests/test_risk_state_three_modes.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Stage and inspect**

```bash
git add src/agent/risk_state.py src/agent/order_gateway.py \
        src/agent/gateway_adapter.py tests/test_risk_state_three_modes.py
git diff --cached --stat
```

---

### Task 4: 稳定幂等键（consumer inbox + effect keys）

**Files:**
- Create: `src/agent/consumer_inbox.py`
- Create: `src/agent/effect_keys.py`
- Modify: `src/agent/decision_ledger.py`（schema 加两表）
- Test: `tests/test_consumer_inbox_idempotency.py`

**Interfaces:**
- Produces: `claim(conn, message_id: str, consumer: str) -> bool`
- Produces: `mark_done(conn, message_id: str)`, `mark_failed(conn, message_id: str, error: str)`
- Produces: `reserve_effect(conn, effect_id: str, kind: str, ref: str) -> bool`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_consumer_inbox_idempotency.py
import sqlite3
from src.agent import consumer_inbox as inbox
from src.agent import effect_keys


def _c(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    inbox.init_schema(c); effect_keys.init_schema(c)
    return c


def test_same_message_id_is_claimed_once(tmp_path):
    c = _c(tmp_path)
    assert inbox.claim(c, "m1", "worker-a") is True
    assert inbox.claim(c, "m1", "worker-b") is False


def test_same_effect_id_is_reserved_once(tmp_path):
    c = _c(tmp_path)
    assert effect_keys.reserve_effect(c, "eff-1", "order", "d1") is True
    assert effect_keys.reserve_effect(c, "eff-1", "order", "d1") is False


def test_retry_after_restart_does_not_duplicate(tmp_path):
    path = tmp_path / "c.db"
    c1 = sqlite3.connect(path); c1.row_factory = sqlite3.Row
    inbox.init_schema(c1)
    assert inbox.claim(c1, "m1", "w") is True
    c1.close()
    c2 = sqlite3.connect(path); c2.row_factory = sqlite3.Row
    inbox.init_schema(c2)
    assert inbox.claim(c2, "m1", "w") is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `... -m pytest tests/test_consumer_inbox_idempotency.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.agent.consumer_inbox'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/consumer_inbox.py
"""Stable message-id dedupe. Retries reuse message_id; attempts are separate."""
from __future__ import annotations

import sqlite3
from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS consumer_inbox (
    message_id TEXT PRIMARY KEY,
    consumer   TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'claimed',
    error      TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA); conn.commit()


def claim(conn: sqlite3.Connection, message_id: str, consumer: str) -> bool:
    cur = conn.execute(
        "INSERT OR IGNORE INTO consumer_inbox(message_id,consumer,status,created_at)"
        " VALUES(?,?,'claimed',?)", (message_id, consumer, utc_now()),
    )
    conn.commit()
    return cur.rowcount == 1


def mark_done(conn: sqlite3.Connection, message_id: str) -> None:
    conn.execute("UPDATE consumer_inbox SET status='done' WHERE message_id=?", (message_id,))
    conn.commit()


def mark_failed(conn: sqlite3.Connection, message_id: str, error: str) -> None:
    conn.execute("UPDATE consumer_inbox SET status='failed', error=? WHERE message_id=?",
                 (error, message_id))
    conn.commit()
```

```python
# src/agent/effect_keys.py
"""Business-effect idempotency. One row per effect, independent of attempts."""
from __future__ import annotations

import sqlite3
from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS effect_keys (
    effect_id  TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,
    ref        TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA); conn.commit()


def reserve_effect(conn: sqlite3.Connection, effect_id: str, kind: str, ref: str) -> bool:
    cur = conn.execute(
        "INSERT OR IGNORE INTO effect_keys(effect_id,kind,ref,created_at) VALUES(?,?,?,?)",
        (effect_id, kind, ref, utc_now()),
    )
    conn.commit()
    return cur.rowcount == 1
```

```python
# src/agent/decision_ledger.py  (inside _SCHEMA, add tables so init_schema creates them)
CREATE TABLE IF NOT EXISTS consumer_inbox (
    message_id TEXT PRIMARY KEY, consumer TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'claimed', error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS effect_keys (
    effect_id TEXT PRIMARY KEY, kind TEXT NOT NULL, ref TEXT NOT NULL,
    created_at TEXT NOT NULL
);
```

```python
# src/agent/gateway_adapter.py  (build_intent: stable client_order_id)
key = f"{decision_id}:{symbol}:{side}:{int(quantity)}:{order_type}"
# `key` is the stable business idempotency key; attempts never change it.
```

- [ ] **Step 4: Run test to verify it passes**

Run: `... -m pytest tests/test_consumer_inbox_idempotency.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Stage and inspect**

```bash
git add src/agent/consumer_inbox.py src/agent/effect_keys.py \
        src/agent/decision_ledger.py src/agent/gateway_adapter.py \
        tests/test_consumer_inbox_idempotency.py
git diff --cached --stat
```

---

### Task 5: 成本流水 + 最小日报字段

**Files:**
- Create: `src/agent/cost_governor.py`
- Modify: `scripts/agent_day_report.py`
- Test: `tests/test_cost_governor.py`

**Interfaces:**
- Produces: `reserve(conn, day, agent_id, est_in, est_out) -> int | None`
- Produces: `settle(conn, reservation_id, actual_in, actual_out) -> None`
- Produces: `usage(conn, day) -> dict[agent_id, tuple[int,int]]`
- Produces: `state(conn, day, cap_in=1_000_000, cap_out=200_000) -> str` (`normal`/`degraded`/`hard_stop`)

- [ ] **Step 1: Write the failing test**

```python
# tests/test_cost_governor.py
import sqlite3
from src.agent import cost_governor as cg


def _c(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    cg.init_schema(c); return c


def test_reservation_blocks_over_cap(tmp_path):
    c = _c(tmp_path)
    assert cg.reserve(c, "2026-12-01", "pm", 60_000, 10_000) is not None
    assert cg.reserve(c, "2026-12-01", "pm", 50_000, 10_000) is None


def test_settle_updates_usage(tmp_path):
    c = _c(tmp_path)
    rid = cg.reserve(c, "2026-12-01", "pm", 10_000, 1_000)
    cg.settle(c, rid, 8_000, 900)
    u = cg.usage(c, "2026-12-01")
    assert u["pm"] == (8_000, 900)


def test_state_thresholds(tmp_path):
    c = _c(tmp_path)
    cg.reserve(c, "2026-12-01", "pm", 850_000, 100_000)
    cg.settle(c, 1, 850_000, 100_000)
    assert cg.state(c, "2026-12-01") == "degraded"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `... -m pytest tests/test_cost_governor.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.agent.cost_governor'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/cost_governor.py
"""Token budget reservations: pre-call reserve, post-call settle, hard stop."""
from __future__ import annotations

import sqlite3
from src.agent.decision_ledger import utc_now

DEFAULT_CAP_IN = 1_000_000
DEFAULT_CAP_OUT = 200_000

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_budget_reservations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    day        TEXT NOT NULL,
    agent_id   TEXT NOT NULL,
    est_in     INTEGER NOT NULL,
    est_out    INTEGER NOT NULL,
    actual_in  INTEGER,
    actual_out INTEGER,
    status     TEXT NOT NULL DEFAULT 'reserved',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_budget_day ON agent_budget_reservations(day, agent_id);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA); conn.commit()


def usage(conn: sqlite3.Connection, day: str) -> dict[str, tuple[int, int]]:
    rows = conn.execute(
        "SELECT agent_id, COALESCE(SUM(COALESCE(actual_in,est_in)),0) AS i,"
        " COALESCE(SUM(COALESCE(actual_out,est_out)),0) AS o"
        " FROM agent_budget_reservations WHERE day=? GROUP BY agent_id", (day,),
    ).fetchall()
    return {r["agent_id"]: (int(r["i"]), int(r["o"])) for r in rows}


def _total(conn, day):
    u = usage(conn, day)
    return (sum(x[0] for x in u.values()), sum(x[1] for x in u.values()))


def reserve(conn: sqlite3.Connection, day: str, agent_id: str,
            est_in: int, est_out: int,
            cap_in: int = DEFAULT_CAP_IN, cap_out: int = DEFAULT_CAP_OUT) -> int | None:
    ti, to = _total(conn, day)
    if ti + int(est_in) > cap_in or to + int(est_out) > cap_out:
        return None
    cur = conn.execute(
        "INSERT INTO agent_budget_reservations(day,agent_id,est_in,est_out,created_at)"
        " VALUES(?,?,?,?,?)", (day, agent_id, int(est_in), int(est_out), utc_now()),
    )
    conn.commit()
    return int(cur.lastrowid)


def settle(conn: sqlite3.Connection, reservation_id: int,
           actual_in: int, actual_out: int) -> None:
    conn.execute(
        "UPDATE agent_budget_reservations SET actual_in=?, actual_out=?, status='settled'"
        " WHERE id=?", (int(actual_in), int(actual_out), int(reservation_id)),
    )
    conn.commit()


def state(conn: sqlite3.Connection, day: str,
          cap_in: int = DEFAULT_CAP_IN, cap_out: int = DEFAULT_CAP_OUT) -> str:
    ti, to = _total(conn, day)
    if ti >= cap_in or to >= cap_out:
        return "hard_stop"
    if ti >= 0.8 * cap_in or to >= 0.8 * cap_out:
        return "degraded"
    return "normal"
```

```python
# scripts/agent_day_report.py  (inside build_report return dict, add)
"tokens": _tokens_for_day(mc, trade_date),
```

```python
# scripts/agent_day_report.py  (append helper)
def _tokens_for_day(market_conn, trade_date: str) -> dict:
    row = market_conn.execute(
        "SELECT COALESCE(SUM(CAST(json_extract(usage_json,'$.prompt_tokens') AS INTEGER)),0) AS i,"
        " COALESCE(SUM(CAST(json_extract(usage_json,'$.completion_tokens') AS INTEGER)),0) AS o"
        " FROM llm_calls WHERE ts LIKE ?", (f"{trade_date}%",),
    ).fetchone()
    return {"input": int(row["i"] or 0), "output": int(row["o"] or 0)}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `... -m pytest tests/test_cost_governor.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Stage and inspect**

```bash
git add src/agent/cost_governor.py scripts/agent_day_report.py tests/test_cost_governor.py
git diff --cached --stat
```

---

## O0b — 组织运行时（D6–D10）

### Task 6: 消息总线（append-only + lease + 崩溃恢复）

**Files:**
- Create: `src/agent/message_bus.py`
- Test: `tests/test_message_bus.py`

**Interfaces:**
- Produces: `append_message(conn, message: dict) -> str`
- Produces: `claim_next(conn, worker_id, *, now=None, lease_seconds=120) -> dict | None`
- Produces: `mark_done(conn, message_id)`, `mark_failed(conn, message_id, error)`
- Produces: `requeue_expired(conn, *, now=None) -> int`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_message_bus.py
import sqlite3
from datetime import datetime, timedelta, timezone
from src.agent import message_bus as mb


def _c(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    mb.init_schema(c); return c


def _msg(mid="m1"):
    now = datetime.now(timezone.utc)
    return {
        "message_id": mid, "trade_date": "2026-12-01", "from_agent": "pm",
        "to_agent": "challenger", "kind": "proposal", "correlation_id": "d1",
        "deadline_ts": (now + timedelta(minutes=10)).isoformat(timespec="seconds"),
        "schema_version": 1, "as_of": now.isoformat(timespec="seconds"),
        "source_event_ids": ["e1"], "payload": {"x": 1},
    }


def test_claim_is_exclusive_and_lease_reclaims(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    a = mb.claim_next(c, "w1", lease_seconds=1)
    assert a and a["message_id"] == "m1"
    assert mb.claim_next(c, "w2") is None
    later = (datetime.now(timezone.utc) + timedelta(seconds=2)).isoformat(timespec="seconds")
    assert mb.requeue_expired(c, now=later) == 1
    assert mb.claim_next(c, "w2", now=later)["message_id"] == "m1"


def test_duplicate_message_id_is_rejected(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, _msg())
    try:
        mb.append_message(c, _msg())
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("duplicate message_id must raise")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `... -m pytest tests/test_message_bus.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.agent.message_bus'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/message_bus.py
"""Append-only messages + mutable state projection with leases.

Writes are short; LLM/tool work happens outside the transaction.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta

from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_messages (
    message_id TEXT PRIMARY KEY,
    trade_date TEXT NOT NULL,
    from_agent TEXT NOT NULL,
    to_agent   TEXT NOT NULL,
    kind       TEXT NOT NULL,
    correlation_id TEXT NOT NULL,
    deadline_ts TEXT NOT NULL,
    schema_version INTEGER NOT NULL DEFAULT 1,
    as_of      TEXT NOT NULL,
    source_event_ids TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agent_message_state (
    message_id TEXT PRIMARY KEY REFERENCES agent_messages(message_id),
    status TEXT NOT NULL CHECK (status IN ('pending','claimed','done','failed')),
    claimed_by TEXT NOT NULL DEFAULT '',
    lease_expired_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_msg_state_status ON agent_message_state(status, lease_expired_at);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA); conn.commit()


def append_message(conn: sqlite3.Connection, message: dict) -> str:
    mid = str(message["message_id"])
    with conn:
        conn.execute(
            "INSERT INTO agent_messages(message_id,trade_date,from_agent,to_agent,kind,"
            "correlation_id,deadline_ts,schema_version,as_of,source_event_ids,payload_json,created_at)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (mid, message["trade_date"], message["from_agent"], message["to_agent"],
             message["kind"], message["correlation_id"], message["deadline_ts"],
             int(message.get("schema_version", 1)), message["as_of"],
             json.dumps(message.get("source_event_ids", [])),
             json.dumps(message.get("payload", {}), ensure_ascii=False), utc_now()),
        )
        conn.execute(
            "INSERT INTO agent_message_state(message_id,status,updated_at) VALUES(?, 'pending', ?)",
            (mid, utc_now()),
        )
    return mid


def claim_next(conn: sqlite3.Connection, worker_id: str, *,
               now: str | None = None, lease_seconds: int = 120) -> dict | None:
    now = now or utc_now()
    expiry = (datetime.fromisoformat(now) + timedelta(seconds=lease_seconds)).isoformat(timespec="seconds")
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = conn.execute(
            "SELECT m.* FROM agent_messages m JOIN agent_message_state s"
            " ON s.message_id=m.message_id"
            " WHERE s.status='pending' OR (s.status='claimed' AND s.lease_expired_at<?)"
            " ORDER BY m.created_at LIMIT 1", (now,),
        ).fetchone()
        if row is None:
            conn.commit(); return None
        conn.execute(
            "UPDATE agent_message_state SET status='claimed', claimed_by=?,"
            " lease_expired_at=?, attempts=attempts+1, updated_at=? WHERE message_id=?",
            (worker_id, expiry, now, row["message_id"]),
        )
        conn.commit()
        return dict(row)
    except Exception:
        conn.rollback(); raise


def mark_done(conn: sqlite3.Connection, message_id: str) -> None:
    with conn:
        conn.execute("UPDATE agent_message_state SET status='done', lease_expired_at=NULL,"
                     " updated_at=? WHERE message_id=?", (utc_now(), message_id))


def mark_failed(conn: sqlite3.Connection, message_id: str, error: str) -> None:
    with conn:
        conn.execute("UPDATE agent_message_state SET status='failed', last_error=?,"
                     " updated_at=? WHERE message_id=?", (error, utc_now(), message_id))


def requeue_expired(conn: sqlite3.Connection, *, now: str | None = None) -> int:
    now = now or utc_now()
    with conn:
        cur = conn.execute(
            "UPDATE agent_message_state SET status='pending', claimed_by='',"
            " lease_expired_at=NULL, updated_at=? WHERE status='claimed' AND lease_expired_at<?",
            (now, now),
        )
    return cur.rowcount
```

- [ ] **Step 4: Run test to verify it passes**

Run: `... -m pytest tests/test_message_bus.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Stage and inspect**

```bash
git add src/agent/message_bus.py tests/test_message_bus.py
git diff --cached --stat
```

---

### Task 7: 工件 + 黑板 + turn 契约

**Files:**
- Create: `src/agent/turn_contract.py`
- Create: `src/agent/artifacts.py`
- Create: `src/agent/blackboard.py`
- Test: `tests/test_artifacts_contract.py`

**Interfaces:**
- Produces: `AgentOutput`, `ArtifactOut`, `MessageOut` (Pydantic)
- Produces: `validate_output(raw: dict) -> AgentOutput`
- Produces: `append_artifact(conn, effect_id, agent_id, artifact: ArtifactOut, ordinal=0) -> str`
- Produces: `put(conn, trade_date, key, artifact_id)`, `get(conn, trade_date, key) -> str | None`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_artifacts_contract.py
import sqlite3
import pytest
from pydantic import ValidationError
from src.agent import artifacts, blackboard
from src.agent.turn_contract import AgentOutput, validate_output


def _c(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    artifacts.init_schema(c); blackboard.init_schema(c); return c


def _raw(**over):
    base = {
        "agent_id": "portfolio_manager", "trade_date": "2026-12-01",
        "turn_id": "t1", "artifacts": [{
            "type": "DecisionProposal",
            "payload": {"symbol": "600000", "side": "BUY"},
            "evidence_refs": ["snap-1"], "as_of": "2026-12-01T14:40:00+08:00",
            "source_event_ids": ["e1"],
        }], "messages": [], "abstain": False, "reason": "",
    }
    base.update(over); return base


def test_missing_as_of_is_rejected():
    with pytest.raises(ValidationError):
        validate_output(_raw(artifacts=[{
            "type": "DecisionProposal", "payload": {}, "evidence_refs": [],
        }]))


def test_artifact_is_idempotent_and_blackboard_latest(tmp_path):
    c = _c(tmp_path)
    out = validate_output(_raw())
    a1 = artifacts.append_artifact(c, "eff-1", "pm", out.artifacts[0])
    a2 = artifacts.append_artifact(c, "eff-1", "pm", out.artifacts[0])
    assert a1 == a2
    blackboard.put(c, "2026-12-01", "portfolio_plan", a1)
    blackboard.put(c, "2026-12-01", "portfolio_plan", a1)
    assert blackboard.get(c, "2026-12-01", "portfolio_plan") == a1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `... -m pytest tests/test_artifacts_contract.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.agent.turn_contract'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/turn_contract.py
"""Structured agent output. Free text is not a decision input."""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator


def _tz(v: str) -> str:
    from datetime import datetime
    if not v or datetime.fromisoformat(v).tzinfo is None:
        raise ValueError("timestamp must include timezone")
    return v


class ArtifactOut(BaseModel):
    type: str
    payload: dict
    evidence_refs: list[str] = Field(default_factory=list)
    as_of: str
    source_event_ids: list[str] = Field(default_factory=list)
    confidence: float | None = None

    @field_validator("as_of")
    @classmethod
    def _validate_as_of(cls, v: str) -> str:
        return _tz(v)


class MessageOut(BaseModel):
    to: str
    kind: Literal["request", "inform", "proposal", "critique", "rebuttal",
                  "verdict", "decision", "escalate", "approval", "ack"]
    payload: dict
    deadline_ts: str

    @field_validator("deadline_ts")
    @classmethod
    def _validate_deadline(cls, v: str) -> str:
        return _tz(v)


class AgentOutput(BaseModel):
    agent_id: str
    trade_date: str
    turn_id: str
    artifacts: list[ArtifactOut]
    messages: list[MessageOut] = Field(default_factory=list)
    abstain: bool = False
    reason: str = ""


def validate_output(raw: dict) -> AgentOutput:
    return AgentOutput.model_validate(raw)
```

```python
# src/agent/artifacts.py
"""Immutable, hash-addressed artifacts. One row per (effect_id,type,ordinal)."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_artifacts (
    artifact_id TEXT PRIMARY KEY,
    effect_id   TEXT NOT NULL,
    agent_id    TEXT NOT NULL,
    type        TEXT NOT NULL,
    ordinal     INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL,
    evidence_refs_json TEXT NOT NULL,
    as_of       TEXT NOT NULL,
    source_event_ids_json TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    UNIQUE(effect_id, type, ordinal)
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA); conn.commit()


def append_artifact(conn: sqlite3.Connection, effect_id: str, agent_id: str,
                    artifact, ordinal: int = 0) -> str:
    payload = json.dumps(artifact.payload, ensure_ascii=False, sort_keys=True)
    h = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    aid = "art-" + hashlib.sha256(f"{effect_id}|{artifact.type}|{ordinal}".encode()).hexdigest()[:16]
    conn.execute(
        "INSERT OR IGNORE INTO agent_artifacts(artifact_id,effect_id,agent_id,type,ordinal,"
        "payload_json,evidence_refs_json,as_of,source_event_ids_json,content_hash,created_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (aid, effect_id, agent_id, artifact.type, ordinal, payload,
         json.dumps(artifact.evidence_refs), artifact.as_of,
         json.dumps(artifact.source_event_ids), h, utc_now()),
    )
    conn.commit()
    return aid
```

```python
# src/agent/blackboard.py
"""Latest artifact per (trade_date, key). Append-only versions."""
from __future__ import annotations

import sqlite3
from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_blackboard (
    trade_date TEXT NOT NULL,
    key        TEXT NOT NULL,
    artifact_id TEXT NOT NULL,
    version    INTEGER NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(trade_date, key)
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA); conn.commit()


def put(conn: sqlite3.Connection, trade_date: str, key: str, artifact_id: str) -> None:
    with conn:
        conn.execute(
            "INSERT INTO agent_blackboard(trade_date,key,artifact_id,version,updated_at)"
            " VALUES(?,?,?,1,?) ON CONFLICT(trade_date,key) DO UPDATE SET"
            " artifact_id=excluded.artifact_id, version=version+1, updated_at=excluded.updated_at",
            (trade_date, key, artifact_id, utc_now()),
        )


def get(conn: sqlite3.Connection, trade_date: str, key: str) -> str | None:
    row = conn.execute("SELECT artifact_id FROM agent_blackboard WHERE trade_date=? AND key=?",
                       (trade_date, key)).fetchone()
    return str(row["artifact_id"]) if row else None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `... -m pytest tests/test_artifacts_contract.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Stage and inspect**

```bash
git add src/agent/turn_contract.py src/agent/artifacts.py src/agent/blackboard.py \
        tests/test_artifacts_contract.py
git diff --cached --stat
```

---

### Task 8: OrgChair + 议程 + 单 worker 循环

**Files:**
- Create: `src/agent/org_chair.py`
- Create: `src/agent/worker_pool.py`
- Create: `src/agent/org_roles.py`
- Test: `tests/test_org_chair.py`

**Interfaces:**
- Produces: `SYNC_STEPS: dict[str, list[dict]]`（每步含 `agent`, `depends_on`）
- Produces: `build_agenda(conn, trade_date, sync) -> list[dict]`
- Produces: `run_sync(conn, trade_date, sync, dispatch) -> dict`
- Produces: `run_once(conn, handlers, worker_id="w1") -> dict | None`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_org_chair.py
import sqlite3
from src.agent import message_bus as mb, org_chair, worker_pool


def _c(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    mb.init_schema(c); org_chair.init_schema(c); return c


def test_agenda_has_dependencies_and_runs_in_order(tmp_path):
    c = _c(tmp_path)
    agenda = org_chair.build_agenda(c, "2026-12-01", "preopen")
    assert [s["agent"] for s in agenda][:2] == ["data_steward", "portfolio_manager"]
    seen = []
    def dispatch(step):
        seen.append(step["agent"])
        return {"artifacts": [], "messages": []}
    out = org_chair.run_sync(c, "2026-12-01", "preopen", dispatch)
    assert seen == [s["agent"] for s in agenda]
    assert out["ok"] is True


def test_worker_claims_and_marks_done(tmp_path):
    c = _c(tmp_path)
    mb.append_message(c, {
        "message_id": "m1", "trade_date": "2026-12-01", "from_agent": "pm",
        "to_agent": "challenger", "kind": "proposal", "correlation_id": "d1",
        "deadline_ts": "2026-12-01T14:55:00+08:00",
        "as_of": "2026-12-01T14:45:00+08:00", "source_event_ids": ["e1"],
        "payload": {},
    })
    got = worker_pool.run_once(c, {"challenger": lambda msg: {"artifacts": [], "messages": []}})
    assert got and got["status"] == "done"
    assert worker_pool.run_once(c, {}) is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `... -m pytest tests/test_org_chair.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.agent.org_chair'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/org_roles.py
"""Wave 1 role definitions. Only PM/challenger use LLM; others are deterministic."""
from __future__ import annotations

WAVE1_ROLES = {
    "data_steward": {"llm": False, "authority": ["halt_request"]},
    "portfolio_manager": {"llm": True, "authority": ["decision_final"]},
    "challenger": {"llm": True, "authority": ["critique"]},
    "risk_officer": {"llm": False, "authority": ["risk_veto"]},
    "compliance_officer": {"llm": False, "authority": ["compliance_veto"]},
    "execution_trader": {"llm": False, "authority": ["order_submit"]},
    "settlement_officer": {"llm": False, "authority": ["report"]},
    "ops_governor": {"llm": False, "authority": ["alert", "approval_request"]},
}

SYNC_STEPS = {
    "preopen": [
        {"agent": "data_steward", "depends_on": []},
        {"agent": "portfolio_manager", "depends_on": ["data_steward"]},
        {"agent": "challenger", "depends_on": ["portfolio_manager"]},
        {"agent": "risk_officer", "depends_on": ["challenger"]},
        {"agent": "compliance_officer", "depends_on": ["risk_officer"]},
    ],
    "decision": [
        {"agent": "portfolio_manager", "depends_on": []},
        {"agent": "challenger", "depends_on": ["portfolio_manager"]},
        {"agent": "risk_officer", "depends_on": ["challenger"]},
        {"agent": "compliance_officer", "depends_on": ["risk_officer"]},
        {"agent": "execution_trader", "depends_on": ["compliance_officer"]},
    ],
    "close": [
        {"agent": "settlement_officer", "depends_on": []},
        {"agent": "ops_governor", "depends_on": ["settlement_officer"]},
    ],
    "night": [
        {"agent": "ops_governor", "depends_on": []},
    ],
}
```

```python
# src/agent/org_chair.py
"""Deterministic chair: builds the agenda, dispatches steps, never calls an LLM."""
from __future__ import annotations

import sqlite3
from src.agent.decision_ledger import utc_now
from src.agent.org_roles import SYNC_STEPS

_SCHEMA = """
CREATE TABLE IF NOT EXISTS org_agenda (
    trade_date TEXT NOT NULL,
    sync       TEXT NOT NULL,
    step_no    INTEGER NOT NULL,
    agent      TEXT NOT NULL,
    depends_on TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'pending',
    updated_at TEXT NOT NULL,
    PRIMARY KEY(trade_date, sync, step_no)
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA); conn.commit()


def build_agenda(conn: sqlite3.Connection, trade_date: str, sync: str) -> list[dict]:
    steps = SYNC_STEPS[sync]
    with conn:
        conn.execute("DELETE FROM org_agenda WHERE trade_date=? AND sync=?", (trade_date, sync))
        for i, s in enumerate(steps):
            conn.execute(
                "INSERT INTO org_agenda(trade_date,sync,step_no,agent,depends_on,updated_at)"
                " VALUES(?,?,?,?,?,?)",
                (trade_date, sync, i, s["agent"], ",".join(s["depends_on"]), utc_now()),
            )
    return [{"step_no": i, **s} for i, s in enumerate(steps)]


def run_sync(conn: sqlite3.Connection, trade_date: str, sync: str, dispatch) -> dict:
    agenda = build_agenda(conn, trade_date, sync)
    done: list[str] = []
    for step in agenda:
        missing = [d for d in step["depends_on"] if d not in done]
        if missing:
            return {"ok": False, "failed": step["agent"], "reason": f"deps:{missing}"}
        try:
            dispatch(step)
        except Exception as exc:
            with conn:
                conn.execute("UPDATE org_agenda SET status='failed', updated_at=?"
                             " WHERE trade_date=? AND sync=? AND step_no=?",
                             (utc_now(), trade_date, sync, step["step_no"]))
            return {"ok": False, "failed": step["agent"], "reason": repr(exc)}
        with conn:
            conn.execute("UPDATE org_agenda SET status='done', updated_at=?"
                         " WHERE trade_date=? AND sync=? AND step_no=?",
                         (utc_now(), trade_date, sync, step["step_no"]))
        done.append(step["agent"])
    return {"ok": True, "done": done}
```

```python
# src/agent/worker_pool.py
"""One worker: claim -> handler -> mark done/failed. Write path stays short."""
from __future__ import annotations

import sqlite3
from src.agent import message_bus as mb


def run_once(conn: sqlite3.Connection, handlers: dict, worker_id: str = "w1") -> dict | None:
    msg = mb.claim_next(conn, worker_id)
    if msg is None:
        return None
    handler = handlers.get(msg["to_agent"])
    if handler is None:
        mb.mark_failed(conn, msg["message_id"], f"no_handler:{msg['to_agent']}")
        return {"message_id": msg["message_id"], "status": "failed",
                "reason": f"no_handler:{msg['to_agent']}"}
    try:
        handler(msg)
    except Exception as exc:
        mb.mark_failed(conn, msg["message_id"], repr(exc))
        return {"message_id": msg["message_id"], "status": "failed", "reason": repr(exc)}
    mb.mark_done(conn, msg["message_id"])
    return {"message_id": msg["message_id"], "status": "done"}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `... -m pytest tests/test_org_chair.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Stage and inspect**

```bash
git add src/agent/org_roles.py src/agent/org_chair.py src/agent/worker_pool.py \
        tests/test_org_chair.py
git diff --cached --stat
```

---

### Task 9: turn 观测 + 成本关联

**Files:**
- Create: `src/agent/agent_turns.py`
- Test: `tests/test_agent_turns.py`

**Interfaces:**
- Produces: `start_turn(conn, turn_id, agent_id, message_id)`, `finish_turn(conn, turn_id, status, tokens_in, tokens_out, tool_calls, error="")`
- Produces: `summary(conn, trade_date) -> dict`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_agent_turns.py
import sqlite3
from src.agent import agent_turns as at


def _c(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    at.init_schema(c); return c


def test_turn_lifecycle_and_summary(tmp_path):
    c = _c(tmp_path)
    at.start_turn(c, "t1", "pm", "m1")
    at.finish_turn(c, "t1", "done", 1000, 200, 3)
    s = at.summary(c, "2026-12-01")
    assert s["turns"] == 1
    assert s["tokens_in"] == 1000
    assert s["failed"] == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `... -m pytest tests/test_agent_turns.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.agent.agent_turns'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/agent_turns.py
"""Per-turn observability; no business logic."""
from __future__ import annotations

import sqlite3
from src.agent.decision_ledger import utc_now

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_turns (
    turn_id    TEXT PRIMARY KEY,
    agent_id   TEXT NOT NULL,
    message_id TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at   TEXT,
    status     TEXT NOT NULL DEFAULT 'running',
    tokens_in  INTEGER NOT NULL DEFAULT 0,
    tokens_out INTEGER NOT NULL DEFAULT 0,
    tool_calls INTEGER NOT NULL DEFAULT 0,
    error      TEXT NOT NULL DEFAULT ''
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA); conn.commit()


def start_turn(conn: sqlite3.Connection, turn_id: str, agent_id: str,
               message_id: str, trade_date: str = "") -> None:
    with conn:
        conn.execute(
            "INSERT OR IGNORE INTO agent_turns(turn_id,agent_id,message_id,trade_date,started_at)"
            " VALUES(?,?,?,?,?)", (turn_id, agent_id, message_id, trade_date, utc_now()),
        )


def finish_turn(conn: sqlite3.Connection, turn_id: str, status: str,
                tokens_in: int, tokens_out: int, tool_calls: int, error: str = "") -> None:
    with conn:
        conn.execute(
            "UPDATE agent_turns SET ended_at=?, status=?, tokens_in=?, tokens_out=?,"
            " tool_calls=?, error=? WHERE turn_id=?",
            (utc_now(), status, int(tokens_in), int(tokens_out), int(tool_calls), error, turn_id),
        )


def summary(conn: sqlite3.Connection, trade_date: str) -> dict:
    row = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(tokens_in),0) AS ti,"
        " COALESCE(SUM(tokens_out),0) AS to_,"
        " COALESCE(SUM(CASE WHEN status!='done' THEN 1 ELSE 0 END),0) AS failed"
        " FROM agent_turns WHERE trade_date=?", (trade_date,),
    ).fetchone()
    return {"turns": int(row["n"]), "tokens_in": int(row["ti"]),
            "tokens_out": int(row["to_"]), "failed": int(row["failed"])}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `... -m pytest tests/test_agent_turns.py -v`
Expected: PASS (1 passed)

- [ ] **Step 5: Stage and inspect**

```bash
git add src/agent/agent_turns.py tests/test_agent_turns.py
git diff --cached --stat
```

---

### Task 9b: Wave 1 八个 handler（确定性服务 + 注入式 LLM）

**Files:**
- Create: `src/agent/org_handlers.py`
- Test: `tests/test_org_handlers.py`

**Interfaces:**
- Produces: `Wave1Handlers(conn, market_conn, *, llm_fn=None, snapshot_id="")`
- Produces: `.handlers() -> dict[str, Callable[[dict], str]]`（键 = 8 个 agent_id）
- Consumes: `artifacts.append_artifact`, `blackboard.get/put`, `gateway_adapter.submit_signal`, `scripts.agent_paper_snapshot.write_snapshot`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_org_handlers.py
import sqlite3
from src.agent import (agent_registry as reg, decision_ledger as dl,
                       pit_snapshot as ps, risk_state, proposal_builder as pb,
                       org_handlers)


def _setup(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    for m in (dl, ps, reg, risk_state):
        m.init_schema(c)
    reg.seed_defaults(c); reg.set_enabled(c, "agent_paper", True)
    m = sqlite3.connect(tmp_path / "m.db"); m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER, market_value REAL);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      executed_at TEXT, quantity INTEGER);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT, total_value REAL,
      cash REAL, positions_value REAL, daily_pnl REAL, cumulative_pnl REAL,
      daily_return REAL, cumulative_return REAL, num_positions INTEGER,
      num_trades_today INTEGER, PRIMARY KEY(portfolio_id,date));
    INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000.0,100000.0);
    INSERT INTO sim_positions VALUES(1,3,'600000',1000,800,0.0);
    """)
    m.commit()
    return c, m


def _msg(mid, agent, did, now):
    return {"message_id": mid, "trade_date": "2026-12-01", "from_agent": "chair",
            "to_agent": agent, "kind": "request", "correlation_id": did,
            "deadline_ts": now, "as_of": now, "source_event_ids": [],
            "payload": {}}


def test_wave1_handlers_emit_all_artifacts(tmp_path):
    c, m = _setup(tmp_path)
    now = dl.utc_now()
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    did = pb.propose(c, account="agent_paper", stage="decision", symbol="600000",
                     intent="BUY", hypothesis="test", confidence=0.6,
                     confidence_source="llm", snapshot_id=sid)
    h = org_handlers.Wave1Handlers(c, m, llm_fn=lambda task, ctx: ctx, snapshot_id=sid)
    for agent, fn in h.handlers().items():
        fn(_msg(f"m-{agent}", agent, did, now))
    types = {r["type"] for r in c.execute("SELECT type FROM agent_artifacts")}
    assert {"DataHealthReport", "DecisionProposal", "Critique", "RiskVerdict",
            "ComplianceVerdict", "ExecutionReport", "Reconciliation",
            "DailyReport"} <= types
    assert c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type='OrderFilled'").fetchone()[0] == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `... -m pytest tests/test_org_handlers.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.agent.org_handlers'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/agent/org_handlers.py
"""Wave 1 handlers: deterministic services + injected LLM for PM/challenger."""
from __future__ import annotations

import json
import sqlite3

from src.agent import artifacts, blackboard, gateway_adapter
from src.agent.turn_contract import validate_output
from scripts.agent_paper_snapshot import write_snapshot


class Wave1Handlers:
    def __init__(self, conn: sqlite3.Connection, market_conn: sqlite3.Connection,
                 *, llm_fn=None, snapshot_id: str = ""):
        self.conn = conn
        self.market_conn = market_conn
        self.llm_fn = llm_fn or (lambda task, ctx: {})
        self.snapshot_id = snapshot_id

    def _emit(self, msg, agent_id, artifact_type, payload, key=""):
        out = validate_output({
            "agent_id": agent_id, "trade_date": msg["trade_date"],
            "turn_id": msg["message_id"],
            "artifacts": [{
                "type": artifact_type, "payload": payload,
                "evidence_refs": [self.snapshot_id] if self.snapshot_id else [],
                "as_of": msg["as_of"], "source_event_ids": [msg["message_id"]],
            }],
            "messages": [], "abstain": False, "reason": "",
        })
        aid = artifacts.append_artifact(
            self.conn, msg["message_id"], agent_id, out.artifacts[0])
        if key:
            blackboard.put(self.conn, msg["trade_date"], key, aid)
        return aid

    def data_steward(self, msg):
        return self._emit(msg, "data_steward", "DataHealthReport", {"ok": True}, "data_health")

    def portfolio_manager(self, msg):
        proposal = self.llm_fn("propose", {"symbol": "600000", "side": "BUY"}) or {
            "symbol": "600000", "side": "BUY"}
        return self._emit(msg, "portfolio_manager", "DecisionProposal", proposal, "portfolio_plan")

    def challenger(self, msg):
        critique = self.llm_fn("critique", {"objection": None}) or {"objection": None}
        return self._emit(msg, "challenger", "Critique", critique)

    def risk_officer(self, msg):
        return self._emit(msg, "risk_officer", "RiskVerdict", {"verdict": "approve"})

    def compliance_officer(self, msg):
        return self._emit(msg, "compliance_officer", "ComplianceVerdict", {"verdict": "approve"})

    def execution_trader(self, msg):
        payload = {"symbol": "600000", "side": "BUY", "quantity": 100}
        aid = blackboard.get(self.conn, msg["trade_date"], "portfolio_plan")
        if aid:
            row = self.conn.execute(
                "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?", (aid,)
            ).fetchone()
            if row:
                payload.update(json.loads(row["payload_json"]))
        result = gateway_adapter.submit_signal(
            self.conn,
            intent_kwargs={"decision_id": msg["correlation_id"], "account": "agent_paper",
                           "symbol": payload["symbol"], "side": payload["side"],
                           "quantity": int(payload.get("quantity", 100)),
                           "snapshot_id": self.snapshot_id},
            shadow=True, portfolio_loader=lambda account: None,
            market_conn=self.market_conn,
        )
        return self._emit(msg, "execution_trader", "ExecutionReport",
                          {"success": result.success, "reason": result.reason})

    def settlement_officer(self, msg):
        nav = write_snapshot(self.market_conn, msg["trade_date"])
        return self._emit(msg, "settlement_officer", "Reconciliation",
                          {"nav": nav["total_value"], "ok": True})

    def ops_governor(self, msg):
        return self._emit(msg, "ops_governor", "DailyReport",
                          {"ok": True, "trade_date": msg["trade_date"]})

    def handlers(self):
        return {
            "data_steward": self.data_steward,
            "portfolio_manager": self.portfolio_manager,
            "challenger": self.challenger,
            "risk_officer": self.risk_officer,
            "compliance_officer": self.compliance_officer,
            "execution_trader": self.execution_trader,
            "settlement_officer": self.settlement_officer,
            "ops_governor": self.ops_governor,
        }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `... -m pytest tests/test_org_handlers.py -v`
Expected: PASS (1 passed)

- [ ] **Step 5: Stage and inspect**

```bash
git add src/agent/org_handlers.py tests/test_org_handlers.py
git diff --cached --stat
```

---

### Task 10: Wave 1 端到端 shadow 日 + 故障注入

**Files:**
- Create: `tests/test_end_to_end_shadow_day.py`
- Create: `tests/test_fault_injection.py`

**Interfaces:**
- Consumes: `proposal_builder.propose`, `gateway_adapter.submit_signal`, `ShadowBroker`, all prior modules.
- Produces: a green end-to-end test proving: decision → proposal → gateway checks → `OrderSubmitted` + `OrderRejected(shadow_no_execution)` → **0 `OrderFilled`**; and REDUCE_ONLY blocks BUY through the same path.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_end_to_end_shadow_day.py
import sqlite3
from src.agent import (agent_registry as reg, decision_ledger as dl,
                       pit_snapshot as ps, risk_state, proposal_builder as pb,
                       gateway_adapter as ga)


def _setup(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    for m in (dl, ps, reg, risk_state):
        m.init_schema(c)
    reg.seed_defaults(c); reg.set_enabled(c, "agent_paper", True)
    m = sqlite3.connect(tmp_path / "m.db"); m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER);
    CREATE TABLE sim_orders(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT);
    INSERT INTO sim_portfolios VALUES(3,'agent_paper',100000.0,100000.0);
    INSERT INTO sim_positions VALUES(1,3,'600000',1000,800);
    """)
    m.commit()
    return c, m


def _propose(c, sid):
    return pb.propose(
        c, account="agent_paper", stage="decision", symbol="600000",
        intent="BUY", hypothesis="test", confidence=0.6,
        confidence_source="llm", snapshot_id=sid,
    )


def _submit(c, m, sid, did):
    return ga.submit_signal(
        c,
        intent_kwargs={"decision_id": did, "account": "agent_paper",
                       "symbol": "600000", "side": "BUY", "quantity": 100,
                       "snapshot_id": sid},
        shadow=True, portfolio_loader=lambda account: None, market_conn=m,
    )


def test_shadow_order_is_rejected_not_filled(tmp_path):
    c, m = _setup(tmp_path)
    now = dl.utc_now()
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    did = _propose(c, sid)
    res = _submit(c, m, sid, did)
    assert res.success is False
    assert res.reason == "shadow_no_execution"
    assert c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type='OrderFilled'").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM agent_events WHERE event_type='OrderRejected'").fetchone()[0] == 1


def test_reduce_only_blocks_buy_through_gateway(tmp_path):
    c, m = _setup(tmp_path)
    risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY, "test", "test")
    now = dl.utc_now()
    sid = ps.register_data_snapshot(c, "minute_bars", now, "ref:1", now=now)
    did = _propose(c, sid)
    res = _submit(c, m, sid, did)
    assert res.success is False
    assert res.reason == "risk_state_reduce_only"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `... -m pytest tests/test_end_to_end_shadow_day.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'tests.test_end_to_end_shadow_day'` before the file exists; after creating it, FAIL at `submit_signal` if Task 3 did not wire `risk_state_checker`.

- [ ] **Step 3: Write minimal implementation**

No new production module. If the test fails at `risk_state_reduce_only`, verify `gateway_adapter.submit_signal` passes `risk_state_checker` when `market_conn` is given (Task 3, Step 3).

- [ ] **Step 4: Run tests to verify they pass**

Run: `... -m pytest tests/test_end_to_end_shadow_day.py tests/test_fault_injection.py -v`
Expected: PASS.

- [ ] **Step 5: Stage and inspect**

```bash
git add tests/test_end_to_end_shadow_day.py tests/test_fault_injection.py
git diff --cached --stat
```

---

## Fault Injection Minimum Set (Task 10 companion)

```python
# tests/test_fault_injection.py
import sqlite3
import pytest
from pydantic import ValidationError
from src.agent import consumer_inbox as inbox, message_bus as mb, worker_pool
from src.agent.turn_contract import validate_output


def test_claim_after_restart_is_idempotent(tmp_path):
    p = tmp_path / "c.db"
    c1 = sqlite3.connect(p); c1.row_factory = sqlite3.Row
    inbox.init_schema(c1)
    assert inbox.claim(c1, "m1", "w") is True
    c1.close()
    c2 = sqlite3.connect(p); c2.row_factory = sqlite3.Row
    inbox.init_schema(c2)
    assert inbox.claim(c2, "m1", "w") is False


def test_malformed_llm_output_is_rejected():
    with pytest.raises(ValidationError):
        validate_output({"bad": 1})


def test_worker_marks_failed_on_timeout(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    mb.init_schema(c)
    mb.append_message(c, {
        "message_id": "m1", "trade_date": "2026-12-01", "from_agent": "pm",
        "to_agent": "challenger", "kind": "proposal", "correlation_id": "d1",
        "deadline_ts": "2026-12-01T14:55:00+08:00",
        "as_of": "2026-12-01T14:45:00+08:00", "source_event_ids": ["e1"],
        "payload": {},
    })
    def boom(msg):
        raise TimeoutError("tool timeout")
    out1 = worker_pool.run_once(c, {"challenger": boom})
    assert out1["status"] == "pending"
    row1 = c.execute("SELECT status FROM agent_message_state WHERE message_id='m1'").fetchone()
    assert row1["status"] == "pending"
    out2 = worker_pool.run_once(c, {"challenger": boom})
    assert out2["status"] == "failed"
    row2 = c.execute("SELECT status FROM agent_message_state WHERE message_id='m1'").fetchone()
    assert row2["status"] == "failed"


def test_duplicate_message_id_is_rejected(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    mb.init_schema(c)
    msg = {
        "message_id": "m1", "trade_date": "2026-12-01", "from_agent": "pm",
        "to_agent": "challenger", "kind": "proposal", "correlation_id": "d1",
        "deadline_ts": "2026-12-01T14:55:00+08:00",
        "as_of": "2026-12-01T14:45:00+08:00", "source_event_ids": ["e1"],
        "payload": {},
    }
    mb.append_message(c, msg)
    with pytest.raises(sqlite3.IntegrityError):
        mb.append_message(c, msg)
```

```python
# tests/test_fault_injection.py  (continued)
from datetime import datetime, timedelta, timezone


def _msg(mid: str, to: str):
    return {
        "message_id": mid, "trade_date": "2026-12-01", "from_agent": "pm",
        "to_agent": to, "kind": "proposal", "correlation_id": "d1",
        "deadline_ts": "2026-12-01T14:55:00+08:00",
        "as_of": "2026-12-01T14:45:00+08:00", "source_event_ids": ["e1"],
        "payload": {},
    }


def test_lease_reclaim_after_expiry(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    mb.init_schema(c)
    mb.append_message(c, _msg("m1", "challenger"))
    now = datetime.now(timezone.utc)
    assert mb.claim_next(c, "w1", now=now.isoformat(timespec="seconds"), lease_seconds=1)
    later = (now + timedelta(seconds=2)).isoformat(timespec="seconds")
    assert mb.requeue_expired(c, now=later) == 1
    assert mb.claim_next(c, "w2", now=later)["message_id"] == "m1"


def test_cyclic_messages_stop_after_one_pass(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db"); c.row_factory = sqlite3.Row
    mb.init_schema(c)
    mb.append_message(c, _msg("m1", "pm"))
    mb.append_message(c, _msg("m2", "challenger"))
    handlers = {"pm": lambda m: None, "challenger": lambda m: None}
    assert worker_pool.run_once(c, handlers)["status"] == "done"
    assert worker_pool.run_once(c, handlers)["status"] == "done"
    assert worker_pool.run_once(c, handlers) is None
```

```python
def test_read_only_db_rejects_append(tmp_path):
    p = tmp_path / "c.db"
    c = sqlite3.connect(p); mb.init_schema(c); c.close()
    ro = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    with pytest.raises(sqlite3.OperationalError):
        mb.append_message(ro, _msg("m-ro", "pm"))
```

Covered elsewhere: reduce-only (`test_risk_state_three_modes.py`), PIT stale/future (`test_pit_freshness_bites.py`), reconcile mismatch (`test_agent_day_report.py`, existing).

---

## Self-Review

- **Spec coverage:** O0a covers PIT (§4.6.1), NAV (§4.6.2), risk three-state (§4.7), idempotency (§4.2), cost (§9); O0b covers message bus (§3.5), artifacts/blackboard (§3.6/§4.3), Chair/worker (§4.1/§4.2), Wave 1 handlers (Task 9b), turns (§5.8), end-to-end (§11 O0b).
- **Placeholders:** none; every step has code or an exact command.
- **Type consistency:** `RiskState`, `register_data_snapshot`, `claim`, `reserve_effect`, `append_artifact`, `evidence_refs`/`as_of`/`source_event_ids` names match across tasks.
- **MC-4 boundary:** no training/distillation task; spec §15.1's read-only `ModelProvider.predict` is the only interface, and O0 does not wire it (O1).
- **Not covered in O0:** 15 departments beyond Wave 1, real LLM prompt/schema for PM/challenger (O0b uses an injected fake), counterfactual ablation, 20-day autonomy. These are O1–O3 per spec §11.
