# 蒸馏设计 v1（2026-12-15；顾问 + 文献 + 我方实测）

## 0. 先纠正四个前提（顾问 + 实测）
1. 「答案-only 算数 10/10」不是推理蒸馏成功：那是 quote 选证据 + 选代码算子（工具选择），不是算术/因果推理。必须分开报「算子选择 / 执行 / 最终答案」。
2. 教师 logprobs 近乎 one-hot 只测了**答案位**；推理位没测，API 也不给 reasoning_content 的逐 token logprobs ⇒ 工程结论是「token-level OPD 不可行」，⛔ 不是「OPD 理论无信息」。
3. **隐藏 CoT 不可蒸**：API 只给 surfaced `reasoning_content`，不给 hidden states/logits；要 hidden 只能换开放权重教师。
4. 丢弃 269,217 个教师推理 token 是管线错误：正确做法不是直接训 3–9k 原文，而是**保存 → 解析 → 压缩成 ≤384 token 结构化步骤 → verifier 过滤**。

## 1. 该蒸什么（按面）
原则：**蒸「可验证的决策 + 证据 + 工具 + 核验」，不蒸自然语言长思考**。统一格式：
`任务 → 计划(≤3 步) → 证据/引用 → 工具调用(参数) → 核验(可执行) → 最终提交`；推理必须在答案前、答案不进输入。

| 面 | 蒸馏目标 | 算法 | 不做 |
|---|---|---|---|
| 路由 | 决策标签+工具 JSON+参数+置信/拒答（≤128 token） | 短决策 SFT + 精确匹配拒绝采样；歧义样本 DPO | 不蒸长 CoT |
| 计算 | quote + 参数化程序/算子调用 + 执行结果 + 核验 + 最终 | 程序蒸馏 SFT + 执行器拒绝采样 + 步骤级过程监督；变量绑定/rebind 增强，禁写死 | 不蒸自然语言算术 |
| 治理拒答 | 政策类别+短拒绝+安全替代 | SFT + 硬负例 DPO；同时保 benign 近例 | 只追 safety 致过度拒答 |
| P2 咨询 | claim–evidence–citation + 短答 + 何时查/拒 | grounded SFT + 引用校验拒绝采样 + fact/safety DPO | 不蒸闭卷事实；不把教师幻觉当事实 |
| 选股 | 计划→工具调用→筛选条件→时间戳/数据核验→结论+免责 | 结构化工具轨迹 SFT + 确定性筛选器拒绝采样 + 合规 DPO | 不蒸自由长推理；不让模型编数据 |

关键：计算面用执行器、选股面用确定性筛选、治理面用政策分类器、路由用 JSON schema 做硬约束；**教师只负责组织步骤/压缩表达，⛔ 不当最终裁判**。

## 2. 算法可行性排序（7B 4bit QLoRA / 8GB）
1. **短结构化 rationale SFT**（answer-free 输入，completion-only loss）— 高
2. **拒绝采样 best-of-N + 可验证奖励筛 → SFT**（N=4–8 离线）— 高/中
3. **结构化过程监督**（只对可自动检查的步骤：quote 匹配、工具参数、执行、政策检查）— 中高
4. **DPO/ORPO 偏好对**（治理拒答、P2 safety、commit 修正）— 中（两次前向，seq1024 可跑；1k 对 1 epoch LR 5e-5）
5. **课程蒸馏**（格式→1–2 步→3–5 步，短→长且 capped）— 中
6. **OPD 序列级替代**（无 logprobs 不能用 token-level）：student rollout → 教师 rubric 批评 → verifier 硬筛 → SFT 修复/DPO 偏好 — 中低
7. **RLVR-GRPO** — 低/很低（7B 4bit 多 rollout 显存风险；后置，先用离线拒绝采样/DPO）

## 3. 防「抄答案」与模板记忆
1. 答案不进输入；训练/推理都先生成 rationale 再提交；loss mask 掉 prompt/工具观察。
2. 答案置换 / 选项置换（换实体/数字/候选）。
3. 证据/反例扰动（corrupt quote、删关键证据、改数字）→ 答案应改变或拒答；不变=shortcut。
4. 强制中间步骤检验：quote 必须是源文子串；工具参数过 schema；算术走执行器；政策过分类器；最终答案被 checks 蕴含；任一步失败 trace 不入 SFT。
5. commit 检验（small students reach right value but do not commit）：中间证据对但最终提交错 ⇒ 用 DPO 偏好「正确 commit」。
6. 模板记忆控制：按模板/实体/时间切分（非随机）；held-out template；paraphrase、slot randomization、n-gram 去泄漏；100% 模板语料先扩自然改写。
7. 最短充分 rationale：通过 verifier 的 trace 里选最短，抑冗长 CoT 与模板复制。

## 4. 训练配方（8GB）
- seq 默认 1024（prompt≤512，target≤512）；seq 2048 仅长证据且 target≤768。
- QLoRA：4bit NF4 double quant，r16 α32 dropout0.05，全 linear；paged AdamW 8bit；grad ckpt；batch1 ga16；LR 1e-4 cosine warmup 5%；epoch 2–3 + early stop。
- 样本量：每面 300–500 pilot → 1k–2k；总量 5–8k 足够，不堆 269k 原始 token；拒绝采样 N=4–8 接受 1–2k。
- 多任务：A/D 已见互相干扰 ⇒ **优先每面独立 LoRA adapter**；单 adapter 须 20–30% replay + 任务 tag + 逐面 accept test；掉 >2–3pt 或 safety 降 ⇒ 回滚（SEAL++ 式 replay+accept+rollback）。
- 回归：每轮保留治理与 P2 replay；safety 不降、benign 拒答不升 >5% 才接受；选股/P2 时间切分 + 实体留出防 KTD-Fin 类泄漏。

## 5. 第一步实验（计算面最小因果实验；排在 A/B 与选股链之后）
- 300 条教师轨迹 → 压缩 ≤256 token 结构化样本 → 同一 QLoRA 三臂：
  A 答案-only ｜ B 结构化短 rationale（答案不进输入）｜ C 结构化 + verifier 过滤。
- 评 clean / rebind / corrupt / 答案置换 / held-out template。
- 判据：B/C 在 rebind/corrupt 上显著优于 A 且扰动会改变 rationale ⇒ 再复制到路由、治理拒答（各 200–300 条），最后 P2/选股；否则先修数据与 verifier，⛔ 不换算法。

## 6. 文献（本轮 `_ds_search.py`）
- MI-Distillation 2026：短 CoT 对 1.5B/3B 更优，7B 上长 CoT 仅略优 ⇒ 我们用短结构化。
- Teach Small Models to Reason by Curriculum Distillation（EMNLP 2025）：直接强 LRM→弱 LLM 常失败 ⇒ 课程+压缩。
- The Verifier Gap（2026-04）：SFT 推理轨迹不迁移因果验证（MTSP）⇒ 用 verifier 过滤 + 扰动检验。
- 「small students often reach the right value but do not commit」（2026-09）。
- OPD 综述 2026（反馈不可靠/支持截断/信用分配）；SPEC-Distill 2026；RLKD（AAAI 2026）；SEAL++（replay+EWC+accept+rollback）；KTD-Fin（泄漏控制+归因）。

## 7. 立即动作（不打断在途：eval_A / chain42 / chain43 / i问财选股基线）
- `_mc4_select_teacher.py` 已改为保存 `reasoning_content`（后续教师调用全落盘）；i问财 深度思考模式 20 次/日可用于小样本推理轨迹探针。
- TODO（GPU 空闲后按序）：`_mc4_teacher_traces.jsonl` 采集（计算面 300 条）→ `_mc4_trace_compress.py`（解析为 {plan,evidence,tool_calls,checks,final} ≤384 token）→ 三臂实验。
