# 分片报告：verify-llm-factor

> 队：session-36378bd5
> 描述：Verify the user's LLM+factor sources
> 分身文件：`agent-averify-llm-factor-2e777402cba70ec8.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

核验完成，产出已落盘。

## 结果总览

**6 条实测对上**（其中 5 条逐字对上），**1 条只能转述**，**1 条部分对上**。

| # | 声称 | 判定 |
|---|---|---|
| 1 | AAAI 2026 Alpha Jungle | ✅ 实测 — AAAI vol 40(2) pp.997-1005，三声称逐条对上 |
| 2 | arXiv Hubble | ✅ 实测 — arXiv:2604.09601，AST sandbox/RAG/family-aware 全中 |
| 3 | arXiv FaVOR | ✅ 实测 — arXiv:2608.30192，"mathematical form ↔ economic rationale" 原文对上 |
| 4 | ACM FactorMAD | ✅ 实测 — ICAIF '25，摘要 "**two** agents… **structured debate**" 对上。⚠ arXiv 零命中 |
| 5 | SSRN ChatGPT Systematic Investing | ⚠ **转述** — SSRN 全域名超时，只核到中文二手源 |
| 6 | GitHub LLM_QUANT_FACTORY | ✅ 实测 — 中文自述逐字对上 |
| 7 | 中金《大模型系列(7)》 | ✅ 实测 — 标题逐字对上，2026-08-04 |
| 8 | 广发/华泰/中金 多智能体辩论 | ⚠ 部分 — 中金逐字对上，**广发未找到**、华泰是近邻 |

## 三条最有价值的产出

**1. 中金对 FactorMAD 的转述与原文不一致** — 中金说 FactorMAD 第二个 Agent "扮演风控角色…检查代码是否使用了未来数据"，但 FactorMAD 摘要只写 "two specialized LLM agents… diverse prior perspectives and critiques"，**没有风控这个分工**。若本项目要抄 FactorMAD，抄对称辩论那版。

**2. 二手源数字对不上** — 微信盘点写"2026 超额达 19.9%、出处=会议纪要"，研报原文是"2025/2026 分别 17.3%/13.9%"。19.9% 在任何一手文本里都没出现。

**3. #6 自带免责** — 验证面板是 **non-PIT 代理数据**（自己声明），license 是 **PolyForm Noncommercial（不可商用）**。

## 机械可验证性（判据 = LLM 输出是否落在确定性组件能消费的形式上）

- ✅✅ 最强：**#2 Hubble、#6 LLM_QUANT_FACTORY** — LLM 被硬限定为 operator tree，明写 DSR/PBO/FDR + AST
- ✅ #1、#7（符号表达式）、#5（LLM 只吐一个评分直接进权重公式）
- ❌ 只能人读：**#3 FaVOR 的"经济逻辑保真"、#8 的"辩论提质"** — 这两条的卖点恰在机械判不到的象限

## 诚实边界

- **#5 原文没拿到** — 机制细节全部是转述，我没读过原文一个字
- **#8 广发**记为"未找到"而非"没有" — 可能只是没猜对搜索词
- 中金研报用的是聚合转述，非 PDF 原件

通路事实：核"论文在哪个会议"**必须走 OpenAlex**（arXiv 摘要页没有 venue 字段，单看 arXiv 核不出 #1 的 AAAI）；ACM 绕 Cloudflare 用 Crossref。

产出：`C:/Users/<USER>\finagent\docs\_digest\verify-llm-factor.md`。未改仓库任何文件。
