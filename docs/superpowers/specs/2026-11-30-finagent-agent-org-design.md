# FinAgent 多 Agent 组织设计（S0 · 完全体）

- **状态**：用户 2026-11-30 批准进入 spec（含 15 部门、真多 Agent、14:45 峰时特批）；2026-12-01 完成外部调研 + 顾问质询后修订（Wave 1/2/3、硬预算、反事实消融、MC-4 handoff）
- **日期**：2026-11-30（初稿）· 2026-12-01（修订）
- **范围**：A 股纸面交易；真实资金永远人工确认；MC-4 模型侧仍由另一窗口负责，本文只定接口
- **前作**：`docs/superpowers/specs/2026-11-29-finagent-complete-agent-design.md`（控制面/事件账本/OrderGateway；本文保留并扩展）
- **纪律**：本文所有「现状」均为一手实测（命令与读数见 §2）；未核事项显式标「未核」

---

## 0. 一页结论

### 0.1 什么是 AI Agent

> **Agent = 感知 → 信念/世界模型 → 目标与计划 → 行动 → 结果 → 学习 的闭环，带记忆、工具、预测与自我纠错。**

一个「完全体金融 Agent」不是会下单的 LLM，而是**一个数字交易组织**：每个交易日、每个时间窗都产出八类工件——研究、预测、计划、决策、执行、结算、复盘、进化——每类工件都有责任角色、证据、验收和下游消费者。

判断它是不是 Agent，看四件事：

1. **有看法**：对市场状态、个股、事件有可证伪的预测，预测被记账、被打分；
2. **有分工**：研究、决策、风控、合规、执行、结算互相制衡，不是一个提示词全包；
3. **有记忆**：今天的错会改变明天的决策，且能说清改了哪一条；
4. **有边界**：执行权唯一、真钱人工、异常默认 HALT。

### 0.2 为什么 2026-11-29 的设计不达标

2026-11-29 的设计回答的是「**怎么安全地下单**」：唯一 OrderGateway、事件账本、PIT、幂等、对账、kill switch。它是**控制面**，不是 Agent。它没有回答：

- 谁在盘前研究宏观、事件、行业？
- 谁产生可证伪的预测，预测错了怎么办？
- 谁在盘中监控、谁在盘后归因、谁在夜间进化策略？
- 部门之间如何分工、制衡、升级？

本文补的就是这四层：**组织层（部门/消息/工件/黑板）＋ 认知层（感知/研究/决策/学习）**。控制面保留为底座。

### 0.3 核心架构一句话

**15 个部门只产出结构化工件与消息；确定性 Chair 调度议程；PM 唯一决定；Risk 与 Compliance 并列否决；Execution 唯一执行；append-only 事件流记账；PIT 快照重放；真钱人工审批。**

### 0.4 外部调研与顾问质询后的最终取舍（2026-12-01）

**本轮调研**：MAST 多 Agent 失效分类（NeurIPS 2025）· Agent 记忆综述（arXiv:2512.13564）· 编排框架对比（LangGraph/AutoGen/CrewAI）· 上下文工程（Anthropic 2025）· pass^k 可靠性（τ-bench）· A 股选择性 Agent 框架（IEEE 2026）· 记忆受控评测（arXiv:2605.28359）· ContestTrade（arXiv:2508.00554）· Strat-LLM（arXiv:2605.06024）· 函数调用语义可靠性（arXiv:2607.18261）· 执行算法（Almgren-Chriss/RL）· 金融时序基础模型评测 · OTel GenAI 语义规范。另用 DeepSeek 研究顾问做了一轮压力测试（Qwen 交易顾问路由失败，未采用）。

**顾问最强反对**（记录在案，⛔ 不是权威）：
- 现在上 15 部门，任何增益不可归因；应先完成 shadow、四基线、账本清理、否决质量消融。
- 8GB/单人维护下 15 部门不合理；建议只保留 5 个角色化部门。
- 14:45 关键路径可能因 Challenger/Risk/Compliance/LLM 超时而无法在收盘前完成。
- 0 成交 ⇒ `active lesson` 的 N≥5 永不满足；一期只应产 candidate。
- 80% 软降级是口号，必须硬预算 + 降级白名单。

**最终取舍**（兼顾用户「真多 Agent」裁决与顾问的可执行性）：
1. **15 部门是目标组织，不是第一天全开**：Wave 1 只激活 8 个角色，其中**只有 2 个 LLM 驱动**（PM、challenger）、2 个混合（data、ops，LLM 只做摘要）、4 个确定性服务（risk、compliance、execution、settlement）；拓扑是 Chair 星形，不是 all-to-all。依据：COSMIC 实测 ~5 个专家后新增角色冗余；ACB 的 n(n−1)/2 通道成本；Anthropic orchestrator-worker 约 15× token。Wave 2 加 macro / event / quant / learning / scenario；Wave 3 加 evolver / meta。Wave 1 连续 5 日不干净 ⇒ **坍缩到 5 角色**（Data+Research / PM+Chair / Risk+Compliance / Execution / Ops+Audit）。
2. **风险三态：NORMAL / REDUCE_ONLY / HALT_ALL**。**关键 agent（data/risk/compliance/execution/settlement）**失败/超时、数据 stale、对账不平、Challenger 缺席 ⇒ 默认 **REDUCE_ONLY**（只允许撤单 + 减仓/止损；仍校验持仓/可用/T+1/价格/手数）；**非关键 agent（macro/event/quant/learning/evolver/meta）失败 ⇒ 只降级该 agent，不改变账户风险状态**。HALT_ALL 只用于券商断连/账户被入侵等系统性事件，且需人工 break-glass；O0 **不自动**进入 HALT_ALL。依据：CTP `reduceOnly()` 保留撤单与单腿平仓；Binance reduce-only 中断导致无法平仓是反面教材；SEC 15c3-5 / NYSE 7.19 要求 pre-trade controls + kill switch。
3. **0 成交期学习只产 candidate**；疗效用反事实两臂 replay 测，不把 active 当激活门槛。
4. **成本硬顶 + 降级白名单**，不是 80% 口号。
5. **MC-4 训练/蒸馏移交隔壁窗口**：本文只定义模型注册与接口，不建 Model Factory、不排训练任务。
6. **证明「是 Agent 不是旁白」靠预注册反事实消融**：完整组织 vs 规则-only vs 去 Challenger vs 去 LLM；主指标是否决质量与风险调整损失。

---

## 1. 目标与非目标

### 1.1 目标

| # | 目标 | 判据 |
|---|---|---|
| G1 | 有看法 | 每条预测有 horizon + 打分规则；T+1/T+5 打分；Brier/命中率进日报 |
| G2 | 有分工 | 15 部门各有 charter、工具白名单、记忆命名空间、工件契约；权限矩阵硬约束 |
| G3 | 有记忆 | 四层记忆；lesson 有标的/特征/幅度/消费者；疗效可测 |
| G4 | 可追溯 | `decision_id` / `correlation_id` 贯通 proposal → critique → verdict → order → fill → outcome → lesson |
| G5 | 可重放 | 事件流 + 工件 + PIT 快照可重建任意一天；投影与重放一致 |
| G6 | 可自治 | 激活后连续 20 个交易日 **0 非计划人工干预**（安全干预不计失败）、0 安全违规、20/20 日报 |
| G7 | 有边界 | 真钱 `REAL_TRADING_ENABLED=False`；LLM 无下单工具；异常默认 HALT/HOLD |

### 1.2 非目标

- 真实券商接入、真实资金自动交易（永远人工确认）。
- 换基座 / 训练 / 蒸馏 / 本地模型研究（MC-4 隔壁窗口；本线只留接口）。
- 盘中高频 LLM 调用（峰时规则；唯一例外 14:45，见 §9）。
- 为了清零批量关闭账本条目。
- 复杂 BI 看板（只做最小日报 + 网页面板复用）。

### 1.3 授权边界

- 纸面账户自主；真实资金任何动作都需人工 `ApprovalGranted`。
- 建 `agent_paper`、恢复 A 股线、写生产库：用户 2026-11-29「全部落实批准」。
- **14:45 峰时 LLM 调用**：用户 2026-11-30 特批，仅限本任务，不扩散。
- 提交 git：**未获点名，不提交**（仓库硬规矩）。

---

## 2. 现状（一手实测 · 2026-11-30）

### 2.1 已建成且测试为绿

| 模块 | 证据 |
|---|---|
| 控制面 12 个文件 | `src/agent/decision_ledger.py` / `order_gateway.py` / `agent_registry.py` / `pit_snapshot.py` / `daily_runner.py` / `agent_runs.py` / `kill_switch.py` / `agent_lessons.py` / `outcome_attribution.py` / `lesson_builder.py` / `gateway_adapter.py` / `agent_paper_broker.py` |
| agent 测试 | `python311 -m pytest` 指定 18 个文件：**80 passed / 9.14s** |
| 事件账本 | `agent_events.db`：130 事件（25 DecisionProposed、20 OrderIntent、20 OrderSubmitted、20 OrderRejected(`shadow_no_execution`)、0 OrderFilled） |
| 今日日报 | 20 决策 · 0 成交 · 20 拒单 · 0 lesson · 现金 100,000 · 持仓 0 · reconcile 空 |
| shadow 5 日闸 | 只有 2026-11-30 clean；前 4 个交易日 0 决策 ⇒ **1/5** |
| 数据回补 | `stock_daily` / `stock_daily_qfq` / `index_daily` 均到 2026-11-30 |

### 2.2 三个必须先修的断点（两个闸门恒真 + 一个已知未接线）

> **设计文档已查**：`docs/superpowers/specs/2026-11-29-finagent-complete-agent-design.md` §5.3（逐源 freshness watermark，超时 ⇒ `HaltTriggered`）· §12.1（学习闭环「✅ 基础设施完成」、`agent_runs`「未接入日常循环」、接入日常循环「⏳ 未做」）。
> **记忆库已查**：`~/.claude/projects/C--Users-<USER>/memory/` 中 `finagent-concept-pit-snapshot.md`（概念成分 PIT，不同对象）· `finagent-freshness-*.md`（MC-4/数据哨兵，不同对象）；未检出任何一条说「决策快照 `event_time=now` 是有意设计」。

| 断点 | 性质 | 实测证据 | 后果 |
|---|---|---|---|
| **PIT 新鲜度闸恒真** | **实现与设计不一致**（设计 §5.3 要求逐源 watermark） | `src/agent/pit_snapshot.py:75-79` 的 `is_fresh` 比 `event_time`；`src/agent/orchestrator.py:1356` 与 `src/agent/trading_daemon.py:2890` 都传 `(..., now, now, ...)`；`kill_switch.check_kill_switch` 只读最新一条 | 数据再旧也不会 HALT |
| **回撤/日亏分支被跳过** | **实现缺口** | `agent_paper.is_active=0`；`sim_daily_snapshots` 对 `agent_paper` 0 行 | `latest is None` ⇒ drawdown/daily_loss 两条都不算 |
| **学习闭环未接线** | **设计如此（已知未完成）** | `src/agent/outcome_attribution.py:1-5` 与 `src/agent/lesson_builder.py:1-5` 只有模块 docstring，零调用方；`LessonEmitted=0`；设计 §12.1 逐字「基础设施完成」 | G1/G3 只有 schema，没有生产者 |

补充实测（**均为设计文档 §12.1 已注明的 ⏳，⛔ 不是新缺陷**）：

- `agent_runs` **0 行**；`daily_runner` / `agent_preflight` / `agent_liveness` / `agent_shadow_gate` 在 `src/` 与 `scripts/` 中没有任何调用方 ⇒ 对应 §12.1「接入日常循环 ⏳ 未做」。
- LLM 在交易链里 **0 次出现**；25 条决策全部 `confidence_source=rule`（20 条 `agent_paper` closing_rush、5 条 `portfolio_2` decide）。
- `agent_accounts`：`main_paper`/`portfolio_2` = `paper_research` enabled=0；`agent_paper` = `paper_agent` enabled=1。
- 运行解释器：`web_server`（PID 11508）跑 **Python311**；系统 `python`（3.14.6）**没有 structlog / pytest**。
- 账本：630 = 383 closed + 55 not_todo + **36 unknown** + **24 open** + **132 第三态**（`scripts/ledger_truth.py`）。
- 工作树：3367 untracked + 187 M + 37 D（含 `orchestrator.py`、`trading_daemon.py` 在飞改动）⇒ 多窗口共用，⛔ 不提交、不 stash。

### 2.3 本会话用户裁决记录（审计用）

| 决策 | 用户选择 | 日期 |
|---|---|---|
| 终点 | 激活并跑 20 日自治 | 2026-11-30 |
| LLM 位置 | LLM 提案进主账户；规则-only 作基线 | 2026-11-30 |
| 账本 | 168 条并行支线、逐条状态机、禁止批量关 | 2026-11-30 |
| 告警通道 | 飞书 App API（凭据已配置） | 2026-11-30 |
| 架构 | ① 薄包装 scheduler ② 14:45 批次 ③ 反事实 outcome | 2026-11-30 |
| 峰时规则 | 14:45 特批一次，仅限本任务 | 2026-11-30 |
| 组织形态 | **真多 Agent 组织** | 2026-11-30 |
| 新增部门 | 合规、元认知审计、情景压力、策略进化 | 2026-11-30 |

---

## 3. 组织架构

### 3.1 运行时形态（「真多 Agent」的落地定义）

> 本节定义**目标形态**；实际激活按 §11 的 Wave 1/2/3 分波，Wave 1 只开 8 个完整 agent。

每个部门 = **独立 Agent 实例**：独立身份、charter、工具白名单、记忆命名空间、收件箱/发件箱、token/时间预算、模型路由。部门之间**只通过结构化消息与不可变工件协作**，不共享聊天历史。

执行形态 = **工作池**（默认 2 worker，可配）；不是 15 个常驻 OS 进程。理由：8 GB 机器上常驻进程只增加风险面，不增加智力；独立上下文 + 消息总线 + 工件契约已满足多 Agent 的语义（独立状态、独立记忆、可寻址、可审计）。

```
                    ┌─────────── OrgChair（确定性，非 LLM）───────────┐
                    │ 建当日议程 DAG · 投递消息 · 卡截止 · 超时升级 · HALT │
                    └───────────┬──────────────────────────────────────┘
                                │ agent_messages（append-only）
 ┌──────────┬──────────┬────────┼────────┬──────────┬──────────┬──────────┐
 data      macro      event     quant    portfolio  challenger risk
 steward   analyst    analyst   research manager               officer
 └──────────┴──────────┴────────┼────────┴──────────┴──────────┴──────────┘
                    ┌───────────┴───────────┐
                    │ 工作池（2 worker）      │ ← llm_client / tools allowlist / memory
                    └───────────┬───────────┘
                                │ agent_artifacts（不可变 · schema · hash）
     compliance ─ scenario ─ strategy_evolver ─ meta_auditor ─ learning ─ settlement ─ ops
                                │
                        execution_trader → OrderGateway → PaperBroker
```

### 3.2 部门名册（15）

| # | agent_id | 部门 | 现有底座 | 核心工件 | 权限 |
|---|---|---|---|---|---|
| 1 | `data_steward` | 数据与感知 | pipeline / freshness / PIT | DataHealthReport、Snapshot、HaltRequest | 可请求 HALT |
| 2 | `macro_analyst` | 宏观与 regime | regime / itick / index | RegimeState、MacroBrief、RiskBudgetProposal | 提案 |
| 3 | `event_analyst` | 事件与情绪 | announcements / zzshare / sentiment | EventDigest、EventTags、SentimentScore | 提案 |
| 4 | `quant_researcher` | 量化研究 | factor_researcher / library / backtester | FactorHypothesis、BacktestResult、FactorVerdict | 提案 |
| 5 | `portfolio_manager` | 组合与决策 | allocation_engine / strategist | PortfolioPlan、DecisionProposal、**DecisionFinal** | **唯一决定** |
| 6 | `challenger` | 反方/红队 | deep_thinker / review_system | Critique、CounterEvidence | 必须 Critique；缺席则**新增风险**不成立（减仓/止损不受阻） |
| 7 | `risk_officer` | 风控（量化） | risk_manager / constraints / kill_switch | **RiskVerdict**、HaltDecision | **一票否决** |
| 8 | `execution_trader` | 执行 | gateway_adapter / paper_broker | OrderIntent、ExecutionReport | **唯一可下单** |
| 9 | `settlement_officer` | 结算与归因 | portfolio / unified_reconcile | Reconciliation、PnLAttribution、BaselineReport | 只读 + 报表 |
| 10 | `learning_officer` | 学习与进化 | learning_officer / reflector / agent_lessons | OutcomeAttributed、Lesson、PredictionScore | 提案 |
| 11 | `ops_governor` | 运维与治理 | scheduler / watchdog / notify | DailyReport、Alert、Incident、ApprovalRequest | 告警/审批请求 |
| 12 | `compliance_officer` | 合规（独立于风控） | 公告/监管/限制名单 | **ComplianceVerdict**、RestrictedList、ComplianceAudit | **一票否决**（与 Risk 并列） |
| 13 | `meta_auditor` | 元认知/组织审计 | 事件账本/工件/llm_calls/测试 | OrgAuditReport、DriftFinding、GuardIntegrityReport | **只读**；可 Escalate，不可否决交易 |
| 14 | `scenario_stress` | 情景/压力测试 | 行情/宏观/因子/持仓 | ScenarioSet、StressLossReport、RiskBudgetRecommendation | 提案给 Risk |
| 15 | `strategy_evolver` | 策略进化 | 回测沙盒/因子库 | EvolutionProposal、TwoArmReplay、PromotionRecommendation | 提案；晋升需人工批准 |

### 3.3 新增四部门的 charter

**compliance_officer（合规官）**
- 检查：限制名单（ST、退市风险、监管处罚、关联方、内幕窗口）、交易频率/撤单率、披露义务、留痕完整性。
- 权限：对单笔/单日交易的**合规否决**，与 RiskVerdict 并列生效；不能下单、不能改风控参数。
- 节奏：08:45 盘前（确定性名单检查）、14:45 每批订单、18:05 盘后审计。
- 边界：只读交易与公告数据；不接触真实资金。

**meta_auditor（元认知/组织审计官）**
- 审计组织自身：agent 漂移、prompt 腐烂、预算效率、议程完成率、预测校准、**机制自转**（产出是否触及系统目的，而非只维护机制）、**守卫恒真**（坏样本喂进去是否真的红）。
- 权限：只读；可发 Escalate / Recommendation；不能否决交易；发现必须进日报并带 owner/到期日。
- 节奏：每日轻量指标、每周 OrgAuditReport、每月深审。
- 判据：拿已知坏样本喂守卫，必须红；空转率 = 未触及系统目的的工件占比。

**scenario_stress（情景/压力测试官）**
- 维护情景库：利率、汇率、政策、流动性、相关性崩溃、极端日。
- 输出：压力损失、VaR/CVaR、流动性折扣、降杠杆/对冲建议。
- 权限：提案给 Risk；Risk 不采纳需书面理由（Artifact）。
- 节奏：每周 + 宏观事件前；每日轻量。

**strategy_evolver（策略进化官）**
- 提出策略/参数/因子组合进化候选；必须**两臂 replay（旧 vs 新）+ 样本外 + 人工批准**。
- 权限：只能提案；不能直接改生产策略；promotion 需 `ApprovalGranted` + Risk/Compliance 签字。
- 节奏：每周/每月，谷时。
- 边界：进化候选默认 `candidate`，未批准不生效。

### 3.4 硬权限矩阵

| 动作 | 唯一允许者 | 其他人 |
|---|---|---|
| 发 `DecisionFinal` | `portfolio_manager` | 只能 Proposal/Critique |
| 发 `RiskVerdict`（含否决/限额） | `risk_officer` | 只能建议 |
| 发 `ComplianceVerdict`（含否决） | `compliance_officer` | 只能建议 |
| 调用 OrderGateway / 下单 | `execution_trader` | 工具白名单无下单 |
| 发 `Alert` / `ApprovalRequest` / `DailyReport` | `ops_governor` | 只能 Escalate |
| 标记 turn 失败/超时并升级 | `OrgChair`（确定性） | agent 自己不能 |
| 执行 HALT | `OrgChair`（应 Data/Risk 请求） | 其他 agent 只能请求 |
| 写共享语义记忆 | `learning_officer` / `quant_researcher`（经审批） | 其他 agent 只读 |
| 写他人 episodic 记忆 | 禁止 | — |

### 3.5 消息协议

消息类型：`request / inform / proposal / critique / rebuttal / verdict / decision / escalate / approval / ack`。

每条消息必带：`message_id`、`trade_date`、`from_agent`、`to_agent`、`kind`、`correlation_id`（decision_id 或 run_id）、`deadline_ts`、`schema_version`、`payload_json`、`parent_message_id`，以及 **`as_of`（数据时点）、`source_event_ids`（证据血缘）、`ttl`、`assumptions`、`confidence`**。缺 `as_of` 或 `source_event_ids` ⇒ 接收方必须 `abstain`，⛔ 不得用「看起来对」补。

规则：
- 没有消息就没有动作；**工件是唯一事实来源**。
- `message_id` 全局唯一；`consumer_inbox(message_id UNIQUE)` 去重；重试不改 `message_id`，只改 `attempts`。
- 消息内容 append-only；状态是投影（`agent_message_state`）。
- 超时未处理 ⇒ Chair 升级；Challenger/Risk/Compliance 缺席 ⇒ **只禁止该决策的新增风险（BUY/加仓）**，减仓/止损/kill switch 走独立确定性路径。
- 广播消息必须显式列出收件人，禁止隐式全体。

### 3.6 工件协议

所有 agent turn 只能输出 `AgentOutput`：

```json
{
  "agent_id": "portfolio_manager",
  "trade_date": "2026-12-01",
  "turn_id": "turn-...",
  "artifacts": [
    {"type": "DecisionProposal",
     "payload": {"symbol": "600000", "side": "BUY", "confidence": 0.62,
                 "hypothesis": "...", "horizon": "T+5"},
     "evidence_refs": ["snap-...", "artifact-..."],
     "as_of": "2026-12-01T14:40:00+08:00",
     "source_event_ids": ["evt-..."],
     "confidence": 0.62}
  ],
  "messages": [
    {"to": "challenger", "kind": "proposal", "payload": {"decision_id": "dec-..."},
     "deadline_ts": "2026-12-01T14:50:00+08:00"}
  ],
  "abstain": false,
  "reason": ""
}
```

- schema 校验失败 ⇒ 整个 turn `failed`，不落地半成品。
- 每个工件有 `artifact_id`、`content_hash`、`created_at`、`agent_id`、`type`、`payload_json`、`evidence_refs`、**`as_of`、`source_event_ids`**；缺 `as_of` 的工件不得进决策链。
- 工件不可变；修正用新工件 + `supersedes` 字段。
- 决策相关工件必须带 `decision_id`。

### 3.7 核心工件类型（最小集）

| 工件 | 生产者 | 关键字段 |
|---|---|---|
| DataHealthReport | data_steward | sources[{name, latest_ts, age_sec, stale, watermark}], halt_requested |
| Snapshot | data_steward | snapshot_id, source, event_time, ingest_time, hash, payload_ref |
| RegimeState | macro_analyst | regime, confidence, evidence, risk_budget |
| MacroBrief | macro_analyst | summary, indicators, risks, evidence |
| EventDigest | event_analyst | events[{symbol, type, polarity, importance, source, ts}], sentiment, watchlist |
| FactorHypothesis | quant_researcher | factor, rationale, test_plan |
| BacktestResult | quant_researcher | factor, window, metrics, p_value, dsr, verdict |
| FactorVerdict | quant_researcher | factor, status(keep/retire), evidence |
| PortfolioPlan | portfolio_manager | target_weights, candidates, constraints, horizon |
| DecisionProposal | portfolio_manager | symbol, side, confidence, hypothesis, horizon, evidence_refs |
| Critique | challenger | target_decision_id, objections[], counter_evidence[], severity |
| DecisionFinal | portfolio_manager | decisions[], rationale, dissents, confidence |
| RiskVerdict | risk_officer | decision_id, verdict(approve/veto/resize), limits, size, reasons |
| ComplianceVerdict | compliance_officer | decision_id, verdict, reasons, restricted |
| OrderIntent | execution_trader | decision_id, symbol, side, qty, price_type, expires_at, idempotency_key |
| ExecutionReport | execution_trader | order_id, status, fill, slippage |
| Reconciliation | settlement_officer | cash_diff, position_diff, ok, details |
| PnLAttribution | settlement_officer | pnl, by_symbol, by_factor, by_baseline |
| BaselineReport | settlement_officer | cash, index, rule_only, random, nav_series |
| OutcomeAttributed | learning_officer | decision_id, pnl, return_pct, simulated |
| Lesson | learning_officer | lesson_id, decision_id, symbol, feature, magnitude, confidence, ttl |
| PredictionScore | learning_officer | prediction_id, horizon, brier, hit |
| EvolutionProposal | strategy_evolver | candidate, two_arm_replay, expected_effect, risks |
| StressLossReport | scenario_stress | scenarios, losses, var, cvar, recommendation |
| ComplianceAudit | compliance_officer | trades_checked, violations, conditions |
| OrgAuditReport | meta_auditor | drift_findings, guard_integrity, budget_efficiency, mechanism_self_service_rate |
| DailyReport | ops_governor | health, agenda, decisions, orders, nav, baselines, incidents, interventions, lessons, tokens |
| Alert | ops_governor | severity, reason, dedup_key |
| ApprovalRequest | ops_governor | scope, action, expires_at |
| HaltRequest | data_steward / risk_officer | reason, scope |

### 3.8 外部证据与本设计的取舍

| 来源 | 关键结论 | 本设计怎么用 |
|---|---|---|
| MAST, NeurIPS 2025（1600+ traces / 7 框架） | 41–86.7% 多 Agent 系统有失效；79% 来自规格与协调，不是模型能力 | 权限矩阵、工件契约、确定性 Chair、2 轮上限、dead-letter |
| Agent Memory Survey, arXiv:2512.13564 | Forms/Functions/Dynamics 生命周期视角，取代短期/长期二分 | 四层记忆 + TTL + 冲突隔离 + 写权限 |
| LangGraph / AutoGen / CrewAI 对比 | LangGraph 状态图/检查点更适合生产；AutoGen 更适应；CrewAI 层级协调强 | 采用状态图/检查点**语义**，不引框架依赖；SQLite 单写者 |
| Anthropic, Effective Context Engineering (2025) | context rot：token 越多召回越差；需要压缩/子 Agent/结构化上下文 | 每部门独立上下文 + 不可变工件，不共享聊天历史 |
| τ-bench / pass^k | 多试一致性比单次成功率更能暴露不可靠 | 自治验收加 pass^k（同任务多次） |
| A-Share Selectively Agentic Framework, IEEE 2026 | 默认确定性 Legacy+Narrative，深度推理只作选择性能力 | 盘中零 LLM；14:45 单批次；资源感知 |
| Memory-Controlled Benchmark, arXiv:2605.28359 | 长回测会撞知识截止；原始收益是噪声代理 | 防泄漏 + 四基线 + 反事实消融 |
| ContestTrade, arXiv:2508.00554 | Data Team + Research Team + 内部竞赛 | 数据/研究分工；候选池竞争而非全体辩论 |
| Strat-LLM, arXiv:2605.06024 | 策略对齐是 regime-dependent | macro/regime 决定风险预算；策略分 regime 评估 |
| 函数调用语义可靠性, arXiv:2607.18261 | schema-valid ≠ 语义正确；最强模型语义成功率也只 ~80% | 确定性 verifier + 计算器；schema 只是第一道 |
| Almgren-Chriss / RL execution (2025) | 执行要分解市场冲击与执行风险 | execution_trader 的滑点/切片指标 |
| 金融 TSFM 评测（Chronos/TimesFM/Moirai, 2025–26） | 零样本在金融收益上常弱于基线；需风险感知评测 | 不拿 TSFM 替代 Agent 推理；只作特征候选 |
| COSMIC, IEEE 2026 | ~5 个专家后新增 agent 多为重复分析/低影响评论；协调单线程 | Wave 1 8 角色但只 2 个 LLM；其余确定性服务 |
| Agent Coordination Bound (2026) | all-to-all 通道 n(n−1)/2，协调开销最终吞掉推理增益 | Chair 星形拓扑，不做 all-to-all；团队规模有上限 |
| Anthropic Multi-Agent Research System (2025) | orchestrator-worker，token 约 15× 单 agent；适合并行研究 | LLM 只用在判断环节；重活给确定性工具 |
| CTP `reduceOnly/haltAll` + Binance 2025-10 事件 | reduce-only 保留撤单与单腿平仓；reduce-only 中断导致无法平仓是反面教材 | 三态风险：默认 REDUCE_ONLY，HALT_ALL 仅系统性事件 |
| SEC 15c3-5 / NYSE 7.19 | 市场准入必须有 pre-trade risk controls + kill switch | 确定性前置风控 + kill switch 作为监管级要求 |
| OTel GenAI SemConv 1.30–1.32 | `gen_ai.*` 字段标准化；agent 语义仍在草案 | 观测字段兼容 `gen_ai.*`，不引重型依赖 |

### 3.9 治理清单（顾问指出的缺口）

- **模型注册**：MC-4 模型版本、评测报告、晋升时间；本线只读。
- **变更审批**：策略、阈值、prompt、组织章程的变更必须走 `ApprovalRequest`；未批准不生效。
- **事故响应**：HALT 原因、回滚 runbook、责任人、复盘；每次 HALT 必须有 Incident 工件。
- **备份/恢复**：`agent_events.db` 与 `market_data.db` 的备份、恢复演练、保留期。
- **密钥**：飞书/DeepSeek 凭据只从 `.env` 读；⛔ 不进日志/工件；轮换流程。
- **break-glass**：人工紧急停机入口；使用后必须写 `ApprovalGranted` + Incident，计入非计划干预。
- **保留期**：事件/工件/消息的保留与归档；不删除审计证据。

---

## 4. 运行时

### 4.1 OrgChair（确定性）

- 读 `config/agents/org.yaml` 与交易日历，生成当日 `org_agenda`（DAG）。
- 每个节点：`trade_date / sync / step / agent_id / depends_on / deadline / status`。
- 只投递消息、不生成内容；不解 LLM。
- 启动自检：账户注册表、唯一执行入口、旁路普查、事件表 append-only、消息表可写、预算可用；任一失败 ⇒ `HaltTriggered`。
- 崩溃恢复：`agent_message_state` 中 `claimed` 超时 ⇒ 重投（attempts+1）；2 次失败 ⇒ dead-letter + Escalate。

### 4.2 工作池

- **单写者**：所有控制面写走一个专用 writer 线程/连接（队列提交）；worker 用独立只读连接。WAL + `busy_timeout=5000` + `synchronous=FULL`。
- **短事务**：认领用 `BEGIN IMMEDIATE` 毫秒级完成，写 `status=claimed, lease_expired_at, attempts+1`；**LLM/工具调用在事务外执行**；结果落库用新短事务。
- 每个 turn：claim → 构造上下文（charter + 收件箱 + 黑板切片 + 记忆检索）→ `llm_client.chat_structured`（带工具，事务外）→ 校验 `AgentOutput` → 写工件/消息（短事务）→ 标记 done。
- turn 上限：token（按 agent）、时间（默认 120s）、工具调用（默认 8）。
- 重试：lease 过期或失败 ⇒ `attempts+1`；2 次失败 ⇒ dead-letter + Escalate；**不产生半成品动作**。
- **幂等（稳定业务键）**：`message_id` 全局唯一；`consumer_inbox(message_id UNIQUE)` 拒绝重复投递；`attempt` 只用于观测、**不改变业务键**；工件唯一键 `(effect_id, type, ordinal)`；下单用 `client_order_id UNIQUE`，订单与 outbox 同事务。

### 4.3 黑板

- `agent_blackboard(trade_date, key, artifact_id, version, updated_at)`；只追加版本。
- key 最小集：`data_health`、`regime`、`macro_brief`、`event_digest`、`portfolio_plan`、`risk_budget`、`compliance_status`、`stress_report`、`open_decisions`。
- agent 读黑板快照；写只能通过工件，Chair 投影最新版本。

### 4.4 辩论协议（有界）

一次决策的固定序列：

1. `portfolio_manager` → `DecisionProposal`（≤5 条，每条带 horizon 与 evidence_refs）
2. `challenger` → `Critique`（必须给 objections 或带证据的「无异议」；deadline 10 分钟）
3. `portfolio_manager` → `Rebuttal` + `DecisionFinal`
4. `risk_officer` → `RiskVerdict`（approve/veto/resize，逐单）
5. `compliance_officer` → `ComplianceVerdict`（approve/veto，逐单）
6. `execution_trader` → `OrderIntent` → OrderGateway

约束：最多 2 轮；每消息 token 上限（proposal 4k、critique 2k、rebuttal 2k、verdict 1k）；任一步缺席/超时 ⇒ **该决策的新增风险 fail-closed**，写 `GateEvaluated(passed=false)`；减仓/止损/kill switch 不受此限。

**两臂定义**：
- **LLM 臂** `arm='llm'`：PM 用 `chat_structured` 生成 `DecisionProposal`，进入上面的完整链（Critique → Risk → Compliance → OrderIntent）。
- **规则臂** `arm='rule'`：同一 14:45 PIT 快照，用规则/信号引擎生成 `DecisionProposed(arm='rule')`，**只写事件、不进入 gateway**；用于对照与四基线，不得产生订单。

**SLA 与降级**：Challenger 10 分钟、Risk/Compliance 各 5 分钟、PM 定稿 5 分钟；超时或 LLM 不可用 ⇒ **只 fail-closed 新增风险**（BUY/加仓），允许 SELL/止损/减仓；LLM 不可用 ⇒ PM 用规则版 `DecisionFinal` 或 no-trade；⛔ 任何时候不阻断 kill switch。

### 4.5 调度接入（不重写现有 scheduler）

OrgChair 由 `src/agent/scheduler.py` 的**新增事件**触发，现有事件 handler 不动：

| 事件 | 时间 | 触发内容 |
|---|---|---|
| `agent_org_preopen` | 08:00 | 盘前感知 + 计划（必须 08:50 前结束） |
| `agent_org_midday` | 12:05 | 午间同步 |
| `agent_org_decision` | 14:45 | 决策同步（峰时特批） |
| `agent_org_close` | 18:05 | 盘后报告/归因/研究 |
| `agent_org_night` | 20:05 | 夜间学习/次日计划（避开现有 `evening` 20:00） |

- 每个事件 handler 只做一件事：`OrgChair.run_sync(name)`；不把业务逻辑写进 `web_server`。
- 事件登记进 `_TRADING_DAY_EVENTS`（非交易日跳过）；`EVENT_BUDGET_MIN` 给每个事件配预算。
- `daily_runner` / `agent_runs` 用于 sync 内部步骤的断点续跑；不替换 scheduler。
- `agent_preflight` / `agent_liveness` / `agent_shadow_gate` 必须接入 Chair（否则仍是设计 §12.1 标注的「未接线」状态）。
- 任一事件红 ⇒ `ops_governor` 写 `Alert` + `HaltRequest`；Chair 决定是否 HALT。

### 4.6 P0 修复（三个断点的具体修法）

1. **PIT 新鲜度真咬合**
   - `register_snapshot(event_time=数据自身时间, ingest_time=入库时间)`；`orchestrator.py` 与 `trading_daemon.py` 两处调用点都改。
   - 14:45 的核心价格源 = 当日 5 分钟 bar（最新 bar 年龄 ≤10 分钟）；`stock_daily` 只用于 T-1 及以前。
   - `kill_switch` 不再读「全局最新一条」；改为按**该决策实际引用的 source** 逐源校验 watermark。
   - 新增负控测试 `tests/test_pit_freshness_bites.py`：构造一条 30 分钟前的 bar，闸**必须红**；构造新鲜 bar，闸必须绿（双向夹逼）。
2. **agent_paper 有净值可算（且不绕过事件账本）**
   - **O1 shadow 期保持 `is_active=0`**：`is_active=1` 会把账户拉进 `cash_manager` 的现金收益与 `corporate_action` 的分红/送转路径，这些现金变动**不经过事件账本**，会让 replay 与实盘分叉。
   - settle 步骤用**专用写入器**每日写 `sim_daily_snapshots`（NAV/现金/持仓/日收益），不依赖 `is_active`；`kill_switch` 直接读该账户的快照，drawdown 与 daily_loss 两条分支因此有数据。
   - **O3 激活前**才把 `is_active=1`，且必须先建**非订单现金流的 event bridge**（`CashYieldApplied` / `CorporateActionApplied`）并纳入对账；否则 replay 不一致 ⇒ HALT。
3. **学习生产者接线**
   - `agent_org_night` 调 `learning_officer`：shadow 反事实 outcome → `OutcomeAttributed(simulated=true)` → lesson `candidate`；真实成交才走 `active` 门槛。
   - 日报必须显示 `lessons` 与 `predictions scored`；为 0 时标 `NO_INSTRUMENT`，⛔ 不写成「学习正常」。

4. **A 股数据规则**：data_steward 必须维护停牌 / ST / 退市 / 除权复权 / 涨跌停 / 集合竞价状态；回测与决策按 `as_of` 取当时状态，防幸存者偏差与前视；退市/停牌样本不得从历史中删除。

**红线**：每个新守卫必须附一个**已知坏样本**测试，证明它会红；只证明「好样本会绿」不算。

### 4.7 风险三态与订单分类（裁决 2）

| 状态 | 触发 | 允许 | 禁止 |
|---|---|---|---|
| **NORMAL** | 一切正常 | 全部（经闸门） | — |
| **REDUCE_ONLY** | **关键 agent**（data/risk/compliance/execution/settlement）失败/超时 / 数据 stale / 对账不平 / Challenger 缺席 | 撤单、减仓、止损（仍校验持仓/可用/T+1/价格/手数/停牌/涨跌停） | 新开仓、加仓 |
| **HALT_ALL** | 券商断连 / 账户被入侵 / 系统性事件（**O0 不自动**，人工 break-glass 触发） | 撤单 + 人工 break-glass 减仓/平仓 | 全部自动新订单 |

**订单分类（A 股 long-only）**：
- `BUY` 新开或加仓 ⇒ `risk_delta=+1`；
- `SELL ≤ available_qty` ⇒ `risk_delta=-1`（reduce-only；A 股无融券做空，SELL 不可能增加风险）；
- `SELL > available_qty` ⇒ 直接拒绝（T+1 / 持仓不足）；撤单 ⇒ `risk_delta=0`。
- **REDUCE_ONLY 是账户/策略级状态**，不是订单过滤器；非关键 agent（macro/event/quant/learning/evolver/meta）失败只降级该 agent，不改变账户状态。
- REDUCE_ONLY 不是免检：仍过 symbol 存在、持仓存在、`available_qty`、100 股整数、涨跌停、停牌、价格异常、T+1。
- HALT_ALL 下自动订单全拒；人工 break-glass 必须写 `ApprovalGranted` + `Incident`，并计入非计划干预。

**状态机**：状态变更写 `RiskStateChanged` 事件；恢复到 NORMAL 需要**连续 2 次健康检查通过**且 Risk 批准；每次切换发 `Alert`。⛔ 禁止 agent 自己把 REDUCE_ONLY 改回 NORMAL。

---

## 5. 交易日议程（按用户静默时段排：09:00–12:00 / 14:00–18:00 零 LLM，唯一例外 14:45）

| 时间（北京） | 同步点 | 参与部门 | 关键产出 | LLM |
|---|---|---|---|---|
| T-1 20:00–22:00 | 夜间复盘 | learning / quant / strategy_evolver / PM / meta（周） | Outcome、Lesson、PredictionScore、EvolutionProposal、次日计划草案 | 谷时 |
| 08:00–08:50 | 盘前感知+计划 | data / macro / event / scenario_stress / PM / challenger | DataHealth、Regime、MacroBrief、EventDigest、StressLoss、PortfolioPlan、Critique | 谷时 |
| 08:50–09:25 | 盘前闸门（确定性） | risk / compliance / ops | RiskVerdict、ComplianceVerdict、preflight、HALT 判定 | **零 LLM** |
| 09:30–11:30 | 盘中 | execution / risk / ops | 执行、硬风控、警报 | **零 LLM** |
| 11:30–12:00 | 午间监控（确定性） | execution / risk / ops | 持仓监控、硬风控 | **零 LLM** |
| 12:05–12:25 | 午间同步 | data / event / PM / risk | 午间更新、下午计划 | 谷时 |
| 12:25–14:40 | 盘中 | execution / risk / ops | 执行、硬风控 | **零 LLM** |
| **14:45** | **决策同步（用户特批峰时例外）** | PM / challenger / risk / compliance / execution | Proposal → Critique → DecisionFinal → Verdict → OrderIntent | **峰时特批** |
| 14:57–15:00 | 收盘竞价（确定性） | execution | 最终成交 | **零 LLM** |
| 15:00–18:00 | 结算/数据（确定性） | settlement / data / compliance | Reconciliation、PnLAttribution、BaselineReport、ComplianceAudit、数据补齐 | **零 LLM** |
| 18:05–18:55 | 盘后报告/研究 | ops / settlement / quant / event | DailyReport、归因摘要、因子 P&L、EventDigest | 谷时 |
| 20:00–22:00 | 夜间学习 | learning / quant / PM / evolver（周） / meta（周） / ops | Lesson、PredictionScore、次日计划、晚间总结、OrgAudit（周） | 谷时 |

规则：
- **09:00–12:00 与 14:00–18:00 零 LLM**；唯一例外是 14:45 决策同步（用户 2026-11-30 特批）。
- 盘中事件触发只做确定性规则；若需 LLM，排队到下一个谷时或 14:45。
- 盘前 LLM 必须在 08:50 前结束；未完成 ⇒ 降级为规则盘前版并记 `GateEvaluated(passed=false)`，不拖到 09:00 后。
- 结算对账依赖 `post_market` 数据采集完成（实测可达 17:14）；18:05 报告若数据未齐 ⇒ 标 `data_pending`，**不假装完成**；次日 08:00 补对账并写 `Reconciliation(late=true)`。

---

## 6. 安全不变量（I1–I24）

| # | 不变量 | 失败形态 | 守卫 |
|---|---|---|---|
| I1 | 每笔纸面订单有 decision_id / idempotency_key / account_mode / data_snapshot_id / expires_at | 重复单/幽灵单 | DB NOT NULL/UNIQUE + gateway |
| I2 | 未知账户拒绝；LLM 无下单工具 | 默认放行/越权 | 账户注册表 + 工具 allowlist |
| I3 | 事件表 append-only | 历史被改写 | 触发器/断言 + 测试 |
| I4 | 决策路径 LLM 调用有 decision_id + account | 无法归因 | DB 约束 + 日报红 |
| I5 | lesson 有具体标的/特征才进消费者 | 学到噪声 | schema + 消费者检查 |
| I6 | replay 用 PIT 快照 | 前视偏差 | snapshot_id NOT NULL |
| I7 | freshness 超时 ⇒ HALT/HOLD | 用旧数据下单 | watermark + kill switch |
| I8 | 存活 = 产出在 | 假绿 | 预期事件状态行 |
| I9 | 真实资金硬关 + 人工审批 | 越权真钱 | `REAL_TRADING_ENABLED=False` + Approval |
| I10 | 账本关闭有证据；unknown 不得直接关 | 假收口 | 状态机 + 抽审 |
| I11 | 只有 execution_trader 持有 gateway | 越权下单 | 启动 AST 旁路普查 + 工具注册表 |
| I12 | 每笔订单必须有 PM DecisionFinal + RiskVerdict + ComplianceVerdict + 确定性闸 | 无决定/无风控下单 | OrderGateway 校验事件链 |
| I13 | 每个 turn 有 token/时间/工具上限；超限 = failed + 升级 | 半成品动作 | turn 契约 + Chair |
| I14 | 所有工件 schema 校验 + hash；自由文本不能当决策依据 | 叙事代替证据 | artifact 契约 |
| I15 | agent 只能写自己的记忆命名空间；共享语义层只由 learning/quant 写 | 记忆污染 | 命名空间 + 写权限 |
| I16 | 真钱硬关；real 单必须有未过期 ApprovalGranted | 越权真钱 | 注册表 + 审批事件 |
| I17 | 关键 agent（data/risk/execution/settlement/compliance）连续失败或超时 ⇒ **REDUCE_ONLY**（只许撤单/减仓/止损）；HALT_ALL 仅系统性事件 + 人工 break-glass | 带病运行 / 误杀平仓 | Chair 熔断 + 三态状态机 |
| I18 | 每条预测必须有 horizon + 打分规则；未打分 TTL 后过期并计入 reliability | 只说不验 | 预测台账 |
| I19 | org/agent/sync 三层 token 预算；超限只砍可选部门，绝不砍 risk/execution/compliance | 成本失控/降级下单 | 成本闸 |
| I20 | 任意一天可从事件流 + 工件重建（含非订单现金流：分红/送转/现金收益必须落事件）；replay 不一致 ⇒ HALT | 不可重放 | 事件流 + 投影 |
| I21 | ComplianceVerdict 与 RiskVerdict 并列；任一 veto ⇒ 不下单 | 合规/风控被绕过 | Gateway 校验双 verdict |
| I22 | 进化候选不得直接进生产；两臂 replay + 人工批准 + 样本外 | 策略漂移 | strategy_evolver 权限 + Approval |
| I23 | meta_auditor 只读；不得有交易/配置写权限；发现进日报且有 owner/到期日 | 审计被收买 | 权限矩阵 + 日报 |
| I24 | 压力损失超阈值 ⇒ 降杠杆建议进 Risk；Risk 不采纳需书面理由 | 压力测试摆设 | StressLossReport + 理由工件 |

---

## 7. 记忆（CoALA 四层，按 agent 命名空间）

| 层 | 内容 | 落点 | 写者 |
|---|---|---|---|
| Working | 当日黑板：regime、数据健康、持仓、候选池、事件摘要 | `agent_blackboard`（版本化、只追加） | 各 agent 写工件，Chair 投影 |
| Episodic | 每个 agent 自己的决策/结果/错误 | `agent_memory(agent_id, kind='episodic')` | 本 agent |
| Semantic | 因子库、知识图谱、事件标签、lesson | `factor_library` / `knowledge_graph` / `agent_lessons` | learning_officer / quant_researcher（经审批） |
| Procedural | 策略、闸门、prompt、playbook、组织章程 | `strategies` / `gates` / `prompt_registry` / `org.yaml` | 人工审批或 learning_officer 提案 |

- 每次检索记录 `memory_ids`；lesson 带 `confidence / ttl_days / status`。
- 同一 `(symbol, feature)` 相反 lesson ⇒ `conflicted`，不自动消费，升级 learning_officer 仲裁。
- 禁止跨 agent 直接读写 episodic；共享只走 semantic 层与黑板。
- 遗忘：TTL + 反向证据 + 低使用率；退役不删除（append-only）。

---

## 8. 学习闭环

### 8.1 预测问责

- 每条 Prediction 必带：`prediction_id`、`agent_id`、`subject`、`horizon`（T+1/T+5）、`prediction`、`scoring_rule`（方向命中 / Brier / 分位）。
- 到期由 learning_officer 打分；写 `PredictionScore`。
- 未打分预测 TTL 后过期，计入该 agent 的 reliability（分母），⛔ 不许只报命中率不报样本数。
- 预测只写在自然语言里的 ⇒ `unscorable`，不进决策依据。

### 8.2 Lesson

- shadow 决策 → 反事实 outcome（决策价 + T+1 收盘，`simulated=true`）→ lesson 只能 `candidate`。
- 真实成交 outcome；同 `(symbol, feature, applies_to)` **N≥5、|均值|≥2%、同号≥4/5** ⇒ `active`；TTL 20 交易日；反向证据退休。
- `active` 只允许把置信度最多 ±0.1；**永不动数量/仓位**。
- 无 `symbol` 或 `feature` ⇒ `narrative_only`，不进消费者。
- 疗效用两臂 replay（旧 vs 新）测；未过两臂 ⇒ 不激活。
- **0 成交期 `active` 不成立**：shadow 只有反事实 outcome，lesson 只能 `candidate`；不得把 `active` 当激活门槛。candidate 的疗效用「有 lesson vs 无 lesson」反事实两臂测，只作研究报告，不进生产决策。

---

## 9. 成本与降级

- LLM 全部走 DeepSeek API（`llm_client`）；本地模型只做 embedding，不参与决策。
- **日预算硬顶：1,000,000 输入 / 200,000 输出 tokens**；**周预算硬顶：4,000,000 / 800,000**；**到 100% 硬停，不是软降级**。
- **预算流水**：`llm_calls` 记 `turn_id/model/tokens_in/out/cost/decision_id/ts`；调用前**原子 reservation**，调用后按实际结算；reservation 失败 ⇒ 调度器拒绝新 LLM 任务；OrderGateway 读取预算状态。⛔ 只写「硬顶」而不做 reservation/拒绝 = 口号。
- 分时：**09:00–12:00 与 14:00–18:00 零 LLM**；唯一例外是 **14:45**（用户特批）；其余 LLM 轮次在 08:00–08:50、12:05–12:25、18:05 后、20:00–22:00。
- 降级白名单（不是口号）：
  1. 80% ⇒ 只允许 PM / Risk / Compliance / Execution / Settlement / Ops；research / event 深挖 / quant / learning / evolver / meta 全停；
  2. 100% ⇒ 只允许 Risk / Compliance / Execution / Settlement 的**减仓、止损、对账**；⛔ 不新开仓；
  3. API 不可用 ⇒ **HOLD + 告警**，不降级为未校验下单；
  4. 数据 stale ⇒ 禁新开仓，允许止损/减仓。
- 每日记 **cost per decision / cost per successful outcome**。
- **告警**：飞书 App API（`FEISHU_APP_ID/SECRET/MOBILE` 实测均已配置，长度 >0，但**未实发测试**）；O0 先发一条测试并经用户确认收到，未确认前不得宣称「已出声」。同一 reason 每日最多 1 条。
- **Prompt injection**：新闻/公告/研报是 untrusted data；包裹为数据块、记 hash、工具白名单；输出含指令样式 ⇒ 拒该条 + 告警；注入探针进 O0 测试。

---

## 10. 评估

**第一证据（证明是 Agent 不是旁白）**：预注册**反事实消融**——同一 PIT 下比较 ①完整组织 ②规则-only ③去 Challenger ④去 LLM ⑤去 Risk 额外否决；主指标 = 否决质量 + 风险调整损失 + 校准。若完整组织不优于规则-only，它就是旁白，必须降级或回滚。⚠ 消融只在**离线/影子**跑，⛔ 不在生产关闭 risk/compliance veto。

**否决质量（主指标）**：Risk/Compliance/Challenger 的 precision/recall、避免损失、误否决成本、abstain 质量；用 T+1/T+5 反事实结果结算。
**可靠性**：pass^k（同任务多试全部成功）、议程完成率、截止遵守率、schema 通过率、MTTR、dead-letter 率、**REDUCE_ONLY 可用率、exit-blockage 事件数（必须为 0）**。
**校准**：Brier、命中率、预测样本数（⛔ 不许只报命中率不报分母）。
**覆盖度**：非 HOLD 决策占比、可交易天数覆盖率；「永远 HOLD」是合法结果，但必须报覆盖度/机会成本。
**组织级**：数据健康、消息/工件数、决策/订单/成交、NAV/回撤、四基线、对账、事故、token、cost per decision。
**元审计**：机制自转率、守卫恒真率、预算效率、prompt 漂移。

**四基线**：现金、沪深300 B&H、规则-only（同 14:45 快照、只写事件不下单）、同风险随机入场（同行业/同波动桶，20 seeds 平均）。
**统计门**：任何策略主张先过 DSR/PBO + purged walk-forward + embargo；20 日只报点估计 + bootstrap CI + 覆盖度/机会成本，**不宣称策略有效**；隐藏 holdout（未参与调参的交易日/股票）单列。

**自治验收**：20 交易日 **0 非计划人工干预**、0 安全违规、20/20 日报、≥2 次 kill-switch 演练（注入 stale/回撤，验证真的 HALT）、四基线完整、反事实消融报告完整。
**干预分类**：安全干预（kill switch、止损、减仓、HALT）是**正确行为**，不计失败；非计划干预（人工改 `sim_*`/`agent_*`、改 flag、非计划重启、手工补单）才计入失败。`ApprovalGranted`（真钱/进化晋升）单列，不算失败。

---

## 11. 路线图（stop_when）

| 阶段 | 周期 | 交付 | 停止条件 |
|---|---|---|---|
| **O0a 真相与安全（D1–D5）** | 1 周 | PIT `event_time` 修复 + 双向新鲜度闸；agent_paper 专用净值快照 + 最小 paper 闭环（决策→订单→账本→净值→对账）；risk 三态在 OrderGateway 强制（O0 只 NORMAL/REDUCE_ONLY；HALT_ALL 人工）；最小 outbox/短事务 + 稳定幂等键（`consumer_inbox` / `client_order_id`）+ 崩溃/重复投递红测；成本流水/日报最小字段 | PIT 坏样本不红 / 重复投递产生重复订单 / 对账不平 ⇒ 停 |
| **O0b 组织运行时（D6–D10）** | 1 周 | 消息总线/工件/黑板/Chair/worker pool/turn 契约/成本闸/可观测；8 角色 Wave 1；单 writer + lease | 崩溃/重启丢消息或重复投递 ⇒ 停；守卫坏样本不红 ⇒ 停 |
| **O1 交易脊柱（Wave 1）** | 2 周 | **8 个角色**：PM / challenger 为 LLM；data / ops 为混合（LLM 只做摘要）；risk / compliance / execution / settlement 为确定性服务；macro / event / scenario 用**确定性最小版**（不是 LLM agent）；五同步点；preflight/liveness/shadow_gate 接入 Chair；仍 shadow | 连续 5 交易日不干净 ⇒ **坍缩到 5 角色**（Data+Research / PM+Chair / Risk+Compliance / Execution / Ops+Audit）并重评 |
| **O2 研究与事件（Wave 2）** | 2 周 | macro / event / scenario 升级为完整 agent；quant_researcher / learning 接入；预测台账 + 打分 + 反事实 lesson | 预测无法打分或 lesson 无法具体化 ⇒ 停，简化 |
| **O3 激活与 20 日自治** | 4 周 | 用户点头后开 `is_active`/关 shadow；20 日自治 + 演练 + 周审 | 连续 3 天同因**非计划**干预 / 2 天 stale / 3 天超预算 ⇒ 停 |
| **O4 进化（Wave 3）** | 持续 | strategy_evolver / meta_auditor；prompt 优化（DSPy 后期）；事件触发扩展 | 任何进化未经两臂 replay + 人工批准 ⇒ 不生效 |

**并行支线 L**：168 条账本项（132 第三态 + 36 unknown）逐条状态机；24 open 按 `docs/open-items-disposition-20261129.md`；优先 `106`（数据静默截断/缓存淘汰）与 `45`（ann_date）；**Wave 1 期间至少完成这两批**（直接影响 agent 数据质量）；每周 2 批；禁止批量关；单批证据缺失 >30% ⇒ 停，修判据。

---

## 12. 失败模式与缓解（MAST 类）

| 概率 | 失败模式 | 缓解 |
|---|---|---|
| 高 | 多 Agent 信息丢失/角色混淆 | 结构化工件 + 权限矩阵 + schema 校验；不靠聊天历史 |
| 高 | 验证缺失 | Challenger 必须发言；Risk/Compliance 双否决；确定性闸 |
| 高 | 无限辩论/成本失控 | 2 轮上限、token/时间预算、Chair 截止 |
| 高 | 消息丢失/重复投递 | append-only 内容 + 状态投影 + turn 幂等 + 重投上限 |
| 中 | 假绿守卫 | meta_auditor 坏样本喂靶；守卫必须能红 |
| 中 | 机制自转 | 机制自转率进周报；产出必须触及系统目的 |
| 中 | 预测不可打分 | 预测 schema 强制 horizon/scoring_rule；unscorable 不进决策 |
| 中 | LLM 不可用 | HOLD + 告警；不降级为未校验下单 |
| 低 | 真实券商/合规接入过晚 | 不在本期；接口预留 |

---

## 13. 不做什么（写下来防止悄悄加回去）

- 真实券商 / 真实资金自动交易。
- 盘中高频 LLM（唯一例外 14:45）。
- 无界自由辩论 / 无仲裁多 Agent。
- 自动 lesson 优化 / 自动 prompt 搜索（O4 前）。
- 复杂 BI 看板。
- 多纸面账户（基线用事件影子，不建账户）。
- 为了清零而假收口。
- 未经校验让 LLM 直接下单。
- 未经两臂 replay + 人工批准的策略进化。

---

## 14. 验收清单（可复跑）

```bash
# 账本真相（现有）
python311 -X utf8 scripts/ledger_truth.py

# 运行态（现有）
netstat -ano | findstr :8888
powershell -NoProfile -Command "Get-ScheduledTask -TaskName 'FinAgent*' | Select TaskName,State"

# 控制面测试（现有，py311；18 文件 / 80 passed）
python311 -m pytest -q tests/test_agent_events_append_only.py tests/test_order_gateway_contract.py \
  tests/test_agent_registry.py tests/test_pit_snapshot_freshness.py tests/test_agent_day_report.py \
  tests/test_agent_liveness.py tests/test_agent_shadow_gate.py tests/test_agent_preflight.py \
  tests/test_kill_switch.py tests/test_agent_runs.py tests/test_daily_runner.py \
  tests/test_agent_lessons.py tests/test_gateway_adapter.py tests/test_agent_flags.py \
  tests/test_orchestrator_gateway_flag.py tests/test_daemon_gateway_flag.py \
  tests/test_agent_paper_broker.py tests/test_agent_order_bypass_census.py

# 待建：组织运行时
pytest -q tests/test_org_chair.py tests/test_agent_message_bus.py tests/test_agent_artifacts.py
pytest -q tests/test_turn_contract.py tests/test_authority_matrix.py tests/test_cost_governor.py
pytest -q tests/test_risk_state_three_modes.py tests/test_reduce_only_validation.py
pytest -q tests/test_consumer_inbox_idempotency.py tests/test_outbox_crash_recovery.py
pytest -q tests/test_lease_reclaim.py tests/test_counterfactual_ablation.py

# 待建：PIT 真咬合 / 对账
pytest -q tests/test_pit_freshness_bites.py
python -X utf8 -m src.agent.decision_ledger --replay-check --date <YYYY-MM-DD>

# 待建：组织日报
python -X utf8 scripts/agent_org_report.py --date <YYYY-MM-DD>

# 待建：账本状态机
python -X utf8 scripts/ledger_truth.py --state-machine
```

---

## 15. 与 2026-11-29 设计的关系

| 2026-11-29 | 本文 | 说明 |
|---|---|---|
| 单 agent + 确定性验证 | 15 部门 + 确定性 Chair | 用户 2026-11-30 改为真多 Agent；安全性由权限矩阵与唯一执行入口保证 |
| 事件账本 / OrderGateway / 账户注册表 / kill switch / 日报 | 保留 | 作为 O1 底座 |
| P0–P4 路线图 | O0–O4 | 重新按组织建设排序；5 日 shadow 在 LLM/PM 臂上线后重新计数 |
| 24 open + 132 第三态 + 36 unknown | 并行支线 L | 不阻塞 O1；逐条状态机 |

### 15.1 MC-4 接口（训练/蒸馏移交隔壁窗口）

- 本文**不建 Model Factory、不排训练/蒸馏任务**；训练、蒸馏、评测由隔壁窗口负责（用户 2026-12-01 裁决）。
- 本线只消费：`model_registry(model_id, version, eval_report, promoted_at)`；任何本地模型进本线必须带**固定的 601 评测集 / hard_ruler 评测 + 污染审计**；未过闸 ⇒ 不接入。
- Provider 契约：`ModelProvider.predict(as_of, trade_date, feature_hash, decision_context) → {model_id, version, prediction, uncertainty, status, evidence_hash, schema_version}`；只读连接/文件快照/HTTP；超时返回 `MODEL_UNAVAILABLE`；不写训练、不回调 O0、不阻塞调度；不可用 ⇒ 规则臂。
- 模型不可用/未过闸 ⇒ 本线用 DeepSeek API 或规则臂，⛔ 不降级为未校验本地模型。
- 接口事件：`ModelPromoted` / `ModelRetired`（若隔壁窗口提供）；本线只读，不改模型。

---

## 16. 参考

- CoALA: https://arxiv.org/abs/2309.02427
- Reflexion: https://arxiv.org/abs/2303.11366
- FinMem: https://arxiv.org/abs/2311.13743
- FinAgent: https://arxiv.org/abs/2402.18485
- TradingAgents: https://arxiv.org/abs/2412.20138
- MAST: https://arxiv.org/abs/2503.13657（NeurIPS 2025）
- Agent Memory Survey: https://arxiv.org/abs/2512.13564
- ContestTrade: https://arxiv.org/abs/2508.00554
- Strat-LLM: https://arxiv.org/abs/2605.06024
- Memory-Controlled Benchmark: https://arxiv.org/abs/2605.28359
- Function-calling semantic reliability: https://arxiv.org/abs/2607.18261
- τ-bench: https://arxiv.org/abs/2406.12045
- A-Share Selectively Agentic Framework: https://ieeexplore.ieee.org/document/11687303
- Anthropic context engineering: https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- Anthropic multi-agent research system: https://www.anthropic.com/engineering/multi-agent-research-system
- COSMIC: https://ieeexplore.ieee.org/document/11417193
- Agent Coordination Bound: https://zenodo.org/records/19557626
- SEC Rule 15c3-5: https://www.ecfr.gov/current/title-17/chapter-II/part-240/subject-group-ECFRc8401dcba174f73/section-240.15c3-5
- CTP reduceOnly/haltAll: https://github.com/hitrading/ctp-node
- Execution RL: https://arxiv.org/abs/2510.22206
- DSPy: https://arxiv.org/abs/2310.03714
- Bailey & López de Prado (2014), The Deflated Sharpe Ratio, JPM 40(5):94-107
- OpenTelemetry GenAI semantic conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/
- 事件溯源: https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing
- 本仓前作: `docs/superpowers/specs/2026-11-29-finagent-complete-agent-design.md`
- 24 条处置表: `docs/open-items-disposition-20261129.md`
