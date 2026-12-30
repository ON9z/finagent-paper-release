# PREREG · 老师**可见推理**的蒸馏臂（2026-11-30 · ⛔ 未跑）

> 状态：**DRAFT**。⛔ 本文件不授权任何训练；它只是把「真蒸馏」做成一条**单变量臂**的预注册。
> 触发：用户第 N 次点名「真训练、真蒸馏、不是模仿」；而本仓至今**从未**有过老师的推理文本（D4）。
> 前置事实（2026-11-30 一手实测，⛔ 不是推断）：
> `scripts/probe_deepseek_raw.py` 12:40 实测 `deepseek-flash` 的响应 **message 键 = ['role','content','reasoning_content']**，
> `reasoning_content` 长度 **1170**（max_tokens=800 时 content=0、finish=length）。
> ⇒ 老师的推理**一直在响应里**；`scripts/mc4_compute_teacher_20261103.py:57` 只读了 `message.content`，
> 把 **269,217 个 reasoning token** 丢了。⇒ 「没有老师推理可蒸馏」的旧判断**只对旧客户端成立**。

---

## 0. 一句话

**问：把老师自己的推理（而不是我们渲染的模板）当 SFT 目标，会让 7B 学生在冻结 601 上超过 T1（331/601）吗？**

## 1. 假设（先写死，⛔ 跑完再挑）

- **H1（内容假设）**：老师的自然语言推理教的是「怎么执行」——学生 88.9% 的失败是执行错（§2.41），
  而老师 99.33% ⇒ 推理文本里含有可迁移的执行策略。
- **H0（token 假设）**：增益只来自「更多/更长的 SFT token」，与内容无关（K3 的 blocker）。
- **可证伪**：若 token 匹配的模板臂（C）追上老师臂（A），H1 死、H0 活。

## 2. 四条臂（C 只在 stage 2；A′ 是顾问点名的最小对照）

| 臂 | 目标序列（assistant） | 语料 | 状态 |
|---|---|---|---|
| **B = T1** | 模板 `steps` + `fields`（精确算术） | `mc4_corpus_v14derived_STAGING_20261118` | ✅ 已训（331/601） |
| **A = teacher-trace** | 老师 `reasoning_content` + `content`（JSON） | 本件新抓（`_teacher_trace_20261130`） | ⛔ 未训 |
| **A′ = teacher-answer-only** | **只**老师 `content`（JSON，⛔ 不含 reasoning） | 同 A 的抓取件 | ⛔ 未训 |
| **C = token-matched template** | 同 B，但把语料重复/加长到与 A **同 token 预算（±5%）** | B 的语料 | ⛔ 未制 |

⭐ **语料已构建（2026-11-30，零训练）**：
- A：`mc4_corpus_teacher_trace_20261130/`（1799 条 · `y_hard = reasoning + content` · 目标均值 617 token）
- A′：`mc4_corpus_teacher_answer_20261130/`（1799 条 · `y_hard = content` · 26 字符）
- 两者 G2 交集 **0**；4 条 `ans_ok=False` 已拒并报数。

**A vs B**：内容 + 形式一起变（老师推理 vs 模板）。
**A vs A′**：**只有「可见推理」这一项变** —— 顾问红队（§10）点名的最小对照；A ≈ A′ ⇒ 推理是装饰，增益来自老师的答案分布。
**A vs C**：控制 token 后的**内容**效应（K3 的正解）。
**C vs B**：纯 token 效应。

## 3. 语料构建（本件已在做，零训练）

- 源：`train_prompts.jsonl` 的 **1803 条训练 prompt**（⛔ 不用冻结 601 评测题；两套 id 前缀不同，且仓里已有污染审计）。
- 调用：`deepseek-flash` · `temperature=0` · `max_tokens=8192` · 同一 `evals/run.py::SYSTEM`。
- 落盘：`_teacher_trace_20261130/teacher_trace.jsonl`，每条含 `id/reasoning/content/finish/usage/gold/ans_ok`。
- **质量口径**：`ans_ok = (_norm(老师 fields.answer) == _norm(语料 gold))`；训练侧**只保留 ans_ok=True**，
  且**报出被过滤的条数**（⛔ 不静默丢）。
- 长度实测（**全量 1803 条已抓完**，2026-11-30 13:0x）：0 错误 · `finish=stop 1803/1803` ·
  `ans_ok = 1799/1803 = 99.78%`（4 条老师答错，构建器已拒并报数）。
  老师 token（usage）：均值 **466**、中位 **371**、p90 **792**、max **2151**。
- **学生侧 token（Qwen 分词器，构建后实测）**：prompt 均值 692 · 目标均值 **617** · 合计 **1309**/条 · 全量 **2.35M**；
  T1 同口径 = prompt 692 + 目标 462 = **1154**/条 · **2.08M** ⇒ **A/B = 1.13×**（⚠ C 臂的 ±5% 闸仍要做）。
- ⚠ **seq=2048 的超长项**：A 有 **50/1799（2.8%）** 的 prompt+目标 > 2048；T1 是 **0**。
  ⇒ 全量 A 臂按「**丢弃并报数**」处理（n=1749），C 臂用**同一 1749 条**；⛔ 不为 A 单独抬 seq（那会引入第二个变量）。
  试点 300 条**只从 ≤2048 的条目里分层抽**。
- **内容审计（1799 条）**：含算式 1636（90.9%）· 含 `=` 1610（89.5%）· 含金标串 1799（100%，金标在推理中被算出）；
  中位字符 `max_dd/max_drop ≈1285` · `med_close 590` · `up_streak 668` · `avg_close 501`
  ⇒ 是**执行轨迹**，⛔ 不是复述答案（且冻结 601 的股票/日期与训练完全不重叠）。
- ⚠⚠ **表示层前置（2026-11-30 实测，⛔ 不是推断）**：训练器 `scripts/mc4_qlora_train.py:129`
  对 `y_hard` 做 `json.dumps`。T1 的 `y_hard` 是 **dict** ⇒ 正确；本件 A/A′ 的 `y_hard` 是**字符串**
  ⇒ 会被**二次转义**。实测：
  `json.dumps('We need compute.\\n{"fields": ...}')` → `'"We need compute.\\\\n{\\\\"fields\\\\": ...}"'`
  ⇒ 学生学到的是 **JSON 字符串字面量**，⛔ 不是推理文本。
  **选定 (a) `--target-raw`（2026-11-30 已实现并自证）**：
  - `scripts/mc4_qlora_train.py` 加**默认关**的 `--target-raw`；默认路径逐字不变（T1 可复现）；
  - `--selftest-encode` **PASS**：raw 模式字符串原样 · dict 仍 `json.dumps` · 默认模式复现二次转义（已知坏样本）；
  - **dry-run 过**：A = 1799 行 · len 924–2048 · loss-tok 210–1946 · **dropped 2**（`v8cmp_301119_max_dd` / `v8cmp_603407_max_drop`）；
    A′ = 1799 行 · len 719–857 · loss-tok **8–16** · dropped 0；两件均「编码与遮罩断言全过」。
  - ⚠ 训练命令必须带 `--seed 20261019`（T1 的口径）；训练器默认是 20261008。
  - ⚠ A vs A′ **不是 token 匹配**（目标 617 vs 12）——「可见推理」本身就是处理；A vs C 才管 token 匹配。

## 4. 固定变量（⛔ 与 T1 不同的一项都不许混进来）

Qwen2.5-7B-Instruct · 4-bit NF4 double-quant · LoRA r=16 α=32 dropout=0.05 · 7 个 target modules ·
seq=2048 · lr=1e-4 · 3 epochs · grad_accum 16 · batch 1 · seed 20261019 · greedy 评测 ·
冻结 601 + 同一 `evals/run.py` 判分器 · `max_new=8192`。

⚠ 与 T1 的允许差异被限定为两项：**语料**（A）与 **token 预算**（C）。
⚠ 表示层 (a) **已落地**（2026-11-30）：`--target-raw` 默认关 · `--selftest-encode` PASS ·
A/A′ 的 dry-run 全过（见 §3）。默认路径逐字不变 ⇒ T1 可复现。

## 5. 判据与闸（先写死）

- **主终点**：冻结 601 的**逐位精确**命中数（⛔ 不用容差），对照 B=331。
- **次级**：四族分解（avg/med/max_drop/max_dd）· 步级算术正确率（`_s3962` 同尺）· 格式遵从率。
- **闸 G1（token 匹配）**：C 的总训练 token 与 A 相差 **≤5%**，否则 A vs C 不可判。
- **闸 G2（污染）**：A 的 1803 条 id 与冻结 601 交集 **= 0**（脚本枚举，⛔ 不靠前缀猜）。
  ⭐ **已核（2026-11-30，零 GPU）**：训练 1803 / 评测 601，按 `(股票代码, asof)` 去重后 **366 vs 122、交集 0**；
  题面**逐字节**交集 **0**；**只按股票代码**的交集也 **0**（366 vs 122）⇒ 连「同股不同日」的近邻都没有。
  （⚠ 这只排「同股/同题」；同族不同股的模板形状仍共享，那是本任务的设计，不是泄漏。）
- **闸 G3（格式）**：A 臂输出 JSON 可解析率 ≥ **95%**（老师推理在前，JSON 在后；判分器容忍前置文本）。
- **闸 G4（可复现）**：同一 seed 的两次评测逐条 `ok` 相同；不同 ⇒ 先修，不判。
- **判决**：A vs B 用配对 McNemar（601 条，精确双侧）；
  - A−B ≥ **+10 题**且 p<0.05 ⇒ **H1 有支持**（进入 C 臂）；
  - |A−B| ≤ 5 题 ⇒ **不判**（⛔ 不写成「蒸馏没用」）；
  - A−B ≤ −10 ⇒ 老师推理**有害**，H1 反证。
- ⛔ 单种子、单面（compute）⇒ 结论**不外推**到其它能力面。

## 6. 成本（本轮实测，⛔ 不是估算）

T1 的 `TRAIN_MANIFEST`：**338 个优化步 · seq 2048 · elapsed 386,986.67 s = 107.5 h**（含一次 resume）。
A 的 token 预算 **= 1.13× T1**（§3 实测：2.35M vs 2.08M）⇒ 全量 A 约 **121 h ≈ 5 天**卡时。
⇒ **不直接跑全量**。分两段：

- **Stage 1（试点）**：300 条分层子集（5 族各 60）· 3 epochs = **56 步/臂** ⇒ 两臂（A/B）约 **36 h**；
  只看**方向**（A−B 的符号与量级），⛔ 不作最终判决。

### 6.1 试点语料已建成（2026-11-30 · 零训练）

`logs/tmp/_mc4/mc4_pilot300_20261130/{trace,answer,template}` —— **同一批 300 个 id**（族计数 60/60/60/60/60）：

| 臂 | 目标 token 均值/中位/max | dry-run |
|---|---:|---|
| A trace | **578 / 482 / 1324** | ✅ 0 dropped · loss-tok 258–1325 |
| A′ answer | 10 / 10 / 14 | ✅ 0 dropped · loss-tok 8–15 |
| B template | 450 / 343 / 842 | ✅ 0 dropped · loss-tok 164–843 |

命令（⛔ 现在就别跑；贴在这里是为了「选中就能跑」）：

```bash
# A
python scripts/mc4_qlora_train.py --corpus logs/tmp/_mc4/mc4_pilot300_20261130/trace \
  --target-raw --seq 2048 --seed 20261019 --out logs/tmp/_mc4/arms_pilot_A_trace
# A′
python scripts/mc4_qlora_train.py --corpus logs/tmp/_mc4/mc4_pilot300_20261130/answer \
  --target-raw --seq 2048 --seed 20261019 --out logs/tmp/_mc4/arms_pilot_AP_answer
# B
python scripts/mc4_qlora_train.py --corpus logs/tmp/_mc4/mc4_pilot300_20261130/template \
  --seq 2048 --seed 20261019 --out logs/tmp/_mc4/arms_pilot_B_template
```

⚠ A（578）vs B（450）目标长度差 **1.28×** ⇒ 试点只判**方向**；token 匹配由 C 臂（Stage 2）负责。
⚠ Stage 1 的评测**必须同时**报 `mc4_compute_v1` 601 与 `hard_ruler_v3` 四格（见 §2.45 的连锁）。
- **Stage 2（全量）**：仅当 Stage 1 的 A−B ≥ +5 题（300 条上）才开；再加 C 臂做 token 闸。

## 7. stop_when（⛔ 不写 done_when）

- 任一闸 G1–G4 红 ⇒ **停**，先修仪器；
- Stage 1 的 A−B ≤ 0 ⇒ **停**（H1 在试点上无方向）；
- 全量 A−B 落在「不判」档 ⇒ **停**（⛔ 不加第三个种子去凑显著）；
- 卡时超过 **8 天** ⇒ 停，交人工（本机是 8 GB 笔记本，WDDM 抖动可达 12.7×）。

## 8. 预测（带核对日与核对方式）

- **P1**：Stage 1 的 A−B 落在 **0 到 +8 题**（300 条）——依据：老师的推理是**压缩**的（484 token vs 模板 526 字符），
  而 T1 已把「写步骤」教进去了；推理文本可能只补执行策略的一小部分。
- **P2**：A 臂的步级算术正确率高于 B（`_s3962` 同尺），即使总分只小幅变化。
- **核对日**：Stage 1 落地后 24h 内；核对方式：配对 McNemar + 步级同尺。
- **不成立意味着什么**：P1 若落 ≤−10 ⇒ 「老师推理可迁移」在本面上**反证**，下一步应转向数值课程（量级/小数位），
  ⛔ 不再在语料形式上叠。

## 9. 与现有线的关系（⛔ 不缝合）

- 本臂**不是** T1 渲染层的叠加（那条线已按预注册关掉：L ≥ T1，§2.6/§5）。
- 本臂**不是** D5 软标签（前提判否：答案位 one-hot，§2.26）。
- 本臂**是** D4「零传递」的直接反面：把老师**有的**那一半（推理）第一次放进训练目标。
- ⛔ 在解剖台 §4 五条满足前，本件**不跑**；本轮只做语料捕获（数据），⛔ 不算训练。

---

## 10. 顾问红队（2026-11-30 12:4x · `deepseek-chat`，⛔ 未必正确）

原话存档：`logs/tmp/_mc4/_advisor_teacher_trace_20261130.md`。三条 + 本设计的回应：

| 顾问点 | 本设计怎么接 |
|---|---|
| ① token/序列长度不同 ⇒ 长度效应与内容效应纠缠 | **C 臂**（同 token ±5%）；⚠ 若 C 制不出来，A vs C 不判 |
| ② 老师 reasoning 风格与模板差异大 ⇒ 学生只学到格式 | **A′ 臂**（同老师答案、⛔ 不含 reasoning）⇒ A vs A′ 只动「可见推理」；格式闸 G3 |
| ③ 训练题与 601 有重叠或近邻泄漏 | 已枚举：`(code,asof)` 交集 **0** · 题面逐字节 **0** · **code-only 交集 0** |
| ④ 训练「可见推理」而推理时隐藏/截断 ⇒ 不可比 | A′ 最小对照；`max_new=8192`；若 A 的输出被截断 ⇒ 先修预算，⛔ 不判 |
| ⑤ 300 题试点功效低、不能验 601 泛化 | 试点只判**方向**，⛔ 不作最终判决；`stop_when` 已写；全量才判 |

---

## 11. 顾问红队 · Stage-1 试点（2026-11-30 20:3x · `deepseek-chat`，⛔ 未必正确）

原话存档：`logs/tmp/_mc4/_advisor_pilot_20261130.md`。三条与本设计的接法：

| 顾问点 | 接法 |
|---|---|
| ① 56 步 / 300 题，McNemar 的**方向**易被噪声吞掉或放大 | 试点只判方向；报告**配对 bootstrap 95% CI**；⛔ 不把 p<0.05 写成结论 |
| ② compute 赢 + hard_ruler 忘 ⇒ 会被误读成「推理蒸馏有效」 | **双终点必须并报**；任一终点变差 ⇒ ⛔ 不称「蒸馏有效」 |
| ③ A′（10 token）不是「可见推理」的干净对照（长度/格式混入） | A′ 只作「老师答案分布」对照；**长度匹配由 C 臂**（Stage 2）负责 |
| 零成本测量（采纳） | A/B 同 id **配对四格 + bootstrap CI**；按**目标 token 长度分层**，看增益是否只在长答案题上 |

---

## 12. 文献桥（2026-11-30 20:4x · wigolo · **摘要级，⛔ 未读全文**）

| 来源 | 它说什么 | 对本件的含义 |
|---|---|---|
| **Beyond the Answer: Student-Conditioned Trace Construction for Reasoning Distillation**（arXiv **2610.23831**，2026-10-16） | 「trace 伴随正确答案」**不等于**对该学生是有效监督；要按**特定学生**构造 trace | A 用老师**原始** trace，可能不对 T1 的失败分布 ⇒ 建议加一个 **student-conditioned 变体**：按 T1 在**训练子集**上的失败选题（⛔ 不用冻结 601 的标签） |
| **NaturalThoughts**（2507.01921） | trace 的**选择**重要；蒸馏 trace 优于 RL | 300 题的选题策略本身是一个变量，⛔ 不能只按族分层就宣称代表 |
| **PaD: Program-aided Distillation**（2305.13888） | **程序辅助**蒸馏 > CoT 微调 | 算术面上，**程序式** trace 可能优于老师的自然语言 trace（T1 模板本就是程序式） |
| **Symbolic CoT Distillation**（2306.14050） | 小模型也能用**符号** CoT | 与 L 的竖线渲染相邻：符号/结构化目标可能更稳 |
| **Calibration is the Bottleneck**（2609.00949） | tool-calling 的诊断看**校准** | 与 L1 的行业名漂移相邻（未读全文，⛔ 不外推） |
| **FPRT: Failure Profiling and Reachable Trajectory Selection**（arXiv **2611.09042**，NeurIPS 2026） | 按**学生的失败模式**（错误率 + 错误一致性）选老师轨迹；选「分歧点后**最初几步**学生最可复现」的那条 | ⭐ **最可操作**：我们已排队的 T1 在 300 训练题上的逐题对错 = failure profiling；A 臂可按「T1 失败的题」加权/选题（⛔ 不用冻结 601） |
| **ORION: error-aware self-reflection**（2026） | 用学生**自己的错误**精炼老师 CoT；>2% | 与 FPRT 同向：老师原始 trace 不是天然有效监督 |
| **Distribution Corrected Offline Data Distillation**（2605.14071） | 离线老师 trace 有**分布漂移**（训练看老师前缀、推理看自己前缀） | A 是离线臂 ⇒ 需在报告里写清这个边界；on-policy 是后续臂，⛔ 不在 Stage 1 |
| **Masked Distillation**（ICML 2026） | 把 CoT **内化**进小模型；可变 scaffolding 预算 k | 与 A vs A′ 相邻：可见推理不是唯一选择；k 预算可作后续 |
| **Why Multi-Step Tool-Use RL Collapses**（ICML 2026） | 工具调用崩溃可源于**控制 token 概率尖峰**，能力仍在、被**格式**掩盖 | ⭐ 与 L1「行业名漂移 = 格式」同族；支持 L 渲染的方向 |
| **A Triadic Suffix Tokenization Scheme**（Zenodo 19027292，2026-03） | BPE 数字碎片化丢失**小数/位置结构**，是算术幻觉的主因之一 | 与 §2.40 的 **×10 小数滑动**同族；指向**数字 token 化**这条干预线（⛔ 不是本次语料臂） |
| **How Numerical Precision Affects Arithmetic**（ACL 2025 Findings） | 低数值精度下 Transformer 算术失败，需超多项式规模才补 | 与 §2.33 精度定律一致；4-bit 档的边界要写进报告 |

⚠ 以上全部是**别人**的结果，⛔ 未复现；本次 wigolo 引擎池仍 **degraded**（健康 = arxiv + bing，其余 429/400/超时/captcha）。
⚠ 「学生条件化」是**设计建议**，⛔ 不是本件的判决；是否加这一臂由 Stage 1 的预算与 §4 闸决定。

**补充（20:5x · DeepSeek search）**：
- **AdaSTaR**（2505.16322, NeurIPS 2025）：RFT 会**过训已解题、欠训难题**；自适应采样/课程在 6/6 最好且**降 58.6% FLOPs**。
- **mathnet-eval-harness**（GitHub, 2026-04）：**四次 QLoRA 微调全部低于底模**；N=146 自蒸馏的配对 p≈1e-4，但方向可随重采样漂移 ⇒ **必须有 base guard**。
- **LightReasoner**（2510.07962）：token 同权优化是浪费，只有少数 token 有学习价值 ⇒ 支持 Tier 2 的 digit/关键 token 加权。
- **RISE / Trust But Verify**（2505.13445, NeurIPS 2025）：7B 自验证 **+6.5%**，但增益来自 **RL**；**Can a Base LLM Verify Its Own Math**（ICML 2026）说 Qwen 系能 verbalize 验证 ⇒ SFT 的 check 字段是 Tier 3 的便宜近似，⛔ 不等价。

## 13.1 研究更新（2026-12-01 02:xx · 决定试点之前）

**A. greedy 300（训练题）实测**：216 正确 / 84 失败。
- 216 正确里：**step-clean 103** · **无算式步（up_streak 计数）59** · **终答对但步骤有错 54**。
- ⇒ 修正后的 RFT 规则：`clean ∪ no-step` = **162/300 = 54%**（顾问「RFT 几乎筛不出」的担心被**部分证伪**，前提是补上「无算式步」这一类）。
- `终答对但步骤有错` 的 54 条 ⇒ 用**模板**修执行（⛔ 不用老师轨迹：老师不负责修这个）；失败 84 条 ⇒ 老师轨迹。
- `build_hybrid_recipe_20261130.py` 的规则已按此修正（`rft / template_fix / teacher` 三源）。

**B. K4 模式（6/84 时）**：**全部 inconsistent**（不是 stubborn）。FPRT 的处方是：
  - stubborn ⇒ 打破错误概念；
  - inconsistent ⇒ **结构化框架**（而不是概念纠正）。
  ⇒ 这意味着：对这 84 条，**模板（B 臂）可能才是对的纠错信号**；A（老师自然语言轨迹）与 B 的对比正好检验这一点。
  ⚠ 6/84 只是早期读数，⛔ 不据此定论；全量 ≈06:45。

**C. 试点设计的三个候选（⛔ 未选、未跑）**：

| 方案 | 训练集 | 步/臂（2 epochs） | 老师信号占比 | 优点 | 代价 |
|---|---|---:|---:|---|---|
| **F 失败only** | 84 fail + 25 replay | 13.6 | 84/109 = 77% | 最干净的「老师轨迹能否修失败」检验 | 功效低 |
| **A 全 300** | 300 + 90 replay | 49 | 84/390 = 22% | 功效最高（预注册回落） | 稀释老师信号、过训已解题（AdaSTaR 警告） |
| **M 平衡** | 84 fail + 84 正确 + 50 replay | 27 | 84/218 = 39% | 折中 | 选题规则是新的，需预注册 |

⛔ 我**不现在选**：等 K4 全量（模式分布）+ 顾问红队（§14 待写）再定。

**D. 顾问（2026-12-01 02:5x · `_advisor_pilot_options_20261201.md`）**：
- 选 **M**（F 功效太低；A 稀释老师信号且 49 步易过拟合 replay）；
- **B（模板）更可能赢**：inconsistent = 缺稳定框架，模板把步骤结构外化；
- 零成本预判：84 条失败的**模板覆盖/步骤对齐率**；<50% ⇒ 瓶颈不在框架，pilot 白跑。

**E. ⚠ 我们自己的数据给出更硬的警告（⛔ 不是顾问的话）**：
601 的 270 条失败里 **88.9% 是执行错**（§2.41）；而模板对 84 条训练题是 **100% 覆盖**的
（它们本来就在 T1 语料里），模型**看过仍错** ⇒ 瓶颈在**执行**，不在框架覆盖。
⇒ 「重放模板 / 加老师轨迹」**可能修不了执行**。试点前必须做 84 条的**步骤剖面**
（用 K4 的 4000 字 raw，零 GPU；若 baseline 的 2000 字 raw 截断则只用 K4 的采样 raw）：
  - 执行错占多数 ⇒ **先转 RFT-on-correct + 数值/解码线**，⛔ 不先跑 data-form pilot；
  - 计划错占多数 ⇒ 模板/结构化纠错才有意义，M 方案成立。

## 13. 最终裁决（2026-11-30 21:0x · 文献 + 顾问 + 二/三次思考）

1. **Stage-1 只跑 A（老师轨迹 · 失败子集）+ B（模板 · 同 id）**。
   - 先数 RFT 分支：若「终答对且每步自洽」的样本 **<10%** ⇒ A 实际是**纯老师蒸馏**，报告里如实写「on-policy 名存实亡」（顾问点①）。
2. **不跑 B（digit-weight）/ C（check 字段）**：17 步内梯度噪声会放大、check 与逐位判分错位（顾问点②③）⇒ 先验证「老师轨迹能否迁移执行」。
3. **防「低于底模」的零成本 guard**：
   - 预注册 300 题评测子集：`_pilot_eval300.json`（60/族 · **sha256 c9f303ff…** · 固定 id，⛔ 不看对错选层）；
   - 训练前用**底模**在同子集的读数锁基线（base 601 已覆盖；同仪器）；
   - 训练后同子集**配对**；低于基线 ⇒ **回滚**，不进入正式 601。
4. **效率**：失败子集 × 2 epochs ≈ **17 步/臂 ≈ 5.4 h**；评测 300 子集 ≈ **3 h/臂**；
   两臂 + base guard ≈ **20 h**（原 36 h 的一半）。
5. 文献/顾问均已写入；**Tier 2/3（digit-weight、check）在 A 有信号之后**，⛔ 不混进 17 步的试点。

---

**F. K4 全量（2026-12-01 06:40）与步骤剖面（本轮决定性）**：
- K4：84/84 · **inconsistent 83 · sporadic 1 · stubborn 0**。
- 84 失败的 420 个 raw（全部可解析）：**exec 410 (97.6%)** · plan 5 · no_step 5；按题多数 **exec 83/84**。
- ⇒ 预注册 §13.1 E 的判决触发：**执行错占多数 ⇒ 不跑 data-form pilot（老师轨迹/模板）**。
  老师轨迹与模板都只是「同样的数字」，修不了执行；这条线按它自己的预注册**停止**。
- 自一致性/验证器（同一批 raw）：有正确样本 **32/84 = 38.1%** · 5 票多数只 **6/84 = 7.1%** · 步骤自洽挑样本 **5/84 = 6.0%**
  ⇒ 朴素自一致性/确定性验证器都救不了；**训练过的 verifier / 老师 reranker** 才可能逼近 38%（新的部署臂）。

**G. 新 Stage-1 候选：RFT-on-correct（⛔ 未跑）**
- 数据：**162 条**（step-clean 103 + 无算式步 59，都是学生**自己**的 raw）+ **30% replay ≈ 49 条** = 211；
- A = RFT（学生 raw，`--target-raw`）· B = 模板（同 162，默认渲染）；
- 2 epochs ≈ **26 步/臂 ≈ 8.3 h**；评测 300 子集 + hard_ruler + 47 恢复 + base guard；
- 对照的是「**on-policy 自蒸馏** vs **重新暴露模板**」，不是老师轨迹。

## 附：本件的产出与核对

```bash
cd logs/tmp/_mc4
python -X utf8 teacher_trace_capture_20261130.py --limit 2      # 试点（已过：2/2 · ans_ok 2/2）
python -X utf8 teacher_trace_capture_20261130.py --workers 8    # 全量（幂等；峰时自动停）
# 统计：ans_ok 率 · completion_tokens 分布 · 与冻结 601 的 id 交集（⛔ 不靠前缀）
```
