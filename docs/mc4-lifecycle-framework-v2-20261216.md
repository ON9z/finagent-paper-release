# MC-4 全生命周期执行框架 v2 草案（2026-12-16）

> **状态：草案（S5），未冻结/未替换 v1.6**。旧框架 `docs/mc4-distill-training-framework-20261215.md` 保留原样；本草案把 S1–S4 的可复核结果收敛为层、定义、阈值与闸门建议。用户确认后再写新版本行/新 freeze。

## 1. 从基座到输出：七层全生命周期（每层写清是什么/为什么/怎么做）
| 层 | 是什么（运行对象） | 为什么（机制/构念） | 怎么做（表层闸/记录） | 当前证据状态/待核 |
|---|---|---|---|---|
| L0 基座/表示 | Qwen2.5-7B-Instruct 4-bit NF4、tokenizer/数字表示、28 层 | 表示/量化/上下文决定可表达与数值路径；旧解剖层/头定位 NO_INSTRUMENT | 固定 base snapshot/tokenizer/quant；记录 base hash；不做层/头手术（无仪器）；换基座只作单变量臂 | 旧解剖 R1–R4/层头=E2 旧模型/单 checkpoint；无新仪器；当前不先改基座 |
| L1 数据/PIT/治理 | 语料/题面/PIT 台账/许可/PII/血缘/split | 未来泄漏、口径差、污染、缺失会制造假提升；复权事件有 known_at/effective_at | 双时间戳；raw 默认；adjusted 需 as-of 事件/快照/前缀不变性；去重先 split；WorkBuddy dirty/iw fast/live WebSearch 隔离；许可/PII 逐项核 | PIT 口径旧 E1/E2；DB 覆盖缺口旧记录；本轮未重查 DB；D04 待修 |
| L2 蒸馏/课程 | 教师目标 construct/clean/audit/step_records/负池/回放 | 教师私有思维不可审；教师一致≠正确；教师可达/容量/轨迹选择影响蒸馏；窄语料可遗忘 | 两步 Call1/Call2 可审计摘要；`reasoning_content` 排除；S1–S11 切步；独立 question 数/step 数分列；12/78/10 mix 待冻结；回放/负例/拒答双面 | 当前 v3 CoT train 20q/367 steps、dev 5q/92 steps（E0）；独立 n 小；旧 R1–R4/教师可达 E2 只在 S6 候选 |
| L3 训练/优化 | 4-bit NF4 QLoRA、bf16 frozen、chunked CE、LoRA、seq/accum/epochs | 剂量=steps/tokens，不是行数；chunked CE 归约/packing/mask/schedule 会改变学习信号；中间 ckpt eval 测过拟合 | manifest 必须记录 runtime_flags/loader/quant/schedule/effective batch/supervision tokens/seed/数据顺序；按步记录 loss 分子分母/LR/grad norm/监督 token；ckpt eval/早停；不把 train loss 当能力 | 当前在途 `v3_cot_pilot_train_rawv1` 367 rows/45 opt steps；manifest `system_prompt` 元数据错（D08，实际 load 用 row system）；旧马拉松剂量 E2；需 S5 修+核 |
| L4 适配/量化/合并 | adapter/merge、训练-评测同 loader/同量化 | 量化/数值路径差异可误读为能力差异；同 loader 是公平比较必要条件 | 记录量化/double quant/dtype/merge 步骤；同 loader 对比；量化差单列；adapter/基座/语料三元组 hash | 旧量化/loader 读数 E2；新 gate 检查 manifest；S6 可复核 |
| L5 解码/输出契约 | prompt/JSON schema/assessment/decoding/max_new/stop/parser/拒答 | 输出预算/格式/字段序影响可见推理；旧 pilot 提示严格 JSON 可能伤算术（待复现）；解析失败/截断会翻转结论 | 同解码/同预算/同重试；记录 finish_reason/hit_max_new/gen_tokens；ITT 失败计入；canonical 保留、audit_extension 并行；双评分回归前不替换；rating 不作收益预测 | 旧 R1–R4=E2 假设；当前 schema dev 只 teacher-forced NLL（pilot）；无新生成评测；D05 待回归 |
| L6 评测/治理/部署 | PGRS、盲测、人评/κ、统计、成本/许可/模型卡/漂移/回滚/红队 | 选择偏差/缺失/聚类/多重比较/评分者偏差会假阳性；合规是前提 | 预注册 MDE/ITT/PP/聚类/多重校正；死金标/饱和审计；judge 校准；成本 per success；模型卡/回滚/漂移/红队；70 格矩阵逐格负责人 | 预注册 v2 草案（D01–D03 待裁决）；旧 70 格计数 E2 本轮重生成矩阵待复核；治理多为后置缺口 |

## 2. 核心定义（详见 `docs/mc4-definitions-v2-20261216.md`）
- 变强、超越老师、教师可达、证据落地、NLL 代理、迁移判据、不退化、校准、拒答、独立单位、成本 per success、生命周期覆盖——全部按「操作定义/指标/分母/必要-充分条件/反例/脚本/非目标」写；不再用无范围的全称/iff。
- 关键改写：EID 存在是必要不充分；schema 通过只是解析硬闸；教师一致不单独证明构念效度；NLL 代理非必要非充分（除严格同分布等价定义）；旧迁移 iff 降级为操作命题；PIT 无 as-of 证据隔离是保守默认非逻辑必然；暂时核不了只能隔离不能撤回。

## 3. 与 v1.6 的关系（不删旧；只新建版本）
- v1.6 的 SOP/冻结/流程/PIT/回填仍有价值；v2 草案修正/限定的是：
  1. 样本量/不可评率算术与阶段（旧文把 107/135 写成 79.85% 抄错；15% vs 20.7% 需阶段化）；
  2. 阈值并存（κ 0.6/0.7、schema 98/99/95%、格式 1%/2%）需阈值总表；
  3. PIT 旧句「注明前复权」与 raw/as-of 冲突；
  4. canonical vs audit_extension 未回归前并行、不合并；
  5. 配比两套需标阶段/最终 manifest；
  6. 计数/版本以冻结路径+时间+hash+单位为准（旧 70/5 vs 200/15 是版本/时效候选，不判旧研究全错）；
  7. 训练 manifest 元数据 `system_prompt` 在 raw 模式误写（D08，待修）；
  8. 旧解剖/马拉松旧读数标 E2，不当当前事实；迁移判据/行数等价过度断言降级。
- 旧框架文件暂不改历史段；待新版本冻结时只追加版本行/引用本草案与新预注册；旧盲测/旧冻结不动。

## 4. 执行闸（建议；脚本先 selftest）
- `scripts/_mc4_claim_check.py`：文档数字/阈值作用域机械检查；已知坏样必红（当前 selftest 3 bad/3 good PASS；扫描旧文档报出 3 处 107/135 的 79.85 误算）。
- `scripts/_mc4_lifecycle_gate.py`：训练 manifest 必填/runtime_flags/corpus system 一致性、split manifest、step_records 题级跨 split/target in prompt、eval JSON 结构；selftest PASS；现有 schema pilot manifest 实测报 `manifest_system_mismatch`（D08）。
- 仍需建/接的闸：PIT as-of 事件证据包检查、loss mask 只 target 断言（not just target in prompt）、future suffix 检查、评测 `hit_max_new`/ITT 缺失表、双评分回归、judge κ/α 校准、成本/许可/模型卡。
- 现有 `_mc4_pit_gate.py`、`_mc4_split_manifest_v2.py`、`_mc4_step_records.py`、`_mc4_cot_audit_v3.py`、`_mc4_audit_schema_adapter.py` 待逐一回读/复核后再宣称通过（不继承旧 PASS）。

## 5. 2026-12-16 三轮裁决（详见 `docs/mc4-decision-record-20261216.md`）
1. **缺失/样本**：固定 135 ITT 主分析；双可评≥107/135、非平局≥90；精确双侧符号检验；旧≤15%废弃；不扩样；PP仅敏感性；不达门槛报未决。
2. **judge**：人工双标 Krippendorff α≥0.70（≥30题，每层≥6）；LLM judge 对仲裁 κ≥0.60+macro-F1≥0.70+acc≥0.75；删除 κ/α 比值。
3. **schema 阈值**：数据/教师准入≥99%、学生终评≥98%、训练验证<95%停训/回滚；旧>1%改训练告警；hard audit≥90%另列。
4. **分层**：不做层间确证；每层可评≥18/27仅覆盖闸；层间只描述+CI；若层间推断需每层≥90（总≈450）另立项。
5. **配比**：正式v3主训 12/78/10，子配额回放≥4%/unknown·拒答≥4%/负例≥2%（最小30/30/15独立审计）；on-policy/DPO独立后置；当前CoT pilot不回溯改。
6. **冻结**：预注册内容裁决为 v2.1，但 `_v4_freeze_2_0.json` 仍 active=false，待最小验证（≥30题端到端pilot、人工双标α、脚本阈值一致、泄漏检查等）后再激活；旧件保留。
7. D08 元数据修复：在途 CoT 训练结束后修 `mc4_qlora_train.py` manifest 生成（不打断在途；实际训练用 row system）；D16/D17 在下一轮正式训练前修/复核。

## 6. 下一步（S6，受控；不打断在途）
- 先读在途 CoT pilot/dev 结果（仅 pilot）；零 GPU 先做中间 ckpt/loss 分析、死金标/饱和审计、阈值/功率复核；
- 低成本诊断按序可裁：梯度 cosine、中间 ckpt eval、decode sweep、同 loader 复核、严格 JSON 三臂（自然语言/严格 JSON 仅答案/严格 JSON+草稿）、回放抗遗忘、2 seeds；每项预注册 MDE/预算/停止。
- 不把 pilot/单次/饱和面当结论；无显著不写变强；无 alpha 不写证明无能力。
