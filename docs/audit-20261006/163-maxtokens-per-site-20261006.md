# 账本 `#163` 完成判据的产物 —— 全仓 `max_tokens` **逐处判定表**（2026-10-06）

> ⛔ **本文件不是闸 · 不是待办清单 · 不改变任何行为 · 不新增任何守卫。**
> ⭐ 它是账本 `#163`（§十七 行 2850 / §十八 行 2884，**同题两条登记**）那条
> **完成判据**（逐字：「对全仓 `max_tokens ∈ [200,600)` 的调用点逐个给出「改/不改 + 理由」并落表」）
> 的**执行产物**。
> ⚠ 本笔**没有**改任何一个 `max_tokens` 值（⛔ 该行自己的处方逐字禁止「blindly 抬」）。

---

## 1. 一句话结论

**本日（2026-10-06）实测：16 个 ≤999 的 `max_tokens` 位点全部判完，⭐ 结论是「一处都不改」。**
理由不是「值都够大」，而是 —— ⭐ **没有一处同时满足「无硬限长」和「无兜底」**：
每一个位点要么 prompt 里写了硬限长（「200 字以内」这类），要么失败路径上有一条**非空的兜底输出**。

⚠ **但第二道防线今天全仓失效**（见 §3）：本机 `.env` 里**没有** `DASHSCOPE_API_KEY`
⇒ `route_model` 对**全部 T1 任务恒回退 deepseek**（推理模型）⇒
**「provider 不是推理模型」这一层今天处处不成立** ⇒ 保护只剩「硬限长」那一层。

---

## 2. 枚举（可复跑；⚠ 本笔【重跑】而非抄旧表）

**复跑**：`python -X utf8 logs/tmp/_s1/census_163_maxtok.py`

| 口径 | 数 | 说明 |
|---|---|---|
| AST 枚举 `max_tokens=` **关键字实参** | **28** | 作用域 = `src/` · `scripts/` · `evals/` · 仓根 `*.py`（⭐ 与 `tests/test_llm_chat_call_sites_pass_task.py::SCOPE_DIRS` **同一把尺子**） |
| 旧尺子正则 `max_tokens\s*[=:]\s*(\d+)` | 33 | 差的 8 条**逐条查过**：全部是注释 / docstring（`announcement_parser.py:288` · `briefing.py:533` · `briefing.py:587` · `llm_client.py:789` · `memory.py:1563` · `scripts/_ask_deepseek_a5.py` 3 条） |
| 正则独有里**不是**注释/docstring 的 | **0** | ⇒ 以 AST 为准不丢位点 |
| `≤999` 的位点 | **16** | 本表逐处判的对象 |
| 其中 `[200,600)` | **11** | 账本处方点名的那个区间 |
| `<200` | 1 | `deep_thinker.py:235` = 100 |
| `[600,1000)` | 4 | 三个 800（tool loop）+ 一个 600（attribution） |

⚠ **两条量具订正**（本笔自己第一版脚本犯的，已修，记下来免得下一轮再犯）：
① 记 `Call.lineno`（函数名那一行）会与正则对不上（多行调用差好几行）⇒ 要记**关键字值那一行**；
② 判「是不是注释」只看行首 `#` ⇒ **docstring 里的命中**会被误判成「需人看」（`_ask_deepseek_a5.py:6` 就是）。

---

## 3. 判据（两层）+ ⭐ 第二层今天**全仓失效**（实测）

账本 `#163` 2026-09-28 19:1x 那笔自己立的判据，逐字：

> 判据 = 两层同时满足才算安全 —— ⑴ prompt 里有【硬限长】；⑵ ⭐ 那个 provider 【不是推理模型】

**第 ⑵ 层今天的实测**（权威件，⛔ 不是转述）：

```
$ "…Python311\python.exe" -X utf8 -m src.agent.llm_router
当前 离峰时段 | DASHSCOPE_API_KEY 未配(T1 回退 deepseek)
briefing        T1  qwen  →  deepseek
attribution     T1  qwen  →  deepseek
review_system   T1  qwen  →  deepseek
learning_officer T1 qwen  →  deepseek
reflector       T1  qwen  →  deepseek
weekly_summary  T1  qwen  →  deepseek
…（T2 三个 + announcement_parser + factor_generator 本来就是 deepseek）
```

⭐ 且 `.env` 里**只有 `QWEN_API_KEY`、没有 `DASHSCOPE_API_KEY`**（本笔只列键名，⛔ 未读任何值）。
⇒ `llm_router.py:78` 的 `if provider == "qwen" and not os.getenv("DASHSCOPE_API_KEY"): return "deepseek"`
**恒真短路** ⇒ **本机今天没有任何一个 LLM 任务走非推理模型**。

⚠ **这条不是本笔的「新发现」** —— 仓里早记着，出处逐字：
`docs/audit-20261005/land-C-llm-runtime.md:79`「**锁 ①（键名不一致）**：代码要 `DASHSCOPE_API_KEY`，而 `.env` 里给的是 `QWEN_API_KEY`」·
`docs/backlog-master-20260917.md:126`「**那 6 个任务【设计上】走 qwen-turbo，当前因缺 key 才回退** ⇒ ⚠ **是配置状态，⛔ 不是结构保证**」。

⚠ **另加一条和它同向的**（本笔读源码核实，`llm_client.py:729-735` 逐字）：
> 「⚠⚠ **它只影响那一行的 `task` 列** —— 已经构造好的客户端**不会**因此换 provider/model……
> ⭐ 模型选择发生在**构造**时（`LLMClient(provider=route_model(task), task=task)`）」

⇒ ⭐ **调用点上按次传的 `task=` 不改模型**（它只落审计列）⇒
**不能**用「某处传了 `task="briefing"` 所以它走 qwen」来论证第 ⑵ 层 —— 那正是 09-28 那张表里
「task=briefing ⇒ T1/qwen ✓」那类理由的**形状错**。

---

## 4. 逐处判定表（16 处，本日在树上逐行读 prompt）

> ⚠ 「硬限长」= prompt 里**逐字**写了输出长度/结构约束（引号内是原文）；
> 「兜底」= 失败时**用户可见输出**走哪条非空路径。
> ⭐ 列里 ⛔ 没有 `|` 字符（账本格禁竖线；本表与格内记录**同形**，免得抄的时候踩坑）。

| # | 位点（文件:行） | 值 | 硬限长 | 兜底 | 判 |
|---|---|---|---|---|---|
| 1 | `llm_event_reader_probe.py:129` | 200 | schema 框住（`只输出一个 JSON 对象`；`reason: 一句话理由`＝软限） | `json.loads` → 正则抠 `{…}` → 默认 dict | 不改（仓根探针，⛔ 不在自动通路） |
| 2 | `llm_event_reader_v2.py:125` | 200 | 同上 | 同上 | 不改（同上） |
| 3 | `src/data/news/sentiment.py:199` | 200 | ✗ **无**（JSON 4 字段，`rationale: one sentence` 是软限） | `analyze_sentiment_rule(text)` 规则法 | 不改 · 🟠 **半风险 #1** |
| 4 | `src/agent/review_system.py:460` | 200 | ✓ `请用3句话总结: 1)… 2)… 3)…` | `except: pass` ⇒ `summary=""` | 不改 |
| 5 | `src/agent/memory.py:1575` | 200 | ✓ `每条25字以内` | `key_lessons` join（本周要点） | 不改 |
| 6 | `src/agent/deep_thinker.py:235` | 100 | ✓ `（20字以内）` | `strip()[:80]` + `len>5` 才用，否则 `default_caution` | 不改 |
| 7 | `src/agent/orchestrator.py:1069` | 300 | ✓ `给1句话市场方向判断（30字内）` | `except` ⇒ `reasoning` 留空 | 不改 |
| 8 | `src/agent/strategist.py:243` | 300 | ✓ `（100字以内）` | `_default_reasoning` 由调用方兜 | 不改 |
| 9 | `src/agent/orchestrator.py:3042` | 400 | ✓ `（中文，200字内）` | `except` ⇒ `""` | 不改 |
| 10 | `src/agent/briefing.py:339` | 500 | ✓ `（200字以内）` | `except: pass` ⇒ 返回 `market_summary` | 不改 |
| 11 | `src/agent/reflector.py:276` | 500 | ✗ **无**（`用中文，简洁` 是软限） | `except` ⇒ `return None`（⭐ 整块周反思不生成） | 不改 · 🟠 **半风险 #2** |
| 12 | `src/agent/memory.py:979` | 512 | ✓ `使用中文，控制在200字以内` | `_reflect_heuristic(context_summary, outcomes)` | 不改（⚠ 源码自注：本方法**不在现行生产路径上**） |
| 13 | `src/agent/attribution.py:883` | 600 | ✗ **无**（`请写复盘结论。`） | `_deterministic_template` + `_validate_review` 数字校验 | 不改 · 🟠 **半风险 #3** |
| 14 | `src/agent/orchestrator.py:1055` | 800 | ✓ `请用中文，控制在200字以内。` | 前置 `_thinking_with_tools()` 失败才走这里 | 不改 |
| 15 | `src/agent/orchestrator.py:1129` | 800 | ✗（工具调用轮，输出是 tool_calls） | `max_rounds`/`max_tool_calls` 上限 + 强制总结轮 + `except` 降级 | 不改（值不小 + 结构上不是「正文」） |
| 16 | `src/agent/orchestrator.py:1162` | 800 | ✓ `最终分析结论(中文, 200字内)` | 同 15 | 不改 |

**≥1000 或非字面量（对照，⛔ 不在本条区间内）**：`factor_generator.py:515` 16000 ·
`factor_researcher.py:549` 3000 · `learning_officer.py:170` 3000 · `learning_officer.py:145` 1000 ·
`announcement_parser.py:292` 2000 · `briefing.py:286` 2048 · `briefing.py:537` 2000 · `briefing.py:590` 2000 ·
`scripts/_a129_schema_degrade_evidence.py:78` 2000 · `evals/run.py:322` 非字面量 ·
`scripts/offline_shadow_local_repro.py:89` 非字面量 · `orchestrator.py:317` 非字面量（客户端默认 4096）。

---

## 5. ⚠ 与旧记录的三处差异（⭐ 两处是**订正前人**，一处是**列数变了**）

1. ⭐ **`orchestrator.py:2852`（今 `:3042`）判「无硬限长」—— 订正。**
   本笔在**今天的树上逐行读**：该 prompt 的倒数第 4 行逐字
   `parts.append("\n## 请基于以上数据输出（中文，200字内）：")` ⇒ **有**硬限长。
   ⭐ `git log -S "请基于以上数据输出（中文，200字内）"` ⇒ 命中 **`4686b760`（09-15 基线快照）**
   ⇒ 那一行**在写下 09-28 那张表之前就存在** ⇒ 不是后来加的 ⇒ **09-28 那次判错了**。
2. ⭐ **`strategist.py:243` 判「"简洁"是软限」—— 订正。**
   本笔逐行读：prompt 尾逐字 `请简要分析这些交易信号的合理性（100字以内）` ⇒ **有**硬限长。
   ⭐ 09-28 读到的那个「请简洁专业地分析」是**同一调用的 `system=` 行**，⛔ 不是 prompt。
   ⇒ 同 1：`git log -S` 命中 `4686b760`（基线起就有）⇒ 那次也判错了。
3. ⚠ **列数变了（不是订正）**：账本 `#163` 描述列 09-18 写「全仓另有 **15+** 个调用点
   `max_tokens` 在 200~600」；本日实测 `[200,600)` = **11 处**。
   ⚠ 两者口径可能不同（「15+」那次是**估算**，本笔是**AST 枚举**）⇒ 本笔**不断言** 09-18 那个数是错的。

⭐ **两处订正的共同形状**：**09-28 读的是一段窗口（prompt 的前半 / 相邻的 system 行），
却对整段下了断言**（本仓 `work-style-…`「看到一段 ≠ 看到了全部」）。
⇒ 判据（给下一个做这种表的人）：**读 prompt 必须读到它的【最后一行输出约束】** ——
硬限长在本仓的惯例是**写在 prompt 末尾**（本例 16 处里 9 处都在末行或末段）。

---

## 6. 边界与未核（⛔ 不当已做）

- ⚠ **本笔只判「值小会不会被推理吃光」这一件事** ⇒ ⛔ **不判**「这些 prompt 本身写得好不好」。
- ⚠ **`reflector.py:276` 的 `return None` 之后调用方怎么处置 —— 本笔未核**（只读到本函数边界）。
- ⚠ **每处客户端的 `provider=` 构造实参本笔未逐条回溯** ⇒ 第 ⑵ 层用的是**全仓级**的实测
  （router 表 + `.env` 键名），⛔ 不是「逐位点确认」。⚠ 若某处显式构造了非 deepseek 客户端，本表的第 ⑵ 层结论对它**不成立**。
- ⚠ **`reasoning_effort` / `thinking` 等 provider 侧推理预算参数未在本仓验证被接受**
  （同 `#163` 2026-10-06（三）那笔记的边界）。
- ⭐ **本表 ⛔ 不改任何值** ⇒ 若将来要改，⭐ 应按上面「🟠 半风险」那 3 处的顺序，⛔ 不是按值的大小。

## 7. 复跑命令

```
python -X utf8 scripts/_a163_maxtokens_census_20261006.py   # ① AST 枚举 ② 与正则对账 ③ 分档
python -X utf8 scripts/_a163_sites_dump_20261006.py         # 每个位点前后各 26 行（原始材料）
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 -m src.agent.llm_router
                                                            # ⭐ 权威：每个 task 解析到哪个 provider
```

⚠ **两个量具是【搬进来的】，不是原生的** —— 前一版住在 `logs/tmp/_s1/`，而
`git check-ignore -v logs/tmp/_s1/census_163_maxtok.py` 实测 `rc=0`（`.gitignore:163:logs/`）
⇒ ⭐ **住在那里 = 不在库里** ⇒ 本文件 §7 若指向它，就是**一条复跑不了的命令**。
⇒ 已搬进 `scripts/`（⭐ 同族先例：`scripts/_ask_deepseek_coldstart_budget_20260929.py`）。

⚠⚠ **搬家时踩到一个【会静默坏掉】的坑，记下来**：
两个脚本原本 `ROOT = Path(__file__).resolve().parents[3]`（对 `logs/tmp/_s1/` **是对的**），
搬进 `scripts/` 后必须改成 **`parents[1]`** —— ⛔ 不改会让 ROOT 漂到 `C:/Users/<USER>`
⇒ 「仓根 `*.py`」= **0 处**，⚠ 而它**静默报 0、不报错**，看着像「全仓没有」。
⇒ ⭐ 因此 `_a163_maxtokens_census_20261006.py` 带了一条**下界断言**：
扫描文件数或 AST 命中数为 0 ⇒ 打印 ⚠⚠ 并 `exit 3`（⛔ 不让「量具塌了」冒充「成功」）。

⭐ **搬家后复跑的实测**（⛔ 不是「应该一样」）：
`ROOT = C:/Users/<USER>\finagent` · 扫描 1086 个文件 ·
`正则命中 33 · AST 命中 28 · 正则独有 8` · `非代码 0 处` ·
`<200 1 · [200,600) 11 · [600,1000) 4 · >=1000 9 · 非字面量 3` ⇒ **与搬家前逐字一致**。
