# DeepSeek 咨询（2026-10-10 · 第 27 轮）：量完之后重裁今夜形状

> ⚠ 触发：第 26 轮 Q1 的处方建在一条我当时没量的前提上；量完后对 3/4 类不成立。
> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> ⭐ 接着上一轮（MC-4 评分标准/训练/蒸馏）。你说过「如果 Q1 那条路不成立，就把它毙掉」。我照做，并把该量的量了。现在**你上一轮的答案有两处被我实测推翻**。请重裁，⛔ 别护着上一轮。
> 
> 【A. 我按你 Q4 的建议做了模板隔离，实测结果】
> - 工具：`scripts/mc4_template_overlap.py`（签名=空白归一/小写/URL→<ID>/引号串→<S>/数字→<N>，含 100% 自证）。
> - 又新增 `scripts/mc4_template_split.py`：先按签名拆，发现 **7 个 skeleton 跨份泄漏**
>   ⇒ 改用 **并查集把(skeleton_id, 签名)连成原子单元**再拆 ⇒ **两级泄漏都=0**（这是实测，不是设计意图）。
> - 三分（512 题 / 按类型分层 / seed=20261010）：
>   `train_fit 330 行 / 80 单元` · `mine 91 行 / 42 单元` · `local_test 91 行 / 37 单元`。
>   ⚠ 按 **单元**（不是行）算比例 ≈ 80/42/37 ⇒ 不是 70/15/15，因为 tool_call 是「少 skeleton、多实例」。
> 
> 【B. ⭐⭐ 我量了「scorer 对每个类型到底接受多少种解」——读 `evals/run.py:80-183` 源码，不是推断】
> | 类型 | scorer 接受集 | 语料/尺子的 criteria 键 | ⇒ `score==1 且 canonical≠good_of` 能发生吗 |
> |---|---|---|---|
> | tool_call | 多工具(`crit.tools`)·多参数组(`args_any`)·**且不拒多余 args**(只查 `forbid_args`) | 语料208全plain；尺子 45plain/5no_tool/2tools/1args_any | ✅ 能 |
> | extract | `allow_extra` **默认 False** ⇒ 严格最小集 | 两文件 **0 个** `allow_extra` | ❌ **单解** |
> | classify | `_norm(label)==_norm(crit.expect)` ⇒ 唯一标签 | 160 / 50 | ❌ **单解** |
> | format | ⚠ **只校"键在+类型对"，完全不校值** | 48 / 50 | ✅ 结构上能 —— 但那是**"教错值"** |
> 
> ⭐⭐ **这就是我推翻你 Q1 的地方**：你 Q1 的核心处方 =「改采纳规则，让 `score==1` 但 `canonical≠good_of` 的答案进目标」。
> 但按上表：`classify`/`extract` 是**单解** ⇒ 这条路**结构性不存在**；
> `format` 的"多解"是因为 **scorer 不校值** ⇒ 采纳一个"结构对、值错"的老师答案 = **主动教错**；
> 只有 `tool_call` 有真·多解，**而它恰恰被现规则 `RULE_TARGET_TYPES` 钉死为目标恒 `good_of`**。
> ⇒ 净结论：**你 Q1 那条"改采纳规则"的路，只在 1/4 类上有活通道，而那一条被封着**；另三类要么不可能、要么有害。
> ⇒ 那么「把 300 次调用花在【模型答错的题】上让老师作答」这条路，**对 3/4 类也死了**（因为那些类是单解，老师答对也只是复述唯一解，答不出新内容）。
> 
> 【C. 本机约束（决定 Q3 的 B 臂能不能做）】
> - ⛔ **本机没有任何通用指令数据集**（`evals/replays/` 是【行情回放】的 known_good/known_bad，不是指令数据）。
> - ⛔ **HuggingFace 连不上（超时）**；✅ `raw.githubusercontent.com` 可达（HTTP 200）。
> - 即：要"通用指令回放"，只能走 github raw 拉一份公开集，或另想办法。
> 
> 【D. 正在跑（GPU 串行，一夜）】多 seed 补测：4 个新 seed × (训练→尺子评测)，约 2 小时。GPU 单卡 8G，**任何第二件事必须排在它后面**。
> 
> ════ 请逐条裁（⛔ 别顺着我；若我上面 B 表读错，直接说） ════
> 
> 【Q1】⭐ 用户原话是「160 老师不够我加到 300+」。按 B，对**已有题**再打老师**三类是零收益、一类被封**。
>       ⇒ ⭐ 我提议把 300+ 次调用**改成"让老师按指定新骨架【生成新实例(含 criteria)】"**（不是给旧题作答），
>       再用 §A 的模板工具**验证不与尺子/既有语料撞模板**，进 `train_fit`。
>       **这个转向对吗？** 若对：请给**可执行形状**（每条新实例要哪些字段？criteria 谁来算/怎么校？生成多少条？）
>       以及 ⚠ **风险**（我担心的是：① 生成的新模板若与尺子同风格 = 变相泄漏 ② 老师自造的 criteria 可能与 `_score_*` 期望不一致 ⇒ 造出"永远是错题"）。
>       若不对：**300 次调用到底有没有正当用途？** 若没有，请直接说"不要花"（我不怕听到"不做"）。
> 【Q2】⭐⭐ 若无本地通用指令数据、HF 不可达：**§8.2 的 B 臂（回放）还能做吗？** 三选一并给判据：
>       (a) 用 github raw 拉一份**许可宽松**的公开指令集（请给**具体的 repo/文件路径** + 许可 + 为什么它适合当"通用能力 holdout"）；
>       (b) **换掉 B 臂**：把"回放"改成"**减 epoch**"（loss 已 0.0005=背下；epochs 2 vs 3 直接测**过拟合/记忆**这一支）；
>       (c) **不要 B 臂**，只做 `C0 vs A(重配比)` 两臂。
>       ⚠ 注意：文献（arXiv:2308.08747）支撑的是"通用指令微调缓解后续遗忘" ⇒ 换 epoch 测的是**过拟合**，**不是同一个根因**。这个替换**成立吗**？
> 【Q3】⭐ 今夜 GPU 串行、时间有限。**排序**：多seed补测(在跑) → §8.2 三/两臂 → 蒸馏(生成式语料v2)。
>       这个顺序对吗？**如果这一夜只能多做到一件**，选哪件？（给判据，⛔ 别说"都做"）
> 【Q4】⚠ **什么观察会证明"按你 Q1/Q2 裁的"是错的**？给**可观测信号**，⛔ 别说"出问题就回滚"。
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」·⛔ 不接受「靠人自觉」·⛔ 不许静默降级 ·⛔ 不许造数。
> · 可引用反制：「存在≠有意：代码库是沉积层」·「隐患被一个默认值挡着：它看起来像不存在」·
>   「判据的粒度不得粗于事实的粒度」·「优化类任务没有『完成』，只有『停止』」·「可见的阈值会被优化掉」·
>   「在变化前后读数相同的证据，判不了这次变化」·「代理量当锚点会双向错」·「半个修复比没有修复更误导」。

### 结论（`content`）

先裁总账：**你的 B 表我接受。上一轮 Q1 的“改采纳规则”应毙掉，不是缩小到 tool_call。**  
按你给出的 `evals/run.py:80-183` 语义：extract/classify 单解，format 的“多解”是 scorer 不校值漏洞，tool_call 有真多解但被 `RULE_TARGET_TYPES` 钉死目标恒 `good_of`。所以旧题再打老师：**三类零收益，一类被封。不要花。**

---

## Q1：300+ 次调用转向“老师生成新实例”对不对？

**裁决：方向半对，但“含 criteria”这点错。老师不能产 criteria；否则就是在造永远是错题/教错值的数据。**

可成立形状是：

> 老师只生成 `prompt + canonical/good_of`。  
> criteria 由确定性脚本从答案编译，并用 `_score_*` 自证。  
> 只进 `train_fit`，绝不碰 `mine/local_test`。  
> 先 30 条 pilot，自动 gate 不过就停止。300 是上限，不是目标。

### 可执行形状

每条候选至少这些字段：

```json
{
  "id": "gen_<type>_<hash>",
  "split": "train_fit",
  "type": "tool_call|extract|classify|format",
  "prompt": "...",
  "canonical": "...",
  "good_of": "...",
  "criteria": { "...": "脚本生成，不是老师生成" },
  "skeleton_id": "脚本计算",
  "signature": "脚本计算",
  "source": "teacher_gen",
  "synthetic": true,
  "generator": { "model": "...", "seed": 20261010, "prompt_hash": "..." },
  "validation": {
    "canonical_score": 1,
    "negative_scores": [0, 0],
    "template_overlap": { "mine": 0, "local_test": 0 },
    "criteria_compiler": "v1"
  }
}
```

### criteria 怎么算/校

- `tool_call`：脚本从 canonical 解析工具与参数，生成 `tools`、`args_any`、`forbid_args`。  
  但不要把 scorer “不拒多余 args” 当特性来用；生成训练数据时要额外检查多余 args。
- `extract`：脚本生成最小抽取集，`allow_extra=False`。有多余 span 就丢。
- `classify`：脚本填唯一 `expect`。
- `format`：**必须额外校值**。scorer 只校键/类型是漏洞，不是许可。生成数据若结构对值错，直接丢。

硬 gate：

```text
canonical_score == 1
至少一个负例 score == 0
criteria_selfcheck_pass_rate == 100%
skeleton_union_intersect(mine, local_test) == 0
format 额外值校验 == pass
```

任一条不过，该条不进 `train_fit`，不静默降级成其他 split。

### 数量

先 **30 条 pilot**，按类型缺口分配。  
若 pilot 通过率 < 80%，或新增有效 `skeleton_id/signature` 单元 = 0，或与 `mine/local_test` 模板交集 > 0：**停止，不要花剩下 270 次**。  
优化类任务没有“完成”，只有停止。

### 风险

① **变相泄漏**：  
用 §A 的并查集原子单元，生成前后都跑。与 `mine/local_test` 的 `(skeleton_id, 签名)` 交集必须 = 0。  
若老师反复生成接近 test skeleton 的题，gate 会拒绝；拒绝率高就停止。阈值只在校验脚本里，不要给生成老师看，否则会被优化掉。

② **criteria 不一致**：  
老师不产 criteria。若让老师产，直接毙掉这个转向。  
脚本编译后必须用 `_score_*` 自证：canonical 必 1，负例必 0，允许变体必 1，禁止变体必 0。  
`format` 必须补值校验，否则就是半个修复，比没有修复更误导。

**结论：若你们禁止合成训练数据，或不愿做脚本 criteria gate，则 300 次不要花。今夜更不要花。**

---

## Q2：无本地通用指令数据、HF 不可达，B 臂还能做吗？

**三选一：首选 (a) 若你能接受 Dolly 的 CC BY-SA；否则选 (c)。不要把 (b) 当 B 臂替代。**

### (a) 用 github raw 拉公开指令集

具体：

```text
repo: databrickslabs/dolly
file: data/databricks-dolly-15k.jsonl
raw:  https://raw.githubusercontent.com/databrickslabs/dolly/master/data/databricks-dolly-15k.jsonl
许可：数据 CC BY-SA 3.0；仓库代码 Apache-2.0
字段：instruction / context / response / category
```

适合原因：人工编写、类别广、格式简单、raw 可达、非行情/非工具调用领域，适合当通用指令回放 + holdout 探针。  
用法：固定 seed 分层切。比如一部分 category 做回放训练，留出 `summarization`/`information extraction` 等 category 做 holdout。  
限制：CC BY-SA 有 share-alike；若法务不接受，不要用，选 (c)。

### (b) 减 epoch

**不能替代 B 臂。**  
文献支撑的是“通用指令回放缓解后续遗忘”；减 epoch 测的是“对 MC-4 过拟合/记忆”。根因不同。

可以另立 C 臂：

```text
C0: 3 epoch
C1: 2 epoch
```

判据：若 C1 通用 holdout 不降、MC-4 也不降，说明过拟合可能是主因；若 C1 通用 holdout 仍降，则回放假设仍未被测。  
但不要把它叫 B 臂。

### (c) 不要 B 臂，只做 C0 vs A(重配比)

适用判据：外部数据许可或预处理不可控，且当前只决定重配比是否有用。  
风险：若 A 在 MC-4 上升但通用 holdout 下降，你无法区分是“重配比不足”还是“需要通用回放”。  
所以 (c) 是保守可做，不是等价替代。

**选择规则：**
- 许可可接受 + 能自动预处理 Dolly → 做 (a)。
- 许可不可接受 / 不想碰外部数据 → 做 (c)。
- 不要用 (b) 冒充 B 臂。

---

## Q3：今夜排序 + 只能多一件选谁

你给的顺序：

```text
多 seed 补测(在跑) → §8.2 三/两臂 → 蒸馏(生成式语料 v2)
```

**基本对，但蒸馏 v2 今夜应移出队列。**  
若这一夜只能多做到一件：**选 §8.2。优先 C0 vs A；若 Dolly 已自动预处理且 GPU 时间够，才加 B 臂。**

判据：

- Q1 原路已死，蒸馏 v2 的前提“旧题老师不够”被 B 表推翻。
- 生成新实例即使要做，也必须先过 Q1 的 criteria/模板 pilot gate，不是一夜能可信完成的事。
- §8.2 直接决定下一步训练配方：重配比是否有用、通用回放是否值得加。
- 多 seed 补测在跑，不要中断。

**所以：多 seed → §8.2(C0/A，必要时加 B) → 蒸馏 v2。蒸馏 v2 冻结。**

---

## Q4：什么观察证明按上面裁是错的？

### 若 Q1 裁错，会看到

- pilot 自动 gate 后，有效生成通过率 < 50%，或新增原子单元 = 0。
- 生成实例与 `mine/local_test` 的 `(skeleton_id, 签名)` 交集 > 0。
- criteria 自证不是 100%：canonical score ≠ 1，或负例 score ≠ 0。
- `format` 生成条在额外值校验里失败，但 scorer 仍给 1。
- 加入生成数据后，同 seed 下 `mine/local_test` 提升小于 2×seed 标准差，而 `train_fit` 明显上升。
- 生成只增加行，不增加单元：`new_units == 0`。

出现任一硬 gate 失败：停止，不是回滚。

### 若 Q2 裁错，会看到

- 做 (a) 后，B 臂与 C0 的通用 holdout 差异小于 2×seed 标准差，但 MC-4 下降。
- B 臂通用 holdout 提升，但 MC-4 下降超过噪声带。
- 减 epoch 臂与 B 臂效果相同或更好：说明根因更像过拟合，不是缺通用回放。
- Dolly 解析失败率 > 5%，或与 MC-4 的模板/签名交集 > 0：数据选错，不能用于裁决。
- 选 (c) 后，C0 vs A 显示 A 提升 MC-4 但通用 holdout 显著下降，且后续小试 B 臂明显改善：说明当时应做 B。

注意：loss 0.0005 只能当代理量，不能当锚点。代理量当锚点会双向错。判据必须落到 holdout 和同 seed 方差上。

### 推理链（`reasoning_content`）

我们需要回答中文。用户要求逐条裁 Q1-Q4，强调不要护上一轮，若 B 表读错直接说。需要基于他们给出的实测。我们要分析并给可执行形状、判据、风险、可观测信号。必须严肃，不顺着。我们需要判断 B 表是否正确。需要理解他们上下文：MC-4 评分标准/训练/蒸馏。之前可能建议 Q1 改采纳规则让 score==1 but canonical != good_of 进目标？现在用户实测推翻。我们需要重新裁。

需要先验证 B 表关于 scorer 接受集。从描述：evals/run.py:80-183。类型 tool_call, extract, classify, format。他们结论：
- tool_call 多解，且不拒多余 args，只查 forbid_args；语料208全plain；尺子 criteria 有 45 plain/5 no_tool/2 tools/1 args_any。score==1 且 canonical≠good_of 能发生。
- extract allow_extra default False => strict minimal set; 两文件0 allow_extra => 单解。
- classify unique label => 单解。
- format only checks keys present and type, not values => structurally multi but that's "教错值".
然后推论：Q1 核心处方改采纳规则让 score==1 but canonical != good_of 进目标，只 tool_call 有活通道但被 RULE_TARGET_TYPES 钉死目标恒 good_of。因此给旧题再打老师三类零收益一类被封。提议把 300+ 次调用改成让老师按指定新骨架生成新实例(含 criteria)，再模板验证，进 train_fit。问转向对吗？可执行形状、字段、criteria、数量、风险。若不对，300 次有没有正当用途？若没有直接说不要花。

我们需要仔细思考。用户可能希望我们裁：转向可能对？但需谨慎：生成新实例(含 criteria) 可能引入老师自造 criteria 不一致、造数风险。共同约束 ⛔不许造数。老师生成新实例算不算造数？如果 criteria 可程序校验/与 _score_* 一致，且模板不撞，可能算数据增强/合成。但“不许造数”可能指不能伪造评测数据？需要区分。训练数据可以用合成？他们之前蒸馏生成式语料v2。但用户说“不许造数”共同约束。老师生成新实例含 criteria，如果是训练数据，可能允许？但需要透明。但“不许造数”可能意味着不要凭空造指标/结果。老师生成训练样本是合成数据，需要标注来源、校验。需要明确不是评测数据，只进 train_fit，且 local_test/mine 不动。Criteria 必须由确定性程序从 answer 计算，或从现有 scorer 的 criteria schema 反向生成，不能由老师自由文本。否则和 _score_* 期望不一致 -> 永远是错题。需要设计：老师只生成自然语言 prompt + 期望答案（canonical/good_of?）以及工具调用？criteria 由脚本根据答案生成，遵循现有 scorer 接受集。对 tool_call 可以用 tools/args_any/forbid_args? 但注意 tool_call 多解通道被封？如果生成新题进 train_fit，不是用于采纳规则。训练目标是 good_of? 需要看现有训练。若目标恒 good_of，那么新实例的 good_of 必须是老师生成答案，并且 criteria 接受。可以。

但用户 Q1 提议“让老师按指定新骨架生成新实例(含 criteria)”。这个转向可能对，但需限制：只对 tool_call？因为只有 tool_call 有真多解且 criteria 可表达多解？但训练新实例可以四类都生成，因为分类/extract/format 单解也能生成新题，只是没有“多解”问题。但原问题是“300 老师调用”用来补充老师不够？用户原话 160 老师不够我加到 300+。可能是需要更多教师答案？如果旧题再打老师零收益，那么生成新题可能增加训练数据覆盖。但是否值得？要看训练瓶颈。若 loss 0.0005 已背下，更多训练数据可能不会解决遗忘？需要 Q2/Q3。Q1 转向可能不是高优先级。而且“按指定新骨架生成新实例”可能制造分布漂移，与 local_test/mine 不同。需要模板隔离但同分布？如果指定新骨架由现有 skeleton 变体？需要不与尺子/既有语料撞模板。但如果新骨架与尺子同风格 = 泄漏风险。需要 split by skeleton/签名并查集，生成前检查不与 test/mine 的 skeleton/签名重叠。训练数据可以共享风格？泄漏定义是 skeleton 重叠。如果生成新 skeleton 但同类型/同工具，可能不泄漏。需要确保新实例只进 train_fit，不进入 mine/local_test。评估时 local_test/mine 仍是 holdout。如果生成的新 skeleton 与 test skeleton 不同，则不泄漏。但如果生成内容与 test 语义重复，可能不直接泄漏。需可观测。

Q1 可执行形状：
- 设定生成预算 300 次调用，按四类配额？但按 B，三类单解，生成新题可以增加覆盖，但不是“多解采纳”。如果训练目标需要老师答案，单解类别也可以生成新题，但老师只是生成题和答案，不是给旧题作答。可以。但若现有语料已 208 tool_call，160 classify, 48 format, extract? 生成新实例收益取决于覆盖率/模板缺口。需要先做缺口分析：按 (type, skeleton_id, 签名) 统计 train_fit/mine/local_test。生成目标：填补 train_fit 中低频 skeleton/签名，或者扩展训练分布，但不碰 mine/local_test 的 skeleton。具体：对每类，从 train_fit 中找 skeleton 少、实例少的类型，生成同 skeleton 新实例？但模板隔离要求 train_fit 可以与自身重叠；不与 test/mine 重叠。如果生成新骨架，可能训练分布覆盖新骨架，但 test 可能没有，未必提升。更好的生成：对 train_fit 已有 skeleton 增加实例，以缓解过拟合/记忆？但 loss 已 0.0005，更多同 skeleton 实例可能增加泛化。但老师生成同 skeleton 新实例，模板重叠与 train_fit 一样，不泄漏。但需确保不与 test/mine 重叠。可执行：用现有 train_fit skeleton 作种子，参数化变量（工具、args、文本）生成新实例。老师负责生成自然语言和答案，criteria 由脚本计算。对于 tool_call，指定 skeleton 和工具集，老师生成用户请求，答案调用。脚本用 scorer 验证：answer 必须 score==1，且 canonical 是否 good_of？训练目标可以用老师答案作为 good_of。criteria 由脚本从答案抽取：tools=[...], args_any=...? 但如果多解，criteria 应接受至少 canonical 和其他合法变体。可程序生成 criteria：对 tool_call，criteria.tools 为所需工具，args_any 为参数组，forbid_args 禁止危险参数。不要使用 format 不校值的漏洞。extract/classify 单解，criteria 由答案唯一确定（extract 的 allow_extra=False 要求最小集，所以答案必须恰好最小集；classify expect=label）。format 只校键/类型，但生成时必须脚本校值，不能用 scorer 的漏洞。这样避免“永远是错题”。
- 字段：type, prompt/messages, canonical, good_of, criteria, metadata: source=teacher_gen, template=skeleton_id, signature, generator_model, seed, validation: score==1, template_overlap=0, criteria_checked_by scripts/mc4_criteria_compile.py? 以及 split=train_fit。
- 数量：不要固定 300 条。先做小批量 20-40 条 pilot，四类按缺口配额，通过率 >? 若生成有效且模板校验通过，再扩到 300。若有效通过率 <80% 或新增有效 skeleton 为 0 或与 test/mine 撞，停止。因为优化类任务只有停止。300 次调用是预算，不是必须花完。更保守：先 30 次调用生成 30 候选，脚本自动验证，人工抽检？共同约束不接受靠人自觉，但可以自动校验。人工抽检不是每日盯。可以。若 pilot 显示收益不明确，不要花。
- 风险：① 泄漏：用 §A 工具在生成前后检查 (skeleton_id, 签名) 与 mine/local_test 的交集，必须 0。但若老师生成的新 skeleton 与 test 同风格，交集为 0 也可能语义泄漏。需要额外检查：工具/参数/标签分布、n-gram、embedding 相似度？但无通用数据。可检查与 test 的 skeleton 距离：如果新 skeleton 的签名在 test 中不存在，但 skeleton_id 可能由工具模式定义？需要定义 skeleton_id 生成方式。若 skeleton_id 是模板抽象，老师生成新骨架，需脚本分配 skeleton_id，不能老师命名。若与 test 的 skeleton 不同才算。还要防止“同风格变相泄漏”：训练集可以覆盖 test 的骨架吗？通常 split 已按 skeleton 隔离，所以生成也不应覆盖 test skeleton。若生成的新 skeleton 与 test skeleton 相似但 ID 不同，需要人工审核？但不想靠人自觉。可以用规则：生成只能基于 train_fit 内已有 skeleton 的参数化变体，不引入新 skeleton；或引入新 skeleton 必须与 test/mine 的所有签名 n-gram Jaccard < 阈值。但阈值可见会被优化？生成时老师不知道阈值。但脚本会拒绝。可以。
- ② criteria 不一致：绝不让老师写 criteria。老师只写 prompt 和 canonical/good_of。criteria 由脚本从答案和现有 scorer schema 反向生成，并用 `_score_*` 跑一遍：对 canonical 必须 score==1；对已知负样本必须 score==0；对允许的变体 score==1；对禁止的变体 score==0。对 format 额外校值（补 scorer 缺口）。若无法自动生成一致 criteria，丢弃该条。这样不会造出永远错题。若训练目标不是 good_of？需要看训练格式。如果训练时 labels 是 good_of，评分时 criteria 是尺子？如果训练数据自带 criteria，可能被用？不清楚。但可要求 criteria 与训练目标一致。

Q1 转向对吗？我认为有条件对：把 300 次从“旧题作答”转为“新实例生成”是合理的，但只作为数据增强，不等同于解决 Q1 核心（改采纳规则）。如果目标只是增加老师答案数量，单解类旧题再打老师零收益。但生成新实例可以增加训练样本覆盖，但必须程序化校验，且优先级低于 Q2/Q3。若没有明确训练瓶颈，直接说不要花。用户问“若不对：300 次到底有没有正当用途？若没有，直接说不要花”。我可能回答：转向部分对，但“含 criteria”这一点错，必须改为“老师不产 criteria，脚本产 criteria”。且 300 不应一次性花，先 30 pilot；若 pilot 无效，不要花。净：不是“对/错”二元，而是“方向对，形状要改；如果 Q2/Q3 更关键，今夜的 300 次应冻结”。需要明确。

Q2：无本地通用指令数据、HF不可达：§8.2 B臂（回放）还能做吗？三选一。选项 (a) github raw 拉公开指令集，给具体 repo/路径 + 许可 + 为什么适合当通用能力 holdout。 (b) 换掉 B 臂：减 epoch (loss 已 0.0005=背下；epochs 2 vs 3 直接测过拟合/记忆这一支)。 (c) 不要 B 臂，只做 C0 vs A(重配比) 两臂。注意文献支撑通用指令微调缓解后续遗忘 => 换 epoch 测的是过拟合，不是同一个根因。这个替换成立吗？

需要判断。用户问三选一并给判据。需要评估 (a) 可行性：github raw 可达。有哪些许可宽松公开指令集？例如 `tatsu-lab/alpaca` 数据 JSON 在 GitHub raw: https://raw.githubusercontent.com/tatsu-lab/alpaca/main/data/alpaca_data.json 许可？Alpaca 数据是 CC BY-NC 4.0? 实际上 alpaca_data.json 由 OpenAI? 许可 Apache 2.0? Stanford Alpaca repo license Apache 2.0，但数据是 generated by text-davinci-003，可能受 OpenAI ToS，不能用于训练竞争对手？许可可能不清楚。不适合。`databricks/databricks-dolly-15k` 是 CC BY-SA 3.0? 在 GitHub: https://raw.githubusercontent.com/databrickslabs/dolly/master/data/databricks-dolly-15k.jsonl 许可 CC BY-SA 3.0? 可用于通用指令。但文件较大 15k，适合 holdout？但需要通用能力 holdout，非训练。Dolly 是开源指令数据，许可宽松？Databricks Dolly 15k 许可 CC BY-SA 3.0，允许商用？需要署名相同方式共享。可以。`allenai/tulu-v2-sft-mixture`? 太大。`Open-Orca/OpenOrca`? 许可 MIT? 但数据大。`yahma/alpaca-cleaned` GitHub? 许可 Apache 2.0? 但源自 Alpaca。`lmsys/chatbot_arena_conversations`? 许可? 可能非宽松。`MosaicML/instruct-v3`? CC-BY-SA? `EleutherAI/hendrycks_math`? 不是通用。`databricks/databricks-dolly-15k` 具体路径：GitHub repo `databrickslabs/dolly` 的 `data/databricks-dolly-15k.jsonl` 可通过 raw: https://raw.githubusercontent.com/databrickslabs/dolly/master/data/databricks-dolly-15k.jsonl。许可：repo LICENSE? Dolly 数据是 CC BY-SA 3.0，代码 Apache 2.0? 需要确认。适合：15k 条人工生成，类别包括 brainstorming, classification, closed QA, generation, information extraction, open QA, summarization。通用指令 holdout 可以从中抽 300-500 条，不用于训练，只评测遗忘。但注意 Dolly 不是当前模型训练分布，可能太简单/风格不同，但作为 holdout 可以。许可宽松但 SA 可能要求相同方式共享衍生品；如果只评测不发布衍生，应该可以。但公司/项目可能要求许可证宽松，CC BY-SA 可能有问题？可选用 `tatsu-lab/alpaca` 但许可 Apache 2.0? 实际 Alpaca 数据许可证：CC BY-NC 4.0? Let me recall. Stanford Alpaca GitHub repo LICENSE is Apache 2.0. The data `alpaca_data.json` is licensed under CC BY-NC 4.0? I remember Alpaca data is CC BY-NC 4.0, code Apache 2.0. Non-commercial. Not ideal. Dolly is CC BY-SA 3.0. MIT? `databricks/databricks-dolly-15k` on HuggingFace has license cc-by-sa-3.0. `MosaicML/instruct-v3` license cc-by-sa-3.0? `OpenAssistant/oasst1` Apache 2.0? OASST1 is Apache 2.0? It's human-generated, multilingual, but large. GitHub raw? Maybe not. `teknium/OpenHermes-2.5` license MIT? But data generated by GPT-4, license unclear. `HuggingFaceH4/ultrachat_200k` license MIT? But generated by GPT-4. Not truly open? Could use. But GitHub raw path? HuggingFace unavailable. GitHub repo `HuggingFaceH4/ultrachat`? Not sure.

Option (a) can be done: use `databrickslabs/dolly` raw. But need "通用能力 holdout" not training. It has 15k. We can sample fixed 200/300. But question: "本机没有任何通用指令数据集" and HF不可达. GitHub raw 可达. So (a) 技术上可做。但 B 臂回放需要什么？可能是通用指令回放：在训练 MC-4 时混入通用指令数据以缓解遗忘。文献支撑通用指令微调缓解后续遗忘。B 臂 = 回放通用指令。如果只有 raw 可达，可以拉 Dolly。但需要许可宽松。Dolly CC BY-SA 3.0 是宽松但 copyleft? 对模型训练可能要求衍生模型相同许可？有法律风险。Alpaca CC BY-NC 不行。`OpenAssistant/oasst1` Apache 2.0? Let's verify: OASST1 dataset is Apache 2.0? On HuggingFace, license apache-2.0. GitHub? `OpenAssistant/oasst1` repo? Data is in `oasst1`? Raw path maybe https://raw.githubusercontent.com/LAION-AI/Open-Assistant/main/notebooks/data-collection-master/oasst1.jsonl? Not sure. It's human-generated, multilingual. But huge and complex trees. Could sample. `Anthropic/hh-rlhf` MIT? But harmful. `stanfordnlp/SHP`? Not general. `lmsys/lmsys-chat-1m` license? Llama? Not.

Maybe better to say (a) 可做但不要首选，因为拉来的数据分布与当前任务/模型 tokenizer/对话模板不匹配，且许可（Dolly CC BY-SA）可能污染项目；而且 B 臂的目的是检验“通用指令回放是否缓解遗忘”，不是能否下载数据。若要用，具体给 Dolly 路径和抽样 300 条，固定 seed，不进训练？Wait B 臂是回放，即训练时混合通用指令数据，不是 holdout。但用户写“通用能力 holdout”？选项 (a) 说“为什么它适合当通用能力 holdout”。B 臂回放：用通用指令数据作为回放训练，同时可能评测通用能力？需要分清：回放数据用于训练，holdout 用于评测通用能力？文献：通用指令微调缓解后续遗忘，即在微调新任务时混入通用指令数据。B 臂应该是在训练 MC-4 时混入通用指令数据。要测遗忘，需要通用能力评测集 holdout。所以需要两份：一份回放训练，一份 holdout 评测。如果只有一份公开集，可以 split。Dolly 15k 可以 70/30 split。许可允许。但 Dolly 是否“通用能力 holdout”？它有多个类别，适合。但模型可能已见过？不确定。

Option (b): 换掉 B 臂为减 epoch。文献支撑的是回放缓解遗忘，减 epoch 测的是过拟合/记忆。是否能替代？不成立，因为它们不同根因。减 epoch 可能减少对 MC-4 记忆，但也减少任务学习，不能证明回放有效。若目标是“防止遗忘”，减 epoch 只是降低对后续任务拟合，不是通用指令回放。不能替换 B 臂。但若实际问题是 loss 0.0005=背下，那么过拟合可能是更直接问题。可以用减 epoch 作为 C 臂？但它不回答 B 臂的问题。所以若必须三选一，判据：若你的假设是“遗忘由过拟合/记忆导致”，选 (b)；若假设是“通用指令回放缓解遗忘”，必须做 (a) 或不做 B。但用户问“若无本地数据... §8.2 B臂还能做吗？” 我认为 (a) 可做，但许可需选对；若不能接受外部数据许可/分布风险，选 (c) 不做 B 臂，不要用 (b) 冒充。因为替换不成立。但如果有 GPU 时间，B 臂是重要根因验证。若只能做一件，可能选 (a) 做 B 臂，因为它是文献支撑的根因。但需要拉数据。但用户 Q3 问如果一夜只能多做到一件，选哪件？可能多seed补测在跑，之后时间有限。需要判断优先级。可能多 seed 补测在跑是基础。第二件：§8.2 三/两臂 vs 蒸馏 v2。如果 B 臂能通过 github raw 做，则做 B 臂，因为验证遗忘机制。若 B 臂数据许可/分布不可控，则做 C0 vs A 两臂（重配比）？还是蒸馏？需要看。

Q3：今夜 GPU 串行、时间有限。排序：多seed补测(在跑) → §8.2 三/两臂 → 蒸馏(生成式语料v2)。这个顺序对吗？如果这一夜只能多做到一件，选哪件？给判据，别说都做。
需要裁决。多 seed 补测在跑，不能中断。之后只能一件。选 §8.2 还是蒸馏？需要根据证据链。用户推翻 Q1 采纳规则，B 表显示 3/4 类单解，1/4 多解但被封。因此“改采纳规则”路死了。蒸馏生成式语料 v2 可能是为了补充老师答案？如果 Q1 转向生成新实例，那是蒸馏 v2？但 Q2 是遗忘/回放。哪个更关键？用户之前问题可能涉及训练/蒸馏。今夜多 seed 补测是为了稳定性。如果只能多一件，我认为选 §8.2 的 B 臂或 C0 vs A，因为 Q1 路死了，蒸馏 v2 的前提（老师不够）被 B 表削弱：旧题再打老师零收益；生成新实例是可选，但不是当务之急。而 §8.2 验证遗忘根因/重配比是决定训练配方是否有效的关键。若 B 臂数据可拿，做 B 臂；否则做 C0 vs A 两臂。判据：选择能最大改变决策的臂。Q2 的 B 臂直接检验“通用指令回放缓解遗忘”的根因，如果成立则改变训练配方；蒸馏 v2 只是在同一根因下加数据，若根因未确认，可能白做。多 seed 补测已检查稳定性。所以第二件选 §8.2（B 臂若能做，否则 C0 vs A）。不要做蒸馏 v2。如果必须三选一，选 (a) 做 B 臂，前提是许可/分布可接受且能拉取；否则选 (c) 只做 C0 vs A，不碰蒸馏。Q3 顺序：多 seed 补测 → §8.2（C0 vs A，若 B 臂可行则加 B）→ 蒸馏 v2。但今夜只多一件：§8.2。理由：Q1 已死，蒸馏 v2 收益不确定；§8.2 是决策性实验。

但需考虑 GPU 8G，训练 MC-4 可能时间？多 seed 补测 2 小时。§8.2 三臂可能更久。蒸馏 v2 需要老师调用可能不耗 GPU？用户说 GPU 串行。蒸馏生成式语料 v2 可能用模型生成？需要 GPU？如果蒸馏是老师模型生成，可能用 API 或本地？不清楚。用户说“300 次调用”老师，可能 API。蒸馏(生成式语料v2) 可能也需要老师生成。Q3 排序中“蒸馏(生成式语料v2)”可能占 GPU？如果只是生成语料，可能不占 GPU？但用户说 GPU 串行，任何第二件事必须排。可能蒸馏也包括训练。需要基于判据。

Q4：什么观察会证明“按你 Q1/Q2 裁的”是错的？给可观测信号，别说“出问题就回滚”。需要给具体信号，对应 Q1 和 Q2。

Q1 裁决：有条件转向生成新实例但老师不产 criteria，脚本产；先 pilot；若无效不花。什么观察会证明错？
- 生成 pilot 后，自动校验发现：有效新实例数/调用 < 20%，或新实例的 (skeleton_id, signature) 与 local_test/mine 交集非 0（模板泄漏），或生成的 prompt 与 test 的 n-gram Jaccard > 阈值（例如 0.8）比例高，或脚本生成的 criteria 对 canonical score !=1 或对负样本 score !=0，或训练后 local_test/mine 指标下降而 train_fit 指标上升（过拟合/覆盖偏移），或新实例只增加同 skeleton 重复、没有增加有效签名覆盖。若这些出现，说明转向错。
- 更具体：如果 300 生成中，最终通过全部自动校验并进入 train_fit 的 <50 条，或 new skeleton 覆盖增加 =0，或与 test 撞模板 >0，则不要花。
- 如果生成后训练在 mine/local_test 的分数没有超过仅用现有 train_fit 的基线（同 seed，Δ 在噪声内），说明生成无收益。

Q2 裁决：若选 (a) B 臂，什么观察证明错？
- 拉到的 Dolly 数据与当前 tokenizer/对话模板不兼容，解析失败率 >5%，或与 MC-4 任务重叠严重（n-gram/标签/工具调用相似）导致污染，或许可不可接受。若 B 臂（混入通用指令）与 C0 相比，遗忘指标（通用 holdout 分数）没有改善，而 MC-4 任务分数下降，说明通用回放无效或数据不对。若减 epoch 与 B 臂效果相同/更好，说明根因是过拟合而非缺失通用回放，我们的 B 臂假设错。若 B 臂改善通用 holdout 但 MC-4 分数下降超过阈值，说明回放比例/方式错。
- 若选 (c) 不做 B，什么观察证明错？如果 C0 vs A 两臂显示重配比无法改变遗忘，且通用 holdout 分数显著下降，未做 B 臂就无法排除通用回放，可能是决策错误。可观测：A 臂在 MC-4 上提升但通用 holdout 下降 >X，且无 B 臂对照，无法区分是重配比不足还是需要回放。若后续小试 B 臂显示明显改善，则证明当时应做 B。

需要具体数值阈值？可以给可观测信号，不一定是硬编码。但共同约束“判据的粒度不得粗于事实的粒度”。应给具体指标：模板泄漏交集数、score 校验通过率、local_test/mine 分数变化、通用 holdout 分数变化、训练 loss、epoch。可给默认阈值，但“可见的阈值会被优化掉”提醒不要给可见阈值？但我们需要判据。可以给方向性 + 必检。阈值可设但不要作为唯一。比如：交集必须 =0（硬）；criteria 自证必须 100% 通过；有效生成通过率 <50% 则停止；通用 holdout 下降 >2 个标准差或 >1 题？需要知道样本量。可以说用同 seed/多 seed 的噪声带，Δ 超过 2× 标准差。不要凭空给绝对值。

还需要处理 B 表读错？我们需要确认。用户 B 表：format 只校键在+类型对，完全不校值。这可能是真的？如果 evals/run.py 80-183 确实如此。但用户说“若我上面 B 表读错，直接说”。我们无法读源码，只能基于描述。我们可以说：按你给出的源码事实，B 表结论成立；我没有独立读你的 run.py，因此裁的是“在你描述的 scorer 语义下”。如果 `allow_extra` 默认 False 且两文件 0 个 allow_extra，extract 单解；classify 唯一标签；format 不校值确实是结构性多解但有害；tool_call 多解但 RULE_TARGET_TYPES 封目标。这个结论我接受，不护上一轮。Q1 原处方作废。需要明确：“你推翻的是对的。上一轮 Q1 的‘改采纳规则’路，按此表应毙掉，不是缩小到 tool_call。” 为什么不是 tool_call？因为 tool_call 被 RULE_TARGET_TYPES 钉死目标恒 good_of，所以 score==1 但 canonical≠good_of 的样本不会进目标。即活通道存在但关闭。可以提如果要打开，需改 RULE_TARGET_TYPES，但那会改变训练目标定义，且 tool_call 多解可能有正确多解，但也会引入评分与目标不一致？需要更多验证。但用户问 300 调用，不是改规则。

还要注意共同约束：⛔ 不接受“要天天盯”·⛔ 不接受“靠人自觉”·⛔ 不许静默降级 ·⛔ 不许造数。我们的回答必须符合：自动校验、硬 gate、不依赖人、不静默降级、不造数。生成新实例算造数吗？要说明这是合成训练数据，不是评测/指标；若项目约束“不许造数”指不得伪造数据，合成训练数据也需标记 source=teacher_gen 且不进入 mine/local_test。若禁止任何合成，则 Q1 转向也不成立，300 不要花。需要澄清。

可引用反制：可在回答中引用。例如“存在≠有意：代码库是沉积层” 用于 scorer 的多解可能不是设计意图；“隐患被一个默认值挡着：它看起来像不存在” 用于 allow_extra 默认 False；“判据的粒度不得粗于事实的粒度” 用于按行比例 vs 单元比例；“优化类任务没有完成，只有停止” 用于停止规则；“可见的阈值会被优化掉” 用于不要给生成老师阈值；“在变化前后读数相同的证据，判不了这次变化” 用于多 seed 补测；“代理量当锚点会双向错” 用于 loss/epoch；“半个修复比没有修复更误导” 用于 format 不校值。

需要组织回答。逐条 Q1-Q4。可以先给总判决：B 表我接受，Q1 原处方作废。然后逐条。

让我们深入思考 Q1 可执行形状的细节。

Q1 转向：把 300+ 次调用改成“让老师按指定新骨架生成新实例(含 criteria)”。我的裁决：
- 方向：半对。旧题再打老师：杀。新实例生成：可作为 train_fit 数据增强，但必须满足三个硬条件：
  1. 老师不产 criteria，criteria 由确定性编译器从 canonical/good_of 生成，并用 `_score_*` 自证（canonical score=1；至少一个反例 score=0；对允许变体 score=1；对禁止变体 score=0）。对 format 必须额外校值，不能复用 scorer 漏洞。对 extract 必须 allow_extra=False 且答案恰好最小集。对 classify 唯一标签。对 tool_call 可多解，但训练目标 good_of 由老师答案决定；criteria 可接受多解，但目标仍是 good_of。若不满足，丢弃。
  2. 模板隔离：生成前/后跑 §A 工具，要求与 mine/local_test 的 (skeleton_id, 签名) 交集 =0。若生成新 skeleton，skeleton_id 由脚本从 prompt 和答案结构计算，不由老师命名。还要检查与 test 的 n-gram/工具分布相似度，超过阈值拒绝？但“可见阈值会被优化掉”老师不知道，但我们可以设内部。更简单：只允许在 train_fit 已有 skeleton 上做参数化变体，不引入新 skeleton。这样模板重叠只与 train_fit，不会泄漏。但若想覆盖新骨架，需 pilot 验证。
  3. 不进评测：只写 `train_fit`，绝不写 `mine/local_test`；metadata 标记 `synthetic=true, source=teacher_gen, generator, seed, criteria_compiler_version`。
- 数量：先 pilot 30 条（每类按缺口），自动 gate 通过率 >=80% 且模板交集=0 且新增有效签名 >0，再考虑扩到 300。若 pilot <20 条通过，停止。300 不是目标，是上限。
- 字段：示例 JSON schema：
```
{
  "id": "gen_<type>_<hash>",
  "split": "train_fit",
  "type": "tool_call|extract|classify|format",
  "prompt": "...",              // 或 messages
  "canonical": "...",           // 老师答案
  "good_of": "...",             // 若训练目标，通常=canonical
  "criteria": {...},            // 脚本生成，非老师
  "skeleton_id": "...",         // 脚本计算
  "signature": "...",           // 脚本计算
  "source": "teacher_gen",
  "generator": {"model": "...", "prompt_hash": "...", "seed": ...},
  "validation": {
     "canonical_score": 1,
     "negative_scores": [...],
     "template_overlap": {"mine": 0, "local_test": 0},
     "criteria_compiler": "v1"
  }
}
```
- 配额：按缺口，不按行。先算 train_fit 单元 vs mine/local_test 单元。tool_call 少 skeleton 多实例，所以不要按行 70/15/15。生成应补 train_fit 中单元少但 mine/local_test 中单元多且未覆盖的类型？但模板隔离要求不能覆盖 test skeleton。所以只能补 train_fit 已有 skeleton 或新 skeleton 不与 test 撞。若 test 有而 train_fit 没有的 skeleton，不能生成相同 skeleton，否则泄漏。所以生成不能填补 test 覆盖的 skeleton。只能增加 train_fit 内部覆盖。因此收益可能有限。若发现 mine/local_test 中有大量 skeleton 在 train_fit 完全缺失，生成也不能用相同 skeleton，否则泄漏。这可能是 split 问题。需要提醒：若 split 已经按 skeleton 隔离，test 的 skeleton 本来就不应在 train_fit。生成新 skeleton 若与 test 同风格，不算同 skeleton 但可能分布接近。但不要试图生成 test skeleton。因此生成的目标是提高 train_fit 内泛化，不是覆盖 test skeleton。
- 风险①泄漏：硬 gate 交集=0。若生成新 skeleton，必须跑与 test 的签名 Jaccard/工具 n-gram 相似度，若高于阈值（比如 0.8）人工？不接受人自觉。可自动拒绝。但阈值可见会被优化掉？老师不看到阈值。脚本拒绝。
- 风险②criteria：老师不产 criteria。脚本编译。对 format，必须校值，否则教错。对 tool_call，criteria 可多解但训练目标 good_of。若老师答案与 criteria 不符，丢弃。若训练目标允许 canonical≠good_of？不，目标恒 good_of。

如果不对/不要花：如果项目禁止合成训练数据，或没有明确缺口分析，或 pilot 通过率低，则 300 次不要花。更直接：今夜不要花，先做 §8.2。

Q2 更细致。需要决定三选一。我倾向选 (a) 可做但条件严格，否则 (c)。但用户要求“三选一并给判据”。可以给：首选 (a) 若你能接受 CC BY-SA 且只做研究；否则 (c)。不要选 (b) 替代 B 臂，因为根因不同，但可以另立 C 臂测过拟合。若必须今夜只多一件，选 (c) 还是 (a)？Q3 问如果只能多做到一件，选哪件。如果 B 臂需要拉数据、预处理、训练，可能时间不够。但用户说 github raw 可达，可以拉 Dolly。但 Dolly 15k 需要 tokenizer、对话模板，可能耗时。GPU 8G，训练 MC-4 可能不大。做三臂可能时间不够。如果只能多一件，选 §8.2 的 C0 vs A 两臂（不做 B 臂），因为最快、最直接检验重配比是否解决遗忘/性能。但 Q2 的 B 臂是文献支撑的根因，若不做，可能漏掉。需要权衡。

用户问 Q2 若无本地通用指令数据、HF 不可达：§8.2 的 B 臂还能做吗？三选一并给判据。我们回答：能，但只能通过 (a) 且要接受外部数据。具体 repo：`databrickslabs/dolly` 的 `data/databricks-dolly-15k.jsonl`，raw URL。许可：CC BY-SA 3.0（数据），仓库代码 Apache 2.0；适合通用指令 holdout/回放，因为人工编写、类别广、格式简单、许可明确、raw 可达。但 CC BY-SA 有 share-alike，若项目闭源/商用需法务；不适合则不要用。备选：`OpenAssistant/oasst1` Apache 2.0？我需要确认 raw 路径。如果不确定，不要给错。可以只给 Dolly。但用户要求“许可宽松”。CC BY-SA 不是最宽松，但可接受？Maybe "宽松" 可能指 MIT/Apache/CC-BY。Dolly 是 CC BY-SA 3.0，有 copyleft。可以提若要求 MIT/Apache，Dolly 不符合。另一个：`allenai/OLMo`? `allenai/tulu-v2-sft-mixture`? 许可 ODC-BY? 不确定。`HuggingFaceH4/ultrachat_200k` MIT? 但 HF 不可达，GitHub raw? 可能没有。`databricks/databricks-dolly-15k` 在 GitHub raw 可用。许可 CC BY-SA 3.0。可以。

但 B 臂需要通用指令回放训练数据，Dolly 15k 可 split：固定 seed 抽 200 条回放训练，另 200 条 holdout 评测。但 Dolly 只有 15k，模型可能预训练见过？Dolly 是公开，但你的模型可能没见过。作为 holdout 可以。

(b) 减 epoch：判据：如果 C0 (3 epochs) 与减 epoch (2 epochs) 在通用 holdout 上无差异，而在 MC-4 任务上减 epoch 明显更差，说明问题不是过拟合，B 臂假设仍待测。若减 epoch 同时改善通用 holdout 和保持 MC-4，说明过拟合是主因，可以替换。但文献支撑的是回放，不是同一根因，所以不能自动替换。若只能选一个，我建议不要用 (b) 冒充 B 臂；可以加为 C 臂。Q2 三选一：若必须选，我选 (a) 如果许可可接受；否则 (c)。不选 (b) 作为 B 臂替换。

Q3：如果只能多一件，选哪件？我认为选 §8.2 的 C0 vs A（或若 B 臂数据已拉好且预处理脚本现成，加 B）。为什么不是蒸馏 v2？因为 Q1 原路已死，蒸馏 v2 的前提“老师不够”不成立；生成新实例可作为后续，但需要 pilot，不是今夜。§8.2 是决策性实验：C0 vs A 验证重配比是否解决遗忘/性能，B 臂验证通用回放根因。多 seed 补测在跑，不能中断。排序：多 seed 补测 → §8.2（优先 C0 vs A；若 B 臂数据已就绪且时间够，加 B）→ 蒸馏 v2。判据：选择能最大改变下一步训练配方的实验；蒸馏 v2 只是在 Q1 路死后的数据增强，且需要新 criteria 编译器和模板 gate，不是一夜能可信完成。§8.2 直接影响是否采用重配比/回放。

但若 §8.2 三臂需要 GPU 很久，而蒸馏 v2 不需要 GPU？用户说 GPU 串行。如果蒸馏只是 API 调用，不占 GPU，可以并行？但用户说“任何第二件事必须排在它后面”可能指 GPU。Q3 说“今夜 GPU 串行、时间有限。排序：多seed补测(在跑) → §8.2 三/两臂 → 蒸馏(生成式语料v2)。” 这已经排序。问这个顺序对吗？如果只能多做到一件，选哪件？我回答：顺序基本对，但蒸馏 v2 应该从今夜队列移除，除非 §8.2 已完成。若只能多一件，选 §8.2 的 C0 vs A（若 B 臂数据已准备好且能快速做，则 C0/A/B 三臂；否则只 C0/A）。因为 Q1 已死，蒸馏 v2 不是当前决策瓶颈。判据：看哪个实验能否决一个当前计划。§8.2 能否决重配比/回放；蒸馏 v2 目前没有通过 Q1 的正当性 gate。

Q4：可观测信号。需要具体。可以分 Q1/Q2。

对 Q1：
- 若生成 pilot 自动 gate：`template_overlap(mine,local_test)>0` 或 `criteria_selfcheck_pass_rate<100%` 或 `effective_new_instances < 20/30`，则裁决错/转向不可行。
- 若训练后：在相同 seed 下，加入生成数据后 `mine/local_test` 的 score 提升 < 2×seed 标准差，且 `train_fit` 提升，则生成无泛化收益。
- 若生成数据只增加行不增加单元：`new_units=0` 或 `new_signatures=0`，说明只是重复，不是新覆盖。
- 若 format 生成条目在 scorer 下 score=1 但值错（脚本额外校值失败），说明 criteria 编译器没堵住漏洞，会导致教错。

对 Q2：
- 若选 (a) B 臂：通用 holdout 分数在 C0 与 B 臂之间无显著差异（Δ < 2×seed std），但 MC-4 分数下降，说明回放无效或数据不匹配。
- 若 B 臂通用 holdout 提升但 MC-4 下降超过噪声，说明回放比例/数据错。
- 若减 epoch 臂与 B 臂效果相同或更好，说明根因是过拟合，不是缺通用回放；我们的 B 臂假设错。
- 若 Dolly 解析失败率 >5% 或与 MC-4 重叠（同 prompt skeleton 交集>0），说明数据选择错，不能用于裁决。
- 若 (c) 不做 B：C0 vs A 显示 A 在 MC-4 提升但通用 holdout 下降 >2×std，且没有 B 臂无法区分是重配比不足还是需回放；后续若小试 B 臂显著改善，则证明当时应做 B。

需要避免“出问题就回滚”。我们用具体指标。

还需注意“在变化前后读数相同的证据，判不了这次变化”：多 seed 补测如果读数相同，不能判断？可以提：若多 seed 补测前后 local_test 分数不变，不能证明变化无效，需看方差。但用户可能已知道。

“代理量当锚点会双向错”：不要用 loss 0.0005 作为唯一过拟合证据，需 holdout。

“半个修复比没有修复更误导”：format scorer 不校值是漏洞，生成数据若利用它，不如不做。

我们还需要明确 Q1 原处方被推翻的结论：Q1 的“改采纳规则”路只在 tool_call 有活通道但被 RULE_TARGET_TYPES 封，其他三类单解/有害。因此上一轮 Q1 应毙掉。300 次旧题作答：不要花。若转向生成新实例，必须满足上述条件，否则不要花。直接回答“若没有通过 gate，就不要花”。

我们可以在开头写：
- 判决：你的 B 表我接受；上一轮 Q1 的“改采纳规则”作废。不是“缩小到 tool_call”，是“毙掉”。tool_call 的活通道被 `RULE_TARGET_TYPES` 封死，打开它等于改目标定义，不是补 300 调用能解决的。
- 然后 Q1：转向“生成新实例”有条件成立，但“含 criteria”必须改成“老师不产 criteria”。否则造错题。给形状。
- Q2：三选一：选 (a) 若接受 Dolly CC BY-SA 且能自动预处理；否则选 (c)。不要选 (b) 作为 B 臂替代；减 epoch 可作 C 臂，不回答同一问题。
- Q3：顺序基本对，但今夜只多一件选 §8.2（C0 vs A，B 若数据就绪）。蒸馏 v2 移出今夜队列。
- Q4：可观测信号列表。

需要具体给出 Dolly 路径和许可。Let's verify Dolly license. Databricks Dolly 15k: The dataset is licensed under CC BY-SA 3.0. GitHub repo `databrickslabs/dolly` license maybe Apache 2.0 for code, dataset under CC BY-SA 3.0. Raw URL: https://raw.githubusercontent.com/databrickslabs/dolly/master/data/databricks-dolly-15k.jsonl. The repo might be archived? `databrickslabs/dolly` exists. File path likely `data/databricks-dolly-15k.jsonl`. Good. It has fields: instruction, context, response, category. 15k.适合通用指令 holdout：类别广、人工编写、无工具调用/行情领域，可作为通用能力探针。但需注意 CC BY-SA share-alike。若项目不能接受，选 (c)。也可以提 `OpenAssistant/oasst1` Apache-2.0 if raw available? I'm not 100% on raw path. Let's not risk.

But user asked "请给具体的 repo/文件路径 + 许可 + 为什么它适合当通用能力 holdout". So for (a) we give Dolly. If license not acceptable, fallback to (c). We can mention if要求 MIT/Apache，Dolly 不满足，因此不要用。

Need consider B 臂 "回放" vs "通用能力 holdout". Dolly can be used both: split into replay (train) and holdout (eval). But if we train on Dolly, then Dolly holdout not unseen? We split disjoint. The holdout is from same distribution as replay, but that's okay for measuring retention of general instruction following. However, if model trained on Dolly replay, holdout from Dolly may be easier due to same distribution. But B 臂 aims to prevent forgetting; holdout should be a separate general instruction set not seen in training. If we use same Dolly split, holdout is same distribution but disjoint examples. Acceptable. Better: use one repo for replay and another for holdout? HF unavailable. Could use Dolly for replay and maybe Alpaca for holdout? But Alpaca license NC. Or Dolly categories: train on some categories, holdout on unseen categories? That tests generalization. But B 臂文献通常混入通用指令数据，评测通用能力用其他任务。We can say: 固定 seed 抽 Dolly 15k 的 70% 做回放，30% 做 holdout；确保 holdout 的 instruction 不参与训练。虽然同源，但可检测灾难性遗忘；若要更强，留出整个 category（如 summarization）做 holdout。这样更好。

Q1 生成数量：先 30 pilot，若通过则 300 上限。但 300 次调用是老师调用，生成 300 条。若每条约 1 次调用，pilot 30 次。若生成需要多次调用（生成+验证），可能需要更多。但用户说 300+ 次调用。我们可以说：把 300 次看成上限，先 30 次 pilot。若 pass gate，再按缺口分配，最多 270 次。若 pilot 失败，0 次。不要为了花完而花。

Criteria 谁来算/怎么校：脚本。对每类：
- tool_call：脚本从老师答案解析工具调用，生成 `criteria.tools`（所需工具列表），`args_any`（参数组），`forbid_args`（危险参数）；跑 `_score_tool_call` 对 canonical=1，对缺工具/多禁止参数/参数错=0。注意不校多余 args 的漏洞不能用作用来“教错”，训练目标仍是 good_of。若要安全，生成时 `forbid_args` 要覆盖所有未指定参数？但 scorer 不拒多余 args，只查 forbid_args。若老师答案有多余 args，criteria 可能仍接受其他错误答案。训练数据本身是老师答案，不是评分。但 criteria 用于训练？如果训练时 criteria 被用？不清楚。可以要求脚本生成严格 criteria：`forbid_args` 列出所有不应出现的参数，`args_any` 明确正确参数组。但这可能使 criteria 不再多解。但训练目标 good_of 不受影响。若 criteria 用于评分，需一致。
- extract：从答案解析最小集合，`allow_extra=False`；若答案有多余抽取，丢弃或修正。
- classify：`expect` 唯一标签。
- format：脚本不仅检查键/类型，还检查值等于 canonical。因为 scorer 不校值，训练数据 criteria 必须补上值校验，否则教错。

“老师自造 criteria 可能与 `_score_*` 期望不一致 ⇒ 造出永远是错题” — 我们直接说：所以不让老师造 criteria。若坚持让老师造，则 Q1 转也不成立，不要花。

Q1 风险①泄漏：模板工具检查。但注意 §A 工具签名会 URL→<ID> 引号串→<S> 数字→<N>，可能把值差异抹掉，只剩骨架。若生成新实例与 test 同 skeleton 会检测出来。要求 (skeleton_id, 签名) 交集为 0。但若生成新 skeleton 而 test 也有类似结构，签名可能不同？skeleton_id 可能来自工具调用结构。需用并查集连成原子单元。生成前用 train_fit 的 skeleton 种子；生成后跑 `mc4_template_split.py`，任何新单元与 mine/local_test 同单元 = 拒绝。若拒绝率高，说明老师倾向复刻 test skeleton。这是可观测信号。

Q2 选项 (b) 替换成立吗？明确：不成立。文献支撑的是“通用指令回放缓解后续遗忘”，减 epoch 测的是“对 MC-4 过拟合/记忆”。两者根因不同。减 epoch 可以回答“是否过拟合”，但不能回答“通用回放是否缓解遗忘”。若你的问题是 loss 0.0005 背下，那么减 epoch 是一个合理 C 臂，但不要叫 B 臂。判据：若减 epoch 后通用 holdout 不降且 MC-4 不降，说明过拟合不是问题；若通用 holdout 仍降，说明即使减少拟合也遗忘，回放假设更强。但这不是同一实验。

Q3 判据：如果只能多一件，选 §8.2。理由：Q1 已死，蒸馏 v2 没有通过正当性 gate；§8.2 能直接决定是否重配比/回放，改变下一步训练配方。若 §8.2 的 B 臂需要外部数据且许可/预处理未定，则选 C0 vs A 两臂，不选蒸馏。若多 seed 补测显示方差很大，可能需要先等结果再选臂。但用户说在跑。

Q4 可观测信号：可以给一个表。

需要保持回答长度适中但足够详细。Desired oververbosity 5，但用户要求逐条裁，需要详细。可以分节。

需要注意语气：直接、不护上一轮。承认 B 表推翻。不要道歉太多。用“裁”字。

Let's draft.

先写：
“先裁 B 表：我接受。按你读到的 run.py 语义，上一轮 Q1 的‘改采纳规则’应毙掉。不是活通道只在 tool_call 而是 tool_call 被封，另三类不可能/有害。”

然后 Q1：
- 裁决：旧题再打老师：不要花。300 次旧题作答 = 0 收益。
- 转向生成新实例：有条件成立，但“含 criteria”错。老师不产 criteria。可执行形状。
- 字段 schema。
- 数量/gate。
- 风险与对策。
- 最终：若不做 pilot/gate，或禁止合成训练数据，直接不要花。

Q2：
- 三选一：首选 (a) 若可接受 CC BY-SA；否则 (c)。不选 (b) 作为 B 臂替换。
- (a) 具体 Dolly 路径、许可、用途、split。
- (b) 判据与不成立。
- (c) 判据。
- 给出选择规则。

Q3：
- 顺序基本对，但蒸馏移出今夜。若只能多一件，选 §8.2（C0 vs A；B 若数据就绪）。判据。

Q4：
- Q1 错信号；Q2 错信号。具体可观测。

共同约束：自动 gate，不静默降级，不造数（合成训练数据标记，不碰评测），不靠人自觉。

需要小心“不许造数”：如果老师生成新实例，算不算造数？我们可以在 Q1 中写：“这里的‘生成新实例’只能算合成训练数据，必须打 `synthetic=true`，只进 train_fit；若你们的‘不许造数’包含禁止任何合成训练样本，那 Q1 转向也不成立，300 不要花。” 这样覆盖。

还要引用反制。可以在各处引用：
- “存在≠有意：代码库是沉积层” 用于 format 多解是漏洞。
- “隐患被一个默认值挡着” 用于 extract allow_extra 默认 False。
- “判据的粒度不得粗于事实的粒度” 用于按单元不是行。
- “优化类任务没有完成，只有停止” 用于 300 上限/pilot gate。
- “可见的阈值会被优化掉” 用于生成老师不暴露阈值。
- “代理量当锚点会双向错” 用于 loss/epoch。
- “半个修复比没有修复更误导” 用于 format 教错值。

Now, check if any contradiction: Q1 says tool_call 多解但 RULE_TARGET_TYPES 钉死目标恒 good_of。If generating new instances for train_fit, criteria can be multi-solution but target good_of. That's fine. But if scorer accepts extra args, and criteria has forbid_args only, then an answer with extra args might score 1 but not equal good_of. If training target is good_of, okay. But if evaluation uses scorer, extra args might be accepted. That's a scorer issue. For generated training data, we should not exploit scorer loophole. We can set criteria stricter than scorer? If criteria used in training? Might not matter. But we can say criteria compiler must be stricter where scorer is loose (format values, tool_call extra args) unless explicitly testing robustness. This prevents teaching wrong.

Also Q2 (a) Dolly license: CC BY-SA 3.0 might require share-alike for derivatives. If training a model on it, is model a derivative? Legal unclear. Many use it. But to be safe, say “若法务不接受 CC BY-SA 的 share-alike，就不要选 (a)，选 (c)”。 That's not silent fallback.

Need answer "若我上面 B 表读错，直接说". We can say: "我没有你的 run.py 全文，无法独立复核；但按你给出的源码事实，B 表逻辑成立。若实际 `_score_format` 后面还有值校验或 `allow_extra` 在别处被设 True，则 B 表会变，Q1 裁决要重开。你贴出 80-183 我可以逐行核。但在当前事实下，我按 B 表裁。" But user likely expects we accept. We can say "按你读出的源码，我没看到读错。唯一要补的是：如果 format 的 criteria 在生成时由脚本补值校验，则它不是真多解，只是 scorer 漏洞。" Good.

Need maybe mention "classify 160/50 criteria 键" no issue.

Let's structure final answer:

```
先裁总：B 表接受。上一轮 Q1 作废。旧题再打老师：不要花。

Q1 ...
```

For Q1 executable shape, maybe include a pseudo-code gate:
```
def accept(gen):
  assert gen.split == "train_fit"
  assert teacher_criteria is None
  crit = compile_criteria(gen.type, gen.canonical)
  assert score(gen.canonical, crit) == 1
  assert score(negatives, crit) == 0
  if gen.type == "format": assert values_equal(canonical, crit)
  sk = skeleton(gen.prompt, gen.canonical)
  assert union_find_intersect(sk, mine|local_test) == 0
  return True
```
This is helpful.

Q2 (a) path:
```
https://raw.githubusercontent.com/databrickslabs/dolly/master/data/databricks-dolly-15k.jsonl
```
License: dataset CC BY-SA 3.0; repo code Apache-2.0. Fields: instruction/context/response/category. Split: fixed seed 20261010: replay 70%, holdout 30%, or holdout by category. Why: human-written, broad categories, no行情/工具调用, raw reachable. Not ideal for tool_call but for general instruction retention.

Q2 (b) judgment:
- 如果减 epoch 臂：C0=3 epoch, B'=2 epoch。评判：通用 holdout 分数 B' vs C0；MC-4 分数 B' vs C0。若 B' 通用不降且 MC-4 不降，过拟合是主因；若通用仍降，回放假设未测。不能替代 B 臂。

Q2 (c) judgment:
- 只做 C0 vs A：适合若外部数据许可/预处理不可控，且当前要决定重配比。风险：若 A 改善 MC-4 但通用 holdout 降，无法归因是否需回放。

Q3:
- 顺序：多 seed 补测 → §8.2 → 蒸馏 v2。今夜只多一件：§8.2。具体：若 Dolly 已自动预处理且 GPU 时间够，做 C0/A/B；否则做 C0/A。蒸馏 v2 冻结。判据：§8.2 能改变训练配方；蒸馏 v2 受 Q1 死路影响，需 pilot 且非今夜。

Q4:
- Q1 错信号：pilot 通过率低、模板交集非0、criteria 自证失败、新增单元=0、训练后 mine/local_test 无提升或下降。
- Q2 错信号：B 臂通用 holdout 无提升、MC-4 下降、减 epoch 与 B 相同、Dolly 解析失败/重叠、C0 vs A 无法解释且后续 B 改善。
- 具体数值：用 2×seed 标准差；硬 gate 交集=0，自证=100%。若硬 gate 失败，立即停止不是回滚。

Need mention "可见的阈值会被优化掉": We should not expose thresholds to teacher. In Q1, say gate 阈值只在校验脚本，不给生成提示；否则老师会绕过。 But if teacher is model, it might learn? Not in one shot. Good.

Also "优化类任务没有完成，只有停止": 300 是上限，不是目标。Pilot gate 决定停止。

Let's ensure no "天天盯" or "靠人自觉". We say automatic scripts, no manual daily. Pilot 人工抽检? Maybe avoid. Say 自动 gate + 固定抽检由脚本，不依赖每日盯。 If manual spot check, it's not daily. But to satisfy, we can say "只允许自动 gate 决定进入；人工只做一次性审计，不参与运行门禁." That's okay.

Need final answer in Chinese. Should be direct. Let's produce.

Before final, consider if Q2 option (a) "通用能力 holdout" but B 臂是回放。We give Dolly for both replay and holdout. But if we train on Dolly replay, holdout from Dolly is not "通用能力 holdout" completely unseen distribution. It's okay. Could also use Alpaca for holdout but license NC. Dolly categories: use some categories for replay, holdout entire categories (e.g., summarization, information extraction) to test generalization. That's better. We can specify:
- 回放训练：抽 500 条，覆盖 brainstorming, classification, closed QA, generation, open QA。
- holdout：留出 summarization 和 information extraction 全部，或按 category 分层抽 300 条且不在回放。固定 seed。这样避免同 prompt 泄漏。
But Dolly has 15k, categories. Good.

Need mention "raw.githubusercontent.com 可达" so use raw URL. Good.

Potential issue: Dolly repo master branch? It might be `master`. If not, `main`? I think `databrickslabs/dolly` default branch is `master`. Raw URL: `https://raw.githubusercontent.com/databrickslabs/dolly/master/data/databricks-dolly-15k.jsonl`. If 404, try `main`. But we can give both? User asked specific. We can say "路径（若默认分支是 main 把 master 换 main）". But they want specific. I think it's master. Let's verify memory: databrickslabs/dolly GitHub default branch maybe `master`. The file `data/databricks-dolly-15k.jsonl` exists. Yes.

License: "Dolly dataset: CC BY-SA 3.0; repo code Apache-2.0". Good.

Now final answer. Ensure not too verbose but covers. Use headings.

Let's write.
