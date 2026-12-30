# DeepSeek 咨询（2026-10-06）：账本 `A129`（本地小模型下沉）的**执行形状**

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。
> ⚠ 触发：本仓明规「我自己定的实现形状，动手前先问」。
> ⚠ 由来：用户 2026-10-06 逐字「要下沉本地……执行到底」；
>   `docs/anchor/MECH-FROZEN.md` 逐字把 `A129` 列为解冻期三件修复目标之一。
> ⚠ 与 09-28 / 09-30 两次 A129 咨询的区别：那两次问「**要不要做**」，
>   本笔问「**做的话形状是什么**」，且喂的是**当天实测的数**（⛔ 非 09-22 旧数）。
> ⚠ 喂给它的事实**逐条自核过**（见脚注「先量后问」）。

## 我的提问（全文）

> 你是资深 LLM 推理基础设施工程师。请给我一个**实现形状**的裁决与理由。
> 请先复述你从我给的事实里读到的约束，再回答。
> 
> ## 背景
> 
> 一个长期在 Windows 单机上跑的个人量化研究系统。它有一个 LLM 客户端，可切换多个云端
> provider 与一个**本地 provider**（本地跑一个 ollama 服务，OpenAI 兼容端点）。
> 系统里有若干"结构化输出"调用点：要模型返回固定键名的 JSON，再解析入库。
> 
> 现在要把**一部分 LLM 调用下沉到本地小模型**以省成本/降延迟。
> 
> ## 已实测的事实（都在同一台机器、同一天核实过）
> 
> **A. 环境**
> - ollama 0.34.2。本地模型 = 3.4B 参数 / Q4_K_M 量化 / 2.10 GB。
> - 实测吞吐 54–74 tok/s，单次约 2.2–2.8 秒（已加载后）。
> 
> **B. 基线（同一评测器、同一 prompt、temperature=0、32 题 / 4 类、判据**确定性**、无 LLM 当裁判）**
> - 本地 **24/32 (75%)** vs 云 **31/32 (97%)**
> - 逐类：tool_call 7/10 vs 9/10 · extract 7/8 vs 8/8 · classify 5/8 vs 8/8 · format 5/6 vs 6/6
> - 成本：本地 ¥0.0000 vs 云 ¥0.0121（32 题合计）
> - 耗时：本地 12 秒 vs 云 25 秒
> - ⚠ **重跑一次，本地是 23/32** —— 失败集**不完全相同**（temperature=0 也翻转）
>   ⇒ **±1~2 题（≈3~6pp）是噪声**，只能读「是否可区分」，⛔ 不能拿单次读数排座次。
> 
> **C. ⭐ 失败**逐条读过**，分两类（这是关键）**
> - (a) **结构/契约错** —— 例 1：回复**不是合法 JSON**
>   （模型把工具提示里表示"必填"的星号当成了字段名的一部分，产出了
>   `{"tool": "search_news", "args": {"keyword*: "半导体", ...` 这种**键没加引号**的畸形串）。
>   例 2：某字段期望 object 实得 str。
> - (b) **语义错** —— 例：分类题期望标签「资金面」实得「事件面」；
>   抽取题期望事件类型「回购」实得「公司公告」；数值参数期望代码「000300」实得「沪深300」。
>   ⚠ 这些**都是 schema 合法的**，纯粹是判断错。
> - 本地那一轮 9 条失败里：**(a) 3 条 · (b) 6 条**。
> 
> **D. ⭐ 约束解码实测 —— 本次最关键的一条**
> - 该本地服务的 OpenAI 兼容端点 `/v1/chat/completions` **接受**
>   `response_format={"type":"json_schema","json_schema":{"schema":{...}}}`。
> - 对抗实验：我在 prompt 里**显式**要求「请详细解释你的推理过程和所有可能标签」，
>   并给了带 `enum` 的 schema ⇒ 它**仍然**只返回 `{"label": "股权变动"}`，**枚举合法**。
> - 同一题、同一模型、同一提示，改成 `response_format={"type":"json_object"}` ⇒ 返回
>   `{"分类": [...], "详细解释": [...]}` —— **键名自造、完全无视我给的标签集**。
> - 裸调用（不给 response_format）⇒ 返回大段散文。
> ⇒ ⭐ **`json_object` 只保证「它是 JSON」；`json_schema` 才保证【键名与枚举】。**
> 
> **E. 本仓现状（逐条读过源码）**
> - 客户端只有一个开关 `json_mode`，发的是 `response_format={"type":"json_object"}`。
>   ⛔ **没有任何走 schema 的通路。**
> - 路由表里**没有任何任务指向本地**；本地 provider **已存在且模型名正确**。
> - 结构化输出调用点共 6 处，风险各异：
>   - ① **写生产库**：公告解析（`json.loads` 后逐个 `.get()` 再 UPDATE 生产表）
>     ⇒ ⚠ 键名不对 ⇒ `.get()` 全返回 None ⇒ **静默写入空串，且不报错**。
>   - ② **失败静默取默认值**：评分解析失败 ⇒ 返回 **60**（中位）；另一处解析失败 ⇒ 返回 **[]**。
>   - ③ **唯一 alpha 杠杆**：因子假设生成 —— **前三次裁决逐字禁止下沉**。
>   - ④ **已有规则兜底**：情感分析（LLM 失败自动落规则版）。
>   - ⑤ tool_calls 入口。
> - 评测器**已存在**且**已支持本地 provider**（一条命令即可跑）。
> - ⚠ 本仓**没有** LLM 影子对比机制（有一个叫"前向影子"的模块，但那是**因子**的，与 LLM 无关）。
> 
> **F. 前三次裁决（更早的咨询）**
> - 结论：**不下沉**。优先级排序：P0=解 alpha 杠杆阻塞 · P1=确定性可立即验证 ·
>   **P2=只降本降延迟 ⇒ 本项落 P2**。
> - 闸门逐字：「**无 validator、无 shadow diff、无 cloud fallback ⇒ 不切流**」。
> - 强制项：**1 次重试 + 云兜底 + 自动回滚**。upgrade 阈值（冻结金标集）：
>   工具 exact ≥98% · schema 重试后 ≥99.5% · 语义错 <0.5%。
> - ⛔ 本地 3B **禁止进工具路由**（当时依据：tool_call 70%）。
> - 隐藏成本（原话）：「本地输出『合法但语义错』会静默污染反馈、标签、缓存和后续评估/训练」。
> 
> ## 我自己的读法（⭐ 请你**攻击它**，⛔ 不要客客气气地附和）
> 
> 我倾向：**分三步，但本次只做前两步，第三步不在本次**。
> - 第 1 步 —— 给客户端**加 schema 通路**，并**先用在现有云路径上**。
>   理由：今天的 `json_object` **实测约束不住键名**；而写生产库那处现在正是靠
>   `json_object` + `.get()` 兜着 ⇒ **这是一个今天就在的静默污染面**，
>   换成 schema 是**净质量改善**，且**零下沉风险**。
> - 第 2 步 —— 建 **LLM 影子双跑**（本地与云**同题同 prompt**，**只记录、不采用**），
>   在**格式层**调用点上跑，产出一张可复跑的差异表。
> - 第 3 步（⛔ 本次不做）—— 只有影子数据过了**预注册阈值**才切流。
> - 我的判据：实测 **75% vs 97%**，且**6/9 的失败是 schema 挡不住的语义错** ⇒
>   现在切流 = 明知故犯地拿 **22pp 输出质量**换 **¥0.0121 / 32 题**（本地还快一倍）。
>   这笔账在任何口径下都不划算。
> 
> ## 我要你裁的问题
> 
> **i.** 我这个「三步、只做前两步」的读法**对不对**？还是实测数据其实支持在**某个具体调用点**
>      上**直接切流**？（若要切，请**点名哪一个**，并说明它的错误**如何被结构性挡住** ——
>      注意 (b) 类语义错 schema 挡不住。）
> 
> **ii.** schema 通路该加在哪：(A) 改 `chat()` 的公共签名；(B) 新加一个并行方法；
>      (C) 更下层（构造 payload 处）。请说明**每种形状的坏法**，并选一个。
> 
> **iii.** 影子双跑该放在**哪一层**：调用点内联 / 客户端内 / 独立脚本或调度器？
>      ⚠ 提示：本仓有「**生成物落进它自己扫描的命名空间 ⇒ 跑一次涨一次**」的前科；
>      也有「**先只记录、不加守卫**」的现成先例。请给**落盘位置与命名**建议。
> 
> **iv.** 本地 tool_call 实测 **7/10**，是本地**最强的类**。而前裁**逐字禁止**本地进工具路由。
>      拿我这个数复核：这条禁令该**维持 / 放宽 / 收紧**？请给**可复跑判据**，⛔ 不要给感觉。
> 
> **v.** 「执行到底」的**停止条件**该怎么写？
>      ⚠ 本仓明文规矩：**优化类任务禁 `done_when`，只允许 `stop_when`**。请给一个能判红/绿的形状。
> 
> **vi.** ⭐ 如果第 3 步**永远不该发生**（本地永远够不着阈值），那第 1、2 步**还算不算数**？
>      请给判据。（⚠ 我担心的坏法是：机制建好了、每次跑都全绿、而**力气从没花到目的上**。）
> 
> ⛔ 不要给我泛泛的最佳实践清单；我要的是**在这个约束集下的一个选择 + 反例**。

### 结论（`content`）

## 我读到的约束

- **环境/性能**：Windows 单机；ollama 0.34.2；本地模型 3.4B / Q4_K_M / 2.10GB；已加载后 54–74 tok/s，单次 2.2–2.8s。
- **质量基线**：同一评测器、同 prompt、temp=0、32 题、确定性判据。本地 24/32=75%，云 31/32=97%。逐类：tool_call 7/10 vs 9/10；extract 7/8 vs 8/8；classify 5/8 vs 8/8；format 5/6 vs 6/6。重跑本地 23/32，失败集不完全相同 ⇒ **±1–2 题≈3–6pp 是噪声，不能单次排名**。
- **失败性质**：本地 9 条失败里，(a) 结构/契约错 3 条，(b) schema 合法但语义错 6 条。schema 能挡大部分 (a)，挡不住 (b)。
- **约束解码**：`json_object` 只保证“是 JSON”；`json_schema` 才保证键名与 enum。对抗实验已证：显式要求解释、给 enum schema，本地仍只回 `{"label":"股权变动"}` 且枚举合法；改 `json_object` 就自造键名。
- **本仓现状**：客户端只有 `json_mode`，发 `response_format={"type":"json_object"}`；无 schema 通路。本地 provider 存在但路由表无任务指向本地。6 个结构化调用点风险各异：写生产库公告解析最危险，键名错会 `.get()` 全 None 后静默 UPDATE 空串；评分解析失败返回 60；另一处失败返回 `[]`；因子假设生成前裁逐字禁下沉；情感分析有规则兜底；tool_calls 入口。评测器已支持本地；无 LLM 影子对比机制。
- **前裁闸门**：无 validator、无 shadow diff、无 cloud fallback ⇒ 不切流。切流强制 1 次重试 + 云兜底 + 自动回滚。阈值：工具 exact ≥98%，schema 重试后 ≥99.5%，语义错 <0.5%。本地 3B 禁止进工具路由。隐藏成本：合法但语义错会静默污染反馈、标签、缓存和后续评估/训练。
- **流程约束**：优化类任务禁 `done_when`，只允许 `stop_when`。

---

## 裁决摘要

**你的「三步、只做前两步」大方向对，但不能照你现在的写法做。**

必须改两点：

1. **第 1 步不是“零下沉风险”**。它不切本地，但改的是云路径的 provider 契约。`json_schema` 是 provider 能力，不是免费午餐。关键写库调用点必须做到：schema 不支持/降级/校验失败 ⇒ **拒绝写或云兜底，绝不静默退回 `json_object` + `.get()`**。
2. **第 2 步不能只放“格式层调用点”**。你已经有 6/9 失败是 schema 挡不住的语义错。只影子格式层，无法为第 3 步的“语义错 <0.5%”提供证据。影子必须覆盖候选调用点，至少写生产库、tool_call、评分解析，并按 `contract` / `semantic` 分类。

**直接切流：不支持。没有任何一个调用点该现在切本地。**  
最接近的是 tool_call，但 7/10 仍远低于 98% 阈值，且 schema 只能挡结构，挡不住选错工具/参数值。工具还可能产生副作用。

---

## i. 三步读法对不对？有没有点可直接切流？

**结论：三步只做前两步，方向对；但“本次只做前两步”应改成“本次做第 1 步 + 第 2 步，且明确不切任何本地路由”。没有具体调用点现在能直接切流。**

逐调用点排除：

- **① 公告解析写生产库**：schema 可挡键名缺失、类型错，但不能挡“事件类型从回购变公司公告”。而且现在 `.get()` 会把错误变成空串写入。最不能切。
- **② 评分解析失败返回 60**：schema 合法但语义错时，不会触发默认值，反而写入错误分数。不能切。
- **② 另一处失败返回 `[]`**：同理，合法空数组可能只是错。不能切。
- **③ 因子假设生成**：前裁逐字禁止。不能碰。
- **④ 情感分析有规则兜底**：兜底只在 LLM 失败/解析失败时触发；schema 合法但标签错不会触发兜底。不能切。
- **⑤ tool_calls 入口**：本地“最强”也只有 7/10。schema 可挡畸形 JSON，但不能挡 `tool` 选错或参数语义错，比如期望代码 `000300` 实得 `沪深300`。工具可能执行错查询、写错缓存或触发副作用。不能切。
- **format 类**：样本只有 6 题，5/6 vs 6/6，噪声太大；且你的事实没给出一个“纯格式、无语义、无副作用”的具体调用点。不能凭单次读数切。

所以你的判据“75% vs 97%，6/9 失败是语义错，现在切流是拿质量换极小成本”方向正确。  
但更精确的说法是：**本地最强子类 tool_call 也只有 70%，前裁工具阈值是 98%，且工具错误可能语义合法地执行错。**

---

## ii. schema 通路加在哪：A/B/C

**选 B：新加并行方法。**  
例如 `chat_structured(messages, schema, schema_name, strict=True, retry=1, fallback=...)`，内部复用现有 `chat()` 的 transport，但显式走 `json_schema`。返回结构里必须带：`raw`、`parsed`、`schema_valid`、`business_valid`、`degraded`、`provider`、`model_digest`、`schema_hash`。

三种形状的坏法：

- **A. 改 `chat()` 公共签名**  
  坏法：所有 provider、所有调用点都被迫理解 schema。默认关，则写库调用点继续 `json_object` 危险；默认开，则非结构化调用也受影响。客户端变成业务 schema 注册表，测试组合爆炸。一次全局变更可能让某个云 provider 直接失败。

- **B. 新加并行方法**  
  坏法：两套路径分叉，旧 `json_mode` 仍可能被误用；需要 lint/测试强制关键调用点迁移。但这是可控坏法。

- **C. 更下层构造 payload 处**  
  最坏。上层以为“我给了 schema，所以键名和 enum 被保证”，底层 provider 不支持时静默降级成 `json_object`。结果模型自造键名，`.get()` 写空串，而且调用点不知道。错误暴露得最晚。

**选择 B，并加一条硬规则：写生产库调用点迁移到 `chat_structured` 后，若 `degraded=True` 或 `schema_valid=False`，必须拒绝写/抛错/云兜底，禁止继续 `.get()`。**

---

## iii. 影子双跑放哪一层？

**选独立脚本或调度器，不要内联调用点，也不要放客户端内透明双跑。**

坏法：

- **调用点内联**：生产请求变双跑；本地失败可能影响主流程；工具可能真实执行；重试/fallback 容易递归；日志和成本爆炸。
- **客户端内**：所有调用点都被双跑，无法按任务采样；云成本翻倍；影子结果和真实结果混在一起；容易把影子写进缓存/反馈。
- **独立脚本/调度器**：样本可能不如在线新，但可控、可复跑、无生产副作用。

**落盘建议：**

- 优先放仓库外：`%LOCALAPPDATA%\Quant\llm_shadow\<run_id>\`。
- 或仓库内 `var/llm_shadow/<run_id>/`，但必须先确认因子/评测扫描 glob **不匹配 `var/**`**。
- 不要放 `data/factors/`、`eval/`、`runs/` 这类可能被扫描的命名空间。
- `run_id = YYYYMMDDTHHMMSSZ`。
- 文件：
  - `manifest.json`：`git_sha`、`evaluator_version`、`golden_hash`、`prompt_hash`、`schema_hash`、`local_model_digest`、`cloud_model`、`apply=false`、`dry_run=true`、`scan_safe=true`。
  - `cases.jsonl`
  - `responses.local.jsonl`
  - `responses.cloud.jsonl`
  - `diff.csv`
  - `summary.json`
  - 达到样本数后写 `decision.json`。
- 每条 response 要有：`case_id`、`task`、`provider`、`raw`、`parsed`、`schema_valid`、`business_valid`、`error_class: none|contract|semantic`、`latency_ms`。

**“先只记录、不加守卫”可以先例复用，但必须绑定关闭条件**：达到预注册样本数后写 `decision.json`，然后停止影子任务。不能变成每次 CI 都全绿、跑一次涨一次的仪式。

---

## iv. tool_call 7/10：禁令维持/放宽/收紧？

**维持禁令，并建议收紧为：本地不得真实执行 tool_calls，只能 dry-run 生成候选。**

7/10 是本地最强类，但那是相对其他类，不是绝对安全。样本 10，Wilson 95% CI 大约 [38%, 95%]，远不能支持 98% 阈值。前裁阈值是：

- 工具 exact ≥98%
- schema 重试后 ≥99.5%
- 语义错 <0.5%

可复跑判据：

- 冻结金标集：`eval/golden/tool_call/v1.jsonl`，N ≥ 200。
- 本地 provider，`response_format=json_schema`，`retry=1`，`temperature=0`，固定 seed，记录模型 digest。
- 指标：
  - `exact` = 工具名完全匹配且参数 canonical JSON 完全匹配。
  - `contract_after_retry` = schema/JSON 合法率，重试后必须 ≥99.5%，即 200 题至少 199。
  - `semantic_error` = schema 合法但 exact 不匹配，必须 <0.5%，即 ≤1/200。
  - 最终绿条件：`exact ≥196/200` 且 `contract_after_retry ≥199/200` 且 `semantic_error ≤1/200`。
- 当前 7/10：红。维持禁止。
- 只有绿了，才可放宽为“候选路由 + 云兜底 + dry-run”，仍不直接真实执行。  
  收紧点：本地在工具路由里只能生成候选，不能真实调用工具。

---

## v. “执行到底”的停止条件：`stop_when` 形状

本仓禁 `done_when`，所以只写 `stop_when`，并给红/绿判定。

```yaml
stop_when:
  - if_any:
      - local_route_enabled: true
      - touched: factor_hypothesis_generation
      - shadow_writes: production|cache|feedback|training|real_tool_execution
      - shadow_path_matches: factor_scan_glob|eval_scan_glob
      - schema_degraded_without_reject_for: production_write
      - missing: git_sha|model_digest|prompt_hash|schema_hash|golden_hash
      - budget_exceeded: true
        and: diff_missing
    verdict: RED
    action: stop_and_rollback

  - if_all:
      - step1:
          - at_least_one_cloud_structured_call_migrated_to_chat_structured: true
          - production_write_rejects_on_degraded_or_invalid: true
          - before_after_metrics_recorded: true
      - step2:
          - path: var/llm_shadow/<run_id>/
          - files: manifest.json,cases.jsonl,responses.local.jsonl,responses.cloud.jsonl,diff.csv,summary.json
          - N >= pre_registered_sample_size
          - error_classified: contract|semantic
          - apply=false
    verdict: GREEN
    action: stop_do_not_enter_step3
```

关键点：**绿不是“目标达成”，而是“本次范围完成且无安全违规”；红是任何范围外路由、不可复现、影子污染、无回滚、预算失控。** 达到绿后停止，不进入第 3 步；第 3 步必须另裁。

---

## vi. 如果第 3 步永远不该发生，第 1、2 步还算不算数？

**第 1 步独立算数。第 2 步只有在“关闭决策”时才算数；否则就是空转。**

判据：

- **第 1 步算数 iff**：至少一个现有生产云结构化调用点迁移到显式 schema，且关键写库调用点在 schema 不可用时拒绝写/云兜底，而不是静默 `.get()` 写空串。可观测指标：解析失败率、`.get()` None 率、默认值触发次数、生产空串 UPDATE 次数下降。  
  如果只是加了 `chat_structured`，但没人用，云路径仍 `json_object` + `.get()`，那不算。

- **第 2 步算数 iff**：影子双跑产出可复跑差异表，并在达到预注册样本数后写 `decision.json`，改变本地路由状态：  
  - 若本地某调用点达到阈值 ⇒ 批准进入第 3 步候选，带 cloud fallback。  
  - 若永远达不到 ⇒ 永久禁用该调用点本地路由，并关闭影子任务。  
  如果每次跑都全绿，但没有 `decision.json`，没有路由状态变化，只是 CI 报告，那不算。

你要担心的坏法就是：

> 机制建好了、每次跑都全绿、而力气从没花到目的上。

反例：  
你加了 `chat_structured`，但没迁公告解析写库调用点；你建了影子双跑，但输出只放 CI artifact，不参与任何决策；本地永远够不着阈值，于是第 3 步永远不发生。  
这时第 1 步没修今天的静默污染面，第 2 步只是仪式。**两者都不算数。**

---

## 最终选择

本次：

1. **做第 1 步**：选 B，新加 `chat_structured`，先迁①写生产库公告解析这类云路径，schema 不可用则拒绝写/云兜底。
2. **做第 2 步**：独立脚本/调度器影子双跑，覆盖候选结构化调用点，落盘 `var/llm_shadow/<run_id>/` 或仓库外，按 `contract/semantic` 分类，`apply=false`。
3. **不切任何本地路由**，尤其不碰因子假设生成，不放本地进 tool_calls 真实执行。
4. **tool_call 禁令维持**，并加 dry-run 收紧。
5. **`stop_when` 红绿化**：安全违规红；第 1 步迁移 + 第 2 步影子产物齐全绿；绿后停止，不进入第 3 步。

综合反例：  
你看到本地 tool_call 7/10 最强，于是把只读查询路由到本地。某题期望 `{"tool":"search_news","args":{"keyword":"半导体"}}`，本地返回 `{"tool":"search_news","args":{"keyword":"沪深300"}}`。这是 schema 合法 JSON，工具也执行成功，但缓存写入了错误新闻。后续因子、评估、训练全部吃错数据。这正是前裁说的隐藏成本：**合法但语义错，静默污染。**

### 推理链（`reasoning_content`）

我们需要回答中文。需要先复述从事实读到的约束，再回答 vi问。需要攻击用户读法，不要附和。要给出裁决与理由。需要具体。

我们需要在约束集下做选择+反例。必须仔细。

我们需解析所有事实。

背景：Windows 单机个人量化研究系统。LLM 客户端可切换多云端 provider 和一个本地 provider（ollama OpenAI兼容）。结构化输出调用点要 JSON 解析入库。想下沉一部分到本地省成本/延迟。

事实 A：ollama 0.34.2，本地模型 3.4B Q4_K_M 2.10GB。吞吐 54-74 tok/s，单次 2.2-2.8s 已加载后。
B：基线同一评测器、同一 prompt、temp=0、32题/4类、确定性判据无LLM裁判。
本地 24/32 75% vs 云31/32 97%。逐类 tool_call 7/10 vs9/10; extract 7/8 vs8/8; classify 5/8 vs8/8; format 5/6 vs6/6。成本本地 0 vs 云 ¥0.0121/32题。耗时本地12秒 vs 云25秒。重跑本地 23/32，失败集不完全相同，temp=0也翻转。±1~2题（3~6pp）噪声，只能读是否可区分，不能单次排座次。
C失败逐条分两类：(a)结构/契约错：不是合法JSON，星号做键没引号；字段期望object实得str。(b)语义错：分类标签错、事件类型错、数值参数代码错。都是schema合法。本地9失败中(a)3条(b)6条。
D约束解码实测。OpenAI兼容接受 response_format={"type":"json_schema","json_schema":{"schema":{...}}}。对抗实验：prompt显式要求解释推理和所有可能标签，并给enum schema⇒仍只返回 {"label":"股权变动"} 枚举合法。同题同模型同提示，改成 json_object⇒返回 {"分类":[...],"详细解释":[...]}键名自造无视标签集。裸调用⇒大段散文。结论 json_object只保证是JSON；json_schema才保证键名与枚举。
E本仓现状：客户端只有一个开关 json_mode，发 response_format json_object。没有schema通路。路由表无任务指向本地；本地 provider存在且模型名正确。结构化输出调用点6处风险各异：
①写生产库：公告解析（json.loads后逐个.get()再UPDATE生产表）⇒ 键名不对 .get()全None ⇒ 静默写入空串不报错。
②失败静默取默认值：评分解析失败返回60；另一处解析失败返回[]。
③唯一 alpha 杠杆：因子假设生成——前三次裁决逐字禁止下沉。
④已有规则兜底：情感分析（LLM失败自动落规则版）。
⑤ tool_calls 入口。
评测器已存在且支持本地provider（一条命令即可跑）。
本仓没有LLM影子对比机制（有"前向影子"模块但那是因子的）。 
F前三次裁决：结论不下沉。优先级 P0=解alpha杠杆阻塞，P1=确定性可立即验证，P2=只降本降延迟⇒本项落P2。闸门逐字：“无validator、无shadow diff、无cloud fallback⇒不切流”。强制项：1次重试+云兜底+自动回滚。upgrade阈值（冻结金标集）：工具 exact ≥98% · schema重试后≥99.5% · 语义错<0.5%。⛔ 本地3B禁止进工具路由（当时依据tool_call70%）。隐藏成本原话：本地输出合法但语义错会静默污染反馈、标签、缓存和后续评估/训练。

用户倾向：三步，只做前两步。第1步加schema通路，先用在现有云路径。理由 json_object约束不住键名，写生产库处现在靠json_object+.get()兜着⇒今天就在静默污染面，换schema净质量改善零下沉风险。第2步LLM影子双跑（本地与云同题同prompt，只记录不采用），在格式层调用点上跑，产出可复跑差异表。第3步本次不做。判据75 vs97，6/9失败schema挡不住语义错⇒现在切流=明知故犯拿22pp输出质量换¥0.0121/32题（本地还快一倍）。这笔账不划算。

问题：
i 这个三步只做前两步读法对不对？还是实测数据支持在某个具体调用点直接切流？若切点名哪一个，说明它的错误如何被结构性挡住——注意(b)类语义错 schema挡不住。
ii schema通路加在哪：A改chat()公共签名；B新加并行方法；C更下层构造payload处。说明每种形状坏法，选一个。
iii 影子双跑放哪层：调用点内联/客户端内/独立脚本或调度器？提示本仓有生成物落进自己扫描命名空间⇒跑一次涨一次前科；也有先只记录、不加守卫先例。给落盘位置与命名建议。
iv 本地tool_call实测7/10，是本地最强类。前裁逐字禁止本地进工具路由。拿数复核：禁令维持/放宽/收紧？给可复跑判据，不要感觉。
v “执行到底”的停止条件怎么写？仓明文规矩优化类任务禁done_when，只允许stop_when。给能判红/绿形状。
vi 如果第3步永远不该发生（本地永远够不着阈值），那第1、2步还算不算数？给判据。担心坏法：机制建好了、每次跑都全绿、而力气从没花到目的上。

需要给一个选择 + 反例。要攻击用户读法。可能需要指出用户读法部分对但有重大缺陷：第1步不是“零下沉风险”？ schema云路径可能破坏云provider兼容、prompt/provider差异，且可能改变输出行为、引入失败。但净质量改善？需要审查：现有云路径用json_object + .get()兜着。加schema可能让云provider不支持response_format json_schema？有些云OpenAI兼容支持不同。客户端多provider，需要能力协商/降级。如果直接改公共签名可能导致云调用失败或降级不当。用户说“先用在现有云路径”可能安全？但未必零风险。并且第1步若只为本地准备，但本次不下沉，那schema通路对云端是质量改善，也是第3步前提。应该做。

ii选择： schema通路加在哪。需要分析三种坏法。公共签名改 chat()：所有调用点被迫传schema？或默认json_object？破坏抽象，云端provider能力不齐，容易把业务schema耦合进客户端；如果默认无schema，则不如不加？并行方法：新加 chat_structured(schema) 或 chat_json_schema()。好处不破坏现有调用，显式选择，便于能力探测/降级/重试/校验。坏法：两个方法分叉，旧json_mode继续用；调用点可能忘记迁移；需要维护两个路径。更下层payload：在构造payload处按provider能力拼response_format，但上层不知道是否支持schema，容易静默降级成json_object，导致“以为有schema实际没有”的静默污染；也难做校验/重试/fallback。选择B新加并行方法（或重构为同一内部实现 + 显式 capability）。需要具体。

iii影子双跑层次。需要避免生成物落进自己扫描命名空间。独立脚本或调度器？影子双跑需要同题同prompt，本地与云。如果内联调用点，会增加生产延迟、可能阻塞、错误传播、且只记录不采用但代码路径在生产；客户端内透明双跑会导致所有调用双跑，成本、副作用、递归、难控；独立脚本/调度器从冻结金标集或采样生产输入，离线跑，落盘到非扫描命名空间。本仓有“先只记录、不加守卫”先例。建议：独立脚本或调度器，读冻结的 shadow corpus（从评测器/日志采样，但只读快照），不写生产库。落盘位置：例如 `var/shadow/llm/` 或 `data/shadow/llm/` 且确保不在因子扫描命名空间（若因子扫描如 `data/factors/`，避免）。命名：按 `run_id=YYYYMMDDTHHMMSSZ`，`task=announcement_extract`，`provider=local|cloud`，`input_hash`，`schema_version`，`prompt_version`，`model_digest`，`temp=0`，`seed`，`raw_response`，`parsed`，`validation`。生成物落进自己扫描命名空间：不要放在评测器扫描的 `eval/`? 需要建议明确：放在仓库外或 `.local/shadow/llm/` 下，并且加 `.gitignore`；如果调度器扫描 `runs/`，就放 `runs/_shadow_llm/`? 但要避免跑一次涨一次被扫描。最好 `var/llm_shadow/<run_id>/` 且调度器白名单只读 `eval/golden/`，不读 `var/`。保留 raw+parsed+diff。只记录不采用：不更新缓存、不写生产、不训练、不反馈。需要版本化。

iv tool_call 7/10是本地最强类。前裁禁止本地进工具路由。拿数据复核：本地tool_call 7/10=70%，云9/10=90%。但样本小，±1~2题噪声。前裁阈值工具 exact ≥98%。7/10=70%，95% CI 很大 (约 35-93%)。与98%差距明显。即使重跑可能8/10? 仍80。不能放宽。但“最强类”是相对其他类，不是绝对安全。而且tool_call错误可能包括(a)(b)? 需要判据：冻结金标集，至少N=200 tool_call? 样本量计算。若目标阈值98%，观察7/10不能支持。可复跑判据：预注册金标集，至少200或300独立tool_call题，覆盖参数必填/类型/enum/多工具/无工具/拒答。指标：exact match of tool name + args after canonical JSON；schema重试后 ≥99.5%？前裁工具exact ≥98%。但工具语义错可能选错工具、参数值错，schema挡不住。还有云端fallback。切流判据：在影子双跑中本地+1次重试+schema，工具exact ≥98%，且语义错<0.5%，且相对云差异无统计显著? 更严格：本地失败时若云也失败? 需要。但当前7/10，维持禁止。是否收紧？维持即可。也许收紧：明确“本地3B禁止进工具路由”维持，直到N≥? 且 exact ≥98%。同时可允许"仅生成候选不执行"？ 但问题说工具路由，可能tool_calls入口。维持。

v停止条件。优化类任务禁done_when，只允许stop_when。需要给红/绿形状。停止条件应基于前置条件失败/硬闸门/预算/漂移，不基于目标达成。因为优化任务不能写done_when。可写：
- stop_when 任一：
  1. 未能在本次变更内把 schema 通路限制为显式调用且完成能力探测/降级，或任一云 provider 在 schema 下连续失败率 >x 或无法回滚 ⇒ 红。
  2. 影子双跑不能在不写生产库/不更新缓存/不反馈训练的前提下产出可复跑差异表，或落盘位置被扫描命名空间吸入 ⇒ 红。
  3. 冻结金标集未冻结/评测器版本不可复现，或本地/云模型 digest 缺失 ⇒ 红。
  4. 预算：影子双跑成本超过预设（例如 ¥20?）或耗时超过? 停止。
  5. 达到预注册的观察窗口：比如 N 个结构化调用点 × 至少 M 个样本，输出差异表，且没有未解释的格式层回归 ⇒ 绿（但绿是停止不是done）。 
但问题要能判红/绿形状。可写 stop_when 的每个分支给 verdict red/green：
红：若第1步导致任何现有调用点无schema fallback，或schema路径非显式，或无法回滚；若影子写入生产/缓存/训练/被扫描；若本地/云版本或prompt hash不可追踪；若样本量未达预注册。
绿：完成第1步+第2步产物：schema通路在指定调用点启用，具备provider能力表与显式降级；影子双跑产出 `llm_shadow/<run_id>/diff.parquet` 与 `manifest.json`，且经 `git diff` 无生产写入。达到 N 后停止并人工裁决第3步（不在本次）。
但“执行到底”的停止条件怎么写？可能需要定义“执行到底”即本次任务范围：第1步和第2步，不切流。 stop_when 可以：
- stop_when 任一成立： (a) 任何 P0 被触碰（因子假设生成）；(b) 任何调用点切到本地；(c) 影子路径可写生产库/缓存/反馈；(d) 影子输出进入评测器扫描命名空间导致 run 增长；(e) schema 通路无法对至少一个目标云 provider 保持回退；(f) 完成预注册样本数并产出差异表；(g) 预算/时间超限。
红/绿：如果因 (a)-(e) 停止 => 红；如果因 (f) 且产物齐全、无生产变更 => 绿；如果因 (g) 预算耗尽但产物不齐 => 红/黄？ 需要明确。用户要求判红/绿。可以给“绿 = 因完成第2步停止；红 = 因任何安全闸门/不可复现/范围外触发停止”。避免done_when。

vi 如果第3步永远不该发生，第1、2步还算不算数？需要判据。这是关键。用户担心机制建好了、每次跑全绿、而力气从没花到目的上。要回答：第1步独立算数，因为它修复今天云路径的静默污染面，不依赖第3步。第2步若第3步永不发生，则只有作为“安全否决证据/防止未来误切”的价值，可能不算“省钱/降延迟”目的，但如果它只是全绿且没有改变决策，可能浪费。判据：预先定义第3步若在N个影子样本、预注册阈值下，本地在某个调用点达到阈值且该调用点结构性可挡错误，则第3步应该发生；否则第3步不该发生。若第3步永远不发生，则第1步算数当且仅当 schema 通路已用于云路径并减少了现有解析失败/静默None（需有前后指标：schema后解析失败率、键名缺失UPDATE、默认值触发次数下降）。第2步算数当且仅当它产出可复跑差异表并用于“关闭/维持”切流决策，且成本低于其避免的潜在污染/或作为未来模型升级回归；若没有决策变化且没有后续模型/调用点变更，则第2步是沉没成本/机制空转。可以给一个“反例”：如果第1步只给影子用，不迁云生产调用点，那么第3步永不需要时，第1步就是死代码；如果第2步全绿但没有预注册决策规则，那么它就是跑一次涨一次的仪式。判据：第1步须有生产调用点迁移和前后指标；第2步须挂接决策规则：若 local 在某调用点达到阈值，则开 cloud fallback 切流；否则永久禁用/删除影子任务。若永远够不着，则在达到预注册样本后自动停用影子，不继续跑。

需要攻击用户读法。用户认为“现在切流=拿22pp输出质量换¥0.0121/32题”。需要指出 22pp 是全评测集四类混合，不能外推到所有调用点；但即使外推，¥0.0121/32题 ≈ ¥0.000378/题，非常小。但本地快一倍，本地12秒 vs 云25秒。但省延迟可能重要？ 本地省13秒/32题。但切换可能污染。用户读法基本对，但有几个缺陷：
1. 第1步“零下沉风险”不成立：schema通路本身有 provider 兼容风险、行为改变风险、重试/回退风险。它可能让云输出更受约束，但一些云模型在json_schema下可能拒绝或表现差；需要能力探测和回退。但净质量改善仍可能，需先迁移最危险的写生产库调用点。
2. 第2步“在格式层调用点上跑”与“6/9失败是语义错”有张力。格式层影子只测 schema/格式？如果只跑格式层，无法覆盖语义错，无法决定切流语义调用点。应该影子双跑在候选调用点全集，至少包含写生产库和tool_call，不只在格式层；否则第3步判据没数据。用户说格式层调用点，可能指结构化输出调用点。需要纠正：影子数据必须按调用点、按错误类型(a/b)分类，不能只看格式。 
3. “第3步本次不做”正确，但应明确“本次不切任何本地路由”，包括工具路由。 
4. 潜在直接切流的调用点：有没有？ 需要检查6处。①写生产库：风险最大，不可切。②评分解析失败返回60，另一处返回[]：如果本地语义错，会默认60/[]，静默？评分解析失败返回60，如果有schema但语义错仍可能错误分数，污染。不可切。③因子假设生成：禁止。④情感分析已有规则兜底：可能可切？但情感分析语义错会被规则兜底？LLM失败自动落规则版，但失败定义是什么？解析失败？如果schema合法但情感标签错，兜底不会触发。所以不可切。⑤tool_calls入口：本地7/10，前裁禁止，不可。⑥公告解析写生产库：不可。 有没有“格式层”调用点不关心语义，只需键名/格式？ 如果某个调用点只做格式化，比如把文本转成固定JSON结构，但模型判断错？ 问题没具体。根据事实，没有明显。因此没有直接切流。除非有一个调用点：格式类？ format 5/6本地，云端6/6，样本小。没有结构性挡住语义错。tool_call 7/10虽最强，但阈值98，且工具错误可能执行错误操作。所以裁决：不在任何点切流。维持前裁。用户三步只做前两步基本对，但需修改：第2步不是“格式层”而是“候选调用点全量影子”，且第1步非零风险，要挂迁移清单。

需要给“反例”：如果直接切 tool_call，因为本地最强 7/10，反例：10次工具调用中3次错，若其中一次选错工具/参数，可能触发错误下单/查询/写库？ 在个人量化系统，tool_call 可能拉数据、下单？ 不确定。工具 exact 70%，即使 schema 能挡结构，挡不住工具名选错、参数值语义错（如 000300 vs 沪深300）。所以不能。反例：某次 tool_call 期望 `search_news(keyword="半导体")`，本地因星号问题畸形 JSON (a类) schema可挡，但语义错可能返回 `tool="search_news", args={"keyword":"沪深300"}` 或选错工具，schema合法，执行错误查询，污染缓存。所以必须禁止。

ii schema通路形状。需要详细说明每种坏法。选择 B 并行方法。可能具体设计：
- 客户端接口：`chat(messages, *, json_mode=False, response_format=None)`? 这是A。 
- 新加 `chat_structured(messages, schema: dict, schema_name: str, strict: bool=True, retry: int=1, fallback: Literal["cloud","error"] = "cloud")`。内部复用现有 `chat()` 但构造 `response_format={"type":"json_schema","json_schema":{"name":..., "strict": True, "schema":...}}`。能力探测：provider registry 有 `supports_json_schema`。对不支持者显式降级到 `json_object` 并返回 `degraded=True`，调用点决定是否接受。对关键写生产库，若 degraded 则拒绝/云兜底。校验：JSON Schema 本地验证（jsonschema库） + 业务校验（enum、必填、类型） + 可选重试一次。Schema 放在调用点模块附近，不放客户端。
- 为什么不选A：公共签名改所有调用点，json_mode语义混乱；provider差异；破坏现有云调用；无法渐进迁移；测试面大。
- 为什么不选C：下层构造 payload 处按provider拼，调用点不知道是否真约束，容易静默降级为 json_object；校验/重试/fallback难；错误发现晚。更坏：schema 被当传输细节，业务契约不在调用点可见。
选择B，但要避免并行方法分叉：内部共享一个 `_chat_impl`，`chat()` 是旧兼容，`chat_structured()` 是显式新路径。旧 `json_mode` 保留但标记 deprecated？ 对关键调用点迁移到新方法。

iii 影子双跑层次。选择独立脚本或调度器，不在生产调用点内联。理由：内联会引入延迟/成本/错误传播/副作用/循环；客户端内透明双跑会让所有调用点双重成本，且无法控制样本。独立脚本读冻结金标集或生产日志快照。落盘位置：避免因子扫描命名空间。例如如果因子扫描 `data/factors/**`、`runs/**`、`artifacts/**`，则用仓库外 `C:\...\llm_shadow\` 或 `var/llm_shadow/` 并确保调度器不扫描 `var/`。建议路径：`var/llm_shadow/<run_id>/`，其中 `<run_id>=YYYYMMDDTHHMMSSZ`。文件：
- `manifest.json`: git_sha, evaluator_version, task, prompt_hash, schema_hash, local_model_digest, cloud_provider/model, temperature=0, seed, sample_set_hash, N.
- `cases.jsonl`: 输入快照，不含生产副作用，case_id。
- `local.jsonl`, `cloud.jsonl`: raw_response, http_status, latency_ms, tokens, parsed, schema_valid, business_valid, error_class (a/b/none).
- `diff.parquet/csv`: case_id, local_ok, cloud_ok, local_error_class, cloud_error_class, decision_recommend。
只记录不采用：不写生产表、不更新缓存、不写反馈/训练、不调用工具真实执行。工具影子用 dry-run/mock executor，只校验 tool_call JSON。命名空间：如果调度器扫描 `eval/*.jsonl`，不要把 shadow 放在 `eval/`；放 `var/llm_shadow/`。如果本仓已有 `var/` 被扫描？事实没提。可以建议先检查 `.gitignore` 和扫描 glob，选一个不在 glob 的目录，并在 manifest 中记录“not scanned by factor pipeline”。 
另外先只记录不加守卫先例：可以复用模式，但必须加 `shadow_run_id` 和 `enabled=false` 默认，调度器不自动消费。

iv 判据。本地 tool_call 7/10。阈值 98%。需要可复跑：
- 冻结金标集：`eval/golden/tool_call/v1.jsonl`，N≥200? 计算：若真实准确率98%，观察100题至少98正确；要区分70 vs98，100足够。但要置信下界。目标 exact ≥98%。如果要求95%置信下界≥98%，需要零失败，样本量很大：若观察k=N, p=1，95% lower bound ~ 1-3/N? 要≥0.98 => 3/N≤0.02 => N≥150。所以 N=200，若200/200，下界约98.5%。所以可复跑判据：N≥200，本地 schema+1 retry exact ≥196/200 (98%)，且无(a)结构错（重试后0），且(b)语义错≤1/200 (0.5%)。工具 exact 定义：工具名 exact + 参数 canonical JSON exact（数值/代码规范化？如果期望000300，本地返回沪深300算错）。覆盖场景：单工具、多工具、无工具、缺参、非法工具名、参数类型/enum、中文/代码映射。每次跑两个 provider，同prompt。若达到阈值，才放宽为“仅影子/候选”；切流还需 cloud fallback + 自动回滚。当前7/10 (70%)，95% CI 约 [35%,93%]（Wilson），远低于98%，维持禁止。不能因“最强类”放宽。是否收紧？ 维持。可增加：本地禁止真实执行 tool_calls；只允许 dry-run 生成候选，由云端/规则确认？但这不是路由。 
- 如果坚持“可复跑”，提供命令：`python -m eval.run --suite tool_call_v1 --providers local,cloud --response-format json_schema --retry 1 --seed 0 --out var/llm_shadow/...`。但不需要具体命令名，可给形状。

v stop_when 形状。需要“判红/绿”。可以给出伪代码：
```
stop_when:
  red if any:
    - 本次改动向任何本地 provider 路由切流（包括 tool_calls）。
    - 因子假设生成调用点被修改/加影子（P0 禁碰）。
    - schema 通路在云 provider 不支持时静默降级为 json_object 且调用点继续写生产库。
    - 影子产物路径匹配因子/评测扫描 glob，或影子写入生产表/缓存/反馈/训练。
    - 无法回滚（无 git sha、无 provider 开关、无 cloud fallback）。
    - 预算：影子双跑花费 > ¥X 或 wall > Y 小时且未产出 diff。
  green if:
    - 第1步完成：至少一个现有云结构化调用点迁移到显式 schema，且 capability/downgrade/retry/fallback 路径有测试；生产写入调用点在 schema 不可用时拒绝写而非写空。
    - 第2步完成：在 `var/llm_shadow/<run_id>/` 产出 manifest+cases+local+cloud+diff，N 达预注册样本数，错误分类 a/b，且未采用、无生产副作用。
    - 然后停止，不进入第3步。
```
注意优化类任务禁 done_when，所以不要写“目标达成”如“准确率≥98%”作为 done。stop_when 是“若达到样本数/预算/安全条件则停止”。可以写“一旦产生 N 条影子差异且第1步迁移完成，停止；红绿由上述条件决定”。但“执行到底”的停止条件：如果一切顺利，何时停？可以停于“第2步产物完成且第3步决策材料齐备”。这算 stop_when 不是 done_when。 
需要判红/绿：绿=因完成第2步停止，红=因安全/范围/不可复现/预算未产出停止。黄? 用户只要求红/绿。可以无黄。

vi 判据。详细：
- 第1步算数 iff schema通路迁移到至少一个现网云调用点，且可观测指标：解析失败率、`.get()` None率、默认值触发、生产表空串UPDATE次数下降/为0。若只是新增API没人用，不算。
- 第2步算数 iff 它服务于一个预注册决策规则：在冻结金标集上，对每个候选调用点，若本地达到阈值且结构性挡住错误，则批准带 cloud fallback 的切流；若未达到，则永久禁用该调用点本地路由/删除影子任务。产出差异表必须导致“切/不切”的关闭。若第3步永不该发生，则第2步在给出“不切”证据后应停止，而不是持续全绿。若持续跑但没有决策变化且模型/调用点未变，是沉没成本。
- 如果第3步永远不该发生，第1步仍有价值（修复云路径静默污染），第2步只有作为一次性安全否决/回归基线有价值。反例：机制建好、每次全绿、但没有任何生产调用点迁移到 schema，且影子路径不参与决策，那么就是“力气没花到目的上”。

需要“先复述约束”。要清晰列出。然后裁决。

需要攻击用户读法。可以开头：我读到的约束：... 然后“你的读法大方向对，但有两处必须改，否则也会变成机制空转。” 具体：
- 对：本次不切流；先加 schema；建影子；第3步不做。
- 错/需改：
  1. 第1步“零下沉风险”说法不成立：schema 是 provider 能力，不是免费。必须显式能力探测和拒绝降级。否则加 schema 可能让云端调用失败或静默退回 json_object，反而更坏。
  2. 第2步“格式层调用点”太窄。6/9 失败是语义错，格式层影子无法覆盖第3步需要的语义阈值。影子应覆盖候选调用点（至少写生产库、tool_call、评分解析），并按 a/b 分类。否则你永远不知道“语义错<0.5%”是否满足。
  3. 直接切流？没有。即使 tool_call 7/10 是最强，仍低于98%阈值且样本小；错误可能语义合法执行错。 
  4. 停止条件不能只看“全绿”。第2步若永远全绿但不触发切流，需要自动停用。

需要给具体调用点直接切流？问题i问“还是实测数据其实支持在某个具体调用点上直接切流？若要切，点名哪一个，并说明错误如何被结构性挡住”。我们答案：不支持。逐调用点排除：
①公告解析写生产库：schema可挡(a)键名/类型，但挡不住(b)事件类型/数值语义错；且现有 `.get()` 静默空串，最坏。不可。
②评分解析失败默认60：schema可挡格式，但语义错仍给错分，默认60不触发，污染评分。不可。
③另一解析失败[]：同理，空列表可能是合法语义但错误，不可。
④因子假设生成：逐字禁碰，不可。
⑤情感分析有规则兜底：兜底只在LLM失败/解析失败触发，不覆盖合法但错误标签；不可。
⑥ tool_calls入口：本地最强但7/10，schema挡结构，挡不住选错工具/参数值；工具可能执行副作用，不可。
另外“格式”类 format 5/6 vs 6/6，样本小，无可执行副作用？如果只是格式化文本，可能可以？但事实没有具体调用点，且即使format，错误可能键名/格式？ schema可挡，但语义？ 如果是纯格式转换，比如固定JSON包装，可能可切？ 但调用点列表没有“format类”具体。不能凭空。用户说结构化输出调用点共6处，风险各异。没有安全切流点。因此裁决：维持不下沉。

但问题i可能期望“否，不在任何点切流；你的三步对，但第2步范围要扩”。需要强调。

ii 形状。选择B。可能更细：
- 公共签名 A 的坏法：`chat(json_mode=True, schema=None)` 导致所有调用点都必须理解 schema；如果默认关，老调用点继续 json_object，问题仍在；如果默认开，所有 provider 都要支持；客户端承担业务 contract；容易把 schema 塞进全局配置；测试爆炸。
- 并行方法 B 的坏法：两套路径分叉，旧 json_mode 继续被用；调用点忘记迁移；需要 lint/测试确保关键调用点使用 `chat_structured`。但最可控。
- 下层 C 的坏法：构造 payload 处按 provider 自动改 `response_format`，调用点无法知道实际是否用 schema，静默降级；无法做业务校验/重试；无法区分“模型不合法JSON”和“provider不支持schema”；最危险，因为它把契约保证隐藏了。
选B：`chat_structured(...)`，显式返回 `StructuredResult` 包含 parsed, raw, degraded, validation_errors, provider, model, schema_hash。旧 `chat()` 不动或标记 legacy。关键调用点逐步迁移。

iii 层次。选择独立脚本/调度器。理由：影子双跑不是生产路径，不能内联。内联坏法：生产请求变双倍延迟/成本，本地失败可能影响主流程，容易在重试/fallback里递归，工具调用可能真实执行，日志爆炸。客户端内坏法：全局透明双跑，所有调用点都双跑，无法按调用点采样，可能把云 fallback 的第二次调用误当影子，成本不可控，客户端承担调度职责。独立脚本坏法：样本可能不新鲜，但可控。建议：
- 输入：冻结金标集 + 从生产日志采样但脱敏/快照，永远不直接读生产库。
- 落盘：`var/llm_shadow/<run_id>/`，其中 `var/` 不在因子/评测扫描 glob；如果不确定，用仓库外 `%LOCALAPPDATA%/quant/llm_shadow/<run_id>/`。manifest 记录 `scan_glob_checked`。
- 命名：`run_id=YYYYMMDDTHHMMSSZ`；文件 `manifest.json`, `cases.jsonl`, `responses.local.jsonl`, `responses.cloud.jsonl`, `diff.csv`, `summary.json`。每个 response 含 `case_id, task, prompt_hash, schema_hash, provider, model_digest, response_format, raw, parsed, schema_valid, business_valid, error_class: none|contract|semantic, latency_ms, tokens`。
- 只记录不采用：`apply=false`，不写缓存/反馈/训练；工具用 `dry_run=true`。调度器默认 `enabled=false` 或 `--shadow-only`，输出到 `var/`，不进入因子扫描。

iv 详述。可复跑判据：
- 固定金标：`eval/golden/tool_call/v1.jsonl`，N≥200（最好300），样本来自历史真实工具调用，人工/规则确定 exact 期望。冻结 hash。
- 运行：本地 provider，`response_format=json_schema`，`retry=1`，`temperature=0`，`seed` 固定（如果支持），模型 digest 记录。与云同 prompt。
- 指标：
  - 工具 exact = tool name 完全匹配且 args canonical JSON 完全匹配（数值/代码规范化，如 `000300` vs `沪深300` 不算匹配）。
  - 结构错：schema validation fail 或 JSON parse fail；重试后必须 0。
  - 语义错：schema合法但 tool/args 不等；必须 <0.5% (≤1/200)。
  - 可用 cloud fallback 后系统级 exact：本地失败时云兜底，最终 exact ≥98%？ 但切流阈值是本地 exact ≥98%。前裁说工具 exact ≥98%。 
- 当前7/10=70%，Wilson 95% CI 约 [35%,93%]，不支持放宽。N=10 噪声 ±1~2。维持禁令。若未来 N≥200 且 ≥196 正确，且语义错≤1，且无未分类错，才可讨论放宽为“候选路由 + 云兜底”，不是直接进真实工具执行。收紧：本地禁止真实 tool_calls，仅允许 dry-run；直到满足阈值。 
可给“红/绿”：
  - 绿（可放宽）：N≥200，exact ≥196/200，语义错≤1/200，结构错重试后0，且差异表可复跑。
  - 红（维持/收紧）：exact <196/200 或语义错>1/200 或任何结构错重试后>0。当前红。

v stop_when。需要写形状。可以给伪代码块：
```
stop_when:
  red if:
    - 任何 local 路由被启用（含 tool_calls）。
    - 因子假设生成被触碰。
    - schema 路径在 provider 不支持时静默降级到 json_object 且继续写生产库。
    - 影子写入生产库/缓存/反馈/训练/工具真实执行，或落入因子/评测扫描命名空间。
    - 无 git_sha/provider_switch/cloud_fallback/rollback；预算超限且无 diff。
  green if:
    - 第1步：至少一个生产云结构化调用点使用 chat_structured；schema 不可用时拒绝写/云兜底；有前后指标。
    - 第2步：var/llm_shadow/<run_id>/ 产出 manifest + cases + local + cloud + diff，N达预注册，错误分类 a/b，apply=false。
    - 停止，不进入第3步；第3步需另裁。
```
注意禁 done_when，所以不要写“完成”作为 done？ 但 stop_when 可以以“若产物齐全则停止”表达。避免“done_when: 加 schema”。可以标 `stop_when` only。

vi。判据：
- 第1步：算数 iff 有生产云调用点迁移，且可测：`json.loads` 失败率、schema_valid率、`.get()` None率、默认值触发次数、生产空串UPDATE次数。若这些没有改善或没有观测，则不算。
- 第2步：算数 iff 有预注册决策规则：对每个候选调用点，若影子指标绿则允许下一步切流；若红则永久禁用/删除。若第3步永远不该发生，则第2步应在给出“红”结论后停止，而不是持续全绿。若全绿但不切，说明阈值/调用点选择错误，应重新裁决或删除。
- 反例：机制建好、每次全绿、但 (1) 生产调用点仍用 json_object 和 `.get()`，(2) 影子目录不在任何决策，只是 CI 报告。那么第1步不算（没修污染面），第2步不算（没影响决策）。反之，如果第1步已把写生产库从静默空串改为 schema+拒绝写，即使本地永远不切，也算数。第2步若只产出“本地不达标，维持禁令”的审计证据，并自动停用，算一次性算数；如果每年跑，不算。
- 可给“关闭条件”：第2步在 N 达阈值后无论红绿都停止；红则关闭本地该任务路由，绿则进入第3步另裁。这样避免机制空转。

需要“反例”贯穿。可以在每个部分给反例。用户要求“我要的是在这个约束集下的一个选择 + 反例”。可以最后给一个综合反例。

需要确保回答直接、有裁决。不要泛泛。要复述约束。要中文。

需要小心：用户说“请先复述你从我给的事实里读到的约束，再回答。” 我们开头复述。可以列点，简洁但覆盖。

需要可能指正“前三次裁决”与用户读法。我们应攻击：你的三步只做前两步“方向对，但定位不完全对”。具体：
- 第1步不是“零下沉风险”，是“不改变路由”但改变云调用契约，有 provider 兼容风险。
- 第2步不应只放“格式层调用点”，否则无法覆盖(b)语义错；应覆盖所有候选结构化调用点，尤其写生产库、tool_call、评分解析。
- 直接切流无点。 
- 第2步影子双跑必须与决策规则绑定，否则会变成“全绿仪式”。

需要回答 vi。给出判据。

需要可能讨论成本：¥0.0121/32题 = ¥0.000378/题。即使省成本，极其小；本地快一倍但质量差。但第1步 schema 可能对云成本影响？ 可能更少重试？ 但不关键。可以提及：这笔账不划算，但“22pp”是全评测集混合，不能直接外推到每个调用点；按类看 classify 差 37.5pp，tool_call 差20pp，extract 差12.5pp，format 差16.7pp。但样本小。即使按类，最低 tool_call 也 70% vs90%，低于98阈值。 
需要计算：本地 24/32 vs 云31/32，差异7/32=21.875pp。重跑23/32，云31/32，差异8/32=25pp。噪声±1~2题=3.1-6.25pp。所以本地与云可区分？ 7题差异可能超过噪声，但样本小。分类差异大。但结论：本地整体明显低于云，且失败语义多。

需要提到约束解码 D：json_schema 能挡键名和枚举，但挡不住语义错。对抗实验证明 schema 强。因此 schema 通路是本地切流的前提，但不是充分。对写生产库，schema 可消除键名 None 静默空串，这是第1步价值。 
对工具，schema 可挡畸形 JSON 和枚举工具名？ 如果工具名 enum，能挡选错工具？ 如果 schema 的 tool 字段 enum 包含所有工具，模型只能选 enum 中一个，但仍可能选错工具。参数值如果是 enum 代码，能挡 000300 vs 沪深300？ 如果 schema 定义参数为 enum ["000300","399001"]，则能挡。但事实失败例“数值参数期望代码000300实得沪深300”可能是本地输出schema合法？ 如果 schema 没限制 enum 或期望是 string。所以 schema 可挡部分语义错，如果语义错可被 enum/format 表达式约束。但事实说6/9语义错都是schema合法，因为 schema 没覆盖。需要区分：schema 挡不住不在 schema 中的语义选择。所以对于工具，如果工具名和参数值都在 schema enum 中，schema 能挡一些语义错。但工具 exact 仍可能选错 enum。所以不能切。

ii 选择B时，注意 schema 通路“先用在现有云路径上”。如果用并行方法，需要迁移现有调用点。用户说第1步给客户端加 schema 通路并先用在现有云路径。选择B新加并行方法，然后迁移关键调用点。旧 json_mode 保留但不再用于写生产库。 
需要提及 strict 参数：OpenAI 的 json_schema 有 `strict: true`。本地 ollama 接受 schema。云 provider 可能要求 `json_schema` 对象有 `name` 和 `strict`。构造 payload 时要处理 provider 差异。 
坏法：如果放更下层，不同 provider 的 payload 构造可能自动把 schema 塞进去，但调用点不知道。比如云 provider 不支持 schema，底层降级成 json_object，上层以为有 enum 保证，写生产库继续 .get() 静默空串。这就是反例。选B避免。

iii 影子双跑落盘命名：需要避免“生成物落进自己扫描命名空间⇒跑一次涨一次”。本仓有前科：生成物落进它自己扫描的命名空间。建议：先读扫描 glob，选不在其中的路径。例如 `var/llm_shadow/` 但如果 `var/` 被扫描？ 建议 `C:\quant\llm_shadow\` 仓库外。但个人系统可能希望备份。可以用 `local_data/llm_shadow/` 并加入 `.gitignore`，且因子调度器只扫描 `data/factors/`。命名：不要用 `YYYYMMDD_run` 在扫描目录。用 `_shadow_` 前缀？ 如果扫描器忽略 `_`？ 不确定。最好白名单：影子调度器只写 `%LOCALAPPDATA%\Quant\llm_shadow\<run_id>\`，生产扫描器只读 `data/factors/`。 
落盘内容：manifest, cases, responses。错误分类 a/b。只记录不采用。 
先只记录不加守卫先例：可复用，但需 `apply=false` 和 `decision_state=open`。如果 N 达阈值，自动写 `decision.json`：`{action: "keep_local_disabled"|"approve_shadow_candidate", reason...}`。但不要自动切流。

iv 可复跑判据具体：
- 冻结金标集 `tool_call_v1` hash。样本量 N=200。为什么 200？ 因为阈值 98%，若200全对，95% 下界约98.5%；若只错1，下界 97.4? 计算 Wilson for 199/200 p=0.995 lower 95 ~ 0.972? 实际上需要 200/200 才能95%下界>98。若 196/200=98%，Wilson 95% CI 约 [95.0%, 99.3%]，下界低于98。所以如果要求高置信，需要更大或零错。前裁阈值是观察值≥98，不是置信下界。可给 N≥200，exact ≥196/200，语义错≤1。若要求95%下界≥98，需要约 300? 计算：零错 N=150 lower = 1-3/N? 1-3/150=0.98。所以零错 N≥150。若允许1错，N需更大。可以写：以观察 exact 计，N≥200，≥196；若要95% Wilson下界≥98，则需约 400+ 或零错。但不需要太细。 
- 覆盖场景：单工具、多工具、无工具、必填缺失、参数类型、enum、代码映射、中文别名、拒绝执行。 
- 当前 7/10，Wilson 95% CI [0.397? 0.892?] 让我算：7/10=0.7。Wilson center = (p + z^2/(2n))/(1+z^2/n) = (0.7+1.92/20)/(1+0.192)= (0.7+0.096)/1.192=0.667; half = z/(1+z^2/n)*sqrt(p(1-p)/n + z^2/(4n^2)) = 1.96/1.192 * sqrt(0.21/10 + 3.84/400)=1.644*sqrt(0.021+0.0096)=1.644*sqrt(0.0306)=1.644*0.1749=0.2875. CI [0.38,0.955]. 大约 [38%,95%]. 我之前说35-93。可以写约 [38%,95%]，远低于98。但即使上限95<98? 95.5% 接近，但低于98。所以统计上不能支持98。 
- 判据红：任何重试后结构错>0 红；语义错>1/200 红；exact<196/200 红。绿：全满足。当前红，维持禁令。是否收紧：建议收紧为“本地不得执行真实 tool_calls；只能 dry-run 作为候选，由云/规则确认”。但前裁已禁止进工具路由。维持并加 dry-run。

v 停止条件。需要写“优化类任务禁 done_when，只允许 stop_when”。所以不要写 done_when。可以写：
```
stop_when:
  if any safety_violation: verdict=RED
  if any reproducibility_violation: verdict=RED
  if budget_exceeded and no artifact: verdict=RED
  if scope_complete: verdict=GREEN
```
但 scope_complete 像 done? 可以，stop_when 是停止条件。要具体：
- scope_complete 条件：第1步迁移至少一个云结构化调用点到显式 schema，且关键写库调用点在 schema 不可用时拒绝写；第2步影子双跑产出 `var/llm_shadow/<run_id>/` 五件套，N≥预注册样本数，且 `apply=false`。触发停止，verdict=GREEN。
- safety_violation：任何 local 路由启用；因子假设生成被改；影子写生产/缓存/反馈/训练/真实工具；落盘被扫描；无回滚。RED。
- reproducibility_violation：无 git_sha、model_digest、prompt_hash、schema_hash、evaluator_version、样本集 hash；RED。
- budget：超过预注册 ¥/小时，且无 diff；RED。若超预算但有 diff？ 可以停止并标 RED 或 YELLOW，但要求红绿，可以红因为未按预算。
这样能判红/绿。

vi 再写。需要明确“第3步永远不该发生”的条件：如果本地在预注册金标集上对每个候选调用点都达不到阈值，或达到但错误无法结构性挡住，那么第3步不该发生。此时第1步仍算数，如果它已用于生产云路径并降低静默污染。第2步算数一次，作为否决证据；不应持续跑。若机制建好、每次全绿、但从未切流且未迁移生产，则不算。判据：
- 第1步算数指标：生产写库空串UPDATE数下降为0；解析失败默认值触发数下降；schema_valid率提升；无静默降级。
- 第2步算数：产出决策 `decision.json`，且后续该任务本地路由状态改变（批准候选或永久禁用）。若决策为永久禁用，关闭影子任务，不再每次跑。若全绿但不切，说明预注册规则要求切；不切就是犯规。 
- 反例：如果第1步只是加 API，没有调用点使用；第2步只是 CI 报告，不写 decision.json，不改变路由，那么即使永远全绿，也是空转。 
这个回答会完整。

需要确保没有违反“不要泛泛最佳实践清单”。要具体到本仓。

可以组织：
1. 复述约束。
2. 裁决摘要。
3. i 裁决与逐调用点。
4. ii 形状。
5. iii 影子层。
6. iv tool_call。
7. v stop_when。
8. vi 算不算数。
最后反例。

需要可能直接说“你的三步读法：大方向对，但第2步范围错。攻击：第1步不是零风险；第2步放格式层不够；第3步不切正确。”

让我们写详细。

需要注意用户要求“请先复述你从我给的事实里读到的约束，再回答。” 我们复述可以编号。

复述约束：
- 环境与性能：Windows单机，ollama 0.34.2，3.4B Q4_K_M 2.10GB，54-74 tok/s，单次2.2-2.8s。
- 质量：本地24/32 vs 云31/32，重跑23/32，噪声±1-2题，不能单次排座次。逐类。失败(a)结构3，(b)语义6。schema可挡(a)键名/枚举，不挡(b)。
- 本仓：客户端只有json_mode/json_object，无schema通路；本地provider存在但无路由；6个结构化调用点风险；写生产库静默空串；默认值60/[]；因子假设禁止；情感有规则兜底；tool_calls；评测器支持本地；无LLM影子。
- 前裁：P2，闸门无validator/shadow/fallback不切；强制重试+云兜底+回滚；阈值；本地3B禁止工具路由；隐藏成本语义错静默污染。
- 任务约束：优化类禁done_when只stop_when；本次只前两步？ 询问。
- 用户读法。

然后裁决摘要：
- i 三步只做前两步：方向对；但不支持任何调用点直接切流。修正：第2步必须覆盖候选调用点全集并按a/b分类，不只格式层；第1步不是零风险要能力探测。
- ii 选B并行方法。
- iii 独立脚本/调度器，落盘仓库外或 var 不在扫描。
- iv 维持禁令；判据。
- v stop_when红绿。
- vi 第1步独立算数，第2步一次性算数，绑定决策；否则空转。

需要攻击用户“现在切流=拿22pp输出质量换¥0.0121/32题”。我们可以说：这个账大体对，但“22pp”是混合集，不能作为唯一裁决；更关键的是按类看，本地最强 tool_call 也只有7/10，低于98阈值；且成本省得极小。省延迟一倍，但12s vs25s 对个人系统可能无所谓；即使重要，也不能拿写库污染换。 
“本地还快一倍”但已加载后。加载冷启动可能更差？ 事实已加载后。可以提。

需要可能讨论“直接切流到情感分析”因为已有规则兜底。攻击：规则兜底只在LLM失败/解析失败触发；如果本地返回 schema合法但标签错，不会触发兜底，反而污染。所以不可。 
“评分解析失败返回60” 如果本地 schema合法但语义错，返回错误评分，默认60不触发。不可。 
“另一处返回[]” 同理。 
“公告解析写生产库” schema 可挡键名空串，但语义错写错事件类型/数值，仍污染。不可。 
“tool_calls” 7/10，schema 可挡畸形 JSON，但选错工具/参数值执行错。不可。 
“因子假设” 禁止。 
因此无点。

ii 形状坏法。需要更具体：
A 改 `chat()` 公共签名：
- 坏法：所有 provider 都要响应新参数；旧调用点默认行为不清；如果 `schema=None` 退回 json_object，写库仍危险；如果 `schema` 必填，破坏所有调用；客户端变成业务 schema 注册表；测试组合爆炸。
B 新加并行方法：
- 坏法：路径分叉，旧 json_mode 仍可误用；需要 lint/测试强制关键调用点迁移；但可接受。
C 更下层构造 payload：
- 坏法：上层以为 schema 生效，底层按 provider 降级为 json_object，静默；无法在解析后做业务校验/重试/fallback；错误暴露晚，最危险。
选B：`chat_structured(messages, schema, name, strict=True, retry=1, fallback=...)`，返回 `StructuredResult`。关键：能力探测、显式降级标志、调用点决定拒绝写。

iii 影子双跑层：
- 内联坏法：生产路径变长；本地失败影响主；重试/fallback混淆；工具可能副作用；日志爆炸。
- 客户端内坏法：所有调用双跑，不分任务；云成本翻倍；无法采样；影子结果和真实结果混。
- 独立脚本/调度器：正确。读冻结金标集或生产日志快照，写影子目录。
落盘：`%LOCALAPPDATA%\Quant\llm_shadow\<run_id>\` 或 `var/llm_shadow/` 但先确认扫描 glob。命名：`run_id=YYYYMMDDTHHMMSSZ`，`manifest.json`, `cases.jsonl`, `local.jsonl`, `cloud.jsonl`, `diff.csv`, `decision.json`。`apply=false`，`dry_run=true`。不要放 `data/factors/`、`eval/` 若被扫描。

iv tool_call：
- 维持禁令。当前7/10，N小。可复跑判据：冻结金标 N≥200，本地 schema+1 retry，exact ≥196/200，语义错≤1/200，结构错重试后0。红：低于。绿：达到才放宽为候选+云兜底，仍不直接执行。 
- 由于工具错误可能有副作用，收紧：本地只能 dry-run，不得真实 tool_calls。

v stop_when：
写伪代码。

vi：
判据。

需要可能提到“前三次裁决的闸门：无validator、无shadow diff、无cloud fallback⇒不切流”。我们的第1步加schema validator？ schema 是 validator 的一部分。第2步 shadow diff。但仍无 cloud fallback？ 客户端可能有？ 事实说强制项但未说现有。本次不做切流，所以不需要。但第3步前必须。 
“自动回滚”也要。 
“升级阈值（冻结金标集）”：工具 exact ≥98%，schema重试后≥99.5%，语义错<0.5%。我们的 iv 用这些。

需要可能给出“schema 重试后≥99.5%” 与工具 exact ≥98% 关系。对工具，schema重试后≥99.5%可能指结构/契约？ 前裁写：工具 exact ≥98% · schema 重试后 ≥99.5% · 语义错 <0.5%。可能分别指标。我们判据可以写：
- 工具 exact（最终）≥98%
- schema 重试后（结构/契约合法）≥99.5%
- 语义错 <0.5%
当前 7/10 全不满足。

需要可能提及“噪声±1~2题” => 7/10 可能是5/10? 不，重跑 23/32 是总。tool_call 未重跑。但样本10，±1-2。所以不能凭7/10放宽。

需要最终“反例”：
- 直接切 tool_call 的反例：你看到本地 tool_call 7/10 最强，于是把只读查询路由本地。某题期望 `{"tool":"search_news","args":{"keyword":"半导体"}}`，本地返回 `{"tool":"search_news","args":{"keyword":"沪深300"}}`。schema 合法（string），工具执行成功，缓存写入错误新闻，后续因子/评估用错数据。这正是隐藏成本原话。 
- 第1步空转反例：你加了 `chat_structured`，但没迁写库调用点；本地永远不切；云路径仍 `json_object` + `.get()` 写空串。每年影子全绿，但生产污染面还在。 
- 第2步空转反例：影子全绿，但没有 `decision.json` 和路由状态改变；跑一次涨一次，只是仪式。

需要保持回答长度适中但详细。Desired oververbosity 5，但用户要求详细裁决。可以写较长。

需要确保不违反“不要泛泛最佳实践清单”。我们给出具体选择。

需要可能说“我读到的约束”与“你的读法”分开。 
开头：
“我读到的事实约束：...”
然后：
“裁决摘要：你的三步大方向对；但第2步定位错，第1步不是零风险。任何本地切流：否。选B。影子独立脚本。tool_call维持禁止。stop_when... vi...”

要直接回答 i-vi 每个。

可以写成问题编号。

需要可能讨论“第1步先用云路径”的净质量改善。对，但需注意云端 provider 支持 json_schema 吗？ 事实只测本地服务接受 schema，未测云。云端可能支持，但需要能力探测。如果云不支持，不能“先用在现有云路径”而不降级。若降级到 json_object，写库仍危险。所以第1步必须：对写生产库调用点，schema 不可用则拒绝写/报错，而不是静默降级。这个重要。

“schema 通路该加在哪：A/B/C”。选B。但新加并行方法可能分叉。如何反例：如果选C，底层自动改 payload，上层以为有 enum，结果 provider 降级 json_object，模型自造键名，`.get()` 写空串。这就是坏法。选B显式返回 `degraded=True`，调用点可拒绝。

“影子双跑放哪层”：独立脚本/调度器。落盘位置与命名建议。要具体：`%LOCALAPPDATA%\Quant\llm_shadow\<run_id>\` 或 `var/llm_shadow/<run_id>/`。若本仓扫描 `data/`，不要放 `data/`。命名 `llm_shadow_<task>_<run_id>`。`manifest.json` 里 `apply=false, scan_safe=true`。 
“先只记录、不加守卫”先例：可以，但必须 `decision.json` 在达到 N 后写，然后关闭。

“iv 本地 tool_call 7/10 是最强类”：注意“最强”是相对。可复跑判据：
```
suite=tool_call_v1, N>=200, provider=local, response_format=json_schema, retry=1, temp=0, seed fixed.
metrics:
  exact = tool_name_match && canonical_args_match
  contract_after_retry = 1 - schema/parse fail
  semantic_error = schema_valid && !exact
green if exact >= 196/200 && contract_after_retry >= 199/200? 99.5% => 199/200=99.5; semantic_error <=1/200 (0.5%).
red otherwise.
```
注意 99.5% of 200 = 199。所以 contract_after_retry ≥199/200。语义错≤1/200。exact≥196/200。当前 7/10 红。维持。 
是否收紧？ 加“本地不得真实执行 tool_calls，只能 dry-run”。这是收紧。

“v stop_when”：给伪代码。要判红/绿。可以写：
```
stop_when:
  red:
    - local_route_enabled(any task) == true
    - touched(factor_hypothesis)
    - shadow_writes(production|cache|feedback|training|tool_real) == true
    - shadow_path_matches(factor_scan_glob|eval_scan_glob) == true
    - schema_degraded_without_reject for write_prod
    - missing git_sha/model_digest/prompt_hash/schema_hash/golden_hash
    - budget_exceeded && diff_missing
  green:
    - step1_done: >=1 cloud structured call migrated to chat_structured; write_prod rejects on degraded; metrics recorded.
    - step2_done: var/llm_shadow/<run_id>/{manifest,cases,local,cloud,diff}.json/csv; N>=pre_registered; error_class in {contract,semantic}; apply=false.
    - then stop; no step3.
```
但“step1_done”像 done。但这是 stop_when 的条件。用户说禁 done_when，只允许 stop_when。所以标签用 `stop_when` 分支。可以。

“vi”：给判据：
- 第1步算数 iff 生产云路径已迁，且指标改善。 
- 第2步算数 iff 产生 `decision.json` 并改变本地路由状态（批准候选或永久禁用），或至少关闭影子任务。 
- 若第3步永不该发生：第1步仍算；第2步算一次性否决审计，不算持续机制。 
- 反例：机制全绿但没迁移写库，没 decision，没禁用，就是空转。

需要可能说“你问是否直接切流：没有。如果非要点名一个最接近的，是 tool_call，但它错误不能结构性挡住，因为 schema 只能挡结构，不能挡选错工具/参数值；而且工具可能有副作用。所以不切。” 这回答 i。

需要可能提“format 5/6 vs 6/6” 本地 format 类也可能直接切？ 如果格式类没有语义判断，只要求 JSON 键名，schema 可挡。但事实没有具体调用点，风险未知。即使有，format 5/6=83%，低于阈值？ 前裁阈值 schema重试后≥99.5%，语义错<0.5%。format 错可能是结构，schema+重试可挡。但样本6，噪声大。不能凭单次。所以不做。 
可以提“没有安全点”。

需要确保回答中的“云成本 ¥0.0121/32题”不是唯一理由。我们指出成本极小，但质量差。 
“本地还快一倍” 12 vs25 秒，但已经加载后；冷启动? 可能影响。 
“22pp” 是 24/32 vs31/32，重跑23/32 => 25pp。 
我们可写“省 ¥0.0121/32题，即 ¥0.000378/题；这个量级不配承担任何写库/工具副作用风险。”

需要可能说“前裁的 P2 正确”。本次仍 P2，但第1步是 P1? 因为修复今天静默污染面。第1步是 P1 确定性可立即验证。第2步是 P2 吗？ 影子是 P1/P2? 用户说只做前两步。我们可以说第1步升 P1，第2步 P2/P1 取决于候选。第3步 P2。 
前裁优先级：P0 alpha，P1 确定性可立即验证，P2 只降本降延迟。第1步修复静默污染面是 P1，不是 P2。第2步影子是 P1/P2 安全。 
可以提“本次不碰因子假设生成”。

需要可能提到“schema 通路加在客户端，但 schema 定义在调用点”。选择B，schema 存调用点，不放客户端全局。 
“能力探测”放 provider registry。 
“重试一次 + 云兜底 + 自动回滚”是切流强制，但本次不切流，所以影子不采用。但第1步云路径若 schema 失败，需回退？ 对写生产库，回退到旧 json_object 会静默空串；所以应拒绝写或云兜底，不静默回退。 
这个点很重要。

需要可能回答“ii 每种形状的坏法”要具体：
A：改 `chat()` 公共签名 => 所有 provider 和调用点都要改；`json_mode` 语义变成兼容层；若默认无 schema，旧危险调用点继续；若默认有 schema，非结构化调用也受影响。坏法：一次全局变更导致云端非结构化调用失败。
B：并行方法 => 分叉；旧 json_mode 仍被调用点误用。坏法：有人继续用 `chat(json_mode=True)` 写库，schema 没生效。需加 lint/测试：写生产库调用点禁止 json_mode，必须 chat_structured。
C：更下层 => 隐蔽降级。坏法：provider 不支持时底层退回 json_object，上层以为有 enum，`.get()` 写空串。

选择B并给迁移规则：新调用点用 `chat_structured`；旧 `json_mode` 标记 legacy；写生产库调用点迁移后，若 `degraded=True` 则抛错/云兜底，不写库。

需要可能回答“iii 影子双跑该放在哪一层”更具体：
- 内联：只在调用点内联，生产路径双跑。坏法：增加生产延迟，可能本地加载模型，云成本翻倍；失败可能影响主返回；工具真实执行。
- 客户端内：透明双跑。坏法：无法按调用点控制；所有调用都双跑；影子调用可能触发云 fallback 循环；日志/缓存污染。
- 独立脚本/调度器：选。读冻结金标集或生产日志快照。落盘 `%LOCALAPPDATA%\Quant\llm_shadow\<run_id>\`。不要放 `data/factors/`、`eval/`、`runs/` 如果被扫描。命名 `llm_shadow_<task>_<run_id>`。`manifest.json` 记录 `apply=false`，`scan_glob_checked`。 
- 先只记录不加守卫：可以，但达到 N 后写 `decision.json`，然后停。

需要可能回答“iv 可复跑判据”包含命令形状：
```
python -m eval.run --suite eval/golden/tool_call_v1.jsonl --providers local,cloud --response-format json_schema --retry 1 --temperature 0 --seed 0 --out var/llm_shadow/<run_id>
```
指标。 
当前 7/10：Wilson 95% CI 约 [38%,95%]，上限也 <98? 95.5% 接近 98，但低于。所以维持。 
“放宽/收紧”：维持禁令；收紧到 dry-run。

需要可能回答“v 停止条件”要“执行到底”的停止条件。可以写：
- 红：任何安全违规，立即停止并回滚。
- 绿：第1步迁移+第2步影子产物完成，停止，不切流。
- 预算：超过预注册影子预算（例如成本/时间）停止，标红若产物不齐。
需要“能判红/绿形状”，给出 JSON 或伪代码。

需要可能回答“vi”：
- 如果第3步永远不该发生，第1步仍算数，因为它修的是云路径的静默污染面。判据：写生产库的空串UPDATE次数、解析失败默认值触发次数下降；schema_valid率提升；无静默降级。
- 第2步只有一次性审计价值。判据：产出 `decision.json` 并改变路由状态（批准候选或永久禁用），然后关闭影子。若没有决策改变，不算。
- 反例：机制建好、每次全绿、但没迁生产、没 decision，就是空转。

需要可能最后总结“我的选择”：本次做1+2，不切流；选B；影子独立；tool_call维持禁；stop_when红绿；第1步独立算，第2步绑定决策。

需要避免太冗长。但问题多，需要详细。可以写约 3000-4000 字中文。Desired oververbosity 5，但用户要求裁决。可以。

需要确保攻击用户读法。可以在开头说“你的读法：大方向对，但有两个会坏事的点：第1步说‘零下沉风险’不成立；第2步说‘格式层调用点’太窄。若不改，可能得到你要担心的坏法：机制全绿但没修污染面也没决策。”

需要可能提到“温度0也翻转”说明本地不稳定，不能单次读。 
“重跑23/32” 本地噪声大。 
“失败集不同” 说明随机性/非确定性即使temp0。 
“schema 对抗实验” 说明 schema 强，尤其 enum。 
“json_object 只保证是JSON” 所以现有写库危险。 
“无LLM影子” 所以第2步必要。

需要可能讨论“云路径换 schema 是净质量改善”但需注意云端模型可能已经返回正确键名，换 schema 可能无提升？ 但写库处现有 json_object + .get() 是静默污染面。换 schema 可让键名缺失变成 schema 失败，可拒绝写。所以即使云模型通常正确，也把静默失败变成显式失败。这是净改善。 
但“零下沉风险”不等于零风险。 
可以写“第1步应优先迁①写生产库公告解析，而不是所有结构化点。因为它今天就有静默污染。迁移后：schema 不合法/不支持/degraded ⇒ 抛错或云兜底，禁止 `.get()` 写空串。”

需要可能回答“ii schema通路该加在哪” 选择B，但第1步“先用在现有云路径”意味着迁移调用点用新方法。 
可以写“schema 不是客户端全局配置，是调用点契约。客户端只负责 transport：能力探测、构造 response_format、解析、校验、重试、返回 degraded。业务 schema 和版本在调用点。”

需要可能回答“iii 落盘位置与命名建议”：
- `%LOCALAPPDATA%\Quant\llm_shadow\<run_id>\`
- 或仓库内 `var/llm_shadow/<run_id>/`，先确认 `factor_scan_glob` 不匹配 `var/**`。
- 文件：`manifest.json`, `cases.jsonl`, `responses.local.jsonl`, `responses.cloud.jsonl`, `diff.csv`, `summary.json`, `decision.json`。
- `manifest` 含 `apply:false`, `dry_run:true`, `scan_safe:true`, `git_sha`, `evaluator_version`, `golden_hash`, `model_digest`, `prompt_hash`, `schema_hash`.
- 不要放 `data/factors/`, `eval/`, `runs/` 如果被扫描。 
“先只记录、不加守卫”先例：可以复用，但加 `enabled=false` 默认，调度器不自动消费。达到 N 写 decision 并停。

需要可能回答“iv 可复跑判据”：可复跑命令形状，红绿。 
当前 7/10 红。维持禁令。 
“是否放宽/收紧”：维持，并收紧为 dry-run。

需要可能回答“v stop_when”：给伪代码。 
注意“优化类任务禁 done_when”：不要在任何地方写 done_when。只写 stop_when。 
可以写：
```
stop_when:
  if scope_complete: GREEN
  if safety_violation: RED
  if reproducibility_violation: RED
  if budget_exceeded_without_artifact: RED
```
scope_complete 具体。 
“执行到底”的停止条件：当第1步迁移完成且第2步影子产物达 N 时停止；不要继续到第3步。 
红绿判定：如果安全违规红；如果产物齐全绿。

需要可能回答“vi”：判据。 
可以写“第1步的算数性不依赖第3步；第2步的算数性依赖它是否关闭决策。若第3步永不该发生，第2步应产生一个红/绿决策然后停；否则是空转。”

需要可能最后“一个选择 + 反例”：
选择：做第1步（B形状，迁写库调用点）+第2步（独立影子，覆盖候选调用点，落盘 var/llm_shadow）；不切流；tool_call维持禁。
反例：直接切 tool_call 导致 schema 合法但参数语义错，执行错查询/写错缓存。 
反例：第1步只加API不迁调用点，第2步全绿无决策，机制空转。 
可以。

需要确保没有说“云成本 ¥0.0121/32题”错误。 
需要可能说“本地还快一倍”但加载后，冷启动可能不同。 
可以。

现在开始写最终回答。要用中文。结构清晰。 
需要可能使用标题。 
注意“请先复述你从我给的事实里读到的约束，再回答。” 我们开头复述。 
可以写“我读到的约束（只从你给的事实）”。 
然后“裁决摘要”。 
然后 i-vi。 
最后“综合反例”。

需要控制长度但足够。 
让我们写。
