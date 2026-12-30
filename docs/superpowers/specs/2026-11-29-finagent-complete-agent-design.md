# FinAgent「完全体 AI Agent」设计（A 股纸面全自主）

- **状态**：已批准（用户 2026-11-29「全部落实批准」）
- **日期**：2026-11-29
- **范围**：A 股产品侧 + 工程侧；MC-4 模型侧由另一窗口负责，本文只定义接口与验收门
- **终局**：A 股纸面账户无人值守全自主；真实资金永远人工确认
- **依据**：仓库一手实测 + 外部文献/开源（§13）+ DeepSeek 顾问压力测试（⚠ 顾问意见非权威，采否见 §4.6）

---

## 0. 一页结论

现状的根因不是"LLM 不够强"，而是**决策链没有控制面**：叙事账本与行动账本之间没有 join key，LLM 接在 9 个插槽里、唯独没接在唯一能下单的执行器上。

本设计把「完全体」定义为五件事，而不是功能数量：

1. **可追溯**：每笔纸面订单能回答"为什么、依据什么、哪道闸放行/拒绝、当时看到的数据是什么"；
2. **可重放**：用点对时（PIT）数据快照 + append-only 事件流，能从零重建任意一天的决策；
3. **可学习**：lesson 必须挂在具体 decision_id 与标的上，并且真的改变下一次决策；
4. **可自治**：连续 20 个交易日无人干预，漏跑/空跑/重复单/幽灵单必须出声；
5. **有边界**：真实资金永远人工审批；LLM 永不下单；任何异常默认 HALT/HOLD，不静默降级。

核心架构一句话：**LLM 只提案，确定性验证器否决，唯一 OrderGateway 执行，append-only 事件流记账，PIT 快照重放。**

---

## 1. 目标与边界

### 1.1 目标（按优先级）

| # | 目标 | 判据 |
|---|---|---|
| G1 | 控制面唯一 | 所有纸面订单只经 `OrderGateway`；任何旁路在启动自检时失败 |
| G2 | 全链可追溯 | `decision_id` 贯通 proposal → evidence → risk → gate → order → fill → outcome → lesson |
| G3 | 可重放 | 从事件流 + PIT 快照重建任意决策；投影与重放逐位一致 |
| G4 | 可学习 | lesson 有具体标的/特征/幅度/消费者；疗效可测 |
| G5 | 可自治 | 20 个交易日 0 人工干预、0 安全违规、日报完整 |
| G6 | 可审计 | 每条账本关闭有证据工件；unknown 不得人间蒸发 |

### 1.2 非目标（明确不做）

- 真实券商接入、Phase 3 真实资金（永远人工确认，不在本期实现）。
- 线上多 agent 辩论（详见 §4.6 与 §10）。
- 自动 lesson 优化 / 自动 prompt 搜索（P4 稳定后才考虑）。
- 换更大基座、训练模型（MC-4 另一窗口）。
- 为了清零而批量关闭账本条目。
- 复杂 BI 看板（只做最小日报）。

### 1.3 授权边界

- 纸面账户自主；真实资金任何动作都必须有人工审批事件。
- 建 `agent_paper`、恢复 A 股线、写生产库：用户 2026-11-29「全部落实批准」已授权。
- 提交 git：**未获点名，不提交**（仓库硬规矩）。

---

## 2. 现状（一手事实，附复核标记）

**设计文档已查 / 记忆库已查**：
- `watchdog_hidden.vbs:1` 逐字 `' M2 paused 20261112`；`watchdog.bat:2` `exit /b 0`；原件保留在 `watchdog.bat.M2PAUSED_20261112`（10,406 B）⇒ **A 股线处于有意暂停（设计如此）**，不是故障。
- 记忆 `finagent-no-scheduled-deploy.md`：`FinAgent_0800_restart` 是一次性任务、任务名在说谎；工作日没有按时刻的部署/恢复路径。
- 记忆 `finagent-real-trading-gap.md`：Phase 3 真实 broker 未做；`act` 休眠；记忆→决策回路断开；活信号清单归零。
- 记忆 `finagent-dual-scheduler-stale-briefing.md`：`PreMarket/PostMarket/NightLearn` 三个任务有意禁用，日常调度在进程内 `TradingScheduler`。

**代码事实**：
- `src/agent/trading_daemon.py`：`llm` 出现 **0 次**，`place_order` **10 处**。
- `src/agent/orchestrator.py:88`：`AI_SELECT_ENABLED = True`（2026-10-06 用户点名开）；但 `:77-87` 自述 `IWENCAI_API_KEY` 缺失、候选分数兜底 `0.5` ⇒ **实际不产生行为**。
- `src/simulation/paper_broker.py:27`：`FAST_TRACK_READ_ONLY = True`，`FAST_TRACK_ACCOUNTS = {"main_paper","portfolio_2"}` ⇒ 现有两研究账户只产信号；新账户名不在集合内会被默认放行（本项目要改成显式注册表，见 §5.1）。
- 运行态（2026-11-29 22:0x 实测）：8888 无监听；`scheduler_state.json` 全部事件停在 `2026-11-13`；`llm_calls` 末行 `2026-11-13 23:40:22`；`sim_positions` = 0；`exec_positions` = 10。
- 账本（权威 `scripts/backlog_status.py`）：630 项 / 474 已收口 / 24 open / 132 第三态 / 90 四值 unknown。24 open 中 9 条属 MC-4（A133/A140/A144/A145/A149/A157/A159/A160/A161），交另一窗口；产品/工程侧 15 条。

**已知偏**（不得当 KPI）：
- 第三态 132 条按用户 2026-10-31 裁决（账本 A93）单列，既不计 done 也不计 open。
- 状态列停在「开」⇒ 系统性偏高；与"无状态格一律兜成已收口"的偏方向相反，净方向未知。
- `parse()` 尾部锚导致带后缀/复合编号的 8 条 open 静默不可见。

---

## 3. 外部证据（本轮实检）

| 主题 | 来源 | 对本设计的净影响 |
|---|---|---|
| 语言 agent 的认知架构 | CoALA, arXiv:2309.02427 | 采用工作/情景/语义/程序四层记忆 + 内部/外部动作空间 |
| 语言化反思 | Reflexion, arXiv:2303.11366 | 采用"反思→记忆→下次"的闭环；但其滑动窗口会强化错误 ⇒ lesson 必须带 outcome 与 TTL |
| 分层记忆交易 agent | FinMem, arXiv:2311.13743 | 采用事件重要性检索 + 分层记忆；不采用其纯 LLM 决策 |
| 多模态交易 agent | FinAgent, arXiv:2402.18485 | 借鉴工具增强与多模态证据；⚠ 学术回测的收益数字不当作承诺 |
| 多角色交易框架 | TradingAgents, arXiv:2412.20138 | 借鉴角色分工；**不采用线上辩论**（见 MAST） |
| 多 agent 失败分类 | MAST, arXiv:2503.13657 (NeurIPS 2025) | 失败多来自系统设计；"no/incomplete verification" 高频 ⇒ 单 agent + 确定性验证 |
| Prompt/pipeline 优化 | DSPy, arXiv:2310.03714 | P4 再用 L0 指标优化 prompt；P0–P3 不引入 |
| 回测过拟合 | Bailey & López de Prado 2014, JPM 40(5):94-107 | 任何策略主张先过 DSR/PBO + purged walk-forward |
| LLM 可观测 | OpenTelemetry GenAI semantic conventions | 采用 `gen_ai.*` 兼容字段，不引重型依赖 |
| 持久化执行 | Temporal + LangGraph durable execution | 采用 checkpoint/resume/idempotency 模式，不引 Temporal |
| 事件溯源 | Azure Architecture Center / AWS / "The Log Is the Truth" | 采用 append-only 事件流 + 投影 + 补偿事件 |
| 金融 agent 综述 | EMNLP 2025 Findings；arXiv:2605.19337 | 数值推理弱、prompt 敏感、非平稳 regime ⇒ 验证器必须确定性 |
| 人工监督/治理 | Waton MOTA「AI suggests, you decide」；EU AI Act Art.12-13 | 真实资金人工审批；可追溯/透明是硬要求 |

**检索通路披露**：本仓 `logs/tmp/_ds_search.py`（DeepSeek tools API）与 `scripts/_ask_advisor.py --domain research`；未使用 wigolo（项目 CLAUDE.md 记录其引擎池常年 healthy 1/5）。顾问原文见 `logs/tmp/_advisor_complete_agent_20261129.out.md`（临时区，未提交）。

---

## 4. 设计原则（从证据推出）

### 4.1 控制面 > 日志字段
加 `decision_id` 字段不等于安全贯通。唯一执行入口 + DB 硬约束才是控制面。

### 4.2 事件流 > 可变主表
状态是可重放的投影；修正用补偿事件，不 UPDATE/DELETE 历史。

### 4.3 单 agent + 确定性验证 > 多 agent 辩论
LLM 做提案/解释；特征、风控、闸门做验证/否决。线上不辩论。

### 4.4 点对时 > 当前库
决策必须记录当时看到的数据快照；重放不用今天的数据。

### 4.5 出声 > 静默降级
任何异常（数据 stale、模型失败、对账不平、重复单）默认 HALT/HOLD，并写事件；不静默继续。

### 4.6 顾问意见的采否
采纳：唯一 OrderGateway、append-only、单 agent、PIT、幂等/对账、prompt injection、成本降级、四基线、账本状态机。
修正：132/90 大迁移降为并行支线；保留最小日报。
拒绝：把"20 天零安全违规"单独当成功——必须同时有对基线的统计证据（现金本身可以是合法成功，但要报告覆盖度/机会成本）。

---

## 5. 架构

### 5.1 控制面：唯一 `OrderGateway`

```
LLM/规则 ──proposal──► 确定性验证 ──intent──► OrderGateway ──► PaperBroker
                          │                      │
                          └─ veto/reason          └─ DB 约束：
                                                     decision_id NOT NULL
                                                     idempotency_key UNIQUE
                                                     account_mode ∈ {paper_agent, paper_research, real}
                                                     data_snapshot_id NOT NULL
                                                     expires_at NOT NULL
```

**账户注册表**（替换 denylist）：
```sql
CREATE TABLE agent_accounts (
  name TEXT PRIMARY KEY,
  mode TEXT NOT NULL CHECK (mode IN ('paper_agent','paper_research','real')),
  enabled INTEGER NOT NULL DEFAULT 0,
  initial_capital REAL NOT NULL,
  notes TEXT
);
```
- 未知账户 ⇒ 拒绝（`UnknownAccount`），不是默认放行。
- `main_paper`/`portfolio_2` 注册为 `paper_research`，保持只读；`agent_paper` 注册为 `paper_agent`。
- `real` 模式在**本实现中一律拒绝**（`REAL_TRADING_ENABLED=False`）；未来接真实券商时，只有携带未过期的 `ApprovalGranted` 事件才允许，且适配器另行实现。

**OrderGateway.submit 校验顺序**（任一失败 ⇒ `OrderRejected` 事件 + 原因）：
1. 账户已注册且 enabled；
2. mode 允许该动作；
3. `decision_id` 在投影中存在（有 `DecisionProposed`）；
4. `data_snapshot_id` 存在且未 stale；
5. `expires_at > now`；
6. `idempotency_key` 未出现过；
7. 确定性风控：现金/仓位/T+1/涨跌停/ST/日亏/下单频率/集中度；
8. 写 `OrderSubmitted` → 调用 broker → 写 `OrderFilled` 或 `OrderRejected`。

**LLM 边界**：LLM 没有任何下单工具；工具 allowlist 只含数据查询/检索；`propose_decision()` 返回 `DecisionProposal`，不含 order。

### 5.2 事件账本（append-only）

事件类型（最小集）：

| 事件 | 何时写 | 关键字段 |
|---|---|---|
| `DecisionProposed` | LLM/规则产出决策草稿 | decision_id, account, stage, symbol, intent, hypothesis, confidence, confidence_source |
| `EvidenceSnapshot` | 决策引用数据 | decision_id, snapshot_id, source, event_time, ingest_time, hash |
| `RiskChecked` | 风控计算 | decision_id, risk_json, passed |
| `GateEvaluated` | 每道闸 | decision_id, gate, passed, reason |
| `OrderIntent` | 验证通过、准备下单 | decision_id, symbol, side, qty, price_type, expires_at, idempotency_key |
| `OrderSubmitted` | gateway 调用 broker 前 | order_id, decision_id, idempotency_key |
| `OrderFilled` / `OrderRejected` | 成交/拒单 | order_id, fill_json / reason |
| `OutcomeAttributed` | T+1 回填 | decision_id, pnl, attribution_json |
| `LessonEmitted` | 反思产出 | lesson_id, decision_id, symbol, feature, magnitude, confidence |
| `ApprovalGranted/Denied` | 人工审批 | decision_id, actor, scope, expires_at |
| `HaltTriggered` | 熔断/异常 | reason, scope, run_id |

**存储位置**：控制面事件账本默认独立在 `<EXCLUDED_DATA_ROOT>\database\agent_events.db`（环境变量 `AGENT_EVENTS_DB` 可覆盖），避免给 16 GB 生产库加表；`sim_*` 仍在 `market_data.db`，日报用双库读取（`--db` + `--market-db`）。

存储：
```sql
CREATE TABLE agent_events (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  decision_id TEXT,
  event_type TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  actor TEXT NOT NULL,
  schema_version INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX idx_agent_events_decision ON agent_events(decision_id, event_id);
CREATE INDEX idx_agent_events_type_ts ON agent_events(event_type, ts);

-- ⚠ 幂等键【不能】放在 agent_events 上做 UNIQUE：
--   同一订单的 OrderIntent / OrderSubmitted / OrderFilled 会共用同一个 key，
--   放在事件表上会让第二个事件自己撞键。正解 = 独立的订单键表，一次订单只占一行。
CREATE TABLE agent_order_keys (
  idempotency_key TEXT PRIMARY KEY,
  decision_id TEXT NOT NULL,
  created_at TEXT NOT NULL
);
```
- 禁止 UPDATE/DELETE（触发器或应用层断言 + 测试）。
- 修正用补偿事件（`DecisionRevised` / `OrderCancelled`），不改历史。
- 投影：`v_decisions`、`v_orders`、`v_lessons`、`v_daily_health`；查询只读投影。
- **P1 迁移**：`sim_orders` 增加 `decision_id` 列（先 nullable，历史行回填为 `legacy:<order_id>`，再对新行加 NOT NULL 断言）；不重建表、不动历史行。`agent_paper` 的订单与 `sim_*` 同库同表，靠 `portfolio_id` 隔离。
- 每日对账：事件重放出的现金/持仓 == `sim_*` 实际；不等 ⇒ `HaltTriggered`。

### 5.3 PIT 数据快照

```sql
CREATE TABLE data_snapshots (
  snapshot_id TEXT PRIMARY KEY,
  source TEXT NOT NULL,
  event_time TEXT NOT NULL,
  ingest_time TEXT NOT NULL,
  hash TEXT NOT NULL,
  payload_ref TEXT NOT NULL
);
```
- 每个决策的 `EvidenceSnapshot` 必须引用已存在的 snapshot。
- `payload_ref` 指向原始数据（表+主键 / 文件+偏移 / 缓存键），不复制大对象。
- 每个源维护 freshness watermark；超时 ⇒ `HaltTriggered`，默认 HOLD。

### 5.4 记忆四层（CoALA）

| 层 | 存什么 | 落点 |
|---|---|---|
| Working | 当前快照 + 决策草稿 | 单次 run 的内存对象 |
| Episodic | 过去决策/结果 | `agent_events` |
| Semantic | 事实、因子、知识图谱、lesson | `factor_library` / `knowledge_graph` / `agent_lessons` |
| Procedural | 策略、闸门、prompt、playbook | `strategies` / `gates` / `prompt_registry` |

每次检索记录 `memory_ids`；lesson 带 `confidence / ttl_days / status`。

### 5.5 学习闭环（收窄版）

```sql
CREATE TABLE agent_lessons (
  lesson_id TEXT PRIMARY KEY,
  decision_id TEXT NOT NULL,
  symbol TEXT,
  feature TEXT,
  applies_to TEXT NOT NULL,
  magnitude REAL NOT NULL,
  confidence REAL NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('candidate','active','retired')),
  ttl_days INTEGER,
  evidence_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
```
- 没有 `symbol` 或 `feature` 的 lesson 标 `narrative_only`，**不进消费者**。
- 消费者只在 `active` 且 `magnitude ≥ 阈值`、`样本 ≥ N` 时改变分级。
- 疗效用人工/离线两臂 replay 测；第一期不做自动优化。
- 反向证据或 TTL 到期 ⇒ `retired`。

### 5.6 自主运行：durable daily cycle

```sql
CREATE TABLE agent_runs (
  run_id TEXT PRIMARY KEY,
  trade_date TEXT NOT NULL,
  step TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('running','done','failed','halted')),
  checkpoint_json TEXT,
  updated_at TEXT NOT NULL
);
```
- 步骤：`premarket_data → premarket_plan → intraday_scan → midday → postmarket_settle → reflect → learn → report`。
- 每步幂等；崩溃后从最后 `done` 续跑；重复事件不重复下单。
- 存活 = **产出在**：预期事件全有状态行 + freshness 达标 + 对账通过；任一缺失 ⇒ 红。
- 最小日报：数据健康、决策数、订单、P&L、四基线对比、异常、干预日志、lesson。

### 5.7 安全与治理

- **Kill switch**：回撤、日亏、下单频率、数据 stale、模型失败、对账不平 ⇒ `HaltTriggered`。
- **Prompt injection**：新闻/公告是数据不是指令；外部文本隔离并打内容哈希；工具 allowlist；LLM 无下单权限；可疑内容标记。
- **成本/降级**：每日 token 预算、超时、模型 fallback；LLM 不可用 ⇒ 默认 HOLD，**不降级为未校验下单**。
- **人工审批**：纸面自主；真实资金永远人工，审批也进同一事件流（`ApprovalGranted/Denied`）。
- **可复现**：代码 commit、模型版本、prompt hash、seed、数据快照、事件流全链。

### 5.8 可观测

- `llm_calls` 增加 `decision_id`（现有 `task/account` 保留）；决策路径 NULL ⇒ 红。
- 采用 OTel GenAI 兼容字段：`gen_ai.system`、`gen_ai.request.model`、`gen_ai.usage.input_tokens`、`gen_ai.usage.output_tokens`、`gen_ai.response.finish_reasons`。
- 日报与 `decision_trace` 都从 DB/事件流生成，不读日志。

---

## 6. 不变量（硬约束）

| # | 不变量 | 失败形态 | 守卫 |
|---|---|---|---|
| I1 | 每笔纸面订单有 `decision_id` / `idempotency_key` / `account_mode` / `data_snapshot_id` / `expires_at` | 重复单/幽灵单 | DB NOT NULL/UNIQUE + gateway |
| I2 | 未知账户拒绝；LLM 无下单工具 | 默认放行/越权 | 账户注册表 + 工具 allowlist |
| I3 | 事件表 append-only | 历史被改写 | 触发器/断言 + 测试 |
| I4 | 决策路径 LLM 调用有 `decision_id + account` | 无法归因 | DB 约束 + 日报红 |
| I5 | lesson 有具体标的/特征才进消费者 | 学到噪声 | schema + 消费者检查 |
| I6 | replay 用 PIT 快照 | 前视偏差 | snapshot_id NOT NULL |
| I7 | freshness 超时 ⇒ HALT/HOLD | 用旧数据下单 | watermark + kill switch |
| I8 | 存活 = 产出在 | 假绿 | 预期事件状态行 |
| I9 | 真实资金硬关 + 人工审批 | 越权真钱 | `REAL_TRADING_ENABLED=False` + Approval 事件 |
| I10 | 账本关闭有证据；unknown 不得直接关 | 假收口 | 状态机 + 抽审 |

---

## 7. 评估（防"自主地亏钱"）

### 7.1 四基线

| 基线 | 作用 |
|---|---|
| 现金（不交易） | 机会成本的下界；"永远 HOLD"必须被看见 |
| 指数/等权 B&H | 市场 β |
| 规则-only 无 LLM | LLM 是否真的加值 |
| 同风险随机入场 | 信号是否只是风险暴露 |

### 7.2 指标

成本后净收益、最大回撤、换手、置信区间、校准度（Brier）、决策命中率、**拒绝质量**（被拒的单后来是否真的更差）、覆盖度/机会成本。

### 7.3 统计门

任何策略主张先过 DSR/PBO + purged walk-forward + embargo；"20 天没崩"不等于"有效"。
成功可以是"守住现金"，但必须报告覆盖度/机会成本。

---

## 8. 路线图（stop_when，不是 done_when）

| 阶段 | 周期 | 交付 | 停止条件 |
|---|---|---|---|
| **P0 真相与安全轨** | 1–2 周 | 恢复 A 股线（持久化每日任务）；产出型存活；freshness halt；最小日报；OrderGateway 骨架 + 账户注册表 + DB 约束（暂不新下单） | 连续 5 个交易日产不出日报 ⇒ 停，报外部阻塞 |
| **P1 事件账本 + PIT replay** | 2–5 周 | `agent_events` + 投影；decision_id 贯通；幂等；对账；replay 重建；orchestrator 先接、daemon 后接 | 10 天内出现重复/幽灵单或对账不平 ⇒ 停，先修 |
| **P2 学习闭环（收窄）** | 5–8 周 | lesson schema + 消费者；人工两臂 replay；四基线报告 | lesson 仍无法具体化 ⇒ 停，宣告反思层只是叙事 |
| **P3 无人值守 20 交易日** | 8–13 周 | 0 干预、0 安全违规、全日报、kill switch 演练 | 连续 3 天同因需人工 ⇒ 停，修根因 |
| **P4 治理与可进化** | 持续 | 账本状态机；周度抽审；DSR/PBO；DSPy 式 prompt 优化（稳定后） | unknown 超 30 天连续 2 周 ⇒ 停，先归一 |

**并行支线**：132 第三态 + 90 unknown 的状态机化分诊（§9），不作为 P0 主线。

---

## 9. 工程收口

### 9.1 第三态/unknown 状态机

`open / investigating / blocked / risk_accepted / closed`：
- 禁止 `unknown` 直接 → `closed`；
- 每条关闭必须有证据工件（测试/commit/DB 行/对账/runbook）；
- `risk_accepted` 必须有 owner + 到期日 + 复审；
- 每周随机抽审；禁止批量改状态。

### 9.2 24 open

- 9 条 MC-4 交另一窗口：A133/A140/A144/A145/A149/A157/A159/A160/A161。
- 15 条产品侧按三桶处置：
  - 需用户裁：A135、W41；
  - 到期核查：A80、A87；
  - 可自推：A95、106、45、24、W26、W57、W62；
  - 外部条件：W59、W72、A137、A179。
- 每条处置必须附判据与复核日；不擅自关。
- ⭐ 处置表：`docs/open-items-disposition-20261129.md`（15 条产品侧 + 9 条 MC-4 handoff；只写建议，不改账本）。

---

## 10. 风险与失败模式

| 概率 | 失败模式 | 缓解 |
|---|---|---|
| 高 | 幂等/账户路由/重启恢复失败 ⇒ 重复单、漏单、幽灵单 | 唯一 gateway + UNIQUE + 对账 + 启动自检 |
| 高 | 数据 stale/PIT/日历错误 ⇒ 基于错误时点决策 | snapshot_id + watermark + HALT |
| 高 | 范围膨胀 + 单人维护 ⇒ 永远到不了无人值守 | P0 只做控制面；砍多 agent/真钱/自动优化 |
| 中 | 存活判据被报告欺骗 ⇒ 假运行 | 产出型判据 + 对账 + 抽审 |
| 中 | lesson 归因过拟合 ⇒ 学到噪声 | 具体标的/特征 + TTL + 人工两臂 |
| 中 | prompt injection/新闻污染 | 数据/指令分离 + 工具 allowlist + 无下单权限 |
| 中 | SQLite/事件重放运维问题 | 单写者 + WAL + 归档 + replay 校验 |
| 低 | 真实券商/合规接入过晚 | 不在本期；接口预留 |

---

## 11. 不做什么（写下来防止悄悄加回去）

- 线上多 agent 辩论。
- 真实券商 / 真实资金。
- 自动 lesson 优化 / 自动 prompt 搜索（P4 前）。
- 复杂 BI 看板。
- 多纸面账户。
- 132+90 大爆炸迁移（降为并行分诊）。
- 为了清零而假收口。
- 在未经校验的情况下让 LLM 直接下单。

---

## 12. 验收清单（可复跑）

> 下列命令中标注「待建」的，是 P0/P1 要新建的入口；其余为现有权威入口。

```bash
# 账本状态（现有）
python -X utf8 scripts/backlog_status.py
python -X utf8 scripts/triage_open_items.py

# 运行态（现有）
powershell -NoProfile -Command "Get-ScheduledTaskInfo -TaskName FinAgent_0800_restart"
netstat -ano | findstr :8888

# 待建：事件账本 append-only / 幂等 / 账户注册表
pytest -q tests/test_agent_events_append_only.py
pytest -q tests/test_order_gateway_contract.py

# 待建：PIT replay 对账
python -X utf8 -m src.agent.decision_ledger --replay-check --date <YYYY-MM-DD>

# 待建：最小日报
python -X utf8 scripts/agent_day_report.py --date <YYYY-MM-DD>

# 待建：账本真相/状态机
python -X utf8 scripts/ledger_truth.py --state-machine
```

---

## 12.1 实施状态（2026-11-29）

| 模块 | 状态 | 证据 |
|---|---|---|
| 控制面（event ledger / registry / PIT / gateway / bypass census / day report） | ✅ 完成 | `docs/superpowers/plans/2026-11-29-control-plane-and-event-ledger.md`；27 测试 |
| 接线（flags / proposal / signal-level shadow mirror） | ✅ 完成（shadow） | `docs/superpowers/plans/2026-11-29-wire-orchestrator-and-daemon.md`；76 新测试 + 67 现有相关 |
| `sim_orders.decision_id` | ✅ 已迁移 | 924 行回填 `legacy:<id>` |
| 学习闭环（lesson schema / outcome attribution / consumer） | ✅ 基础设施完成 | `agent_lessons.py` / `outcome_attribution.py` / `lesson_builder.py`；镜像写 `applied_lessons` |
| durable run 状态机 | ✅ 模块完成 | `agent_runs.py`；未接入日常循环 |
| durable daily runner | ✅ 完成 | `daily_runner.py`；断点续跑、halt、failure 终态 |
| 账本分诊 CSV | ✅ 完成 | `logs/tmp/ledger_triage_20261129.csv`（192 条：24 open + 132 third_state + 36 unknown） |
| shadow 激活闸 | ✅ 模块完成 | `scripts/agent_shadow_gate.py`；连续 5 交易日门 |
| 账本真相报告 | ✅ 完成 | `scripts/ledger_truth.py`；630 = 383 closed + 55 not_todo + 36 unknown + 24 open + 132 third_state |
| 输出型存活 | ✅ 模块完成 | `scripts/agent_liveness.py`；2026-11-13 绿 / 2026-11-29 红 |
| kill switch | ✅ 模块完成 + 镜像守卫 | `src/agent/kill_switch.py`；drawdown/daily_loss/stale snapshot；镜像遇 `HaltTriggered` 即停 |
| preflight 组合器 | ✅ 完成 | `scripts/agent_preflight.py`；红可写 `HaltTriggered` |
| 真实 shadow 运行 / 激活 / 20 日自治 | ⏳ 未做 | 需启动 `web_server` 并带三个 flag；当前未启 |
| 接入日常循环 / 调度器调用 preflight | ⏳ 未做 | 模块已备，未改 `web_server` 调度路径 |

**重要口径**：`backlog_status.py` 的 `done=474` 是复合量；`ledger_truth.py` 把它拆成 **383 真收口 + 55 非待办 + 36 四值 unknown**。132 第三态按 A93 单列。⛔ 不得把 474 当「真收口」。

**数据面（2026-11-30 已回补）**：`stock_daily` 11-16..11-27 回补到 **~7,030 行/天**（Baostock 全宇宙 7,118 只，69,353 行，errs=0），`tests/test_daily_by_date_does_not_silently_truncate.py::test_the_hazard_is_live_not_imaginary` 已转绿；`stock_daily_qfq` 用 Tushare `--fresh --days 20` + `--commit` 补 11-16..11-27（Baostock 正在补 ETF/基金余量）；`index_daily` 10 个指数/天到 11-27（Tushare）；`margin_trading` 到 11-26（Tushare，11-27 SZSE 未发布）。✅ **`minute_bars` 可补**：接口 = `scripts/backfill_minute.py`（Sina `CN_MarketData.getKLineData`，`scale=5`，`datalen=1023`≈35 天，写 live `minute_bars`，`INSERT OR IGNORE`，`_backfill_progress` 续跑，≈24 req/min）。其他源见 `src/utils/negative_claim_gate.py` 的 `minute_bars` 注册表：Baostock `get_minute_history`（5 分钟前复权 → `minute_bars_hist`）、Tushare `stk_mins`（付费 → `minute_bars_5m`）、akshare/东财 `stock_zh_a_hist_min_em`。已启动全宇宙 11-16..11-27 回补（~7,184 只，ETA 约 5 小时）。

**全仓回归口径**：`scripts/watchdog_ctl.py` 是 M2 暂停的 22 字节桩（`@echo off / exit /b 0`，原件在 `scripts/watchdog_ctl.py.M2PAUSED_20261112`），因此 `test_watchdog_budget.py` / `test_watchdog_safe_net_corrupt_state.py` 在收集阶段失败——**设计如此**，两文件需在恢复 watchdog 后再跑。

## 13. 参考

- CoALA: https://arxiv.org/abs/2309.02427
- Reflexion: https://arxiv.org/abs/2303.11366
- FinMem: https://arxiv.org/abs/2311.13743
- FinAgent: https://arxiv.org/abs/2402.18485
- TradingAgents: https://arxiv.org/abs/2412.20138
- MAST: https://arxiv.org/abs/2503.13657
- DSPy: https://arxiv.org/abs/2310.03714
- Bailey & López de Prado (2014), The Deflated Sharpe Ratio, JPM 40(5):94-107
- OpenTelemetry GenAI semantic conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/
- Temporal + LangGraph durable execution: https://temporal.io/blog/temporal-langgraph-plugin-durable-execution
- Event sourcing: https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing
- 本仓顾问原文：`logs/tmp/_advisor_complete_agent_20261129.out.md`（临时区，未提交）
