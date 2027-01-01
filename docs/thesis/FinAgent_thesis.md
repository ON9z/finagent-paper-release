# 基于 LLM 多智能体的 A 股自动化任务编排与约束执行框架设计与验证

**本科毕业设计（论文）**

专业：自动化  
学校：广东海洋大学  
日期：2026 年 12 月

---

## 摘要

大语言模型（LLM）能够把自然语言交易想法转化为候选动作，但金融交易同时受到 T+1、整手、涨跌停、ST、停牌、交易时段、费用与滑点等硬约束。单个 LLM 直接给出订单，容易出现“会写代码但不会交易”的问题：它可能生成无法成交的数量、越过涨跌停、或在非交易时段下单。本文以 A 股为验证场景，设计并实现一个 LLM 多智能体的自动化任务编排与约束执行框架。

框架把交易研究拆成四类职能：信息提取 Agent、候选生成 Agent、约束校验 Agent、反馈调度 Agent；由确定性 Chair 按“生成—校验—反馈—修正”的闭环调度，最多迭代三轮。A 股规则被实现为可执行硬门控，复用仓库已有的 T+1、涨跌停、ST、整手、卖出零股与费用计算模块，并补充交易时段、集合竞价、最小价格变动、停牌与参与率约束。系统输出结构化工件、逐条违规记录和成本记录，保证任务可复现、失败可追溯、约束可检查。

v2 的 1.00/0.00 数字因臂同路径、违规双计、切分不符预注册、LLM 结构化输出未被读取而废弃。修复后的 v3 在预注册窗口的稀疏 pilot 上完成 120/90/40 个任务（dev/test/holdout）：完整闭环 multi_agent 三套均为 1.000 完成率、0 违反；单 Agent 为 0.992/1.000/1.000，去反馈为 0.967/0.956/1.000，去约束为 0.933/0.944/1.000（接受率均 1.000），平铺为 0.983/0.911/0.950。结果显示：LLM 候选生成本身已能避开多数规则违反，确定性闸门挡下剩余非法候选，反馈修复主要修复 tick/整手类问题；在本 pilot 上“多 Agent 一定优于单 Agent”并不成立，可识别的增益来自是否执行反馈修复。论文最后讨论框架在“LLM 参与、规则硬约束、需要闭环迭代”的其他自动化任务中的可迁移性。

**关键词**：大语言模型；多智能体；A 股；任务编排；约束执行；自动化系统

## Abstract

Large language models can turn a natural-language trading idea into candidate actions, but A-share trading is governed by hard rules: T+1 settlement, board lots, price limits, ST/suspension, trading sessions, fees and slippage. A single LLM often produces orders that cannot execute. This thesis designs and implements an LLM multi-agent orchestration and constraint-execution framework validated on A-shares. Four functional agents—information extraction, candidate generation, constraint validation and feedback scheduling—run under a deterministic chair in a bounded generate-validate-feedback-correct loop. The framework reuses the repository's existing T+1, price-limit, ST, board-lot, odd-lot and fee modules, and adds session, call-auction, tick-size, suspension and participation gates. Structured artifacts, per-task violation records and cost records make each task reproducible and auditable. The v2 numbers are discarded after an audit found collapsed arm paths, double-counted violations, a non-preregistered split, and a structured-output parsing bug. A corrected v3 sparse pilot on the pre-registered windows covers 120/90/40 tasks (dev/test/holdout). The full loop reaches 1.000 completion with zero violations on all three splits; single-agent reaches 0.992/1.000/1.000, no-feedback 0.967/0.956/1.000, no-constraint 0.933/0.944/1.000 (accepting every candidate), and flat 0.983/0.911/0.950. The pilot shows that LLM candidate generation already avoids most rule violations, deterministic gates block the rest, and feedback repair mainly fixes tick/board-lot cases. On this pilot, “multi-agent is always better than single-agent” does not hold; the identifiable gain comes from whether feedback repair runs.

**Keywords**: LLM; multi-agent; A-share; task orchestration; constraint execution; automation

---

## 第 1 章 绪论

### 1.1 研究背景

2023 年以来，LLM 从“问答”走向“工具调用与任务执行”。PandaAI Qube 把一句话拆成数据获取、因子构建、回测等可查看、可调整、可复用的工作流节点；EVO 把研究过程沉淀为版本化资产；A2A 进一步提出多 Agent 办公室，让不同 Agent 分工、验证、反馈。JoinQuant、RiceQuant、BigQuant、掘金量化等平台则证明了 PIT 数据、交易摩擦与可复现回测的重要性；问财、妙想把自然语言选股与诊断带到 C 端；QuantSkill 强调可组合技能。

但金融任务与一般代码生成不同：模型输出必须经过市场规则校验，且校验失败要能反馈给候选生成方。仓库此前的 FinAgent 已有因子、策略、回测、纸面账户与多 Agent 组织，但“生成—校验—反馈—修正”的闭环尚未在工程上闭合：约束校验分散在 `constraints.py`、`paper_broker.py` 与 `order_gateway.py`，没有统一的违规记录；反馈只在夜间学习，不在一次决策内重试。

### 1.2 研究问题

1. 如何把 A 股规则形式化为 Agent 可执行的硬门控？
2. 四角色闭环能否比单 Agent、无约束 LLM 提高任务完成率、降低约束违反率？
3. 去掉约束校验 Agent、反馈调度 Agent 或层次编排，分别损失多少？
4. 系统成本（LLM 调用、token、时延）是否可接受？

### 1.3 主要工作

- 设计信息提取、候选生成、约束校验、反馈调度四类 Agent 与确定性 Chair；
- 复用并补齐 A 股约束引擎，建立统一违规台账与指标；
- 实现可复现实验 harness，比较完整闭环、单 Agent、无约束 LLM 与三项消融；
- 将框架接入 FinAgent 公测系统，提供只读工作流/约束审计与论文实验页。

### 1.4 论文结构

第 2 章综述相关技术；第 3 章给出需求与总体设计；第 4 章说明关键模块；第 5 章给出实验；第 6 章说明系统实现与测试；第 7 章总结与展望。

## 第 2 章 相关技术与文献综述

### 2.1 LLM 多智能体编排

LangGraph、AutoGen、CrewAI 等框架提供角色、消息、工具与状态机；MAST（NeurIPS 2025）指出多 Agent 失败多来自系统设计，尤其是“没有验证/验证不完整”。因此本文不采用无界辩论，而采用确定性 Chair + 有界反馈。TradingAgents 等工作证明角色分工有价值，但也提示在线辩论的成本与不稳定性。

MASEV 进一步指出，只看端到端任务完成率会忽略协调效率、通信质量、角色遵从与涌现行为；金融多 Agent 的风险评估也应覆盖 workflow 与系统层。Nature Machine Intelligence 2026 的实验则提醒：当单 Agent 能力足够强时，多 Agent 协作的收益可能消失甚至为负。因此本文不主张“多 Agent 一定更强”，只主张在**硬约束执行**这一特定任务上，独立校验与反馈修正是必要的；实验同时报告单 Agent 与无约束基线。

### 2.2 约束感知规划

金融 Agent 需要把外部规则作为硬约束，而不是提示词里的“请遵守”。本文把约束分为：市场规则（T+1、涨跌停、整手、ST、停牌、交易时段）、账户规则（现金、持仓、可用数量）、成本规则（佣金、印花税、过户费、滑点）。约束校验 Agent 返回结构化 violation，反馈 Agent 据此修正候选。

### 2.3 A 股交易规则

A 股与期货的差异是本文改造的重点：股票无杠杆、T+1、买入 100 股整数倍（科创板 688 最小 200 股、之后 1 股递增）、主板 10%/创业板与科创板 20%/北交所 30%/ST 5% 涨跌幅、集合竞价与连续竞价、停牌与退市、佣金/印花税/过户费。期货的保证金、换月、夜盘、合约乘数不再适用，论文附录给出逐项对照。

### 2.4 评估方法

系统层面指标：任务完成率、约束违反率、迭代收敛步数、LLM 调用/token/时延。策略层面指标（收益、Sharpe、回撤）只作辅助，且必须先过 PIT、交易摩擦与 DSR/PBO 门槛，避免把“回测幻觉”当成系统有效性。

## 第 3 章 需求分析与总体设计

### 3.1 功能需求

1. 从 PIT 快照提取事实（价格、成交、涨跌停、ST、持仓）；
2. 生成一个或多个候选订单；
3. 对候选执行 A 股硬约束校验；
4. 把违规转成修正提示，有限轮重试；
5. 记录每步工件、违规、成本，支持复现与审计；
6. 提供只读页面展示工作流、约束与实验指标。

### 3.2 非功能需求

- 只读/纸面：不接真实券商，不下真钱单；
- 可追溯：`run_id/arm/task_id/iteration` 贯通；
- 可复现：固定数据切分、温度、模型与预注册；
- 内存友好：按日分块查询，单进程，RSS 上限；
- 安全：不写生产表，密钥不入日志。

### 3.3 总体架构

```
PIT 数据视图 → 信息提取 Agent → 候选生成 Agent
                      ↑                 ↓
               反馈调度 Agent ← 约束校验 Agent
                      ↓
              结构化工件 / 违规台账 / 指标
```

确定性 Chair 按顺序调用角色；校验失败时把 violation 转为修正提示，最多 3 轮；超过上限记为失败，不伪造成功。

图 3-1 系统总体架构 (image not in package) <!-- link target not shipped -->

### 3.4 有限状态机与安全不变量

把一次决策建模为确定性 FSM：

状态：`IDLE → EXTRACT → GENERATE → VALIDATE → (ACCEPT | FEEDBACK → REPAIR → VALIDATE) → REJECT/HALT`。

**表 3-1 编排 FSM 的状态迁移**

| 当前状态 | 事件 | 下一状态 | 守卫 |
|---|---|---|---|
| IDLE | start | EXTRACT | 任务合法 |
| EXTRACT | extracted | GENERATE | 事实 schema 合法 |
| GENERATE | generated | VALIDATE | 候选 schema 合法 |
| VALIDATE | ok | ACCEPT | violations 为空 |
| VALIDATE | violation | FEEDBACK | violations 非空 |
| FEEDBACK | retry | REPAIR | 迭代 < K |
| FEEDBACK | give_up | REJECT | 迭代 = K |
| REPAIR | repaired | VALIDATE | 修复后候选合法 |
| 任意 | halt | HALT | 数据/校验器异常 |

安全不变量：

1. 没有 `VALIDATE(ok)` 不得 `ACCEPT`；
2. 迭代达到 K 必须 `REJECT`，⛔ 不允许静默成功；
3. 校验器异常/数据缺失 ⇒ `halt`（fail closed）；
4. 每个状态迁移都写工件与时间戳，可回放。

`src/thesis/fsm.py` 实现了该迁移表并测试“无校验不得接受”“非法迁移必报错”。

图 3-2 编排有限状态机 (image not in package) <!-- link target not shipped -->

### 3.5 反馈控制视角

把候选订单与 A 股约束视为被控对象，violation 为误差信号：

- 传感器/比较器 = 约束校验 Agent；
- 控制器 = 反馈调度 Agent（把 violation 转为修正提示/确定性修复）；
- 执行器 = 候选生成 Agent（LLM 或规则）；
- 饱和 = 迭代上限 K；稳态误差 = 最终 violations；振荡 = 同一 violation 连续重复。

系统不追求“最优控制”，而追求**有界稳定**：在 K 轮内收敛到 0 违规，或明确失败；用收敛步数、触顶率、重复违规率衡量，而不是只看最终收益。

图 3-3 反馈控制回路 (image not in package) <!-- link target not shipped -->

### 3.6 与现有 FinAgent 的映射

**表 3-2 论文角色与 FinAgent 现有模块的映射**

| 论文角色 | 现有角色/模块 |
|---|---|
| 信息提取 | data_steward、macro_analyst、event_analyst、quant_researcher |
| 候选生成 | portfolio_manager、challenger |
| 约束校验 | risk_officer、compliance_officer、execution_trader、`constraints.py`、`hard_gates.py` |
| 反馈调度 | org_chair、ops_governor、learning_officer |

## 第 4 章 关键模块设计与实现

### 4.1 约束引擎

复用 `src/simulation/constraints.py` 的 `validate_order`、`check_t1_constraint`、`check_price_limit`、`check_st_stock`、`check_board_lot`、`check_sell_lot`；新增 `src/thesis/hard_gates.py` 的交易时段、集合竞价、tick size、停牌、参与率。`constraints_adapter.py` 组合 `constraints.validate_order` + hard gates，并按 `gate_id` 去重；费用只在纸面仿真 `paper_sim.py` 中计算，不参与校验（⛔ 不写不存在的 `pretrade.check` 路径）。

### 4.2 四角色编排器

`src/thesis/orchestrator.py` 实现 `run_task(task, arm)`：分阶段臂先调用一次信息提取 LLM，再生成候选 → 校验 → 修复/反馈 → 再校验；`feedback.py` 对整手、tick、涨跌停做确定性修复，LLM 负责候选与假设。每次运行记录 `iterations/calls/tokens/latency_ms`，并把 FSM 状态写入 `fsm_state`。

需要澄清“多 Agent”的含义：约束校验与反馈调度是**确定性模块**（`constraints_adapter.py`/`feedback.py`），不是额外的 LLM agent；`multi_agent` 指“提取—生成—校验—反馈”的分工结构与两段 LLM 调用，不指四个独立模型。这样设计是因为 A 股硬约束必须可复现、可单测，不能交给 LLM 自由裁量。

### 4.3 实验臂

`src/thesis/arms.py` 用 `stages` 字段区分调用图，而不是只改提示词：

**表 4-1 七个实验臂的调用图**

| arm | stages | 校验闸 | 反馈 | 调用图 |
|---|---|---|---|---|
| quant_only | none | 是 | 否 | 规则候选 |
| multi_agent | staged | 是 | 是 | 提取 LLM + 生成 LLM + 闸门 + 至多 2 次修复 |
| single_agent | single | 是 | 否 | 单次 LLM（自检提示）+ 闸门 |
| unconstrained | direct | 否 | 否 | 单次直接给单，违规只测量 |
| no_constraint | staged | 否 | 否 | 两次调用，去掉闸门 |
| no_feedback | staged | 是 | 否 | 两次调用 + 闸门，不重试 |
| flat | flat | 是 | 否 | 四角色压平为一次调用，无层次 |

`single_agent` 与 `flat` 都是一次调用，差异只在角色框架（单 Agent 自检 vs 四角色平铺），因此这一对只隔离“角色分解”，不隔离调用图；论文在 5.7 明确这一点。所有臂都用同一个确定性校验器；`校验闸=否` 的臂仍记录 violation，`valid` 统一按“零违反”计算。

### 4.4 数据与安全

`data_view.py` 以 `mode=ro` 打开市场库，按日取流动性 top 股票；论文实验不写 `sim_*`/`agent_events`，也不新建数据库，全部运行记录写入 `logs/thesis/*.json`。冒烟测试记录：一次真实 LLM 任务前后，`market_data.db` 的字节数与 mtime 均不变（16205266944 B）。

## 第 5 章 实验设计与结果分析

> **状态：v3 稀疏 pilot 已完成（2026-12-10）。**
> v2 的 5 天便利样本、臂同路径、违规双计与“接受当通过”均已废弃，只作
> 探索性记录，不出现在本章表格。v3 修复了 harness（`stages` 区分调用图、
> 读 `parsed`、去重、统一 `valid`、预注册/代码/config 哈希与跨臂
> `task_id` 集校验），在 2024-01–2025-06 / 2025-07–2026-06 /
> 2026-07–2026-11 三个预注册窗口上每 30 个交易日抽 1 天 × 10 只，
> 完成 dev/test/holdout 三套（120/90/40 任务/臂）。
> **v3 是稀疏 pilot，不是 5 日步长全量确认性实验；本章不把 pilot 写成
> 最终确证。**

### 5.1 数据切分

Dev 2024-01–2025-06、Test 2025-07–2026-06、Holdout 2026-07–2026-11；PIT、固定种子、每 **30** 个交易日抽样 1 天 × 10 只（v3 稀疏 pilot）。股票池只取沪深 A 股（60/68/00/30 开头），排除 ETF/基金/债券/北交所，避免 ETF 的成交额挤占流动性排名。预注册见 `docs/thesis/prereg.md`，冻结哈希见 `docs/thesis/freeze-v3.md`。

图 5-1 实验流程与数据切分 (image not in package) <!-- link target not shipped -->

### 5.2 评价指标

- `completion_rate` = `valid=True`（零违反）/任务数，所有臂同一定义；
- `accepted_rate` = 臂自身闸门接受/任务数；无约束臂可高于 completion；
- `accepted_invalid_rate` = 被接受但仍有违反的任务比例；
- `violation_events_per_task` = violation 实例/任务（不是“违规任务比例”）；
- 迭代步数均值/中位/触顶率；
- `calls_per_task`、tokens、时延；
- 辅助：有效订单率、弃权率、风险调整损失。

> **实验版本说明**：v1 因 `load_tasks` 使用当日 close/全天 amount/全天 volume 而带有前视偏差，已作废。v2 未按预注册窗口，只作探索性记录。v3 还修了一个仪器缺陷：`LLMClient.chat_structured` 把结构化结果放在 `parsed`，旧 harness 读的是 `data`，导致所有 LLM 臂实际使用回退候选；修复后 v3 才真正读取模型输出。修复前的 v3-preliminary 数字不引用。`docs/thesis/freeze-v3.md` 记录最终冻结哈希。

### 5.3 开发集结果（120 任务/臂）

**表 5-1 开发集结果**

| arm | 完成率 | 接受率 | 接受但违规 | 违规实例/任务 | 迭代均值 | calls/任务 | tokens | 时延 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| quant_only | 0.9583 | 0.9583 | 0.0000 | 0.0417 | 1.00 | 0.00 | 0 | 0 |
| multi_agent | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 1.04 | 2.01 | 103459 | 2929 |
| single_agent | 0.9917 | 0.9917 | 0.0000 | 0.0083 | 1.00 | 1.00 | 60174 | 2005 |
| unconstrained | 0.9833 | 1.0000 | 0.0167 | 0.0167 | 1.00 | 1.00 | 57855 | 1823 |
| no_constraint | 0.9333 | 1.0000 | 0.0667 | 0.0667 | 1.00 | 2.00 | 104478 | 3238 |
| no_feedback | 0.9667 | 0.9667 | 0.0000 | 0.0333 | 1.00 | 2.00 | 102438 | 3384 |
| flat | 0.9833 | 0.9833 | 0.0000 | 0.0167 | 1.00 | 1.00 | 74110 | 2953 |

开发集共 120 个任务/臂。完整闭环 multi_agent 的完成率为 1.0000、接受率 1.0000、平均迭代 1.04；单 Agent 为 0.9917，去反馈为 0.9667，去约束为 0.9333（接受率 1.0000），平铺为 0.9833，无约束为 0.9833（接受率 1.0000）。无约束/去约束臂的接受率高于完成率，说明“系统不拦”不等于“订单合法”；差值即被闸门挡下的候选比例。multi_agent 的增量主要来自确定性反馈修复：本 split 有 5 个任务进入第二轮、4 个任务被修复；未修复的 violation 类型（如无具体 gate 的 legacy_validate）直接计入失败。该结论只覆盖本样本出现的违规类（整手、tick、涨跌停），不外推到 T+1/停牌等未触发类。

### 5.4 测试集结果（90 任务/臂）

**表 5-2 测试集结果**

| arm | 完成率 | 接受率 | 接受但违规 | 违规实例/任务 | 迭代均值 | calls/任务 | tokens | 时延 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| quant_only | 0.8889 | 0.8889 | 0.0000 | 0.1111 | 1.00 | 0.00 | 0 | 0 |
| multi_agent | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 1.02 | 2.00 | 75921 | 4035 |
| single_agent | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 1.00 | 1.00 | 52790 | 2839 |
| unconstrained | 0.9889 | 1.0000 | 0.0111 | 0.0111 | 1.00 | 1.00 | 41950 | 1996 |
| no_constraint | 0.9444 | 1.0000 | 0.0556 | 0.0556 | 1.00 | 2.00 | 76357 | 3591 |
| no_feedback | 0.9556 | 0.9556 | 0.0000 | 0.0444 | 1.00 | 2.00 | 79879 | 3533 |
| flat | 0.9111 | 0.9111 | 0.0000 | 0.0889 | 1.00 | 1.00 | 61313 | 3104 |

测试集共 90 个任务/臂。完整闭环 multi_agent 的完成率为 1.0000、接受率 1.0000、平均迭代 1.02；单 Agent 为 1.0000，去反馈为 0.9556，去约束为 0.9444（接受率 1.0000），平铺为 0.9111，无约束为 0.9889（接受率 1.0000）。无约束/去约束臂的接受率高于完成率，说明“系统不拦”不等于“订单合法”；差值即被闸门挡下的候选比例。本 split 上 single_agent 与 multi_agent 同为 1.000，说明两段 LLM 本身没有带来可测增益；可识别的差异来自是否执行反馈修复，而不是“多 Agent”这一标签。multi_agent 的增量主要来自确定性反馈修复：本 split 有 2 个任务进入第二轮、2 个任务被修复；未修复的 violation 类型（如无具体 gate 的 legacy_validate）直接计入失败。该结论只覆盖本样本出现的违规类（整手、tick、涨跌停），不外推到 T+1/停牌等未触发类。

### 5.5 Holdout 结果（40 任务/臂）

**表 5-3 Holdout结果**

| arm | 完成率 | 接受率 | 接受但违规 | 违规实例/任务 | 迭代均值 | calls/任务 | tokens | 时延 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| quant_only | 0.7750 | 0.7750 | 0.0000 | 0.2250 | 1.00 | 0.00 | 0 | 0 |
| multi_agent | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 1.02 | 2.00 | 31795 | 4561 |
| single_agent | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 1.00 | 1.00 | 20753 | 3249 |
| unconstrained | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 1.00 | 1.00 | 17454 | 2544 |
| no_constraint | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 1.00 | 2.00 | 34887 | 3537 |
| no_feedback | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 1.00 | 2.00 | 32342 | 3164 |
| flat | 0.9500 | 0.9500 | 0.0000 | 0.0500 | 1.00 | 1.00 | 23595 | 2540 |

Holdout 共 40 个任务/臂。完整闭环 multi_agent 的完成率为 1.0000、接受率 1.0000、平均迭代 1.02；单 Agent 为 1.0000，去反馈为 1.0000，去约束为 1.0000（接受率 1.0000），平铺为 0.9500，无约束为 1.0000（接受率 1.0000）。本 split 上 single_agent 与 multi_agent 同为 1.000，说明两段 LLM 本身没有带来可测增益；可识别的差异来自是否执行反馈修复，而不是“多 Agent”这一标签。multi_agent 的增量主要来自确定性反馈修复：本 split 有 1 个任务进入第二轮、1 个任务被修复；未修复的 violation 类型（如无具体 gate 的 legacy_validate）直接计入失败。该结论只覆盖本样本出现的违规类（整手、tick、涨跌停），不外推到 T+1/停牌等未触发类。

### 5.6 统计验证（配对 bootstrap）

按 `task_id` 配对，对 `multi_agent − baseline` 的完成率差与违反数差做 2000 次 bootstrap，95% 百分位区间；报告区间，不把“不跨 0”直接写成因果。

**表 5-4 开发集配对 bootstrap**

| baseline | 完成率差 [95% CI] | 违反数差 [95% CI] |
|---|---|---|
| single_agent | +0.0083 [+0.0000, +0.0250] | -0.0083 [-0.0250, +0.0000] |
| no_feedback | +0.0333 [+0.0083, +0.0667] | -0.0333 [-0.0667, -0.0083] |
| flat | +0.0167 [+0.0000, +0.0417] | -0.0167 [-0.0417, +0.0000] |
| unconstrained | +0.0167 [+0.0000, +0.0417] | -0.0167 [-0.0417, +0.0000] |
| no_constraint | +0.0667 [+0.0250, +0.1167] | -0.0667 [-0.1167, -0.0250] |

**表 5-5 测试集配对 bootstrap**

| baseline | 完成率差 [95% CI] | 违反数差 [95% CI] |
|---|---|---|
| single_agent | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] |
| no_feedback | +0.0444 [+0.0111, +0.0889] | -0.0444 [-0.0889, -0.0111] |
| flat | +0.0889 [+0.0333, +0.1556] | -0.0889 [-0.1556, -0.0333] |
| unconstrained | +0.0111 [+0.0000, +0.0333] | -0.0111 [-0.0333, +0.0000] |
| no_constraint | +0.0556 [+0.0111, +0.1111] | -0.0556 [-0.1111, -0.0111] |

**表 5-6 Holdout 配对 bootstrap**

| baseline | 完成率差 [95% CI] | 违反数差 [95% CI] |
|---|---|---|
| single_agent | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] |
| no_feedback | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] |
| flat | +0.0500 [+0.0000, +0.1250] | -0.0500 [-0.1250, +0.0000] |
| unconstrained | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] |
| no_constraint | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] |

v3 是稀疏 pilot（每 30 个交易日 1 天），区间只描述该样本；不据此宣称普遍优越。

### 5.7 消融分析

v3 的消融按**调用图**分开，而不是只换提示词：

- **去约束**（`no_constraint` vs `multi_agent`）：两者都是“提取 + 生成”两次调用，
  只差校验闸；差值直接量化“闸门价值”，用 `completion_rate` 与
  `accepted_invalid_rate` 一起读。
- **去反馈**（`no_feedback` vs `multi_agent`）：两者都有闸门，只差重试；
  差值量化“报错后修不修”的价值。
- **平铺**（`flat` vs `multi_agent`）：`flat` 把四角色压成一次调用、无层次、
  无重试；差值同时包含“少一次提取调用”和“无层次/无反馈”，不能单独归因。
- **单 Agent**（`single_agent` vs `multi_agent`）：`single_agent` 一次调用、
  有闸门、无重试；与 `no_feedback`（两次调用、有闸门、无重试）比较，
  可把“少一次提取调用”与“无反馈”分开。
- **角色框架**（`single_agent` vs `flat`）：两者都是一次调用、有闸门、无重试，
  只差“单 Agent 自检”与“四角色平铺”的提示框架；这一对只隔离角色分解，
  不隔离调用图，不能当作层次结构的证据。
- **无约束下的提取**（`unconstrained` vs `no_constraint`）：两者都无闸门，
  只差一次提取调用，用于检查提取阶段本身是否改变候选质量。

所有区间来自按 `task_id` 配对的 bootstrap；区间不跨 0 只说明在该样本上
差异稳定，不写成因果。

v3 实测（稀疏 pilot）：dev 中 multi 1.000，去反馈 0.967、去约束 0.933、
平铺 0.983、单 Agent 0.992；test 中 multi 与单 Agent 同为 1.000，去反馈
0.956、去约束 0.944、平铺 0.911；holdout 中除平铺 0.950 外，其余 LLM 臂
均为 1.000。由此可得：**反馈修复是可识别的增益来源，但“多 Agent/两段
调用”本身在 test/holdout 上没有超过单 Agent**；平铺臂最弱，说明把四角色
压成一次调用会丢失校验/修复机会。该结论不外推到未触发的 T+1/停牌/ST。

### 5.8 成本与风险

完整闭环单任务约 0.86k tokens（v3 dev：103,459 tokens / 120 任务，两次调用）；按 DeepSeek 价格远低于 0.1 元/任务。风险是 LLM 非确定性、样本期有限、ST 没有 PIT 历史（实验记 `st_source="unknown"`，ST 规则只由单测覆盖）、主实验全为 BUY 因而 T+1 卖出未触发（由单测与纸面仿真覆盖）。论文在局限中披露，并用 holdout 控制。

## 第 6 章 系统实现与测试

### 6.1 模块实现

**表 6-1 模块与职责**

| 模块 | 文件 | 职责 |
|---|---|---|
| 任务/数据视图 | `src/thesis/data_view.py` | PIT 按日切片、前一日池与 volume、当日 open |
| 约束适配 | `src/thesis/constraints_adapter.py`、`hard_gates.py` | T+1/整手/涨跌停/ST/时段/tick/停牌/参与率，按 gate_id 去重 |
| 四角色编排 | `src/thesis/orchestrator.py`、`feedback.py`、`fsm.py` | 生成—校验—反馈—修正；有界迭代；FSM 安全不变量 |
| 实验与复核 | `scripts/run_thesis_experiments.py`、`scripts/thesis/analyze.py` | 7 臂、指标、重算 summary、预注册/代码/config 哈希校验、跨臂 task_id 集一致性、结果 JSON/CSV |
| 公测展示 | `scripts/beta_gateway.py`、`src/research/ui_kit.py` | `/workflow`、`/agents`、`/status`、`/builder` |

### 6.2 异常处理与审计

**表 6-2 异常处理与证据**

| 异常 | 处理 | 证据 |
|---|---|---|
| 数据缺失/前一交易日无数据 | 不生成任务，记录失败 | `data_view` |
| 校验器异常/约束不可判定 | fail closed：REJECT/HALT | `constraints_adapter` |
| 迭代超过 K=3 | 记失败，不静默接受 | `orchestrator` |
| LLM 超时/格式错误 | 计入 calls/tokens，候选回退但仍校验 | `llm.py`/`orchestrator` |
| 规则重复报告 | 按 `gate_id` 合并 source | `constraints_adapter` |

每步记录 `iterations/calls/tokens/latency_ms/violations`；结果目录不可变，
预注册哈希不一致时 `analyze.py` 拒绝出表。

### 6.3 测试矩阵

- `tests/thesis/test_constraints_adapter.py`：T+1、整手、涨跌停、ST、时段、
  tick、停牌、参与率；
- `tests/thesis/test_orchestrator.py`：闭环收敛、去反馈失败、无约束测量、
  分阶段臂的提取调用与单次调用臂的调用图差异；
- `tests/thesis/test_data_view.py`：候选价=open、池=前一日 amount、
  volume=前一日、ETF 排除、停牌（open=0 且当日 volume=0）标记，防前视回归；
- `tests/thesis/test_llm_parse.py`：结构化结果从 `parsed` 读取、`side` 兼容，
  防止回退候选冒充模型输出；
- `tests/thesis/test_fsm.py`：无校验不得 ACCEPT、非法迁移报错；
- `tests/test_beta_gateway.py`：`/workflow` 只读、POST 405、21 路由。

### 6.4 复现

```bash
py -3.11 -m scripts.run_thesis_experiments --arm multi_agent --date 2026-12-09 --limit 5
py -3.11 -m scripts.thesis.analyze --prefix dev50v3 --out-dir docs/thesis/devv3
py -3.11 -m scripts.build_thesis_docx
py -3.11 -m pytest tests/thesis tests/test_beta_gateway.py -q
```

公测页面：`/workflow` 只读工作流与约束审计、`/agents` 泳道、
`/status` 调度表、`/builder` spec 图；产品代码与论文包隔离，
论文实验不写 `sim_*`/`agent_events`。

### 6.5 影子与纸面仿真验证

**影子审计**（只读 `agent_events.db`，2026-12-10）：

**表 6-3 影子审计结果**

| 检查 | 结果 |
|---|---|
| `agent_paper` 是否有 `FILLED` | 否 |
| 是否存在 `real` 账户 | 否 |
| `agent_order_projection.fill_json` 是否有值 | 否 |
| `agent_paper` 订单状态 | `REJECTED=20` |

影子路径走 `OrderGateway → ShadowBroker`，返回
`shadow_no_execution`；projection 表证明账户、决策、快照、幂等等检查
执行了，且 `agent_paper` 无成交/无 `fill_json`。⚠ 事件表仍可能含其他
账户的 `OrderFilled`，本审计只对 projection/agent_paper 作结论。
`scripts/run_thesis_shadow_audit.py` 可复跑。

**纸面仿真**（`holdoutv3-multi_agent.json` 中全部 40 个 accepted candidate；
次日 open 买入、再下一交易日 close 卖出，含佣金/印花税/过户费；
⚠ 未加停牌/涨跌停/参与率执行 gate，成交率 1.00 是构造性的）：

**表 6-4 纸面仿真结果**

| 指标 | 结果 |
|---|---:|
| 任务数 | 40 |
| 成交/拒单 | 40 / 0 |
| 成交率 | 1.00 |
| T+1 违规 | 0 |
| 费用合计（元） | 1,911.52 |
| 净 PnL 合计（元，40×100 股） | -129,029.26 |

该仿真只验证“约束可执行/账务可结算”，不是策略收益结论；负 PnL 如实报告。
`scripts/run_thesis_paper_sim.py` 可复跑。

## 第 7 章 总结与展望

本文把“LLM 会生成”推进到“系统能执行”：用四角色分工、A 股硬约束与有界反馈闭环，把不可执行候选挡在订单之前，并把违规变成可修正的信号。v3 稀疏 pilot（120/90/40 任务）显示：完整闭环三套均为 1.000/0.000；单 Agent 在 test/holdout 也为 1.000，说明两段 LLM 本身没有可测增益；可识别的差异来自是否执行确定性反馈修复（去反馈 0.956–0.967、去约束 0.933–0.944、平铺 0.911–0.950）。因此本文的结论是“闸门与反馈修复有效”，而不是“多 Agent 一定更强”。该结论只覆盖样本中出现的整手/tick/涨跌停违规，T+1、停牌、ST 未在主实验中触发，只由单测与纸面仿真覆盖。

后续工作：扩大确认性样本与 holdout；接入真实 PIT 公告/新闻；把 hard gates 以默认关闭的 flag 接入生产 `paper_broker`/订单风险闸；研究多 Agent 成本与延迟的自适应降级；将框架迁移到其他“LLM 参与、规则硬约束”的自动化任务。

## 参考文献

1. PandaAI. Qube / EVO / A2A 产品资料与公开报道, 2026. https://www.pandaaiquant.com/qube/
2. 36Kr. PandaAI 连续完成三轮融资, 2026-08.
3. MAST: Why Do Multi-Agent LLM Systems Fail? NeurIPS 2025. arXiv:2503.13657.
4. TradingAgents. arXiv:2412.20138.
5. LangGraph / AutoGen / CrewAI 官方文档, 2026.
6. 上交所/深交所/北交所交易规则（T+1、涨跌幅、整手、ST、停牌），2026.
7. FinAgent 仓库设计文档：`docs/superpowers/specs/2026-11-29-finagent-complete-agent-design.md`、`2026-11-30-finagent-agent-org-design.md`.
8. 同花顺问财、东方财富妙想公开资料, 2026.
9. JoinQuant、RiceQuant、BigQuant、掘金量化公开文档, 2026.
10. QuantSkill / 松鼠Quant / QuantSight 公开资料, 2026.
11. MASEV: Beyond Task Completion: A Unified Metrics Framework for Evaluating Coordination Dynamics in LLM-Based Multi-Agent Systems. 2026.
12. From Tasks to Teams: A Risk-First Evaluation Framework for Multi-Agent LLM Systems in Finance. ACL Findings 2026.
13. Capable language models can outgrow the benefits of collaboration. Nature Machine Intelligence, 2026.
14. Yao et al. ReAct: Synergizing Reasoning and Acting in Language Models. ICLR 2023.
15. Schick et al. Toolformer: Language Models Can Teach Themselves to Use Tools. NeurIPS 2023.
16. Wu et al. AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation. 2023.
17. Hong et al. MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework. ICLR 2024.
18. 中国证监会. 证券交易规则与异常交易监控相关规定, 2026.
19. 上海证券交易所. 科创板股票交易特别规定, 2026.
20. 深圳证券交易所. 创业板交易特别规定, 2026.
21. 北京证券交易所. 交易规则, 2026.
22. 中国证券登记结算有限责任公司. 证券登记结算业务收费及代收税费规定, 2026.
23. FinAgent 仓库. 盘中分钟累计量额修正、收盘/盘中产物分离、任务预算与审计记录, 2026-12.

## 附录 A 期货 → A 股约束对照

**表 A-1 期货与 A 股约束对照**

| 期货原场景 | A 股改造 | 实现 |
|---|---|---|
| 保证金/杠杆 | 全额现金纸面账户 | paper broker / cash |
| T+0 | T+1 可卖数量 | `check_t1_constraint` |
| 合约乘数 | 100 股整手（688 最小 200） | `check_board_lot` |
| 涨跌停按合约 | 主板 10%/双创 20%/北交所 30%/ST 5% | `check_price_limit` |
| 日盘/夜盘 | 09:30–11:30 / 13:00–15:00 + 集合竞价 | `hard_gates.check_session` |
| 交割/换月 | 退市/停牌/ST/新股无涨跌幅 | `constraints.py`、`hard_gates.py` |
| 期货手续费 | 佣金/印花税/过户费 | `fee_calculator.py` |
| 持仓限额 | 单笔上限/参与率 | `hard_gates` |

## 附录 B 复现命令

```bash
py -3.11 -m scripts.run_thesis_experiments --arm multi_agent --date 2026-12-09 --limit 5
py -3.11 -m pytest tests/thesis -q
```
