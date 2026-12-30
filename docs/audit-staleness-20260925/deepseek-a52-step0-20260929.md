# DeepSeek 咨询（2026-09-29 · 第二十一轮）：**A52 Step 0（影子通道）的最小正确形状**

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 人类逐字：「**你是我授权点头**」⇒ ⭐ 原本「等你点头」的项现在可**走完流程后自执行** ✓
> ⚠ **我喂它的现状全是本轮当场核过的**（⭐ 包括**纠正了账本里已漂的行号**）。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。
> 
> 【场景】单人-单机 A 股量化系统；一个 Agent 主循环 + 一个人类裁决者；**未上线，paper trading**。
> 
> ════ 一、背景：一条【已裁待执行】的拆步计划 ════
> ⭐ **已裁**（2026-09-23，人类裁决，逐字在案）：把「LLM 直接出股票」改判为「**LLM 出因子表达式**」，
>   但 ⭐ **保留「（LLM + 因子）共同选股」** —— 即 **B 线（因子表达式）为主 + A 线（LLM 直接选股）不废，两者合并** ✓
> ⭐ **拆步（每步自带双向判据）**：
>   · **Step 0 影子通道**：LLM **同时**产 ①股票名单 ②**因子表达式**，两者都落**新表**；
>     判据 = **新表有行** 且 **既有产物 `recommendations_json` 逐字节不变**
>   · **Step 1**：把一个**事实核查器**接进 LLM 路径（⚠ 现在只接在旁白层）；
>     判据 = **喂一个编造的代码必须变红**
>   · **Step 2**：**干掉写死的 `0.5` 常量**；判据 = **不同 prompt 必须产出不同分数向量**
>   · **Step 3**：因子表达式走**既有审判台**（六关 + 家族级错误率控制 + 过拟合检验 + IC/PBO）—— ⛔ 不新造
>   · **Step 3.5**：合并口径 —— ⚠ **默认应是「LLM 名单作为一个信号进既有池」，⛔ 不是旁路加权**
>     （因为既有池有闸门、旁路没有）
>   · **Step 4** 🔴：**打开开关**（`AI_SELECT_ENABLED`）= **交易路径**
> ⭐ **评估口径的硬约束**：⭐ **全程不能用历史回测评估**（⚠ 回测期落在模型知识窗内 ⇒ 有 look-ahead）
>   ⇒ 走**前向影子 + 预注册**；⚠ 连「闸门通过率」也只能当**结构诊断**
> 
> ════ 二、我【当场核过】的现状（⚠ 我纠正了账本里已经漂掉的行号）════
>   · ⚠ **账本里写「某文件 :1143/:1145 是写死的 0.5」—— 那两行现在是【别的代码】** ⇒ ⭐ **行号漂了**，
>     真实现状是：⭐ **已有一个具名常量 `AI_SELECT_FALLBACK_SCORE = 0.5` +
>     一个标签 `AI_SELECT_FALLBACK_TAG = "fallback_no_llm_score"`**，
>     ⚠ 其上方注释逐字：「本次只做**最小改正**（不提分、不改排序、不动交易路径）：**具名 + 标源 + 落日志**」
>     · 「**真正的『给 LLM 赋分』是另一步**（需先定义 LLM 输出的分数 schema），**不在本次**」
>     · 危害那条写得很清楚：⭐ **「『LLM 赋了 0.5』与『我们兜底填了 0.5』在数据里完全同形 ⇒
>       任何分数探针都会【恒绿】」** ✓
>   · ⚠ **开关 `AI_SELECT_ENABLED = False`**（⚠ 故意不放 config，改要改代码）
>   · ⚠ **那个事实核查器**目前只是一个 **lazy property**，⛔ 没接进 LLM 路径
>   · ⭐ **一个「前向影子闸」模块已经存在**（⚠ 独立于本拆步）
>   ⇒ ⭐ **所以：Step 2 做了一半（具名+标源 ✓）；「给 LLM 赋分」、Step 0、Step 1 都没做** ✓
> 
> ════ 三、用户新给的授权（⚠ 这句改变了可用动作集）════
> ⭐ 人类逐字：「**遇到待裁决、设计等问题（注意是等！），你先分析思考，详细内容通过顾问，
> 最终结合你的深度思考，决策最优后执行。（我授权点头）**」
> ⚠ 即：⭐ **那些原本标着「等你点头」的条目，我可以走完这套流程后【自己执行】** ✓
> ⚠ 但 ⚠ 我**仍然**有一条自己的硬规矩：**交易路径的开关不自行打开** —— ⚠ **Step 4 我打算仍然留给他**，
>   ⭐ 请裁决这个保守是否过度。
> 
> ════ 问题 ════
> 【Q1】⭐⭐⭐ **Step 0 的最小正确形状是什么？** ⚠ 约束：
>   · ⭐ 判据已经写死：**新表有行** 且 **既有产物逐字节不变** ⇒ ⭐ **请给一个能满足它的实现形状**
>   · ⚠ 且它必须**同时**为 Step 2 的「分数 schema」**留好位置**（⚠ 因为「给 LLM 赋分」是它的下游）
>   · ⚠ **纯增量可逆**（⛔ 不动决策路径）
> 【Q2】⭐⭐ **「分数 schema」该怎么定？** ⚠ 这是一个**设计**问题（⭐ 正是用户点名要我问的那类）——
>   ⚠ 我要 LLM 为一个股票名单给出**可比**的分数，⚠ 而它**天然不可靠**（⚠ 本项目已实测过它的偏差）
>   ⇒ ⭐ **是否应该根本不要求 LLM 出分数？**（🌰 改成**成对比较/排序**，⚠ 或**只用名单+因子打分**）
>   ⚠ 请给判据，⛔ 不要「看情况」。
> 【Q3】⭐⭐ **Step 0 与 Step 1 的顺序** —— ⚠ 账本里写 0 → 1，⚠ 但 Step 1 的判据（喂编造代码必须红）
>   **不依赖 Step 0** ⇒ ⭐ **是不是 Step 1 更该先做**（⚠ 它更小、判据更硬、且是**安全**方向）？
> 【Q4】⚠ **为假条件**：什么观察会证明「先做 Step 0」是错的选择？
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级。
> · ⚠ 我已付代价：「**一条存在但不在任何自动通路上的断言 = 不存在**」·
>   「**判据的粒度不得粗于事实的粒度**」·「**完成不可判定，停止可判定**」·
>   「**半个修复比没有修复更误导**」·「**找到真缺陷 ≠ 修它有收益**」。

### 结论（`content`）

## 结论总表

| 项 | 决策 |
|---|---|
| Q1 Step 0 | **旁路影子双写**：主 prompt/主路径/`recommendations_json` 零改动；新表预留 score schema。 |
| Q2 分数 schema | **不让 LLM 出连续绝对分数**。只出名单 + 排序/成对比较/离散档位；代码映射为分数向量，源标签必须可区分。 |
| Q3 顺序 | **Step 1 先做，再 Step 0，再 Step 2**。账本顺序应改。 |
| Q4 假条件 | 见下。出现任一，先做 Step 0 就是错。 |
| Step 4 保守 | **不过度，正确保留**。交易路径开关不由你自开。 |

---

## Q1：Step 0 最小正确形状

**结论：影子双写，主路径零侵入。若主 LLM 当前不产因子表达式，新开影子 LLM 调用，不改主 prompt。**

### 新表 DDL
```sql
CREATE TABLE shadow_llm_output (
  id INTEGER PRIMARY KEY,
  run_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  agent_loop_id TEXT,
  prompt_hash TEXT NOT NULL,
  model TEXT,
  stage TEXT NOT NULL,
  raw_response TEXT NOT NULL,
  stock_list_json TEXT,
  factor_expr_json TEXT,
  parse_status TEXT NOT NULL,              -- ok | parse_error
  fact_check_status TEXT NOT NULL DEFAULT 'not_run', -- green | red | not_run
  fact_check_detail_json TEXT,
  score_schema_version TEXT,               -- Step 2 预留
  llm_rank_json TEXT,                      -- Step 2 预留
  llm_pairwise_json TEXT,                  -- Step 2 预留
  score_vector_json TEXT,                  -- Step 2 预留
  score_source TEXT NOT NULL DEFAULT 'none', -- none | llm_rank | factor_only | fallback_no_llm_score
  shadow_error TEXT,
  UNIQUE(run_id, prompt_hash, stage)
);
```

### 接入形状
```python
resp = llm_main(...)          # 原主路径，完全不动
main_path_continue(resp)      # 原逻辑继续，生成 recommendations_json

if SHADOW_CHANNEL_ENABLED:
    try:
        shadow_resp = llm_shadow(same_input, extra="同时输出 stock_list 和 factor_expr")
        shadow_writer.write(run_id, prompt_hash, shadow_resp)
    except Exception as e:
        shadow_writer.write_error(run_id, prompt_hash, e)
        # 不抛回主路径，但必须落 shadow_error + 告警，禁止静默
```

### 硬判据脚本
```bash
before=$(sha256sum recommendations_json)
run_agent_once
after=$(sha256sum recommendations_json)
[ "$before" = "$after" ]   # 逐字节不变
sqlite3 db "select count(*) from shadow_llm_output where run_id='...'"  # >0
```

### 可逆
- `SHADOW_CHANNEL_ENABLED=False` 即停。
- 删调用点或删表即回滚。
- 新表只给前向影子闸只读，不接交易路径。

---

## Q2：分数 schema

**结论：不要求 LLM 出连续绝对分数。LLM 只出排序/成对比较/离散档位；分数向量由代码生成，且来源必须可区分。**

### LLM 输出 schema
```json
{
  "stock_list": ["600519", "000001"],
  "factor_expr": ["rank(close/mean(close,20))"],
  "ranking": [
    {"symbol": "600519", "bucket": 1, "evidence_ids": ["fact_12"]},
    {"symbol": "000001", "bucket": 3, "evidence_ids": ["fact_18"]}
  ],
  "pairwise": [
    {"win": "600519", "lose": "000001", "evidence_ids": ["fact_12"]}
  ],
  "score_policy": "no_absolute_score"
}
```

### 代码映射
```python
llm_rank_score = 1 - rank / (n - 1)
score_source = "llm_rank"
```

失败时：
```python
llm_score_json = None
score_source = "fallback_no_llm_score"
```
**禁止再填 `0.5`。**

### 硬判据
1. 两个不同 prompt：
   ```python
   sha256(score_vector_A) != sha256(score_vector_B)
   ```
   否则 Step 2 失败。
2. LLM 失败时：`score_vector_json IS NULL`，`score_source='fallback_no_llm_score'`，探针必须变红。
3. 若 LLM 排序与因子分数 top-k 重合 100% 且 Spearman≈1，则降级为：**只用名单 + 因子打分**，不假装有 LLM 分数。
4. 最终入池：LLM 排序作为**既有池内一个信号**，经既有闸门；不是旁路加权。

---

## Q3：Step 0 与 Step 1 顺序

**结论：Step 1 先做。顺序改为：Step 1 → Step 0 → Step 2。**

### 执行形状
```python
raw = llm(...)
fc = fact_check(raw)          # 不再只是 lazy property
if fc.red:
    reject_llm_output(raw)
    log_red(fc)
    # 自动通路里必须红，不能只写旁白
```

### 判据
喂编造代码，例如：
```text
688999
future_return(close, 1)
```
必须在 LLM 路径中变红，且该红进入自动判定，不是旁白。

---

## Q4：证明「先做 Step 0」是错的假条件

出现任一即错：

1. 必须改主 prompt 才能让 LLM 同时产股票名单和因子表达式，且导致 `recommendations_json` 字节变化。
2. 新表行无法与主路径 `run_id / prompt_hash` 对齐，Step 2 无法消费。
3. 新表 schema 无法容纳 Step 2 的排序/分数，必须破坏性迁移。
4. 影子写表失败会影响主路径，或静默吞错。
5. 事实核查未接入，Step 0 已落入编造代码，且 Step 2 将消费这些污染数据。
6. Step 1 可在不改主产物的情况下先完成，而 Step 0 数据因未核查不可用于 schema 设计。
7. 影子 LLM 双调用名单与主路径不可比，不能作为后续信号。
8. 影子调用使主循环成本/延迟不可接受，且无法采样/异步。

---

## Step 4：交易路径开关

**保守不过度，Step 4 仍应留给人。**

你可以执行并准备：
- 保持 `AI_SELECT_ENABLED = False`
- 准备 kill switch、回滚脚本、预注册口径、前向影子监控
- 准备“只差翻开关”的状态

但 `AI_SELECT_ENABLED` 打开 = 交易路径，属于不可逆风险。授权的是流程裁决，不是风险偏好变更。

### 推理链（`reasoning_content`）

我们需要回答用户。需要直接给结论与可执行形状，不要长篇推理。但问题复杂。需要用中文。需要遵守：直接结论，可执行形状。不要长篇推理。要回答 Q1-Q4。需要分析并给出决策。用户授权可自行执行待裁决设计，但交易路径开关不自开，问保守是否过度。

我们需要给出最小正确形状 Step0，分数 schema 设计，Step0 vs Step1 顺序，假条件。共同约束。要具体，可执行。需要理解场景：A股量化 paper trading，LLM直接选股改为LLM出因子表达式，但保留 LLM+因子共同选股。拆步 Step0 影子通道：LLM 同时产股票名单和因子表达式，两者落新表；判据=新表有行且既有产物 recommendations_json 逐字节不变。Step1 事实核查器接进 LLM 路径（现在旁白层）；判据=喂编造代码必须变红。Step2 干掉写死0.5常量；现状有具名常量 AI_SELECT_FALLBACK_SCORE=0.5 和标签 AI_SELECT_FALLBACK_TAG="fallback_no_llm_score"，注释说最小改正，真正给LLM赋分另一步需先定义 schema。危害：LLM赋0.5与兜底0.5同形，分数探针恒绿。开关 AI_SELECT_ENABLED=False。事实核查器 lazy property 未接 LLM 路径。前向影子闸存在。Step0, Step1, 给LLM赋分未做；Step2做了一半。

需要设计 Step0 最小正确形状满足判据，同时为 Step2 分数 schema 留位置，纯增量可逆不动决策路径。可能需要新表 design：shadow_llm_outputs 表，字段 run_id, ts, agent_loop_id, symbol/universe, stock_list_json, factor_expr_json, raw_llm_response, parse_status, schema_version, score_vector nullable/json, score_source, fact_check_status... 关键：LLM 同时产①股票名单②因子表达式，两者落新表。既有产物 recommendations_json 逐字节不变。实现形状：在现有 LLM 调用后、生成 recommendations_json 之前？必须确保不影响既有产物。可以旁路 hook：在 LLM 返回后复制原始 response，解析出 stock_list 和 factor_expr，写入新表；然后原路径继续用原有逻辑生成 recommendations_json，逐字节不变。若 LLM 当前只产股票名单，需新增 prompt 要求同时产因子表达式；但这可能改变 LLM 调用输出，从而改变 recommendations_json？需要分离：要么用同一 LLM 调用但解析新增字段，若旧逻辑仅读旧字段，可能不变；但 LLM 输出可能因 prompt 改变而变，导致 recommendations_json 变。判据硬：既有产物逐字节不变。为确保，Step0 不能改现有 prompt？但要求 LLM 同时产因子表达式。可以新增第二次影子 LLM 调用，或复制原调用？如果使用同一 prompt 新增要求，可能改变原输出。为满足逐字节不变，最安全：保持现有 LLM 路径完全不变；另开影子调用（同输入+额外指令）专门产股票名单+因子表达式，落新表。但这样 LLM 名单可能与主路径不同。Step0 是影子通道，可以。或者如果希望同一调用，需要 feature flag：影子模式不改变 prompt，只把已有 LLM 原始响应落表，并另起一次影子调用产因子表达式。判据新表有行，既有产物不变。纯增量可逆。为 Step2 分数 schema 留位置：新表预留 score_vector_json, score_schema_version, score_source, pair_compare_json, rank_json 等 nullable。并且记录 raw response，便于后续回填。实现：新增模块 shadow_channel.py，DB migration 新增表，调用点用 try/except 包裹，失败只写 shadow_error，不抛到主路径？但“不许静默降级”：失败要落日志/表，且主路径不受影响。可逆：feature flag SHADOW_CHANNEL_ENABLED=False/True，删除调用/表可回滚。但用户说开关故意不放 config 改代码？那是 AI_SELECT_ENABLED。影子开关可以 config/env? 最好明确。不动 recommendations_json：通过测试哈希或字节快照。判据可执行：跑一次主循环，SELECT count(*) FROM shadow_llm_outputs > 0；sha256(recommendations_json) before/after 相同。注意逐字节：读取文件 bytes 或 DB text，比较 SHA256。

Q2：分数 schema。LLM 天然不可靠，是否不要求 LLM 出分数？应结论：不要求绝对分数；要求成对比较/排序，且只作为弱信号进既有池，并且必须与因子分数分离。给出判据。需要设计：LLM 输出 schema 可以是：股票名单 + 对每只股票只输出离散档？但成对比较可能 O(n^2)。A股名单可能几十。可以要求 LLM 输出排序列表和置信标签，不输出数值。或者要求输出 pairwise 相对偏好？需要可比。可比分数向量是 Step2 判据：不同 prompt 必须产出不同分数向量。如果只用名单+因子打分，不同 prompt 可能名单不同导致因子打分向量不同。但 Step2 说干掉写死0.5，给 LLM 赋分需先定义 schema。判据 Step2：不同 prompt 必须产出不同分数向量。我们可以设计：LLM 不直接出连续分数，而是出“排序 + 档位（强/中/弱） + 理由引用证据ID”。映射为分数向量由代码做，如 rank percentile 或 Borda count，然后用因子分数合并。这样分数来源可追溯，fallback 标签不同形。关键：要 LLM 为股票名单给可比分数。方案：
- 不要求 LLM 给绝对收益/概率/0-1分数。
- 要求输出：候选股票列表，按偏好降序；对每只给离散档位 {1,2,3} 或 pairwise 选择；每个判断必须带 evidence_span/事实核查通过的代码/因子表达式ID。
- 代码将排序转为分数向量：score_llm = 1 - rank/(n-1) 或 Borda；若缺排名则 NULL + fallback tag，不得填 0.5。
- 最终入池分数 = 因子表达式分数（主）+ λ * LLM 排序分数（弱），但 Step3.5 说默认应是“LLM名单作为一个信号进既有池”，不是旁路加权。所以也许最终不是简单加权，而是 LLM 名单/排序作为信号进既有池的某个 gate/feature。需要讨论：既有池有闸门，旁路没有。所以 LLM 分数应作为候选池内排序特征或 gate 条件，经过既有审判台/闸门。Q2 问“是否应该根本不要求 LLM 出分数？（比如改成成对比较/排序，或只用名单+因子打分）请给判据，不要看情况。” 结论：不出连续分数；出排序/成对比较。判据：
  - 若 LLM 分数无法通过“来源可区分”测试（fallback vs LLM 不同标签/不同分布）则禁止。
  - 若两个不同 prompt 的 LLM 输出排序完全相同且因子分数也相同，则 Step2 判据不满足。
  - 若 LLM 排序与因子分数高度相关/可被因子替代，则只用名单+因子打分。
  - 若 LLM 排序在预注册前向影子中相对因子池有增量信息（例如 IC 或命中率提升）才进池。但不能用历史回测。前向影子+预注册。可以定义结构诊断，不是评估。
  - 至少要求：score_source ∈ {llm_rank, factor, fallback}，禁止 fallback 填任何有效分数，必须 NULL 或独立哨兵，且下游不得把 NULL 当 0.5。
  - 判据硬：构造两个 prompt 产生不同名单/排序，检查 score_vector sha 不同；构造 LLM 失败，检查 score_source=fallback 且 score 为空/哨兵，探针变红。

Q3：顺序 Step0 vs Step1。结论：Step1 先做。理由：更小，判据硬，安全方向，不依赖 Step0。事实核查器接进 LLM 路径可防止编造代码进入因子表达式/股票名单。Step0 会开始落新表，若没有核查，可能落垃圾但不动决策；但 Step1 是安全前置。可执行：先接 fact checker 到 LLM 路径的解析后、落表前/决策前。判据：喂编造代码必须变红。确保不是 lazy property，实际调用。Step0 后做，落表时记录 fact_check_status。顺序：Step1 → Step0 → Step2 schema 落地。但账本写 0→1，可以覆盖？用户说已裁计划，但问是否 Step1 更该先做。我们可回答：是，Step1 先；但需在账本记录顺序变更，理由。Step0 判据不依赖 Step1，Step1 不依赖 Step0。Step1 更安全，防止影子表污染。且 Step1 改动 LLM 路径，可能影响 recommendations_json？如果事实核查器接进路径，如果变红会不会阻断？Step1 判据喂编造代码必须变红。接入 LLM 路径可能改变既有产物？需要确保只做核查记录/拒绝，不改变现有决策？但如果编造代码变红，可能阻止输出，从而改变 recommendations_json。Step1 如果只是校验并拒绝/标记，可能改变。但判据要求安全方向，要接进 LLM 路径。需要设计：事实核查器作为 gate，但默认模式？如果未上线 paper trading，可以接。但判据是喂编造代码必须变红。对真实路径，如果核查失败，应拒绝该 LLM 输出，回退到无 LLM？这可能改变 recommendations_json。但 Step1 判据没要求既有产物不变。Step0 要求既有产物不变。先做 Step1 可能影响现有产物，但可以接受？如果 Step1 接在旁白层，现在只旁白。要接进 LLM 路径，若失败则拦截，这改变决策路径。但计划是未上线 paper trading，可能可以。不过 Step0 判据要求既有产物逐字节不变，如果 Step1 先做，可能改变 recommendations_json 的生成路径，但 Step0 时只要相对当时基线不变。可以。

但用户有一条保守：交易路径开关不自行打开，Step4留给他，问是否过度。我们需裁决。结论：不过度，保留。因为交易路径开关是不可逆风险，授权点头是流程授权不是风险偏好变更。Step4 打开交易路径应人类裁决。可执行：我执行 Step0-3.5，Step4 只准备开关、回滚、预注册、监控、kill switch，等人类点头。若他坚持可给一键开关但不自动打开。回答是否过度：不过度；这是唯一不该自行执行的。但可以准备到“只差翻开关”。

Q4：为假条件：什么观察会证明「先做 Step0」是错的选择？需要给可观察假条件。如果 Step0 先做，但发现：
- 事实核查器未接入，影子表落入了编造代码/不存在的股票/因子表达式，且无法区分/污染下游，导致需要清洗或迁移，说明应先 Step1。
- Step0 的新表 schema 无法容纳 Step2 分数 schema，必须改表；或写表逻辑必须改 LLM 调用/prompt，导致 recommendations_json 字节变化，无法满足判据。
- 实现 Step0 必须改动现有 LLM 调用同一 prompt，导致既有产物不能逐字节不变；或必须双调用引入不确定性，使影子数据无意义。
- Step0 产生的新表行无法与主路径 run_id 对齐，不能用于 Step2/Step3，只是死数据；即“有行但不可关联”。
- 影子落表失败会静默或影响主路径，违反可逆。
- 观察到 Step1 的缺陷更严重：LLM 路径会接受编造代码，若不先修，Step0 落表的数据全部不可信，且后续 schema 设计被污染。
- 时间上 Step1 可以在不改主路径产物的情况下完成？如果 Step1 实施会改变 recommendations_json，而 Step0 判据要求不变，先 Step0 可以建立基线；但假条件：若 Step1 的实施需要 Step0 的原始输出作为回归夹具，则先 Step0 合理。但用户问什么观察证明先 Step0 是错。可给：如果 Step1 的测试不需要 Step0，且 Step0 落表包含未核查输出，且这些输出会被 Step2 消费，则先 Step0 错。或者如果先 Step0 需要新增 prompt 字段，导致 LLM 输出变化，既有产物变，判据失败，说明顺序/形状错。更具体：若发现“新表有行”只能通过改现有 LLM prompt 才能实现，且改 prompt 使 recommendations_json 变字节，则 Step0 先做是错的。若发现事实核查器接入后，影子表的历史行全部需要重跑/作废，则先 Step0 错。

需要给出可执行形状。要直接。可以分节 Q1-Q4。不要长篇推理。需要 maybe 给 SQL schema DDL? 可执行形状。用户要求“直接给结论与可执行形状，不要长篇推理”。我们可以提供简明结论和代码/Pseudo。需要不过长。但需要足够具体。

Let's craft final. Need maybe include Step0 实现形状：

Q1 结论：Step0 = 双写新表 + 主路径零改动；新表字段预留 score。具体：
- 新增表 `shadow_llm_output`：
  ```
  id, run_id, created_at, agent_loop_id, prompt_hash, model, stage,
  stock_list_json, factor_expr_json, raw_response,
  parse_status, fact_check_status, fact_check_detail_json,
  score_schema_version, llm_rank_json, llm_pairwise_json, llm_score_json, score_source,
  shadow_error
  ```
  score 相关 nullable。
- 新增模块 `shadow_llm_writer.py`：
  - `write_shadow(llm_response, run_id, prompt_hash, stage)`
  - 只读原始 response，解析 stock_list/factor_expr；解析失败写 raw + parse_error，不抛到主路径。
  - 绝不参与 `recommendations_json` 生成。
- 接入点：在现有 LLM 返回后、主路径解析前/后？如果解析可能改变？最好在返回后复制一份，然后主路径继续原代码。如果现有 LLM 返回对象可变，深拷贝。
- 若现有 LLM 不产因子表达式：不要改主 prompt。另起影子 prompt/调用？但这可能增加成本。为满足判据，可选：新增独立影子调用，输入同主输入，输出股票名单+因子表达式。或者如果主 LLM 已产股票名单，只让影子调用产因子表达式。关键：主路径 prompt 不变。落表两样都从影子调用获取。这样既有产物不变。但“LLM 同时产 ①股票名单 ②因子表达式”在影子调用中同时产。实现：`SHADOW_LLM_ENABLED` 开关，调用 `shadow_llm(prompt)`，写表；主路径照旧。若成本高可采样。但判据新表有行。纯增量可逆：删除调用/关闭开关/删表。
- 判据脚本：
  1. 跑前 `sha256sum recommendations_json`；
  2. 跑一次主循环；
  3. `select count(*) from shadow_llm_output where run_id=...` >0；
  4. 跑后 `sha256sum` 相同；
  5. 注入写表异常，主路径仍成功且 shadow_error 有记录。
- 为 Step2 留位置：`score_source` 默认 `'none'`，失败 `'fallback_no_llm_score'`，成功 `'llm_rank'`，严禁 0.5。`llm_score_json` nullable。

Q2 结论：不要求 LLM 出连续绝对分数。要求排序/成对比较/离散档位。判据：
- 硬判据：两个不同 prompt 的 shadow 输出 `llm_rank_json` 或 `llm_pairwise_json` 必须能产生不同 `ranking_hash`；否则 Step2 不通过。
- 若 LLM 失败：`llm_score_json IS NULL`，`score_source='fallback_no_llm_score'`，下游必须显式处理；探针必须红。
- 若 LLM 排序可由因子分数完全复现（Spearman ≈1 或 top-k 重合=100% 在预注册窗口），则降低为只用名单+因子打分，不赋予 LLM 分数。
- 最终入池：LLM 排序作为既有池内一个特征/信号，经既有闸门；不得旁路加权。权重/方向必须预注册，不能回测调。
- schema 示例：
  ```
  {
    "stock_list": ["600000", ...],
    "ranking": [{"symbol":"600000","bucket":"strong","evidence_ids":[...]}],
    "pairwise": [["600000","000001"], ...],
    "factor_expr": ["..."],
    "confidence": "low|mid|high",
    "no_score": true
  }
  ```
  代码映射：`rank_score = 1 - rank/(n-1)`，非 LLM 绝对分数。`score_source='llm_rank'`。
- 判据“不同 prompt 必须产出不同分数向量”：比较 `score_vector_json` 的 hash。若相同，失败。

Q3 结论：Step1 先做。可执行顺序：Step1 → Step0 → Step2。理由简短：Step1 小、硬、安全、无依赖。Step1 接入形状：事实核查器从 lazy property 改为 `validate_llm_output(raw)`，在 LLM 返回后、任何落表/入池前调用；失败→`fact_check_status='red'`，对主路径按预注册策略拒绝或标记，不静默。判据：单元/集成喂伪造代码，必须 `red`，且不能只在旁白。注意如果接入会改变主路径，Step0 基线在 Step1 后建立。

Q4 假条件：列观察。若出现任一，先 Step0 是错：
1. 主 prompt 必须改才能产因子表达式，导致 `recommendations_json` 字节变。
2. 新表无法与主路径 run_id/prompt_hash 对齐，后续不能消费。
3. 新表 schema 无法容纳 Step2 排序/分数，必须破坏性迁移。
4. 影子写表失败影响主路径或静默。
5. 事实核查未接入，影子表已落编造代码且 Step2 将消费，需要全表重跑/作废。
6. Step1 不依赖 Step0 且可在不改主产物的条件下先完成；而 Step0 落表数据因未核查不可用于 schema 设计。
7. 先 Step0 导致 LLM 双调用不一致，影子名单与主路径不可比，无法作为信号。
8. 成本/延迟使主循环不可接受，且无法采样/异步，说明应先做更小 Step1。

Step4 保守：不过度。保留。可准备 kill switch/pre-registration，不自行开。若必须给执行：`AI_SELECT_ENABLED` 仍 False，只做代码级开关+回滚文档+监控；打开需人类裁决。

需要 maybe 提到“前向影子闸已存在，独立于拆步”可复用。Step0 新表可与前向影子闸对接？可以：新表行喂给前向影子闸做结构诊断，但不评估。但用户说前向影子闸模块已存在。可执行：Step0 新表不接交易，只接前向影子闸的只读视图。

需要“不要静默降级”：所有异常写 `shadow_error`，并 metric。不许 try/except pass。失败可采样告警。

需要“判据粒度不得粗于事实的粒度”：给出字节哈希、行数、hash。

需要“完成不可判定，停止可判定”：Step0 停止条件：新表有行 + recommendations_json SHA 不变。可逆：关闭开关后行不再增，删表/删除调用回滚。

需要“半个修复比没有修复更误导”：不要只具名常量却不改源。Step2 要分源，fallback 不能进分数。

现在考虑回答结构。可以这样：

开头：结论表：
- Q1：Step0 形状 = 旁路双写，主 prompt/主路径/主产物零改动；新表预留 score 字段。
- Q2：LLM 不出连续分数；出排序/成对比较；代码映射，fallback 空值；硬判据。
- Q3：Step1 先于 Step0，顺序改为 1→0→2。
- Q4：假条件列。
- Step4：保守不过度，保留。

然后 Q1 可执行形状：
1. DB migration DDL。
2. 代码接入点。
3. 判据脚本。
4. 回滚。
可能太多。需要简洁但具体。

Let's draft DDL:
```sql
CREATE TABLE shadow_llm_output (
  id INTEGER PRIMARY KEY,
  run_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  agent_loop_id TEXT,
  prompt_hash TEXT NOT NULL,
  model TEXT,
  stage TEXT NOT NULL,
  raw_response TEXT NOT NULL,
  stock_list_json TEXT,
  factor_expr_json TEXT,
  parse_status TEXT NOT NULL, -- ok|parse_error
  fact_check_status TEXT NOT NULL DEFAULT 'not_run', -- green|red|not_run
  fact_check_detail_json TEXT,
  score_schema_version TEXT,
  llm_rank_json TEXT,
  llm_pairwise_json TEXT,
  llm_score_json TEXT,
  score_source TEXT NOT NULL DEFAULT 'none', -- none|llm_rank|fallback_no_llm_score
  shadow_error TEXT,
  UNIQUE(run_id, prompt_hash, stage)
);
```
Maybe `llm_score_json` nullable. `score_source` default none. `fallback` only when attempted and failed.

接入点 pseudo:
```python
resp = llm(...)  # 主路径原有
shadow_writer.write(run_id, prompt_hash, resp, stage="main_llm")
# 主路径继续原有解析，不读 shadow_writer
```
但如果主路径 LLM 不产因子表达式，需要影子 LLM 调用：
```python
if SHADOW_CHANNEL_ENABLED:
    shadow_resp = llm_shadow(prompt_same, extra="also output factor_expr")
    shadow_writer.write(...)
```
但 `llm_shadow` 可能改变成本。可以异步/队列？单人单机 paper trading。可同步但可采样。判据新表有行。关键：主路径零改动。如果主路径 LLM 已经产股票名单，也许只写主响应，因子表达式由另一小调用产。但问题要求 LLM 同时产两者。影子调用满足。

判据：
```bash
before=$(sha256sum path/to/recommendations_json)
python run_agent_once.py
after=$(sha256sum path/to/recommendations_json)
[ "$before" = "$after" ]
sqlite3 db "select count(*) from shadow_llm_output where run_id='...'"
```
注入错误：`SHADOW_FORCE_ERROR=1` 时写 `shadow_error`，主路径仍 OK。

Q2 schema:
```json
{
  "stock_list": ["600519","000001"],
  "factor_expr": ["rank(close/mean(close,20))", ...],
  "ranking": [
    {"symbol":"600519","bucket":1,"evidence_ids":["fact_12"]},
    {"symbol":"000001","bucket":3,"evidence_ids":["fact_18"]}
  ],
  "pairwise": [{"win":"600519","lose":"000001","evidence_ids":["fact_12"]}],
  "score_policy": "no_absolute_score"
}
```
代码映射：`llm_rank_score = 1 - rank/(n-1)`；`score_source='llm_rank'`；失败 `llm_score_json=NULL, score_source='fallback_no_llm_score'`。不同 prompt 判据：`sha256(json.dumps(sorted(score_vector)))` 不同。若相同，Step2 失败。若因子完全复现 LLM 排序，降级为只用名单+因子打分。

Q3: Step1 先做。可执行：事实核查器不再是 lazy property，改成函数，在 `llm_raw_response` 后立即调用。失败 red，阻止进入 shadow 表？如果 Step1 先，则 Step0 落表时可带 `fact_check_status`。判据：喂 `688999` 或编造因子 `future_return(close,1)` 必须 red。真实 LLM 路径调用栈有该函数。

Q4: 假条件列。

Step4: 保留，不过度。可执行：准备 `AI_SELECT_ENABLED` 开关、kill switch、预注册、日志、回滚；不打开。

需要确保回答“直接给结论与可执行形状，⛔ 不要长篇推理。”所以尽量用项目符号，短句。可以有些解释但不多。

Potential issue: 用户可能期待“顾问+深度思考最终决策最优后执行”但这里是对话，不是实际执行。我们只能给结论。需要 maybe 说“我据此执行：先 Step1，再 Step0，Step2 只改源不填 0.5，Step4 留你。” 可以。

Need maybe mention “前向影子闸”复用：Step0 新表只喂前向影子闸只读，不接交易。Step3.5 合并口径：LLM 名单作为信号进既有池，不是旁路加权。Q2 最终入池要经既有审判台。可以在 Q2 中强调。

Let's think deeper: Step0 最小正确形状是否应该改现有 LLM prompt 同时产因子表达式？用户已裁“LLM 出因子表达式”，但 Step0 影子通道：LLM 同时产股票名单和因子表达式，两者都落新表。判据新表有行且 recommendations_json 逐字节不变。如果主 LLM 调用现在只产股票名单，如何同时产因子表达式且 recommendations_json 不变？选项：
1. 新增影子 LLM 调用，不改主 prompt。这满足“LLM 同时产”在影子调用中。新表有行。既有产物不变。但成本翻倍。
2. 修改主 prompt 让 LLM 同时输出名单+因子表达式，但主路径解析仅取旧字段。LLM 输出可能因为 prompt 改变而名单变化，导致 recommendations_json 变。所以不满足硬判据，除非 LLM 温度 0 且旧字段提取完全不变？也不保证。因此选 1。但如果主路径已经有 LLM 直接选股，股票名单来自主调用。影子调用再产一个名单可能与主路径名单不同。Step0 要求“LLM 同时产①股票名单②因子表达式”可能指同一个 LLM 输出。为了满足逐字节不变，可以先用主调用的原始响应写影子表的股票名单，再单独让 LLM 产因子表达式？但“同时”不满足。或者影子调用复制主调用完全相同的 prompt，然后要求额外产因子表达式？如果 prompt 不同，名单可能不同。但 Step0 是影子，不需要与主路径名单一致？判据只新表有行，既有产物不变。所以可以影子调用有自己的 prompt，同时产两者。这样满足字面。主路径完全不变。这是最小正确形状。成本可接受 paper trading。可采样？判据要有行，可每次主循环后采样。但“新表有行”可一次。但 Step0 是影子通道，应持续。可以每次主循环调用，如果成本高，至少 1:1 或采样并记录采样率。但判据要求新表有行，不是持续。为了前向影子，应持续。可以异步队列避免延迟主循环。但单人单机，简单同步加 try。

Step0 为 Step2 留位置：如果影子调用已经产因子表达式，Step2 需要 LLM 赋分。可以在影子 schema 中预留 `llm_rank_json`, `llm_score_json`。Step2 的“分数 schema”可能不是 LLM 对股票赋分，而是对名单的排序。影子表字段可空。Step2 时同一影子调用可加排序字段，但主路径仍不变。Step2 判据不同 prompt 必须产出不同分数向量。这需要代码把排序映射为分数向量并落表。Step0 表预留 `score_vector_json` 和 `score_source`。好。

Q2 是否应该根本不要求 LLM 出分数？结论：不要求连续分数；要求排序/成对比较。但 Step2 判据“不同 prompt 必须产出不同分数向量”意味着最终系统仍要有分数向量，但可由代码从排序映射。LLM 本身不出分数。这符合。需要给硬判据：
- 若 LLM 输出连续分数，必须通过校准测试：不同 prompt 分数分布不同且与排序一致；fallback 不能同形。但项目已实测偏差，所以不采用。
- 采用排序：输出 `ranking` 和 `buckets`。代码生成 Borda/rank percentile 分数。`score_source='llm_rank'`。
- 如果 LLM 只出名单不出排序，则用名单+因子打分，`score_source='factor_only'`，不冒充 LLM 分数。
- Step2 判据：两个不同 prompt 产生不同 `ranking_hash` 或 `score_vector_hash`；若 LLM 失败，`score_vector` 必须为空/哨兵，探针红。
- 最终合并：LLM 排序分数作为既有池内的一个因子/信号，经闸门；不旁路加权。

Q3 顺序：Step1 先做。但 Step1 接进 LLM 路径可能改变主路径，如果失败会阻止 LLM 输出，从而改变 recommendations_json。Step0 判据要求既有产物逐字节不变，所以如果先 Step1，Step0 的基线是 Step1 后的。没问题。但计划是已裁，我们可建议改序。需要明确：先 Step1，再 Step0；Step0 的“既有产物不变”以 Step1 后为准。Step1 判据喂编造代码必须变红。接入形状：在 LLM 返回后立即调用 `fact_check(raw)`，如果 red，不进入主路径解析？如果阻止，主路径可能回退，改变 recommendations_json。但 Step1 判据只要求变红。为了安全方向，接进路径并阻断。未上线 paper trading，可以。但如果有现实 LLM 输出偶尔红，会改变主路径。这也许可接受。若不希望改变主路径，可以只标记并落日志，但这样“不存在于自动通路”的断言又出现。必须接进自动通路：red 时主路径必须拒绝该 LLM 输出。可执行：`if fact_check != green: raise LLMOutputRejected` 或降级到无 LLM。这改变主路径。Step0 后做时，主路径已受 Step1 影响，但 shadows 可以记录。可以。

Q4 假条件：什么观察会证明先做 Step0 错？如果 Step1 先做能发现编造代码且 Step0 落表会污染 schema/需要重跑，则先 Step0 错。如果 Step0 实现必须改主 prompt 才能同时产因子表达式，导致逐字节不变判据失败，则先 Step0 错。如果新表 schema 无法容纳 Step2 排序，需迁移，则先 Step0 错。如果影子写表失败静默/影响主路径，则先 Step0 错。如果新表行无法与 run_id 对齐，无法被 Step2 消费，则先 Step0 错。这些是观察条件。

Step4 保守：不过度。授权点头是流程，不是风险开关。交易路径开关不自行打开。可准备：`AI_SELECT_ENABLED=False` 保持；加 kill switch、预注册、前向影子评估。等人类点头。

Need maybe mention “不许静默降级”：shadow 写失败要 metric/日志，不阻塞主路径但非静默。主路径 LLM 失败 fallback 标签要分源。Step0 的 shadow 失败不静默：写 `shadow_error` 和告警。

Potential final answer length. Desired oververbosity 5. User asks no long reasoning. We can be concise but cover. Maybe around 1500-2000 Chinese chars. That's okay.

Let's formulate final with headings. Ensure "直接给结论与可执行形状". Use ⭐, ⚠? Not too many. Use bullets.

Let's draft:

```
结论：
Q1 Step0 = 影子双写，主 prompt/主路径/主产物零改动。若主 LLM 当前不产因子表达式，新开影子 LLM 调用（同输入+额外要求），不要改主 prompt。
...
```

Need maybe include DDL. Good.

Let's ensure no conflict: Q2 says Step2 判据不同 prompt 必须产出不同分数向量。If LLM only ranking, code maps to score vector. Different prompt -> different ranking -> different score vector. Good.

Maybe Step0 新表字段 `score_vector_json` 预留给 Step2。`score_source` default `none`，失败 `fallback_no_llm_score`，成功 `llm_rank`。严禁 `0.5`。

Q1 判据脚本:
```
sha256 recommendations_json before/after
select count(*) > 0
```
But if Step1 first, recommendations_json may change? The Step0 判据 applies after Step1 baseline. Good.

Potential nuance: "既有产物 recommendations_json 逐字节不变" - 如果 Step0 用影子调用，主路径不变，所以满足。如果写表在 DB，不影响文件。Good.

Q2 schema example:
```
{
 "stock_list": [...],
 "factor_expr": [...],
 "ranking": [{"symbol":"...","bucket":1,"evidence_ids":[...]}],
 "pairwise": [...],
 "score_policy":"no_absolute_score"
}
```
Then code maps to:
```
llm_rank_score = 1 - rank/(n-1)
score_source='llm_rank'
```
If fail:
```
llm_score_json=NULL
score_source='fallback_no_llm_score'
```
Hard criteria:
- `hash(score_vector(prompt_A)) != hash(score_vector(prompt_B))`
- `fallback` 时探针必须红。
- 若 LLM 排序与因子分数 top-k 重合 100% 且 Spearman=1，则只用名单+因子打分。

Q3: Step1 → Step0 → Step2. Step1 接入：
```
raw = llm(...)
fc = fact_check(raw)
if fc.red: reject; log; no shadow? or shadow with red
```
判据喂 `688999` 必须 red。

Q4: list.

Step4: 不过度，保留。

Need maybe answer "请裁决这个保守是否过度" explicitly: 不过度，正确。Step4 是唯一不可逆交易路径，保持人类裁决。

Should we mention "顾问" process? Not necessary.

Need maybe mention "前向影子闸" reuse: Step0 新表接前向影子闸只读，不接交易。可以加一句。

Let's final. Ensure not too long. Use Chinese. No excessive reasoning. Let's produce.
