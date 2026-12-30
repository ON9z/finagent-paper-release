# 侦察 · 本地模型（训练/推理）现状 + 可执行训练规划

只读侦察报告 · 2026-09-24 · 侦察员（不写文件、不启训练、不 git 写）

> 本页是**唯一**被写的文件。所有数字现测，⛔ 无转述。凡**推断**处已显式标「推断/未核」。
> 读法：① 判因 → ② 逐项（文件:行号 + 何时用什么命令读） → ③ 证据 → ④ 未核清单 → ⑤ 我认为 lead 判断有错的地方 → ⑥ 规划。

---

## ① 判因（一句话）

**这台机器训得动 3B 级 QLoRA；但本项目当前**五个候选里没有一个是"缺模型能力"** ——
缺的是①标签/真值 ②数据量 ③一条**可测**的 held-out。
⇒ 本地模型的正确下一步不是「训一个」，是「**先把可测性补齐，再把唯一例外（格式层）下沉本地**」。**

三条支撑：
1. **能力在**：`src/ml/` 6 个模块 + torch 2.6.0+cu124 + CUDA 可用（cap 8,9 / 8.59GB / bf16=True）+ 盘上 3 个 `.pt`。⛔ 「项目不训练模型」是假前提（08-30 关的是**方向预测这个用途**）。
2. **已装好的本地 LLM 没接线**：`qwen2.5-3b-instruct`(Q4_K_M) 在 ollama 里、服务在跑、**但 `route_model()` 永不返回 `ollama`** ⇒ 生产零调用。这是 `work-style-wired-but-never-seen` 型资产。
3. **候选 ④ 的瓶颈已被实测排除在"格式层"之外**：11 条 LLM 生成因子里，`reject_stage` = backtest 8 / future_function 1 / output_contract 1 / sandbox_runtime 1 ⇒ **0 条死于"不会写代码"**。⇒ 训一个"会写因子表达式"的模型 = 对着不存在的瓶颈训练。

---

## ② 逐项现状

### A. `src/ml/`（2026-09-24 02:2x，`ls -la src/ml/` + `head -c 1500` 逐个读顶部 docstring）

| 文件 | 大小/mtime | 训什么 / 入口 |
|---|---|---|
| `src/ml/trainer.py` | 81,495 B · 08-29 14:01 | 日线 LSTM（2层，含注意力）+ 分钟模型；`python -m src.ml.trainer --daily/--minute` |
| `src/ml/predictor.py` | 16,052 B · 09-03 23:40 | 推理接线。**日线与分钟双下线**：`MINUTE_MODEL_ENABLED = False`（`src/ml/predictor.py:26` 附近），日线同段注释写明 09-03 下线 |
| `src/ml/data_pipeline.py` | 8,531 B · 08-08 | 建 `{data_dir}/ml_training.db`，`HISTORY_DAYS = 750`，`BATCH_SIZE = 20` |
| `src/ml/evaluation.py` | 4,115 B · 08-28 | 反「裸准确率骗人」：`baseline_accuracy` / `balanced_metrics`（acc·baseline·edge·balanced_acc·mcc·auc） |
| `src/ml/backtest.py` | 9,461 B · 08-28 | 纸面回测：rank IC / 十分位 / top-K 含 A 股成本（佣金万2.5、印花税万5、滑点万10、T+1） |
| `src/ml/minute_collector.py` | 19,375 B · 09-21 13:03 | 分钟 bar 采集（`<EXCLUDED_DATA_ROOT>\minute_bars.db`） |

- **训练脚本**：`scripts/train_all.py`、`scripts/train_minute_v2.py`（`ls scripts/ | grep -iE "train|retrain|weekend"`）。**无** `retrain_models.py`（记忆 `finagent-model-retrain-reminder` 引用的那个脚本 → **未核**，见 ④）。
- **技能自述边界**（`.claude/skills/ml-training.md:9`，我**先读了它自己的声明**）：`⛔ 方向预测已证伪关闭（截至 2026-08-30）… 本技能仅供维护已有代码 / 读懂历史结论 / 避免重做。要挖新 alpha，走 /factor-researcher，不是换模型重训。`

### A2. 盘上权重（`ls -la data/models/`、`ls -la /d/FinAgentData/models/`、`cat` 两份 meta）

| 权重 | 字节 | mtime |
|---|---|---|
| `data/models/ml_model_v4.pt` | 1,424,944 | 2026-08-10 22:36 |
| `data/models/ml_model_v4.meta.json` | 162 | 08-10 22:36 → `{type: daily_LSTM, samples: 32222, stocks: 200, features: 27, train_acc: 0.578, test_acc: 0.543, trained_at: 2026-08-10}` |
| `/d/FinAgentData/models/ml_model_real.pt` | 283,658 | 2026-09-01 18:13 |
| `/d/FinAgentData/models/ml_model_minute.pt` | 242,724 | **2026-09-19 13:52**（最新一次训练痕迹） |
| 备份 | 12 个 `.bak_*`（leaky_20260828 / 20260823 / 0929 / 0905 / 0912 / 0919 / ab_20260827 / abs_target_20260828） | 08-20 ~ 09-19 |

⇒ **训练记录/指标**：有（`*.meta.json` + `data/models/ml_model_v4_meta.json` 里 27 维 `feature_cols` / `feature_means` / `feature_stds`）。**未核**：`ml_model_real.meta.json`(3,828 B) 与 `ml_model_minute.meta.json`(1,146 B) 的**内容我没读**（见 ④-5）。

### A3. ollama（`curl -s http://localhost:11434/api/tags`、`netstat -ano | grep 11434`、`/d/ollama_dist/ollama/ollama.exe list`）

- `qwen2.5-3b-instruct:latest` · 3.4B · **Q4_K_M** · 2,104,932,900 B · modified **2026-09-22T01:57:30+08:00** · `capabilities: ["tools","completion"]` · `context_length 32768`
- 服务**在跑**：`127.0.0.1:11434 LISTENING pid 11528`
- GGUF 原件：`/d/ollama_dist/models/qwen2.5-3b-instruct-q4_k_m.gguf` = 2,104,932,768 B；`Modelfile.qwen25-3b` 只有 `FROM <gguf>` + `PARAMETER num_ctx 4096`
- `/d/ollama_dist/` 另有 `ollama-windows-amd64.zip` 1.46 GB、`server.log` 69,558 B、`server.log.err` 5,114,048 B
- `~/.ollama/models/blobs/`：3 个 blob（2,104,932,768 / 17 B / 115 B）；manifest 仅 1 个：`manifests/registry.ollama.ai/library/qwen2.5-3b-instruct/latest`

### A4. 其他本地模型资产

| 资产 | 状态（现测） |
|---|---|
| **GGUF** | 1 个：`/d/ollama_dist/models/qwen2.5-3b-instruct-q4_k_m.gguf`（2.10 GB） |
| **llama.cpp** | `ls -d {C:,D:}/llama.cpp` → **No such file**（三个路径全无） |
| **HF 缓存** | `~/.cache/huggingface/hub/`：`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` = **458 MB**（08-21 下）；`NeoQuasar/Kronos-Tokenizer-base` 与 `NeoQuasar/Kronos-small` **各 1.0 K**（08-31） |
| **模型框架** | torch 2.6.0+cu124 · transformers 5.15.1 · sentence_transformers 6.0.0 · sklearn 1.9.0 · pyarrow 25.0.1 · pandas 3.0.5 · numpy 1.26.4 · openai 2.48.0 |
| **微调栈（缺）** | ⛔ `peft` · `trl` · `bitsandbytes` · `datasets` · `accelerate` **全部 ModuleNotFoundError**（`importlib` 实测） · 亦缺 `lightgbm`/`xgboost` |

### A5. 算力（`nvidia-smi`、`wmic`、`torch.cuda.*`、`df -h`）

- GPU：**RTX 4060 Laptop**，torch 报 **8.59 GB**，CC **(8,9)**，`bf16_supported=True`，驱动 596.21 / CUDA 13.2；**当前已占用 1,602 MiB**（explorer + msedgewebview2）⇒ 实可用 ≈ 6.5–7 GB
- CPU/RAM：Ryzen 9 7945HX **16 核 / 32 逻辑核** · **16,844,877,824 B = 15.7 GiB**
- 磁盘：C: 87 G 可用 · **D: 431 G 可用**

### B. 「LLM + 因子」这条线的接口

**B1. 本地 3B 还在，且**没有**任何生产路径调它**（`grep -rn "ollama" --include=*.py src/ scripts/`）

- 唯一提到 `ollama` 的**代码**是 provider 表：`src/agent/llm_client.py:61-72`，`model: "qwen2.5-3b-instruct"`，注释写明「model 名必须与 `ollama list` 实名一致，否则 L2 运行时会 404」
- `src/agent/llm_client.py:397` `if self.api_key is None and provider != "ollama"` ⇒ ollama 被特判豁免凭据
- **`src/agent/llm_router.py` 的 `TASK_TIERS` 里没有任何 `ollama`/本地条目**（provider 只有 `deepseek` / `qwen` / `rule` 三种）⇒ **`route_model()` 永不返回 `ollama`**
- `src/agent/announcement_parser.py:9-11` **自己声明不用它**：「格式辅助 = 本地 `qwen2.5-3b-instruct` —— L2 实测『格式类胜任、语义类掉』⇒ **本模块不用它**」

**B2. L0 / L1 / L2 的代码与记录（全部在 `evals/`，不在别处）**

- `evals/tasks.jsonl`：**实测 32 条**（`json` 逐行解析计数；分布 `tc 10 · ex 8 · cl 8 · fm 6`）
- `evals/run.py`：26,845 B · 09-23 12:57；支持 `--replay`（离线）与 `--live --providers ...`；退出码 0/1/2
- `evals/replays/known_good.jsonl`(2,705 B) · `known_bad.jsonl`(3,621 B)
- **本地 3B 的实测记录在 `logs/tmp/l2_local2.txt`（53 行）**，不在任何 `.md` 里：

```
provider=ollama model=qwen2.5-3b-instruct
tool_call 7/10 · extract 6/8 · classify 5/8 · format 5/6 · 合计 23/32 (72%)
时刻 2026-09-22 02:00:32 · 总耗时 11s · 均 0.35s/次 · 输入 8265 tok · 输出 762 tok · 成本 0.0000
```

  - 对照：`logs/tmp/l1_live.txt`（88 行）`deepseek-v4-flash` **31/32 (97%)**、`deepseek-reasoner` **31/32 (97%)**；两家的**唯一失败项同为 `tc-07`**
  - ⚠ 本地 3B 的 9 条失败里，`tc-04`(名字 vs 数字码)、`tc-07`(工具歧义)、`tc-08`(把 schema 的 `*` 抄进键名) 已在 `docs/decision-llm-distillation-20260919.md` 里被判为**「我的题/prompt」**；`ex-04 ex-06 cl-01 cl-04 cl-07 fm-05`(6 条) 判为**模型能力**；lead 自己又下调为 **真实语义残差 2/32**（总账 `:733-737`）

**B3. 重启条件的原文出处**（lead 要的）

- **判据原文**：`docs/backlog-master-20260917.md:747`（**注意行号已变** —— 记忆与总账别处写 `:556-600`，那是**改版前的旧行号**；该文件现 4,348 行，且 `git status` 显示它是 modified）
  > `P3 | 格式/结构化 24 题上，任何 SFT/LoRA 本地模型**不会比「few-shot + 类型正确 schema」的 22/24 高出 ≥6 题** | ≥6 题 ⇒ 基座 3B 有可被语料修正的偏差 ⇒ **蒸馏重启**。⚠ 判据必须写 ≥6 题（噪声带宽就是 6 题），写成「≥2 题算成功」= 自欺`
- **裁决本体**：`docs/backlog-master-20260917.md:708-731`（`C1 蒸馏前提三条判据` / `C2 注定无效五条` / `C3 约束解码陷阱` / `C4 上界结论`），其中 C4：`格式层上界 ≈ 2 题；语义层不可蒸馏`
- **回流页**：`docs/decision-llm-distillation-20260919.md:18-21`（状态更新段）+ `:125`（L3 已改判「不做」）
- **过期的那条腿**：`docs/backlog-master-20260917.md:208`（总账 A40，状态 **⏳ 待裁**）

### C. 与规划相关的数据体量（现测）

| 表 / 语料 | 量 | 库 |
|---|---|---|
| `apocdata_announcements` | **1,086** 行；其中 `parsed_chars IS NOT NULL` = **75** | `<EXCLUDED_DATA_ROOT>\database\market_data.db` |
| `stock_daily` | 11,601,817 | 同上 |
| `stock_daily_qfq` | 11,446,928 | 同上 |
| `money_flow_daily` | 11,350,946 | 同上 |
| `llm_call_log` | **18** 行；列 = `id,date,account,llm_tier,thinking_reasoning,reasoning,recommendations_json,executed_json,created_at` ⇒ **无 prompt / 无原始回复** | 同上 |
| `agent_memories` | **640** 行，**640/640 有 embedding**（categories: market_observation 298 · lesson_learned 137 · pattern_recognition 86 · trade_decision 84 · general 30 · reflection 5） | `agent_memory.db`（⚠ market_data.db 里的同名表 = **0 行**，是遗留空表） |
| `minute_bars` | 17,434,479 | `minute_bars.db` |
| `minute_bars_hist` | 1,517,184 | 同上 |
| `futures_minute` | 56,632,579 | 同上 |
| `docs/` | 5.4 MB / 143 个 `.md` | 仓库 |
| 记忆库 | 2.3 MB / **379** 个 `.md` | `~/.claude/projects/C--Users-<USER>/memory/` |
| 会话记录 | **786 MB / 178 个 `.jsonl`** | `~/.claude/projects/` |

### D. 因子生成线（候选 ④ 的现状）

- `src/agent/factor_generator.py`（27,143 B · **09-24 01:29**，git status 显示 modified）：`LLM 写因子代码 → subprocess 沙箱(timeout 120s) → AST 黑名单未来函数检测 → 新颖性三档(|spearman| ≥0.95 硬拦 / 0.80-0.95 灰区) → FactorBacktester 全套闸门(PBO/permutation/DSR/覆盖/缺失机制) → 人审`
- LLM 调用点 `src/agent/factor_generator.py:322-323`：`LLMClient(provider=route_model("factor_generator"), task="factor_generator")`，`max_tokens=16000`
- 产物 `generated_factors/`：`generation_audit.jsonl` **11 行**（全部 `status=rejected`，`survived/` = **0 个**，`rejected/` = 11 个）；另有 `df.parquet` **882,879,175 B**(09-12 22:37)
- **`reject_stage` 分布（实测 Counter）**：`backtest 8 · future_function 1 · output_contract 1 · sandbox_runtime 1`

### E. 工具调用面（候选 ⑤ 的现状）

- `src/agent/tools/registry.py` + 5 个 provider 模块；`get_tool_registry().schemas()` 实测 **n_tools = 13**：
  `query_market_data, query_index_data, get_portfolio_status, get_portfolio_history, search_news, get_recent_news, get_latest_policies, search_iwencai, query_iwencai_stocks, get_stock_industry, get_related_stocks, get_industry_stocks, get_industry_distribution`
- 调用回路 `src/agent/orchestrator.py:1041` `_run_tool_loop(system, user_prompt, tools, max_rounds=3, max_tool_calls=6)`；`chat_with_tools` 定义在 `src/agent/llm_client.py:559`
- ollama 报 `capabilities: ["tools"]` ⇒ 本地 3B **原生支持 function-calling**

---

## ③ 证据（关键几条，可复现）

1. **CUDA 真的可用**（不是「装了 torch」）：
   `torch.cuda.is_available()=True · NVIDIA GeForce RTX 4060 Laptop GPU · cap (8,9) · 8.59 GB · bf16 True`
2. **微调栈缺失**（一字不差）：`peft MISSING ModuleNotFoundError` / `trl MISSING` / `bitsandbytes MISSING` / `datasets MISSING` / `accelerate MISSING`
3. **本地 3B 在生产零调用**：`grep -rn "ollama" --include=*.py src/ scripts/` 命中的**全部**是 `llm_client.py` 的 provider 表与注释、以及两个 `scripts/_*.py` 的注释 → 无调用点；`llm_router.TASK_TIERS` 的 provider 集合 = `{deepseek, qwen, rule}`
4. **`route_model` 的一处未登记任务**：`factor_generator.py:323` 调 `route_model("factor_generator")`，但 `llm_router.py` 的 `TASK_TIERS` 里**没有 `factor_generator`** ⇒ 落 `DEFAULT_TIER`。⚠ 讽刺点：`llm_router.py:56-59` 的注释**正在**骂这种写法（「靠默认值得到正确行为是本项目记过的一类病」）
5. **`evals/run.py` 的旧文案已被修，但旧日志仍留着**：`logs/tmp/l1_live.txt` 尾部仍印「③ 本结论只在 DeepSeek 系内部成立，未回答『蒸馏小模型够不够格』」，而 `evals/run.py:400` 已改成「…已过期（2026-09-23 订正）」。⇒ 代码对了，**存档是旧的**（读存档的人会被误导）
6. **因子生成 0/11 死于格式**：`reject_stage` 分布见 ②D。8 条死于回测=FAIL，1 条未来函数（`t<2025-02-11 有 8774215 个值有未来数据`），1 条 NaN 占比 100%，1 条沙箱超时 >120s

---

## ④ 未核清单（**先读这里再引用本页**）

| # | 未核的事 | 为什么没核 |
|---|---|---|
| 1 | **训练吞吐/时长** | ⛔ 本任务禁止启训练。所有「N 小时」都是**推断**（按 3B QLoRA 经验值），**不是实测** |
| 2 | 装微调栈**能不能装上** | CN 网络 + `peft/trl/bitsandbytes` 需从 PyPI/镜像装；记忆 `env-model-download-cn` 有 winget/ollama 卡死先例。未试装 |
| 3 | `NeoQuasar/Kronos-*` 是否真无权重 | 只测到目录各 **1.0 K**；**未逐文件核**（推断=只有 refs） |
| 4 | `~/.ollama/models/blobs` 三个 blob 的 sha256 与 manifest 是否自洽 | 只看了字节数 |
| 5 | `ml_model_real.meta.json`(3,828 B) / `ml_model_minute.meta.json`(1,146 B) 的**内容** | 未读 ⇒ **不知道 09-19 那次重训的诚实指标**（是否仍 0.574/0.588 那一族） |
| 6 | 09-19 之后是否又自动重训过（`weekend_pipeline` / `FinAgent_Weekend` 周六 09:00） | 只看了 `.pt` mtime；**未查任务历史与失败记录** |
| 7 | ollama 服务是否自启/常驻 | 只测到 `LISTENING`（pid 11528）；未查服务注册 |
| 8 | 786 MB 转录的**真实 token 量** | 只测字节。任何「够不够训」的判断因此是**推断** |
| 9 | `src/agent/factor_researcher.py`(55,225 B) 里的因子生成/证伪回路全貌 | 只读了 `factor_generator.py`；55 KB 那个**未读全** |
| 10 | `scripts/retrain_models.py` 是否存在 | `ls scripts/ \| grep -iE "train\|retrain"` 只返回 `train_all.py`/`train_minute_v2.py`；记忆引用的 `retrain_models.py` **未找到**（可能已删/改名 ⇒ 记忆过期） |
| 11 | evals 32 题的工具名与 registry 13 个工具的**逐条对应** | 未逐条核 |
| 12 | 「22/24 / 24 题」的**24** 是怎么来的 | 32 题里 `tc+ex+fm = 24`（**我的推断**，与 P3 的「格式/结构化 24 题」自洽），但**总账没写这个分解** ⇒ 未证 |
| 13 | 谁在依赖「本地 3B 没接线」这个现状 | 见 ⑤-5，未普查（`work-style-selfheal-needs-target` 同族风险） |

---

## ⑤ 我认为 lead 判断有错 / 不精确的地方

1. **「L2 的路由代码还没写」—— 不精确。** `src/agent/llm_router.py` **存在**（Track E，`docs/token-routing.md`），是云↔云三档（T2 deepseek / T1 qwen-turbo / T0 rule）。缺的**只是**指向 ollama 的那一档。⇒ 实施 L2 应**扩展 `llm_router.py`**（加 `TASK_TIERS` 条目 + `route_model` 的本地分支），**不是新建文件**。若不说明，下一个人会写出第二个 router。（这正是您「先搜 `src/`」那条判据的正面用例 —— 我搜了。）
2. **候选 ④ 的定位需要加一条实测**：您写「走既有审判台验证，⛔ 不是训一个预测涨跌的模型」—— 方向对，但**实测显示瓶颈不在"生成"这一侧**（0/11 死于格式）。⇒ 「训一个更会写因子的模型」在**任何**数据量下都不会提高存活率。建议 ④ 的结论是「**先扩种子 + 先归因失败，再谈训练**」，而不是「值得训、只是数据少」。
3. **「这台机器训不训得动」不是一个 yes/no**：8.59 GB（实可用 ~6.5-7 GB，桌面已占 1.6 GB）下 ⇒ **3B QLoRA ✅ · 3B 全参 ⛔（需 ~24 GB）· 7B QLoRA ⚠ 边界/高风险**。规划里我按三档写。
4. **您说「那条腿已过期」不假，但请别把它读成「裁决松动了」**：我复核了 C1/C2/C4，**② 格式层上界 ≈2 题 · ③ 无 verified 标签 · ④ 无语义真值 三条独立成立**，且我新发现第五条同向证据（④线 0/11 死于格式）。⇒ **A40 的处置应该是「加注」，不是重开。**
5. **一个您没列、但按本项目的病种该列的风险**：本地 3B 是「**装好了、量过了、没接线**」的现状。一旦给它接线（L2），就**多了一条无人依赖的隐性路径的反面** —— 现在是"有资产无人用"，接线后若失败会**静默回退**（`llm_router.route_model` 的回退是 `provider=="qwen" and not key → deepseek`，**没有 ollama 的失败回退**）。⇒ 接线时必须同时写：**本地超时/404/非法 JSON 的显式回退 + 可观测计数**，否则就是给系统加第二个静默失败源。
6. **⚠ 行号漂移的提醒**：记忆与总账多处引「`:556-600`」，那是**改版前**的行号；现文件 4,348 行，C1-C4 在 **`:708-731`**、P3 在 **`:747`**、A40 在 **`:208`**。⇒ 凡引用必须**当场 grep 定位**，别抄旧行号（`work-style-read-artifact-own-rules` 同族）。

---

## ⑥ 规划（分档：目标 · 数据 · 算力 · 成功判据 · 失败意味着什么）

> ⛔ **本规划不含任何"再训一遍方向预测/技术量价"的档** —— 那是 `.claude/skills/ml-training.md` 自己声明已关闭的方向（日线 GBDT AUC 0.496 · 日线 LSTM 0.503 · 分钟=永远猜跌基线 · 估值因子 +0.0025 · 横截面 rank 0.516）。

### 第 0 档 —— **不是训练，是补齐"可测性"**（前置，先做）
| 项 | 内容 | 成本 |
|---|---|---|
| 0a | **扩 evals 到 ≥100 题并切 held-out**（现 32 题、噪声带宽 **6 题**）⇒ 否则 P3 那条判据**在数学上不可执行** | 人力，半天~1 天 |
| 0b | **公告解析覆盖率 75/1086 → ≥1000**：把 `announcement_parser.py` 的 `DAILY_PARSE_MAX=60` 提高（**成本实测级**：1086 篇 × ~3.5k tok ≈ **4 CNY 量级**） | 1 次批跑 + 数小时 |
| 0c | **给 `llm_call_log` 加 prompt/原始回复持久化** —— 没有它，「LLM 错」永远无法成为标签（C1 第 1 条判据） | 改 schema + 写者，半天 |
| 0d | **实施 L2 路由**（格式层下沉本地）：`llm_router.py` 加 ollama 档 + `route_model` 分支 + **显式失败回退**（见 ⑤-5） | 半天 |
| **成功判据** | 0a: `python evals/run.py --live --providers ollama deepseek` 能产出 **≥100 题**的三元组；0d: 生产日志出现 `provider=ollama` 且格式层调用**零失败**（有回退计数） |
| **失败意味着什么** | 0a 做不出来 ⇒ **任何训练都无法证明其价值** ⇒ 应停在此档，不做第 1/2 档 |

### 第 1 档 —— **值得训**：本地 3B 的 QLoRA，**只对格式层**（对应候选 ①/⑤）
- **目标**：把「格式/结构化」这一族的活从 DeepSeek 下沉到本地，**离线可用 + GPU 已闲置**（⚠ **不是为省钱** —— C2 已算过：32 次 = 0.0136 CNY，年化几十元，收益上界低于人力）
- **数据**：`evals/` 扩充后的 format/extract/tool_call 族（种子 few-shot）；工具调用可增广自 13 工具 × 参数组合（合成）；公告**结构层**（`summary` 键/类型），**不含**语义判断
- **算力（推断，未测）**：3B QLoRA 4-bit r=16 seq2048 bs4 ga8 ≈ 4-5 GB 显存 ⇒ **8.59 GB 内可行**（需桌面让出 1.6 GB）；10k 样本 × 2048 tok / 3 epoch ≈ **6–12 h** ⇒ 排**周末/夜间**（`FinAgent_Weekend` 周六 09:00 已有；⚠ `finagent-restart-window-unbounded`：工作日 15:05-16:00 **无干净窗口**）；⚠ **必须脱离会话跑**（`finagent-bg-task-kill-gotcha`：非 OOM 会被 harness 守卫杀）
- **前置**：先装 `peft / trl / bitsandbytes / datasets / accelerate`（现**全缺**，见 ④-2）
- **成功判据（照抄 P3，不许放松）**：held-out ≥100 题上**比「few-shot + 类型正确 schema」基线高 ≥6 题**（6 题 = 噪声带宽）；**且**必须**同时**加「输出长度 / 重复率」判据（C3：约束解码对语义退化**完全失明**，`tc-01` 曾重复到 3982 字符而**每段语法合法、3/3 复现**）
- **失败意味着什么**：基座 3B 的偏差**不可被语料修正** ⇒ 蒸馏线**终局关闭**（A40 一并结案），只保留 0d 的**纯路由**（无 SFT）。**这是一个干净的、可接受的结论** —— 而且它比"不做"更强，因为它是**测出来的**

### 第 2 档 —— **可训、但收益上界低**：embedding / 语义检索（候选 ③）
- **现状（已接线，别忽略）**：`src/agent/memory.py:101-138` 用现成 `paraphrase-multilingual-MiniLM-L12-v2`（458 MB，已在盘），`agent_memories` **640/640 条有 embedding** ⇒ **换模型 = 全量重算 640 条 + 兼容性风险**
- **目标**：记忆库(640)+docs(143)+**转录(786 MB/178 jsonl)** 的语义检索 recall@k 提升
- **数据**：语料量**够**；⛔ **但相关性标签不存在** ⇒ 必须先**人工建 ~50 条 query→target 金标**（这是本档的真正成本，约半天）
- **算力**：MiniLM-L12（118 M）**全参微调** ≈ 2-4 GB ⇒ 8 GB 充裕；**推断** 30–90 min/epoch；对比学习 50k 对 ≈ 1–3 h
- **成功判据**：**同一份金标**上 held-out recall@5 显著优于现成模型（双向：既报"新模型更好"，也必须报它**在哪些 query 上更差**）
- **失败意味着什么**：现成 MiniLM 够用 ⇒ 不做，并把"为什么不做"落盘（否则下一个人重做一遍）

### 第 3 档 —— **明确不训**（各写明为什么）
| 候选 | 判决 | 判据（本报告实测） |
|---|---|---|
| ① 蒸馏替代语义（L3） | ⛔ **不训** | C4：格式层上界 ≈2 题、语义层不可蒸馏；且 ⑤-4 新增第五同向证据 |
| ② 公告语义解析模型 | ⛔ **不训** | 瓶颈是**覆盖率 75/1086**不是模型（②C）；语义**无 ground truth**（`llm_call_log` 18 行、**无 prompt/无回复**）；且用户 09-22 已定调「语义主体=DeepSeek」 |
| ④ 因子表达式生成模型 | ⛔ **本档不训** | **实测 0/11 死于格式**（`reject_stage`: backtest 8 / future_function 1 / output_contract 1 / sandbox_runtime 1）⇒ 训练对着不存在的瓶颈；且种子仅 **11 条生成 + 49 条 factor_library**，远低于 QLoRA 量级 |
| ⑤ 工具调用微调 | ⛔ **不训微调，改做路由** | 本地 3B 已 **7/10**，且 3 条失败**全部**归因于题/prompt（lead 已判）⇒ **零训练**即可下沉；种子 32 条不足以微调 |
| ⛔ 日频/分钟方向预测、技术量价 | ⛔ **永不再训** | `.claude/skills/ml-training.md:9` 自身声明 + 定论表 |

---

## 附：一页纸行动序（按「先补前提、再动 GPU」）

1. **0c**（`llm_call_log` 加 prompt/回复）—— 最小改动、解锁所有后续标签
2. **0b**（公告解析 75→1000，≈4 CNY）—— 顺手把 ② 的前提补上
3. **0d**（L2 路由 + 显式回退）—— **不需要训练**，收益立刻可见（离线/GPU 闲置）
4. **0a**（evals ≥100 题 + held-out）—— P3 判据的执行条件
5. **装微调栈**（peft/trl/bitsandbytes/datasets/accelerate）
6. **第 1 档 QLoRA**（周末跑，脱离会话）→ 用 0a 的 held-out 判 P3
7. **第 2 档** 仅在有人愿意出那 ~50 条金标时才启动

⚠ **顺序不可倒**：跳过 0a 直接训 ⇒ 训出来的东西**无法证明比现状好**，正是立案文档 §四-5 写的「沉没成本」。
