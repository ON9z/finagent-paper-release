# Agent Org 激活清单（O3：影子 → live，`agent_paper` 纸面账户）

本清单是把组织运行时从**影子**切到 **live** 的执行前检查与操作步骤。
live **仍然是纸面账户** `agent_paper`，不是真实资金：`agent_paper` 的
`agent_accounts.mode` 是 `paper_agent`，`order_gateway.REAL_TRADING_ENABLED`
保持 `False`（它只拦 `mode='real'` 的账户）。本清单不新增任何事件类型，
也不打开 `main_paper` / `portfolio_2` 的研究轨。

先读 runbook 的 “Shadow flag behavior” 与 “Activation (O3)” 两节；本清单是
那一节的可执行版本。

```bash
PY311="C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"
CONTROL="<EXCLUDED_DATA_ROOT>/database/agent_events.db"     # 控制库（append-only 事件/工件/消息）
MARKET="<EXCLUDED_DATA_ROOT>/database/market_data.db"       # sim_* 纸面账户
BARS="<EXCLUDED_DATA_ROOT>/minute_bars.db"                  # 分钟线（PIT 水位）
DATE="YYYY-MM-DD"                                      # 本次要激活的交易日
```

> **不变量**
>
> 1. 不加 `--live` 时 sidecar 行为与激活前完全相同（`shadow=True`）。
> 2. `--live` 必须同时给 `--confirm-live <trade_date>`，且它等于本次运行的
>    **解析后** `trade_date`；不符或缺失 ⇒ 退出码 2，**一步都不跑**。
> 3. live 启动前 `agent_risk_state` 必须是 `NORMAL`，否则 ⇒ 退出码 2。
> 4. live 的 summary 带 `"live": true`；`clean` 的判定与影子完全一致。
> 5. 不写新事件类型、不写额外状态文件；开关只体现在 summary（`--notify`
>    时还有 alert）里。
> 6. sidecar 永不写 `agent_accounts.enabled` / `sim_portfolios.is_active` /
>    `agent_risk_state`；这些都是操作员的显式动作。

---

## 1. 前置 gates（全部满足，缺一不可）

### 1.1 五个连续干净的影子交易日（P4 核验器）

```bash
"$PY311" -X utf8 scripts/agent_org_shadow_report.py --days 5 --json
```

**期望**：退出码 `0`，且 JSON 里

- `"ok": true`
- `"clean_days": 5`、`"required": 5`
- 窗口内每个交易日五个 sync（preopen / midday / decision / close / night）
  全是 `clean`；
- 每日 `orders.filled == 0`、`dead_letters == 0`、`risk_state == "normal"`；
- 使用 `--llm` 的 sync 不能是 abstain-only：核验器 JSON **没有** `llm` 字段。
  每行的 `log_clean` 来自 sidecar 日志里同一天 JSON 行的 `clean`，而 sidecar
  只在 `llm.called >= 1` 且 `llm.proposals >= 1` 时才写 `clean:true`。
  要原始的 `llm.called` / `llm.proposals`，直接读
  `logs/agent_org/FinAgent_Org_<Task>.log` 里那一天的 JSON 行。⚠ `log_clean`
  为 `null`（日志缺失）时**不构成 LLM 证据**（缺失日志在核验器里是非阻断的），
  这类行要去日志目录核对或补跑。

退出码 `1` ⇒ **不得激活**。`--days 3` 永远不可能 `ok`（五个干净交易日是硬
要求，不是可调参数）。

每日留档用 `--days 1 --json`（见 §3），但注意它的 `ok` 恒为 `false`
（`required` 仍是 5）；日常只看那一天 `days[0].status`。

### 1.2 P2 预交易校验已提交

`execution_trader` 在 `sizer.resolve_price` 之后、sizing 之前调用
`src/agent/pretrade.py::check`（ST / 停牌 / 报价陈旧 / 涨跌停带 / 涨跌停锁死）。
先在仓库里确认它与其测试都在：

```bash
"$PY311" -X utf8 -m pytest tests/test_pretrade.py -q
```

**期望**：全部通过。再看最近一次影子 `decision` 的日志：出现的拒绝理由只能是
预期内的（`shadow_no_execution`），不能有 `pretrade:*` 或 `zero_size:*` 的
系统性拒绝。有 `pretrade:*` ⇒ 先修数据/参数，不得靠 live 绕过。

### 1.3 账户注册与激活标志

两张表、两种含义，**都要显式置位**（代码不写它们）：

| 库 | 表 | 列 | 作用 |
|---|---|---|---|
| 控制库 `agent_events.db` | `agent_accounts` | `enabled=1` | `OrderGateway` 的账户闸（`ACCOUNT_DISABLED`）；必须 `mode='paper_agent'` |
| 行情库 `market_data.db` | `sim_portfolios` | `is_active=1` | 现金管理 / 公司行动等路径只认 `is_active=1` 的账户；sidecar 不读它 |

> ⚠ 注意：`agent_registry` 的实现表是 `agent_accounts`，它**没有** `is_active`
> 列（只有 `enabled`）；`is_active` 在 `sim_portfolios` 上。不要对
> `agent_accounts` 执行 `SET is_active=1`。

```bash
# 控制库：启用 agent_paper（gateway 的账户闸）
"$PY311" -X utf8 - "$CONTROL" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
n = c.execute("UPDATE agent_accounts SET enabled=1 "
              "WHERE name='agent_paper' AND mode='paper_agent'").rowcount
c.commit()
row = c.execute("SELECT name,mode,enabled FROM agent_accounts "
                "WHERE name='agent_paper'").fetchone()
print("updated", n, "row:", row)
c.close()
PY
# 期望：updated 1 row: ('agent_paper', 'paper_agent', 1)
# 行不存在或 mode 不是 paper_agent ⇒ 停下，先按 O1 的 provisioning 修注册表

# 行情库：激活纸面账户
"$PY311" -X utf8 - "$MARKET" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
n = c.execute("UPDATE sim_portfolios SET is_active=1 "
              "WHERE name='agent_paper'").rowcount
c.commit()
print("updated", n, "row:",
      c.execute("SELECT id,name,is_active FROM sim_portfolios "
                "WHERE name='agent_paper'").fetchone())
c.close()
PY
# 期望：updated 1 row: (id, 'agent_paper', 1)
```

回滚见 §4。sidecar 任何一次运行都不会改动这两列。

### 1.4 `FAST_TRACK_READ_ONLY` 保持 `True`

```bash
"$PY311" -X utf8 -c "from src.simulation.paper_broker import FAST_TRACK_READ_ONLY, FAST_TRACK_ACCOUNTS; print(FAST_TRACK_READ_ONLY, sorted(FAST_TRACK_ACCOUNTS))"
```

**期望**：`True ['main_paper', 'portfolio_2']`。

它是两个研究/快轨账户（`main_paper`、`portfolio_2`）的硬闸，**不在**
`agent_paper` 上生效。所以：开启 `agent_paper` 的 live **不**会打开主账户的
下单路径；而把它改成 `False` 是**另一件事**，需要用户单独裁定，不属本清单。
激活期间每次复查都必须是 `True`。

### 1.5 I4：独立窗口的前置（daemon / orchestrator 的稳定决策 id）

**这是 live 的前置，但必须在另一个窗口完成**，因为要改
`src/agent/trading_daemon.py` 与 `src/agent/orchestrator.py`。

- 现象：两条路径都调用 `proposal_builder.propose(...)` 时**不带
  `decision_key`**。`propose` 于是每次 `mint` 一个新的 `decision_id`；
  而 `gateway_adapter.build_intent` 的幂等键
  `f"{decision_id}:{symbol}:{side}:{quantity}:{order_type}"` 也跟着变。
- 后果：影子时无害（`ShadowBroker` 只拒绝）；**shadow 关掉以后，同一个信号
  在每个 tick / 每次 decide 都会拿到新的幂等键 ⇒ 重复纸面订单**。
- 正解：给这两条路径一个稳定的业务键（如
  `f"{trade_date}:{stage}:{symbol}:{side}"`），并像 sidecar 一样把它作为
  `decision_key` 传进 `propose`；重跑复用同一个 `decision_id`。

**与 T4 的暂存冲突（必须先解决）**：`trading_daemon.py` 的 git index 里当前
有一笔**与本工作无关的 T4 回退**（约 5 增 / 40 删）处于已暂存状态。I4 的窗口
一旦对这条路径做 `git add trading_daemon.py`，就会把这份陈旧回退一起卷进
提交。规则：

1. 提交前看 `git diff --cached --name-only` 与 `--numstat`，确认没有 T4 的
   那 5/40 差异；
2. 只暂存 I4 自己的 hunk（或先由 T4 的属主把该 hunk 还原/提交）；
3. 未清掉之前，I4 窗口**不得**产出提交。

I4 未落地前，**不得**让 daemon / orchestrator 走 shadow off（本 sidecar 的
live 开关不经过这两条路径，但两者共享同一张订单/风险面，激活必须整体一致）。

### 1.6 live 开关自身的拒绝演练（不写任何东西）

```bash
# 缺确认 ⇒ 必须 rc=2 且 stderr 说明、零步骤
"$PY311" -X utf8 scripts/agent_org_daily.py --sync decision --date "$DATE" \
  --control-db "$CONTROL" --market-db "$MARKET" --minute-bars-db "$BARS" \
  --live ; echo "rc=$?"

# 日期不符 ⇒ 必须 rc=2
"$PY311" -X utf8 scripts/agent_org_daily.py --sync decision --date "$DATE" \
  --control-db "$CONTROL" --market-db "$MARKET" --minute-bars-db "$BARS" \
  --live --confirm-live 2000-01-01 ; echo "rc=$?"
```

**期望**：两次都是 `rc=2`，stderr 有 `confirm-live` 相关说明，控制库没有新增
`org_agenda` 行、没有新增事件。两次都符合才继续。

---

## 2. 激活：首次 live 手动运行

在 **收盘后** 手动跑一次只有 `decision` sync 的 live（`decision` 是唯一包含
`execution_trader` 的 sync）：

```bash
"$PY311" -X utf8 scripts/agent_org_daily.py --sync decision --date "$DATE" \
  --control-db "$CONTROL" --market-db "$MARKET" --minute-bars-db "$BARS" \
  --live --confirm-live "$DATE" --notify
```

⚠ **live 必须“代替”影子任务跑，不能重放一个已完成的影子 sync。** 如果当天
14:45 的计划任务已经用影子跑完了 `decision`，上面的命令会以
`sync already completed (shadow); live must run in place of the scheduled task,
or use another trade date` 拒绝（rc 2，stderr 同样可见）。首次 live 要选该
sync **尚未跑** 的交易日（或先停用当天这条影子任务）；不要用 live 去重放一个
已经 `done` 的 agenda。

运行前再确认一次风险状态（下面应输出 `NORMAL`）：

```bash
"$PY311" -X utf8 - "$CONTROL" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
print(c.execute("SELECT state FROM agent_risk_state WHERE account='agent_paper'").fetchone())
c.close()
PY
```

**期望的 JSON（stdout 最后一行）**：

- `"ok": true`（组织完成；单个 exec 报告的成败不改变 `ok`）
- `"live": true`
- `"clean"` 与影子同口径（未请求 `--llm` 时为 `true`）
- `"orders": {"submitted": >=1, "filled": 1, "rejected_by_reason": {}}`
- `"executed": true`
- `"alert"` 里带 `"live": true`（`--notify` 时）

若当天不是交易日（或日历拒绝），summary 是
`"live": true, "executed": false, "note": "not_a_trading_day"` ——
**开关开着但没有执行**，不得当成交割/执行成功。

**运行窗口（先读）**：`OrderGateway` 对 `minute_bars` 快照的新鲜预算只有
**900 秒**（`kill_switch.SOURCE_MAX_AGE_SECONDS`）。sidecar 用 bar 自己的
时间戳注册 PIT 水位，所以“收盘后”要**在最近一条 bar 落库后的 15 分钟内**
运行；更晚运行会以 `stale_snapshot` 拒绝，`orders.submitted` 为 0 —— 这是
fail-closed，不是成功，也不能据此认定 live 已生效。

另外，live 的 pretrade 要求 `stock_daily` 有**交易日当天**的行情行
（`execution_trader` 传 `require_today_quote=not shadow`；目前**没有**
minute-bar 兜底）。跑之前确认：

```bash
"$PY311" -X utf8 - "$MARKET" "$DATE" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
print(c.execute("SELECT COUNT(*) FROM stock_daily WHERE date=?",
                (sys.argv[2],)).fetchone())
c.close()
PY
```

计数为 0 ⇒ live 会以 `pretrade:no_today_quote` 拒绝（`submitted=0`，不是
成交）。这同时意味着：在日线入库之前（例如 14:45 的盘中 decision），live 无法
成交；首次 live 要在**当天日线已入库之后**跑。

**必须逐项核对**：

1. 日志/JSON 的 `live:true`；
2. `orders.submitted >= 1`（计划可执行且快照新鲜时）；
3. `orders.filled == 1` —— live 会真的在 **`agent_paper` 纸面账户**成交
   （`PaperPortfolio.execute_buy` 写 `sim_orders` / `sim_trades`、扣
   `sim_portfolios.cash`、更新 `sim_positions`）。`filled == 0` 且带拒绝
   原因 ⇒ 订单没有成交，不是成功；
4. `orders.rejected_by_reason` 若出现拒绝，原因必须可解释：
   - `stale_snapshot` ⇒ 快照超过 900 秒，按上面的运行窗口重跑；
   - `broker_factory_exception` ⇒ 券商构造失败：账户可能在本进程启动后从
     `sim_portfolios` 消失（装载器**不会**替你创建账户），或 PaperBroker
     初始化失败。订单在网关被拒，不会成交；先核对 §1.3 的行与字段。
   - 账户在启动时就缺失（`sim_portfolios` 没有 `agent_paper` 行）**不会**
     走到 `broker_factory_exception`：`_require_account` 在派发任何步骤之前
     就拒绝（rc 2，信息含 `not in sim_portfolios`），届时一行都不会跑。

**成交只发生在 `agent_paper`**：loader 只服务这一个账户，`PaperPortfolio` 在
每次券商构造时**新开一条自己的 sqlite 连接**（一次 live 订单一条），网关没有
关闭钩子；sidecar 是“一次运行至多一单”的短进程，这条连接活到进程退出。
`minute_bars`/行情连接仍由 sidecar 自己管理（运行结束即关）。因此不要在一个
长驻进程里复用这个 sidecar loader；若将来改成常驻，需要补一个关闭路径。

任何一项不符 ⇒ 停止，按 §4 回滚，先修再重来。

---

## 3. 20 个交易日自治期

每个交易日（收盘后）做一次 live 运行（同上一条命令），并留档。**激活后的
窗口要加 `--allow-live-fills`**：live 本来就应当成交（`OrderFilled > 0`），
不加这个开关的话每一天都会被 `orders_filled` 判成 unclean；加上之后成交仍然
计数、仍然出现在 `orders` 与行 `reasons` 里，只是不再阻断判决。**§1.1 的
五日影子 gate 必须保持不带这个开关**（影子日不允许成交）。

```bash
# 每日留档（--days 1 的 ok 恒为 false；看 days[0].status、orders_filled 与各 sync 判决）
"$PY311" -X utf8 scripts/agent_org_shadow_report.py --days 1 \
  --allow-live-fills --json > "logs/agent_org/scorecard-$(date +%F).json"

# 每周汇总（退出码 0 才算这一周干净）
"$PY311" -X utf8 scripts/agent_org_shadow_report.py --days 5 \
  --allow-live-fills --json > "logs/agent_org/scorecard-week-$(date +%F).json"
```

留档要求：每日 JSON、每周汇总、以及每次 live 运行的 stdout JSON，都保留在
`logs/agent_org/`（logs 不轮转；由操作员负责归档/清理）。每一天要核对：
成交数（`orders_filled`）是否与当天的 live 决策一致、死信是否为 0、风险态
是否为 `normal`、非成交类 `clean:false` 是否出现；任何异常立即记录并在下一个
交易日复盘。

> **调度说明**：P5 的 live 开关是**手动逐次**的。`scripts/agent_org_schedule.py`
> 生成的五个任务**不传** `--live`（它们保持影子姿态）。在把 `--live` 加入
> 计划任务之前，20 日自治期以手动命令运行；若要自动化，必须先在
> **纸面演练**中给 wrapper 加 `--live --confirm-live <date>` 并单独评审
> ——注意 `--confirm-live` 必须是“当天解析出的日期”，固定日期的 wrapper
> 会在第二天起全部 rc=2（这本身是一条安全闸）。

### 3.1 kill-switch 演练（20 日内至少三次）

演练全部通过 `src/agent/risk_state.py::set_state` 完成；它总会写
`RiskStateChanged`（**不是新事件类型**）。每次演练后核对
`agent_risk_state` 与 `agent_events`：

```bash
"$PY311" -X utf8 - "$CONTROL" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1]); c.row_factory = sqlite3.Row
print(c.execute("SELECT state,reason,changed_by FROM agent_risk_state "
                "WHERE account='agent_paper'").fetchone())
for r in c.execute("SELECT event_type,payload_json FROM agent_events "
                   "WHERE event_type='RiskStateChanged' "
                   "ORDER BY event_id DESC LIMIT 5"):
    print(r["event_type"], r["payload_json"])
c.close()
PY
```

**演练 A：进入 REDUCE_ONLY**（BUY 被拒，SELL 降仓放行）

```bash
"$PY311" -X utf8 - "$CONTROL" <<'PY'
import sqlite3, sys
from src.agent import risk_state
c = sqlite3.connect(sys.argv[1]); c.row_factory = sqlite3.Row
risk_state.set_state(c, risk_state.RiskState.REDUCE_ONLY,
                     "drill:reduce_only_enter", "human")
print(risk_state.get_state(c).value)
c.close()
PY
```

期望：输出 `REDUCE_ONLY`；此后一次 live 运行会在**启动前**被拒（rc=2，
`live refused: risk state ... REDUCE_ONLY`），一步不跑。

**演练 B：退出 REDUCE_ONLY**（只认 `risk_officer` + 两次通过的健康检查）

```bash
"$PY311" -X utf8 - "$CONTROL" <<'PY'
import sqlite3, sys
from src.agent import risk_state
c = sqlite3.connect(sys.argv[1]); c.row_factory = sqlite3.Row

# 负控：审批者/检查次数不对 ⇒ ValueError，状态不变
try:
    risk_state.set_state(c, risk_state.RiskState.NORMAL, "drill:bad_exit",
                         "risk_officer", approver="dispatcher", health_checks=2)
    raise SystemExit("should have been refused")
except ValueError:
    print("negative control refused as expected")

# 正控：演练中用 health_checks=2 模拟两次通过的健康检查
risk_state.set_state(c, risk_state.RiskState.NORMAL, "drill:reduce_only_exit",
                     "risk_officer", approver="risk_officer", health_checks=2)
print(risk_state.get_state(c).value)
c.close()
PY
```

期望：先打印 `negative control refused as expected`，再输出 `NORMAL`。真实
恢复的两次健康检查必须来自真实检查，演练里的 `health_checks=2` 只是验证闸门。

**演练 C：HALT_ALL 非人类不得降级**

```bash
"$PY311" -X utf8 - "$CONTROL" <<'PY'
import sqlite3, sys
from src.agent import risk_state
c = sqlite3.connect(sys.argv[1]); c.row_factory = sqlite3.Row

risk_state.set_state(c, risk_state.RiskState.HALT_ALL, "drill:halt", "human")

# 负控：非人类 actor 想改回 NORMAL ⇒ 静默忽略（状态不变、无新事件）
before = c.execute("SELECT COUNT(*) FROM agent_events "
                   "WHERE event_type='RiskStateChanged'").fetchone()[0]
risk_state.set_state(c, risk_state.RiskState.NORMAL, "drill:agent_escape",
                     "kill_switch", approver="human")
after = c.execute("SELECT COUNT(*) FROM agent_events "
                  "WHERE event_type='RiskStateChanged'").fetchone()[0]
assert risk_state.get_state(c).value == "HALT_ALL"
assert before == after
print("agent downgrade ignored; state =", risk_state.get_state(c).value)

# 正控：人类 break-glass 才能回 NORMAL
risk_state.set_state(c, risk_state.RiskState.NORMAL, "drill:human_break_glass",
                     "human", approver="human")
print(risk_state.get_state(c).value)
c.close()
PY
```

期望：先打印 `agent downgrade ignored; state = HALT_ALL`，再输出 `NORMAL`。

三次演练（A 进入 / B 退出 / C 非人类不得降级）都通过后，把输出连同
`RiskStateChanged` 事件一起留档。

---

## 4. 回滚

任一项要回滚时，按顺序执行（全部可逆，日志与事件**不删**）：

1. **关 live**：从运行命令里去掉 `--live`（连 `--confirm-live` 一起去掉）。
   下一次运行即回到影子；不需要改代码、不需要重启任何东西。
   遗留的 `--confirm-live` 不带 `--live` 时只打印警告并被忽略。
   若任务是用 `--live` 注册的，二选一：重注册为影子
   `scripts/agent_org_schedule.py --action register --notify`，或保留
   `--live` 的 wrapper 只做 `scripts/agent_org_go_live.py --deactivate`
   （窗口未武装 ⇒ sidecar 每次 rc 2，绝不会静默成交）。
2. **停账户**：
   ```sql
   -- 行情库
   UPDATE sim_portfolios SET is_active=0 WHERE name='agent_paper';
   -- 控制库（可选；置 0 后 gateway 以 account_disabled 拒绝任何下单）
   UPDATE agent_accounts SET enabled=0 WHERE name='agent_paper';
   ```
3. **卸计划任务**（若曾注册）：
   ```bash
   "$PY311" -X utf8 scripts/agent_org_schedule.py --action remove
   ```
   `remove` 只在任务确认存在且 `/Delete` 成功时才删 wrapper。
4. **保留证据**：`agent_events`（append-only）、`agent_artifacts`、
   `agent_messages`、`agent_risk_state`、`logs/agent_org/*.log` 与每日
   scorecard JSON **不删不改**。把事故写进当天的运维记录（本清单/工单），
   不要伪造事件：事件表只接受 `decision_ledger.EVENT_TYPES` 里的类型，且
   没有通用的 `Incident` 类型 —— 回滚记录落在运维文档里，不落事件。

回滚后重新激活，必须从 §1 的 gates 重新开始（五日干净影子重新计）。

---

## 5. 发令闸（`agent_org_go_live.py` / 武装窗口）

§1 的 gates 由一条命令重新核验，并把「允许 live」写成一个**操作员落盘、sidecar 只读**的窗口。
脚本与 sidecar 的分工是硬的：**只有本脚本写窗口；sidecar 永不写，只通过
`src.agent.live_window.is_armed` 读取**（任何异常、缺表、坏行、已撤销、已过期都读成
**未武装**）。

```bash
# 只读：打印一张检查表。rc 0 全绿 / rc 1 有红 / rc 2 参数不可用
"$PY311" -X utf8 scripts/agent_org_go_live.py --check --end-date "$DATE"

# 武装：--until 必须落在日历经【缓存】加载的范围内，且 >= 本次 trade_date；
# --confirm 必须逐字等于 ARM:agent_paper:<until>，否则 rc 2 且【零写入】
"$PY311" -X utf8 scripts/agent_org_go_live.py \
  --activate --until "$UNTIL" --confirm "ARM:agent_paper:$UNTIL"

# 撤销：写 revoked_at 并置 sim_portfolios.is_active=0（幂等，rc 0）
"$PY311" -X utf8 scripts/agent_org_go_live.py --deactivate
```

### 激活后重注册（让五个 sidecar 任务常驻 `--live`）

武装窗口之后，把计划任务重注册一次，五个 sidecar 的 wrapper 才会带上
`--live`（每日运行由**窗口**授权，带 `--confirm-live` 是不可能的——没有人工
逐日点确认）：

```bash
# 激活：先武装窗口，再重注册带 --live 的五个 sidecar
"$PY311" -X utf8 scripts/agent_org_go_live.py \
  --activate --until "$UNTIL" --confirm "ARM:agent_paper:$UNTIL"
"$PY311" -X utf8 scripts/agent_org_schedule.py --action register --notify --live

# 回滚（停在影子、保留窗口以便查看）：重注册为不带 --live
"$PY311" -X utf8 scripts/agent_org_schedule.py --action register --notify
```

`--live` 只追加到五个 sidecar wrapper；**采集器与每日闸永远不带** `--live`
（闸不是 sidecar，采集器从不下单）。调度器也**从不**写 `--confirm-live`。
`--date` 语义不变（today 模式不写 `--date`；sidecar 自己解析当天）。窗口一旦
撤销/过期/缺失，带 `--live` 的 wrapper 在每次运行时以 rc 2 拒绝（`is_armed`
原因进 stderr 与 JSON 的 `live_window`），不会静默退回影子。也可以保留
`--live` 的 wrapper 并只做 `go_live --deactivate`：未武装 ⇒ rc 2。

检查表（每项都必须 `PASS` 才允许写）：

| 检查 | 判据 |
|---|---|
| `calendar` | 真实日历（**非兜底**）已加载，`trade_date` 在缓存范围内 |
| `until` | `--until` 是交易日、在缓存范围内、且不早于 `trade_date` |
| `shadow_report` | `agent_org_shadow_report.build_report(days=5)` 的 `ok` |
| `shadow_gate` | `agent_shadow_gate.check_shadow_days(min_days=5)`：每日有决策、0 成交、0 halt |
| `minute_coverage` | **严格**：`codes >= 5000` 且 `bars/codes >= 20.0`（未四舍五入的原值）；`DEGRADED` 即失败 |
| `risk_state` | `risk_state.get_state == NORMAL` |
| `account` | `agent_accounts` 为 `paper_agent` 且 `enabled=1`；`sim_portfolios` 行存在 |
| `i4_guard` | 守卫的 `head_call_site_status()`（`git show HEAD:` + AST）：`ok` ⇒ 通过；`missing` ⇒ 失败；`absent`（HEAD 还没有 I4 调用点）⇒ **通过，但必须同时确认 worktree 的 `agent_flags.AGENT_SHADOW_MODE=True`**，否则 `i4_shadow_flag_unverified`。守卫文件缺失 = `i4_guard_missing` = 失败。pytest 回退路径里 **skip 不再算通过**：只有「HEAD 还没有调用点」那一条 skip 理由可以放过，其余 skip 一律失败。 |

`window_state` 只作展示，不参与判决。`--activate` 在全绿后**先只读预检**
`sim_portfolios` 行存在，再按两个**各自独立的事务**写入：先控制库
`agent_org_live_window`（`ARM:<account>:<until>` 确认串随行留档），再行情库
`sim_portfolios.is_active=1`；行情写入失败会把刚写的窗口**原样撤销**（无行则删行、
表原本不存在则删表），整体 rc 2，两个库回到写入前的逻辑状态。窗口已武装时：

- `--until` **相同**且 `is_active=1` ⇒ **rc 1**（`already_armed`，不重写）；
- `--until` **相同**但 `is_active=0`（两次提交之间被杀）⇒ **rc 0**，
  只补 `is_active=1`，detail 带 `repaired`；
- `--until` **不同** ⇒ **rc 2**（`until_mismatch`，零写入，先 `--deactivate`）。

`--deactivate` 幂等返回 rc 0；行情库里没有 `agent_paper` 行时仍撤销窗口并返回 rc 0
（detail 带 `account_row_absent`）。

严格覆盖值的来源是采集器：`validate_minute_coverage` 把 `<5000` 只或 `<20` 根判为
`DEGRADED`。本闸直接读它的原始 `codes` / `bars` 再算一次平均值（展示字段是四舍五入到
一位小数的，**不能**拿它做判决，否则 19.99 会显示成 20.0）。

窗口的撤销（自动降级、改 `--until`、停止 live）都走 `--deactivate`；**不要**手改表，
也不要让 sidecar 代写。回滚后重新武装仍需从 §1 的五日干净影子重新计。

## 6. 已知时限与运维提醒（复审残留）

- **交易日历缓存止于 2026-12-31**：过了该日期，`holding_days` 会报告 `calendar_truncated` 并冻结时间止损。激活窗口的 `--until` 必须 ≤ 2026-12-31；若自治跨越该日期，先刷新 `<EXCLUDED_DATA_ROOT>\trading_calendar.json`（或提供新缓存），再延长窗口。
- **新账户首日无 `sim_daily_snapshots` 历史**：kill switch 的回撤/日亏检查在无历史时跳过（首日无法计算），第二日起生效。
- **qfq 后备行的盈亏参照**：`avg_cost` 未复权、qfq 收盘可能复权；该类行的 `unrealized_pnl` 仅供观察，不用于决策（决策只用价格与止损比例）。
- **维护降级信号**：`Reconciliation` 现在带 `maintenance_ok`/`maintenance_flags`；只读 `ok` 的监控需改读这两项，否则会漏掉 `holding_days_unavailable`/`available_unavailable`。
