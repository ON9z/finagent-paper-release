# 分片报告：llm-design

> 队：session-bdd4595b
> 描述：Locate and audit the LLM design
> 分身文件：`agent-allm-design-776d3cebc784aef1.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

已补发尾部，并更正了一处判词矛盾。

**补发内容**（已发 team-lead）：§4 的 f/g/h/i 四项过期项、§5「最可能出事的一处」完整证据链与理由、以及判据行。

**一项自我更正**：我第一段结尾判「设计已过时需重写」，尾部改判「**需先补 4 处**」。以尾部为准，理由是被推翻的是文档的**事实前提**（`deepseek-v4-pro` 全仓零调用方、语料数字、「无证据表明模型不够聪明」被三条更早的负面证据反驳、L2 已被 `src/agent/llm_router.py:37-66` 抢先落地且因 `DASHSCOPE_API_KEY` 未配而为 no-op），而其**方法论骨架**（先评估集、不先蒸馏）恰恰被 `finagent-kronos-poc` 与 `finagent-research-m3-repos-20260901` 支持。按「重写 = 骨架不成立」的定义不达阈值；若用户坚持绕过 §1/§2 直进 L3，则改判重写。

**§5 的核心发现**：`src/agent/orchestrator.py:1246-1248` 把 LLM 工具循环产出的 `ai_select` 候选直接并入策略师投票，即 LLM **已在决策路径上**；当前无害仅因 `.env` 缺 `IWENCAI_API_KEY` 使 `query_iwencai_stocks` 返回空 —— 这是「缺 key」当闸门而非设计闸门，且与文档 `:85` 的 L4「排除在决策路径之外」直接冲突。叠加猎豹账户不落 `llm_call_log`（`orchestrator.py:481` 硬编码 `portfolio_2`），部署时补一个 key 就会引入一个不可审计的交易信号源。

关键文件：`C:/Users/<USER>\finagent\docs\decision-llm-distillation-20260919.md`、`C:/Users/<USER>\finagent\src\agent\orchestrator.py`、`C:/Users/<USER>\finagent\src\agent\llm_router.py`、`C:/Users/<USER>\finagent\src\agent\llm_client.py`、`C:/Users/<USER>\finagent\src\agent\factor_backtester.py`、`C:/Users/<USER>\finagent\config\default.yaml`。
