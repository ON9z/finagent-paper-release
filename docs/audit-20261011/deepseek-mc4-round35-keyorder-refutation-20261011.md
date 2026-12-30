# DeepSeek 咨询（2026-10-11）MC-4 第三十五轮：round-34 的 Q1 归因被证伪 + 步数混杂

> ⚠ 触发：发现 v2 的 format 塌陷真因 = **我自己的序列化开关（`sort_keys`）**，与覆盖层设计无关。
> ⚠ 同时自曝：v1-vs-v2fix 的胜**被优化步数（96 vs 150）与占比混杂**（round-34 Q4 的判据）。
> ⚠ 结论**未落地** —— 本页只是提问与答复，落地另记。

- 时间：2026-10-11 02:06:03
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，4465 字符

---

第34轮错在没先做序列化字节审计，把“缺首键”当成内容先验干扰。以后规则：format/结构塌陷先冻结 `answer` 键序画像、首键缺失计数、训练读取再序列化参数，再谈占比/步数/内容。

---

## Q1 结论：没有残余来自 (a) 占比 / (b) 步数 / (c) 内容；`format` 塌陷可 100% 归给 `sort_keys` 缺陷。判据是“同 800/150/同占比/同内容，只翻 `sort_keys`”的配对四格 + 失败类型分解。

设坏臂 A：`sort_keys=True`，修臂 B：`sort_keys=False`，其余全冻。对 50 道 format 题：

- `b = #{A失败且B成功}`
- `c = #{A成功且B失败}`
- 失败类型 `e ∈ {first_missing, order_violation, extra_key, value_mismatch, parse_error}`

判据：

1. 解释掉比例  
   \[
   E=\frac{\#\{i: A失败,\ e_i=first\_missing,\ B成功\}}{\#\{i: A失败\}}
   \]
   要求 `E=1`，即 `18/18`。

2. 残余比例  
   \[
   R=1-E
   \]
   当前 `R=0`。

3. 占比/步数/内容排除字段必须全等  
   `rows=800, steps=150, epochs=3, batch=16, lr_schedule_steps=150, class_counts 全等, seed=20261011, optimizer 全等, tokenizer_hash 全等`。  
   内容等价比对：
   \[
   h_c=\text{sha256}(\text{json.dumps}(obj,\text{sort\_keys=True, ensure\_ascii=False}))
   \]
   要求 A/B 的 `tasks` 与 `y_hard` 逐行 `h_c` 集合相等。键序画像单独记录，不混进内容哈希。

4. McNemar exact  
   \[
   p=2\sum_{j=b}^{b+c}\binom{b+c}{j}0.5^{b+c}
   \]
   若 `b=18,c=0`，`p=7.63e-6`。

5. 非缺陷失败上界  
   修臂 B 中 format 失败 `0/50`，95% Clopper-Pearson 上界：
   \[
   1-0.05^{1/50}=5.82\%
   \]
   所以点估计残余为 0，统计上残余非键序失败率 ≤ 5.82%。要压到更低，只能扩大 format 冻结题数 `n`，上界为 `1-0.05^{1/n}`。

可冻结字段：
```json
{"arm":"A|B","sort_keys":true,"task_id":"...","class":"tc|cl|ex|fmt","rows":800,"steps":150,"epochs":3,"batch":16,"lr_schedule_steps":150,"seed":20261011,"class_counts":{},"declared_keys_order":[],"target_keys_raw_order":[],"target_keys_sorted_order":[],"model_output_keys_order":[],"first_declared_key":"...","missing_required_keys":[],"failure_type":"first_missing|order|extra|value|parse","is_correct":0}
```

---

## Q2 结论：不必重建静态替换型 v2'。唯一干净设计是 `V2fix@V1Sched`：用 v2fix 样本池，按 v1 的步数、lr 总步数、每步类曝光矩阵采样训练一臂。

确切构成规则：

1. 取 v1 的调度矩阵  
   设 v1 为 512 行、batch=16、3 epoch、steps=96。记录 v1 每个 step `b=1..96` 的类计数向量：
   \[
   M_{b,k},\quad \sum_k M_{b,k}=16,\quad k\in\{tc,cl,ex,fmt\}
   \]

2. 从 v2fix 池逐 step 抽样  
   对每个 `b,k`，从 v2fix 的类 `k` 池中，用固定种子
   \[
   seed_{b,k}=\text{sha256}(20261011,b,k)
   \]
   无放回抽 `M_{b,k}` 条。若该类池不足，则循环补齐，并记 `repeat_rate_k`；要求 `repeat_rate_k=0`。

3. 训练配置  
   `steps=96, epochs=3, batch=16, lr_schedule_steps=96, sort_keys=False`，优化器、dtype、tokenizer、seed、解码贪心均与 v2fix 一致。

4. 唯一变量  
   每个 step 的类计数、总步数、lr 总步数、行数曝光均与 v1 相同；唯一差异是填入的样本来自 v2fix 池而非 v1 池。即“契约覆盖”是唯一操纵。

判据：在 v3 上配对：
\[
\Delta macro=\frac14\sum_k(acc_k^{V2fix@V1Sched}-acc_k^{v1})
\]
分层 bootstrap 10^5 次，95% 单侧下界 `LCB > 0`，且 `format=71/71`。  
若 `LCB>0`，契约覆盖有效；若 `LCB≤0`，此前 v2fix 相对 v1 的优势来自规模/步数/占比，不是契约覆盖。

可冻结字段：
```json
{"arm":"V2fix@V1Sched","pool":"v2fix","schedule":"v1","steps":96,"epochs":3,"batch":16,"batch_class_matrix":M,"sample_hash":"...","source_hash":"...","is_cover":true,"epoch":1,"step":1,"repeat_rate_k":0}
```

---

## Q3 结论：v3 作为确认集本身够；但当前 v1 vs v2fix 两臂在 v3 上的结果不够做“契约覆盖”确认性判决。必须补 `V2fix@V1Sched` 在 v3 上的预测，不是补“同 steps 的 v1 侧”——v1 已经是 96 步侧。

v3 够的条件：

- 冻结：`eval_version=v3_frozen_288`
- 四类配额：`tc=75, cl=71, ex=71, fmt=71`
- 与 203/v2 输入零碰撞
- 主指标：
  \[
  \Delta macro=\frac14\sum_k(acc_k^{exp}-acc_k^{base})
  \]
- 分层 bootstrap 10^5，95% 单侧下界 `LCB` 用第 5 百分位
- McNemar exact 总正确/错误配对
- 最小可检测效应：
  \[
  MDE=(z_{0.975}+z_{0.8})SE=2.802SE
  \]
  若 `SE=2.31pp`，`MDE=6.47pp`。所以 v3 能确认 >6.5pp 的效应；更小效应需扩确认集。

确认性判决字段：
```json
{"eval_version":"v3_frozen_288","task_id":"...","class":"tc|cl|ex|fmt","required_keys":[],"declared_first_key":"...","output_keys_order":[],"is_correct":0,"arm":"V1|V2fix@V1Sched"}
```

---

## Q4 结论：可直接发 v2fix 800/150 产出的模型。步数/占比混杂污染的是“契约覆盖因果归因”，不污染“交付哪个完整配方”的部署决定。

交付判据：

1. 候选  
   `candidate = v2fix_800_150_sortFalse`，冻结权重哈希。

2. 基线  
   `baseline = v1_512_96_sortFalse` 或当前部署模型。

3. 部署裁决  
   在 v3 上：
   \[
   \Delta macro=macro(candidate)-macro(baseline)
   \]
   分层 bootstrap 95% 单侧 `LCB > Δ_deploy`，`Δ_deploy` 默认 0；且 `format=71/71`。  
   若满足，发 v2fix。

4. GGUF 量化门槛  
   \[
   macro\_drop=macro_{bf16}-macro_{quant}\le \varepsilon
   \]
   `\varepsilon` 预注册，例如 1pp；且 `format_quant=71/71`，`parse_fail=0`，量化后首键缺失为 0。

5. 训练预算约束  
   若交付约束含 `max_train_steps >= 150`、`max_rows >= 800`、`max_lr_schedule_steps >= 150`，直接发 v2fix。  
   若约束硬性要求 `max_train_steps=96` 或同 v1 曝光，则不能发 v2fix 150 步模型，发 `V2fix@V1Sched`。

可冻结字段：
```json
{"candidate_hash":"...","baseline_hash":"...","eval_version":"v3_frozen_288","macro_bf16":0,"macro_quant":0,"format_bf16":"71/71","format_quant":"71/71","parse_fail":0,"LCB_macro":0,"delta_deploy":0,"max_train_steps":150,"max_rows":800,"quant_method":"...","gguf_hash":"..."}
```
