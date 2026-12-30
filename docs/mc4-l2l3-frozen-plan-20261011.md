# MC-4 L2 / L3 **冻结计划**（2026-10-11）—— 口径先冻结、再跑

> 出处 = `docs/audit-20261011/deepseek-mc4-round36-l2schedule-quantgate-20261011.md`（顾问逐字答复）。
> 触发 = 照 round-35 Q2 实现 `V2fix@V1Sched` 时，实测发现**训练器不打乱 + 两语料类块状**
> ⇒ 「每步类曝光矩阵 M_{b,k}」= 语料行序；且冻结训练器 `steps = 3N/16` 被 N 锁死
> ⇒ 「步数」**不是独立旋钮**（round-35 的处方**不可实现**）。本件按 round-36 重定并**冻结**。
> ⚠ 本件只定**口径**；⛔ 不含结果。

## 0. 关键实测（据此重定设计）

- 训练器 `scripts/mc4_qlora_train.py:221` 主循环 = `for ep in range(epochs): for ids,labs in data`，
  **按语料文件行序**，batch=1、grad_accum=16 ⇒ 1 步 = 连续 16 行；`total_steps=(N*epochs)//16`。
- 两语料**类块状**（实测 `logs/tmp/_mc4/_corpus_order_profile.py`）：
  · v1(N=512) = `tc208 | cl160 | ex96 | fm48` ⇒ 32 步/epoch ×3 = **96 步**
  · v2(N=800) = `[v1 的 512] | tc132 | cl108 | ex48 | fm0` ⇒ 50 步/epoch ×3 = **150 步**
- ✅ 实测 `v1 ≡ v2[:512]` **逐行内容相同 512/512**（(type,input,criteria) 三元组）
  ⇒ 现有 v2fix adapter **就是处理臂结果**，⛔ 不必重训处理臂。

## 1. L2 设计（frozen，round-36 Q1 设计 B）

| | 处理臂 F_treat | 对照臂 F_ctrl |
|---|---|---|
| 语料 | `evals/frozen/mc4_corpus_v2`（**已训**） | `evals/frozen/mc4_corpus_ctrl800`（**本件新建**） |
| 构成 | `D1(512=v1 全部) \| D_add(288=**新契约行**)` | `D1(512) \| D_ctrl(288=**D1 自己的行重复**)` |
| 类计数 | tc340/cl268/ex144/fm48 | tc340/cl268/ex144/fm48（**同**） |
| N / epochs / ga | 800 / 3 / 16 | 800 / 3 / 16（**同**） |
| steps | 150 | 150（**同**） |
| `M_{b,k}` | 类块状 | **逐 step 同形**（已断言） |
| adapter | `logs/tmp/_mc4/sweep_v2fix/s20261011` | 待训 → `logs/tmp/_mc4/sweep_ctrl800/s20261011` |

**D_ctrl 构造规则**（round-36 逐字）：类计数 = 覆盖层(tc132/cl108/ex48/fm0)，
行**取自 D1 自己**（`cov(x) ⊆ C1` 恒真）⇒ 不引入 C1 之外的新覆盖。
D1 类块状 ⇒ 「各类前 n_k 行」= 索引切片 `D1[0:132] + D1[208:316] + D1[368:416]`。
⚠ 生成器 `evals/_gen_mc4_corpus_ctrl800.py` **对 800 行重发 id `c8_NNNN`** ——
因训练器 `load_corpus`（`:75-79`）**按 id 去重**，⛔ 不换 id 会被去重、静默退回 96 步。

**唯一变量 = 那 288 行扩不扩契约覆盖。**

**判决**：两臂在确认集 v3（288）配对，`Δmacro` 即**契约覆盖的因果效应**（同 N/同步数/同类占比/M_{b,k}）。
判据同冻结三值口径（δ_min=1.5pp macro）。

## 2. L3 预注册（frozen，round-36 Q2）

**量化损失** `Δ_q = 100 * (macro_F16 − macro_Q4_K_M)`（pp，都在 **GGUF 运行期**测，⛔ 不与 transformers/bf16 混口径）。

**预注册阈值 `ε = 4.0pp`**，规则 `ε = ceil_to_1pp(100*8/203) = 4.0pp`
（只把 10-10 的 `+8/203` 当**历史最坏上界**，⛔ 不当效应估计）。**预注册后不得改。**

**硬门（三条，全过才算）**：
1. `parse_fail = 0`
2. format 题「缺首键」数 = 0
3. format 题 **F16 过 → Q4_K_M 败** 的**逐题配对数 = 0**

**部署决定（frozen）**：
- `Δ_q > 4.0pp` ⇒ 弃 Q4_K_M，**发 F16 GGUF**。
- `Δ_q ≤ 4.0pp` **且** 硬门全过 ⇒ 发 **Q4_K_M**。
- 硬门任一失败 ⇒ 即使 `Δ_q ≤ 4.0pp`，也**发 F16**。
- ⛔ **不发 bf16**（llama.cpp/ollama 对 F16 GGUF 原生，bf16 非一等支持且无额外质量收益）。

### 2.1 预注册：裁决尺（2026-10-11 02:21，⛔ 跑 L3 之前先写死）

⚠ **堵的洞**：round-36 Q2 定了 `ε=4.0pp` + 三条硬门 + 部署规则，**⛔ 没点名在哪把尺上判**。
若不点名就开跑 ⇒ 事后可依结果挑尺 = **事后挑口径**（本仓 [[work-style-a-switch-is-an-after-the-fact-choice]]）。

**裁决尺 = `evals/frozen/mc4_contract_v3/confirm_tasks.jsonl`（288 行，sha `5dd32cf4…dc76`）。**

理由（⛔ 与结果无关，只看两把尺的身份）：
- 203 (`tool_contract_v1`) 是 **dev**：污染度 `I = 0.5636`，round-33 Q3 已逐字降级「只能作 dev/诊断」。
- v3 (288) 是**确认集**：冻结在生成之前，`sha256` 已登记。

**规则（冻结）**：
1. `Δ_q = 100*(macro_F16 − macro_Q4_K_M)` **在 v3 上算** ⇒ 与 `ε=4.0pp` 比。
2. 三条硬门**在 v3 上判**（governing）。
3. 203 **同跑、只报探索性**；⚠ 若 203 与 v3 结论相反 ⇒ **v3 说了算**，并把 203 的背离**写进报告**（⛔ 不得用来翻案，⛔ 也不得静默丢掉）。
4. `ε` 本身仍沿用 round-36 的 `4.0pp`（它取的是 203 的历史最坏**上界** ⇒ 用在 v3 上是**保守**方向，⛔ 不重算）。


## 3. 多 seed 聚合口径（frozen，round-36 Q3）

4 seed(20261011..14) 的 v2fix vs v1 **配对**；`δ_i = 100*(macro_v2fix_i − macro_v1_i)`（确认集 v3，pp）。
- `WIN_i ⇔ δ_i > 1.5` · `TIE_i ⇔ |δ_i| ≤ 1.5` · `LOSS_i ⇔ δ_i < −1.5`
- `L95 = mean_δ − t_{0.95,3} * sd_δ / sqrt(4)`，`t_{0.95,3}=2.353`
- **成立 ⇔ `∀i WIN_i` 且 `L95 > 1.5pp`。** ⚠ 3/4 WIN（1 个平/负）⇒ **不成立**。
- ⚠ 这比「均值 Δmacro 的下界 > 0」**更严**（我 incident §4.2 只写了后者）。

## 4. 待办与状态

| # | 动作 | 状态 |
|---|---|---|
| L3-a | merge v2fix → f16 GGUF → Q4_K_M（`logs/tmp/_mc4_gguf_pipeline_v2fix_20261011.py`，守卫已喂靶） | ✅ 2026-10-11 05:01 `M_f16.gguf` 6.18GB · `M_q4_k_m.gguf` 1.93GB |
| L3-b | ~~ollama 注册~~ → **llama.cpp 原生 serv** 两臂 → 评测 203 + v3（⚠ 见结果件 §3.1） | ✅ 21:47Z 四轮全完 |
| L3-c | 按 §2 判 发哪个 | ✅ **发 F16**（Δ_q=+5.43pp>ε=4.0；三硬门全过） |
| L3-d | 注册冠军进 ollama + **部署运行期复测**（11:30 用户授权重启后） | ✅ `mc4-v2fix-f16` 入库；ollama 上 Δ_q=**+7.13pp** ⇒ **同判发 F16**；f16 逐题 **288/288** 与 llama.cpp 相同（结果件 §7） |
| L2-a | 训 ctrl800（seed 20261011）→ v3 评测 | ✅ 20:45Z train rc=0 · eval 66.48% (191/288) |
| L2-b | 与 v2fix 配对 ⇒ 覆盖因果 | ✅ **WIN +15.58pp** |
| L1 | 4 seed v2fix 扫 | ✅ 20:17Z 全完 ⇒ **成立**（mean +22.28pp，L95 +20.68pp） |

⭐ **全部结果**：`docs/mc4-l1l2l3-results-20261011.md`（含 §1.1 的「δ 方差只来自 tool_call 少数题」限制、§3.1 的运行期偏离与等价性证据）。

## 5. 相关
- round-36：`docs/audit-20261011/deepseek-mc4-round36-l2schedule-quantgate-20261011.md`
- 事故/真因：`docs/audit-20261011/incident-v2-keyorder-20261011.md`
- landing：`docs/mc4-round35-landing-20261011.md`
