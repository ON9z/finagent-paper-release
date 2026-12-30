# 分片报告：llm-audit-2

> 队：session-36378bd5
> 描述：Audit LLM domain status
> 分身文件：`agent-allm-audit-2-4f45b85046f8f448.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Report delivered to team-lead. Final answer below (same content, so it's in the transcript either way).

## LLM 域审计（只读；未改任何文件/库/git；DB 一律 `mode=ro`）

测量时刻 **2026-09-24 15:2x–15:5x**；HEAD = `848d92f`（`git log --oneline -1`）。

### 一、五个必测 live 状态

**1. `llm_calls` 存在且在写** — 267 行，首 `2026-09-22 22:53:33`，末 `2026-09-24 11:35:12`（task=`briefing`）；`finish_reason` stop 263 / **length 4**（其中 `empty_content=1` 3 条）；provider **deepseek 75 / ollama 192**；`task` 非空 63/267；**`account` 非空 0/267**。
⚠ `account` 结构性恒 NULL：`llm_client.py:278` 取 `getattr(client,"account",None)`，全仓 `LLMClient(...)` **传 `account=` 的调用点 = 0**。它 docstring 自称「NULL 是诚实」所以我按它自己的规矩判合规 —— **但后果成立**：`orchestrator.py:56` 的 `AI_SELECT_ENABLED` 注释要求「改代码前先补 L0 评估集与**双账户审计**」，**这个仪表并没有提供该维度**。

**2. 「15+ 处 max_tokens 在 200~600」→ 实为 11~13 处**（数值已漂移，要点成立）
src/ 内 200–600：`attribution.py:820`(600) · `briefing.py:277`(500) · `memory.py:872`(512) · `memory.py:1399`(200) · `orchestrator.py:995`(300) · `orchestrator.py:2852`(400) · `reflector.py:276`(500) · `review_system.py:397`(200) · `strategist.py:243`(300) · `sentiment.py:199`(200)，另 `deep_thinker.py:235`=100。仓根两个探针脚本各 200。**`briefing.py:470/508`(原 400/300) 已改成 2000** —— 这就是 15→11 的来源。

**3. 月成本：没有可读的成本账**
`llm_client.py:668` 的 `estimate_cost()` **零调用者**；`agent_decisions.llm_cost` 列存在（`models.py:780`）但 **`agent_decisions` 表 0 行**。唯一通路 = 我从 `usage_json` 自算：**近 3 天 ≈ 0.164 CNY**（deepseek 75 次：124,517 prompt / 19,705 completion tok）。⚠ 192/267 行是 **eval 跑出的 ollama 调用**（`task` 全 NULL），任何「生产成本」读数都会被它抬高。

**4. `AI_SELECT_ENABLED = False`** — 读赋值处 `src/agent/orchestrator.py:64`（模块级常量，故意不入 config），消费处 `:1299`。
⚠ A52 的 0.5 常量**已具名化**（`:81-82` `AI_SELECT_FALLBACK_SCORE`/`_TAG`，`:1163` 落 `score_source`）**但值仍是常量** ⇒ A52 **Step 2 判据「不同 prompt 必须产出不同分数向量」仍未满足**，「共同选股」目前仍是空的。

**5. 蒸馏重启条件从未触发；L2 本地路由没写**
`data/models/` 只有 `ml_model_v4.pt`（2026-08-10，与 LLM 无关），**无任何 LoRA/SFT 产物**。我通读 `src/agent/llm_router.py` 全 113 行：**12 个键全部映射 `deepseek` 或 `rule`，无 ollama/本地档**。且 **`DASHSCOPE_API_KEY` 不在 `.env`**（只列 key 名、未 dump 值）⇒ 实跑 resolved 表：10 个 deepseek + 2 个 rule ⇒ **T1/T2 分层目前是空的**。

### 二、四类分桶（小计：已收口 5+3 / 可立即做 9 / 待裁 5 / 状态失效 6）

**已收口**：B3/U12（`evals/run.py:233-246` 已改按题声明，commit `821329a`；我实跑 **known_good 32/32 退出码 0**、**known_bad 22过/8未过/2未评测 退出码 1**，双向皆对）· L0（32题/4类）· L1/L2（文档，我未复跑；192 条 ollama 行为 L2 跑过的佐证）· L3=不做 · §C-P2（我实测 reasoning 占 completion **65.2%**）· §B-P2（DASHSCOPE 未配 ⇒ T1 恒 deepseek，实测成立）· 记忆 `llm-event-reader-dead`。

**可立即做（9）**：B5 守卫（`factor_generator` 未登记 ⇒ 今天就会红，天然自证）· B6（接消费者或删 `estimate_cost` 死码）· B2 few-shot · B1 约束解码（⚠ 须同时加长度/重复率判据，§C-C3 明文）· B4 查表 · B0 失败→题（无脚本）· L2 本地路由 · A37（`sim_orders` 有 `signal_id`/`strategy_id` **无 `decision_id`**）· max_tokens 残留（不一律抬高）。

**待裁（5）**：Step 4 开开关（交易路径）· Step 3.5 合并口径 · A21 governance · A40 加注 vs 重开 · A38 本体。

**状态失效（6）**：
1. ★★ `finagent-llm-maxtokens-empty-response` 的 ✅ **过强** —— 它写「announcement_parser 500→2000，2/2 成功」。实测 `announcement_parser` 09-23 共 **58 次：57 次 stop(70–97 字符) + 1 次 `length`+`empty_content=1`+`response_chars=0`**，那条 **completion_tokens=2000 全是 reasoning**。失败率 8.7%→**1.7%**，**降低但未消除** ⇒ 「2000 够用」被生产数据证伪。
2. 同记忆「15+ 处」实为 11~13。
3. §B 正文 `:758` 仍写「B3 最该先做」，而 `:1527` U12 + commit 已修完 ⇒ 段与行不同步。
4. A26/A38 状态列仍「待裁」，而 `:235` A52 行已记 09-23 21:0x 用户裁决 ⇒ 状态列代时长。
5. **A26 正文「三表各 0 行」口径错** —— 三表实为 **4355/35/3578 行**；真正为 0 的是 `strategy_name LIKE '%ai_select%'` = 0/0/0。
6. **§C-P1 现为「空满足」** —— `sim_trades` 最大 `executed_at` = **2026-09-14**，09-23 后**一笔成交都没有** ⇒ 「0 笔 BUY」不是通路被断，是根本没成交 ⇒ 其证伪条件现在**测不出来**。

### 三、A21 六条条件（初判，多为通路级、**未核**）
1 PIT data+models：`scripts/pit_lint.py` **实跑 ERROR=0 WARN=0**（退出码 0），数据侧部分满足，「and models」侧未核 · 2 decision-aligned objectives：**不满足**（`trading_daemon.py` 里 `llm` 出现 0 次 ⇒ LLM 无决策角色）· 3 joint portfolio–execution：件在（`execution_rule_backtester` 自述「反事实≠重模拟」；`d5_execution_gate` 自述「不接任何生产路径」）但未成联合评估 · 4 controlled adaptation：`param_tuner`/`preregistry` 存在，受控性未核 · 5 prospective tests：6 个预注册脚本 + 1.9 年前向影子，部分 · 6 authority-matched governance：`AI_SELECT_ENABLED=False` 是最小实现，但双账户审计未达成。
⇒ **净判不足以写成「本项目不满足六条」**，与你 `:204` 的自我约束一致。

### 四、未核（不当作结论）
A21 实现级 · L1 原始输出（需 `--live`，花钱且算「跑 LLM」，我判超出只读审计）· 蒸馏四条腿原始实测 · `loop-hardening` A1–A5 测试 · `2609.04917` 论文**原文**（我读的是我们自己的二次文献）· known_bad 那 2 条「未评测」是哪两条。

### 五、判错的地方
1. A26「三表各 0 行」→ 应为「ai_select 行各 0」。2. 记忆的 ✅ 过强（2000 仍被推理吃光）。3. §B 的 B3 状态未同步。4. 你没记的一条：`llm_calls.account` 0/267 全 NULL，因为**无调用点传参** ⇒ AI_SELECT 注释要求的双账户审计前置**新仪表并未提供**。5. `estimate_cost()` 是零调用死码，而 `agent_decisions.llm_cost` 0 行 ⇒ 成本记账在两个地方都只到一半。
