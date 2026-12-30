# MC-4 知识总索引（S1 只读清点，2026-12-16）

> 本文件只做**清点与关系记录**，不是新判决；所有旧读数保留原样，待 S2–S5 复核。
> 口径：E0=本次从原始产物重算；E1=原文引述；E2=旧结论/转述；E3=推断；N=未核。数字均为 2026-12-16 只读快照。
> 规模：`docs/mc4-*.md` 120 份；`docs/anatomy-*.md` 3 份；`docs/marathon/*.md` 29 份；`docs/research/marathon-20261103/*.md` 305 份（含大量中间产物/手稿，需分层筛选）。

## 1. 定义/契约/框架（候选规范层）
| 文件 | 日期/版本 | sha256（前 64 位显示） | 角色/依赖 |
|---|---|---|---|
| `docs/mc4-distill-training-framework-20261215.md` | v1.0–v1.6，2026-12-16 02:21 | `b46f1a1ce3c068a4d11d09baefe41bc6fb87de2035861cb7ed834631f27a0a85` | 执行框架主文档（待核）；引用 §1–§19；依赖全部下游规范 |
| `docs/mc4-deepseek-cot-distill-v2-20261216.md` | v2，02:20 | `5571d055c2879054167a6d961e65f03d369cd6f11303bbcb3cb581beea8a025d` | CoT v2 设计；引框架 v1.5/v1.6、advisor notes、文献 |
| `docs/mc4-eval-preregistration-20261216.md` | v1.5，02:20 | `93244f00f59bd5bae7d6fec73326ab5e3d610e4aa72e3f8d9e1d6df68e14c8a9` | 评测预注册；含样本量/阈值/judge 条款（有候选不一致） |
| `docs/mc4-audit-schema-map.md` | v3，02:20 | `8c91895d93e60d7f5b0a4ea37c310b6e3165e915bbea715c6b62a7ae11312f8d` | canonical ↔ audit_extension ↔ PGRS 映射 |
| `docs/mc4-pit-calibre-map-20261216.md` | v1.5，00:50 | `905aea45e5e63985cb8ada1cf49f5f2fd0b44272a6d24dbfa0387e026b25e43a` | PIT/复权/PE-PB 口径；引用 DB 实测 |
| `docs/mc4-compliance-20261216.md` | v1.5，00:58 | `4fc7f51e864905d0b0e67ca75619804fccc27e2398bb916c9c6bff749b8cebee` | 合规/许可/隔离边界 |
| `docs/mc4-capability-matrix.md` | 2026-12-12 更正 | `5b85f84c98392e2ccef1132109937a684dd51f0f6659938f3becdd41929dee1c` | 能力矩阵 12 行；含「不管」清单与饱和面说明 |
| `docs/mc4-teacher-roles-20261215.md` | v1.5 | 未在本轮哈希表 | 教师角色/两轨边界 |
| `docs/mc4-conclusion-ledger-20261214.md` | 2026-12-14 | 未在本轮哈希表 | CLEL 缺陷 D1–D24、主张 C01–C28 |

## 2. 方法/机理/解剖/马拉松（深层证据候选）
| 文件/组 | 日期 | sha256/规模 | 角色/备注 |
|---|---|---|---|
| `docs/anatomy-full-dimension-matrix-20261130.md` | 2026-11-30 | `13570fe91404d3ea0ec20860531ee3a26e37a5d9ec1aa99b75c30bedf2ad19f6` | 15 组 70 格覆盖清单；**自述不替代 36 格判决** |
| `docs/anatomy-verdict-20261211.md` | 2026-12-11 | `d130dcc2c5a3e04fa2395c3b8658938b691916c2a4f5c9d7cf246ee7789d9c48` | 36/70 格计数与逐轴表；含 v4 撤回订正 |
| `docs/anatomy-verdict-20261212.md` | 2026-12-12 | `5194e7a2c4afe6f0b6df6552083ab9d2d73d0b504735895504b23b0cc531357f` | 12-12 新证据/更正 |
| `docs/mc4-anatomy-r-20261212.md` | 2026-12-12 | `4ba73ff0649a231e3f8a28c91df0f0bd10a265c92ac9633b5aa742e3ad39cec1` | R1–R4 模型剖析（10 题/30 条 trace pilot 等旧模型实验） |
| `docs/research/anatomy-thoroughness-audit-20261126.md` | 2026-11-26 | 未在本轮哈希表 | 36 格详细审计（体积大，需按节读） |
| `docs/llm-lifecycle-marathon-20261028.md` | 2026-10-28 | 未在本轮哈希表 | 马拉松→LLM 首版 16 面 |
| `docs/research/lifecycle-marathon-formalization-20261031.md` | 2026-10-31 | `ac6250ce230068f79614c46efdd5afdc5c6d21c2d01ec670f47a0e63b5d8be91` | 16 行机制映射 + 迁移判据 + P0–P4 候选 |
| `docs/research/marathon-lifecycle-spec-20261101.md` | 2026-11-01 | `caa369698aa2b1a2225dccd0bef5ca74c87d48f62aca2a767ee747e1eaef54ad` | 15 域规格 + 无对应/贡献/缺口 + 追加 |
| `docs/research-marathon-llm-lifecycle-20261102.md` | 2026-11-02 | `b2b9b7abcfd315ecba327935c0233c8e2c346ceefbc102209527da51a283f615` | 形式化/否定结论审计/实验程序/三把尺 |
| `docs/research/marathon-20261103/MARA-MARATHON-TO-ALGORITHM-20261105.md` | 2026-11-05 | `2c1367bc54c261faa131f8f9c72741472ea827e6293d82f6e9df711c70ffec91` | 数学转换手册 + 负迁移清单 + 顾问轮 |
| `docs/research/marathon-20261103/` 其余 | 2026-11-03..05 | 305 份 md（含手稿/日志） | 需按标题与日期筛选，不能整目录当结论 |

## 3. 执行脚本（表层操作）
| 脚本 | 角色 | 当前状态/备注 |
|---|---|---|
| `scripts/mc4_qlora_train.py` | 4-bit QLoRA 训练器 | 在途 `v3_cot_pilot_train_rawv1` 使用；含 chunked loss、sdpa-no-gqa、manifest/ckpt |
| `scripts/_mc4_eval_power.py` | 功效/样本量计算 | 本轮运行 `--selftest` PASS：`mde0.15_eval_pairs=84.8, with_20pct=107, mde0.10=193.8` |
| `scripts/_mc4_split_manifest_v2.py` | split v2 | 已知有 selftest（旧记录）；待复核当前规则 |
| `scripts/_mc4_step_records.py` | CoT S1–S11 step records | v3 产物 459 steps/25 q；待复核 |
| `scripts/_mc4_cot_audit_v3.py` | CoT 规则审计 v3 | 旧审计报告 92 条在盘；待复核 |
| `scripts/_mc4_pit_gate.py` | PIT hard/report gate | 旧记录 PASS；待复核 |
| `scripts/_mc4_audit_schema_adapter.py` | canonical↔audit_extension | 旧记录 roundtrip PASS；待复核 |
| `scripts/_mc4_v3_schema_eval.py` | teacher-forced dev NLL | base/pilot 结果在盘（见 §4） |
| `scripts/_mc4_full_vs_step_check.py` | full-chain vs step NLL 代理 | `_v3_full_vs_step_check.json` 在盘 |
| `scripts/_mc4_audit_universe.py` | 历史主张抽取/审计 | 旧运行 4,373 卡 / 30,997 卡；待复核 |

## 4. 证据/产物（原始文件）
| 产物 | 关键读数（文件读出；E0/E1 见下） |
|---|---|
| `logs/tmp/_mc4/_v2_d1_manifest.json`（01:30） | `records_used` 15；`total_samples` 200（5 条 ds_v2_pro_json_* + 10 条 dsx_*）；`task_type_counts` schema_dim_block 185 / weights_pair 15；rule_version `d1_build_v2.2_20261216_v2split_maxdate_2024-06-30` |
| `logs/tmp/_mc4/v2_d1_raw/raw.jsonl` | 200 行（实测 `wc` 等价计数）——**与框架 v1.6 文中「当前 v2_d1_raw 70 样本=5 memo」不是同一快照/版本，需回查历史** |
| `logs/tmp/_mc4/_v3_d1_schema_manifest.json`（02:30） | `records_used` 25；`total_samples` 335；`pit_version_counts` raw_v1 25；`task_type_counts` schema_dim_block 310 / weights_pair 25；`raw_sha256` `2edd04faa95e80f0` |
| `logs/tmp/_mc4/_v3_d1_schema_split.json`（02:52） | train 269 / dev 66 samples；split_by record/question_id every 5th；note=pilot split, not formal blind |
| `logs/tmp/_mc4/_v3_d1_cot_split.json`（13:01） | train 20 questions / 367 steps；dev 5 q / 92 steps；`n_unmapped=0` |
| `logs/tmp/_mc4/v3_d1_cot_raw_train/raw.jsonl` | 367 行（本轮计数） |
| `logs/tmp/_mc4/v3_d1_cot_raw_dev/raw.jsonl` | 92 行（本轮计数） |
| `logs/tmp/_mc4/_v3_full_vs_step_check.json` | n=20；mean ΔNLL −0.03364；CI95 [−0.03937, −0.02808]；decision `PROXY_OK_NECESSARY_NOT_SUFFICIENT` |
| `logs/tmp/_mc4/_v3_schema_dev_eval_base.json` | n=66；tokens=20133；mean_nll=1.264432 |
| `logs/tmp/_mc4/_v3_schema_dev_eval_pilot.json` | n=66；tokens=20133；mean_nll=0.747767（adapter `_adapter_v3_schema_rawv1_pilot`） |
| `logs/tmp/_mc4/_train_v3_cot_pilot.log`（13:37） | 367 rows / 45 opt steps；stepend 6 loss=1.3309；在途 |
| `logs/tmp/_mc4/_gpu_queue_state.json` | done 含 `v3_schema_*` 等；attempts 含 `v3_cot_pilot_train_rawv1=1`（进行中） |

## 5. 判决/台账/状态（候选判决层，不自动继承）
- `docs/mc4-conclusion-ledger-20261214.md`：C01–C28 主张、D1–D24 缺陷；其中多条只覆盖 31/40/123 等小样本，待复核。
- `docs/mc4-audit-20261214.md`：审计总体 4,373/30,997 卡；明确「大多数未审」；引用 `CLEL`。
- `docs/mc4-capability-matrix.md`：12 行；第 7 行 format 饱和 30/30、第 8 行安全易碎、第 11 行抗遗忘、12 可复现部分上线；自述多数判据手工跑。
- `docs/mc4-distill-e2e-20261215.md`：至 2026-12-16 03:24 的执行日志；记录 v3 pilot/队列/dsz pilot 等；待核对。

## 6. 版本/重复关系（不删除，标关系）
- 框架：`mc4-distill-training-framework-20261215.md`（v1.0→v1.6 同一文件追加版本行）为主；`mc4-deepseek-cot-distill-v2-20261216.md` 是专项设计；`mc4-eval-preregistration-20261216.md` 是评测子规范；旧/新有重叠条款，需建唯一阈值表。
- 解剖台：11-26 36 格审计 → 11-30 70 格矩阵「覆盖清单，不替代 36 格判决」→ 12-11 判决 → 12-12 更正 → 12-12 R1–R4 剖析；**不是同一分母**（36 vs 70 vs 能力矩阵 12 行 vs 金融面）。
- 马拉松：10-28 方案 → 10-31 形式化 → 11-01 spec → 11-02 综合 → 11-03..05 多份；跨文件计数/分母不同（15/16/23 面），不能相加；10-31 明确「本文未重跑」多处。
- 新旧 schema：canonical `v2-13dim-1` 冻结保留；`audit_extension` 并行；双评分未回测（待查产物）。

## 7. 初步断链清单（只列，不判）
1. 框架文「当前 v2_d1_raw 70 样本=5 memo」vs 磁盘 `_v2_d1_manifest` 200 样本/15 records：需确认是否旧版本/另一目录，不能直接判谁错。
2. 框架 §2「注明前复权」vs 同节 raw close+as-of 因子 vs PIT 口径表：文本链未清。
3. 预注册/框架/CoT 设计之间的 κ、schema、missingness 阈值：未统一来源。
4. 解剖台 70 格/36 格计数、成绩读数大多来自 2026-11/12 月旧模型/旧语料；未连到当前 v3 语料/当前 checkpoint。
5. 马拉松多份文档里「6 直接/7 部分/3 无对应」「15 面/16 面/23 面」等计数与旧读数：分母/日期不同，未复核。
6. 能力矩阵「推理能力不管」vs 当前 CoT/审计过程蒸馏：术语可能不同层（通用数学推理 vs 审计流程推理），需定义澄清。
7. 格式饱和 30/30、死金标、V1 功效等旧读数：未确认是否适用于当前 PGRS/新题集。
