# DeepSeek 咨询（2026-10-23 凌晨）· 7B 学生如何在**未训过的行业簇**上迁移

> ⚠ 问题正文 = `logs/tmp/_mc4/_advisor_ask_v5transfer_20261023.md`（整份发送，单一事实源）。
> ⚠ 本页**只是提问与答复** —— 落地另记，⛔ 不改任何预注册判据。

- 时间：2026-10-22 23:19:29
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，4049 字符

---

【唯一结论】  
在你要的“同信息非劣 δ=0.05（12/240）”合同下：**不能承诺 7B 在 15 个未训簇上达到或超过老师；现有文献也没有直接证明哪条训练形状能把“行业簇映射规则”迁移到未见簇。** 可执行决策是：**先做 S2 的双侧同权确定性解析器（0.6 GPU h 判活），但标 `construct_changed=true`，不计入原口径；原口径内按 S1→S5→S3 做杀死实验，S3 不作主线。若 S1 在 ≤2 GPU h 内不能把 v5 未训簇 `exec_check` 拉到 `teacher_mean-12` 以上，停止“靠训练迁移簇映射”的路线。**  
外部文献我只到**摘要级**，未读全文；下面标【文献·摘要】或【推断】。

---

## 1. 先修前提：你问法里有 4 个会制造假结论的点

1. **229/240 不是验收门槛。** F6 同配置 3 次是 218/221/229，单次 229 是上抽样。v5 必须用老师 API 跑 3 次，定义  
   `teacher_mean = mean_r acc_teacher(r)`，学生同 3 次。用 229 当线会把门槛抬到 217；用均值 222.7 门槛是 210.7，差 6.3 题。  
2. **240 题不是 240 个独立样本。** 15 个未见簇 × 15 句式，有效独立单位约 15 个簇；δ=12 题 = 0.8 个簇。题级精确 p 不能外推到 v5。判据应写：  
   `Δ_c = acc_c_student_mean - acc_c_teacher_mean`，对 15 个簇做 cluster bootstrap；非劣 = `bootstrap_lower_95(mean(Δ_c)) > -0.05`。  
3. **S1 有泄漏悖论。** 合成样本若覆盖 v5 的 15 簇口语名，就是泄漏；若不覆盖，只能教“格式/规则句式”，不能给未见名字的父类知识。除非模型预训练已有世界知识。先做零样本探针：v5 每簇抽 1 个名字，同句式无 `RULE_BLOCK`，跑 15 题，`pass<5/15` 则 S1/S3 没有可被格式放大的知识，直接砍。成本 ≤0.1 GPU h。  
4. **F4 的机制不是“缺规则表示”，是 OOD 槽位用高频值填空。** 训练形状 S1/S3/S5 都在教内部映射，但没有直接惩罚“不知道就填高频”。反例形状：模型能复述“玻璃→建筑材料”，解码时仍因先验输出“非银金融”。证伪器必须同时看 `exec_check` 和错误类型：`wrong_by_high_freq_fill / total_wrong`。

---

## 2. 形状排序 + 最便宜证伪器

排序口径：**先按“同信息合同内可计入”**。S2 是构念变更，单列；S4 在只给学生表时直接不作数。

| 排序 | 形状 | 迁移证据强度 | 外部来源 / 阅读层级 | 最便宜证伪器 | GPU 小时 | 判死阈值 |
|---|---|---|---|---|---|---|
| 1 | **S2 双侧同权 `resolve_industry`** | 工程确定性最高；文献只证明工具调用可学，不证明行业映射可学 | Toolformer arXiv:2302.04761；ReAct arXiv:2210.03629【文献·摘要】；确定性解析是【推断】 | 不训练，老师/学生同 prompt 同工具，v5 跑 1 次 | **0.6** | `call_rate_unseen<0.8` 或 `pass_v5 < teacher_mean-12` → 死；若只是不调用，加 200 步格式 SFT +0.3 h 再判 |
| 2 | **S1 规则化语料** | 中低；合成指令可提升格式遵循，不证明 OOD 规则 | Self-Instruct arXiv:2212.10560【文献·摘要】；OOD 迁移是【推断】 | 先零样本探针 0.1 h；再训 600 步 synthetic-rule（只用已见 16 簇名字），与 mapping-only 同配置对照，各评 1 次 | **≤2.0** | `pass_v5 < teacher_mean-12` **或** `Δ_synthetic_vs_mapping < +2 题` → 死 |
| 3 | **S5 留出簇课程** | 低；只改 batch 顺序，不加信息；DG 文献里 ERM 常是强基线 | DomainBed arXiv:2103.02503【文献·摘要】；课程收益是【推断】 | curriculum vs random-order 同数据同步数各 1 run，v5 各评 1 次 | **≤4.0** | `Δ_curriculum_random < +2 题` 且两者都 `< teacher_mean-12` → 死 |
| 4 | **S3 理由链蒸馏** | 低；理由蒸馏在同分布有提升，OOD 映射无直接证据；你已有格式学习反例 | Distilling Step-by-Step arXiv:2305.02301；SCoT arXiv:2206.02336【文献·摘要】 | 老师 API 生成已见簇理由链；rationale vs answer-only 各 600 步，v5 各评 1 次 | **≤2.0** | `Δ_rationale_answeronly < +6 题` 或理由臂只提高格式合规、不提高 `exec_check` → 死 |
| 口径外 | **S4 推理期检索/498 表** | 效果高，但信息不等；RAG 证明知识访问，不证明同信息能力 | RAG arXiv:2005.11401【文献·摘要】 | 只给学生表：不做 GPU 实验，直接标无效；同表给老师则退化为 S2 | **0 或 0.6** | 表含 `L2/L3→L1` 且只给学生 → 作弊；给老师同表 → 按 S2 判，且老师可能饱和到 240，非劣线变 228，反而更难 |

> 复算：`GPU h = steps × sec_per_step / 3600 + eval_runs × 0.6`；0.6 h 是按 240 题、`max_new_tokens≈256`、7B nf4 在 4090 上的保守单次评测预算。实测 `sec_per_step` 写进 run manifest。

---

## 3. S2“改判据”与“移动球门”的可执行分界

**一句话写进判据文件：**  
> 判据只检查最终对 `gold_tool` 的调用及其 `exec_check` 结果；允许任意前置 `resolve_industry` 调用，但同一解析工具/别名表必须在老师臂与学生臂同时可用并写入 run manifest，否则该臂记 `construct_changed=true`，不得进入同信息非劣统计。

换句话说：**多段调用不是移动球门；单侧加工具、或把 gold_tool 从 `get_industry_stocks` 改成 `resolve_industry`、或把正确性改成“解析成功”才是移动球门。**

---

## 4. 你漏掉的形状

1. **S6 训练-free 强制函数调用/语法约束。** 解码器限制为先 emit `resolve_industry` 或 `get_industry_stocks`，不允许直接输出 L1 名。它是 S2 的实现，但比 SFT 便宜：0.6 GPU h 看 `call_rate_unseen`。  
2. **S7 非 LLM 确定性 resolver 基线。** 对 498 个名字做 exact + fuzzy top1，CPU 即可，0 GPU。先跑它：若 resolver 单独在 v5 上 ≥ `teacher_mean-12`，则问题不是 7B 能力，是接口缺失；不要再去训簇映射。  
3. **S8 置信度门控/拒填。** 在 `resolve` 前加“低置信→必须解析/拒填”门控，并对 F4 的高频混淆做 unlikelihood。它只覆盖已见 5 簇，不能单独迁移，但能便宜证伪“高频填空”是否主因：0.6 GPU h 看 `wrong_by_high_freq_fill` 是否下降。  
4. **S9 预训练世界知识探针。** 同 v5 句式但去掉 `RULE_BLOCK`，每簇 1 题，看模型是否本来就知道 `玻璃→建筑材料`。若不知道，S1/S3 的“教规则”没有可放大的知识，直接死。

---

## 5. v5 验收公式（写进脚本）

```text
pass_i = 1 if exec_check(tool_calls_i, gold_i) else 0
acc_c_arm = mean(pass_i for i in cluster c)
Δ_c = acc_c_student_mean - acc_c_teacher_mean
NI_pass = bootstrap_lower_95(mean(Δ_c), clusters=15) > -0.05
positive_control_ok = pass_pos_student >= pass_pos_teacher - 1/15
```

“超过老师”不是你的验收口径；若真要宣称超过，需 `bootstrap_lower_95(mean(Δ_c)) > 0`，以 F6 的 218/221/229 噪声和 15 簇有效样本，240 题下不便宜，别把单次低抽样当超过。
