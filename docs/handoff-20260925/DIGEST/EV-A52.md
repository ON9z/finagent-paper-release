# EV-A52 · 复算 `A52`/`A26`（LLM 选股开关）现状与 Step 4 含义

核验者：独立只读分片。时间 2026-09-25。
⛔ 全程只读：未改任何文件（除本文件）· 无 git 写操作 · 未改任何配置。
DB 一律以 `sqlite3.connect('file:...?mode=ro', uri=True)` 打开。

---

## 1. `AI_SELECT_ENABLED` 定义处 / 当前值 / 注释逐字

**符号**：`src/agent/orchestrator.py:64`（模块级常量，非类属性）

```
64: AI_SELECT_ENABLED = False
```

注释块在 `:47-63`（不是 `:60-62`，账本只引了尾三行）。逐字抄回关键行：

```
47: # ── AI 选股闸门（**默认拒绝**）────────────────────────────────────────────
48: # 从 `_stage_ai_select` 产出的 BUY 候选，经 `_tick` 会**直接并入策略师投票的信号列表**
49: # ⇒ 也就是 **LLM 的输出本来在交易决策路径上**。
51: # ⚠ 在这道常量之前，这条路径**唯一的保险丝是「`.env` 里恰好没有 IWENCAI_API_KEY`」** ——
52: #   即 `query_iwencai_stocks` 优雅返回空 ⇒ 没有信号。**那是巧合，不是设计**：
53: #   补一个 key 是部署时的常规动作，一补就得到一个**不可审计**的交易信号源。
54: #   （不可审计的理由：`llm_call_log` 的写者把账户**硬编码成 `portfolio_2`**（见本文件 :482），
55: #     猎豹账户的 LLM 调用根本不落库；且写失败只 `logger.debug` = 静默失败。）
57: # ⇒ `docs/decision-llm-distillation-20260919.md` 的 L4 明写：
58: #   「小模型只做**非决策**角色（抽取/分类/格式化）；一旦参与交易相关判断，需可解释/可审计」
59: #   ⇒ 现状与 L4 **方向相反**。本常量把那条路径**显式关掉**（而非依赖缺 key）。
61: # ⚠ 与 `paper_broker.FAST_TRACK_READ_ONLY` 同模式：**故意不放 config**。
62: #   要重新启用必须**改代码**，并在改之前先补上 L0 评估集与双账户审计
63: #   （见 `evals/` 与总账 C7.1）。
```

⇒ **账本转述的「有意 kill switch，故意不放 config」逐字成立** ✓。当前值 **`False`** ✓。

---

## 2. 读取点 + 置真后的行为变化

**读取点：全仓仅 1 处**（`grep -rn "AI_SELECT_ENABLED" src/ config/ scripts/ tests/ evals/`）：

| 位置 | 性质 |
|---|---|
| `src/agent/orchestrator.py:1299` | ✅ **唯一真读取**（`_stage_decide` 内） |
| `src/agent/orchestrator.py:48/73/80` | 注释 |
| `src/agent/llm_client.py:215` | docstring 散文引用（不是读取） |

调用点 `:1296-1307` 逐字：

```
1299:        if AI_SELECT_ENABLED and regime in ("STRONG_BULL", "STRONG_BEAR") and self._tools_enabled():
1301:                ai_sigs = self._stage_ai_select(context, regime)
1302:                if ai_sigs:
1303:                    signals = (signals or []) + ai_sigs
1304:                    result["ai_select_count"] = len(ai_sigs)
```

**置真后的链路（实测逐跳）**：

1. `:1299` 三分支同时成立（开关 · regime ∈ {STRONG_BULL, STRONG_BEAR} · `_tools_enabled()` 读 `agent.tools.enabled` 默认 True，`:1029-1034`）
2. `:1301` → `_stage_ai_select`（`:1116`）→ LLM 调 `query_iwencai_stocks` → 6 只上限的 BUY 信号（`:1154-1166`）
3. `:1303` **直接并入 `signals`** → `:1313 self.strategist.recommend(signals=signals)` → `:1318 result["recommendations"]`
4. 下游两个消费者：
   - **建议输出**：`:485-493` 取 `decide.recommendations`，`:528` 写 `llm_call_log.recommendations_json`（⚠ 账户硬编码 `"portfolio_2"`，`:524`）
   - **交易**：`_stage_act`（`:1527`）读 `decide.recommendations`（`:1532-1533`）→ 逐条下单（`:1632` 起）

⚠ **但有两个让「影响真实下单」打折的实测事实，账本「Step 4 是交易路径」这句话把它们盖掉了**：

- **(a) 调度路径上 ACT 被自动摘掉**：`web_server.py:2363` 调 `run_daily_cycle(target_date=today)` **不传 stages** ⇒ 默认全 7 段（`:396-398`）；但 `:402-403` 逐字 `if not _is_trading_time() and "act" in stages: stages.remove("act")`。post_market（>15:30）跑 ⇒ **ACT 被摘** ⇒ 只剩「建议输出」（`llm_call_log`）。⛔ 交易路径仅在**盘中**调用时成立：`src/cli/app.py:195`（显式含 act）与 `src/cli/agent_commands.py:106-108`（非 dry-run）。
- **(b) 今天置真 = 零可观测变化**：`.env` 键名枚举（仅列键名，值已脱敏）**不含 `IWENCAI_API_KEY`** ⇒ `query_iwencai_stocks` 优雅返回空 ⇒ `_stage_ai_select` 返回 `[]` ⇒ `:1302 if ai_sigs` 为假 ⇒ **什么都不发生**。⚠ 这同时意味着：置真**无法当成一次真实验证**；且日后一旦补 key，闸门无声打开 —— 正是注释 `:51-53` 要避免的那件事。

**判据回答（改了它会不会影响真实下单/建议输出）**：
- 建议输出：**会**（`llm_call_log.recommendations_json`，需 regime 命中 且 补了 key）。
- 真实下单：**盘中调用会**（`_stage_act` 走纸面 `PaperBroker`，`:1527`/`:1540-1541`）；**盘后调度不会**（ACT 被摘）。
- ⚠ **daemon 盘中下单路径不受影响**：`trading_daemon._execute_trading_cycle`（`:814`）的信号来自自己的 `self._scan_signals`（`:1075`），`trading_daemon.py` 全文件 **0 处** `ai_select` 引用。⇒ 账本「Step 4 = 交易路径」**方向对但不完整**：是 orchestrator ACT 这条交易路径，不是 daemon 那条。

---

## 3. 账本说的 `:1143`/`:1145` 两处 0.5 常量 —— 现在还在吗？

**在同一个位置，值仍是 `0.5`，但已不是字面量**（✅ 读上下文确认是同一处，不是「行号对不上」）：

| 账本（写账时） | 现在 | 内容 |
|---|---|---|
| `:1143 "confidence": 0.5` | **`:1161`** `"confidence": AI_SELECT_FALLBACK_SCORE` | `_stage_ai_select` 信号 dict |
| `:1145 "combined_score": 0.5` | **`:1165`** `"combined_score": AI_SELECT_FALLBACK_SCORE` | 同一 dict |

常量本体：`:81 AI_SELECT_FALLBACK_SCORE = 0.5`、`:82 AI_SELECT_FALLBACK_TAG = "fallback_no_llm_score"`。

改动落在 commit `b42cce4`（2026-09-24 12:44:58，提交信息 literally `dummy`）—— 该 commit 在 `:66` 处插入 18 行 ⇒ 之后所有行号 +18，正是 `1143→1161` / `1145→1165` / `1098→1116`。**行号偏移有单一解释，不是新代码。**

⚠ **转述订正**：账本 A58 ⑥ 写「必须先干掉 `orchestrator.py:1143/1145` 的硬编码 `0.5` 常量」。**字面量已干掉，常量值没有** —— 每只候选仍得 `0.5`。见 §4 Step 2。

---

## 4. Step 0–3.5 真实完成度（逐 Step + 可判据实测）

| Step | 判定 | 实测判据 |
|---|---|---|
| **Step 0 影子通道**（LLM 同时出①股票名单②因子表达式，都落新表；判据=新表有行 **且** `recommendations_json` 逐字节不变） | ❌ **未做** | `SELECT name FROM sqlite_master WHERE type='table'` = **108 张**，逐名扫描（regex `shadow|llm|ai_\|select\|factor\|candidate\|expression`）**无任何影子表**；LLM 相关只有 `llm_call_log`(19 行) 与 `llm_calls`(330 行)。无 writer 产出「LLM 因子表达式」。⚠ `factor_hypotheses`(17 行) 容易误认：它由 `src/agent/factor_researcher.py:63` 建/写（研究轨，非本管线），最新行 `created_at=2026-09-12T22:57`，17/17 全 `rejected@gen:backtest` ⇒ **不是本 Step 的产物**。 |
| **Step 1 接 `fact_checker` 进 LLM 路径**（判据=喂编造代码 `999999` 必须红） | ❌ **未做** | `fact_checker` 现共 **4 处**：lazy property `:334-338`；`:1621`（`_stage_act` 内 `cross_validate_signal`，⚠ `:1619` 注释逐字 `advisory only, does NOT block execution`）；`:1994`（`_stage_reflect` 内 `calibrate_confidence`，⚠ `:1999-2001` 注释自承返回值无消费者、只落日志）；`:2471`（brief 段 `self.fact_checker.check(briefing, date)`）。**`_stage_ai_select` 函数体 `:1116-1177` 内 `fact_checker` 命中 0** ⇒ 结论「没有一处接在 AI 选股上」**仍成立 ✓**。判据本身：`grep -rn "999999" src/ tests/ evals/ scripts/ --include=*.py` = 7 命中，**全部无关**（DEAD_PID / 测试 fixture）⇒ **无此测试**。可行性实测：`stocks` 表 8617 行，`code='999999'` ⇒ **0 行** ⇒ 判据机械可行；但 `fact_checker._check_stock_codes`（`:215`）作用于**文本**，`cross_validate_signal`（`:114`）作用于 signal —— **要接需新写代码**，非现成挂载。 |
| **Step 2 干掉 0.5 常量**（判据=不同 prompt 必须产出不同分数向量） | 🟡 **部分**（可观测性前置完成，目标未达成） | ✅ 已完成：具名（`:81-82`）+ 标源（`:1163 "score_source"`）+ 落日志（`:1171-1173 logger.info`），commit `b42cce4`。⚠ **但值仍是每候选恒 `0.5`** ⇒ **判据「不同 prompt 产出不同分数向量」仍 FAIL**。⚠⚠ **且 `score_source` 全仓 0 个消费者**（`grep -rn score_source src/ scripts/ tests/` 命中**只有写者 `orchestrator.py:1163` 这一行**）；`pre_gate_signals` 列无 `score_source`（列=`id,date,symbol,strategy_name,signal_type,confidence,strength,reason,portfolio,created_at`）⇒ **该标记只到得了日志，到不了库** ⇒ D2 探针若要「按来源切分分数」，**只能读日志文本，不能 SQL 查询**。 |
| **Step 3 B 线因子表达式走既有审判台** | ❌ **未做** | 审判台存在且是活的：`src/agent/constraint_judge.py`（52877 B）被 `src/agent/constraint_robustness.py:35`、`src/agent/factor_env_map.py:68,410` 消费。⚠ **但 B 线产物不存在** —— 表达式层已于 2026-09-24 01:4x 裁为「**不做**」（`docs/backlog-master-20260917.md:91` 逐字：「⇒ ⭐ **不做表达式层** · **v15 §5.2 改为「不引入表达式层」**」）⇒ **无输入可送审判台**。 |
| **Step 3.5 合并口径**（LLM 名单×因子分数怎么合；默认应是「名单作为一个信号进既有池」） | ❌ **未定 + 未实现** | `A52` 格自己逐字「**此处需定口径**（属 **A38** 本体）」；`A54` E 段也把「**Step 3.5 口径（(a) 名单进既有池 / (b) 旁路加权）**」列在「待裁（我无法自行决定）」。代码中 `ai_select` 只出现在 `orchestrator.py` 6 处（`:48/67/1116/1120/1160/1172` + `:1301/1304/1307` 调用点），**无第二来源、无加权层**。 |
| **Step 4 开开关** | ❌ **未做** | `:64` 仍是 `False`（见 §1）。 |

⚠ **未核**：Step 0 判据的第二半「`recommendations_json` 逐字节不变」**我没法核** —— 没有「改动前」的字节基线可比（Step 0 本身未做，无 diff 对象）。⇒ 标**未核**，⛔ 不写成结论。

---

## 5. 三表 `ai_select` 行数（⚠ 两个数都给）

命令（read-only）：

```python
import sqlite3
c = sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro', uri=True)
for t in ('pre_gate_signals','strategy_signals','gate_rejections'):
    print(t, 'TOTAL=', c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0],
          'ai_select=', c.execute(f"SELECT COUNT(*) FROM {t} WHERE strategy_name LIKE '%ai_select%'").fetchone()[0],
          'span=', c.execute(f'SELECT MIN(date),MAX(date) FROM {t}').fetchone())
```

输出：

| 表 | **总行数** | **该来源行数** | date span |
|---|---|---|---|
| `pre_gate_signals` | **4355** | **0** | 2026-08-27 → 2026-09-24 |
| `strategy_signals` | **35** | **0** | 2026-08-25 → 2026-09-23 |
| `gate_rejections` | **3579** | **0** | 2026-08-31 → 2026-09-24 |

- `reason LIKE '%ai_select%'` 亦各 0（不只 `strategy_name`）。
- 按 `strategy_name` 分布（证明表非空）：`pre_gate_signals` = anomaly 2766 / momentum 1548 / chart_math 23 / ml_minute 11 / intelligent_sell 4 / news_event 3；`gate_rejections` = anomaly 2269 / momentum 1235 / chart_math 72 / news_event 3；`strategy_signals` = anomaly 14 / momentum 7 / chart_math 6 / intelligent_sell 5 / ml_minute 3。
- ⚠ **订正账本一处数字**：账本写 `gate_rejections` 总行数 **3578**，**实测 3579**（+1 漂移）。新增行：`id=10248, date=2026-09-24, symbol=002614, gate=chase_tail_filter, verdict=reject, created_at=2026-09-24 19:17:10`。`4355`/`35` 与账本**逐字相符** ✓。

---

## 6. `_stage_ai_select` / `_stage_ai_factor`

- `_stage_ai_select`：✅ **存在**，`src/agent/orchestrator.py:1116`（`def _stage_ai_select(self, context: dict, regime: str) -> list[dict]`）。
- `_stage_ai_factor`：❌ **不存在**。`grep -rn "_stage_ai_factor\|ai_factor" src/ tests/ evals/ --include=*.py` = **0 命中**。

---

## 7. ⭐ 一句话判：Step 4 是什么动作 · 不可逆面

**动作**：把 `src/agent/orchestrator.py:64` 的 `AI_SELECT_ENABLED = False` 改成 `= True`。**单文件单行、无 config 键、无 DB 写入。**

**不可逆面：几乎没有。** 反向操作是同样的单行改回（或 `git checkout -- src/agent/orchestrator.py`）⇒ **可一键回退，不产生需清理的状态**。

⚠⚠ **但真正的风险不在「改不回去」，在两件被「不可逆」这个词挡掉的事**：

1. **今天置真 = 静默的零变化**（§2b：`.env` 无 `IWENCAI_API_KEY`）。⇒ 它**不是**一次可验证的启用，而是一次**无人能观测的预留**；等哪天真补了 key，这道闸门**已经开着** —— 恰好是注释 `:51-53` 逐字要防的「补一个 key 是部署时的常规动作，一补就得到一个不可审计的交易信号源」。**回退成本低 ≠ 风险低：风险是"回退的时机没人知道"。**
2. **开了也不解决 A52 的核心问题**：即便置真，`:1161/:1165` 仍给每只候选恒 `0.5` ⇒ LLM 意见**进不了排序**（账本 A52 ① 的原话「形状对了，意见是常量函数」**仍成立**）⇒ Step 4 单独执行的**收益为零**，只是把一条常量函数路径接到交易/建议输出上。

**⇒ 建议顺序（供裁决，非我可决）**：Step 4 应有前置 = **Step 1（`999999` 必须红）+ Step 2 真值（分数非常量）**；否则置真只是「把开关打开但没有信号」。

---

## 8. ⚠ 我发现的转述错误 / 需订正处（汇总）

| # | 账本原话 | 实测 | 影响 |
|---|---|---|---|
| 1 | `_stage_ai_select` 在 `:1098` | `:1116` | 不影响结论。偏移有单一解释：`b42cce4` 插入 18 行 |
| 2 | `:1143`/`:1145` 两处 `0.5` | `:1161`/`:1165`，**值仍是 0.5**，但已具名为 `AI_SELECT_FALLBACK_SCORE` | ⚠ 若读成「0.5 已被干掉」则**错**：字面量干掉 ≠ 常量值干掉，判据仍 FAIL |
| 3 | `fact_checker` 只在 `:1594`/`:1967` | 同一 commit（`335d409`）上实为 **3 处**：`:1594` / `:1967` / **`:2444`（brief 段 `self.fact_checker.check`）** ⇒ 账本**少数了一处**（现为 `:1621`/`:1994`/`:2471`） | 结论「没有一处接在 AI 选股上」**不变** ✓（`_stage_ai_select` 体内命中仍 0） |
| 4 | `orchestrator.py:1269-1271` 注释（A26 行） | 调用点注释在 **`:1296-1298`**；`:1296-1298` 逐字含「原实现只靠 `regime` + 一个**恰好没配的 API key** 兜着 —— 那是巧合不是设计」⇒ **引文正确、行号错** | 不影响结论 |
| 5 | `gate_rejections` 总行数 **3578** | **3579** | 需订正账本数字（+1，2026-09-24 19:17:10 新增一行） |
| 6 | 「Step 4（把 `AI_SELECT_ENABLED` 置为真）**是交易路径**」 | 方向对但**不完整**：仅 orchestrator `_stage_act` 这条纸面交易路径；且**盘后调度会摘掉 ACT**（`_is_trading_time()`，`:402-403`）；**daemon 盘中下单路径 0 处 `ai_select`**（`trading_daemon.py` 走自己的 `_scan_signals`） | 中 — 影响「需用户点名」的紧迫度判断依据 |

## 9. 未核清单（⛔ 不写成结论）

1. **Step 0 判据后半「`recommendations_json` 逐字节不变」** —— 无「改动前」基线可比（Step 0 未做），**未核**。
2. **`_stage_ai_select` 在真实 LLM 调用下的产出**（6 只候选是否真出现、`confidence=0.5` 是否真能过 `dynamic_min_conf`）—— **未核**（无 `IWENCAI_API_KEY`，跑一次真调用需改配置/提供 key，超出只读授权）。注：`src/agent/strategist.py:191` 用 `dynamic_min_conf`（regime 相关，默认 `self.min_confidence=0.45`）过滤，`0.5` 大概率**能过**，但**这是推断不是实测**。
3. **`b42cce4`（提交信息 `dummy`）是否夹带其它改动** —— 我只核了它对本文件 18 行的 diff；**未核**该 commit 的完整 stat（本任务只读、不扩大范围）。
4. **`ai_select` 路径是否曾**在任何历史日期进过三表 —— 现在 `strategy_name` 各 0，但**历史值的 0 与「从未跑过」不可区分**；**未核**（需逐日回溯日志，超范围）。
