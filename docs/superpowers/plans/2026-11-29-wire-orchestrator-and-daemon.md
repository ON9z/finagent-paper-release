# Wire Orchestrator & TradingDaemon to the OrderGateway

> **Progress (2026-11-29):** Tasks 1–4 done; Task 5 proposal emission done;
> Task 6 implemented as a **signal-level shadow mirror** (not a replacement of
> the 10 legacy `place_order` sites) **plus a lesson consumer** (`apply_lessons`
> → `applied_lessons` on `DecisionProposed`); Task 7 not started. 97+ tests
> pass (new + related existing). `sim_orders.decision_id` migration
> applied (924 legacy rows backfilled). `agent_paper` is enabled in the control
> DB but `sim_portfolios.is_active=0`; shadow only, zero fills.
>
> **Deliberate deviation (Task 6):** replacing the 10 `place_order` sites would
> route research-account orders into the gateway, which correctly rejects them
> (`account_disabled`) — that is a behavior change, not a shadow. Instead the
> daemon mirrors **resolved signals** into `agent_paper` via the gateway; the
> research path is untouched. The 10 legacy sites remain gated by
> `FAST_TRACK_READ_ONLY` and are baselined in the bypass census (22 sites).
>
> **Original status:** blocked by shared in-flight changes in
> `src/agent/orchestrator.py` (M), `src/agent/trading_daemon.py` (MM),
> `src/agent/llm_client.py` (M). User authorized wiring on 2026-11-29; snapshots
> are in `logs/tmp/agent_wiring_backup_20261129/`.

**Goal:** 在**不改变 flag 关闭时行为**的前提下，把 orchestrator（盘后）与 trading_daemon（盘中）的订单路径接到 Plan 1 的 `OrderGateway`；先 shadow（只记 intent、不成交），再逐账户启用。

**Architecture:** 新增 3 个**新文件**（flags / proposal builder / gateway adapter + agent_paper broker），现有文件只加**受 flag 保护的调用点**；`sim_orders` 加 nullable `decision_id`；`agent_paper` 先 shadow，验收后再 `enabled=1 / is_active=1`。

**Spec:** `docs/superpowers/specs/2026-11-29-finagent-complete-agent-design.md`
**Plan 1:** `docs/superpowers/plans/2026-11-29-control-plane-and-event-ledger.md`

## Preconditions（缺一不可）

- [ ] `git status --short -- src/agent/orchestrator.py src/agent/trading_daemon.py src/agent/llm_client.py` 为空，或用户明确授权在带在飞改动的树上接线。
- [ ] 记录 `git rev-parse HEAD` 与上述三文件的 `git diff` 快照到 `logs/tmp/`，便于回滚。
- [ ] Plan 1 的 27 个测试全绿。
- [ ] 控制面库存在：`<EXCLUDED_DATA_ROOT>\database\agent_events.db`；`agent_paper` 在 `sim_portfolios` 中 `is_active=0`、在 `agent_accounts` 中 `enabled=0`。

## Global Constraints

- **Flag 关闭 = 逐字节旧行为**。任何接线点必须先 `if not AGENT_GATEWAY_ENABLED: return legacy_call(...)`。
- **LLM 永不下单**：proposal builder 只写事件；订单 intent 由确定性代码构造。
- **研究账户不下单**：`main_paper` / `portfolio_2` 仍走 `FAST_TRACK_READ_ONLY`；gateway 也拒绝它们。
- **先 shadow 后启用**：`AGENT_SHADOW_MODE=True` 时 broker = `ShadowBroker`，不产生 `OrderFilled`。
- **不提交 git**，除非用户点名。
- 修改任何 `src/` 文件后，按仓库规矩只 `git add <exact paths>`，并核对 `git diff --cached --name-only` / `--numstat`。

---

## File Structure

| 文件 | 新/改 | 职责 |
|---|---|---|
| `src/agent/agent_flags.py` | 新 | 三个环境变量/常量开关，默认全关 |
| `src/agent/proposal_builder.py` | 新 | 从 signal/context 生成 `DecisionProposed` + `EvidenceSnapshot` + `GateEvaluated` |
| `src/agent/gateway_adapter.py` | 新 | `build_intent` / `submit_signal` / `broker_factory` |
| `src/agent/agent_paper_broker.py` | 新 | 只服务 `agent_paper` 的 `PaperBroker` 包装；成交后回填 `sim_orders.decision_id` |
| `src/agent/orchestrator.py` | 改（flag 保护） | `_stage_decide` / `_stage_act` 产事件；`act` 经 adapter |
| `src/agent/trading_daemon.py` | 改（flag 保护） | 10 处 `place_order` 经 adapter |
| `src/simulation/paper_broker.py` | 不改 | 研究轨只读闸保持原样 |
| `tests/test_agent_flags.py` | 新 | 默认全关 |
| `tests/test_proposal_builder.py` | 新 | 事件字段/证据引用 |
| `tests/test_gateway_adapter.py` | 新 | intent 构造/账户路由/shadow |
| `tests/test_agent_paper_broker.py` | 新 | 只服务 agent_paper；回填 decision_id |
| `tests/test_orchestrator_gateway_flag.py` | 新 | flag 关 = 旧行为；flag 开 = 事件 |
| `tests/test_daemon_gateway_flag.py` | 新 | flag 关 = 旧行为；flag 开 shadow = 无成交 |
| `docs/agent-order-bypass-baseline.json` | 重新生成 | 接线后基线更新 |

---

## Task 1: Feature flags（默认全关）

**Files:** Create `src/agent/agent_flags.py`, `tests/test_agent_flags.py`

**Interfaces:**
- `AGENT_LEDGER_ENABLED: bool`（默认 False）
- `AGENT_GATEWAY_ENABLED: bool`（默认 False）
- `AGENT_SHADOW_MODE: bool`（默认 True）
- `flag(name: str) -> bool`（读环境变量，`1/true/yes` 为真）

- [ ] Step 1: failing test

```python
# tests/test_agent_flags.py
from src.agent.agent_flags import AGENT_GATEWAY_ENABLED, AGENT_SHADOW_MODE, flag

def test_defaults_are_off(monkeypatch):
    monkeypatch.delenv("AGENT_GATEWAY_ENABLED", raising=False)
    assert flag("AGENT_GATEWAY_ENABLED") is False
    assert AGENT_SHADOW_MODE in (True, False)  # constant exists

def test_env_true(monkeypatch):
    monkeypatch.setenv("AGENT_GATEWAY_ENABLED", "1")
    assert flag("AGENT_GATEWAY_ENABLED") is True
```

- [ ] Step 2: run, expect fail (`ModuleNotFoundError`)
- [ ] Step 3: implement

```python
# src/agent/agent_flags.py
from __future__ import annotations
import os

_TRUE = {"1", "true", "yes", "on"}

def flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in _TRUE

AGENT_LEDGER_ENABLED = flag("AGENT_LEDGER_ENABLED", False)
AGENT_GATEWAY_ENABLED = flag("AGENT_GATEWAY_ENABLED", False)
AGENT_SHADOW_MODE = flag("AGENT_SHADOW_MODE", True)
```

- [ ] Step 4: run, expect pass
- [ ] Step 5: checkpoint (no commit)

---

## Task 2: Proposal builder（LLM/规则 → 事件）

**Files:** Create `src/agent/proposal_builder.py`, `tests/test_proposal_builder.py`

**Interfaces:**
- `propose(conn, *, account, stage, symbol, intent, hypothesis, confidence, confidence_source, snapshot_id, actor="proposal_builder") -> str`（返回 `decision_id`）
- `add_gate(conn, decision_id, gate, passed, reason)` → 写 `GateEvaluated`

- [ ] Step 1: failing test

```python
# tests/test_proposal_builder.py
from src.agent.decision_ledger import connect, init_schema, project_decisions
from src.agent.proposal_builder import propose, add_gate

def test_proposal_and_gate(tmp_path):
    c = connect(tmp_path/"e.db"); init_schema(c)
    did = propose(c, account="agent_paper", stage="postmarket", symbol="000001",
                  intent="BUY", hypothesis="h", confidence=0.6,
                  confidence_source="rule", snapshot_id="s1")
    add_gate(c, did, "st", True, "")
    p = project_decisions(c)[did]
    assert p["intent"] == "BUY" and p["account"] == "agent_paper"
    assert p["gates"][0]["gate"] == "st"
```

- [ ] Step 2: run, expect fail
- [ ] Step 3: implement `propose` with `uuid.uuid4().hex` decision_id, `append_event("DecisionProposed", ...)` + `append_event("EvidenceSnapshot", {"snapshot_id": snapshot_id}, ...)`; `add_gate` appends `GateEvaluated`.
- [ ] Step 4: run, expect pass
- [ ] Step 5: checkpoint

---

## Task 3: Gateway adapter + agent_paper broker

**Files:** Create `src/agent/gateway_adapter.py`, `src/agent/agent_paper_broker.py`, tests.

**Interfaces:**
- `build_intent(*, decision_id, account, symbol, side, quantity, snapshot_id, ttl_seconds=300, order_type="MARKET", limit_price=None, notes="") -> OrderIntent`
  - `expires_at = now + ttl`（带时区）
  - `idempotency_key = f"{decision_id}:{symbol}:{side}:{quantity}:{order_type}"`
- `broker_factory(account: str, *, shadow: bool, portfolio_loader)`:
  - `shadow=True` → `ShadowBroker()`
  - `account == "agent_paper"` → `AgentPaperBroker(portfolio_loader(account))`
  - 其他 → raise `ValueError`（研究账户不得下单）
- `submit_signal(conn, *, intent_kwargs, shadow=True, portfolio_loader) -> OrderResult`

- [ ] Step 1: failing test — build_intent 的 expires_at 带时区、idempotency 稳定；shadow 路由到 ShadowBroker；research 账户 raise。
- [ ] Step 2: run, expect fail
- [ ] Step 3: implement.

```python
# src/agent/agent_paper_broker.py
class AgentPaperBroker:
    """Only for account 'agent_paper'; wraps PaperBroker and backfills decision_id."""
    def __init__(self, portfolio, conn):
        from src.simulation.paper_broker import PaperBroker
        self._broker = PaperBroker(portfolio)
        self._conn = conn
        self._decision_id = None
    def with_decision(self, decision_id: str) -> "AgentPaperBroker":
        self._decision_id = decision_id
        return self
    def place_order(self, **kwargs) -> dict:
        raw = self._broker.place_order(**kwargs)
        oid = raw.get("order_id")
        if oid and self._decision_id:
            try:
                self._conn.execute("UPDATE sim_orders SET decision_id=? WHERE id=?",
                                   (self._decision_id, oid))
                self._conn.commit()
            except Exception:
                pass
        return raw
```

- [ ] Step 4: run, expect pass
- [ ] Step 5: checkpoint

---

## Task 4: `sim_orders` migration（nullable，可回滚）

**Files:** Create `scripts/migrate_sim_orders_decision_id.py`, test `tests/test_sim_orders_decision_id_migration.py`

- [ ] Step 1: failing test on a temp DB with a minimal `sim_orders` table:
  - after migration, `decision_id` column exists and is nullable;
  - existing rows get `legacy:<id>`;
  - running twice is idempotent.
- [ ] Step 2: run, expect fail
- [ ] Step 3: implement with `PRAGMA table_info` guard + `ALTER TABLE ADD COLUMN` + `UPDATE ... WHERE decision_id IS NULL`.
- [ ] Step 4: run, expect pass
- [ ] Step 5: apply to production **only after** user approves the migration window; back up `sim_orders` schema + count first.

---

## Task 5: Orchestrator wiring（flag 保护）

**Files:** Modify `src/agent/orchestrator.py`; test `tests/test_orchestrator_gateway_flag.py`

- [ ] Step 1: failing test: with `AGENT_LEDGER_ENABLED=0`, `_stage_decide` output is unchanged and no events are written; with `=1`, a `DecisionProposed` is written for each candidate.
- [ ] Step 2: run, expect fail
- [ ] Step 3: add at the point where candidates are finalized:
  - `if flags.AGENT_LEDGER_ENABLED: proposal_builder.propose(...)`
  - `act` stage: `if flags.AGENT_GATEWAY_ENABLED: gateway_adapter.submit_signal(...)` else original `broker.place_order(...)`.
- [ ] Step 4: run, expect pass; run the existing orchestrator tests to prove flag-off equivalence.
- [ ] Step 5: checkpoint

---

## Task 6: TradingDaemon wiring（flag 保护，10 处）

**Files:** Modify `src/agent/trading_daemon.py`; test `tests/test_daemon_gateway_flag.py`

- [ ] Step 1: census: `python -X utf8 scripts/agent_order_bypass_census.py --check` → 21 sites.
- [ ] Step 2: failing test: flag off = legacy `broker.place_order` called; flag on + shadow = `OrderGateway.submit` called, no `OrderFilled`.
- [ ] Step 3: replace each `place_order` call with a helper:
  ```python
  def _submit(self, broker, portfolio_name, **kwargs):
      if not flags.AGENT_GATEWAY_ENABLED:
          return broker.place_order(**kwargs)
      return gateway_adapter.submit_signal(...)
  ```
- [ ] Step 4: run new test + all existing daemon tests; regenerate the bypass baseline and confirm no **unintended** new site (the helper is the only new call).
- [ ] Step 5: checkpoint

---

## Task 7: Shadow run + activation gate

- [ ] Step 1: enable `AGENT_LEDGER_ENABLED=1`, `AGENT_GATEWAY_ENABLED=1`, `AGENT_SHADOW_MODE=1`; run a replay day.
- [ ] Step 2: assert: events exist for every candidate; `OrderFilled` count = 0; `sim_positions` for `agent_paper` unchanged (0).
- [ ] Step 3: run `scripts/agent_day_report.py --date <day> --db <EXCLUDED_DATA_ROOT>\database\agent_events.db`; reconciliation must be empty.
- [ ] Step 4: only after 5 shadow days with zero anomalies: `UPDATE agent_accounts SET enabled=1 WHERE name='agent_paper'`, `UPDATE sim_portfolios SET is_active=1 WHERE name='agent_paper'`, `AGENT_SHADOW_MODE=0`.
- [ ] Step 5: monitor 1 day; if any duplicate/ghost order or reconciliation mismatch → immediately `enabled=0`, `is_active=0`, `AGENT_GATEWAY_ENABLED=0`.

---

## Rollback

1. `AGENT_GATEWAY_ENABLED=0`, `AGENT_LEDGER_ENABLED=0`.
2. `UPDATE agent_accounts SET enabled=0 WHERE name='agent_paper'`.
3. `UPDATE sim_portfolios SET is_active=0 WHERE name='agent_paper'`.
4. `sim_orders.decision_id` 列保留（nullable，不影响旧代码）；如需彻底回滚，SQLite 不支持 DROP COLUMN（旧版本），用重建表或保留。
5. 不删除 `agent_events.db`；它是审计证据。

## Why this plan is blocked

The three target files have in-flight changes (`orchestrator.py` M, `trading_daemon.py` MM, `llm_client.py` M). Editing them now would mix with another session's work, and starting `web_server` would deploy those uncommitted changes. Resume only after a clean window or explicit authorization.

---

## Runbook: first shadow trading day (2026-11-30)

The running `web_server` (started 2026-11-29 22:54) has
`AGENT_LEDGER_ENABLED=1 AGENT_GATEWAY_ENABLED=1 AGENT_SHADOW_MODE=1`
(verified by reading PID 46824's environment).

### Pre-market (09:00–09:30)

```bash
# output-based liveness: all five events must have a status row for the day
python -X utf8 scripts/agent_liveness.py --date <YYYY-MM-DD>

# read-only preflight: liveness + kill switch (no --halt-on-red yet)
python -X utf8 scripts/agent_preflight.py --date <YYYY-MM-DD> \
  --now "<YYYY-MM-DD>T09:30:00+08:00"
```

### Intraday / post-market

```bash
# day report from the control DB + market DB
python -X utf8 scripts/agent_day_report.py --date <YYYY-MM-DD> \
  --db "<EXCLUDED_DATA_ROOT>\database\agent_events.db" \
  --market-db "<EXCLUDED_DATA_ROOT>\database\market_data.db"

# shadow readiness: 5 consecutive trading days, decisions but zero fills/halts
python -X utf8 scripts/agent_shadow_gate.py --end-date <YYYY-MM-DD>
```

Expected shadow evidence:
- `DecisionProposed` for `agent_paper` on each trading day;
- `OrderSubmitted` + `OrderRejected(reason=shadow_no_execution)`;
- **zero** `OrderFilled`;
- `sim_positions` for `agent_paper` unchanged (0);
- reconciliation empty.

### After 5 clean trading days (activation gate)

Only if `agent_shadow_gate.py` returns `ready: true`:

```sql
UPDATE agent_accounts SET enabled=1 WHERE name='agent_paper';
UPDATE sim_portfolios SET is_active=1 WHERE name='agent_paper';
```

Then remove `set AGENT_SHADOW_MODE=1` from `watchdog.bat` (or set `AGENT_SHADOW_MODE=0`) and restart web_server.

### Rollback at any point

```sql
UPDATE agent_accounts SET enabled=0 WHERE name='agent_paper';
UPDATE sim_portfolios SET is_active=0 WHERE name='agent_paper';
```

Set `AGENT_GATEWAY_ENABLED=0` in `watchdog.bat` and restart. `agent_events.db` is kept as audit evidence.
