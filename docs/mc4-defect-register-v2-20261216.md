# MC-4 审计问题登记册 v2（S5 草案，2026-12-16）

> 依据计划 v2.3 的错误处置原则：先保全旧文/原始产物，再分类、查影响面、保全有效部分、交叉复核；**不因一处问题全盘否定旧研究**；「暂时核不了」只能隔离待核，不能撤回。
> 本文件是 **S5 草案**：旧冻结件/旧盲测/旧规范**尚未改写**；提议改动需经用户确认/新版本冻结后生效。
> 证据等级：E0=本次从原始产物/公式重算；E1=原文引述；E2=旧结论/转述；E3=推断；N=未核。
> 分类：A 表述/措辞；B 口径/分母/适用范围；C 数字/算术/抄录；D 数据/产物过期或版本；E 推理/充要条件；F 无产物/未核；G 有直接反证且影响核心（撤回候选）。

## 1. 登记表
| ID | 问题（候选） | 证据（路径:行号/产物） | 等级/分类 | 影响面（下游） | 处置（草案） | 保留的有效部分/备注 |
|---|---|---|---|---|---|---|
| D01 | 旧文把 107/135 写成 79.85% 算术不符；正确 79.26%（79.85% 是 107/134）；`ceil(107/0.8)=134`、`ceil(84.813/0.8)=107` | 框架 `:121`；预注册 `:30`；CoT v2 `:11`；本轮 E0 复算与 `_mc4_eval_power.py --selftest` | E0+E1 / C | 预注册样本量、阈值表、评测计划 | **重算**；新预注册 v2 用正确值；旧文保留并标待修订 | 5×27=135、MDE 0.15 需约 85 可评、20% 缺失规划思路仍可用；不因此否定整个评测设计 |
| D02 | 不可评率上限≤15% 与允许至多 28/135=20.7% 文本并存 | 预注册 `:32` vs `:19,30`；S2 第 2 轮顾问指出冲突是**条件性**的（若不同阶段/分母可能不互斥） | E1 / B | 缺失裁决、样本量/扩样规则 | **限定待核**：先查两处上下文/脚本；新预注册 v2 拟只保留一套规则（总可评≥107；135 题按 20% 规划=最多 28 不可评；若观测不可评>20.74% 则扩样/报未决；原 15% 条款标待用户裁决/废弃） | 两种规则各自可能服务不同阶段；未查明前不判旧文「错」；缺失必须预注册 ITT/PP 分母 |
| D03 | 阈值并存：κ 0.6 vs κ/α 0.7；schema 98/99/95%；软停格式错误>1% vs 评测允许 2% | 框架 `:65,97,200,239`；预注册 `:14,34`；CoT `:28,49,54` | E1 / B | 数据准入、评测硬闸、停训、judge 校准 | **限定+建阈值总表**：按「数据/教师准入」「学生评测硬闸」「停训预警/硬停」「judge 校准」分列；建议 judge 校准 κ/α≥0.7（0.6 仅最低线不作主判）；数据准入 schema≥99%；学生评测 schema≥98%；停训 schema<95% 作预警；旧文不改，新表待用户冻结 | 各阈值可能本就针对不同阶段；不能简单判「旧文全错」；需写 α 定义/分母/脚本 |
| D04 | §2 写「行情/估值（注明前复权）」vs 同节 raw close + as-of 复权因子；无 as-of 证明则隔离 | 框架 `:36` vs `:40`；PIT 口径表；S2 顾问第 2 轮：有 as-of 事件合同/前缀不变性时可作特征，隔离是保守默认非逻辑必然 | E1 / A+B | 生成 prompt/pit_ledger/训练与评测特征 | **重写 PIT 条款**：display 与 feature 分列；raw close 默认；adjusted 仅在有事件级 known_at/effective_at、版本/快照、前缀不变性、同公式证据时允许；否则隔离；查生成代码是否用了旧句 | raw+as-of 方向与复权风险分析仍有效；不把「前复权」一概当非法 |
| D05 | canonical `conclusion/rating` 与 audit `assessment` 映射/双评分尚未回归 | 框架 §1；schema 映射 `:3-37`；S2 顾问称未回归前只能降级 | E1 / E | 评测解析、PGRS、适配器、旧盲测 | **并行+降级**：保留 canonical；audit_extension 并行；适配器回归+混淆矩阵+双评分一致后才替换；rating 不映射为收益预测 | 字段映射/双评分协议设计可保留；问题在「未验证就替换」风险 |
| D06 | 配比 `12/78/10=100` 与「回放10–15%+负样本/拒答≥15–20%+on-policy 5–10%」并存 | CoT `:12`；框架 `:63,129`；S2 顾问：若同为最终批次则条件矛盾；若候选池/最终下采样则可能并存 | E1 / B | 数据混合 manifest、训练预算 | **限定待核**：标明阶段/分母；新 v2 拟以 12/78/10 为 v3 主混法（token+样本双报），on-policy/DPO 未开则份额=0；旧区间保留为历史方案；最终 manifest 为准 | 两套可能用于不同阶段；不把旧数字全删；需最终 mix manifest |
| D07 | 框架称「当前 v2_d1_raw 70 样本=5 条 memo」；现盘 `_v2_d1_manifest` 为 15 records/200 samples（另有 v3 schema 25/335、v3 CoT train 20q/367 steps） | 框架 `:129,190`；`_v2_d1_manifest.json`；`_v3_d1_schema_manifest.json`；`_v3_d1_cot_split.json` | E1+E0 / D | 报告/「当前」陈述/样本量叙述 | **标时效/版本链**：不判旧记录错（可能是早期版本真实快照）；新框架用冻结路径+时间+hash+单位重列；所有计数分 records/samples/questions/steps | 旧 70/5 若能在历史产物中对应则保留为历史；当前不写「现行=70/5」 |
| D08 | 训练 manifest `system_prompt` 写 `RAW_SYSTEM`（旧代码提示），但 raw 语料实际 system 为「你是金融分析助手。按用户要求输出。」 | E0：`scripts/mc4_qlora_train.py:90,131,779`；`logs/tmp/_mc4/_adapter_v3_schema_rawv1_pilot/TRAIN_MANIFEST.json` vs `v3_d1_schema_raw_train/raw.jsonl`；本轮 `_mc4_lifecycle_gate.py` smoke 实测报 `manifest_system_mismatch` | E0 / C（元数据错误） | manifest 复现/审计/后续报告；需确认训练实际用哪条 | **修元数据（待不打断在途）**：`load_corpus(raw=True)` 实际用 `ex.get("system") or RAW_SYSTEM`（已读代码）；训练数据实际 system 是语料内 system，非 RAW_SYSTEM；manifest 字段误写。拟在在途训练结束后修 manifest 生成逻辑并加 gate；不能声称训练数据被旧 system 污染（除非另外实测） | 训练实际 row 的 system 应正确（需再抽样/日志核实，S6 或结束）；`cfg`/quant/loss 字段仍有用；不因元数据错否定整个训练 |
| D09 | 旧解剖 R1–R4：严格 JSON 5/10、answer-only 5/10、默认/trace 7/10；算术在生成文本中完成 | `docs/mc4-anatomy-r-20261212.md:37-62`；旧模型/base + 30 条/1epoch trace pilot、n=10 | E2 / D+E | 输出契约设计、是否强制 JSON、解剖结论 | **降级为 pilot 假设**：不能证明严格 JSON 相对 answer-only 更差（两者同 5/10）；不能直接推广当前 v3；拟 S6 做三臂最小复现（若预算允许，独立预先注册） | 「算术可能在生成草稿中完成」「answer-only 可能损算术」作假设保留；NO_INSTRUMENT 限制仍有效；不否定旧解剖全部 |
| D10 | 旧文把 full-vs-step NLL 差<0.05 称「必要不充分」 | `_v3_full_vs_step_check.json`（n=20, mean−0.03364）；S2 顾问：一般既非必要也非充分；仅当把全链等价严格定义为同序列分布时 NLL 相等可作必要项之一 | E0+E2 / E | step-level 训练等价性、报告措辞 | **降级为弱诊断代理**；写清条件；不推全链等价/下游能力；保留当前 E0 读数 | 该批 20 条读数与完整统计仍有效；不能外推 n=20 到总体 |
| D11 | 马拉松「迁移 iff `f(载荷,预算,训练进程内时刻)`」；「改语料行数≡改训练步数/余弦」 | `docs/research/lifecycle-marathon-formalization-20261031.md:39-80` 等；S2 顾问：f 未定义、无必要/充分证明；行数≠token 数，packing/batch/seq/epoch/schedule 破坏等价 | E2 / E | 训练剂量/对照/诊断设计 | **降级为候选理论/操作命题**：不再写 iff；行数≠跑量，改记 steps/tokens/监督 token；需当前 trainer 代码核实 `total_steps` | 提醒「改语料会改训练长度/调度」仍有用；无对应概念（休息/糖原/高原等）的警告仍可能成立，但需逐条保留理由 |
| D12 | 能力矩阵把「通用推理能力」列为不管，而当前蒸馏 S1–S11 审计 CoT | `mc4-capability-matrix.md:33,48`；CoT v2；S2 顾问：可能版本/目标/能力域不同 | E1 / A+B | 目标定义、汇报口径、评测量表 | **限定范围**：明确「通用数学/逻辑推理」不在目标；当前是金融审计流程/证据接地，不主张通用推理提升；新定义表写清 | 旧矩阵对通用推理的排除可能仍成立；不是自相矛盾，若口径写清 |
| D13 | 旧判据易被读成：EID 存在⇒落地；教师一致⇒正确；schema 通过⇒正确；PGRS 单一主指标；无 alpha⇒无能力 | 框架/CoT/能力矩阵多处；S2 两轮顾问 | E1/E2 / E | 判据/定义/评测 | **改写为条件表**（见 `mc4-definitions-v2-20261216.md`）：EID 必要不充分；教师一致不单独证明构念效度（若目标为保真度可作主指标但需校准）；schema 仅解析闸；PGRS 需构念效度/信度；无 alpha=未检出 | 这些判据的合理部分保留（如 EID 是必要可追溯项、schema 是硬闸、PGRS 是内容主指标） |
| D14 | 旧 70 格/36 格计数（19/28/22、27/9/0）与旧马拉松多组计数（6/7/3、15/16/23 面）混用风险 | `docs/anatomy-full-dimension-matrix-20261130.md:164-168`；`docs/anatomy-verdict-20261211.md:10-19`；多份 marathon 文档 | E2 / D+B | 生命周期覆盖报告、引用 | **隔离待核/不自动继承**；新矩阵 v2 逐格标旧状态为 E2+待复核；计数由脚本重算后再引用；不同分母不互抵 | 旧表作为覆盖清单/旧快照仍有参考价值；不因此说旧研究全错 |
| D15 | 本轮工具：`_mc4_claim_check.py` 初版把配比 12/78/10 误报为 78/10（比例误匹配） | 本轮运行输出；已修复正则 `(?<![\d./])` 后 selftest PASS（3 bad/3 good） | E0 / C（工具） | 文档扫描结果 | **已修**；记录在案，提醒所有自动检查需已知坏样+正常样双向自证 | 该修复不代表文档问题消失；D01 仍被正确报出 |
| D16 | 训练计划步数/实际步数不一致：schema pilot manifest `total_opt_steps=33`，日志实际跑到 `opt_step 34/33`（lr=0.00e+00，loss=0.0821）；`total_steps=(len(data)*epochs)//grad_accum` floor 但循环可能收尾多跑一步 | `logs/tmp/_mc4/_train_v3_schema_pilot.log`；`_adapter_v3_schema_rawv1_pilot/TRAIN_MANIFEST.json:total_opt_steps`；`scripts/mc4_qlora_train.py:554`；S6 本轮 E0 读日志 | E0 / C+B（剂量/调度） | 步数/余弦 schedule/对照剂量/ckpt key；在途 CoT 367/8=45.875 预计同样 46 步 | **待修复与复核**：查训练循环收尾逻辑、是否用 lr=0 多做一次 optimizer step、梯度累积/丢弃语义；在途不打断，结束后修并加 gate 检查（log max opt_step vs manifest total）；未修前比较步数须报实际步数且注明口径 | 实际 loss 曲线/pilot 结果仍可看；不能据此声称等剂量；可能最后一步 lr=0 未实质更新（需验证 optimizer step 是否执行） |
| D17 | v3 pilot split 仅按 question_id 轮转，非 stock/date 分组：schema/cot train 20q(10 stocks, 3 dates) vs dev 5q(5 stocks, 2 dates)，**5 stocks 与 2 dates 跨 train/dev 重叠**（qid 本身重叠=0） | 本轮 E0 读取 `v3_d1_schema_raw_{train,dev}/raw.jsonl`、`v3_d1_cot_raw_{train,dev}/raw.jsonl`；`_v3_d1_schema_split.json` note=pilot split | E0 / B+E（评估独立性） | 当前 dev NLL/早停/泛化解释；不是正式盲测，但会被读成泛化 | **限定为 pilot split**：不能把当前 dev NLL 下降当跨股票/跨时间泛化；正式 blind/dev 必须按 stock/date 组外推（如 split v2 原要求）；在途训练不打断，新一轮前须改 split | 当前 pilot 的题级 qid 不重叠、计数正确；D16/D17 只限定解释，不否定已跑 pilot 的流程/工程价值 |

## 2. 处置原则落实记录
- **暂未撤回任何旧主张**：以上均为「保留/限定/重算/降级/隔离待核/修元数据(待)」候选；无 G 类达到撤回门槛。
- **不因 D01–D15 全盘否定旧研究**：每行「保留的有效部分」列明可继续使用的证据/设计；旧文保留，等待 S5 新版本和用户确认后并行/替换。
- **下一步（S5 后/待用户）**：
  1. 创建/冻结 `docs/mc4-eval-preregistration-v2-20261216.md`（草案）和新 `_v4_freeze_2_0.json`（待批准/冻结）；旧预注册保留；
  2. 在途 CoT 训练结束后，修复 `mc4_qlora_train.py` manifest 的 `system_prompt` 元数据并重跑 gate（不打断在途；先改代码还是先等结束，待 S0 监控）；
  3. 用 `_mc4_lifecycle_gate.py` 检查在途产物；用 `_mc4_claim_check.py` 扫描旧/新文档，跟踪 D01–D15；
  4. 未决阈值/样本量/配比需用户裁决后写死，不在分析后偷偷改。
## 3. 2026-12-16 三轮裁决更新（详见 `docs/mc4-decision-record-20261216.md`）
- D01 重算：正式预注册写 107/135=79.26%；精确总可评/非平局门槛 107/90；旧 79.85% 留旧文待修订。
- D02：废弃不可评≤15% 条款；采用双可评≥107/135（不可评≤28=20.74%）+非平局≥90；ITT 135 固定分母；不扩样，不达门槛报未决。
- D03：阈值分阶段定：数据准入 schema≥99%、学生终评≥98%、训练验证<95%停训、旧格式错误>1%改训练告警；judge 删除 κ/α 比值，人工 Krippendorff α≥0.70，LLM judge 对仲裁 κ≥0.60+macro-F1≥0.70+acc≥0.75。
- D06：正式 v3 主训 SFT 配比冻结候选 12/78/10，10% 拆回放≥4%/unknown·拒答≥4%/负例≥2%，最小绝对数 30/30/15；on-policy/DPO 独立阶段后置；当前 CoT pilot 不回溯改。
- 冻结状态：内容已裁决为 v2.1，但 `_v4_freeze_2_0.json` 仍 active=false（待最小验证：≥30题端到端pilot/人工双标α/脚本阈值一致/泄漏检查等）；旧冻结件不变。
## 4. 2026-12-16 校准包补充审查（顾问复核 `docs/mc4-advisor-reply-calib-20261216.md`）
- D18（新增候选）：30 题校准 prompts 沿用旧 `R.pit_pack`（PE/PB 为 qfq 的 raw/qfq 近似；as-of 复权因子未证；`stock_daily_qfq_adj` 仅 2026-11 起）⇒ **非 PIT-clean**。处置：manifest 标 `status=DRAFT_NOT_PIT_CLEAN_DO_NOT_USE_FOR_PIT_VALIDATION`, `pit_clean=false`；最多作非 PIT 压力/工程测试；正式校准/主评测前须用 `pit_ledger`（available_at/EID/PE-PB未核unknown）重新生成并版本化；不把当前包作 PIT 主评分或 judge 最终验收。旧盲测 135 同样用该 pit_pack 的风险另记待复核（不能全盘否定旧设计，但不能称 PIT-clean）。
- D19（新增候选）：30 题/每层6/3 类别只够校准 pilot，不足以稳定验收 α≥0.70/κ≥0.60+macroF1≥0.70+acc≥0.75；未做近重复/同事件泄漏审计；A/B 输出未生成，未冻结模型/prompt/参数/随机顺序；若用同 30 题调 judge prompt/阈值再报结果=同集自验。处置：指南已补边界；`_mc4_judge_kappa.py` 已加 bootstrap 95%CI；正式化前需补近重复审计、独立验证集、每类 support/混淆矩阵/CI、A/B 输出生成与双标仲裁，不达标不上线 judge。
- 本轮验证：`_mc4_judge_kappa.py --selftest` PASS（含平衡 8/10 例 alpha≈0.62）；`_mc4_calib_pack.py --build` 30 题 5×6，`blind_overlap_pairs=0`, `blind_overlap_prompts=0`, `outputs_pending=true`；`_mc4_db_coverage_audit.py` 已完成（horizon 近似上界；E0 确认 600519.SH/000858.SZ 2023 仅 Q1-Q3 无年报；qfq_adj 仅 2026-11 起）。
- D18 进展（20:5x）：已生成 PIT-ledger 校准包 `_calib30_pit_*`（30 题，pair/stock/date/prompt_sha 对冻结盲测全 0 重叠，30 个唯一 ledger hash）；旧 `_calib30_*` 仅留草稿/非 PIT 压力测试，不再用于最终验收。**主盲测 135 仍用旧 R.pit_pack**：正式盲测前需另建 PIT-ledger 新版本并新冻结核对，不静默改旧冻结。
- D19 进展（20:5x）：`_mc4_judge_kappa.py` 已有 bootstrap 95%CI；校准包模板/A-B 输出/独立验证集/近重复事件审计/人工双标仍未完成；不得称 judge 已校准。
- D18 更新（21:5x）：旧盲测已按用户授权被新 PIT-ledger 135 替换为 active（旧文件未删/旧 freeze 未动）；calib30_pit + val30_pit 两包与盲测均 stock/date/pair/prompt_sha 全0重叠；独立验证集 val30_pit 已建（输出/人工标注待做）。



## 5. 2026-12-17 23:5x v1.8 新增缺陷（D20–D24）
| ID | 问题 | 证据 | 处置 |
|---|---|---|---|
| D20 | 框架现状快照过时（头快照/§20 仍是 12-16 计数与运行态） | 主框架 :14、§20.4/20.5；磁盘 i问财 raw 58/clean 40、WorkBuddy 10 candidate、blind135 schema 270 输出 | 标历史快照；运行真值改由 `_data_pipeline_status.json` + e2e 提供；§21 更新 |
| D21 | 指标口径误读：把 `json_parse_ok` 当 schema/质量；NLL 跨 schema(66 samples)/CoT(92 steps/5q) 横比；hit_max 当成功率 | `scripts/_mc4_gen_calib_outputs.py:53-84,165-170`；preflight 文件；D17 实测 stock 5/date 2/pair 0 重叠 | §21 明示；报告分 schema/CoT；只报 pilot 拟合；不许声称变强/泛化 |
| D22 | 口径过度断言：PE/PB enhanced ledger 标「已核」过满；money_flow/westock 定义 | `_mc4_audit_prompts.py:73-88,116-130`；`src/data/money_flow.py:3,67,97,380,429`；用户确认官方未公布 | PE/PB 的 valuation_baostock_hist PIT 可用时点/修订待独立审计→候选/待核；money_flow=占成交额%；westock tool_excluded 保留定义未核 flag |
| D23 | WorkBuddy 流程绕圈与 trace 误抓：v2c 硬禁 data_fund_flow 导致过度收敛；visible trace 曾未点开即复制 | `_mc4_wb_desktop_prompt.py` v2d；`_mc4_wb_desktop_collect.py` wait_done/visible 判据；comparison/batch 文档 | 以 v2d 下游 tool-excluded 为准；visible trace 必须点开「已完成/深度思考」；wait_done 校验页面文本+完整 JSON |
| D24 | GPU 队列空窗 08:41→12:59（4h17m，pending=0，非 OOM） | `_gpu_queue.log`、`_gpu_queue_alerts.log`；e2e 12:57 事故记录 | 队列必须留授权 pending/backlog；无授权任务须告警/告知用户，禁 filler；单作业串行/断点续跑；keeper 空闲≥120s 才重启 |

## 6. 2026-12-17 23:39 处置进展
- D16 **已修（候选验证）**：`mc4_qlora_train.py` 用 `plan_opt_steps`（ceil）+`accum_window_len`（末窗实际微批归一化），`--selftest-d16` PASS；旧 pilot 仍在旧口径注明；新训练前再核对实际日志 step==manifest。
- D17 **已建分组 split 产物**：`_v3_d1_grouped_split.json` 零 stock/date/pair/record overlap（train 10 records / dev 5；丢弃 10 dev 股早期记录）；旧 pilot split 保留；正式训练采用新 split 组（仍需扩数据）。
- D20–D24 已写入 §5；i问财 58 clean 58/58 PASS（语境误报已修、坏样本仍红）；v4 adapt 665 step_records。

## 7. 2026-12-18 转向止损新增（D25–D31）
| ID | 问题 | 证据 | 处置 |
|---|---|---|---|
| D25 | 训练/评测契约错配：schema 训练目标单维 JSON 块/weights 对（`v3_d1_schema_raw_train`）≠ 评测完整 13 维 memo JSON；CoT 训练 prose（S1–S11）≠ 评测 strict JSON；CoT adapter 在 calib/val strict 仅 4/30、3/30 只能作契约错配诊断 | `_v3_schema_dev_eval_*`；`_calib30/_val30` 输出；`_mc4_audit_schema_map` 等 | 停止旧 blind135 CoT（03:19 已取消）；该部分输出仅 D25 诊断，不入 PGRS；不再用未对齐契约训练 |
| D26 | full-memo schema canary 不可执行：25 条教师完整 clean memo JSON target 4067–10134 tokens + prompt 2410–2457；25/25 超 seq3072（更超 4096/8GB） | 本地 tokenizer 实测（2026-12-18） | ⛔ 不截断硬训；full-memo schema 线冻结；若日后做须 compact schema 新预注册或硬件允许 |
| D27 | i问财 v4 语料含 2 条人工不通过（`h2pit_20_0`、`h2pit_1_2`，日期标签错）、18 条 pending、stock overlap 0 但 date overlap 8；状态板 note 旧计数（40/459） | `v4_iw_deep_step_records.jsonl`；`人工处理任务/03_i问财40条抽检表.csv`；`_data_pipeline_status.json` | 不用于训练；后续若用地形须隔离 2 fail、修 split/重冻；状态板纠正为 58/665 并标 pending |
| D28 | 人工 α 未过：校准30 α=0.5186 CI[0.230,0.776]、验证30 α=0.6235 CI[0.344,0.846] 均 <0.70；judge 不可上线 | `_human_calib30_ab_kappa.json`、`_human_val30_ab_kappa.json` | 维持 judge 未上线；不把 PGRS/人工分当能力结论；需修指南重标 |
| D29 | 2.7 选股软判断 KILL 决定：本地六臂/工具选股无 alpha、因子 0/61、文献 9/10 agent selection alpha 负；本地 7B 无护城河 | `docs/mc4-agent-selection-20261212.md`、结论台账 C28、`_select_test` 产物、外部检索摘要 | 不做 2.7 选股 QLoRA；如需再议须先做不训练的 headroom kill test，默认停 |
| D30 | 2.16 数据闸未过：公告仅 15,296 条 / 2,038 股 / 2026-05-18..2026-12-02（199 天；5–7月仅35条），有正文 7,997；严格事件去重 101 公司-日期/71 股（目标≥150、硬停<100）；ths 时间字段异常；无历史 ST/重述/审计意见标签 | `logs/tmp/_mc4/_redflag_data_audit.json`；`scripts/_mc4_redflag_data_audit.py --selftest PASS` | 当前不训练；先合法补历史公告/标签（需授权）或做规则/工具链系统原型；补数据前不写训练集 |
| D31 | 旧方向价值低（工具+skill+MCP可替代、人工长 rubric 信度低、机制自转） | 用户 2026-12-18 批评 + 顾问/资料 | 停放旧 PIT-memo/schema/CoT/2.7 训练；本轮只留 3 产物（止损决议/可行性报告/预注册卡），GPU 空转合法、禁 filler |
