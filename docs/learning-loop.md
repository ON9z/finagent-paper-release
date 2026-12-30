# FinAgent 学习闭环（Learning Loop）架构

> 2026-08-26 定稿。目的：把 FinAgent 从"死规则引擎"升级成"会学习、会反思、会升级的交易学徒"。
> 综合来源：用户 826.doc（对照吴恩达 Agentic AI 四大模式）+ 三路代码勘察 + GitHub/科研论文。

## 1. 现状诊断：反射弧 vs 思考环

FinAgent 目前是**反射弧**，不是**思考环**：

- ✅ **会记录（①）**：`reflector.py` 写 `trade_decision`/`lesson_learned`/`market_observation` 到 `agent_memory.db`。
- ✅ **会对账（②）**：`backfill_tn_outcomes` 盘后回填 T+N 真实盈亏（`outcome=profitable/loss`）。
- ❌ **记完就断**：反思结果没有任何路能变成"新规则"回到交易里。
  - 规则（#23~#28 追涨、熔断、行业集中度）**全部代码硬编码**，改规则 = 改代码。
  - **无动态规则库**（grep 无 rules 表/rules.yaml）。
  - **LLM 不生成信号**：信号全是规则化代码生成，LLM 只产出叙事 `reasoning`，从未解析成 BUY/SELL。
  - 唯一"学习" = `strategy_weights`（数字权重微调），很弱，且不是规则。

一句话：**它会记、会对账，但反思结果无法"长成新规则"回到交易。** 学习闭环要补的，就是这条断掉的路。

## 2. 六层架构

```
L6  数据合成 → post-training（远期：反思 CoT 轨迹拿去微调 LLM）
─────────────────────────────────────────────────────────────────
L5  多智能体·轻量角色化（远期）：交易员/风控/审计/基金经理，同一 LLM 多角色，牛熊辩论
─────────────────────────────────────────────────────────────────
L4  【规则库·新增】learned_rules 表 + RuleEngine 接线
       └ 软降权 / 硬闸门 两级 + 状态机 + 证据链(可审计可撤销)
─────────────────────────────────────────────────────────────────
L3  【③推导·最难】错误分类器 → 假设生成器 → 有界回测工具 → 三道门槛+置信度分级 → 固化
─────────────────────────────────────────────────────────────────
L2  【④反思·补强】盘后"学习官"：双级反思 + 自我审查前置 + 问AI师傅 + 量化评分
─────────────────────────────────────────────────────────────────
L1  记录层（已有）：trade_decision → T+N 回填 → lesson_learned/reflection/market_observation
─────────────────────────────────────────────────────────────────
L0  执行层（不变·盘中）：信号生成 → 硬闸门(静态铁律+学到的规则) → 下单
       └ 代码风控否决权，盘中零 LLM
```

**核心红线：L2–L6 全部盘后低频，L0 盘中零 LLM。** 学习系统"包裹"在交易系统外面，永远不碰盘中执行速度。

## 3. 三个补丁

| 补丁 | 内容 | "有界"约束 |
|---|---|---|
| 1 自我审查前置 | 盘后反思 = 同一 LLM 两次角色（先自我批判 → 再问师傅） | 零额外 API 调用 |
| 2 工具自动化 | 回测变 LLM 可调用工具 | 只能"点菜"（预定义防过拟合查询），不能"进厨房"（自由写回测代码 = data snooping） |
| 3 错误分类器 | 选股/择时/风控/执行/市场噪音五类 | 归因 = 规则算 beta（板块映射+指数基准）+ LLM 定性，噪音类忽略 |

## 4. 置信度分级固化

回测通过 ≠ 直接硬拦：

| 置信度 | 动作 |
|---|---|
| ≥ 0.7 | 固化成**硬闸门**（veto） |
| 0.5 ~ 0.7 | 只做**软降权**（调 confidence，不删信号） |
| < 0.5 | **丢弃** |

## 5. 证据链红线（过拟合防护）

每条 `learned_rule` 必须自带验证过程证据：样本 N、每笔 symbol + T+N 结果、归因结论、置信度分。可审计、可追溯、可撤销（误杀→一键 `retired` 并回看固化原因）。这是从 [AQuA](https://hub-assets-cache.baai.ac.cn/paper/ed03715a-8b14-49d4-b66e-6578c503b591) 学来的"有界、可审计自改进"。

## 6. 分阶段落地

| 阶段 | 内容 | 验收 | 风险 |
|---|---|---|---|
| **A · ④反思补强** | 盘后"学习官"：自我审查前置 → 问师傅 → 量化评分 → 存 memory | 看到 FinAgent 盘后自己"批判+提问+评分" | 低 |
| **B · 规则库骨架** | `learned_rules` 表 + `RuleEngine` 接线（软/硬两级 + 状态机 + 证据链） | 手动加一条软规则次日生效；能一键 retired | 中 |
| **C · ③自动推导** | 错误分类器 → 假设生成 → 有界回测 → 三道门槛 → 固化 | 某类交易被自动识别为负期望并降权/拦截 | **高** |
| **D · 远期** | 多智能体牛熊辩论 + 数据合成 → post-training 微调 | — | 视 C 稳定后再议 |

## 7. 引用来源

- [吴恩达 Agentic AI 课程（DeepLearning.AI）](https://www.deeplearning.ai/courses/agentic-ai) — 四大模式：Reflection / Tool Use / Planning / Multi-Agent
- [TradingAgents: Multi-Agents LLM Financial Trading Framework (arXiv 2412.20138)](https://arxiv.org/abs/2412.20138) — 多智能体牛熊辩论
- [FinAgent: A Multimodal Foundation Agent for Financial Trading (KDD 2024, arXiv 2402.18485)](https://arxiv.org/abs/2402.18485) — dual-level reflection + 记忆 + 工具增强决策
- [TradingGroup: Multi-Agent with Self-Reflection and Data-Synthesis (arXiv 2508.17565)](https://arxiv.org/abs/2508.17565) — 数据合成 → post-training
- [AQuA: Recursively Self-Improving Quantitative Trading Research Agents](https://hub-assets-cache.baai.ac.cn/paper/ed03715a-8b14-49d4-b66e-6578c503b591) — 有界、可审计自改进
- [Wyckoff Agent (GEPA reflective prompt evolution)](https://github.com/Arayasouren/wyckoff_agent) — 反思替代标量奖励
- [Reflective LLM Agent for Zero-shot Cryptocurrency Trading (arXiv 2407.09546)](https://arxiv.org/abs/2407.09546) — 反思分析师结构

## 关联记忆

`finagent-learning-loop-architecture`、`finagent-learning-architecture`、`finagent-goal-autonomy`、`finagent-chase-tail-filters`
