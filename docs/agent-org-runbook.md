# Agent Org Runbook (O1 Wave 1, shadow)

Operational steps for the Wave 1 agent org sidecar. The sidecar drives
`OrgChair` + the eight Wave 1 handlers through one sync point at a time. It is
**shadow by default**: execution routes to `ShadowBroker`, so an order can
reach `OrderSubmitted` and is then rejected with `shadow_no_execution`. The
explicit `--live --confirm-live <trade_date>` switch (see "Shadow flag
behavior" and `docs/agent-org-activation-checklist.md`) closes the shadow path
for one run and reaches the real **`agent_paper` paper** broker; it never
enables real-money trading.

Use the Python 3.11 interpreter that has `structlog`/`pytest`:

```bash
PY311="C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"
CONTROL="<EXCLUDED_DATA_ROOT>/database/agent_events.db"
MARKET="<EXCLUDED_DATA_ROOT>/database/market_data.db"
BARS="<EXCLUDED_DATA_ROOT>/minute_bars.db"
```

## The five sync commands

Each sync is resumable: re-running the same `(date, sync)` reuses stable message
ids, decision id and PIT snapshot id, and dispatches no completed step twice.

```bash
# 08:00 preopen — data -> PM -> challenger -> risk -> compliance
"$PY311" -X utf8 scripts/agent_org_daily.py --sync preopen --date 2026-12-01 \
  --control-db "$CONTROL" --market-db "$MARKET" --minute-bars-db "$BARS"

# 12:05 midday — data -> PM -> risk
"$PY311" -X utf8 scripts/agent_org_daily.py --sync midday --date 2026-12-01 \
  --control-db "$CONTROL" --market-db "$MARKET" --minute-bars-db "$BARS"

# 14:45 decision — PM -> challenger -> risk -> compliance -> execution
"$PY311" -X utf8 scripts/agent_org_daily.py --sync decision --date 2026-12-01 \
  --control-db "$CONTROL" --market-db "$MARKET" --minute-bars-db "$BARS"

# 18:05 close — settlement -> ops
"$PY311" -X utf8 scripts/agent_org_daily.py --sync close --date 2026-12-01 \
  --control-db "$CONTROL" --market-db "$MARKET" --minute-bars-db "$BARS"

# 20:05 night — ops
"$PY311" -X utf8 scripts/agent_org_daily.py --sync night --date 2026-12-01 \
  --control-db "$CONTROL" --market-db "$MARKET" --minute-bars-db "$BARS"
```

Add `--llm` (default off) to any sync that contains a `portfolio_manager` step
(preopen, midday, decision) to use the real model. `close` and `night` have no
PM step and make no model call even with `--llm`.

Every command prints one JSON line. Exit code is `0` on `ok:true`, `1` when the
org completed but a step failed, `2` on a refused input (bad account, missing DB,
missing table, missing control directory, malformed bar timestamp, or a refused
`--live`: missing/mismatched `--confirm-live`, or a risk state other than
`NORMAL`).

### DB flags

| Flag | Contents | Default |
|---|---|---|
| `--control-db` | events, artifacts, blackboard, messages, turns, budget reservations | `<EXCLUDED_DATA_ROOT>/database/agent_events.db` |
| `--market-db` | `sim_portfolios` / `sim_positions` / `sim_trades` / `sim_orders` / `sim_daily_snapshots`; also `stock_daily` for `--llm` context | `<EXCLUDED_DATA_ROOT>/database/market_data.db` |
| `--minute-bars-db` | `minute_bars` | `<EXCLUDED_DATA_ROOT>/minute_bars.db` |

Production keeps `sim_*` and `minute_bars` in **separate files**; pass both
flags explicitly. Any flag left at its default prints a `WARNING` to stderr. A
missing **default** control DB is never created; pass an explicit `--control-db`
to bootstrap a sandbox.

## Scheduling the five syncs (Windows Task Scheduler)

`scripts/agent_org_schedule.py` registers the five weekday tasks (MON-FRI,
local Beijing clock). It only drives `schtasks.exe`; it never runs a sync and
never opens a database. `--action print` is the default and executes nothing.

```bash
# Preview the five wrappers + XML definitions + schtasks.exe /Create commands
"$PY311" -X utf8 scripts/agent_org_schedule.py --action print

# Register / inspect / remove all five tasks (xml registration by default)
"$PY311" -X utf8 scripts/agent_org_schedule.py --action register
"$PY311" -X utf8 scripts/agent_org_schedule.py --action list
"$PY311" -X utf8 scripts/agent_org_schedule.py --action remove

# Legacy /TR registration instead of /Create /XML
"$PY311" -X utf8 scripts/agent_org_schedule.py --action register --register-mode cli
```

`--register-mode xml` (the default) writes a Task Scheduler 1.4 definition
(UTF-16 + BOM) to `<wrapper-dir>/<TaskName>.xml` and registers it with
`schtasks /Create /XML`. It pins IgnoreNew, battery-start allowed,
StartWhenAvailable, no network requirement, a `PT20M` execution limit,
restart-on-failure (`PT5M`, 2 attempts), Mon-Fri weekly at the sync time,
InteractiveToken / LeastPrivilege for the current user, and the action
`cmd.exe /c "<wrapper>"`. The temp XML is deleted after a successful create and
kept on failure for diagnosis; an XML failure is reported verbatim with no
silent fallback to `cli`. `print` shows the XML body and the `/Create /XML`
command per task and executes nothing.

Flags: `--python` (default the Python 3.11 path above; if that file is absent the
helper falls back to the interpreter running it, `sys.executable`, which may be a
different Python — `register` accepts it because it exists on disk), `--workdir`
(default the repo root), `--wrapper-dir` (default
`<workdir>/logs/agent_org_tasks`), `--log-dir` (default
`<workdir>/logs/agent_org`), `--control-db` / `--market-db` /
`--minute-bars-db` (defaults match the table above), `--llm`, `--notify`,
`--register-mode {xml,cli}` (default `xml`), and `--date-mode {today,fixed}`
with `--date`. The default `today` mode writes no `--date`, so the sidecar
resolves the run date itself; `fixed` pins `--date YYYY-MM-DD` (and uses it as
the XML StartBoundary date; today's date is used otherwise).

`schtasks /TR` is capped at 261 characters, so each task points at a short
`<TaskName>.cmd` wrapper instead of the full command line: `/TR "cmd.exe /c
<workdir>\logs\agent_org_tasks\<TaskName>.cmd"`. `register` creates the wrapper
directory and writes CRLF wrappers in the OEM code page (`oem`, then `mbcs`,
then UTF-8), with a literal `%` in a command path doubled to `%%`; a `%` in the
wrapper path itself is refused (pass `--wrapper-dir` without it). Each wrapper
also appends its stdout/stderr — the sidecar's one-line JSON summary — to
`<log-dir>\<TaskName>.log` (default `logs/agent_org\`) on the python line,
before `exit /b %ERRORLEVEL%`, so the exit code is unchanged. A guard line
(`if not exist "<log-dir>" mkdir "<log-dir>"`) runs first so a missing log
directory cannot make `>>` fail before the sidecar. `register` also creates the
directory, and a `%` in the log dir is refused like the wrapper path. Logs are
**append-only per task, across days**; this helper never rotates them, so the
operator prunes/rotates them.

`remove` deletes a wrapper only when the task was confirmed present (`/Query`
rc 0) and its `/Delete` returned rc 0: an rc-1 absence keeps the wrapper
(exit 0) and an unreachable scheduler keeps it and exits non-zero.
`--action list` prints `present: N/5` and exits non-zero unless all five
exist. The wrapper directory is git-ignored but must **persist**, and the tasks
run as the current user with an interactive token: the user must be logged on
for them to fire.

**Reading a clean day from the logs.** Each sync appends one JSON line to its
task's log. For a trading date, read the latest line per task and require
`ok:true` / `clean:true` for all five, `orders.filled == 0`, and (when
`--llm` was used) `llm.called >= 1` and `llm.proposals >= 1`; five consecutive
weekdays meeting this are the five clean shadow days in "Activation" below.

| Task | Start | `--sync` |
|---|---|---|
| `FinAgent_Org_PreOpen` | 08:00 | `preopen` |
| `FinAgent_Org_Midday` | 12:05 | `midday` |
| `FinAgent_Org_Decision` | 14:45 | `decision` |
| `FinAgent_Org_Close` | 18:05 | `close` |
| `FinAgent_Org_Night` | 20:05 | `night` |

These tasks keep the sidecar in its **shadow** posture; they do not touch the
live execution switches in "Activation" below. The sidecar does not consult the
trading calendar, so the tasks also fire on holidays: check that a day's record
is the expected shadow day before counting it toward the five clean days.

## Preconditions

1. **Account**: `agent_paper` is registered, `mode='paper_agent'`,
   `enabled=1`, and `is_active=1` is **not** required for shadow. On a
   completely empty registry the sidecar calls `agent_registry.seed_defaults`,
   which upserts **every** account with `enabled=0` — enable `agent_paper`
   explicitly first. The sidecar never flips `enabled` itself and refuses any
   account other than `agent_paper`.
2. **Risk state**: `agent_risk_state` for `agent_paper` is `NORMAL`. A critical
   role failing on a previous run leaves the account in `REDUCE_ONLY` (new
   BUYs rejected); clear it only through the human-approved transition.
3. **Bars fresh**: `minute_bars` has a recent bar. The sidecar registers the
   PIT watermark from the bar's **own timestamp**, never the wall clock. With no
   bar there is no snapshot and the gateway rejects the order fail-closed.
4. **DBs present**: the control DB file exists; the market DB has all `sim_*`
   tables; the bar DB has `minute_bars`. Missing inputs exit `2`.
5. **Trading day**: the sidecar does not consult the trading calendar. Do not
   run it on holidays/weekends.

## `--llm` behavior

* Off: the deterministic `FAKE_PROPOSAL` (`600000/BUY/100`) exercises the path.
* On: `llm_proposal.propose_from_llm` makes **one** model call per sync,
  *before* it, `cost_governor.reserve(...)` (est. 5,000 in / 1,200 out).
  * a refused reservation → `abstain: budget_exhausted`, no network call;
  * schema-invalid / transport error → abstain (`llm_schema_invalid` /
    `llm_unavailable`), never an exception;
  * after the call the reservation settles to the client's reported usage, else
    to the estimate (the safe over-count direction).
* The proposal schema carries `symbol/side/confidence/hypothesis/horizon` and
  **no quantity**. Execution therefore fails closed with
  `incomplete_portfolio_plan`; no order is invented and no sizing default is
  applied. `challenger` stays deterministic in O1-B.

## 风控/合规判据（O4-A）

三个角色现在会基于可复算的事实拒绝；`execution_trader` 仍要求
`approve`/`approve` 且 `decision_id` 相同，行为不变。每个判决的 `checks`
记录每一项的 `ok`/`detail`；数据不足一律记 `skipped:<why>`（既不算通过，
也不算拒绝）。

**challenger**（在 LLM payload 之上追加，LLM 自由文本永不成为否决）：
- `macro`: 黑板 `regime` 为 `risk_off` 且计划 `side=="BUY"` ⇒
  `buy_against_risk_off`；缺失/`unknown` ⇒ `skipped:no_regime`。
- `event`: 黑板 `event_digest.sentiment <= -0.5` 且 BUY ⇒
  `buy_into_negative_events`；缺失 ⇒ `skipped:no_event_digest`。
- `risk_state`: 账户风控状态不是 `NORMAL` 且 BUY ⇒
  `buy_under_risk_restriction`。
- 计划缺失/abstain/不可读 ⇒ 三项都 `skipped:no_plan`。
- LLM 的 `objection` 原样保留；只有 `deterministic_objections` 进入否决。

**risk_officer**（BUY 依次检查，SELL 只查 `missing_plan`/`side_invalid`）：
- 计划缺失/不可读 ⇒ `missing_plan`；abstain ⇒ approve（`plan:abstain`）。
- `side` 不是 BUY/SELL ⇒ `side_invalid`。
- 风控状态不是 NORMAL ⇒ `risk_state:<state>`（小写，如
  `risk_state:reduce_only`）；状态行不可读（非法枚举）⇒ BUY 拒绝
  `risk_state:unreadable`，SELL 记 `skipped:unreadable` 并放行。
- challenger 的确定性 objection 非空 ⇒ `challenger:<code>`；Critique 缺失/
  无 `deterministic_objections` ⇒ 风控用同一组视图自行复算（前缀不变）。
- 黑板 `data_health.ok is False` ⇒ `data_health`；`ok` 是 `True` ⇒ 通过；
  没有布尔 `ok`（缺失/非法）⇒ `skipped:no_data_health`。
- 目标 symbol 权重 `>= MAX_SYMBOL_WEIGHT`（0.25）⇒
  `concentration:<pct>`；净值不可用（某持仓无法估值）⇒ `skipped:no_nav`，
  账户 schema 不可读 ⇒ `skipped:unknown_schema`。
- 最新一条 `date < trade_date` 的 `sim_daily_snapshots.daily_return <=
  -DAILY_LOSS_LIMIT`（-3%）⇒ `daily_loss:<pct>`；无行/列缺失/该最新一条
  `daily_return` 为 NULL ⇒ `skipped:no_history`（不回溯更早的一天）。

**compliance_officer**：
- 计划缺失/不可读 ⇒ `missing_plan`；abstain ⇒ approve。
- `side` 不是 BUY/SELL ⇒ `side_invalid`。
- 账户不是 `agent_paper` ⇒ `account_not_authorized`。
- `symbol` 不是 6 位 ASCII 数字 ⇒ `symbol_invalid`。
- SELL 且 `available_qty <= 0` ⇒ `t1_unavailable`；净值不可用 ⇒
  `skipped:no_nav`，账户 schema 不可读 ⇒ `skipped:unknown_schema`。

阈值 `MAX_SYMBOL_WEIGHT = 0.25`、`DAILY_LOSS_LIMIT = 0.03` 来自 O4-A 任务
裁决（`src/agent/org_handlers.py` 顶部有注释），不是 spec 数字。

## 预测与校准（O4-B）

决策时落预测、到期用收盘价打分、夜间报告给校准数。**不训练任何模型**，
`PredictionScored` 一律带 `simulated=true`。

**写入（`proposal_builder.propose`）**
- 只有 `intent` 为 `BUY`/`SELL` **且** `trade_date` 非空（`None` 与 `""`
  都算缺失）才追加一条 `Prediction`（`decision_id`/`actor` 与 proposal 相同）。
  缺失时跳过，**不用 `date.today()` 兜底**，也不会写出 `entry_date=""`。
- 可选 `horizon_days`，默认 `1`，必须是 `1..20` 的整数，否则 `ValueError`。
- payload：`decision_id`、`symbol`、`entry_date`、`horizon_days`、
  `direction`（`up`/`down`）、`confidence`、`basis`（`hypothesis` 前 200 字符）。
- 幂等键 = `(decision_id, horizon_days)`。**`decision_key` 复用路径（已有
  `DecisionProposed`）直接返回，什么都不写**：重放调用可能给出不同的
  symbol/side，若照它落预测就会与已记录的决策矛盾。首次 proposal 没带
  `trade_date` 时，重放补 `trade_date` 也**不**补预测。

**打分（`learning_officer`，确定性、幂等）**
- `prediction_id = f"{decision_id}:h{horizon_days}"`；已有
  `PredictionScored` 覆盖的跳过（按 payload 扫描，不新建表）。
- 价格只用一个表：`stock_daily`，缺失/不足则 `stock_daily_qfq`；**进出两侧
  同一张表**。`entry_close = close(symbol, entry_date)`，
  `exit_close = entry_date 之后第 h 个交易日收盘`。
- 不足 h 个后续收盘 ⇒ `pending`，不落事件。
- `realized = (exit - entry) / entry`；`hit` 对 `up` 是 `realized > 0`，对
  `down` 是 `realized < 0`，**`realized == 0` 算 miss**。

**校准（`LearningReport.predictions`）**
- `{"events", "scored", "pending", "unscorable", "brier", "buckets"}`；恒有
  `events == scored + pending + unscorable`。
- `scored`：有 `PredictionScored` 且 `confidence` 是 `[0,1]` 内的数（只有这些
  能进桶）。`unscorable`：payload 字段非法（symbol/entry_date/direction/
  horizon）、`entry_date` 为空、已打分但 confidence 非数或越界、或**该 symbol
  在 `entry_date` 之后有收盘却没有 `entry_date` 当天收盘**（数据区已加载、
  入场价缺失，等下去也不会好转）。其余（还没有数据，或入场价有而 h 个后续
  收盘未到）算 `pending`。
- `sum(buckets.n) == scored`。
- `brier = mean((confidence - (1 if hit else 0))**2)`，无 scored 时 `null`；
  只有带布尔 `hit` 的 scored 行参与 Brier。
- 固定分桶边界 `0,0.5,0.6,0.7,0.8,0.9,1.0001`（左闭右开，最后一桶含 1.0）；
  每桶 `{"lo","hi","n","hits","hit_rate"}`，`n == 0` 时 `hit_rate = null`。
- 报告仍由黑板/artifact 的不可变语义保护：同一 `message_id` 重试返回已有
  artifact，**不会重打分**；等到期数据后要由**新的** `message_id` 触发打分。

## Shadow flag behavior

* The sidecar is **shadow by default**. Built without an override,
  `execution_trader` passes `shadow=True`, so
  `OrderRejected(shadow_no_execution)` is the expected result, not a failure.
  The sidecar never writes `sim_portfolios.is_active`, never writes
  `agent_accounts.enabled` and never sets a risk state. (On a completely empty
  registry it calls `seed_defaults`, which upserts every account with
  `enabled=0`; see Preconditions.)
* `--live` (explicit, default off) makes `execution_trader` pass
  `shadow=False` to `gateway_adapter.submit_signal(..., market_conn=...)`, so
  the real **`agent_paper` paper** broker is reachable (paper money only;
  `REAL_TRADING_ENABLED` stays `False`). It is refused -- exit 2, not one step
  dispatched, with the reason on stderr -- unless **either** `--confirm-live
  <trade_date>` equals this run's resolved trade date **or** the operator-armed
  live window returns `ok` for this account/date (see "Sidecar and the armed
  live window (C3)" at the end), `agent_risk_state` is `NORMAL` (the check runs
  before the control schema is initialized), and the sync has not already
  completed in shadow (a live re-run must replace the scheduled task, not
  relabel a finished shadow sync). The summary then carries
  `"live": true, "executed": true` (with `--notify`, the alert carries
  `live`); a day the calendar skips reports `"live": true, "executed": false`.
  `clean` is computed exactly as in shadow and no new event type is written.
  Without `--live` the sidecar never reads the window: shadow output is
  byte-identical whether a window is armed, expired or absent.
* `--confirm-live` without `--live` is ignored with a warning on stderr; the
  exit code is unchanged.
* `AGENT_SHADOW_MODE` (default `True`) governs the in-process
  scheduler/daemon/orchestrator path, **not** this sidecar. Setting it to `0`
  does not unshadow the sidecar and has no effect there.

## Activation (O3)

The authoritative, step-by-step version lives in
**`docs/agent-org-activation-checklist.md`** (preconditions, the `is_active` /
`enabled` SQL, the first `--live --confirm-live <date>` run, the 20-trading-day
cadence, the three kill-switch drills and rollback). Summary:

1. Collect **5 consecutive clean shadow days** (P4 scorecard exits 0). Clean
   means every sync `ok:true`, `clean:true`, the expected artifact types,
   `OrderFilled == 0`, risk state `NORMAL`, and zero unplanned manual
   interventions. With `--llm`, `summary["llm"]` must show `called >= 1` and
   `proposals >= 1`: an abstain-only run reports `clean:false` and does **not**
   count.
2. Get explicit user approval, satisfy the I4 prerequisite (stable per-tick
   decision ids in `trading_daemon.py` / `orchestrator.py`, in a **separate
   window**; the staged T4 revert in `trading_daemon.py` must not ride along),
   then set `agent_accounts.enabled=1` (control DB), `sim_portfolios.is_active=1`
   (market DB) and the sidecar's live switch is `--live --confirm-live <date>`.
3. **Rollback**: drop `--live` (back to shadow immediately), set
   `sim_portfolios.is_active=0` (and optionally `agent_accounts.enabled=0`),
   `scripts/agent_org_schedule.py --action remove` to unregister tasks. Facts
   and logs stay append-only; record the incident in the ops notes (there is no
   `Incident` event type). Re-running a sync is idempotent.

### I4 patch: stable decision ids at the two in-process call sites

`docs/patches/i4-proposal-decision-key.diff` carries exactly two hunks (one
per file, one call site each):

- `trading_daemon._mirror_signals_to_agent_paper`: `_pb.propose(...)` gains
  `decision_key=f"mirror:{today}:{symbol}:{side}"` and
  `trade_date=str(today)` (`today` is the `date` passed down from
  `_execute_trading_cycle`; `str(date)` is ISO).
- `orchestrator._emit_decision_proposals`: gains
  `decision_key=f"decide:{target_date.isoformat()}:{symbol}:{side}"` and
  `trade_date=target_date.isoformat()`.

**When it may be applied.** The patch is written against the *current
worktree*, not HEAD: on 2026-12-01 neither file has a `_pb.propose(...)` call
in HEAD (the call sites are another window's uncommitted work). Apply it only
**after the owning window has committed those call sites**, in the I4 window,
and never `git add` it together with the staged T4 revert in
`trading_daemon.py` (checklist §1.5: verify `git diff --cached --numstat` has
no 5/40 T4 hunk). Use plain `git apply`; **not** `--3way` -- the repo index
base differs from the worktree for both files (orchestrator's index is HEAD,
the daemon's index is the staged T4 revert), so the patch's `index` blobs only
match the worktree content. The patch carries LF content lines (what `git diff`
emits under the repo's `core.autocrlf=true`); with `core.autocrlf=false`,
`git apply --check` fails on the CRLF worktree and needs
`--ignore-whitespace`.

**The guard reads HEAD.** `tests/test_i4_call_site_guard.py` obtains each file
with `git show HEAD:<path>` (AST scan of `proposal_builder.propose(...)` calls
for `decision_key` + `trade_date`), so an uncommitted patch in the worktree
cannot make it green. While HEAD has no such call it skips with that reason;
it starts judging only once the call sites are committed. Measured
2026-12-01 (Python 3.11.9): unpatched worktree =>
`2954:missing:decision_key|trade_date` (daemon) and
`1361:missing:decision_key|trade_date` (orchestrator); the patched copies =>
`[]` for both. `git apply --check --3way` in a scratch repo holding the
current worktree content printed `Applied patch ... cleanly` for both files.

## Warnings

* **Do not commit `src/agent/trading_daemon.py`.** The git index currently holds
  an unrelated staged revert of T4 in that file. A path-scoped commit must
  exclude it.
* **Back up production DBs first.** The control DB is written (events,
  artifacts, messages, turns, budget rows). Do not point `--control-db` at a
  production ledger without a backup and an explicit reason.
* Pass `--*-db` flags for every run; the default-path warning is telling you a
  production DB is in use.

## 夜间三方审计与候选（Wave 3）

Wave 3 三个部门都是**只读、确定性、不激活任何东西**的（无 LLM、无网络、不下单、
不写任何 lesson / 参数 / 配置）。它们随 `--wave2` 一起挂载：`--no-wave2` 时
Wave 3 也**不挂**（它的输入是 Wave 2/3 的产物），整组不派发、不装载。

| 部门 | 时点 | 黑板键 / artifact | 内容 |
|------|------|-------------------|------|
| `scenario_stress` | preopen（追加在末尾，step_no=7，既有 0–6 不变） | `stress_report` / `StressReport` | 用 `sizer.account_metrics`（O4-A 的唯一 NAV 口径）读账户，把**权益市值**分别乘以固定冲击 `-3% / -5% / -10%`，现金不动；`loss_pct = (nav_before - nav_after) / nav_before`；`worst` = 损失最大的情景；读不到 NAV 时 `note` 区分 `unknown_schema`（表不可读）与 `unknown_nav`（表可读但无可算 NAV），且 `positions_valued`/`unvalued` 为 `null` |
| `meta_auditor` | night（`ops_governor` 之后，step_no=2） | `meta_audit` / `MetaAuditReport` | 审当天 `org_agenda` 的 done/failed/pending 计数、`agent_messages ⋈ agent_message_state` 的 failed（死信）数、`risk_state` 与 `cost_governor.state`，以及当日 `ExecutionReport{success:true}` 与 `OrderFilled` 的执行对账（`orders_unreconciled`）；`ok = not findings` |
| `strategy_evolver` | night（`meta_auditor` 之后，step_no=3） | `strategy_candidate` / `StrategyCandidate` | 只读 `learning_digest` 的 `LearningReport.payload["predictions"]`，产出**候选**变更；`active` 恒为 `false` |

- **审计不看「还没轮到的步骤」**：`meta_auditor` 排在 Wave 3 的第一步（`strategy_evolver`
  之前，所以进化器失败时审计仍已产出），并把它自己那个 sync 里 `step_no >= 自己` 的行
  （含紧随其后的 `strategy_evolver`）从 pending/failed 计数中剔除；否则每晚都会结构性
  地报 `agenda_pending`，`ok` 永远为假。
- **重试幂等**：同一 `message_id` 的 `MetaAuditReport` 已存在时直接返回该 artifact
  并修复黑板指针，不重新快照已经变化的议程（否则会撞 artifact 不可变守卫）。

- **fail-visible**：`scenario_stress` 的 `account_metrics` 返回 `None` 时按**成因**分开记：
  ① `sim_portfolios` 表/列读不到 ⇒ `{"ok": false, "note": "unknown_schema",
  "scenarios": [], "positions_valued": null, "unvalued": null}`；
  ② 表可读但没有可算的 NAV（账户行缺失，或某持仓无价、`account_metrics` 按 O4-A
  fail-closed 返回 None）⇒ 同一形状但 `note="unknown_nav"`。
  两种都**不抛**；该分支没有持仓列表可数，所以 `positions_valued`/`unvalued`
  显式为 `null`（不是 0）。存在无法估值的持仓时（`account_metrics` 仍返回了 metrics
  的旧形状）⇒ `note="unvalued_positions:<k>"` 且 `ok=false`（报告仍产出）。
  `meta_auditor` 缺表 ⇒ 该项计数记 0 **并**加一条 `unavailable:<table>`
  （medium），不会变成「全清」。
- **findings 顺序**：`agenda_failed`（high，detail 带失败的 `sync:agent`，至多
  10 个）→ `agenda_pending`（medium）→ `dead_letters`（high）→
  `orders_unreconciled`（high，detail 带 `success_reports=…;fills=…`）→
  `risk_state:<value>`（high）→ `cost:<state>`（medium）。后两条的 severity 是
  本实现的取值（O4-C 契约未固定）。
- **候选规则**（每条要求 `n >= 20`）：桶 `[lo,hi)` 的 `hit_rate < lo - 0.10`
  ⇒ `confidence_cap`（`from=hi, to=lo`）；`hit_rate > hi + 0.10` ⇒
  `confidence_floor`（`from=lo, to=hi`）；`brier > 0.25` 且 `n_scored >= 20` ⇒
  `confidence_shrink`（`from=1.0, to=0.8`）。无 `learning_digest` ⇒
  `note="no_calibration"`；有证据但无候选 ⇒ `note="no_change"`。
- 三项都是 **NON-critical**：失败只降级自己，不改账户风险状态。

## 告警（飞书，O4-D）

`scripts/agent_org_daily.py` **默认不发**任何告警。加 `--notify` 时，一次 sync 的
summary 组装完成后交给 `src/agent/org_alerts.py`：

- `compose_alert(summary)`（纯函数）按序收集触发原因，全部列出而不是只报第一条：
  `clean_false`（`clean` 为 `False`）· `risk_state:<v>`（`risk_state` 非 `normal`，
  大小写不敏感）· `dead_letters`（当日死信数 > 0）· `cost:<v>`（`cost` 非 `normal`）。
  字段缺失或类型不对**不触发**；存在的非 `normal` 状态不会被当成正常忽略。
- `send(summary)` 只在 `should_notify` 为真时才懒导入并构造 `Notifier`
  （`src.utils.notify`，走 `FEISHU_APP_ID`/`FEISHU_APP_SECRET`/`FEISHU_MOBILE`）；
  正常的一天既不读 `.env` 也不发网络请求。未配置飞书时 `Notifier` 自己静默跳过。
- 返回值写进 `summary["alert"]`。`--notify` 关闭时是显式的
  `{"sent": false, "reasons": [], "title": "", "error": ""}`，
  「没让发」与「发了但安静」可区分。
- **`sent` / `ok` 语义**：`sent` = 已发起投递尝试；`ok` = 投递成功。
  notifier 抛异常 ⇒ `sent:true, ok:false`；`Notifier` 构造失败 ⇒
  `sent:false`（什么都没尝试）。
- **`error` 是脱敏标签**：只是 `<label>:<异常类型名>`，例如
  `SendFailed:RuntimeError` / `NotifierInitFailed:OSError`；**绝不含异常文本**
  —— 异常文本可能带 webhook URL，而 URL 里就有 token / SendKey。
- 告警失败（网络/API 异常）只记录在 `alert.error` / `alert.ok=false`，**不会**
  让 sync 失败；告警自身的异常也被兜住，同步结果（`ok`/`clean`）不受影响。
- summary 额外携带 `dead_letters` 与 `cost`（`cost_governor.state`）。
  `dead_letters` 是**本 trade_date 的累计死信数**（`agent_messages ⋈
  agent_message_state` 中 `status='failed'`，跨 sync 统计），因此一条死信会在
  当天后续每个 sync 的告警里再次出现 —— 这是有意的（死信需要人看，重试无用），
  不是重复告警的 bug。表缺失时记 `0` / `"unknown"`，同样不影响 sync。

计划任务：`scripts/agent_org_schedule.py --notify` 会把 `--notify` 追加到每个
wrapper 的命令行（排在 `--llm` 之后）。默认关 —— 五个 sync 每天各发一条正常摘要
只会变成没人看的噪声。

### 去重、fatal 告警与交易日守卫（O4 final）

- **去重**：控制库新增 `agent_alerts_sent(trade_date, reason, sent_at)`，
  主键 `(trade_date, reason)`。sidecar 发告警前读出当天已发送的 reason，
  交给 `org_alerts.send(..., already_sent=...)`；全部被跳过时不构造 `Notifier`。
  **尝试过**的原因（送达或失败）都写回表中，所以网络坏掉时不会每个 sync 重发
  同一条；次日按新 `trade_date` 重新开始。
- **fatal 告警**：`main` 捕获 `SidecarError` / `sqlite3.Error` / `ValueError`
  时，若带 `--notify`，best-effort 发 `FinAgent[{sync}] {date} fatal`，
  正文只有 `error=<异常类型名>`（脱敏：不含异常文本/URL/token），然后照旧
  退出码 2。
- **交易日守卫**：`run` 启动时用 `src/utils/calendar.TradingCalendar` 判断
  `--date`。缓存日历可用（`is_fallback=false`）且当天**在已加载范围内**、
  但不是交易日 ⇒ 不派发任何步骤，返回 `ok=true, clean=false,
  note="not_a_trading_day"`（进程退出码 0）；`clean=false` 是显式的：
  一个步骤都没跑的日子不能读成「干净」。`--force` 可强制运行。
  日期**超出日历已加载范围**（例如缓存末尾 2026-12-31 之后的 2027 日期）⇒
  视为 **unknown**，继续运行并在 summary 记 `"note":"calendar_out_of_range"`
  —— ⛔ 不能当成 `not_a_trading_day` 静默空跑。
  日历降级为兜底（只按周一~周五、不含节假日）⇒ 继续运行，并在 summary 记
  `"note": "calendar_fallback"`，让「兜底把节假日当交易日」可查。

## 量化研究部门（`quant_researcher`，P1）

第 15 个部门此前只有角色名、没有 handler。P1 补的是**只读、确定性**的研究视图：
不跑回测、不写因子库、不发网络、不调 LLM、不下单。

### 落点

- `preopen`：`portfolio_manager` 之后、`challenger` 之前；`decision` 同样。
  `depends_on=["portfolio_manager"]` —— `momentum_rank` 要读 PM 的计划。
- 黑板键 `research_brief`，产物类型 `ResearchBrief`。
- 侧车在 `--wave2`（默认开）时 additive 合并 `QuantHandlers`；`--no-wave2`
  同时过滤掉该步骤（无 handler 的步骤会死信）。该角色登记在 `WAVE2_ROLES`，
  非 critical，失败只降级自己。

### 研究顾问（`--research-advisory`，默认关）

默认关。开启后 `quant_researcher` 的请求消息（`agent_messages.payload_json`）带
`research_digest`（原始 digest）与 `research_digest_source`；handler 再把一份
**有上限的视图**写进 `ResearchBrief` 产物 payload 的 `research_digest` 键——
⭐ PM/challenger 读的是**产物**，不是消息。视图字段：`as_of` / `source` /
`hash`（digest 内容的 SHA-256，把上下文钉在同一 `message_id` 上）/ `status` /
`verdict_counts` / `protocols`（≤20 条，文本截断到 120 字符）/ `protocol_count` /
`skipped` / `errors`（后两者只留计数）；⛔ 不复制整份 digest。

来源：`<research_dir>/digest/<date>.json` 中**日期 ≤ trade_date 的最新一份**，
否则回退 `<research_dir>/panel/digest.json`（按它自己的 `date`/`as_of` 做同样的
≤ trade_date 门控，⛔ 不读未来）。digest 缺失/损坏/未来日期 ⇒ 消息与产物都是
`research_digest: null` + `research_digest_note`（`digest_missing` /
`digest_invalid` / `digest_unreadable` / `digest_unavailable` /
`digest_after_trade_date`），**不抛异常、不让 sync 变脏**；它只读、只作顾问上下文，
⛔ 不作为决策依据；关时 payload、artifact 集合与 message 计数逐字不变。
append-only：同一 `(trade_date, sync)` 的消息若先由一次关顾问的 run 写过，
之后开启不会回填；重跑复用同一 `message_id` 的既有产物（hash 一并保留）。

### payload

| 字段 | 含义 |
|------|------|
| `universe` | `ret20` 可计算的全部股票数（持仓 ∪ 最近交易日在市股；**不设样本上限**，按 code 排序） |
| `snapshot` | 按 `ret20` 降序前 20：`{symbol, close, ret20, vol20, amount20}`；`null` 排最后 |
| `factor_library` | `factor_registry.DB` 只读普查：`live/observing/wired/dead` 计数 + `note` |
| `momentum_rank` | `{symbol, rank_pct, ret20, note}`；无 PM 计划 ⇒ `null` |
| `note` | `ok` / `no_data` / `no_market_data` |

口径：

- 只用**一张**行情表：`stock_daily`（有 `code/date/close` 时）否则
  `stock_daily_qfq`，绝不混表；只读 `date <= trade_date` 的行（**不看未来**）。
- `ret20 = close / 20 个交易日前 close - 1`；`vol20` = 20 个日收益的**样本**
  标准差；`amount20` = 最近 20 个 `amount` 均值（列不存在或含空值 ⇒ `null`）。
  不足 21 个收盘 ⇒ 三者全 `null`（是缺口，不是 0）。
- `rank_pct` = 全宇宙内严格小于该股 `ret20` 的个数 / (n-1)：最弱 0、最强 1；
  目标无 `ret20` ⇒ `rank_pct:null` + `momentum_rank.note="target_not_in_universe"`
  （不是静默 null）。
- 无行情表或无行 ⇒ `ok:false, note:"no_market_data"`，**不抛**。
- 因子库**只读**打开 `factor_registry.DB`（`file:...?mode=ro` + 直接 `SELECT`），
  **不调用** `factor_registry.states()`（它的 `_init_db` 会读写打开并跑 DDL）。
  不可读 ⇒ 四个计数全 `null` + `note:"registry_unavailable"`
  （绝不以 0 冒充「没有因子」）。本模块不调用任何写接口。

### 挑战者的确定性反对项

`challenger` 的 `_deterministic_checks` 在 macro / event / risk_state 之后新增
`momentum`：计划 `side=BUY` 且 `rank_pct <= 0.2` ⇒ objection
`buy_against_momentum`；brief 缺失、`momentum_rank` 或 `rank_pct` 为 `null`
⇒ `skipped:no_momentum`，**不**反对。`risk_officer` 在 Critique 缺失时用同一
helper 重算，因此照样会以 `challenger:buy_against_momentum` 拒绝。

### 重放注意

步骤编号按 `SYNC_STEPS` 的声明顺序顺移：`preopen` 由 8 步变 9 步、`decision`
由 5 步变 6 步。对**改动前已部分跑过**的历史日期做 `--date` 重放，会与既往
append-only 规则下的历史日期一样出现编号错位 —— 按 agent 名查状态，不要写死
`step_no`。

## 五日影子核验器（scorecard，P4）

O3 的 stop_when 是「五个交易日 × 每天五个 sync 全部 `clean`」。本核验器是
**只读**的合成视图：把 sidecar 日志（`logs/agent_org/FinAgent_Org_<Task>.log`）
与控制库（`org_agenda`、`agent_events`、死信表）合成为每个 `(date, sync)` 一行，
再给出每日判决与 `clean_days=N/M`。

```bash
"$PY311" -X utf8 scripts/agent_org_shadow_report.py \
  [--control-db PATH] [--log-dir PATH] [--days 5] [--end-date YYYY-MM-DD] [--json]
```

- 默认：控制库 `<EXCLUDED_DATA_ROOT>\database\agent_events.db`、日志目录
  `<repo>\logs\agent_org`、`--days 5`；`--end-date` 默认取
  `TradingCalendar` 的最近交易日。日历不可用或降级为兜底（只按周一~周五）⇒
  用今天并在 `notes` 记 `calendar_fallback`。日历缓存文件
  `<EXCLUDED_DATA_ROOT>\trading_calendar.json` **不存在时不构造**
  `TradingCalendar`（`load()` 会去等 akshare 5 秒），直接用兜底并记同一个 note。
- 窗口 = 从 `--end-date` 往前数 N 个**交易日**（注入日历时严格按它；兜底或
  不可用按周一~周五）。不足 N 天 ⇒ `M=已有天数`，`notes` 记
  `window_short: found K of N ...`，`ok=false`。

### 每行判定

| 项 | 取数 | 口径 |
|---|---|---|
| `agenda` | `org_agenda(trade_date,sync,status)` | `done`/`failed`/`pending`；非 `done`/`failed` 的状态一律算 `pending` |
| `orders` | `agent_events` 的 `OrderSubmitted`/`OrderFilled` | 按 `decision_id` 前缀 `<date>:<sync>:` 归属 |
| `predictions` | `agent_events` 的 `Prediction`/`PredictionScored` | 按 payload 的 `entry_date` 归到**发出日**（同日所有 sync 行相同，类似 `dead_letters`）；`PredictionScored` 经 payload 的 `prediction_id`（否则 `decision_id` + `horizon_days`）找到原预测，归到它的发出日，**不是**打分那一晚。`dec-<uuid>` 这类不含 sync 的 id 也会被计入；两边都按 distinct prediction id，`scored <= emitted`。预测不计入 clean 判决 |
| `risk_state` | `RiskStateChanged` 事件（`ts` 日期 ≤ 当日）回放；否则 `agent_risk_state` 行（`changed_at` ≤ 当日）；都没有 ⇒ `normal` | 未来状态不会倒灌到更早的日期；事件里出现**不认识**的 state（如 `PAUSED`）⇒ `unknown`，绝不静默读成 `normal` |
| `dead_letters` | `agent_messages ⋈ agent_message_state` 中 `status='failed'` | **按 trade_date 累计、跨 sync**（表无 sync 列）⇒ 同日每行相同，与上文告警段口径一致 |
| `alerts_sent` | `agent_alerts_sent` | 同日计数（表无 sync 列） |
| `log_clean` | 该 Task 日志文件 | 从文件末尾往前找**同一 date（及 sync）**的最后一条可解析 JSON 的 `clean`；文件不存在 / 无匹配 / 无布尔 `clean` ⇒ `null`。**最后一行不可解析**（写到一半崩了）且该 sync 最新一条带日期的记录正是本日 ⇒ `null`（不让更早的 clean 行冒充）；若最新带日期记录是更晚的日期，则本日不受影响。**最后一行可解析但 `ok:false` 且无布尔 `clean`**（sidecar 的 fatal 一行）且最新带日期记录正是本日 ⇒ `false`（失败的重跑不能被跳过） |

`status`：

- `missing`：该 `(date,sync)` 在 `org_agenda` **没有任何行**（`reasons` 以
  `agenda_missing` 开头）；
- `unclean`：任一成立 —— `agenda.failed>0`（`agenda_failed`）、
  `agenda.pending>0`（`agenda_pending`）、`orders.filled>0`（`orders_filled`，
  **`--allow-live-fills` 时不算阻断**）、
  `risk_state != normal`（`risk_state_reduce_only` / `risk_state_halt_all` /
  `risk_state`）、`dead_letters>0`（`dead_letters`）、`log_clean is False`
  （`log_unclean`）；
- 否则 `clean`。单个 `log_clean is None` **不阻断**，只记 `log_missing`
  （顶层 `days_with_missing_log` 按「至少一个 sync 无日志的日期」计数）。

日判决：五个 sync 全 `clean` 且当日 `orders.filled==0`（`--allow-live-fills`
时豁免；死信总数仍须为 0）⇒ `clean`。**但若该日五个 sync 的日志全为 `null`**（目录不存在 / 指错 / 已轮转）
⇒ 该日 `unclean`，`reasons` 加 `logs_missing`，顶层 `notes` 也记
`logs_missing`：没有日志证据的一天不能靠议程单独判绿。`clean_days=N/M` 是
干净日数 / 窗口天数。

### 输出与退出码

- 默认逐日 5 行表格 + 每日 `DAY` 行 + 一行 `clean_days=N/M`；`--json` 打印
  一个对象：`{"window":[...],"days":[...],"clean_days":N,"required":5,
  "ok":bool,"notes":[...],"days_with_missing_log":n}`。
- `ok` = 窗口长度**等于请求的 `--days`**、至少 5 个交易日，且整个窗口每天都
  干净 ⇒ 退出码 `0`；否则 `1`；`--days < 1`（或 `--end-date` 非法）⇒ `2`。
  **`--days 3` 永远不可能 `ok`**（五个干净交易日是硬要求）；**短窗口也永远不
  `ok`**：`found 3 of 5` 是证据不足，不是三天干净。
- `--allow-live-fills`（默认关）：用于 `--live` 已开启的窗口。
  `OrderFilled > 0` 是 live 的**预期**成交，不再把该行/当天判成 unclean，但
  成交仍然计数、仍然出现在 `orders` / `orders_filled` 与行 `reasons` 的
  `orders_filled` 里；其他阻断项（agenda、risk、死信、日志）照常生效。
  **激活前的五日影子 gate 必须不带这个开关**（影子日不允许成交）。

### 只读与日志累积

- 控制库用 `file:...?mode=ro` + `PRAGMA query_only=ON` 打开；**文件不存在时
  直接按「所有表都缺失」处理，绝不创建**（`notes` 记 `control_db_missing`）。
  文件存在但不是可用的 SQLite 库（打开后 `sqlite_master` 读失败）⇒ 同样按
  「所有表都缺失」处理，`notes` 记 `control_db_unreadable`。两者都不抛、退出码
  仍为 `1`。缺失的表按 0 / `normal` 处理，不抛。
- 日志文件按任务**跨天追加**（上文已说明不轮转），因此核验器按 `date`
  （及 `sync`）匹配、取**最新**一条；无法归属的行（例如没有 `date` 的 fatal
  一行 JSON）不会遮蔽更早日期的已记录判决；**最后一行不可解析**时按上表
  `log_clean` 的截断规则处理（只作废该文件最新的那个日期，不作废更早日期）。
- 不 import 组织运行时、不联网、不写任何库或文件。

## 下单前交易所规则校验与真实数据健康（P2 / P3）

### `pretrade.check`：组织层确定性校验

`execution_trader` 在 `sizer.resolve_price(...)` **之后**、`size_order_with_reason`
**之前**调用 `src/agent/pretrade.py::check(market_conn, symbol, side, price,
trade_date) -> (ok, code, detail)`。不通过 ⇒ 写
`ExecutionReport {success:false, reason:"pretrade:<code>", detail:"..."}`
并直接返回，**绝不调用** `gateway_adapter.submit_signal`。券商代码不改（直投
通路的校验由券商负责人另做）。

判定顺序与码（`detail` 里带原值，便于复核）：

| # | 条件 | code |
|---|------|------|
| 1 | `market_conn` 为空，或缺 `stock_daily(code,date,volume)` / `stocks(code)` | `no_market_data` |
| 2 | ST（PIT）且 `side=BUY` | `st_buy_forbidden`（SELL 放行） |
| 2 | ST 判不了（`is_st_by_name` 给 `UNKNOWN`：历史日期无 ST 源 / 无 `name` 列）且 BUY | `st_unknown` |
| 2 | `stocks` 无该 code 行，或查询抛 `sqlite3.Error`，且 BUY | `st_check_error` |
| 3 | 无 `date <= trade_date` 的行情行 | `no_quote` |
| 3 | 该行 `volume` 为 0/NULL（双向） | `suspended` |
| 3 | 该行日期距 `trade_date` 超过 **10 个自然日** | `stale_quote` |
| 3 | `require_today_quote=True`（live）且既无当日日线行、也无当日分钟 bar | `no_today_quote`（`detail` 带行情日期） |
| 4 | `price <= 0`/不可解析 | `no_price` |
| 4 | 越价格带 | `price_limit`（`detail` = `price=… band=[down,up]`） |
| 4 | 参考价不可用（当日行的 `pre_close` / T-1 行的 `close`） | `no_pre_close` / `no_close` |
| 5 | 收盘 == `limit_up` 且 BUY / 收盘 == `limit_down` 且 SELL（**仅当行情行日期 == `trade_date`**） | `limit_up_locked` / `limit_down_locked` |

ST 判定（PIT）：`stocks.is_st=1` 或
`st_filter.is_st_by_name(name, as_of=trade_date, today=today)`。**存 0 不证明任何事**——
`is_st` 是从不填充的死列，0/NULL 仍交给名字前缀（`*ST`/`ST`/`SST`/`S*ST`）判；
历史时点无 ST 源 ⇒ `UNKNOWN` ⇒ 买入拒绝（`st_unknown`）。缺行/读失败同样拒绝买入
（`st_check_error`）——⛔ 绝不把「不知道」写成「不是 ST」。SELL 不受 ST 三条拦截。

时钟 `today`：`check(..., today=...)` 是 ST 时点判定的参照日。
`execution_trader` 传 **`today=trade_date`** —— 把库里当前名字当作**该交易日当时**的值，
这是历史重放的**有界前视**（换来「历史日不一律拒买」；⚠ 不是「判过了它不是 ST」，
名字前缀为真时照样拒）。不传 `today` ⇒ 用墙钟：任何历史 `trade_date` 都会 `UNKNOWN`。
⇒ 判决是**输入的函数**，不随机器时钟漂移（测试用固定 `today` 钉住）。

价格带口径（**参考日**是关键）：幅度 = 参考价 × (1 ± 板别幅度)，带边缘留 0.1% 容差
（真实限价按 0.01 舍入）。参考价按**有没有当日行情行**分两种：

- 该行日期 **== `trade_date`**（有当日 bar）⇒ 用它自己的 `limit_up`/`limit_down`
  （两者都为正时），否则用它自己的 `pre_close`；缺失 ⇒ `no_pre_close`。
- 该行日期 **< `trade_date`**（尚无当日 bar，最新行是 T-1）⇒ 用该行的 **`close`**
  （= 今天的昨收）作参考价；⚠ 它的 `pre_close` 是 **T-2** 收盘、它的
  `limit_up/down` 描述的是 **T-1**，两者都**不**用于今天的带。`close` 不可用 ⇒ `no_close`。
  例：T-1 行 close 10.0 / pre_close 10.55 ⇒ 带 = **[9.0, 11.0]**（旧写法给
  **[9.495, 11.605]**，是拿 T-2 收盘算的，已作废）。

**ST 只把主板收窄到 5%**：`688`,`689`,`300`,`301` 即使 ST 仍是 20%；`8*`,`4*`,`92*`
即使 ST 仍是 30%；其余非 ST 10%。未知即拒绝，不跳过。⚠ ST 状态为 `unknown`/`error` 时
**按 ST 取更窄的幅度**
（缺一个 `stocks` 读不出来时，不会悄悄退回主板 10%）。

⚠ ST 的 BUY 在第 2 条就被拒，因此 ST 的 5% 带只能从 **SELL** 观察到。

涨跌停锁用**当日最新价**判：有当日分钟 bar 就用 bar 价；没有 bar 但有当日日线
行就用该行 `close`；两者都没有（隔了缺口）不判锁，通过的单子 `detail` 记
`skipped:no_today_quote`（其余通过记 `ok`）。限价边：行内 `limit_up/down` 两者
都有就用它们（交易所价）；任一为空（⚠ 实测生产**全是 NULL**）⇒ 用
`round(ref × (1 ± 幅度), 2)` 现算，比较容差 1e-6。
⚠ **收盘后 15:00–15:15 的 live 窗口**：当日 `stock_daily` 行已落（今天约 4000 只），
但它的 `limit_up` 仍为空 ⇒ 必须用同一根 bar（或当日收盘）对**现算的取整边**判锁，
否则**封死的涨停照样能被买入**（实测旧逻辑返回 `(True,'','ok')`）。

**live 额外闸**：`execution_trader` 在 `shadow=False` 时传
`require_today_quote=True`。盘中最新日线是 T-1（当日 `stock_daily` 行要到收盘后
~15:25 才落），而 PIT 快照 15:00 后 900 s 就过期 ⇒ 若只认日线，14:45 的 live 决策
**永远成交不了**。所以：

- live 下**总是**去 bar 连接（sidecar 的 `Wave1Handlers(bars_conn=...)`）取
  **同一交易日**的最新一根 bar（当日日线行存在时也要取：锁要用它）；没有当日日线
  行时它是**必需**的。查**两张表**：`minute_bars` 与 `minute_bars_5m`，
  取 `timestamp`/`ts` 最新的那一根。实测 schema（只读查过本机库）：
  `minute_bars(code, timestamp, open, high, low, close, volume, amount)`，
  stamp 形如 `'2026-12-01 14:33:00'`（**无 date 列**，日期由 `timestamp` 的前
  10 个字符推出）；`minute_bars_5m(code, ts, ..., close, vol, amount)`
  （注意是 `ts`/`vol`）。列名自适应 `symbol`/`code`、`ts`/`time`/`timestamp`、
  `price`/`close`、`volume`/`vol`；表或列缺失 ⇒ 当作「没有今日报价」，⛔ 不抛。
- 找到 ⇒ 用它当**今天**的报价：`volume<=0/缺失` ⇒ `suspended`；
  bar 价对**交易所的取整限价** `round(ref*(1±pct), 2)` 比较（半 tick 容差 1e-6）：
  `>= 上沿 - 1e-6` 且 BUY ⇒ `limit_up_locked`，SELL 在 `<= 下沿 + 1e-6`
  ⇒ `limit_down_locked`；否则通过（`detail` 记 `ok`）。
  例：ref 10.23、10% ⇒ 交易所价 **11.25 / 9.21**（未取整 11.253 / 9.207）⇒ 一根
  11.25 的 bar 锁 BUY，11.24 不锁；9.21 的 bar 锁 SELL，9.22 不锁。
- 找不到 ⇒ 买卖两侧都拒 `no_today_quote`。
- ⚠ **带仍然只用 T-1 收盘算**，⛔ 不拿分钟价当参考价；但 live 的**成交价**是
  `pretrade.live_price(...)`（同日最新 bar 的 `close`），经 `limit_price` 绑定进
  意图 —— live ⛔ 不回退到 sizer 的 T-1 价；拿不到 bar 价就由上面的闸拒
  `no_today_quote`。shadow 仍用 sizer 价。
- shadow 不设此闸，只记录（`skipped:no_today_quote`）。

**激活前置条件（live 的当日 bar 覆盖）**：live 要求**该 symbol 当天有分钟 bar**。
实测（2026-12-01 14:36）：`minute_bars` 当日 **10,897 根 / 3,791 个 code**；
⚠ **600000 当天 0 根**（最后一根 **2026-11-13**）⇒ 规则臂的占位标的**无法**
live 成交，闸拒绝它是**正确**行为。⇒ 激活前 PM 的选股宇宙必须是**当日有 bar 的**
标的。`--llm` 提案的候选宇宙（`llm_proposal._candidates`，最新 `stock_daily`
日按 `amount` 排序）现在是**可过滤的**：`propose_from_llm(..., universe_filter=)`。
sidecar 在 **live** 时传
`lambda symbol: pretrade.live_price(bar_conn, symbol, trade_date) is not None`
⇒ 无当日 bar 的票（如 600000）在**取前 N 之前**就被剔掉，模型看不到它们；
**shadow 传 `None`**（宇宙不变）。过滤后为空 ⇒ prompt 里 `candidates: []`，模型
不给提案 ⇒ 走既有 abstain 路径（`llm_schema_invalid`），不会对未覆盖标的下单。
⚠ 残余：模型仍可能**幻觉**出一个不在候选表里的 symbol；那道防线是 pretrade 的
`no_today_quote` / 价格带，不是候选过滤。

下单价格绑定：`execution_trader` 把校验过的 `price` 作为
`intent_kwargs["limit_price"]` 且 `order_type="LIMIT"` 传给网关（与 shadow 无关；
ShadowBroker 不成交、只记录该价），⇒ 券商不可能按另一个价格成交。

### `data_steward`：真实 `DataHealthReport`

payload 为 `{"ok": bool, "trade_date": ..., "checks":[{"name","ok","detail"}]}`，
任一 check 失败 ⇒ `ok=false`；风险官的读法**不变**（`ok is False` ⇒
`data_health` 拒绝；缺失/非布尔 ⇒ `skipped:no_data_health`）。

| check | 失败条件 | detail 样例 |
|-------|----------|-------------|
| `market` | `market_conn` 为空 | `market:missing` |
| `stock_daily` | 表不可读 | `stock_daily:missing` |
| `stock_daily` | `MAX(date) <= trade_date` 的最新日 **< 上一交易日**（严格早于 `trade_date` 的那个交易日） | `stock_daily:lag:2026-11-28` |
| `stock_daily` | `MAX(date)` 不是可解析的日期（无法判新鲜） | `stock_daily:unreadable:2026-11-3x` |
| `stock_daily_rows` | 该最新日行数 < **100**（防「只有几行」冒充新鲜） | `stock_daily:sparse:50` |
| `stocks` | 表不可读 / 行数 < **1000** | `stocks:missing` / `stocks:sparse:999` |

⚠ 阈值是**行数**口径，⛔ 不是覆盖率：100 行可能只是 100 只票，不保证等于全市场横截面；
1000 行同理。它挡的是「只有几行被当新鲜」，不证明「宇宙完整」。

日历取不到（构造失败或对象无 `prev_trading_day`）⇒ `calendar` check 记
`skipped:no_calendar`（**不**失败，也不抛）。日历可通过
`Wave1Handlers(..., calendar=...)` 注入（测试不建真日历）。
上一交易日取 `prev_trading_day(trade_date - 1 天)`——`prev_trading_day`
对交易日会原样返回入参，直接传 `trade_date` 会把「昨天的数据」判成滞后。

## 周度复核（weekly review，C8）

五日记分卡回答「每个 sync 干不干净」；周度复核在此之上补两样人每周要看的东西：
夜里运行时**自己写下**的审计（`agent_artifacts`）与账户净值路径
（`sim_daily_snapshots`）。计分卡**原样复用**：`build_report(...)` 的完整结果
嵌在 `shadow` 下，本脚本不重算任何一行判决。

```bash
"$PY311" -X utf8 scripts/agent_org_weekly_review.py \
  [--control-db PATH] [--market-db PATH] [--log-dir PATH] \
  [--days 5] [--end-date YYYY-MM-DD] [--json] [--no-allow-live-fills]
```

- 默认库：控制库 `<EXCLUDED_DATA_ROOT>\database\agent_events.db`、行情库
  `<EXCLUDED_DATA_ROOT>\database\market_data.db`、日志目录 `<repo>\logs\agent_org`；
  `--days` / `--end-date` / 日历口径与上面的五日记分卡**完全一致**（同一个
  `build_report`，同一个日历注入点）。
- `--allow-live-fills` **本脚本默认开**（周度复核常覆盖 live 窗口）；要跑激活前
  的影子 gate 请显式 `--no-allow-live-fills`。计分卡自己的默认仍是关。

输出（`--json`）：

```json
{"window": ["..."],
 "shadow": {"window": ["..."], "days": [...], "clean_days": N, "required": 5,
            "ok": bool, "notes": [...], "days_with_missing_log": n},
 "meta_audit": [{"date": "...", "ok": true, "findings": []}],
 "learning":   [{"date": "...", "predictions": {"events": 0, "scored": 0,
                                                "pending": 0, "brier": null,
                                                "buckets": [...]}}],
 "nav": {"start": 100000.0, "end": 102000.0, "ret": 0.02,
         "max_drawdown": 0.019802},
 "notes": ["..."]}
```

### `meta_audit` / `learning` 口径

- 每个**窗口交易日**一条，顺序同 `window`。取 `agent_artifacts` 中
  `type='MetaAuditReport'` 的 `payload.ok` / `payload.findings`，与
  `type='LearningReport'` 的 `payload.predictions`。
- 归属日期按权威度取：`payload.trade_date`（LearningReport 自带）⇒
  `effect_id` 的前缀（sidecar 的 message id 是
  `<trade_date>:<sync>:<step>:<agent>`，MetaAuditReport 靠它）⇒
  `as_of[:10]`。**`as_of` 是墙钟**：夜里跨 UTC 零点的 run 若按它归属会记到
  第二天，所以只作兜底。
- 同一天同一类型有多份（重试/换 step）⇒ 取 `as_of`/`created_at` 最新的一份，
  `notes` 记 `meta_audit_duplicate:<date>` / `learning_duplicate:<date>`。
- 某天没有产物 ⇒ 该条仍是显式 `{"date": ..., "ok": null, "findings": null}`
  （learning 同理），并在 `notes` 用一条
  `meta_audit_missing:<date>,...` / `learning_missing:<date>,...` 汇总；
  **不省略、不补零**。`agent_artifacts` 整表缺失 ⇒ `meta_audit`/`learning`
  为 `null` + `agent_artifacts_missing`。payload 解析失败 ⇒
  `*_payload_unreadable:<date>`。

### `nav` 口径

- `agent_paper` 在 `sim_portfolios` 里**按名字**解析 id（不是写死 3）；快照只取
  `window[0] <= date <= window[-1]` 的行，窗口外的旧行不会挪动起点。
- `start`/`end` = 窗口内首/末 `total_value`；`ret = end/start - 1`；
  `max_drawdown = max((running_peak - value) / running_peak)`，从首个值起算、
  是**正的分数**（与 `src/simulation/metrics._compute_max_drawdown` 同口径）：
  单调上涨序列为 `0.0`，不是负数。
- 只有一个快照 ⇒ `ret=0.0, max_drawdown=0.0` + `nav_single_point`；
  `start=0` ⇒ `ret=null` + `nav_start_zero`。没有快照 ⇒ `nav=null` +
  `nav_no_snapshots`。缺表/缺库/缺组合分别记 `sim_portfolios_missing` /
  `sim_daily_snapshots_missing` / `market_db_missing` / `market_db_unreadable` /
  `agent_paper_portfolio_missing`，一律 `null` 不抛。

### 输出与退出码

- 人类可读输出逐日一行（meta 的 `ok`、findings 条数、learning 的
  `events/scored/brier`、计分卡日判决），再一行 `nav:`，最后
  `clean_days=N/M` 与两列 note（本脚本的 `note:`、计分卡的 `shadow note:`）。
- 退出码只看计分卡：`shadow.ok`（窗口长度 = `--days`、≥5 个交易日、每天干净）
  ⇒ `0`，否则 `1`；`--days < 1` 或 `--end-date` 非法 ⇒ `2`。
  **审计 findings 与 NAV 是观测，不改变退出码**（一周里有 finding 不代表
  五日 gate 失败；gate 失败也不因 NAV 好看而变绿）。
- 两个库都用 `file:...?mode=ro` + `PRAGMA query_only=ON` 打开；文件不存在
  ⇒ 按缺失处理、**绝不创建**；不联网、不写库、不写文件。

## 分钟线采集任务（`FinAgent_Org_MinuteCollect`）

严格激活闸要求当日 **≥5,000 只、每只 ≥20 根**。`minute_bars` 原来只靠
`web_server` / `trading_daemon` 进程内的全宇宙采集 ⇒ 进程不在就没有分钟线。
第六个计划任务把这条通路独立出来；它**不要求** web_server / daemon 存活。

### 调度

- 任务名：`FinAgent_Org_MinuteCollect`（`kind="collector"`，XML-only）。
- 两个 `CalendarTrigger`（MON–FRI）：`09:25` 与 `12:55`；每个带
  `<Repetition><Interval>PT5M</Interval><Duration>PT2H10M</Duration>
  <StopAtDurationEnd>true</StopAtDurationEnd></Repetition>`
  （09:25+2h10m = 11:35，12:55+2h10m = 15:05）。
- Action 的 wrapper 调
  `python -X utf8 scripts/agent_minute_collect.py --sweep-seconds 150
  --until 11:35,15:05 --control-db ... --market-db ... --minute-bars-db ...`。
  `--until` 取「启动时刻之后第一个边界」：09:25 启动取 11:35，12:55 启动取
  15:05。flags（`--sweep-seconds` / `--until` / 三个库路径）全部在 wrapper 里，
  XML 的 Action 仍只是 `cmd.exe /c "<wrapper>"`（`/TR` ≈ 70 字符，< 261）。
- `ExecutionTimeLimit` **按 kind 区分**：五个 sidecar 任务仍是 `PT20M`；
  collector 是 `PT2H30M`（覆盖更长的 2h10m 下午窗口 + 余量）。沿用 PT20M 会
  让 Task Scheduler 每 20 分钟把 sweep 进程杀掉重来。
- `MultipleInstancesPolicy=IgnoreNew` ⇒ PT5M 的重复**不是心跳**：上一个进程
  还活着时新实例被丢弃，它只是**崩溃重启**。进程自己会在边界处退出 0。
- 该任务**没有** `--sync` / `--live` / `--llm` / `--notify` / `--date`：它不
  派发 org 步骤、不下单、不写 `sim_*`。
- `--register-mode cli` 不能表达 Repetition ⇒ `register` 对含 collector 的
  任务**直接拒绝**（rc 2，不写任何 wrapper），而不是注册一个没有重复的任务。
  用默认的 `--register-mode xml`：

```powershell
python -X utf8 scripts/agent_org_schedule.py --action register            # 6 个任务
python -X utf8 scripts/agent_org_schedule.py --action print      # 干跑，不执行
python -X utf8 scripts/agent_org_schedule.py --action list       # present: 6/6
```

### 采集行为（`src/ml/minute_collector.py::collect_batches`）

- 每请求 ≤ **50** 个代码（`BATCH_SIZE`）。
- **空批 / 异常 / 超时重试 1 次**（`retries=1`）；仍失败计入
  `batches_failed`，**不抛、不挂整轮**。
- 每请求外层超时默认 **15s**（线程 + `join(timeout)`；脚本参数
  `--request-timeout` 最小 5s，0 被拒绝 rc 2）。被放弃的线程随进程退出回收
  （与 `source_chain` 同一权衡）。
- **每轮总预算 240s**（`DEFAULT_ROUND_DEADLINE_SECONDS`，可在
  `collect_batches` / `collect_full_universe` 覆写）：即使源全挂（158 批 × 2 次
  × 15s ≈ 79 分钟），一轮也会在 240s 前停下，daemon 的 900s 卡死检测不会在
  同一刻再起第二条全宇宙线程。stats 里 `deadline_hit` 标记本轮是否被这个上限
  截断。
- 批次顺序按 `minute_of_day % 批次数` **确定性轮转**（有持久游标时以游标为
  准）。排序后的宇宙里 `6xxxxx`（含 600000）在尾部；轮转让「一轮被截断」时
  不会永远只收到前缀。
- 每轮写一行 `minute_coverage_daily`：

| 列 | 含义 |
|---|---|
| `date` | 采集日（本地） |
| `run_ts` | 本轮开始时间，ISO 微秒；主键 `(date, run_ts)`，重跑同轮幂等 |
| `expected_codes` | 全宇宙可交易代码数（`stocks` 表口径，7,899 量级）；**游标轮也写全量**，不是本轮请求数 |
| `returned_codes` | **本轮**行情里去重后的代码数（不是当日累计覆盖） |
| `batches_ok` / `batches_failed` | 本轮成功的批 / 重试后仍失败的批 |
| `last_cursor` | 下一轮应从哪个批号开始（`(index+1) % 批次数`） |

- `minute_bars.timestamp` 用**本轮开始时刻**（`now`），不是每批的实际抓取时刻
  ⇒ 一轮内靠后的批次最多被打早 **sweep-seconds（计划任务 150s）**。快照级数据
  可接受；别拿它做秒级时序。格式固定为 `%Y-%m-%d %H:%M`（无秒），与
  `web_server::_minute_heartbeat_stale` 的严格解析一致。
- `collect_full_universe()` 保持旧契约（成功返回行情 DataFrame，失败 `None`），
  覆盖行在 `df.attrs["collection"]`；`validate_minute_coverage` 不变，仍是闸。
- daemon 的 5 分钟节流调用也会写覆盖表；独立脚本只是同一函数的进程外驱动。

### 独立脚本（`scripts/agent_minute_collect.py`）

- 一次进程内循环：每轮 ≤ `--sweep-seconds`（默认 180；计划任务传 150），
  从 `minute_coverage_daily.last_cursor` 续跑，轮间 pause
  `--interround-seconds`（默认 5）。
- 每轮向 stdout 打一行 JSON（`event=sweep`），结束时一行
  `event=summary`；计划任务的 wrapper 把 stdout/stderr 追加到
  `logs/agent_org/FinAgent_Org_MinuteCollect.log`。
- **非交易日 / 09:25–11:35、12:55–15:05 之外 / 已过最后一个 `--until`**
  ⇒ 直接退出 **0**，summary 里 `status=skipped` + `reason`
  （`non_trading_day` / `outside_session` / `past_until`）。周末跑一次不是故障。
- 宇宙库读不到 / 宇宙为空 ⇒ `status=error` + 退出码 **2**（不静默跳过）。
- `--control-db` 只为与 sidecar 命令行对齐而接受，**不打开**：采集只写
  `--minute-bars-db` 的 `minute_bars` 与 `minute_coverage_daily`。

### 验证

```powershell
# 干跑：不执行、不写文件
python -X utf8 scripts/agent_org_schedule.py --action print

# 覆盖表（只读）
python -X utf8 -c "import sqlite3;c=sqlite3.connect(r'<EXCLUDED_DATA_ROOT>\minute_bars.db');print(*c.execute('SELECT date,run_ts,expected_codes,returned_codes,batches_ok,batches_failed,last_cursor FROM minute_coverage_daily ORDER BY run_ts DESC LIMIT 10').fetchall(),sep='\n')"

# 当日闸（口径不变）
python -X utf8 -c "from src.ml.minute_collector import MinuteBarCollector as M;print(M().validate_minute_coverage())"
```

## Live 安全核心（C1，2026-12-01）

以下规则对 `--live` 生效；同步窗口对影子与 live 同时生效。全部为**失败关闭**。

### 1. 交易所规则（`src/agent/pretrade.py`）

- **主板 ST 生效日**：`trade_date < 2026-07-06` ⇒ 5%，`>= 2026-07-06` ⇒ 10%。
  创业板/科创板 ST 仍 20%，北交所 ST 仍 30%。**无交易日参数时按 5%**（不能
  定日期的带不得放水）。
- **ETF/债**（代码 `5`/`1` 开头）不按股票板块：固定 10%，ST 标记不收窄。
- **新股**：`stocks.list_date` 起算的**交易日数 ≤ 5**（`TradingCalendar`，
  含上市首日）⇒ 只免**涨跌幅与锁判**，返回 `(True, "", "skipped:new_listing")`；
  报价/停牌/价格检查照常（无报价 ⇒ `no_quote`，量 0 ⇒ `suspended`）。
  若日历已加载范围覆盖不到 `[list_date, trade_date]`，截断计数不可信 ⇒
  按普通带处理，detail 带 `calendar_range_truncated`（失败关闭）。
  `list_date` 为 NULL ⇒ 按普通带处理，detail 带 `list_date=null`。列不存在 ⇒
  不做任何声明（老 fixture 行为不变）。
- **退市（PIT）**：仅当 `delist_date <= trade_date` 视为已退市；BUY ⇒
  `(False, "delisted")`，**SELL 放行**（detail 带 `delisted_sell`），已持仓可以
  退出。未来生效的退市日期不拦当日交易。

### 2. 单只行情年龄（治「旧价借新水位」）

- `pretrade.live_price(..., now=...)` / `check(..., now=...)` 的 `now` 一旦给出，
  该 **symbol 自己** 的最新同分钟 bar 比 `now` 旧 **> 900s**
  （`kill_switch.SOURCE_MAX_AGE_SECONDS["minute_bars"]`）⇒ 拒绝，reason
  `pretrade:stale_today_quote`（与 `no_today_quote` 区分）。
- **未来时间戳同样无效**：比 `now` 超前 **> 60s**（`_BAR_FUTURE_SKEW_SECONDS`，
  与 `pit_snapshot.is_fresh` 的 future skew 一致）即判 stale；不足 1 分钟的
  时钟偏差容忍。
- 时钟是**每次调用时求值**的 callable（`Wave1Handlers(now_fn=...)` →
  `execution_trader` → `live_price`/`check`/gateway），⛔ 不是 run 开始时
  捕获的常量。不给 `now`/`now_fn` ⇒ 用**墙钟**（`decision_ledger.utc_now`），
  **不跳过**年龄规则。侧车生产即墙钟；`--now` 只钉窗口。

### 3. sync 运行窗口（治补跑毒化次日）

- 本地时钟窗口：preopen 07:00–09:30 · midday 11:00–13:30 ·
  decision 13:30–15:30 · close 17:00–19:30 · night 19:30–23:30。
- 窗口外 ⇒ **rc 2、零步骤、不建任何表**；JSON 带
  `"note": "outside_sync_window"`，stderr 同时打印。影子与 live 都拒绝；
  Task Scheduler 的 `StartWhenAvailable` 补跑**一律丢弃，不重放**。
- 边界**精确到秒**：09:30:00 在内、09:30:01 在外（其余窗口同理）。
- `--now <ISO8601>` 可钉住判定时钟，**仅限影子/诊断**；生产默认本地墙钟。
  与 `--live` 同用 ⇒ rc 2 `now_not_allowed_live`（live 守卫必须读墙钟）。

### 4. halt 可清除语义（`kill_switch.clearable_halt`）

- 某 `scope` 存在 `HaltTriggered`，且它**晚于**最近一次
  `RiskStateChanged{state=NORMAL, approver="human", account=scope}`（按
  `event_id` 排序，不按文本 `ts`）⇒ `True`（仍拦）。恢复是**按账户**的：
  另一个账户的人工 NORMAL **不能**清除本账户的 halt。
- 缺失/不可读 `agent_events` ⇒ `True`（失败关闭）。
- 侧车 live 启动早检：`risk_state.get_state != NORMAL` **或**
  `clearable_halt(scope=account) is True` ⇒ rc 2。自动恢复不写入
  `approver`，因此**不能**清除人工 halt。
- 注意：改动前写入的历史 `RiskStateChanged` 没有 `approver` 字段 ⇒
  不能清除 halt（失败关闭）；需要重新走一次人工 break-glass。

### 5. live 日历范围

- live 且 `trade_date` 超出 `TradingCalendar` 已加载范围，或日历是
  `is_fallback` ⇒ rc 2，错误含 `calendar_out_of_range`；`--force`
  **不能**覆盖此条。影子保持「继续 + note」。

### 6. live 只做当日

- live（CLI 与直接 `run()` 两条入口）要求 `trade_date` 等于**本地墙钟**的
  当天日期；否则 rc 2，错误含 `live_trade_date_not_today`，且在任何 DB
  打开之前拒绝。CLI 的 `--live` 不接受 `--now`（`now_not_allowed_live`），
  所以 live 无法用注入时钟伪装成当日。
- 影子不受此限：补算昨天的 sync 仍可运行。

### 7. live 候选宇宙

- live 的 LLM 候选过滤只放**股票板块**（`0`/`3`/`6`/`8` 前缀）；ETF/债
  （`5`/`1`）即使有新鲜同分钟 bar 也不进入 live 候选。影子仍按原带计算
  它们（`limit_pct` 对 `5`/`1` 返回 10%）。

### 验证

```powershell
python -m pytest tests/test_pretrade.py tests/test_org_daily_sidecar.py `
  tests/test_org_handlers.py tests/test_org_live_switch.py `
  tests/test_end_to_end_shadow_day.py -q
```

## 演练 D：kill-switch 停机路径（temp-only，C6）

`scripts/agent_org_drill_d.py` 用**一次性临时库**证明停机链路，不碰生产库：

```bash
"$PY311" -X utf8 scripts/agent_org_drill_d.py [--tmp-root DIR] [--now ISO] [--json]
```

- **三条闸**：临时 control 库（`agent_events` + 一条 1 小时前的 `minute_bars`
  `data_snapshots` 水位）+ 临时 market 库（峰值 100,000 → 当前 82,000，即回撤
  18%；当日 -4%）。`check_kill_switch` 必须同时给出
  `drawdown:0.1800>0.15`、`daily_loss:-0.0400<-0.03`、`stale_snapshot:<ts>`。
  断言按**完整字符串**比对（不是前缀）：夹具若不再插水位、reason 变成
  `stale_snapshot:missing`，演练必须变红。限是**严格不等式**（`> 15%`、
  `< -3%`，恰好等于不算破限），情景值严格越过。注意：这份夹具**不能**区分
  `>` 与 `>=`（放宽成 `>=` 在这里仍会触发）；要测边界本身需要恰好落在限上的
  夹具，不在本演练范围。
- **halt 与清除**：`halt()` 后 `is_halted`、`clearable_halt` 都为真；一次
  **自动**的 `RiskStateChanged{NORMAL}`（无 `approver`）**不会**清除；之后一次
  **人类** `risk_state.set_state(NORMAL, approver="human")` 才让它变为假。
- **硬拒（rc 2，先于任何 open）**：`--tmp-root` 解析后落在 `<EXCLUDED_DATA_ROOT>`
  之下 ⇒ 拒绝。判据先做 Windows 规范化再比较：剥掉 `\\?\` / `\\?\UNC\`
  长路径前缀、每段去掉尾随空格与点、`resolve()` 展开相对路径与 `..`、双方
  `normcase`，并按**路径分量**判边界（`<EXCLUDED_DATA_ROOT>2` 不算在
  `<EXCLUDED_DATA_ROOT>` 之下）。**任何规范化失败一律拒绝（fail-closed）**。
  `--tmp-root` 的父目录不存在 ⇒ 拒绝（不递归创建）；`--tmp-root` 是文件 ⇒
  拒绝；`--now` 不带时区 ⇒ 拒绝。拒绝时**不创建任何文件**。测试覆盖：尾随
  空格、`\\?\` 前缀、大写变体、相对 `..\` 路径、fail-closed 输入。
- **临时库不变**：drill 先建 `seed/` 两个夹具库并记 sha256，所有写入都在
  `run/` 的副本上；结束时重新哈希 `seed/`，`seed_dbs_byte_identical` 必须为真。
  每次运行在 `--tmp-root` 下新建 `drill-<hex>/`，不覆盖调用方已有文件；重复
  运行得到两个互不影响目录。
- **退出码**：`0` 全部断言通过 · `1` 有断言失败（或意外异常）· `2` 拒绝/配置
  错。rc 0 必须是被量出来的：把 `check_kill_switch` 打成返回空表 ⇒ 三条
  reason 断言同时红、rc=1（测试里有这条负控）。

## 执行对账 finding（`orders_unreconciled`，C6）

`meta_auditor`（night，Wave 3）在原有审计之外增加一项**执行对账**：

- `execution_reports_ok` = 当天 `agent_messages`（`effect_id == message_id`）上
  `payload["success"] is true` 的 `ExecutionReport` 条数；
- `order_fills` = 当天（`ts LIKE '<trade_date>%'`）且 `payload["account"] ==
  被审账户` 的 `OrderFilled` 事件数；
- 两者不相等 ⇒ `orders_unreconciled`（**high**），detail 为
  `success_reports=<n>;fills=<m>`；相等 ⇒ 不产生 finding。方向是对称的：
  「有一份成功报告却无 fill」与「有一条 fill 却无成功报告」都会报。
- 影子路径里两侧都是 0（ShadowBroker 不写 `OrderFilled`，执行报告是
  `success:false`）⇒ 该 finding 在影子里不会误报；live 纸面成交
  （1 份 success 报告 + 1 条 fill）也不报。
- 对账只在**两侧都可读**时进行：任一侧不可读 ⇒ 记 `unavailable:<table>`
  （medium），**不**拿 0 去和真实计数比，避免制造假的不一致。
- **两侧都按被审账户过滤**：报告侧读 `payload.account`，缺失时默认被审账户
  （旧报告没有该字段）；fill 侧读 `payload.account`。其他账户的 fill / 报告、
  `success:false` 的报告、其他 trade_date 的报告都不计入（测试里都是负控）。
- `counts` 新增两个键 `execution_reports_ok` / `order_fills`（位置在
  `dead_letters` 之后）。

### 验证

```powershell
python -m pytest tests/test_agent_org_drill_d.py tests/test_wave3_agents.py -q
```

## 每日闸任务（`FinAgent_Org_Gate`，C4）

21:30（MON-FRI，夜盘 sync 之后）的第七个计划任务。它只判**当天**五个 sync 的
成败，失败时告警并在武装窗口生效期间自动降级；干净日静默（窗口临近到期除外）。

### 任务与命令

```
FinAgent_Org_Gate   21:30  MON-FRI
python -X utf8 scripts/agent_org_daily_gate.py \
  --control-db <agent_events.db> --market-db <market_data.db> \
  --log-dir <repo>/logs/agent_org
```

- **没有** `--sync`、`--live`、`--llm`、`--notify`、`--date`；它是 `kind="gate"`，
  不是 sidecar。`--market-db` 由计划任务**显式传入**（与 go-live 同一个
  `market_data.db`），非默认行情库也会被 honor。执行上限 `PT20M`，普通每周
  触发器（无重复）。
- **运行窗口 20:30–23:30（本地钟）**：窗口外 ⇒ `status=skipped_outside_window`、
  rc 0、只追加一行 JSONL，**不判决、不告警、不降级**。任务带
  `StartWhenAvailable`，这条专治「21:30 漏跑、次日 08:30 补跑」把空日判成
  failed 并撤销窗口。`--now` 可注入（注入值的钟点即按本地解释）。
- `agent_org_schedule.py --action print/list` 现在覆盖**七个**任务（五个 sidecar
  + `FinAgent_Org_MinuteCollect` + `FinAgent_Org_Gate`）；`/TR` 仍是短 wrapper。

### 判决（`scripts/agent_org_daily_gate.py::run_gate`）

复用 `agent_org_shadow_report.build_report(days=1, end_date=<day>)` 与
`agent_shadow_gate.check_shadow_days(min_days=1)`。以下任一成立即为 **failed**：

- 某个 sync 缺 `org_agenda` 行（`missing_sync:<sync>`）；
- shadow report 判该日 unclean（失败/未完成步骤、不允许的成交、非 `normal`
  风控、死信、日志 unclean/缺失、阻塞理由）；
- 当日死信 > 0；
- 当日账户没有 `DecisionProposed`（`no_decisions`）；
- 当日有 `HaltTriggered`（`halt_triggered`）或当日风控态为 `HALT_ALL`
  （`risk_state_halt_all`）；
- **仅在武装窗口生效时**：当日该账户的任一 `OrderRejected` 理由不在白名单
  `{shadow_no_execution}` 内（如 `pretrade:no_today_quote`、`stale_snapshot`、
  `zero_size:*`、`decision_mismatch`）⇒ `rejected:<reason>`。影子下**忽略**
  拒绝（不扫）。扫描只读当日、本账户的 `OrderRejected`；读不出来 ⇒
  `reject_scan_error:<...>`（fail closed）。

退出码：`0` 干净或窗口外跳过 · `1` failed（含降级写入未命中）· `2`
配置/数据库错误（控制库缺失或不可读、无法解析日期、撤销/降级写库异常等）。
每次运行**恰好**追加一行 JSON 到 `<log-dir>/daily_gate.jsonl`（干净、失败、
窗口外跳过、配置错误都留档）。

### fail-closed 与降级校验（fix round 2）

- **shadow gate 不 fail open**：`check_shadow_days` 抛任何异常（含别处一条坏
  `payload_json` 让 `json_extract` 报错）⇒ 当日 failed，理由
  `shadow_gate_error:<Type>`，照常告警/降级；不会跳过 `no_decisions`/halt 计数。
- **降级必须验证写入**：`sim_portfolios.is_active` 的 UPDATE 必须恰好命中 1 行；
  rowcount 0 ⇒ `demoted=false`、理由 `demote_failed:is_active`、当日仍 failed
  （窗口已撤销但行情标志没清掉，必须让人看见）。
- **rc 2 也要收口**：配置/数据库错误时 best-effort 告警；控制库仍可读则撤销
  武装窗口（revoke + `is_active=0`）后再以 rc 2 退出；控制库不可读则记
  `revoke_skipped:control_db_unreadable`。
- **halt 检查 fail closed**：`agent_events` 缺表或查询异常 ⇒ 视为
  `HaltTriggered` 为真（`halt_check_error:<...>` note），当日 failed。
- **非交易日 `--date`**：snap 到最近的交易日；`is_armed`、过期带与降级都以
  实际被判的那一天为准，不用请求日。

### 告警

- **失败**：只有 failed 才经 `src.agent.org_alerts`（必要时惰性构造
  `Notifier`）发送一次告警。干净日根本不进入该路径：不构造 `Notifier`、
  不读 `.env`。
- **窗口临近到期**：武装窗口的 `until` 距离当日 ≤5 个**日历日**时，即使当天
  干净也发送一次 `window_expiring:<until>` 告警（同一个 `Notifier` 通道，
  但不经 `compose_alert`——临近到期不是失败）。**只告警：不降级、不改 rc。**
  若 `until` 已过（`is_armed` 为假），这条分支不触发；那天若确实失败，由正常
  失败路径告警（且未武装 ⇒ 不降级）。
- 干净且窗口不在 5 日带内：不构造 `Notifier`（测试用会炸的 `Notifier` 钉住）。

### 自动降级（仅在武装窗口生效时）

`src.agent.live_window.is_armed` 对当日返回真（即窗口覆盖该日且未撤销）时，
failed 日会：

1. `live_window.revoke` 写 `revoked_at`（撤销时间戳）；
2. `sim_portfolios.is_active=0`（`agent_paper`），与 go-live 同一个行情库列；
   两件事**各自一个事务**。

结果里 `demoted:true`。降级的**理由**（`reasons`、死信、halt 等）记在
`daily_gate.jsonl` 与该次告警里；`revoked_at` 本身保持时间戳语义。未武装时
（影子或窗口已过期）只记录 `demotion_skipped:not_armed:<reason>`，**不动**账户
标志——自动降级只作用于操作员武装过的窗口。重新放行仍需 `go_live --activate`
并按 §1 从干净影子日重新计。窗口临近到期只告警，**不**触发降级。

### live 成交

live 窗口内成交是**预期**的纸面执行，所以窗口武装时闸把 `OrderFilled>0` 当作
`--allow-live-fills`（仍计入 `orders_filled`，只是不再判 unclean）；未武装
（影子）日任何成交都判 failed。`--allow-live-fills` 可强制同一行为。

### 验证

```powershell
python -X utf8 -m pytest tests/test_agent_org_daily_gate.py `
  tests/test_agent_org_schedule.py tests/test_agent_org_shadow_report.py -q
```

测试覆盖：干净日不构造 `Notifier` 且只写一行 JSONL；unclean 日告警一次、rc 1；
武装 + halt ⇒ 窗口撤销 + `is_active=0` + rc 1；武装 + 干净（窗口不在 5 日带内）
⇒ 不告警、不降级；干净 + 窗口临近到期 ⇒ 恰好一次 `window_expiring` 告警、
rc 0、不降级；窗口已过期 ⇒ 不算武装、不再发到期告警；未武装失败 ⇒ 不降级；
缺 sync ⇒ failed；控制库不可读/缺失 ⇒ rc 2（且绝不创建控制库）；成交只在
武装时被允许（两个方向都测）。fix round 2 追加：shadow-gate 异常/坏
`payload_json` ⇒ failed；降级 rowcount 0 ⇒ `demote_failed:is_active` 且
`demoted=false`；rc 2 ⇒ 告警 + 撤销武装窗口；`agent_events` 缺表 ⇒ failed；
五份日志全缺（`logs_missing`）⇒ failed；非交易日 `--date` snap 后按被判日武装。
fix round 3 追加：窗口边界（20:30/23:30 含、20:29/23:31 不含）；09:00 补跑
⇒ `skipped_outside_window`、rc 0、不降级、不构造 `Notifier`；武装日只有
`pretrade:no_today_quote` 拒绝且 0 成交 ⇒ failed + 降级；武装日只有
`shadow_no_execution` 拒绝 ⇒ clean；武装 + 干净成交日 ⇒ clean；影子下拒绝
⇒ clean（不扫）。

## 侧车消费武装窗口（C3，2026-12-01）

侧车是窗口的**读者**，从不武装窗口（只有 `scripts/agent_org_go_live.py
--activate` 写 `agent_org_live_window`）。调度包装器常驻 `--live`，因此每个
live 同步不再需要每天人工给 `--confirm-live`。

### 两条授权通路（`scripts/agent_org_daily.py`）

`--live` 在派发任何一步之前必须得到以下**之一**，否则 rc 2、零步骤：

1. **人工逐次确认**：`--confirm-live <trade_date>` 等于本次解析出的交易日
   （行为与 C1 相同，未改）。
2. **武装窗口**：未给 `--confirm-live` 时，读
   `src.agent.live_window.is_armed(conn, account, trade_date)`；仅当返回
   `(True, "ok")` 才继续。其余任何原因都是拒绝，原因原样进 `error` /
   JSON 的 `live_window` 字段：
   `no_window` · `revoked` · `expired:<until>` · `malformed` ·
   `error:<ExceptionType>`。

窗口读取在 `main()` 里用 `mode=ro` 的只读连接完成（`_peek_live_window`），
**绝不为了拒绝而创建控制库文件**；`run()` 内再读一次，直接调用方同样受保护。
窗口表存在但不可读（例如缺 `until` 列）是 `error:OperationalError`，不是
`no_window`——两者都拒绝，但原因可区分。

### 运行内降级前置（第六个 gate 任务漏跑也兜底）

窗口武装时（`is_armed` 为真），每次 live 运行在 `_init_schemas` 与派发之前核
两条 C2 降级条件。⚠ **halt 那一半先于 `_require_normal_risk_state`**：halt 仍
在生效时，通用「非 NORMAL」拒绝会抢先，导致武装窗口不被撤销；所以
`demotion:halt` 前置，命中即撤销并 rc 2，不会再补一条 NORMAL 消息。上一交易日
那一半在启动检查之后。两条条件：

1. **窗口激活后发生过 halt**（`demotion:halt`）：`agent_events` 中该账户的
   `HaltTriggered`，或 `RiskStateChanged` 的 `state=HALT_ALL`，其 `ts` 不早于
   窗口的 `activated_at`。⚠ 这与启动检查不同：人类 `NORMAL` 能清掉
   `clearable_halt` 从而放行启动，但**窗口内发生过的那次 halt 仍要降级**。
   时间戳按 UTC 解析后比较（不按字符串：混合时区会反号）；无时区 / 不可解析
   ⇒ 视为「在窗口内」（失败关闭）。
2. **上一交易日 unclean**（`demotion:prev_unclean`）：复用只读 scorecard
   `agent_org_shadow_report.build_report(days=1, end_date=<上一交易日>)` 并读
   `days[0]["clean"]`。上一交易日由注入日历经 `is_trading_day` 回退求得；
   窗口覆盖该日时按该日武装处理成交（`allow_live_fills`，与 21:10 gate 一致），
   窗口未覆盖（例如今天才武装）则该日的成交仍算 unclean。

任意一条成立 ⇒ **撤销窗口**（`live_window.revoke` 写 `revoked_at`）、
`sim_portfolios.is_active=0`、rc 2、零步骤。两条都**失败关闭**：账本不可读、
`payload_json` 损坏、`activated_at` 缺失/无时区、上一交易日无法解析、scorecard
报错或返回空 —— 一律降级拒绝。

**副作用只在 live + 武装时发生**：没有武装窗口的人工 `--confirm-live` 运行
（包括 C1/P5 的既有用法）没有可降级对象，两条检查直接跳过（启动时的
`clearable_halt` / 非 NORMAL 拒绝保持不变）。影子运行**根本不读窗口**——负控
测试证明武装 / 过期窗口下 shadow 的 summary 与 rc 逐字节相同。

**TOCTOU 复核**：由窗口授权（未给 `--confirm-live`）的运行，在降级检查之后、
派发之前，用**同一控制库连接**再读一次 `is_armed`；若窗口在这期间被撤销/过期
（CLI 与 `run()` 的两次 peek 是不同连接），拒绝 `window_closed:<reason>`，零派发。
人工 `--confirm-live` 不依赖窗口，不做这条复核。

### 日志目录

降级前置要读上一交易日的 sidecar 日志，因此 CLI 新增 `--log-dir`（默认
`logs/agent_org`，与每日闸 / scorecard 同一目录）；`run(log_dir=...)` 同样可注入。
它只在 live + 武装的上一交易日检查中被使用。

### 调度重注册（C3b，`scripts/agent_org_schedule.py --live`）

激活路径 = 先武装窗口，再重注册带 `--live` 的任务：

```powershell
python -X utf8 scripts/agent_org_go_live.py --activate --until <date> `
  --confirm ARM:agent_paper:<date>
python -X utf8 scripts/agent_org_schedule.py --action register --notify --live
```

- `--live` 只追加到**五个 sidecar** 的命令与 wrapper；采集器
  （`FinAgent_Org_MinuteCollect`）与每日闸（`FinAgent_Org_Gate`）**永不**
  带 `--live`。
- 调度器**从不**写 `--confirm-live`：每个 live 同步由窗口授权。
- `--date` 语义不变（today 模式不写 `--date`）。
- `--live` 只是加在 wrapper 里，`/TR` 仍是 `cmd.exe /c <wrapper>`，远低于
  261 字符上限。
- `--log-dir <resolved dir>` 也写进**五个 sidecar** 的 wrapper（采集器不带，
  每日闸本来就有）：window 内降级读上一交易日的 sidecar 日志，必须与 wrapper
  `>>` 的目录一致。
- 回滚两种：重注册为影子 `--action register --notify`（去掉 `--live`），或
  保留 `--live` 只 `go_live --deactivate`（未武装 ⇒ 每次 rc 2，不会静默成交）。

### 验证

```powershell
python -X utf8 -m pytest tests/test_agent_org_c3_window.py `
  tests/test_org_daily_sidecar.py tests/test_org_live_switch.py `
  tests/test_agent_org_go_live.py -q
```

测试覆盖：武装 + 窗口内 ⇒ live（网关 spy 断言 `shadow=False`）；无窗口 ⇒
rc 2 `no_window`；过期 ⇒ rc 2 `expired:<until>`；已撤销 ⇒ `revoked`；窗口表
不可读 ⇒ rc 2 `error:*` 且不运行；人工 `--confirm-live` 仍工作；上一交易日
unclean + 武装 ⇒ rc 2 + `revoked_at` + `is_active=0` + 零派发；窗口激活后
halt（即使人类已复位）⇒ rc 2 `demotion:halt` + 撤销；激活**前**的 halt 不降级；
无窗口时降级惰性；武装 / 过期窗口不改变 shadow 输出与 rc。

## 确定性离场（C7，2026-12-01）

`portfolio_manager`（`src/agent/org_handlers.py::Wave1Handlers.portfolio_manager`）
现在**先扫持仓、再问 LLM**：只要有离场规则触发，就产出一个「全额可卖」的
`SELL` 计划，`llm_fn` 根本不会被调用（LLM 无法覆盖规则）。没有触发时行为完全
不变（LLM 提案或 abstain）。

### 候选与规则

只扫本账户（`sim_portfolios.name = account`，默认 `agent_paper`）且
`total_qty > 0`、`available_qty > 0` 的行（T+1 可卖）。PnL 用的「现价」=
**最近一个 `stock_daily.close`（≤ trade_date）**；只有该行不存在/不可用时才回落到
`sim_positions.current_price`，离场原因里记录用的是哪一个
（`price=stock_daily@...` / `price=position@...`）。`avg_cost` 或现价缺失/≤0 的
行直接跳过 —— 收益无法测量，不臆造。常量：

| 规则 | 触发条件 | confidence |
|---|---|---|
| `stop_loss` | `现价/avg_cost - 1 <= -5%` | 0.9 |
| `trailing_stop` | `peak_price > 0` 且 `现价/peak_price - 1 <= -8%` | 0.85 |
| `take_profit` | `现价/avg_cost - 1 >= +15%` | 0.8 |
| `time_stop` | `holding_days >= 10` | 0.7 |

优先级 `stop_loss > trailing_stop > take_profit > time_stop`；同一优先级按
**最负收益**、再按 **symbol** 排序，取第一个。`holding_days` / `peak_price`
列缺失时只关闭各自那条规则（价格类规则照常）。

### 产出

- `DecisionProposal` 载荷含 `symbol`、`side="SELL"`、`quantity`（全部
  `available_qty`）、`confidence`、`hypothesis`、`exit_rule`、`reason`；
  challenger / risk / compliance / execution 按普通计划读取，无特判。
- 同时经 `proposal_builder.propose` 写一条 decision，`decision_key =
  "{trade_date}:exit:{symbol}"`（重跑复用，只写一次 `DecisionProposed`），
  `stage="exit"`、`confidence_source="rule"`、`trade_date` 为当日、snapshot
  为本轮 PIT 快照。

### 与 sidecar 的接线（C7b）

C7 只保证「PM 产出可执行计划 + stable exit decision」；execution 的 decision id
来自**消息**，由 sidecar 固定。C7b 已把 sidecar 的种 decision 步骤前置到 exit
候选：有离场时，本次 sync 的**每一条**步骤消息都引用 `{date}:exit:{symbol}`，
网关的 account/symbol/intent 交叉校验因此通过。详见下方 `## C7b`。

### 验证

```powershell
python -X utf8 -m pytest tests/test_org_exits.py `
  tests/test_org_handlers.py tests/test_org_daily_sidecar.py `
  tests/test_end_to_end_shadow_day.py -q
```

`tests/test_org_exits.py` 覆盖：四条规则各一例手算；每条线「刚好不到」的反向
控制（回落 LLM）；同一持仓上 rule 优先级；跨持仓优先级压过收益幅度；平局取
最负收益 / 取 symbol；`available_qty=0` 不卖；六种非正/缺失价格跳过；缺列回落
LLM 且价格类规则仍可触发；完整 Wave 1 decision 链（PM→challenger→risk→
compliance→execution）对 stop-loss 持仓提交 1 笔 SELL 并由 ShadowBroker
`shadow_no_execution` 拒绝、0 成交，无触发的对照跑出 0 笔订单；同一消息重跑
只写 1 条 `DecisionProposed`（exit key 稳定）。

## C7b（2026-12-01，sidecar 接线）

C7 的离场计划原本会被网关的 decision 交叉校验拒绝：sidecar 在 PM 运行前就用
LLM/fake 提案种下 `{date}:{sync}:execution_trader`，并把每条步骤消息的
`decision_id` 固定成它；离场写的是另一个 key。C7b 把两者对齐。

### 公共助手（唯一规则实现）

`src/agent/org_handlers.py::exit_candidate(market_conn, account, trade_date)`
是唯一的扫描/排序实现，返回 `{symbol, available_qty, ret, rule, confidence,
hypothesis, price, price_source}` 或 `None`；PM 的 `_exit_proposal` 只是把它的
结果包成 `DecisionProposal`，不再有第二份规则逻辑。PnL 现价优先取
`stock_daily` 最近收盘（≤ trade_date），无可用行才回落 `sim_positions.
current_price`（见上一节）。

### sidecar 种 decision

`scripts/agent_org_daily.py::_seed_decision` 先调用 `exit_candidate`：

- **有候选**：忽略 LLM/fake 提案，按 `SELL` + 全部 `available_qty` + 规则
  confidence + `hypothesis=exit:<rule>:...` 种下
  `{date}:exit:{symbol}`，并返回它；`run()` 把**本次 sync 所有步骤消息**的
  `decision_id` 设成这个 key（风险/合规裁决与 execution 因此都指向同一条
  decision）。summary 的 `decision_id` 也是它。
- **无候选**：原路径逐字不变（LLM/rule 提案 + `{date}:{sync}:execution_trader`）。
- **完成的 sync 重跑**：`_existing_decision_key` 先找 `{date}:exit:*` 的
  `DecisionProposed`，找到就沿用它；否则回落到 sync key。因此带离场的重跑仍
  只写 1 条 `DecisionProposed`、不再下单。

### 归因

`_orders`（sidecar summary）与 `scripts/agent_org_shadow_report.py::_event_counts`
（周度/日闸 scorecard）在**有 execution 步骤的 sync** 上同时匹配
`{date}:{sync}:` 与 `{date}:exit:` 两个前缀；其它 sync 仍只匹配自己的窄前缀，
离场订单不会被算到 close/night 行。`Prediction` 归因本就按 `entry_date`，不受
decision id 前缀影响。

### 已知边界

- 某次 sync 的消息一旦以旧 decision id 建过（append-only），后来才出现的离场
  无法改写这些消息；只有该 sync 尚未建消息或本就以 exit key 建消息时，重跑才
  一致。正常首跑与「已种 exit 后重跑」都覆盖。
- live + `--llm` 时，sidecar 仍会先花一次 LLM 调用再在种 decision 阶段忽略它
  （离场优先）；这是为了避免改动 clean-day 的 LLM 口径，不是重复扣费修复。

### 验证

```powershell
python -X utf8 -m pytest tests/test_org_exits.py `
  tests/test_org_handlers.py tests/test_org_daily_sidecar.py `
  tests/test_end_to_end_shadow_day.py tests/test_agent_org_c3_window.py -q
```

`tests/test_org_exits.py` 新增：`exit_candidate` 形状与 PM 计划逐字段一致；
日收盘覆盖过期 `current_price`（双向：既能让 -6% 止损生效，也能让 +16% 止盈
生效）；无日线行时回落仓内价并记录 `price=position`。`tests/test_org_daily_sidecar.py`
新增：带 stop-loss 的 decision sync 中 6 条消息、两份 verdict、`DecisionProposed`
与 submitted order 全部引用 `{date}:exit:600000`，网关放行、ShadowBroker
`shadow_no_execution` 拒绝、0 成交；重跑复用 exit key 且不新增 decision/order；
无离场日仍用 sync key（日收盘 9.0 覆盖了会误触止盈的过期仓内价 11.0）。

## C7 fix round 1（2026-12-01，resume 冲突 / 离场未成交 / 口径钉死）

### 1. resume 不再静默（High）

新增控制库表 `org_sync_decisions(trade_date, sync, decision_id, created_at)`，
主键 `(trade_date, sync)`。`run()` 在种 decision **之前**解析本次 sync 要引用的
key（exit 候选优先，否则 sync key），并：

- **首次**：写入该表；之后所有步骤消息都用它（append-only）。
- **重试**：先读该表。若本次重算的 key 与首轮不同（典型：PM 之后进程被杀，
  重试时出现止损），抛 `ResumeDecisionConflict`（`note=resume_decision_conflict`）
  —— **零步骤派发**，不写第二个 decision，不改已建消息。
- 直接 CLI 运行 ⇒ rc 2、stderr 一行 + JSON 带 `note`；调度器看到非零 rc，
  agenda 停在 failed/pending，gate 判 unclean（不会出现「静默 clean」）。
  `--notify` 时走 fatal alert。
- 同一个 `(date, sync)` 存下的 key 是唯一权威：后续同步（如 preopen）自己写的
  `{date}:exit:{symbol}` 不会被别的 sync 冒认。

### 2. 离场未成交不得 certify clean（Medium）

summary 组装时，若 `decision_id` 是 `{date}:exit:*` 且该 decision 没有任何
`OrderSubmitted`：

- `clean = false`；
- `note = exit_not_executed:<ExecutionReport.reason>`（`pretrade:no_quote`、
  `stale_snapshot`、`no_execution_report` 等）；日历 note 同时存在时用 `;`
  连接；
- `compose_alert` 因 `clean_false` 触发，`--notify` 会发。

正常 shadow 离场会先 `OrderSubmitted` 再由 ShadowBroker 以
`shadow_no_execution` 拒绝 —— 这仍算已成交通路，不触发该 note。

### 3. scorecard 前缀钉死（Medium）

`scripts/agent_org_shadow_report.py::_event_counts` 改为直接复用
`agent_org_daily._order_decision_prefixes`（函数内 import；无环：sidecar 只在
函数里惰性 import 本模块）。因此「带 execution 的 sync」同时看到
`{date}:{sync}:` 与 `{date}:exit:` 两种 decision id，其它 sync 仍只见自己的窄
前缀。`tests/test_agent_org_shadow_report.py::test_exit_decision_fill_blocks_the_decision_sync`
用 exit key 的 `OrderFilled` 断言：decision 行 orders 1/1、`orders_filled`
使其 unclean、其它 sync 行仍 0/0。回退谓词 ⇒ 该测试红（已用变异验证）。

### 4. 完成态沿用「实际引用过的 key」（Low）

`_existing_decision_key` 以**该 sync 的步骤消息**为准（payload 里的
`decision_id` 就是首轮真正引用过的 key），其次才回落到 `org_sync_decisions`
与旧库的 sync-key decision；不再扫描「同日任意 `{date}:exit:*`」。测试：先写一条
preopen 的 exit decision，再让 decision sync 以 sync key 完成 ⇒ 返回 sync key。

### 验证

```powershell
python -X utf8 -m pytest tests/test_org_exits.py tests/test_org_handlers.py `
  tests/test_org_daily_sidecar.py tests/test_end_to_end_shadow_day.py `
  tests/test_agent_org_c3_window.py tests/test_agent_org_shadow_report.py -q
```

新增用例：PM 后被杀 + 出现止损 ⇒ `ResumeDecisionConflict`、零下单、sync 未完成、
次日正常种 key；同一场景走 CLI ⇒ rc 2 + stderr + `note`；无日线行（
`price=position`）的离场在 `pretrade:no_quote` 下 ⇒ `clean=false` +
`exit_not_executed:pretrade:no_quote` + `clean_false` 告警；exit-key `OrderFilled`
使 decision sync unclean；preopen exit decision 不被 decision sync 冒认。
四条修复各自做过变异（关闭检查/谓词）⇒ 对应测试均变红，文件 sha 复原一致。

## D1（2026-12-01，agent_paper 收盘持仓维护）

`agent_paper` 的成交走 `PaperPortfolio(use_sqlite3=True)`：
建仓时 `available_qty=0`，之后只改 `total_qty/avg_cost/current_price`。
`web_server` 的 T+1 解冻只覆盖 `main_paper/portfolio_2`
（`src/web_server.py` 的 `p.settle_t1(today)` 循环），
所以 `agent_paper` 的持仓**永远**停在成交价：

- `available_qty` 恒 0 ⇒ `org_handlers.exit_candidate` 的
  `total_qty>0 AND available_qty>0` 永远不成立，确定性离场（C7）一次也发不出；
- `peak_price` / `holding_days` 从未维护 ⇒ 移动止损、时间止损永不触发；
- `market_value` 从未做市值重估 ⇒ `write_snapshot` 的 NAV / 日收益 / 回撤读 ~0，
  `risk_officer` 的日亏损否决（`DAILY_LOSS_LIMIT`）是空式。

### 新模块 `src/agent/position_maintenance.py`

```python
maintain(market_conn, trade_date, *, account="agent_paper", calendar=None) -> dict
```

只做「收盘那一步」，不改任何 NAV 语义：

- 取 `account` 的 `sim_positions` 中 `total_qty>0` 的行，用 `<= trade_date`
  的最近正收盘价重估。价格表**整轮只选一张**：`stock_daily` 优先，
  缺 `code/date/close` 时退回 `stock_daily_qfq` —— 复权与不复权**不混用**。
- 没有可用收盘价的行**原样保留**（不清零），计入 `unvalued`。
- `available_qty = total_qty`（收盘后解冻，供下一交易日 T+1 卖出；只许收盘跑）。
- `current_price=close`、`market_value=total_qty*close`、
  `unrealized_pnl=(close-avg_cost)*total_qty`；`avg_cost<=0` 时保留原值。
- `peak_price = max(原峰值或 0, close)`，只升不降。
- `holding_days` = 最早一笔 `BUY` 成交日之后、截至 `trade_date` 的交易日数
  （成交当天为 0），由 `sim_trades` + `TradingCalendar.trading_days_between`
  重算 ⇒ 幂等；日历或成交表读不到时保留原值。
- 先做全部校验再写：未知 schema / 找不到账户 / 写失败都返回
  `{"error": "..."}` 且**零写入**（fail closed，无半写）。
- 写入包在一个 `SAVEPOINT` 里；重复运行结果不变（幂等）。
- 返回 `{"updated", "unvalued", "account", "trade_date"}`。

### 接线（`org_handlers.Wave1Handlers.settlement_officer`）

```python
maintenance = position_maintenance.maintain(
    self.market_conn, msg["trade_date"], account=self.account)
nav = write_snapshot(self.market_conn, msg["trade_date"])
```

维护**在** `write_snapshot` **之前**：快照的 `positions_value` 是
`SUM(market_value)`，必须先重估。维护结果原样放进 `Reconciliation`
payload 的 `maintenance` 字段；维护失败（`{"error": ...}`）只记录，
不阻断快照 —— NAV 语义不变。

### 验证

```powershell
python -X utf8 -m pytest tests/test_position_maintenance.py `
  tests/test_org_handlers.py tests/test_org_exits.py `
  tests/test_end_to_end_shadow_day.py -q
```

`tests/test_position_maintenance.py` 用临时库覆盖：手工算的市值/浮盈、
`available_qty` 解冻、峰值只升、holding_days 从成交重算（含成交当天=0、
无成交表/日历抛错时回退）、无收盘价行逐列不变、`stock_daily_qfq` 回退且
不逐行混表、PIT 忽略 `trade_date` 之后的收盘、未知 schema 零写入、幂等、
负成本基不动 `unrealized_pnl`；并断言 −20% 持仓在维护前 `exit_candidate`
为 `None`（测出原 bug）、维护后给出 `rule="stop_loss"`。
settlement 接线用 spy 断言调用顺序 `maintain -> write_snapshot` 且
`maintenance` 计数进入 Reconciliation payload。

## C7 fix round 2（2026-12-01，pre-fix 升级路径）

`org_sync_decisions` 有行的重试仍按上一轮处理（key 不一致 ⇒
`resume_decision_conflict`）。本轮补的是**没有该行、但消息已存在**的升级路径
（旧版本跑到一半留下的现场）：

1. 读该 `(trade_date, sync)` 已存在的步骤消息 `payload_json.decision_id`。
   - **全部引用同一个 key** ⇒ 把它写入 `org_sync_decisions` 并沿用它
     （**不**记录本次重算出来的 key —— 可能已是 exit key）。该 sync 的 decision
     不重种，执行继续引用这个 key；PM 若重跑出离场计划，网关可能以
     `decision_mismatch` 拒绝，由 `exit_not_executed:*`（见下）如实报出，
     **不会**变成 resume 冲突，也不会静默 clean。
   - **互相不一致，或有消息读不到 key** ⇒
     `ResumeDecisionConflict`，详情含 `upgrade_path_no_key`；零步骤派发，
     直接 CLI rc 2（stderr + JSON `note`）。
   - **该 sync 没有消息** ⇒ 正常路径（记录本次 key）。
2. 没有 execution 步骤的 sync（preopen/midday/close/night）消息本来就没有
   decision id，不进入升级路径。
3. 离场未成交的 clean 否决现在**同时读计划**：只要本次 sync 的
   `DecisionProposal` 带 `exit_rule`（升级路径下引用的 key 是 sync key），且没有
   该 key 的 `OrderSubmitted`，仍置 `clean=false` +
   `note=exit_not_executed:<reason>`。这样升级路径的「PM 重跑出离场但网关拒绝」
   也会被如实报出。

### 验证

```powershell
python -X utf8 -m pytest tests/test_org_daily_sidecar.py `
  tests/test_agent_org_c3_window.py -q
```

新增用例：模拟「PM 运行中进程被杀」的 pre-fix 现场（PM 消息在 sync key 下、
decision 已种、无 `org_sync_decisions` 行），随后出现止损 ⇒ 采用 sync key、
`decision_id` 仍是 sync key、执行以 `decision_mismatch` 被拒 ⇒
`clean=false` + `exit_not_executed:decision_mismatch`；消息 key 冲突 /
单条无可读 key / 全部无可读 key ⇒ `upgrade_path_no_key`（run 抛错；CLI rc 2）。
三种变异（取消采用、退回只认 exit key 的 clean 否决、去掉无可读 key 守卫）
均使对应用例变红，文件 sha 复原一致。

## Fix round 3（2026-12-01，live 启动 kill switch）

live 启动（**armed 或手动 `--confirm-live`**）在窗口 / halt / 降级检查之后、
`_init_schemas` 与任何派发之前多一道闸：

```python
kill_switch.check_kill_switch(
    conn, account=ACCOUNT, market_conn=market_conn, now=_now_clock(),
    required_sources={"minute_bars": 900, "daemon_signal": 900})
```

- **有 reason ⇒ 拒绝 rc 2**，错误文本含 `kill_switch:<reason>`（可多条，`;`
  连接）。reason 来自账户 `sim_daily_snapshots` 的回撤/当日亏损
  （`drawdown:0.2000>0.15` 等）或各数据源自身水位
  （`stale_snapshot:minute_bars:<ts>` / `stale_snapshot:daemon_signal:<ts>` /
  `stale_snapshot:missing:<source>`）。两个源各有 900s 预算，**新鲜的无来源不能
  掩盖另一个陈旧源**。
- **armed** ⇒ 同时 `_demote_and_refuse`（撤销窗口 + `sim_portfolios.is_active=0`）；
  **手动 confirm（无武装窗口）** ⇒ 只拒绝，不降级。
- **任何异常 ⇒ 视为拒绝**（`kill_switch:error:<ExceptionType>`），绝不放行。
- 这道闸先于逐单的 `pretrade` feed 检查；**单 symbol 报价年龄**仍由
  `pretrade` 的 `minute_bars`/quote-age 规则负责（启动闸只读控制账本里的 feed
  水位）。
- 因为闸在 `_init_schemas` 之前，**live fixture 必须预先注册**
  `minute_bars` 与 `daemon_signal` 两条新鲜快照（冻结时钟下）；run 之后仍会
  从 bar DB 注册自己的 `minute_bars` 水位给网关用。

### 验证

```powershell
python -X utf8 -m pytest tests/test_org_daily_sidecar.py `
  tests/test_agent_org_c3_window.py tests/test_org_live_switch.py -q
```

`tests/test_org_daily_sidecar.py` 新增四个用例：20% 回撤 + 武装 ⇒ 拒绝 + 撤销窗口 +
`is_active=0`（run 与 CLI 各一，CLI 断言 rc 2）；控制账本 `minute_bars` 过期 ⇒
`stale_snapshot:minute_bars` 拒绝；新鲜 fixture 照常 live（网关 spy 被调用）；
快照值不可读 ⇒ `error:*` 拒绝。c3 / live_switch 另覆盖：同回撤 + 手动 ⇒ 只拒绝、
`is_active` 仍 1；`daemon_signal` 过期 ⇒ 独立拒绝；bar 自身陈旧 ⇒ 启动闸放行、
`pretrade:stale_today_quote` 逐单拒绝。关闭闸/关闭降级/去掉 fail-closed 三种变异
均使对应用例变红，文件 sha 复原一致。

## Fix round 1（2026-12-01，D1 修正：当前持仓周期 / 截断日历 / T+1 / 逐行 qfq / high）

### 1. holding_days = 当前持仓周期，不是「首次买入」（High）

按 symbol 把 `sim_trades` 按时间排序（`substr(executed_at,1,10)`，同刻按 `id`），
累计数量：`BUY` 加、`SELL` 减；累计 ≤ 0 时清空 entry；**最后一次 0→正**的成交日
就是本段持仓起点。`holding_days` = 起点之后、截至 `trade_date` 的交易日数
（当日买当日结算 = 0）。`MIN(BUY)` 会把「清仓后再买」算成整段历史：
BUY 11-20 / SELL 11-25 / BUY 12-01 ⇒ 12-01 应为 **0**，不是 7。

### 2. 截断/兜底日历不得静默冻结 time_stop（High）

计算前先查日历覆盖：`trade_date` 晚于日历最后已加载日 ⇒
`holding_days_unavailable=calendar_truncated`；日历是周一~周五兜底 ⇒
`calendar_fallback`；日历不可用/探测抛错 ⇒ `calendar_unavailable`。命中任一条
**保留原 holding_days**，绝不拿截断的 span 去算（否则持有天数停在某个值，
`time_stop` 永远不触发）。`trading_days_between` 抛错记 `calendar_error`。

### 3. T+1 可卖数量（Medium）

`available_qty = total_qty − trade_date 当日 BUY 数量`（`sim_trades` 里
`substr(executed_at,1,10)=trade_date` 且 `direction='BUY'`）。昨日买入 ⇒ 全可卖；
当日 09:35 买入 1000 ⇒ 可卖 0；异常数据（当日买入 > total）夹到 0。
`sim_trades` 不可读/行无法解析 ⇒ **保持原 available_qty 不动**（绝不因证据缺失
而解锁），并记 `available_unavailable=trades_unreadable`。

### 4. 逐 symbol 的 qfq 回退（Medium）

每一行先取 `stock_daily` 的 PIT close；该 symbol 在 `stock_daily` 没有可用行时，
才对该行回退 `stock_daily_qfq`（`price_source=qfq`）。**同一行绝不混表**；
不同 symbol 之间可以一张表一行地混用，返回计数：
`price_sources={"stock_daily": n, "qfq": m}`，合并标签 `price_source`
（`stock_daily` / `qfq` / `mixed` / `none`）。两张表都没有收盘价的行保持原样
并计入 `unvalued`。

### 5. 峰值用日线 high + 接线加固（Low）

`peak_price = max(原峰值, 当日 high)`；没有 high 列/值为空时用 close
（且峰值不低于 close）。这样盘中冲高（high 11.5、收盘 10.0）也能武装移动止损
（10/11.5−1 = −13.04% ≤ −8%）。`settlement_officer` 现在把 `self.account`
**传给 `write_snapshot`**（此前落到默认 agent_paper）；维护失败时
Reconciliation payload 为 `ok=false` 且带 `maintenance_error`，快照仍照写
（NAV 来自未重估市值，必须让判决看得见）。

### 验证

```powershell
python -X utf8 -m pytest tests/test_position_maintenance.py `
  tests/test_org_handlers.py tests/test_org_exits.py `
  tests/test_end_to_end_shadow_day.py -q
```

新增/改写用例：清仓后再入场 ⇒ holding_days 0（MIN(BUY) 会读成 7+）；
日历止于 12-31、trade_date 2027-01-06 ⇒ 保留原值 + `calendar_truncated`
（无守卫会算成 9 天 vs 期望 5）；fallback 日历 ⇒ `calendar_fallback`；
当日买 ⇒ 可卖 0、昨日买 ⇒ 全可卖、trades 不可读 ⇒ 不变 + 备注；
qfq-only symbol 被估值/解冻且 `stock_daily` 行优先、`price_sources` 混合计数；
两条 close 取最新（DESC→ASC 会红）；high 武装 trailing_stop；
settlement 用非默认账户断言 `account` 透传给 maintain 与 write_snapshot。
