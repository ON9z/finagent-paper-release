# DeepSeek 咨询（2026-10-10）MC-4 第三十三轮：语料该不该覆盖尺子所考的契约空间

> ⚠ 触发：用户 2026-10-10 逐字「蒸馏一定要做、一定要成功（利用一切手段进行研究）」；本轮=拿【逐题失败实测】回问第 32 轮的形状（该事实第 32 轮没有）。
> ⚠ 结论**未落地** —— 本页只是提问与答复，落地另记。

- 时间：2026-10-11 00:01:12
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，4166 字符

---

## Q1

**结论：应当覆盖尺子所考的契约空间。契约原子可与 203/P3 相同；输入模板与全配对不得相同。**

把 Q1 旧话里的“规则语义”限定为 `E` 的函数逻辑；标签集、参数名、字段名、代码映射是 `C` 的值域，不是规则语义。值域必须全量覆盖。刻意留不相交标签集，测的是任意符号绑定/元学习，不是生产机械任务。

**判据（可冻结、可复算）**

对每题 `q` 定义原子集合：

`A(q) = {tool_name, param_names, enum_values, label_set, field_names, code_map_pairs, output_schema_keys}`  
`A_eval = ∪_{q∈203} A(q)`  
`A_train(v) = ∪_{x∈corpus_v} A(x)`

合法覆盖：

1. `A_eval ⊆ A_train(v2)`；每个 `a∈A_eval` 有 `count_train(a) ≥ 1`。
2. 输入模板指纹：  
   `T(prompt) = SHA256(normalize(replace_slots(prompt, "<SLOT>")))`  
   要求 `T_eval ∩ T_train = ∅`。
3. 全配对指纹：  
   `P(prompt, canonical) = SHA256(T(prompt), slots_values, canonical)`  
   要求 `P_eval ∩ P_train = ∅`。

满足 1 且满足 2、3 ⇒ 不是教到考点，是契约覆盖。  
若 `T_eval ∩ T_train ≠ ∅` 或 `P_eval ∩ P_train ≠ ∅` ⇒ 是教到考点。  
若 `A_eval \ A_train ≠ ∅` ⇒ 对应失败题测的是世界知识/新符号绑定，不能作为生产机械任务门。

## Q2

**结论：`R` 按契约 `C` 编译扩充；老师仍只造自然语言表层与 slots；`canonical` 一律由 `E(R_version, rule_id, slots)` 重算。**

冻结字段：

`contract_spec_v2.json`  
`tools[].params[].{name, aliases, type, enum, required, default}`  
`labels[task]`  
`fields[task]`  
`code_map[surface] = canonical_code`  
`R_manifest_v2.json`  
`rule_id, E, atoms, e_hash, c_hash, r_hash`

`R_v2 = R_v1 ∪ compile(C_v2)`，`compile` 只做 schema 到规则的低熵展开，不引入自由文本逻辑。

### (a) 同一标签集、换措辞怎么判

旧规则“新契约行与 203/P3 不得逐字相同”作废，改成三层指纹：

1. `surface_hash = H(normalize(prompt) 中 slot 值替换为 <SLOT>)`
2. `contract_hash = H(task_type, rule_id, sorted(atom_set), canonical_schema)`
3. `pair_hash = H(surface_hash, slots_values, canonical)`

判定：

- 必须 `surface_hash ∉ eval_surface_hashes`
- 必须 `pair_hash ∉ eval_pair_hashes`
- 允许 `contract_hash ∈ eval_contract_hashes`
- 允许 `label_set`、`param_names`、`field_names`、`code_map_pairs` 与 eval 相同

同一标签集换措辞：只要 `surface_hash` 不同且 `pair_hash` 不同，合规。若 `surface_hash` 相同，判泄漏；若 `pair_hash` 相同，判逐字泄漏。标签集相同不算碰撞，因为它是输出值域。

### (b) 参数空间

**按工具 registry 全量覆盖。**  
`P_t = {p.name} ∪ aliases`。要求：

`∀t, ∀p∈P_t: count_train(t, p) ≥ 1`  
`∀t, ∀p∈P_t, ∀v∈enum(t,p): count_train(t,p,v) ≥ 1`  
每个 required 参数至少一个缺省样本，每个可选参数至少一个显式样本。  
别名对如 `days` 与 `limit` 必须分别有显式样本，并覆盖同时出现、互斥、缺省三种组合中的可执行组合。

若 registry 未声明但评测出现，先补 registry，再生成；不得让模型猜。

### (c) 指数名到代码映射

**算契约，进 `code_map`，进 `R` 常量表。**  
判据：`M_eval ⊆ M_train`。  
每个 `(surface, canonical_code)` 至少 1 条样本，`canonical` 必须逐字等于 code。  
若生产上不想让 LLM 学，应在工具层外挂解析；但评测考它时，训练不覆盖就是外推，不算契约覆盖涨。

## Q3

**结论：要改冻结件。203 必须降级为 dev，另建确认集；否则预注册性质已被破坏。**

改动不破坏“旁挂哈希 + 预注册”的方式：

新增：

`R_manifest_v2 = {r_hash, e_hash, c_hash, code_map_hash, rule_list}`  
`coverage_plan_v2 = {A_eval, T_eval, P_eval, required_atoms, coverage_target}`  
`freeze_manifest_v2 = {H(R_manifest_v2), H(coverage_plan_v2), seed, timestamp, git_commit}`  
`eval_role.json = {203: dev, tool_contract_v2_holdout: confirm}`

生成前先落盘并冻结 `freeze_manifest_v2`。每个样本记录：

`sample_hash = H(prompt, canonical, rule_id, slots, r_hash, c_hash)`

老师接口改为：

`teacher(prompt_surface, rule_id, slots) -> prompt`  
`canonical = E(R_manifest_v2, rule_id, slots)`  
`G1: teacher_canonical == E(prompt)`

原冻结件“老师只生成 prompt + canonical”可保留字面，但必须加约束：老师不得自造 canonical，canonical 由 `E` 重算。  
若 `R` 由你手写扩充，必须先把 `H(R_manifest_v2)` 冻结，再生成。生成后只能新增 v3，不能回改 v2 口径。  
关键：203 的逐题失败集已被观察并用于扩 `R`，所以 203 不能再作确认集，只能作 dev/诊断。

## Q4

**结论：同一把冻结尺上比 corpus-v1 训 vs corpus-v2 训，不干净。尺子没动，不等于确认无偏。**

可复算污染判据：

`I = |(A_train(v2) \ A_train(v1)) ∩ A_fail(203)| / |A_fail(203)|`

若 `I > 0` 且 `R_v2` 在 203 首次运行之后才冻结，则确认污染。  
干净条件只有一条：

`timestamp(H(R_v2, C_v2, coverage_plan_v2)) < timestamp(first_eval_203)`  
且 `A_fail(203)` 未参与 `R_v2`。

现在不满足。203 上 v1 vs v2 的涨幅只能报探索性结果，不能报确认性增量。

**扩 `R` 后尺子涨了，涨的是契约覆盖还是分布更接近：本轮不能分开。**

可算的描述性归因：

对每题 `q`：

`C1_q = 1[A(q)⊆A_train(v1)]`  
`C2_q = 1[A(q)⊆A_train(v2)]`  
层 A：`C1=0, C2=1`  
层 B：`C1=1, C2=1`  
层 C：`C1=0, C2=0`

算：

`Δ_A = macro_v2(A) - macro_v1(A)`  
`Δ_B = macro_v2(B) - macro_v1(B)`

若 `Δ_A ≥ 1.5pp` 且 `Δ_B < 1.5pp`，且表层相似度 `D_q` 在 A/B 层无显著差，则覆盖解释占优。  
若 `Δ_B ≥ 1.5pp`，不能排除分布更接近/通用能力提升。

严格分离需要 2×2 因子：

`R ∈ {v1, v2}`  
`S ∈ {v1, v2}`

观测 `Y_{R,S}`。主效应：

`β_R = (Y_{v2,v1}+Y_{v2,v2})/2 - (Y_{v1,v1}+Y_{v1,v2})/2`  
`β_S = (Y_{v1,v2}+Y_{v2,v2})/2 - (Y_{v1,v1}+Y_{v2,v1})/2`

本轮只有 `Y_{v1,v1}` 与 `Y_{v2,v2}` 对角线，两个方程不能识别 `β_R`、`β_S` 与交互项。  
所以：**不能分开；只能给污染指标 + 分层分解，不能给因果分离。**
