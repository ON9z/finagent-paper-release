# land-C — LLM 运行时审计（只读）

- 日期：2026-10-05（周一）· 审计员：subagent `land-C`
- 范围：`src/agent/llm_client.py` · `src/agent/llm_router.py` · `docs/token-routing.md` ·
  `docs/audit-staleness-20260925/deepseek-llmcalllog-account-20261004.md` ·
  `scripts/degenerate_llm_response_report.py` + `src/` / `scripts/` / `evals/` 下的消费者
- 纪律：本笔**只读**（不写库、不改任何源文件）· **未打印任何 key/token 的值**（只报键名是否存在）
- 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`
- 口径声明：凡「实际在调什么」一律来自**源码常量 / 配置 / 运行时日志**；凡日志一律读
  **`<EXCLUDED_DATA_ROOT>/database/market_data.db` 的库表**（不读日志文件代替库）。

---

## 0. 一句话结论

生产路径**实际且唯一**在调的是 **DeepSeek `deepseek-flash`**（端点 `https://api.deepseek.com/v1`）。
路由表里的 **qwen 分支 100% 被一个「凭据键名不一致 + 默认值」挡住**，从未真正被调用；
**ollama 本地分支代码在、权重在，但没有任何生产路径能到达它**（唯一构造点 `evals/run.py`），
且本地服务**当前未运行**。调用台账 `llm_calls` 共 **517 行 / 8 天**，`account` 列 **517/517 全 NULL**。

---

## 1. 现在实际在调哪些模型 / 端点

### 1.1 路由表（来源 = 源码常量，非文档）

`src/agent/llm_client.py::PROVIDERS`（第 24–79 行）逐行：

| provider 键 | api_base | model | env_key |
|---|---|---|---|
| `deepseek` | `https://api.deepseek.com/v1` | `deepseek-flash` | `DEEPSEEK_API_KEY` |
| `deepseek-reasoner` | `https://api.deepseek.com/v1` | `deepseek-v4-pro` | `DEEPSEEK_API_KEY` |
| `qwen` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-turbo` | `DASHSCOPE_API_KEY` |
| `qwen-plus` | 同上 | `qwen-plus` | `DASHSCOPE_API_KEY` |
| `qwen-max` | 同上 | `qwen-max` | `DASHSCOPE_API_KEY` |
| `glm` | `https://open.bigmodel.cn/api/paas/v4` | `glm-4-flash` | `ZHIPUAI_API_KEY` |
| `openai` | `https://api.openai.com/v1` | `gpt-4o-mini` | `OPENAI_API_KEY` |
| `ollama` | `http://localhost:11434/v1` | `qwen2.5-3b-instruct` | `""`（无需 key） |

`src/agent/llm_router.py::TASK_TIERS`（第 37–66 行）：13 个登记任务，
provider 只有 `deepseek`（T2）与 `qwen`（T1）与 `rule`（T0，无 LLM）。
`DEFAULT_TIER`（:68）= `{"tier": "T2", "provider": "deepseek"}`。

`config/default.yaml` 第 110–123 行：`agent.llm.provider="deepseek"`、`model="deepseek-flash"`、
`api_key_env="DEEPSEEK_API_KEY"`；另有一段 `agent.fallback_llm`（provider=qwen / api_key_env=`QWEN_API_KEY`）。

### 1.2 默认值（本仓教训：隐患常被一个默认值挡着）

- `LLMClient.__init__` 的 `provider` 默认值是 **`"deepseek"`**（`llm_client.py:392`）。
- `route_model(task)` 的兜底是 `DEFAULT_TIER` = **deepseek**（不是报错，也不是 qwen）。
- 所以「有人忘了登记任务」与「登记了但无 qwen key」两条路都**静默落到 deepseek**。

### 1.3 实测解析结果（跑它自己的 CLI，权威）

命令：`python -X utf8 -m src.agent.llm_router`

```
当前 高峰时段 | DASHSCOPE_API_KEY 未配(T1 回退 deepseek)
task                tier provider    resolved    reason
factor_researcher   T2   deepseek    deepseek    ...
deep_thinker        T2   deepseek    deepseek    ...
strategist          T2   deepseek    deepseek    ...
briefing            T1   qwen        deepseek    ...
attribution         T1   qwen        deepseek    ...
review_system       T1   qwen        deepseek    ...
learning_officer    T1   qwen        deepseek    ...
reflector           T1   qwen        deepseek    ...
weekly_summary      T1   qwen        deepseek    ...
fact_checker        T0   rule        rule        ...
classify_extract    T0   rule        rule        ...
announcement_parser T2   deepseek    deepseek    ...
factor_generator    T2   deepseek    deepseek    ...
```

**所有 T1（qwen）任务全部解析为 `deepseek`。** 即路由表里的 qwen 档**当前 0 生效**。

### 1.4 qwen 分支为何从不生效（两道锁，各自独立）

**锁 ①（键名不一致）**：代码要 `DASHSCOPE_API_KEY`，而 `.env` 里给的是 `QWEN_API_KEY`。

命令（只打印键名是否存在，不打印值）：

```
DASHSCOPE_API_KEY present: False
QWEN_API_KEY present    : True
qwen env_key declared   : DASHSCOPE_API_KEY
```

- `llm_router.py:78` `if provider == "qwen" and not os.getenv("DASHSCOPE_API_KEY"): return "deepseek"` ⇒ 恒真短路。
- `config/default.yaml:122` 的 `api_key_env: "QWEN_API_KEY"` 与 `.env` 的 `QWEN_API_KEY` **一致，
  但没有任何代码读它**：全仓 `grep -rn QWEN_API_KEY --include=*.py src/ scripts/ evals/` 只命中
  `llm_client.py:430` 的一行**注释**。⇒ `QWEN_API_KEY` 是**死配置**。
- 结论：即便哪天 `route_model` 返回 `"qwen"`，`LLMClient(provider="qwen")` 也会因
  `DASHSCOPE_API_KEY` 缺失而拿不到 key（`llm_client.py:443-448` 只 warning，不抛），
  请求将带空 Authorization 发往阿里云 ⇒ **仍未真正可用**。⇒ 要启用 qwen 需**同时**改键名（两处对齐）。

### 1.5 台账里实际出现过的 provider/model

`SELECT provider,model,COUNT(*)... FROM llm_calls GROUP BY provider,model`：

```
('ollama','qwen2.5-3b-instruct', 203, ok=192, empty=0)
('deepseek','deepseek-flash',    174, ok=174, empty=2)
('deepseek','deepseek-v4-flash', 140, ok=140, empty=5)   ← 已退役的旧别名
```

- `deepseek-flash` 与旧名 `deepseek-v4-flash` **并存**；旧名最后出现于 2026-09-25 20:00:49。
  ⚠ 旧名是否仍被官方接受，本笔**未核**（未发真请求）。
- 端点：`deepseek` 走 `api.deepseek.com`；`ollama` 走本机 `localhost:11434`；
  **qwen 端点 0 次调用**（台账无 qwen 行）。
- ⚠ **台账不写端点**：`llm_calls` 列只有 `provider`/`model`（无 base_url）⇒ 上表端点是从
  `PROVIDERS` 常量**推出来的**，不是逐行记录下来的。

---

## 2. 有没有本地模型分支？可达吗？

### 2.1 代码里的本地分支（存在）

- `PROVIDERS["ollama"]`（`llm_client.py:67-78`）：base `http://localhost:11434/v1`，model `qwen2.5-3b-instruct`。
- `_LOCAL_PROVIDERS = frozenset({"ollama"})`（:84）—— 用于「本地无价是设计、云端无价要告警」。
- `if self.api_key is None and provider != "ollama": logger.warning(...)`（:445）—— 本地 provider 免凭据。
- 权重在盘：`D:/ollama_dist/models/qwen2.5-3b-instruct-q4_k_m.gguf`（2,104,932,768 字节）+ `Modelfile.qwen25-3b`。
- 另有**本地嵌入模型**分支（与 LLM 无关）：`src/agent/memory.py` 用 `sentence-transformers`
  `paraphrase-multilingual-MiniLM-L12-v2`，不可用时退回 `_simple_embed` 哈希向量。

### 2.2 可达性：当前**不可达**（三条独立通路一致）

1. HTTP：`curl -s -m 5 -o /dev/null -w "%{http_code}" http://localhost:11434/api/tags` → `http_code=000`，`curl_rc=7`（连接被拒）。
2. 监听：`netstat -ano | grep 11434` → **无输出**（无监听进程）。
3. 进程：`tasklist | grep -i ollama` → **无匹配**。

⇒ 本地推理服务**当前没在跑**。历史服务端日志（`D:/ollama_dist/server.log`）最后一次 `/api/tags` 为
2026-09-28，最后一次 `/v1/chat/completions` 为 2026-09-22 23:08:58。

### 2.3 被哪个开关 / 默认值挡住

**不是**被某一行 `if` 挡住，而是被**两条结构事实**挡住：

1. **没有任何生产代码路径能构造 `provider="ollama"`。** 全仓（排除 `logs/`、`tests/`）
   `LLMClient(...)` 共 **14 个**构造点，AST 扫 `provider=` 实参：
   - 字面量 `'deepseek'` 3 处；`route_model(...)` 5 处；`llm_cfg.get('provider','deepseek')` 1 处；
     `provider`（变量，来自 `route_model`）1 处；省略（默认 deepseek）3 处；
     **唯一一个变量实参**是 `evals/run.py:294` `LLMClient(provider=prov, ...)`，其 `prov` 来自
     `--providers`（默认 `"deepseek,deepseek-reasoner"`，见 `evals/run.py:437`）。
   ⇒ **只有 `evals/run.py --providers ollama` 能把 provider 设成 ollama。**
2. **`route_model` 永远不可能返回 `"ollama"`**：`TASK_TIERS` 无 ollama 键，`DEFAULT_TIER` 是 deepseek
   （实测遍历全部任务 + `__unregistered__` 全部 → deepseek/rule）。

（三条通路：① AST 扫构造点 ② `grep -rn "\"ollama\"\|'ollama'" --include=*.py` 只命中
`llm_client.py` 的定义/守卫与 `logs/tmp` 备份 ③ 实跑 `route_model` 枚举。）

### 2.4 它确实被用过一次（台账证据）

`llm_calls` 里 ollama 共 **203 行**：2026-09-22 有 192 行（成功 192/192），
2026-09-29 16:41–16:44 有 **11 行全部 `ok=0 / ConnectionError`**（服务没起来）。
2026-09-29 那 11 行 `task` 全为 NULL —— 与「未传 `task=` 的 `evals/run.py`」形状一致
（但「这 203 行确系 evals 产出」本笔**未核**，见第 6 节）。

---

## 3. 调用账

### 3.1 有两张表

```
llm/call tables: ['llm_call_log', 'llm_calls']
--- llm_call_log rows= 21
   cols: [id,date,account,llm_tier,thinking_reasoning,reasoning,recommendations_json,executed_json,created_at]
--- llm_calls rows= 517
   cols: [id,ts,provider,model,ok,error_type,error_msg,prompt_chars,response_chars,finish_reason,empty_content,usage_json,task,account]
```

- `llm_calls` = 细粒度调用台账，写者 `llm_client._record_llm_call`（每次调用都落，成功也落）。
- `llm_call_log` = 决策日志，写者 `orchestrator._persist_llm_call_log`，
  **account 硬编码 `portfolio_2`**（21/21 全是 `portfolio_2`，日期 2026-08-27 … 2026-09-30）。
  §见 `docs/audit-staleness-20260925/deepseek-llmcalllog-account-20261004.md` 的裁定：
  该列语义争议为「重放通道锚」而非「决策属主」，且尚未落地共享常量。

### 3.2 `llm_calls` 分母 + 时间范围

```
COUNT=517   MIN(ts)=2026-09-22 22:53:33   MAX(ts)=2026-10-02 20:01:33
```

**按 provider/model**：见 §1.5（ollama 203 / deepseek-flash 174 / deepseek-v4-flash 140）。

**按 task**：

```
announcement_parser  275  (ok=275)
(NULL)               228  (ok=217)
briefing              10  (ok=10)
strategist             4  (ok=4)
```

**按天**：

```
2026-10-02   2   · 2026-09-30  64 · 2026-09-29  75 · 2026-09-28  44
2026-09-25   2   · 2026-09-24  65 · 2026-09-23  64 · 2026-09-22 201
```

**错误**：全部 11 条都是 ollama 的 `ConnectionError`；deepseek 314/314 全成功。

**`finish_reason`（ok=1）**：`stop` 496 · `length` 10。

**`account` 列**：`GROUP BY account` → `('(NULL)', 517)` ⇒ **517/517 = 100% NULL**。
（写者 `_record_llm_call` 用 `getattr(client,'account',None)`，而全仓**无一处** `LLMClient(..., account=...)`
⇒ 该审计维度**从未被填过**。`task` 亦 228/517 = **44.1% NULL**。）

### 3.3 「最近没记录」的成因（先问今天是什么日子）

命令：`python -c "...TradingCalendar().is_trading_day(...)"`（真实日历，`is_fallback=False`，缓存 8,797 个交易日，1990-12-19…2026-12-31）：

```
2026-09-29 Tue trading=True
2026-09-30 Wed trading=True      ← 最后一个交易日
2026-10-01 Thu trading=False
2026-10-02 Fri trading=False
2026-10-03 Sat / 10-04 Sun trading=False
2026-10-05 Mon trading=False     ← 今天
prev_trading_day(2026-10-05) = 2026-09-30
```

⇒ 2026-10-01 起是**国庆假期（非交易日）**，今天 10-05 周一**休市**。
台账最后一条 2026-10-02 20:01（假期内 2 条，均为空响应）之后无记录，
**与「节假日流水线不跑」一致，不是通路坏了**。`llm_calls` 只覆盖 8 个日期（2026-09-22 起建表）。

---

## 4. 降级 / 兜底路径 + 静默失败

### 4.1 传输层（`llm_client.py::_completion`，:489-557）

- 重试：`_DEFAULT_RETRIES = 3`（:387），退避 `_BACKOFF_BASE=1.0` ×2（1s,2s）。
- `timeout`：构造默认 **60s**（:398）。
- 分类：`Timeout`⇒重试；`HTTPError` 里 **4xx（除 429）立即 `raise RuntimeError` 不重试**；
  `429`/`ConnectionError`/`RequestException`⇒重试；`empty choices`（KeyError/IndexError）⇒立即 raise。
- 耗尽后：`_record_llm_call(ok=False)` 再 `raise RuntimeError`。
- **空响应（HTTP 200、content="")**：`_completion` **不报错**，照常返回；
  `chat()` 原样返回 `""`（`body["choices"][0]["message"]["content"]`，:621）⇒ **由调用方各自兜**。

### 4.2 静默失败点（失败与正常不可区分）

| 位置 | 形态 | 后果 |
|---|---|---|
| `deep_thinker.py` `_generate_skeptic_arguments` | `except Exception: pass` | LLM 反对理由**静默丢弃**，退成默认 `default_caution`；无日志 |
| `briefing.py` `generate_midday_briefing` | `except Exception: pass` | 静默落 data-only 兜底（正文项）|
| `memory.py` `consolidate_weekly` | `except Exception: pass` | 周总结 LLM 失败**无日志**，退成 key_lessons 拼接 |
| `_record_llm_call`（成功分支）usage 解析 | `except Exception: pass`（:516）| `last_usage` 可能滞留旧值 ⇒ 成本/延迟统计偏差 |
| `_record_llm_call` 整体 | 失败只 `print(stderr)`，**绝不抛** | 台账是**下界**（自身 docstring 承认）|
| `get_cost` 查不到价 | 返回 `0.0`；云端**会 warning**，本地**静默** | 云端键名漂移 ⇒ **静默零成本**（有守卫见 §Q5）|
| `_ensure_dotenv_loaded` | 加载失败只 `warning` | 无 key 仍照跑（不 fail-closed）|
| `require_off_peak` | **只 warn、不阻断** | 高峰期 ×2 成本无人挡（设计如此）|

**degenerate response（U8）实测**（跑 `scripts/degenerate_llm_response_report.py`）：

```
llm_calls 行数 = 517   ← 【下界断言通过】
判据甲门槛 = response_chars < 20
   `response_chars < 20` 的 = 72 / 517（13.9%）
   `empty_content` 标记为真的 = 7
   按 finish_reason：{'length': 7, 'stop': 54, '(none)': 11}
```

- 判据乙（与前 N 次同 task 的**正文**重复率）**做不了** —— `llm_calls` **不存正文**（这正是该脚本要报的缺口）。
- ⚠ 72/517 的分布要小心解读：其中 70 条 `task=None`（多为 ollama/evals），
  **未必**都代表生产退化；口径是「本表 517 行」，不是「系统的空响应率」。

---

## 5. 消费者（谁 import / 传什么 / 失败时上层怎样）

### 5.1 `llm_client` 的 import 者

`grep -rn "llm_client" --include=*.py src/ scripts/ tests/`（去定义处）主要命中：

- `src/agent/announcement_parser.py:206`（`LLMClient(route_model("announcement_parser"), task=...)`）
- `src/agent/factor_generator.py:507`（`route_model("factor_generator")`, task=...）
- `src/agent/factor_researcher.py:545`（`route_model("factor_researcher")`, task=...）
- `src/agent/orchestrator.py`（`self.llm`：config provider；`_task_llm(task)`：route_model）
- `src/agent/memory.py:28`（只 import `_simple_embed`；`reflect`/`consolidate_weekly` 收**注入**的 llm_client）
- `src/cli/agent_commands.py:24`（`LLMClient()`，无 task=）
- `src/cli/app.py:203/224`（`LLMClient(provider="deepseek")`）
- `src/web_server.py:2218/2226/2605`（`_get_llm()` = `LLMClient(provider="deepseek")`；
  调度事件里是 `route_model("briefing")`, task="briefing"）
- `src/data/news/sentiment.py`（收注入 llm_client，`chat(..., max_tokens=200)`，**无 task=**）
- `src/agent/llm_router.py:29`（只 import `is_deepseek_peak` / `_ensure_dotenv_loaded`）

### 5.2 `llm_router` 的 import 者

`route_model` / `require_off_peak` 的消费者：`announcement_parser`、`factor_generator`、
`factor_researcher`、`orchestrator`（`_task_llm` + `require_off_peak("weekly_summary"/"reflector")`）、
`web_server`（briefing 路由 + `require_off_peak`）。

### 5.3 传参现状

- **无一处**传 `account=`（故台账 account 恒 NULL）。
- 构造期带 `task=` 的 6 处；**按次 `.chat(task=…)` 的白名单缺口 22 条**已由守卫
  `tests/test_llm_chat_call_sites_pass_task.py::ALLOW` 逐条登记为「A 待修」待办
  （含 `orchestrator._run_tool_loop`（第二个入口 `chat_with_tools`）、`briefing.*`、
  `strategist._generate_reasoning`、`deep_thinker`、`reflector`、`sentiment.analyze_sentiment_llm` 等）。

### 5.4 失败时上层行为

| 消费者 | 失败处理 | 可见性 |
|---|---|---|
| `BriefingGenerator.generate*` | 落 **data-only** 兜底；`logger.error` | 可见（有日志）|
| `Strategist._generate_reasoning` | `except` → 返回 `""` → `reasoning or _default_reasoning(...)` | `logger.warning` |
| `DeepThinker._generate_skeptic_arguments` | `except: pass` → 默认反对理由 | **静默** |
| `Memory.consolidate_weekly` | `except: pass` → key_lessons 拼接 | **静默** |
| `sentiment.analyze_sentiment_llm` | `except` → `analyze_sentiment_rule` | `logger.warning` |
| `factor_researcher.propose` | **无 try**（只捕 `JSONDecodeError`）⇒ 异常**上抛** | 依赖调用方 |
| `factor_generator` | 见其调用方（未逐层核）| 未核 |
| `orchestrator` 阶段 | `_stage_think` 等（未逐层核异常隔离）| 未核 |

### 5.5 一处**潜在陷阱**（当前不触发）

`route_model("fact_checker")` / `route_model("classify_extract")` 返回 **`"rule"`**，
而 `"rule"` **不是** `PROVIDERS` 的键 ⇒ 若有人写 `LLMClient(provider=route_model("fact_checker"))`
会在构造时抛 `ValueError: Unknown provider 'rule'`。当前 5 个字面量调用点无一是 T0 任务 ⇒ 不触发。

---

## 6. 未核 / 查不到（不写成「不存在」）

1. **203 条 ollama 台账行的直接归属未核。** 依据是「唯一构造通路 = `evals/run.py --providers ollama`」+
   日期/`task=NULL` 形状**推断**；未找到 evals 的运行日志把两者对上。挡住它的是：没有 evals 执行日志。
2. **旧别名 `deepseek-v4-flash` 官方是否仍接受未核**（代码注释称「仍被接受」，本笔未发真请求）。
3. **`llm_calls` 是否覆盖「所有」LLM 调用未核**（`degenerate_llm_response_report.py` 自己声明未核；
   且存在**第二条**台账 `llm_call_log` 与不同写法，说明「LLM 调用」至少有两个落点）。
4. **`QWEN_API_KEY` 的值是不是一个合法的 DashScope key 未核**（未读值；且当前无代码消费它）。
5. **`.env` 与 `.env.local` 字节相同（`cmp -s` 返回一致）**：源码注释（`llm_client.py:139-162`）
   声称「`.env` 是 **tracked 空壳**、真凭据在 `.env.local`」；实测
   `git ls-files .env .env.local` → **两者都未被跟踪**（`git check-ignore` 命中 `.gitignore:61-62`），
   且 `.env` **本身含真值**（`DEEPSEEK_API_KEY` 等非空）。⇒ 「空壳让缺 key 立刻可见」这条**保护当前不生效**；
   之所以**尚未**外泄，只因为它被 gitignore 挡住 —— **不是**因为它是空壳。⚠ 是否曾 tracked、是否曾进过历史，本笔**未核**。
6. **桌面/计划任务是否还在跑、是否会产生新 LLM 调用未核**（本笔在假期内做，未观察到新写入）。
7. **端点的逐行归属**：台账不存 base_url，第 1.5 节的端点是**由常量推导**，非逐行记录。
8. **`require_off_peak` 是否真在某条产线路径被调用** —— 代码 `grep` 命中
   `orchestrator.py`(weekly_summary/reflector) 与 `web_server.py`(weekly_summary/learning_officer)，
   但**未验证这些分支在调度下真的执行**（假期内无法现场观察）。

---

## 附录 A — 本笔用到的可复跑命令

```bash
# 路由解析（权威 CLI）
python -X utf8 -m src.agent.llm_router

# 台账（库，不读日志）
python - <<'PY'
import sqlite3
c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True)
for r in c.execute("SELECT provider,model,COUNT(*),SUM(ok),SUM(empty_content) FROM llm_calls GROUP BY provider,model"): print(r)
PY

# degenerate response
python -X utf8 scripts/degenerate_llm_response_report.py

# 本地服务是否在跑（两条独立通路）
curl -s -m 5 -o /dev/null -w "%{http_code} rc=%{exitcode}\n" http://localhost:11434/api/tags
netstat -ano | grep 11434

# 日历 / 交易日
python -c "import sys;sys.path.insert(0,'.');from src.utils.calendar import get_calendar;from datetime import date;print(get_calendar().is_trading_day(date(2026,10,5)))"
```
