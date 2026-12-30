# DeepSeek 顾问 · 第十九轮（P3 语义集的落地形状）（2026-10-08）

> 提问脚本 `scripts/_ask_deepseek_mc4_round19_20261008.py`（⛔ 未含任何凭据）。
> 触发：用户 2026-10-08「继续推，然后完成LLM所有相关」。
> ⚠ 本轮喂出去的事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混。
> ⚠ 关键新事实：P3 的 60 条**已造好并自证**（good_of 60/60 绿 · 负例 60/60 红 · schema 不合法 60/60 红）；
> 而 `p3_fewshot_v1.json` 的三个 sha256 **全仓无定义** ⇒ 我拒绝自己发明。

## 问

问 DeepSeek（第十九轮）：P3 语义可判别集**已经造好并落盘**，请裁它的【落地形状】—— ⛔ 别和稀泥。

═══ 0. 我喂给你的事实，**逐条标了性质**（⛔ 实测与转述不许混）═══

【本轮当场实测】(命令与输出都在我手上, 可复跑)
F1. 我造了 `evals/frozen/p3_semantic_v1/`：`tasks.jsonl`(60) · `negatives.jsonl`(60) · `labeling_worksheet.md` · `MANIFEST.json`。
    形状 **60 = 30 extract + 30 classify**，**6 个模板 × 10**。生成器 `evals/_gen_p3_semantic_v1.py`。
F2. ⭐ 生成器**自证**跑过：`good_of` 喂 `evals/run.py` 的**真** `_score_extract`/`_score_classify` ⇒ **60/60 绿**；
    每条的「schema 合法但语义错」负例 ⇒ **60/60 红**；
    **schema 不合法**的答案（extract 加一个多余键 / classify 给表外标签）⇒ **60/60 红**。
F3. 6 个模板：extract = `p3ex_t1_hold_pct`(持股占比,由「持有X万股/总股本Y亿股」算) ·
    `p3ex_t2_gap_pct`(跳空缺口%,带符号) · `p3ex_t3_stage`(事件进度,受控词表**写在题面里**)；
    classify = `p3cl_t1_rebalance`(双条件规则) · `p3cl_t2_disclosure`(三档阈值阶梯) · `p3cl_t3_window`(日期规则)。
F4. ⚠⚠ **203 那把尺【没有】 `template_id` 字段（实测 0/203）** ⇒「模板不相交」**只能**用派生代理：
    我实测 203 的派生模板键 = tool_call 23 / extract 45 / classify 6 / format 50 ⇒ **合计 124（≥124）**。
    ⚠ 而转述说「共用 8 模板」——**这两个数对不上**。⚠ 派生键是**代理量**（准则16），只能说「≥124」。
F5. 我用派生口径做了三项机器检查，P3 与 203 **零交集**：字段名集(203 有 45 个) / 标签集(6 个) / 标签词(18 个)。
    ⭐ 并且**喂了靶**：把 P3 形状的一行放进「参考集」⇒ 三条支路**各当场变红**（准则10）。
    ⚠ 但**第一版喂靶是错的**：我喂 203 的一条真 extract 期望它红，它**没红、也不该红**
    （P3 与 203 的 45 个字段集本就全不相交 ⇒「和其中1个不相交」是**恒真**）。
F6. 我造了 shot bank `evals/frozen/mc4_shot_bank_v1.json`：10 条 = extract 5 + classify 5，**取自已冻结的 203**
    （`shots 不从 P3 取`）。选取规则 = 「按**派生**模板键分组，(组内条数降序,键升序) 排，每组取 id 最小者，两类各取前5组」。
    ⇒ 得到 extract = `ex04,ex01,ex08,ex31,ex23` · classify = `cl01,cl26,cl16,cl46,cl41`。
    ⚠ 这条**排序口径原文没规定**（`p3_fewshot_v1.json` 只写「不随机抽」）⇒ 我标成了**补写**。
F7. 作业单 `labeling_worksheet.md`(25062 B) 我**机械核过**：⛔ 不含 `criteria` 整块、⛔ 不含 `expect`、
    ⛔ 不含任何负例答案。它只含 `evals/run.py:build_prompt(task)` 的**逐字输出**（= 模型将看到的同一份 prompt）。
    ⚠ 进一步量：extract 的**数值型**模板（20 条）里，本题块内能原样读到期望值的 = **0/20**。
F8. `p3_fewshot_v1.json` 的 `prompt` 块有三个槽 `system_sha256 / template_sha256 / schema_sha256`，
    ⚠ **全仓找不到它们各自的定义**（我读了 `docs/audit-20261008/p3-fewshot-freeze-optimal-20261008.md` 全文，
    它只写 `<冻结前填>`，⛔ 没写哈希**作用在什么上**）。文件现在 `is_frozen: false`。
F9. 本机跑批环境：ollama 0.34.2 · `qwen2.5-3b-instruct:latest` @ digest `26db174627ab…`(Q4_K_M) · RTX 4060 Laptop 8GB。
    已有 203 那把尺的基线 = `164/203`（tool_call 34/53 · extract 43/50 · classify 39/50 · format 48/50）。

【转述】(来自设计件/顾问, ⛔ 本轮未复现)
F10. 设计件 §6.4.3 逐字要求：类型只造 extract/classify · **锁 N=60** · 配比 30/30 · **6 新模板 × 10** ·
     ⭐负例 = 「每条至少配一个『schema 合法但语义错』的负例，且 `good_of` 必须判错它」 ·
     金标**人给**，`good_of` 只当冻结后的打分器 · P3 模板与训练语料/203/few-shot shots **都不相交** ·
     **P3 必须【先冻结】再让任何模型见它** · `semantic18` 不能进 P3。
F11. 设计件 §6.8 逐字：203 的 ex42/ex44/ex45 那类失败**根因**是「**期望值不由题面决定** ⇒ 不可判」；
    它把 tc15/tc34 归为「期望值不由题面决定」类，落在 KEEP5。
F12. 用户裁决：金标 = **主标注单人 + ≥30 条子集第二人盲标审计**；分歧率 = 分歧条数/子集条数（**分母不剔**）；
    分歧率 > 0.20 ⇒ 按预注册件 `:256` 停。

═══ 1. 我自己的判 + 我认为的疑点（请判对错，⛔ 方向很重要）═══

C1. ⭐ **三个 sha256 该如何定义？** 我**拒绝自己发明**（怕把凭空形状冻进协议件）。
    我的候选：`system_sha256` = 发给模型的 system 消息文本的 sha256；
    `template_sha256` = **prompt 拼装模板**（shots 渲染 + `build_prompt` 的包装串）的 sha256；
    `schema_sha256` = `evals/run.py` 里 `CONTRACTS` 那张输出契约表的 sha256（内容寻址 ⇒ 一改就变）。
    ⚠ 但 harness 还不存在 ⇒ 现在填 = **冻一个我编的形状**。请你判：
    (i) 现在按上定义填（标补写）？(ii) 先建 harness 再填？(iii) 别的定义？⛔ 请点名一个。
    ⚠ 并请说：`same_prompt_required` 这道红条件，**一个 sha256 就够**，还是要三个分工？

C2. ⭐⭐ **P3 的答案「由题面唯一决定」我在几个模板上做过头了吗？**
    F11 说「期望值不由题面决定 ⇒ 不可判」。我按**它的反面**设计：
    `p3ex_t3_stage` 把受控词表**写在题面里**（「进度只能取：计划中/进行中/已完成」），
    classify 三个模板也都把**规则写全**。
    ⚠⚠ **副作用**：`build_prompt` 对 classify 会打印「label 只能取以下之一：A / B / C」
    ⇒ 我实测：**答案一定在题面里**（当然，因为它是选项之一）。
    ⇒ 我判这条泄漏检查在 classify 上是**恒真**的（准则06）。⚠ 但**难度**是不是被削平了？
    请你判：**「规则写全」与「考语义理解」是否冲突**？若冲突，正确形状是什么？

C3. ⭐⭐ **要不要在冻结前量一次基线？** 我知道门⑤ 要在 P3 上算 `net = sum(arm−base) ≥ 6`。
    ⚠ 若基线已在 60 上接近满分（天花板）⇒ 门**退化**、`net≥6` 结构上不可能。
    ⚠ 但 F10 逐字要求「**先冻结再让任何模型见它**」，而 §5 又裁过「**不扫后冻**」
    （理由：一旦在某个集上选了数，那个集就**进过选择通路**，不能再干净地用）。
    ⇒ 我的判：**⛔ 不量**，冻结后第一次跑就是正式基线，⛔ 不因分数难看去改集。
    请你判这个「不量」对不对；⚠ 若你认为该量，请说**怎么量才不算选择污染**（要可执行的判据）。

C4. ⭐ **负例的坏法够不够「语义」？** 我的 60 条负例由**每模板固定的扰动**生成：
    `unit_error`(量级错一位)·`sign_error`(翻符号)·`vocab_swap`(换词表里另一个词)·`wrong_label`(换另一个标签)。
    请你判：这算不算 F10 要的「schema 合法但**语义错**」？⛔ 若不算，请给**每类该配什么坏法**的具体形状。

C5. ⭐ **跑批 harness 的落点**：`evals/run.py` 已经消费 203（`load_tasks`/`build_prompt`/`SCORERS`）。
    新 harness 我倾向**另立** `evals/run_p3.py`（⛔ 不原地改 `run.py`，免得动到 203 那把已在用的尺）。
    请你判落点对不对，以及 **P3 的 prompt 拼装该复用 `build_prompt` 还是另写**。
    ⚠ 关键约束：`same_prompt_required`（base 与 arm 必须喂**同一份** prompt）。

C6. ⭐ 请你**穷举**我还没问到的、会**静默偏掉门⑤**的自由度，每条给一个**会变红**的机械判据
    （⛔ 不要「注意一下」这种不可执行的建议）。

═══ 2. 请你只答这六问 ═══
Q1 = C1（三个 sha256 的定义与分工）
Q2 = C2（规则写全 vs 考语义，是否冲突）
Q3 = C3（冻结前要不要量基线）
Q4 = C4（负例坏法够不够）
Q5 = C5（harness 落点 + prompt 复用）
Q6 = C6（穷举剩余自由度 + 每条判据）
⛔ 别和稀泥：**若你认为我上面某个判断是错的，直接说错在哪、正确形状是什么。**


## 答（逐字，⛔ 未改一字）

裁决如下。⛔ 不绕。

## Q1 = C1：三个 sha256 的定义与分工

**判：你拒绝自己发明是对的；选 (ii) 先建 harness 再填。**  
现在手填三个 sha256 = 把没定义的空形状冻进协议件。正确顺序是：先建 `evals/run_p3.py` 的 prompt 组装/哈希模块，让它从冻结工件计算哈希，再写 `MANIFEST.json`/`p3_fewshot_v1.json`，最后才 `is_frozen: true`。建 harness 本身不需要让模型见 P3。

具体定义我裁成这组，必须写进协议件，不能只口头：

统一 canonical：UTF-8、LF、JSON 键排序、无尾随空白。

- `system_sha256` = `sha256(canonical_bytes(system_message))`，system 消息最终文本。
- `template_sha256` = `sha256(canonical_json({builder:"evals/run.py:build_prompt@<git_blob_sha>", shot_renderer, shot_order_rule, wrapper_bytes}))`。  
  ⛔ 不要 hash 整个 `run.py`，hash “prompt 拼装规格”。
- `schema_sha256` = `sha256(canonical_json({extract: CONTRACTS["extract"], classify: CONTRACTS["classify"]}))`。  
  ⛔ 不要 hash 全 `CONTRACTS`，否则无关 203 schema 改动会污染 P3。
- **另加 `final_prompt_sha256`** = `sha256(实际发给模型的 messages 数组逐字字节)`，按 task × arm 记。

**`same_prompt_required` 一个 sha256 就够吗？**  
够，但必须是 `final_prompt_sha256`。  
三个分工哈希不够：system/template/schema 都相同，仍可能因 shots 顺序、任务替换、换行、角色顺序不同而组装出不同 prompt。  
红判据：base 与 arm 对同一 task 的 `final_prompt_sha256` 不相等，且差异不在预注册 treatment 内 ⇒ 红。

---

## Q2 = C2：规则写全 vs 考语义，是否冲突

**判：不冲突。你把 classify 的泄漏检查判成恒真，这一点对。**  
但这不是 classify 的设计缺陷，是你用了错的泄漏检查。  
语义理解不是“猜隐藏规则”，而是“把题面写全的规则应用到事实证据上”。规则写全保证可判；如果标签只靠标签名/选项表就能选出来，那才是题目坏了。

正确形状：

- 规则、受控词表、标签集合可以写在题面。
- 证据、数值、条件状态不能以答案形式写在题面。
- expected 必须由“证据 + 规则”唯一推出。
- classify 的 `label 只能取 A/B/C` 不是泄漏；所有闭标签分类都这样。

红判据，机械可跑：

1. extract：`normalize(expected) in normalize(prompt)` 且不是查找题 ⇒ 红。  
2. classify：跑 trivial baseline：选第一个标签、最后一个标签、最常出现标签、只读标签名不读证据。任一 baseline 在 30 条 classify 上显著高于随机基线，例如 `> 1/3 + 0.10` ⇒ 红。  
3. 对每条 classify 删除/中性化证据 span；若删证据后仍能唯一推出原 expected ⇒ 红。  
4. stage 类：受控词表可写在题面，但实际状态词出现在题面 ⇒ 红。

---

## Q3 = C3：冻结前要不要量基线

**判：不量。你的“不量”对。**  
冻结前任何模型见过 P3，都违反 F10。不要跑 base，不要跑 arm，不要看错误样本，不要看模型分数。  
冻结后第一次跑就是正式基线。即使 60/60 天花板，也不能回头改 P3。  
若天花板导致门⑤退化，只能判“该模型上不可评估/门⑤无结构空间”，不得用这个结果去调 P3。

红判据：检查运行日志时间戳。  
若任一模型请求早于 `MANIFEST.json` / `p3_fewshot_v1.json` 的 `is_frozen: true` ⇒ 红。  
唯一允许的冻结前“量”是模型-free 检查：scorer、负例、schema 校验、生成器重放。你已经做了。

---

## Q4 = C4：负例坏法够不够

**判：作为 F10 逐字最低要求，算；作为“语义可判别集”的充分负例矩阵，不够。**  
`unit_error / sign_error / vocab_swap / wrong_label` 都是 schema 合法且语义错，形式上满足 F10。  
但它们太固定、太表层。要冻成 v1，我要求每模板至少再补一种“必须读完整规则/操作数/边界”的语义错。

具体坏法形状：

- extract 数值型：持股占比、缺口  
  `operand_swap`：持有股数 ↔ 总股本  
  `denominator_error`：总股本当流通股/反之  
  `period_error`：上一期 ↔ 本期  
  `condition_ignored`：缺条件仍算  
  `rounding_error`：超出容差  
  `sign_error`：缺口带符号时翻符号

- extract 受控词表 stage  
  `adjacent_state_swap`：计划中 ↔ 进行中  
  `order_reversal`：计划中 ↔ 已完成  
  `condition_ignored`：少一个前置条件仍标已完成  
  `entity_swap`

- classify 双条件  
  `single_condition_only`：只满足一条件就判通过  
  `AND/OR` 错  
  `threshold_boundary_off_by_one`  
  `wrong_label`

- classify 阈值阶梯  
  `adjacent_tier`  
  `boundary_equality`：≥ vs >  
  `wrong_direction`  
  `missing_tier`

- classify 日期窗口  
  `inclusive_exclusive_error`  
  `start_end_swap`  
  `adjacent_window`  
  `calendar/timezone`  
  `wrong_label`

红判据：  
每条 negative 必须 schema-valid 且 scorer red；任一 negative 不红 ⇒ 红。  
若每模板负例类型只落在 `unit/sign/vocab/wrong_label`，缺 `condition/operand/boundary` 覆盖 ⇒ 红。

---

## Q5 = C5：harness 落点 + prompt 复用

**判：落点对：另立 `evals/run_p3.py`，不要原地改 `evals/run.py`。**  
203 那把尺已经在用，别动。

**P3 prompt 拼装：复用 `build_prompt`，不要另写。**  
F7 的 worksheet 就是 `build_prompt(task)` 逐字输出。你另写一份 assembler，模型看到的 prompt 就和 worksheet 分叉。  
若必须加 shots，另立显式 `render_p3_prompt(task, arm)`，但 task body 必须调用 `build_prompt`，shots 只作为预注册的外层包装，并记录每 task 每 arm 的 `final_prompt_sha256`。

`same_prompt_required` 红判据：  
base 与 arm 对同一 task 的 `final_prompt_sha256` 必须相等，除非差异正是预注册 treatment。  
若 arm 是 few-shot 而 base 不是，那 base/arm 不可能同 prompt；这个门⑤在“同 prompt”约束下不成立。必须让 base 也吃同一 shots，或把 few-shot 另列为预注册对照。

---

## Q6 = C6：剩余会静默偏掉门⑤的自由度

每条都是前置 assert；任一触发即红。

1. **模型/解码轴未冻**  
   manifest 缺 `model_digest, quantization, temperature, top_p, seed, max_tokens, stop, ollama_version`；或非处理轴不一致 ⇒ 红。

2. **非确定性输出**  
   同 prompt 重复 3 次输出不一致且未预注册处理 ⇒ 红；`temperature != 0` 且无固定 seed ⇒ 红。

3. **Prompt 字节漂移**  
   base/arm 非处理 diff 非空 ⇒ 红；`final_prompt_sha256` 缺失 ⇒ 红。

4. **Shots 选取/排序/污染**  
   `sha256(shot_bank)` 不匹配 MANIFEST；来源 id 不在冻结 203 列表；shot 派生模板键与 P3 交集非空；顺序不由冻结排序规则重放 ⇒ 红。

5. **任务顺序/跨任务上下文**  
   实际 task_id 序列 ≠ 冻结顺序；单 prompt 含其他 task 的 expected/答案/负例 ⇒ 红。

6. **缺答/解析失败计分**  
   `denominator != 60`；missing 或 parse_error 未计 0 ⇒ 红。

7. **评分器/容差偏移**  
   base/arm 用不同 scorer；任一 negative 或 schema-invalid 为 green ⇒ 红。

8. **格式分混入语义 net**  
   只报总正确，不报 `schema_valid` 与 `semantic_correct`；若 `semantic_correct_net < 6` 而总 net ≥ 6 ⇒ 红。

9. **标签顺序/集合变化**  
   classify labels 规范化排序 sha 与冻结不符；实际顺序非冻结顺序 ⇒ 红。

10. **系统消息/chat template 变化**  
    `system_sha256` 不等；Ollama version、digest、chat template 变化 ⇒ 红。

11. **重试/修复/投票不等**  
    base/arm 的 `attempts`、`votes`、repair、critic 策略在非处理轴不一致 ⇒ 红。

12. **截断/上下文溢出**  
    tokenized prompt ≥ context；任一 `finish_reason=length` 未计 0 ⇒ 红。

13. **金标/审计不合规**  
    label file hash 缺失或晚于首次模型跑；审计子集 < 30；分歧率分母剔除；> 0.20 未停 ⇒ 红。

14. **生成/选择污染**  
    生成或选择 tasks/negatives/shots 时引用 P3 模型分数或 `_score_*` 分支；同 seed 重跑 tasks/negatives hash 不一致 ⇒ 红。

15. **冻结完整性**  
    首次跑前记录 MANIFEST hash；跑后 tasks/negatives/shotbank/fewshot 任一 hash 变动 ⇒ 红。

16. **203/训练污染**  
    F5 字段名集/标签集/标签词交集非空；派生模板键交集非空；训练语料不可验证却声称干净 ⇒ 红。

17. **Gate 公式/arms 漂移**  
    预注册缺 net 公式、arm 列表、阈值；实际计算不逐字等于；跑后增删 arm ⇒ 红。

18. **模板计数/权重漂移**  
    每模板 N ≠ 10；加权非 1；漏模板 ⇒ 红。

19. **环境漂移**  
    base/arm 运行环境 `ollama_version/model_digest/GPU` 不一致且未预注册 ⇒ 红。

20. **提示泄漏**  
    extract：`normalize(expected) in normalize(prompt)` ⇒ 红。  
    classify：删证据后仍能唯一推出 expected ⇒ 红。
