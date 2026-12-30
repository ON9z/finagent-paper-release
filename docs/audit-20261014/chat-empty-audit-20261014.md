# `llm.chat*` 空响应处理 · 全仓调用点普查（只读诊断）

- **日期**：2026-10-14
- **范围**：`src/` 下**所有**真实 LLM 调用点（`.chat(` / `.chat_with_tools(` / `.chat_structured(` / `.chat_with_context(`）
- **性质**：⭐ **只读诊断，未修任何代码**（`src/` 一行未动）。本文件是产物，非补丁。
- **触发**：`#158`（briefing）与 2026-10-14 新修的 `factor_generator._llm_propose` 两例同形 ⇒ 普查全类。

---

## 0. 枚举复核（三条通路，结论一致 = 23 处）

| 通路 | 命令 / 方式 | 结果 |
|---|---|---|
| ① grep | `grep -rnoE "\.chat(_with_context\|_structured\|_with_tools)?[[:space:]]*\(" src/` | 23 处（`src/agent/` + `src/data/`） |
| ② 我自跑 AST 扫描 | `ast.walk` 取 `Call.func.attr` 满足 `=='chat' or startswith('chat_')` | 23 处，逐条给出 file:line + 限定函数名 |
| ③ 仓内既有守卫 | `tests/test_llm_chat_call_sites_pass_task.py::scan_repo()` | 其 docstring 后注实测「按目录 `src` **23**」 |

**排除项（换过不含窗宽限制的通路复核，非单一 grep）**：

- `chat_with_context(` 在 `src/` **零调用点**（只有 `llm_client.py:1051` 定义）；含 `scripts/`、`evals/`、仓根亦为零。
- `src/data/news/sentiment.py::analyze_sentiment_llm` **零调用者**（全仓仅定义行 + 两处守卫白名单条目 + `logs/tmp/` 的旧备份副本）。
- 无 `getattr(obj, "chat"…)` 型动态分派（`grep -rnE "getattr\([^)]*['\"]chat"` 空）。

**⚠ 一条口径边界（否定结论的失败模式）**：以上「零调用点 / 零调用者」的否定结论，是**换过两条不含窗宽限制的通路**得出的（① 全 `src/` `grep -rn`；② AST 扫描会命中任何 `chat_` 前缀），⛔ 不是靠某个 `head`/`-A` 窗口。

---

## 1. 类别定义

| 类 | 判据（一句话） |
|---|---|
| **A** | 显式区分**并留痕**（`print` / `logger.*` / `raise`） |
| **B** | 显式区分，但**静默**兜底（如 `body = None`，**无一行日志**） |
| **C** | **不区分**：空串流进与「合法空结果」**同一个**分支 |
| **D** | 不适用（返回值被忽略 / 只取副作用 / 纯转发） |

⚠ 每格都是读**整个函数**（含 `except` 块与函数尾部）后所下，⛔ 非 `grep -A` 窗口。

---

## 2. 分类表（23 行）

根 = `C:/Users/<USER>\finagent\`

| file:line | 函数 | 类 | 逐字证据（那一行） | 测试 | 备注 |
|---|---|---|---|---|---|
| `src\agent\announcement_parser.py:275` | `parse_pending` | **A** | `:298 _record_deadletter(env, sym, adate, title)` · `:299 raise ValueError("结构化校验未通过: " + "; ".join(env["errors"])[:160])` | ✅ `test_announcement_parser_contract_gate.py`(+`test_reparse_two_phase_keeps_summary.py`) | 走 `chat_structured` 信封 + `fallback="return"`；空/坏 ⇒ 死信落盘 + raise + print。⚠ 测试覆盖坏 JSON payload（含 `"summary":""`），**未**喂裸空串响应（裸空 → `parse_error` → 同路，功能等价） |
| `src\agent\factor_generator.py:515` | `FactorGenerator._llm_propose` | **A** | `:527 print(f"[factor_generator] ⚠ LLM **空响应**（len={len(resp) if resp else 0}）"` | ✅ `test_factor_generator_llm_empty_response.py` | 本轮参照实现（含反向：正常响应不许被误报） |
| `src\agent\briefing.py:584` | `generate_midday_briefing` | **A** | `:603 logger.warning(` · `:604 "午间简报 LLM 返回空/极短(len=%s) ⇒ 落到 data-only 兜底 (#167b)",` | ❌ | `:601 if body and len(body.strip()) >= 20:` |
| `src\agent\factor_researcher.py:548` | `propose` | **A**（非有意） | `:552 data = json.loads(resp)` → `:557 data = json.loads(resp[s:e + 1])` | ❌ | 空串 ⇒ `json.loads("")` 抛 → `except` 里 `s=e=-1` ⇒ `resp[-1:0]==""` ⇒ **再抛、未捕获** ⇒ 响亮崩。⛔ 非静默，但**无有意留痕**：崩法与「响应被截断」不可分 |
| `src\agent\attribution.py:883` | `synthesize_review` | **B** | `:891 return _deterministic_template(target_date, attribution)` | ⚠ 部分（`test_attribution.py` 覆盖 raise/幻觉/正常；**空串未覆盖**） | ⚠ 空串路**静默**：`:889-890` 的 log 被 `if text:` 包着 ⇒ 只有「非空但校验失败」才留痕 |
| `src\agent\briefing.py:530` | `generate_morning_briefing` | **B** | `:551 body = None` | ✅ `test_morning_briefing_rejects_truncated_body.py` | `:550 if len((body or "").strip()) < 20:`；`#158` 修复处（⚠ 任务书给的 `:434-445` 已漂到此处）。显式区分但**静默**（`:543-562` 无 log） |
| `src\agent\memory.py:1575` | `AgentMemory.consolidate_weekly` | **B** | `:1580 if not consolidated and key_lessons:` | ❌ | 显式区分、**静默**（`except: pass` 亦无痕） |
| `src\agent\deep_thinker.py:232` | `DeepThinker._generate_skeptic_arguments` | **B** | `:238 if response and len(response) > 5:` | ❌ | 显式区分、**静默**。⚠ **生产不可达**：唯一生产构造 `trading_daemon.py:1765 dt = DeepThinker()`（**无 llm**）⇒ `if self._llm` 段整段跳过；`skeptic_challenge` 亦无生产调用者 |
| `src\agent\orchestrator.py:1130` | `_run_tool_loop`（首轮） | **B** | `:1138 final_text = resp.get("content") or ""` | ❌ | `:1137 if not tcs:` + `:1159 if not final_text and executed:` ⇒ 追加一轮强制总结。显式区分、**静默** |
| `src\data\news\sentiment.py:199` | `analyze_sentiment_llm` | **B** | `:211 return analyze_sentiment_rule(text)` | ❌ | `:204 if start >= 0 and end > start:`；显式区分、**静默**（`:209` 的 log 只在 raise 时）。⚠ **零调用者** |
| `src\agent\briefing.py:282` | `BriefingGenerator.generate` | **C** | `:289 return briefing` | ❌ | 无空值判据。消费方 = CLI（`src\cli\app.py:166`、`src\cli\agent_commands.py:39`） |
| `src\agent\briefing.py:335` | `generate_quick_briefing` | **C** | `:335 return self._llm.chat(` | ❌ | ⚠ **零调用者**（全仓仅定义 + 守卫白名单 + 过期 dump）⇒ 死代码 |
| `src\agent\learning_officer.py:141` | `LearningOfficer._self_critique` | **C** | `:141 return self._llm.chat(` | ❌ | 生产：`learning_officer.py:60` ← `run_evening_session` ← `web_server.py:3861`（调度器） |
| `src\agent\learning_officer.py:166` | `LearningOfficer._ask_mentor` | **C** | `:173 return {"advice": text, "score": self._parse_score(text)}` | ❌ | 空串 ⇒ `advice=""`、`_parse_score` 默认 **60**（`:183 return 60`）⇒ `_store(:207)` 写 `"盘后学习官(...):\n"` = **只有表头的记忆** |
| `src\agent\memory.py:975` | `AgentMemory._reflect_with_llm` | **C** | `:982 return response.strip()` | ❌ | 消费方 `:900 if not lesson or len(lesson.strip()) < 10:` ⇒ 空串被下游拦。⚠ 该函数 docstring 自述**不在现行生产路径上** |
| `src\agent\orchestrator.py:1052` | `_stage_think`（full 兜底） | **C** | `:1075 result["reasoning"] = reasoning` | ❌ | 它**本身**是 `_thinking_with_tools` 返回空的兜底，兜底结果再无检查 |
| `src\agent\orchestrator.py:1066` | `_stage_think`（light） | **C** | `:1066 reasoning = self.llm.chat(` | ❌ | 同上，`result["reasoning"]` 直落 |
| `src\agent\orchestrator.py:1163` | `_run_tool_loop`（强制总结轮） | **C** | `:1164 final_text = resp.get("content") or ""` | ❌ | `or ""` 把 `None` 与 `""` 归并；`except: pass` 亦吞异常。⚠ 上游链**未核**（见 §4） |
| `src\agent\orchestrator.py:3039` | `_generate_post_decision_analysis` | **C** | `:3047 return reasoning.strip()` | ❌ | 空串与 `except` 路的 `:3050 return ""` **不可分**；消费方 `:2622 ai_analysis = post_decision_analysis or thinking.get("reasoning", "")` 兜 |
| `src\agent\reflector.py:272` | `Reflector._weekly_deep_reflection` | **C** | `:282 "content": f"Weekly reflection ({target_date}):\n{reflection}",` | ❌ | ⚠ **真写空**：返回 dict **恒真** ⇒ 消费方 `:85 if weekly:` **拦不住** ⇒ `smart_remember(content=<只有表头>)` 落库。生产：`orchestrator.py:390` 注入了 llm |
| `src\agent\review_system.py:460` | `ReviewSystem.weekly_review` | **C** | `:469 "llm_summary": summary,` | ❌ | 空串落 dict、无痕；消费方 `web_server.py:3420 if weekly.get("llm_summary"):` 兜（只影响一行打印） |
| `src\agent\strategist.py:239` | `Strategist._generate_reasoning` | **C** | `:239 return self._llm.chat(` | ❌ | 消费方 `:210 "reasoning": reasoning or self._default_reasoning(...)` ⇒ 空串被兜 |
| `src\agent\llm_client.py:1076` | `LLMClient.chat_with_context` | **D** | `:1076 return self.chat(prompt=full_prompt, system=system_prompt, task=task)` | — | 纯转发；`src/` **零调用点** |

**计数**：A = 4 · B = 6 · C = 12 · D = 1 ⇒ **23**。（⚠ 本轮曾一度口头写成「C=13」，为算错，正确 **12**。）

---

## 3. ⭐ (C) 类完整清单

⚠ **两条口径**（待裁，见 §5）：

- **本条采用的口径**（「空串与合法空结果不区分」）：**12 处**。
- **更严的口径**（「**两条及以上**静默出口、且都无留痕」= `factor_generator._llm_propose` 那一类）：**仅 3 处** —— `orchestrator.py:3039` · `orchestrator.py:1163` · `review_system.py:460`（空串路与 `except` 路**都**汇成同一个空值、且无留痕）。其余 9 处是**单出口**静默。

全 12 处（本条口径），按「生产/调度强度」排序：

| 级 | file:line | 依据 |
|---|---|---|
| 1 · 生产·调度器 · **真写空内容** | `src\agent\reflector.py:272` | 返回 dict 恒真 ⇒ 消费方 `if weekly:` 失效 ⇒ 空内容记忆落库；`orchestrator.py:390` 注入了 llm |
| 2 · 生产·调度器 · **空内容落库** | `src\agent\learning_officer.py:166` | `_store` 写 `"盘后学习官(...):\n"`，`_parse_score` 默认 60 掩盖；入口 `web_server.py:3861` |
| 3 · 生产·调度器 | `src\agent\learning_officer.py:141` | 同上入口 |
| 4 · 生产·调度器 | `src\agent\review_system.py:460` | `web_server.py:3415`；下游只兜打印 |
| 5 · 生产（orchestrator 主流程） | `src\agent\orchestrator.py:1052` · `:1066` · `:1163` · `:3039` | `:1163` / `:3039` 是终端，`or ""` 归并；后两处下游有 `or` 兜 |
| 6 · 生产但有下游兜底 | `src\agent\strategist.py:239` | `:210 reasoning or self._default_reasoning(...)` |
| 7 · 非生产路径 | `src\agent\memory.py:975` | 函数自述无生产调用点传 llm_client；且 `:900` 有 `len<10` 兜 |
| 8 · CLI（人工跑） | `src\agent\briefing.py:282` | 仅 `cli/app.py:166`、`cli/agent_commands.py:39` |
| 9 · 死代码 | `src\agent\briefing.py:335` | 全仓零调用者 |

### ⛔ 不改 / 建议改

- **建议改 = 5**：`reflector.py:272` · `learning_officer.py:166` · `learning_officer.py:141` · `briefing.py:282` · `orchestrator.py:1163`
  （判据：生产路径上、且空串**真的产出/落库**或直接成为用户可见正文。）
- **⛔ 不改 = 7**：`strategist.py:239`（下游 `:210 … or self._default_reasoning(...)` 兜）· `memory.py:975`（下游 `:900` 兜 + 非生产路径）· `orchestrator.py:1052` / `:1066` / `:3039`（下游 `:2622 … or thinking.get("reasoning", "")` 兜）· `review_system.py:460`（下游 `web_server.py:3420` 兜，只影响一行打印）· `briefing.py:335`（**零调用者** ⇒ 归死代码，动作是**删**不是修）

### 最危险的一条

**`src\agent\reflector.py:272`** —— **唯一把「空」变成持久化产物**的一处：它返回的不是裸串而是 **dict**，而 `:282` 把（可能为空的）`reflection` 拼进 `content` ⇒ **dict 恒真** ⇒ 消费方 `reflector.py:85 if weekly:` **永远拦不住** ⇒ `smart_remember(content="Weekly reflection (日期):\n")` **落库**。其余 11 处 (C) 的空值都只是「被 return 出去」，至少还留一次被下游判空的机会；只有这一处把「跑了但 0 产出」写成了**日后会再喂回 LLM 上下文**的记忆行（且跑在生产路径上）。

---

## 4. 未核 / 判不了（准则 08）

1. **`orchestrator.py:1163` 的上游链未核**：`_stage_think:1051 if not reasoning:` 已读到逐字，但 `_thinking_with_tools` 的 `return` 行**没读** ⇒ 「工具轮空 ⇒ 回退纯 chat」这条链**未接到底**。⚠ 若它接不住，本行应从「建议改」升为最危险候选。
2. **本轮 ⛔ 未跑任何测试、未喂任何阳性对照** —— 因此表中「有无测试」是**存在性**判定（源码里存在针对该路径的断言），⛔ **不是**「跑过且绿」。要让「守卫会红」成立，须另跑一次喂靶。
3. **`orchestrator` 无任何测试文件**（`tests/` 全目录 grep 无 `test_orchestrator*`；`tests/test_agent/` 是空壳）⇒ 该模块 5 处调用点的空响应路径**全无**测试覆盖。
4. **反向（误判）方向**只做了静态检查，未实测：`briefing.py:550` 与 `:601` 的 `len<20` 阈值、`deep_thinker.py:238` 的 `len>5`、`memory.py:900` 的 `len<10` —— 合法但过短的内容会被判成「空」。其边界行为只能在测试里看到（`test_morning_briefing_rejects_truncated_body.py::test_boundary_length` 覆盖到 20 这一档）。

---

## 5. 待裁

1. **用哪条 (C) 口径出清单**：(a) 「空串不区分」⇒ 12 处（本文件采用）；(b) 「≥2 条静默出口且都无留痕」⇒ 3 处。
2. **§3「建议改 5 / ⛔不改 7」的划分**是本轮的判断，非实测 ⇒ 需你确认后才可作为动作依据。
3. 本文件**只是诊断**：`src/` **一行未改**（本轮被明令 ⛔ 只读 + ⛔ 不改 `src/`），⛔ 也未碰生产库。
