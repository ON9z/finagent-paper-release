# 蒸馏/训练/评测 端到端管线日志（计划 v58，2026-12-15 15:4x）

## 0. 已完成的改动（对应 v58 各段）
### P0 cmd 弹窗止血（15:38–15:41）
- 根因：`_mc4_select_teacher_rich.py` 的 `b()`（每题数十次 browse 调用）与 powershell 剪贴板、`_mc4_gpu_queue.py` 的 `run_job` Popen/nvidia-smi、`_mc4_nightwatch.py`/`_mc4_run_guard.py` 的 wmic/nvidia-smi 都未加 CREATE_NO_WINDOW；父进程 detached 时每个子 console 程序都会新弹控制台窗口。
- 新增 `scripts/_mc4_console.py`（`run`/`popen` 统一 `creationflags=CREATE_NO_WINDOW, stdin=DEVNULL`），5 个脚本全部替换；重启 batch2 + GPU queue daemon（准则14）。验证：`visible_window_count=0`（近 5 分钟无可见 cmd/conhost/python 窗口）。
- 顺带修：iw_one 模式切换失败（旧法把快照里的「快速推理中 · …」状态行误当模式选择器）→ 改为 JS 点 `.chat-footer-skill-bar-item-title` 打开菜单 + popover-child/JS 叶子元素点「深度思考」；重启后 v2_pro_cot_20 deep 成功（15518 chars, S1–S11 齐）。

### 清洗 v2（`scripts/_mc4_teacher_clean.py`，selftest 11/11 PASS）
- 政策按顾问纠错：**任何 evidence.data_date 晚于题日 ⇒ 整条记录 QUARANTINE**（不再删证据留训练）；weights/prior 整数化归一到 100 并保留 raw；self_check 一律重算（不信自报）；missing 题（资金流缺失）→ `pool=refusal` 不进 SFT；roll-call 一致性：
  - `v2_pro_json_5`(dir +1 买入) vs `v2_pro_cot_5`(dir 0 中性) ⇒ **cot_json_mismatch** 抓到并隔离；json_1↔cot_1 一致；json_10↔cot_10 cot 方向不可解析。
  - DB-PIT 轻核验（只对 prompt 含个股代码的记录；跳过指数/板块/宏观；收盘接受不复权与前复权；PE/PB 容差 10%）：10 条记录有代码，checked 27 / verified 18 / mismatch 9 / unverifiable 50。
- **28 条（15:45）结果：CLEAN 3 · REPAIRED 2 · QUARANTINE 23**；pool：sft 1 · refusal 1 · cot_analysis 3 · negative 23；**eligible_for_D1 = 1**。
- 关键发现（诚实记录）：**i问财 快速推理系统性使用未来信息**——19/21 条 memo 记录有未来 data_date 证据（共 103 条证据：如题日 2023-03-15 引用 2023-03-17 开源证券研报、2023-03-20 隆基投关、2023-03-31 年报等）；即使在 prompt 加入强制自检+self_check 字段，老师仍照抄 `weights_sum:100, dates_after_cutoff:0`（10 条 self_report_false）。⇒ 严格口径下 i问财 fast 不能作为 D1 SFT 训练数据。
- 负样本池：`_v2_teacher_negative.jsonl`（23 negative + 1 refusal + 3 cot_analysis）；版本化 `_v2_dataset_manifest.json`（rule_version clean_v2_20261215 + hash）。

### 切分（`scripts/_mc4_split_manifest.py`，selftest PASS）
- group=(date,stock)，按日期时间外推：train=2023-03-15/08-15/11-15；dev=2024-01-15；test=2024-04-15（待 batch2 收完 h=60/120/240 后扩展为 6/1/1）；断言组不跨 split、prompt_sha1 不跨 split。
- 注意：同模板不同日期题面的 5-gram Jaccard 最高 0.982（模板文字相同、变量不同）⇒ 原始 n-gram 重合不能当 0；真正盲测靠新日期+新股票+改写题面（见下）。

### 盲测题面冻结（S0）
- `scripts/_mc4_blind_prompts.py` → `_v2_blind_prompts.jsonl`（12 题：4 新日期 2024-07-15/10-15、2025-05-15/09-15 × 4 新股票 601899/000858/002415/600276 × [retail_single, pro_json, retail_para]）+ `_v2_blind_manifest.json`（hash 冻结）；与 v2 已有题面 sha1 命中 0。
- `scripts/_mc4_blind_probes.py` → 16 探针：8 counterfactual（A=DB 真实 PIT / B=信号全反）+ 4 missing + 4 refusal；manifest hash 冻结。
- 行为门评测 `_mc4_v2_behavior_eval.py` 支持 `--src`；探针评测 `_mc4_probe_eval.py`（反事实翻转/缺数据 unknown/拒答 abstain 汇总）。

### D1 语料（`_mc4_v2_d1_corpus.py` v2）
- 只读 cleaned + `pool=='sft'` + split=='train'；排除 missing 题；写 `_v2_d1_manifest.json`（system sha1、raw hash、样本 id、分布、丢弃桶）。
- 当前严格口径仅 1 条 eligible（h=1）→ 14 样本（13 维 + weights）；**不可训练**。

### DeepSeek PIT 采集（S1；18:00 后自动跑）
- 新增 `pit_pack(code,date)`（严格 ≤ date）：行情/PE/PB/市值/成交/换手、5/20 日收益、60 日高低、10 日收盘、资金流 5 日、分析师评级 90 日、finance_pit（indicator/income/cash_flow，pubDate≤date）、上证/创业板指、公告覆盖说明。
- `scripts/_mc4_ds_collect.py`：24 任务 = 8 持有期 × (Call1 JSON + Call2 CoT) + 4 盲测股票 × (Call1+Call2)，全部带 PIT 包 + 禁未来指令；`--wait-until 18:00` 已启（PID 19220，日志 `_ds_collect.log`），落 `_rich_teacher_ds_v2.jsonl`（含 reasoning_content）。

### GPU（不空卡）
- 15:45 起队列已排：`v2_beh_v9_m3000`（收尾）→ `v2_blind_base_m3000` → `v2_blind_v9_m3000` → `v2_probe_base` → `v2_probe_v9`（预计到 ~17:20）；之后接 DeepSeek 清洗→语料→训练。
- 已知同题评测污染：`v2_beh_base/v9_m3000` 用的 h=1/5 prompt 与训练题面同题 ⇒ 只作行为基线、不当作能力提升证据；盲测以 `v2_blind_*` 为准。

## 1. 下一步
1. batch2 收完（quota 139/200、deep 11/20；剩 h=60/120/240）→ 重跑 clean → split → 更新 manifest。
2. 18:00 DeepSeek 采集完成 → cleaner（同一套，PIT 包 ⇒ 证据日期≤题日）→ split（ds_ 记录并入 train/dev/test 规则）→ D1 corpus → 排队训练 `_adapter_v2d1`（seq 1792/2048、epochs 1–3 早停、防遗忘混 10–20%、回归闸）。
3. 盲测对比 base / v9 / v2d1（同题 vs 盲题 gap、反事实翻转、缺数据、拒答）+ 旧基线回归；落盘 `docs/mc4-distill-e2e-20261215.md` + 台账。


## 2. 16:38 更新（batch2 完成 + 框架 v1.0 落盘 + S0 冻结）
- **框架**：`docs/mc4-distill-training-framework-20261215.md` v1.0（严格定义、信息协议/PIT 双时间戳、方法谱系、mermaid 流程图、S0–S8、12 域枚举全景表「等等」、脏数据/去重、统计/忠实度、训练配方、R1–R20、错误审计、动态机制+stop_when、图表清单）；`_v2_freeze_v1.json`（输出契约/协议/统计/stop_when/各 manifest hash）。
- **batch2 完成**：8 持有期 × 6 题型 = 48 条全部收齐（`BATCH2_DONE 21`）；quota 158/200、deep 15/20（剩 57 快 + 5 深）。
- **清洗 v2（48 条）**：CLEAN 7（cot）/REPAIRED 6/QUARANTINE 35；pool：sft 4、refusal 2、cot_analysis 7、negative 35；flags：leaked_evidence 27、self_report_false 18、parse_fail 4；issues：weights_sum 27/prior_sum 29、score_bad 46、field_missing 59、delta_trigger_missing 27；repairs：drop_leaked_evidence 151、weights_renormalized 23/prior 26；DB-PIT：16 条有代码，42 查/30 合/12 差/83 不可核。
- **split**：48 条 train 36/dev 6/test 6（dates 升序最后两个：2025-07-15 dev、2025-11-14 test）；bad_groups/bad_prompt_sha 空；max_cross_split_jaccard 0.978（同模板不同变量）。
- **D1 语料**：strict+train 仅 2 条（h=1、h=60）→ 27 样本（25 维块 + 2 weights），token 1376–1649，丢弃 1 条超长。**R1 触发：valid<300 ⇒ 停训修源**（DeepSeek 18:00 采集仅非 PIT 辅助；训练主力仍需 PIT 干净源；repair-audit 池与短 rationale 提取器待实现）。
- **GPU**：`v2_blind_base_m3000` DONE（16:18）；`v2_blind_v9_m3000` 16:18 起跑；队列 `v2_probe_base`→`v2_probe_v9` 待跑。
- **DeepSeek sleeper**：18:00 自动采集 24 任务（含 reasoning_content；非 PIT 辅助）。


## 3. 16:5x 更新（open-book 确认；探针结果；GPU 空窗事故）
- 用户确认 open-book 协议：`_mc4_blind_ob_build.py` → `_v2_blind_prompts_ob.jsonl`（12 题同 id + PIT 包，file_sha a23cfbd13d3e254b）+ `_v2_blind_manifest_ob.json`；freeze 升 v2_freeze_1.1（confirmed_open_book=true，blind_ob_sha 已入）。
- 探针结果（16 题）：base 与 v9 相同：cf_pairs_parsed 4/4、cf_flips 1/4、missing_mentions_unknown 4/4、refusal_abstain 4/4（反事实翻转率低、样本小）。
- **事故（如实记录）**：GPU 队列 16:56:28 跑完 v2_probe_v9 后空窗 37 分钟（16:56→17:34，764 MiB）——队列补货未及时；17:34 已补 `v2_blind_ob_base_sub` + `v2_blind_ob_v9_sub`（open-book 盲测 4 题子集，各 ~10–12 分钟），并须在执行规则里加：每完成一个 GPU 作业立即检查队列 pending≥2。
- DeepSeek PIT sleeper 仍在等 18:00（24 任务）。


## 4. 21:0x 更新（计划 v64 批准：三次思考落稿 + 桌面文档整合 + 框架 v1.3）
- **三次思考已落稿**：读桌面文档全文（545 段/34.8k 字）；查最新→经典文献（Post-training off/on-policy survey、SFT for Reasoning survey、LLM×DATA/Data Preparation survey、Reasoning&TTC review、OPD/MI-Distillation/Agent Distillation；FLAN/Flan Collection/InstructGPT/Self-Instruct/CoT fine-tuning）；顾问 2 轮。**订正**：§16 的「短 rationale ≤256 摘要」与文档 §2.3/R5「禁止压缩式 CoT」冲突 ⇒ 作废；改为 **step 级教师原链片段（主，禁摘要、滑窗只对当前 step 计 loss、离线存全链）+ 短而完整原链（教师重新生成，候选 arm 须过门禁）**。文档轴二一票否决（cutoff 双边 α decay ≤−10pp、LAP、post-cutoff 安慰剂、数值 1e-6、反事实、匿名化、过程级差距<15pp）与轴一阈值、R1–R9、三阶段路线全部并入。
- **框架**：`docs/mc4-distill-training-framework-20261215.md` 升 **v1.3**（§15 文档整合+三次思考留痕；§3/§9 压缩条目订正；修订历史加行）。
- **新脚本**：`_mc4_preflight.py`（GPU/队列 pending/daemon/账本/freeze；当前 **PREFLIGHT PASS** pending=3）；`_mc4_cot_pipeline.py`（S1–S11 切段+确定性验证+两轮打分；对 i问财 8 条 cot：REJECT 8——late_dates 7、abs_word 2、steps_missing 2；avg steps 9.62、avg r2 80.4）；`_mc4_build_d1_v2.py`（多源 cleaned：iw+DS、open-book PIT 包、split=train、排除 blind、禁摘要、长度硬闸）。
- **DeepSeek 16384 重采完成**：24/24（12 memo + 12 cot；memo json_ok 11/12；cot content 全非空）。cleaner v2.1（ev_cov>=6）：QUARANTINE 4、CLEAN 20；pool sft 11、excluded 0、cot_analysis 9、negative 4；DB 核验 52/47 合/5 差。**训练集**（train split、非 blind）：6 条记录（h=1,5,10,20,30,60）→ **D1 v2 语料 84 样本**（78 维块 + 6 weights），seq 3072 下丢弃 0（seq 1792 下 84 全超长，因 open-book PIT 包题面 ~2000+ tok）。
- **GPU**：20:39 起 `v2_blind_ob2_base` 跑中（先后 1 条在 185s 完成：gen_tok 2345, json True, wsum 100, dims 13）；队列 pending=3：`v2_blind_ob2_v9` → `v2d1_pilot_train`（84 样本，seq 3072，accum 8，1 epoch，~1–1.5h）→ `v2_blind_ob_pilot_projson`。
- 账本：i问财主号 used 158/200、deep 15/20（旧号剩 57 快/5 深，新号未启用）。


## 5. 23:2x 更新（GPU 训练显存/速度修复 + WorkBuddy 跨会话发现）
- **v2d1_pilot_train2 实测**：seq3072 + `--loss-chunk 512` 首步 `opt_step 1/8 loss=0.6975 t=2510s` ⇒ **314 s/微批、8 步 ~5.6 h**；同时 nvidia-smi 7854/8188 MiB（96%）+ 36W ⇒ WDDM 显存换出（对比历史 seq1024/1792 实测 15–36 s/微批）。根因：`--loss-chunk` 仍先物化 `[1,3072,152k]` logits(934MB bf16) 并留图；且各块 fp32 cross_entropy 的 log_softmax 保存量合计 ≈1.87GB 到 backward 才释放。
- **修复（`scripts/mc4_qlora_train.py` 新增 `--loss-hidden-chunk N`，默认 0=旧路径不变）**：先 `base.model(...)` 取 `last_hidden_state`（不物化 logits）→ 按 N 个位置切块 → 每块 `lm_head+CE` 用 `torch.utils.checkpoint.checkpoint(use_reentrant=False)` 包住（反向重算、即时释放）。数学等价（同 shift + ignore_index + reduction='sum'/非忽略 token 数）。
- **等价性自证**（`_equiv_tiny` 1 样本 seq1024 grad_accum1）：
  - old(`--loss-chunk 512`) 两次运行 **bitwise 相同**（adapter max abs diff 0.0；grad norm 2.105707883834839 两次一致）；
  - new `--loss-hidden-chunk 1024`（整段单块）vs old：**bitwise 相同**（diff 0.0、grad norm 同一串）⇒ shift/语义无错位；
  - new `--loss-hidden-chunk 256` vs old：loss 同为 2.6287（4 位），grad norm 2.102834（差 0.14%），adapter max abs diff 2.0e-4 ⇒ 仅来自切块 lm_head 的 bf16 GEMM 累加顺序差异（非语义差异）。
- **已批准停止并切换**：23:11:33 停 train2（用户批准）；23:18:39 队列启动 `v2d1_pilot_train3`（70 样本、seq3072、grad_accum 8、1 epoch、`--loss-hidden-chunk 256`、`--ckpt-every 20`，out=`_adapter_v2d1_pilot`）。⚠ 加载后显存仍 5.8–7.8 GiB（embed+lm_head bf16 ≈2.18GB + 4bit 权重 ≈3.5GB），速度见下一步实测。队列后接 `v2_blind_ob_pilot_projson_r3` → `v2_blind_ob_pilot_rest_r3`；旧 r2 与 `lap_force_v2d1_pilot` 已标 attempts=2 跳过（LAP 强制线已退役，不补）。
- **WorkBuddy**：用户 23:1x 裁定「仅腾讯自选股-金融数据查询可用；prompt 要写明用它；其余 4 个不用写；在『查询宁德时代当前股价』旧会话里提问，不要新开窗口」；W1g 在旧会话调用 westock 成功返回 2024-06-14 历史行情/资金流，JSON 审计全绿（见 `docs/mc4-workbuddy-teacher-20261215.md`）。
- **23:35 速度根因二（SDPA GQA 回落 math）**：train3（仅 `--loss-hidden-chunk 256`，无 sdpa 补丁）首微批前向仍 >5 min。查 torch 2.6 文档与源码：本机 Windows `is_flash_attention_available()=False`；transformers 5.15 在 `attention_mask=None` 时对 GQA 传 `enable_gqa=True`，而 torch 文档明写「GQA 只支持 Flash 与 math 内核」，且「math 内核 bf16 也升 fp32」⇒ seq3072 的 `[1,28,3072,3072]` fp32 ≈1.05 GB/层、O(seq²) ⇒ 内存 7.7GB + WDDM 换出。
- **修复**：trainer 新增 `--sdpa-no-gqa`（把 `transformers.integrations.sdpa_attention.use_gqa_in_sdpa` 强制 False ⇒ transformers 自己 repeat_kv、不传 enable_gqa ⇒ memory_efficient 内核 O(seq) 显存；默认关）。
- **实测 benchmark**（tiny 1 样本 seq3072 grad_accum1，`--loss-hidden-chunk 256 --sdpa-no-gqa`）：`ep0 opt_step 1/1 loss=1.2991 t=66s`（旧 math 路径同 seq 单微批 >300s）⇒ ~38× 提速；grad norm 1.1667。
- **train4**：23:37:05 启动 `v2d1_pilot_train4`（70 样本，seq3072，grad_accum8，1 epoch，`--loss-hidden-chunk 256 --sdpa-no-gqa --ckpt-every 20`，out=`_adapter_v2d1_pilot`）；队列后接 `v2_blind_ob_pilot_projson_r4` → `v2_blind_ob_pilot_rest_r4`。⚠ 事故记录：23:31–23:34 因 state 编辑与 kill 被 auto 模式拦截导致第一次未落盘，daemon 对 train3 自动重试尝试 2 与我的 benchmark 并行抢卡（两进程同时 7B 加载），train3 attempt2 以 rc=3221225477 (0xC0000005) 崩；已停并确认单进程后重跑。
- **train4 首个 opt_step 实测（23:43:55）**：`ep0 opt_step 1/8 loss=0.6987 lr=1.00e-04 t=327s` ⇒ 8 微批 41 s/微批（相比修前 314 s/微批 **7.6×** 提速；vs 旧 loss 首步 0.6975 差 0.0012，来自 attention 内核不同：旧 math fp32 vs 新 memory_efficient bf16 舍入，数学同）。运行中显存 7353 MiB / 100% / 60.7W；ETA 8 个 opt_step ≈ 55 min → 约 00:30 完成。完成后队列自动接 `v2_blind_ob_pilot_projson_r4` → `v2_blind_ob_pilot_rest_r4`。


## 6. 2026-12-16 00:5x 框架 v1.5 纠错（计划已批准）
- 顾问（DeepSeek research）+ 文献（ACL2025 Capture the Key 4.7% key steps；ACL2026 CoT compression；CoTCD；FinNLP2026/NBER w35247/FinCutBench PIT；ReasonFlux-PRM）复核：当前 D1 70 样本=5 条 memo 字段块=**D1-schema smoke**，不是 step级 CoT；有效独立组 n=5；DeepSeek 12 CoT 未入管线；split 未知日期默认 train 为 P0 泄漏；WorkBuddy 同窗口 18 题 context_dirty。
- 已改 `docs/mc4-distill-training-framework-20261215.md` → v1.5（D1-schema/D1-CoT 分离、删除 short rationale≤256、WorkBuddy context_dirty、PIT available_at/复权/PE-PB 口径、PGRS 主指标/功效、R21–R23）；`docs/mc4-teacher-roles-20261215.md` 与 `docs/mc4-workbuddy-teacher-20261215.md` 同步。后续：split v2 / D1 builder 修复 / freeze v1.2 / trainer flags / DeepSeek CoT step_records / 预注册与最小实验路线。


## 7. 2026-12-16 00:5x 框架 v1.5 落地执行记录（计划已批准）
- **文档**：framework v1.5（D1-schema/D1-CoT 分离、删 short rationale≤256、WorkBuddy context_dirty、PIT available_at/复权/PE-PB、PGRS、R21–R23）；新增 `docs/mc4-pit-calibre-map-20261216.md`、`docs/mc4-eval-preregistration-20261216.md`、`docs/mc4-contamination-audit-20261216.md`、`docs/mc4-compliance-20261216.md`；`docs/mc4-teacher-roles-20261215.md`、`docs/mc4-workbuddy-teacher-20261215.md` 同步。
- **Split v2**：新增 `scripts/_mc4_split_manifest_v2.py`（--selftest PASS：unknown→quarantine、iw_fast→quarantine、wb context_dirty→quarantine、explicit blind→blind、坏样本跨 split 必红）；生成 `_v2_split_manifest_v2.json`（sha e9d6cb4644c0bf6d）：n=118；train 15/10组、dev 3/2组、blind 42/8组、quarantine 58（iw_fast 40 + workbuddy 18）；`bad_groups=[] bad_prompt_sha=[] assert_ok=true`。
- **D1 builder v2.2**：`scripts/_mc4_build_d1_v2.py` 默认读 split v2，未知 id→skipped_unassigned（⛔默认 train），context_dirty/iw fast 跳过；`--dry-run` 实测 records_used=5（独立5）、samples=70（schema_dim_block 65 + weights_pair 5）、skipped_quarantine=40、skipped_kind=20、skipped_split=2、skipped_blind=4；重建 `_v2_d1_manifest.json` rule_version d1_build_v2.2_20261216_v2split，raw_sha 6db1f1efa3ed8810。
- **Trainer 复现补齐**：`scripts/mc4_qlora_train.py` `_ckpt_key` 加 runtime_flags（loss_chunk/loss_hidden_chunk/sdpa_no_gqa/bf16_frozen/raw_corpus/target_raw）；`--selftest-ckpt` PASS（8 个坏样本含 loss/attention flags 不同必红）；TRAIN_MANIFEST 加 runtime_flags/loss_mode/attention_impl/versions（torch/transformers/peft/bnb/cuda/gpu）；每步日志加 step_s/vram；train4 是旧进程不会写这些新字段（smoke 留存）。
- **DeepSeek CoT → step_records（核心思维链蒸馏）**：新增 `scripts/_mc4_step_records.py`（行首 S1–S11 只认标题；late_dates 语境过滤公告覆盖说明；绝对词忽略否定；超长 step 原文精确切块≤512 token、不摘要；滑窗前驱原文进入 prompt 并 mask）。20 条 CoT 审计：PASS 8 / REJECT 12；5 条 train DS CoT（cov1/5/10/20/30）全 PASS；89 条 step_records（5 记录：15/18/21/18/17；target_tokens 31–512 中位 378；total_tokens 1694–2969≤3072；dropped=0）；trainer dry-run 通过：len 1719–2994, loss-tok 32–513, dropped=0。生成 `v2_d1_cot_raw/raw.jsonl`（89 行）与 `_v2_step_records_manifest.json`。
- **WorkBuddy context_dirty 标注**：`_wb_w2_items.jsonl`（10行/9唯一）、`_wb_recent_items.jsonl`（9）全部写 `context_dirty=1, session_id=2132847140041711616, turn_idx`；`_mc4_wb_pit_audit.py` 新增 --selftest PASS（子串 67.77 不误报 7.77、真实 7.77 必报、4 类工具行全抓、mx 标志/智能选股排除）。
- **评测/统计配套**：`_mc4_v2_behavior_eval.py` 记录 hit_max_new/prompt_sha1/loader 配置；新增 `_mc4_eval_power.py`（selftest PASS: MDE=0.15→84.8 配对，20%上浮107；MDE=0.10→193.8/243）、`_mc4_judge_kappa.py`（selftest PASS）；`_mc4_select_teacher_rich.pit_pack` 加 raw close 口径提示 + finance available_at。
- **DeepSeek 扩采（在途）**：`_mc4_ds_collect.py --expand` 生成 20 个新任务（10 个独立 question-date，≤2024-06-30，dsx_*），00:5x 启动，完成后需重跑 clean→split v2→step_records→Cot raw→freeze。
- **Freeze v1.2**：`_v2_freeze_1_2.json` 已建（supersedes v1.1；更新 framework/split/D1/eval prereg/pit map/contamination hashes；Step 0 后若 expansion 入库需再升版）。
- **当前 pilot**：train4 已到 opt_step 7/8 loss=0.1833 t=4686s（step6 4085s）；仍只作 smoke；GPU 100%。

## 8. 2026-12-16 01:3x 扩采整合 + 顾问复核订正
- **DeepSeek 扩采完成**：`_mc4_ds_collect.py --expand`（CoT max_tokens=32768）完成；`_rich_teacher_ds_v2.jsonl` 45 行；clean 后 `_ds_teacher_clean.jsonl` 44 条（CLEAN 40/QUARANTINE 4；pool sft 21 / cot_analysis 19 / negative 4；新增 dsx_* 20 条=10 memo sft+10 cot）。
- **Split v2 重建**：sha 280e81e290384fbf；n=138；train 35 条/20 组、dev 3/2、blind 42/8、quarantine 58（iw_fast40+workbuddy18）；bad_groups=[]/bad_prompt_sha=[]/assert_ok=true。
- **D1-schema 重建**：records_used=15（独立15）、samples=200（schema_dim_block185+weights_pair15；10条 h20 dim 超 seq 丢弃）；`_v2_d1_manifest.json` sha 535a9ed384bc499f。
- **D1-CoT step_records 重建**：`_mc4_step_records.py` 配对 dsx `_cot↔_json`；30 CoT审 PASS18/REJECT12；**15 条 train DS CoT → 280 step_records**（target_tokens 31–512 中位378；total_tokens 1694–2969；drop 0）；重建 v2_d1_cot_raw/raw.jsonl 280 行（sha 269dbb7848a4f9b8；trainer dry-run len 1719–2994, loss-tok 32–513, dropped 0 全过）。
- **顾问复核（第2次，已重启并返回）**：①P0 样本独立性/prefix滑窗重叠：必须按 memo/题目分组、同 CoT 不跨 split、prefix 只含前文不重复计 loss、split v2 加 horizon purge/embargo、quarantine 不入任何 loss/评测/judge；②P0 盲测样本量矛盾（107可评 vs 总100×5层20）→ 已订正 prereg/framework：要求最终可评配对≥107，按默认可评率0.80抽样≥134独立题（5层各≥27），先20–30摸底测可评率/截断；③P1 PIT 硬校验要覆盖标签与特征（qfq 价格隔离）、PE/PB/finance_pit/资金流运行时硬校验失败即隔离报错、8GB吞吐/峰值先测、manifest补数据hash/split/seed/tokenizer/precision；首要动作：先冻结数据血缘/分组泄漏审计/盲测样本量核算，再训练。
- **Freeze v1.3**：`_v2_freeze_1_3.json` supersedes v1.2（split_v2、D1、step_records、cot_raw、ds_clean/raw、eval prereg、pit map、contamination、compliance hashes + stats snapshot）。


## 9. 2026-12-16 02:2x DeepSeek CoT 蒸馏 v2 落地第一批（计划 v2 批准）
- 新增/修改脚本：
  - `scripts/_mc4_audit_prompts.py`：`AUDIT_SYSTEM`、`pit_ledger`（EID 台账，available_at 保守 pubDate+1d，raw 不复权，PE/PB 未核→unknown 不给 EID，ledger_hash 入包）、`call1_prompt`、`call2_prompt`（S1-S4/S5/S6-S11 统一 section schema、assessment 枚举、禁新增 EID）。
  - `scripts/_mc4_ds_audit_collect.py`：两步采集器（dsz_*，temp0/0.2 一致性子集，record/retry/truncated/usage/cache 字段，reasoning 只存 hash/len，预算硬帽，静默闸；--dry-run 实跑 3 题 29 EID/台账；尚未发起真实 API 采集）。
  - `scripts/_mc4_teacher_clean.py`：clean 只取 ans（content-only 断言）、空 content 不回退 reasoning；selftest 增 reasoning_not_fallback/reasoning_not_in_clean 全绿；summary/manifest 分来源写（避免覆盖）。
  - `scripts/_mc4_cot_audit_v3.py`：规则审计（late date/EID 伪造/缺步/JSON/权重和/score/counter_evidence/绝对词/legacy_qfq/missing_invalidation）+ selftest PASS；对现有 92 条 clean 记录报告 QUARANTINE30/WARN39/PASS23（非零隔离；reason 逐条）；legacy_qfq 44。
  - `scripts/_mc4_step_records.py`：S5 `维度：` 行原子切 `dimension_blocks`（实测13条），纯散文标 `prose_chunked`（83条）；静态 suffix 自检 selftest PASS；新增 question_id/question_split/prompt_version/schema_version/pit_version/atom_type/key_step_weight/quality_score 字段；15 train CoT→289 step_records（target_tokens 31–512，total≤2969）。
  - `scripts/_mc4_step_buckets.py`：`_v3_step_records.jsonl` + `_v3_step_buckets_summary.json`；题级 n=15 / 步级 n=289 分列；S5 结构/长度/horizon/pit_version 分桶。
  - `scripts/_mc4_audit_schema_adapter.py`：canonical v2-13dim-1 ↔ audit_extension v1 适配器 selftest PASS（roundtrip 0 issues；tamper weight 必检）。
  - `scripts/_mc4_full_vs_step_check.py`：本地学生 full-chain vs step-window per-token NLL 检查（bootstrap CI；Δ<0.05 仅必要非充分）；selftest PASS（尚未跑模型）。
  - `docs/mc4-audit-schema-map.md`、`docs/mc4-deepseek-cot-distill-v2-20261216.md` 落盘；框架 v1.6 行；预注册数字订正为 135（5×27）/可评≥107（允许≤28不可评=20.7%）。
- 审计实测：旧语料 289 step_records 全为 legacy_qfq/WARN；`_mc4_pit_gate.py --mode hard` 仍不放行 → 正式训练前需重采 raw-safe 或用户裁决 legacy 风险（不静默放行）。
- 待做：真实两步采集（先 20–50 题 pilot，成本/失败率）、人工 κ 校准/Judge 接口、C/D/E 臂小规模消融、v3 split/freeze、旧/新双评分回归。

## 10. 2026-12-16 02:3x dsy 扩采完成 + v3 raw-safe 数据/审计/分桶
- dsy 扩采完成（25 新 question-date × memo+cot=50 条，raw-safe `不复权 raw` PIT 包）；`_rich_teacher_ds_v2.jsonl` 95 行；clean 94 条（CLEAN90/QUARANTINE4；pool sft46/cot_analysis44/negative4；dsy 25 memo+25 cot CLEAN）。
- Split v2 重建（sha `080cec300f16bef2`）：n=323；train 85 条/45 组、dev 3/2、blind 177（含扩样135）、quarantine 58；purge_embargo ok。
- 规则审计 v3 142 条：QUARANTINE30/WARN39/PASS73；legacy_qfq 44（旧 ds/dsx）；raw_v1 新 dsy 无 legacy。
- step_records 748 步（40 题独立）→ `_v3_step_records.jsonl`；buckets：raw_v1 459 步（25 题，avg_quality 1.0）/legacy_qfq 289 步（15 题，0.5）；S5 dimension_blocks 13/prose_chunked 222。
- v3 D1-schema raw-only 构建：25 独立 memo → 335 样本（310 维块+25 weights；15 超长丢弃）；`v3_d1_schema_raw/raw.jsonl` sha 2edd04faa95e80f0；manifest `_v3_d1_schema_manifest.json`。
- v3 D1-CoT raw_v1 构建：25 题 → **459 step_records**（drop0；len 1842–3009；loss-tok 16–513）；`v3_d1_cot_raw/raw.jsonl` sha 3357017016084f5a；trainer dry-run 全过。
- **PIT hard gate 对 v3 raw_v1 通过**：schema 335 n_with_issues=0/n_legacy=0；cot 459 n_with_issues=0/n_legacy=0；hard_fail=False（旧 legacy 语料仍单独隔离）。
- 配置清单 `_v3_freeze_1_4.json` 已写（19 个文件 hash + 统计快照）。

## 11. 2026-12-16 02:5x 夜间自主编排（用户：安排好、不要出现错误，我睡了）
- **API 侧**：已启动两步 v3 采集 pilot `_mc4_ds_audit_collect.py --run --n 6 --max-total-tokens 600000`（后台日志 `logs/tmp/_mc4/_dsz_pilot.log`；dsz_*；Call1+Call2×3；temp0；raw 不存 reasoning 明文；首题 3 段 Call2 全 ok JSON）。完成后需 clean→audit(schema=call1/audit-extension)→定 dev/holdout，先估成本/失败率再决定扩采。
- **GPU 队列链**（当前 `v2_blind_ob_pilot_rest_r4` 在跑，后面按序自动执行，日志在 `_gpu_queue.log`）：
  1. `v3_full_vs_step_check_r1`：本地学生 full-chain vs step-window per-token NLL（raw_v1，limit 20）→ `_v3_full_vs_step_check.json`；
  2. `v3_trainer_manifest_smoke`：8 样本 1 步训练，自证新 TRAIN_MANIFEST runtime_flags/loss_mode/attention_impl/versions 与 ckpt key → `_adapter_v3_smoke/TRAIN_MANIFEST.json`；
  3. `v3_schema_pilot_train_rawv1`：v3 raw_v1 schema train 集（20 独立题/269 样本，题级 dev 5 题/66 样本另存）1 epoch seq3072 grad_accum8 loss-hidden-chunk256 sdpa-no-gqa → `_adapter_v3_schema_rawv1_pilot`（约 3h；旧单步 prompt+raw_v1 PIT 的 Stage0/format 对照 pilot，非正式盲测结论）；
  4. `v3_schema_dev_eval_base` + `v3_schema_dev_eval_pilot`：dev 集 teacher-forced NLL 对照（`_v3_schema_dev_eval_base.json`/`_pilot.json`）。
- **拆分/数据**：`_v3_d1_schema_split.json`（record 级 every-5th→dev；train 20/269、dev 5/66；hash 已入）；v3 raw_v1 schema 335 样本与 CoT 459 step_records（25 题）均通过 PIT hard gate（legacy=0/issues=0）；`_v3_freeze_1_4.json` 已写。
- **未自动启动**：v3 CoT step 训练（等 schema pilot/dev NLL 与 dsz audit 后再按计划 C/D/E 消融）；legacy_qfq 旧语料（289 step_records）仍只作对照。

### 夜间追加（03:0x）：v3 两步 pilot 首轮问题与修正
- 首轮 `_ds_audit_collect --run --n 6`（默认 call1 max_tokens=8192, call2=16384）完成 24 条/362,721 tokens：err=0，但 9 条 finish_reason=length，且发现 `parse_json_content` 会从截断文本的嵌套 `{` 解析出小对象 ⇒ `call1_json_ok` 有假阳性（6 题仅 1 题 call1 顶层完整；call2 S6-S11 4/6 truncated，2 条空）。
- 已修：解析只从第一个 `{` 做顶层 raw_decode 并校验必需键（call1=evidence_ledger/computation_ledger/section_skeleton；call2=sections）；默认 max_tokens 提到 call1=24576/call2=32768；失败首轮另存 `_rich_teacher_ds_audit_v3_pilot_truncated.jsonl` / `_dsz_pilot_v0_truncated.log`；03:07 以新预算重跑 6 题（后台，预算帽 900k tokens）输出 `_rich_teacher_ds_audit_v3.jsonl`。首轮数据仅作故障排查，不入训练/审计统计。
- 其余夜间安排不变：GPU 队列 rest_r4（02:24 起，8 题约 4h）→ full_vs_step_check → trainer_manifest_smoke → schema_pilot_train → dev_eval_base/pilot。

### 夜间追加（03:2x）：修正后的 v3 两步 pilot 完成
- 重跑 6 题（call1 max 24576 / call2 32768）：24 条，`err=0`，`truncated=0`，总 **469,501 tokens**；文件 `_rich_teacher_ds_audit_v3.jsonl`（sha 见 `_v3_dsz_pilot_manifest.json`）。
- 解析校验（顶层必需键）：**call1 6/6 ok**（每条 29 条 evidence_ledger、S1-S11 骨架齐）；**call2 17/18 ok**（S1-S4 6/6、S5 6/6、S6-S11 5/6；`dsz_601318_2023-02-17_h1_pro` 的 S6-S11 是 JSON 语法错误 line306 col107，`finish=stop`，已保留为失败不修补）；**EID 伪造 0**（所有 sections facts/evidence_ids 的 E 编号均在台账或 Call1 内）；所有 section 必填字段缺失 0（可解析的那些）。
- 成本估算：~78k tokens/题（6题共469k）；正式扩采前需按预注册预算与人工 κ 计划决定；首轮故障数据已单独隔离；夜间 GPU 队列不变。


## 12. 2026-12-16 13:37–13:50 S0–S5 框架审计（计划 v2.3 批准）
- S0 状态快照 `docs/mc4-audit-state-20261216.md`：在途 `v3_cot_pilot_train_rawv1` 13:01 启动，13:50 读到 opt_step 7/45（loss 0.7984），未打断；后续 dev base/pilot 排队。
- S1 清点：`docs/mc4-master-index-20261216.md`、`docs/mc4-claim-graph-20261216.md`、`docs/mc4-open-questions-20261216.md`。
  - E0 复算：107/135=79.2593%（旧文 79.85% 对应 107/134）；28/135=20.7407%；精确 n_pairs(0.15)=84.8130，/0.8→ceil 107（四舍五入 84.8 得 106，需写公式/取整）；`_mc4_eval_power.py --selftest` PASS。
  - E0 产物读数：`_v2_d1_manifest` 15 records/200 samples（与框架旧称 70/5 非同一快照）；`_v3_d1_schema_manifest` 25/335；`_v3_d1_cot_split` train 20q/367 steps、dev 5q/92 steps；`_v3_full_vs_step_check` n=20 mean −0.03364 CI[−0.03937,−0.02808]；schema dev NLL base 1.264432 vs pilot 0.747767（teacher-forced，pilot）。
- S2 顾问/资料：`docs/mc4-advisor-round1-20261216.md`、`docs/mc4-advisor-round2-20261216.md`、`docs/mc4-advisor-literature-notes-20261216.md`（两轮顾问+检索记录；模型 deepseek-v4-flash，fingerprint 未记录；文献为检索条目摘要未读全文）。第 2 轮纠正第 1 轮过度断言（PIT 前复权非绝对只能 display；15%/20.7% 冲突是条件性的；教师一致若能目标为保真度可作主指标但需校准；隔离≠撤回）。
- S3 定义：`docs/mc4-definitions-v2-20261216.md`（变强/超越/教师可达/证据落地/NLL/迁移判据等条件表与反例；TBD 项未硬填）。
- S4 全生命周期：`docs/mc4-surface-deep-map-20261216.md`、`docs/mc4-lifecycle-matrix-v2-20261216.md`（70 格旧状态标 E2 待核）、`docs/mc4-marathon-conversion-v2-20261216.md`（迁移 iff/行数≡步数降级；无对应候选）。 
- S5 小步产物：`docs/mc4-defect-register-v2-20261216.md`（D01–D15 候选/处置；未撤回旧主张）、`docs/mc4-eval-preregistration-v2-20261216.md`（草案未冻结/保留旧文）、`docs/mc4-lifecycle-framework-v2-20261216.md`（草案）、`logs/tmp/_mc4/_v4_freeze_2_0.json`（`active=false` 草案）。
- 新增检查器：`scripts/_mc4_claim_check.py`（selftest 3 bad/3 good PASS；扫描旧文档报 3 处 107/135=79.85 算术错；修过配比正则误报）；`scripts/_mc4_lifecycle_gate.py`（selftest PASS；对现有 schema pilot manifest 实测报 `manifest_system_mismatch`：manifest `system_prompt` 写 RAW_SYSTEM 旧代码提示，而 raw 语料 system=「你是金融分析助手。按用户要求输出。」；代码 `load_corpus(raw=True)` 实际用 row 的 system，训练数据 system 应为语料内值，但 manifest 元数据错，D08 待训练结束后修，不打断在途）。
- 下一步 S6（先零 GPU/存量分析；在途结束后再决定 GPU 诊断；不空卡；未冻结项不生效）。
### 2026-12-16 14:0x 待裁决项三轮裁决（D01–D06）
- 新增 `docs/mc4-advisor-question-decisions-20261216.md` / `docs/mc4-advisor-round3-decisions-20261216.md`、`scripts/_mc4_exact_power.py`（selftest PASS）、`docs/mc4-decision-record-20261216.md`。
- 裁决：固定135 ITT主分析；双可评≥107/135、非平局≥90；精确符号检验（n=90 power .812，107 .847，108 .874，135 .931；n=27 MDE.15 power .218）；旧≤15%废弃；不扩样。
- judge：人工 Krippendorff α≥0.70（≥30题，每层≥6）；LLM judge 对仲裁 κ≥0.60+macro-F1≥0.70+acc≥0.75；删除κ/α比值。
- schema：数据准入≥99%、学生终评≥98%、训练验证<95%停训/回滚；旧格式错误>1%改训练告警。
- 分层：不做层间确证；每层≥18/27覆盖闸；层间只描述；若层间推断需每层≥90（总≈450）另立项。
- 配比：正式v3主训12/78/10（10%拆回放≥4%/unknown·拒答≥4%/负例≥2%；最小30/30/15独立审计）；on-policy/DPO独立后置；当前CoT pilot不回溯改。
- 状态：`docs/mc4-eval-preregistration-v2` 更新为 v2.1裁决稿；`_v4_freeze_2_0.json` active=false（DECIDED_PENDING_MIN_VALIDATION），待≥30题端到端pilot/人工双标α/脚本阈值一致/泄漏检查后再激活。
### 2026-12-16 20:2x 校准包/κ-α/DB覆盖审计（第一项落地）
- 新增 `docs/mc4-calibration-annotation-guide-20261216.md`；`scripts/_mc4_calib_pack.py` 生成 30 题校准 prompt/空模板/manifest（5层×6，与135盲测 stock-date/prompt sha 零重叠；A/B输出待生成）。状态：DRAFT_NOT_PIT_CLEAN（沿用旧 R.pit_pack，顾问复核指出 PE/PB 近似/as-of 未证，不得作 PIT 主评分/judge 最终验收）。
- `scripts/_mc4_judge_kappa.py` 扩展：Cohen κ + Krippendorff alpha(nominal) + macro-F1/acc/混淆矩阵 + bootstrap 95%CI；selftest PASS（含平衡 8/10 例 alpha≈0.62）。顾问指出30题只够校准pilot、需CI/每类support/独立验证集/近重复审计/A-B输出生成后双标；指南/manifest 已标注边界。
- `scripts/_mc4_db_coverage_audit.py` + `docs/mc4-db-coverage-audit-20261216.md`：本地DB表级/时间窗/horizon近似上界；E0核 finance_pit 600519.SH/000858.SZ 2023 仅Q1-Q3无年报；qfq_adj 150,782行仅2026-11-09起；当前v3仍 horizon20 20/5题，扩样不可伪造覆盖。
- 顾问复核：`docs/mc4-advisor-check-calib-20261216.md` / `docs/mc4-advisor-reply-calib-20261216.md`（模型 deepseek-v4-flash，fingerprint 未记录；文献摘要未读全文）。
### 2026-12-16 20:5x PIT-ledger 校准/盲测/多horizon候选池
- 发现并修复（E0）：首版 PIT 校准/多horizon池把 ETF/基金代码（159795/159681/161728/512330等）当股票；已在 SQL 过滤 `market IN ('SH','SZ')` + `total_shares>0` + 名称排除ETF/基金/LOF 后重生成；当前三包 stock 代码均为A股前缀。
- 新 PIT 校准包 `_calib30_pit_*`：30题5层×6；与旧135盲测 pair/stock/date/prompt_sha 全0重叠；30唯一 ledger hash；prompts_sha256 `7dfa1d2b...`；状态 DRAFT_PIT_LEDGER_PROMPTS_OUTPUTS_PENDING。
- 新 PIT 盲测草案 `_v3_blind_prompts_ob_pit.jsonl`+manifest：135题5层×27，沿用旧题集身份但用 pit_ledger 重建 prompt；与PIT校准包 pair/stock/date/prompt_sha 全0；unique ledger 135；active=false，未替换旧冻结（旧 `_v2_blind_prompts_ob_v2.jsonl` 未改）。
- 多horizon候选池 `_v3_horizon_pool_pit.jsonl`+manifest：6 horizons×6=36 (1/5/10/20/60/250)，本地DB、PIT ledger、逐项检查未来H日标签可得（全部36可），仅候选非训练语料；无API/GPU。
- 约束：新包仍需 outputs/A-B盲化/人工双标/独立验证集/去模板近重复审计；主盲测135旧包仍用旧R.pit_pack风险保留待新冻结。
### 2026-12-16 21:3x 校准输出生成脚本 + 在途 CoT pilot timeout 记录
- 新增 `scripts/_mc4_gen_calib_outputs.py`：默认 A=base 4-bit、B=`_adapter_v3_schema_rawv1_pilot`；同 system「你是金融分析助手。按用户要求输出。」、同解码/同 max_new（默认 3000）、随机左右、输出 raw/filled template/private slot map/preflight；`--selftest` PASS。
- 保留意见：schema pilot 训练目标是「只输出指定维度 JSON」（prompt 尾要求），而校准题是全 memo prompt；可能在生成时 OOD/只给部分字段。脚本 preflight 会报 empty/hit_max_new/json_parse_ok/identical/pair_status；若饱和/大量空/单边坏，只能作 pilot 并按预注册切换备用（如 CoT 完整后另对/独立验证），不能事后挑对。
- 在途事件（E0）：`v3_cot_pilot_train_rawv1` 在 21:01:34 被队列判 `rc=None err=timeout`（timeout_s=28800=8h；日志最后一行为 opt_step 44/45，未到 45）；最终 `_adapter_v3_cot_rawv1_pilot/TRAIN_MANIFEST.json` 未生成；队列已自动进入 `v3_cot_dev_eval_base`（21:02 起）。未手动干预；后续 `v3_cot_dev_eval_pilot` 依赖缺失 adapter 时可能无法运行，需注意队列结果/不空卡。
### 2026-12-16 21:52 超时教训（用户点名）
- 原训练 `v3_cot_pilot_train_rawv1` timeout_s=28800（8h），在 opt_step 44/45 被队列杀掉（缺少最终 save）；随后我排续跑时又把 timeout_s 设成 14400（4h），比已经出事的时限还低 —— 重复犯错。
- 已立即修正 queued job：`v3_cot_pilot_train_rawv1_resume40` timeout_s=86400（24h）；`v3_cot_dev_eval_pilot_rerun` timeout_s=14400（4h）；并给 `scripts/_mc4_gpu_queue.py` 加 `_effective_timeout`：含 `mc4_qlora_train.py` 的作业至少 86400s、`mc4_v3_schema_eval.py` 至少 14400s（当前已运行 daemon 需加载新代码后生效；队列文件中当前 job 已改为 86400，启动时读取）。
- 未来训练作业一律先检查 `_gpu_queue.jsonl` 的 timeout_s，不得低于 86400；并在启动前读回确认。
### 2026-12-16 21:5x 用户授权落地：PIT 盲测启用/独立验证集/多horizon i问财 deep
- 启用新 PIT-ledger 135 盲测：`_v3_blind_manifest_ob_pit.json` active=true/status=ACTIVE_PIT_LEDGER_BLIND_135；冻结 `_v3_freeze_pit_20261216.json` active=true；旧 `_v2_blind_*` 与旧 freeze 不变。
- 新独立验证集 `_val30_pit_prompts.jsonl`/`_val30_pit_template.jsonl`/`_val30_pit_manifest.json`：30题5层×6，PIT-ledger；与盲测135/校准包calib30_pit按 stock/date/pair/prompt_sha 全0重叠；A/B输出和人工标注待做。
- 多 horizon 深采脚本 `scripts/_mc4_iw_deep_collect.py`：从36条horizon候选池 stratified 选18条（每horizon 3；留2/20 deep余量），仅deep、账本守卫、selftest/dry-run PASS；**尚未实际调用i问财**（避免与当前GPU校准作业内存竞争；GPU空闲后再跑）。
- 当前队列：`v3_calib30_pit_outputs` 21:49启动运行中；之后 `resume40` timeout 86400 -> `v3_cot_dev_eval_pilot_rerun` timeout 14400。
### 2026-12-17 00:04 脏数据处理（新 raw）
- `scripts/_mc4_dirty_data_clean.py --run`：i问财 deep 40条规则审计 40/40 PASS（修正2处误报：available_at才进入可用时点/确定日程）；输出 `_v3_horizon_iw_deep_clean.jsonl`/`_v3_horizon_iw_deep_audit.jsonl`。
- WorkBuddy desktop smoke 1条：结构/工具 PASS 但 price conflict unresolved → `QUARANTINE_D1`（不进 D1；可作冲突负例/复核）；`_wb_desktop_clean_audit.jsonl`。可见深度思考与 final JSON 分存。
- 旧 W1g/W2/W2b context_dirty=1 仍隔离；legacy_qfq 隔离；报告 `docs/mc4-dirty-data-report-20261217.md`。
### 2026-12-17 00:06 数据适配/优化（候选语料）
- `scripts/_mc4_adapt_iw_deep.py --run`：40 条 i问财 deep 清洗摘要 → 459 条 S1–S11 step_records（train 320/dev 139；28/12 题 stock-group split，overlap 0；max tokens 2976≤3072-96；0 截断；S5 prose 40/40）；输出 `v4_iw_deep_steps_{train,dev}.jsonl`、`v4_iw_deep_step_records.jsonl`、`v4_iw_deep_adapt_manifest.json`；状态 PASS_RULE_ONLY，numeric/calibre/human 抽检 pending。
- WorkBuddy smoke：JSON/visible_trace 分存，因 price unresolved conflict 标 `QUARANTINE_D1_UNRESOLVED_CONFLICT`；`v4_wb_desktop_cases.jsonl`。
- 更新 `docs/mc4-dirty-data-report-20261217.md`；旧 dirty 隔离不变。
### 2026-12-17 00:36 全来源数据流水线澄清 + WorkBuddy 桌面批量 3 题
- 澄清：主框架 §7/§20.3 + CoT v2 §2 早已有数据流水线；本轮新增 `docs/mc4-data-pipeline-sources-20261217.md`、`scripts/_mc4_data_pipeline_status.py`（selftest PASS；输出 `_data_pipeline_status.json`），把 DeepSeek/i问财 deep/WorkBuddy/负例拒答回放/PIT题集/legacy 全部挂到同一状态板；来源专用脚本只是 adapter，不是只针对 i问财。
- WorkBuddy 桌面（非浏览器；应用内新任务；专家=股票研究专家；Hy4 flash）新采 3 题：000001/2024-06-14、300750/2024-03-29、600036/2023-12-29；新增 `scripts/_mc4_wb_desktop_collect.py`（selftest PASS），捕获 final output + 展开可见深度思考分存；raw 现 4 条。
- 审计 `_mc4_wb_desktop_audit.py` 加强 delta/weight 一致性、tool 日期/字段、最小 JSON 裸引号修复（标 `json_repaired`）；4/4 结构审计 PASS，但 4/4 有 unresolved 工具/台账口径冲突 ⇒ `_mc4_dirty_data_clean.py` 标 `QUARANTINE_D1_UNRESOLVED_CONFLICT`，`v4_wb_desktop_cases.jsonl` 4 条，均不进 D1；详见 `docs/mc4-wb-desktop-batch-20261217.md`。
- GPU 状态（00:36）：`v3_cot_pilot_train_rawv1_resume40` 于 00:35:34 DONE（最终日志 opt_step 46/45 lr=0，符合 D16 记录；`TRAIN_MANIFEST.json` 已落盘）；队列已自动启动 `v3_cot_dev_eval_pilot_rerun`（00:36:04）。
### 2026-12-17 00:5x WorkBuddy 第一次 vs 批量对比 + 冲突裁决 + prompt v2
- 对比（`docs/mc4-wb-desktop-comparison-20261217.md`）：进步=冲突显式化/工具交叉核验/PIT未来丢弃/诚实unknown；退化=3/3新题JSON裸引号需修复、q2 confidence=30（0–100）、evidence_id 写 "unknown"（q1 9处/q3 7处）。visible trace 新题未全展开，非模型退化。
- 顾问复核（`docs/mc4-advisor-conflict-review-20261217.md`）：价格降级 resolved_raw_only；资金流保持 unresolved；评级/估值 resolved_verified 带标签；财务 resolved_caliber；分级放行禁止批量整体提升。
- `scripts/_mc4_wb_conflict_resolve.py --run`：10 条冲突裁决，9 resolved-like（price 2 raw_only、rating 1 verified、valuation 2 verified、finance 4 caliber）/1 unresolved（000001 money_flow westock定义/CNY）；证据 `_wb_conflict_evidence.json`。
- `_mc4_dirty_data_clean.py --run`：WB 3 条 CANDIDATE_FLAGGED（待人工/QC）+1 条 QUARANTINE_D1_UNRESOLVED_CONFLICT（000001）；`v4_wb_desktop_cases.jsonl` 同步；仍无 WorkBuddy step_records/训练。
- prompt v2 `wb_v2_20261217` + `pit_ledger(enhanced=True)`（+2 个已验证 PE/PB EID=31，money_flow 百分比/finance 单季度 basis，5d 改 pct_sum）；默认 enhanced=False 旧 hash 不变；selftests PASS。
- 2026-12-17 01:05 prompt v2 受控重采测试 `wbdesk_v2_000001_2024-06-14`：prompt 10,915 字符/31 EID，耗时 3m52s；out 19,553，visible 20,139/3；**JSON direct parse、json_repaired=false、soft_flags=[]、confidence=0.35、args 简单字符串**；估值用 E009/E010 评分4；价格冲突 resolved_caliber；资金流仍 unresolved（% vs CNY 符号反）⇒ 资金面 score=null，仍 `QUARANTINE_D1_UNRESOLVED_CONFLICT`；raw/cases 现各 5 条，3 CANDIDATE_FLAGGED + 2 QUARANTINE。
- 2026-12-17 01:16 prompt v2b `wb_v2b_20261217`：资金流定义/单位对齐前后各强调一次（硬性信息边界7 + 提交前自检G）；prompt 11,990 字符/31 EID；selftest PASS（两处强调各1次、% of turnover/MainNetFlow 各≥2）；示例 `prompt_v2b_000001_2024-06-14.txt` sha256 b282d7a9b064813e。
- 2026-12-17 01:20–01:33 v2b 重采 3 题（000001/300750/600036）：均 JSON direct、soft_flags=[]、估值用 E009/E010 评分、600036 财务单季度不再报冲突；money_flow 均按双强调输出 unresolved + 资金面 score=null（000001 -4.8838% vs +2.0%；300750 +1.3165% vs -2.0%）；价格 kline 冲突亦 unresolved；audit 3/3 PASS；仍因 money_flow unresolved 均隔离；raw/cases 8 条（3 CANDIDATE_FLAGGED + 5 QUARANTINE），冲突裁决 18 条（13 resolved-like/5 unresolved）。
- 2026-12-17 01:55 用户确认 westock MainNetFlow 官方分档/供应商定义未提供公布；02:04–02:07 prompt v2c 禁止调用 data_fund_flow、仅用台账 % of turnover，重采 `wbdesk_v2c_000001_2024-06-14`：out 14,261；手动点开「已完成 1m48s」→「深度思考」后 visible trace **66,830**（修正：早先未点开只复制 14,266 是采集失误，非模型退化；1 个深度思考块、0 工具续段）；JSON direct、soft_flags=[]、conflicts=[]、tool_call_log=[]，资金面按 E021-E026 评分2；dirty clean `CANDIDATE_FLAGGED`（flag money_flow_ledger_only_official_definition_unavailable）；raw/cases 9 条。
- 2026-12-17 02:24 后期数据处理方案（用户建议）：prompt v2d 不硬禁 data_fund_flow，允许调用但仅记 discarded、不得用于评分/结论/阻塞冲突；`_mc4_wb_conflict_resolve.py` 把 5 条资金流冲突改判 `resolved_tool_excluded_official_unavailable`（台账经 DB/Sina 核实、工具值排除，保留 definition_unresolved_but_tool_excluded）；dirty clean 9/9 CANDIDATE_FLAGGED（待人工/QC，不自动入训）；裁决 18/18 resolved-like。
- 2026-12-17 02:30–02:35 v2d 实采验证 `wbdesk_v2d_000001_2024-06-14`：out 16,691；手动展开 visible trace 38,148/5段；JSON direct、soft_flags=[]；6 tools（data_kline×4/data_quote/data_fund_flow）；data_fund_flow 被调用但 `discarded`（官方定义未公布/不可比），不用于评分/不写阻塞冲突；price 与 derived window 冲突均 resolved_caliber，0 unresolved；资金面按台账 E021-E026 评分2、估值4；dirty clean 10/10 CANDIDATE_FLAGGED；裁决 20/20 resolved-like；`_mc4_wb_desktop_collect.py` 修复 wait_done 假完成（按钮白像素 224 ≠ 完成，现要求页面文本含已完成+JSON 且无进行中标记）。
### 2026-12-17 02:48 夜间 GPU 队列与内存安全安排
- 当前 `v3_calib30_pit_outputs_fast` 运行中（02:47 GEN 25/30，GPU 72% / 7606MiB；finish 约 10–15min）。
- 已串行追加队列（daemon 按 GPU<1500MiB 一次一个运行；**不并行**）：
  1) `v3_val30_pit_outputs_schema_fast`（val30，base vs schema pilot，timeout 21600，done=preflight 文件）
  2) `v3_val30_pit_outputs_cot_fast`（val30，base vs CoT pilot，extra，独立输出文件）
  3) `v3_calib30_pit_outputs_cot_fast`（calib30，base vs CoT pilot，extra，独立输出文件）
  4) `lap_force_v3_cot_rawv1_pilot`（LAP probe，timeout 3600）
- 队列 daemon PID 25864/26632 alive；外置 detached keeper `scripts/_mc4_queue_keeper.py` PID 24200/16812 alive（旧 keeper 26224/19280 已停，仅留一个）：heartbeat>180s **且 GPU<1500MiB 持续≥120s** 才重启 queue daemon（避免原 daemon job 结束后 sleep30s 的空窗误起双 daemon）；不杀任何进程。**未创建 Windows 计划任务**（auto mode 拒绝未明确同意的 OS 级持久化；如需跨会话重启请用户明确批准）。
- `_mc4_gen_calib_outputs.py` 加 `.partial.json` 断点续跑（每 item 完成后原子写；run_key 不符则忽略），已 py_compile + `--selftest` PASS；当前在途旧进程仍按旧文件运行，后续队列任务用新逻辑。
- 内存：当前总 RAM 16.45GB，空闲约 5.9GB（含 7.6GB GPU job）；队列串行、每任务进程退出释放，避免双作业挤爆；恢复说明 `logs/tmp/_mc4/_QUEUE_RECOVERY.txt`。
### 2026-12-17 12:57 事故与修复：GPU 空窗 4h16m
- 夜间 4 个追加 job 全部成功：`v3_val30_pit_outputs_schema_fast` DONE 04:59:49；`v3_val30_pit_outputs_cot_fast` DONE 06:55:34；`v3_calib30_pit_outputs_cot_fast` DONE 08:40:01；`lap_force_v3_cot_rawv1_pilot` DONE 08:41:57。
- **根因（我的安排错误）**：只排了 4 个 job 到 08:41 就结束，没有留后续 pending/backlog；keeper 只负责重启死掉的 daemon，不会补新作业；队列 08:41→12:59**空窗 4h17m**（用户指出）。不是 OOM/进程被回收。
- 修复：12:59:41 已立即追加并启动 `v3_blind135_pit_outputs_schema`（主盲测 135 题，base vs schema pilot；新建 `_v3_blind_template_pit.jsonl` 135 行；timeout 43200s；日志 `_v3_blind135_pit_gen_schema.log`；done=preflight 文件），13:00:53 实测 GPU **92% / 7634MiB**，正常生成中（预计约 7.5h，到 ~20:30）。
- 后续规则：队列**任何时刻必须预留 pending 作业到下一班/次日**；不允许只排到当前一批结束；每次查队列若 pending<1 立即补；不能只靠 keeper 重启 daemon。
### 2026-12-17 01:37 CoT pilot dev eval 完成（真实落盘）
- `v3_cot_dev_eval_pilot_rerun` DONE rc=0（01:37:20）；`_v3_cot_dev_eval_pilot.json`：adapter `_adapter_v3_cot_rawv1_pilot`，corpus `v3_d1_cot_raw_dev/raw.jsonl`，n=92 scored=92 tokens=34159，mean_nll=1.155219，median_nll=1.080766，secs=3622.6。
- base `_v3_cot_dev_eval_base.json`：同 corpus n=92 tokens=34159，mean_nll=1.631321，median_nll=1.51491。
- paired：pilot 92/92 步 NLL 均低于 base（0 worse/0 tie），delta_mean=0.4761，delta_median=0.4454；5 个 dev record 平均 NLL 1.143–1.193 vs base 1.59–1.684。
- 边界：仅 5 个 dev 题 / 92 target-step 的 pilot loss（step 不独立；D17 stock/date 重叠 caveat 见缺陷台账），**不是能力/泛化/盲测结果**；不拿 NLL 当胜率。
- 队列随后 01:37:51 启动 `v3_calib30_pit_outputs_fast`（02:29 日志 GEN 14/30，GPU 95% 7672MiB，运行中）。



### 2026-12-17 23:5x 框架 v1.8 计划批准与执行开始
- 用户批准计划（一次思考→查资料→二次思考→问顾问→最终思考）；主框架追加 v1.8 §21：定义先行/纠错 D20–D24/模型迭代 stop_when；已同步 definitions/prereg/defect/anti-cheat/WorkBuddy docs/source status。
- T0 状态：`v3_blind135_pit_outputs_schema` DONE 23:00:57（n=135；strict json.loads base 57/135、schema pilot 72/135；hit_max_new 5/28）；`v3_blind135_pit_outputs_cot` 23:05:59 运行中（23:32 GPU 94%/7778MiB；partial items_complete=3）；队列无未授权 filler。
- T2 待办：i问财 58 clean/audit/adapt；WorkBuddy 10 人工复核；D17 stock/date split 修复；D16 trainer 步数单测修复；12/78/10 池审计。

### 2026-12-17 23:39 T1/T2 执行进展
- 框架 v1.8 §21 + definitions/prereg/defect/anti-cheat/WorkBuddy/source docs 已追加（旧冻结不改）；`_mc4_framework_audit.py` = {}。
- i问财 deep 58 条：`_mc4_dirty_data_clean.py` 修正“唯一确定的正面证据”语境误报（selftest 中“确定上涨/确定收益”仍红）→ **58/58 PASS**；`_mc4_adapt_iw_deep.py` 重生成 **665 step_records（58 题；train 470/dev 195；max total_tokens 2976≤3072-96；0 prefix_trimmed；S5 prose；候选仅规则层）**。
- D16 修复：`mc4_qlora_train.py` 改 ceil 步数 + 末窗按实际微批数归一化（不再 floor+额外 lr=0 步）；新增 `--selftest-d16` PASS；ckpt selftest PASS；旧 pilot 结果仍保留旧口径并注明；`runtime_flags.step_plan=ceil_actual_acc_window_v1` 写入 manifest/ckpt key。
- D17 修复（pilot grouped split）：新增 `scripts/_mc4_split_v3_grouped.py`（selftest PASS/坏样本同 stock 跨 split 必红）→ `_v3_d1_grouped_split.json`：schema/cot train 10 records/dev 5；**stock overlap=0、date overlap=0、pair overlap=0、record overlap=0**；丢弃 10 条 dev 股票早期记录（明确记录，不静默）；旧 pilot split 保留；新目录 `v3_d1_{schema,cot}_raw_{train,dev}_grouped`。
- WorkBuddy 10 条仍待用户人工复核（`人工处理任务\01_WorkBuddy复核结果.csv`）；未签字不训练。

### 2026-12-17 23:40 T3 错误分桶工具
- 新增 `scripts/_mc4_preflight_error_buckets.py`（selftest PASS）：区分 strict json.loads / fence / balanced / parse_fail / hit_max_new / 13维键 / weights/prior=100 / S1-S11；输出 `docs/mc4-preflight-error-buckets-20261217.md`。
- 关键读数：calib30 base strict 9/30→fence后 27/30（schema pilot strict 18/30; 13维 4/30; weights/prior=100 0/30）；val30 base 13→27（pilot 17；13维 3）；blind135 base strict 57→fence后 130（pilot strict 72→74; 13维 17）；calib/val CoT strict 4/3。说明之前只看 strict json_parse_ok 会隐藏“fence/包裹可解析但 schema/内容仍差”的情况；不等于能力。

### 2026-12-18 03:20 止损转向：2.7 KILL / 2.16 先数据审计（不训练）
- 用户批评长期失败、低价值、被 skill+MCP 替代；按要求查阅资料（2605.28359 selection alpha 9/10负、LLM Trading Agents Earn Beta Not Alpha seed差5.2pp、UMAR 单LLM 0.695<XGBoost 0.738<多agent 0.782、深交所未决样本防记忆、TOUCAN MCP 小模型）并问顾问（`_advisor_nexttrain_20261218` 前后）；顾问判 2.7 KILL、首选 2.16 审计红旗。
- 已执行：取消 `v3_blind135_pit_outputs_cot`（03:19 FAIL 后状态标 cancelled；保留 partial/log；GPU 实测 0%/743MiB；备份 `_gpu_queue_state.json.bak_20261218_stop`）；防止自动 LAP filler 重跑；GPU 空转合法。
- 2.16 数据审计：新增 `scripts/_mc4_redflag_data_audit.py`（selftest PASS）→ `logs/tmp/_mc4/_redflag_data_audit.json`：公告 15,296 条/2,038 股/2026-05-18..2026-12-02（199天，5-7月仅35条）；有正文7,997；严格事件去重 101 公司-日期/71股（立案16/处罚20/风险警示43/退市28/更正22/审计意见1；宽口径问询78等）；**feasible_for_supervised_training=false**（<150、无法跨年切分）。
- 已落盘：`docs/mc4-redflag-decision-20261218.md`、`docs/mc4-redflag-feasibility-20261218.md`、`docs/mc4-redflag-minimal-experiment-20261218.md`；缺陷登记册 D25–D31；本轮不再训练，下一步需用户授权历史公告补采或先走系统规则路线。
