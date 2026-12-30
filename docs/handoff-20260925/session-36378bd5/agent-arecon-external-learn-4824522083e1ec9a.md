# 分片报告：recon-external-learn

> 队：session-36378bd5
> 描述：外部学习素材收集
> 分身文件：`agent-arecon-external-learn-4824522083e1ec9a.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

外部侦察完成。报告已写入 `C:/Users/<USER>/finagent/docs/_recon/recon-external-20260924.md`（31KB / 202 行，10 个 arXiv ID 全部现拉现核，已扫过无凭据泄漏；这是本次唯一的写操作）。摘要已同时发给 team-lead。

## 四个源类别覆盖情况

| 类别 | 状态 |
|---|---|
| 1. DeepSeek 新论文 | ✅ 拿到 latest: **DeepSeek-V4.1-Flash**（arXiv 2609.19969，2026-09-17；官方 API 发布 2026-09-10）+ **DSec**（2609.22978）+ 官方定价/模型现状 |
| 2. 中文卖方金工 | ⛔ **只拿到标题，一条正文都没读到**（六条通路全封死，详见下） |
| 3. MiMo 开源 | ✅ **找到了**（`mimo.xiaomi.com` / GitHub `XiaomiMiMo`），13.4k stars 的 `MiMo-Code` + `awesome-mimo-agent` |
| 4. arXiv LLM/agent | ✅ 含 2026-08 的 agentic quant 综述 + 4 篇 2026 年 LLM+因子论文 |

## 最值得做的（按价值排序）

1. **MiMo Code 长程 agent 架构**（`mimo.xiaomi.com/blog/mimo-code-long-horizon`，MIT，100% 可移植）—— Max Mode / Goal / Cycle checkpoint / Dynamic Workflow 四机制。**三条直接命中本项目已核实的病**：记忆"被压缩掉"（376 个文件只有约 166 在索引）、主 agent 自己写记忆（没有独立 writer）、以及 `defect_claim_gate MAX_FIRES_PER_SESSION=3` 满 3 次全程静默 = **误放**，方向与 MiMo 的"误封比误放常见"恰好相反。
2. **CLQT v3 的"说一套做一套"缺口指标**（2606.29771v3）—— 三条判据现拉复核**仍成立、原话一致**；与本项目 `finagent-signal-holdings-disjoint` 是同一现象。
3. **QuantaAlpha**（2602.07085v3）—— 唯一在 **CSI300/500** 上做的 LLM 因子挖掘，所以不是"国外结论"；但 ARR 4.68% / MDD 11.8% 对本项目没吸引力。
4. **FactorMiner 的失败约束回灌**（2602.14670v2）—— 一步可查：本项目 generate 之前读不读 `rejected@{stage}`？
5. **Agentic Quant 综述**（2608.31041）—— 第三方独立确认"强预测能力 ≠ 实盘表现"。
6. **Look-Ahead-Bench 的跨 regime 衰减判据**（2601.13770）—— 补上本项目缺的**模型面** PIT。

## 三条要上报的判断（可能与团队前提冲突）

- **「学完就丢」的修法可能无效**：写到 `docs/` 属产出落盘，**不属自动召回层**（本项目已核实 `work-style-lesson-must-be-global` + 总账大结论在记忆库零命中）。不同时落 `memory/` + MEMORY.md 一行，30 天后仍然是"丢了"。⚠ 我是只读 agent，写不了 memory。
- **「国外不适合中国市场」被部分反驳**：本清单最有价值的三条**与市场结构无关**。更准的判据是「这条结论依赖市场结构吗」。反例（判低用，都因依赖市场结构）：AgonAlpha 的 Sharpe 3.48 是 BRAIN **平台内打分，我不信**；DSec 规模不对；FinLake-Bench 数据是美股。
- **中文卖方金工的可获得性被高估**：东财 `reportapi` 只覆盖个股/行业（qType 3–13 全 `hits:0`）；慧博金工频道是 JS 渲染（静态 HTML 仅 8.7KB）；Sogou 前 6 次成功后被限频；`msedge --dump-dom` 对 hibor 返回 0 字节。**建议改口径或走付费源，别重复撞墙。**

**未核（务必不要当已核实结论下传）**：所有 arXiv 结论**均来自摘要，我没读任何一篇全文**；DSec 官方性未核；DeepSeek Harness 实质未核（文档站是 SPA，三个路径全回落同一壳）。
