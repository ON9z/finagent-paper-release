# MC-4 蒸馏 → 训练 → 评测 端到端执行框架（master playbook）

| 版本 | 日期 | 触发 | 变更 |
|---|---|---|---|
| v1.0 | 2026-12-15 | 计划 v62 批准 | 首版：严格定义、信息协议/PIT、方法谱系、S0–S8 SOP、域枚举全景、脏数据/去重、统计/忠实度、训练配方、R1–R20、错误审计、动态机制+stop_when、图表清单 |
| v1.1 | 2026-12-15 16:5x | 用户确认学生协议=open-book | §2 open-book 定案：评测 prompt 附 PIT 数据包（≤date，同模板同版本）；closed-book 留作对照；新冻结 `_v2_blind_prompts_ob.jsonl` + `_v2_blind_manifest_ob.json`（同 id，file_sha a23cfbd13d3e254b）；freeze→v2_freeze_1.1 |
| v1.3 | 2026-12-15 21:0x | 计划 v64 批准（三次思考落稿：桌面文档《AI选股模型-训练蒸馏测评体系-v1》+最新→经典文献+顾问） | 新增 §15：D1–D4/教师异质/禁压缩式 CoT（订正 §3/§9 的短 rationale 摘要）/两轮打分+执行验证/多教师冲突（路由优先·CoRD·APO·禁加权）/轴一指标阈值/轴二一票否决（cutoff 双边 α decay ≤−10pp·LAP·安慰剂·数值 1e-6·反事实·匿名化·过程级<15pp）/探针五原则/记忆不可识别定理/三阶段路线/R1–R9；D1 语料改 step 原链+短完整原链候选；三次思考留痕 |
| v1.4 | 2026-12-15 21:4x | 计划 v65b 逻辑/前因后果审计（顾问+文献） | §19 订正：①阶段一训练 cutoff 过滤（排除 date>2024-06-30；Qwen cutoff 未核官方；D1 84→70 样本/5 记录）；②LAP 未校准前不作否决闸（现探针退化：forced 96% down、unknown≈1.0；需校准）；③数值一致三层（同源表 1e-6 / 叙述相对误差 / DB 声明容差）；④step-level loss 等价条件化（完整历史/同 mask/无重叠/统一归一化）；⑤短完整原链判据=步骤覆盖/信息丢失/重生成一致，不按长度；⑥无 alpha 报功效/等效界/CI/样本量；⑦pilot 降级为流程试点；⑧过程级金标人评双标+κ+裁决；⑨DeepSeek 角色/数据流限定（非PIT=参数记忆披露，非不入训）；⑩一训练轨+一独立评估轨交叉表 |
| v1.5 | 2026-12-16 00:xx | 用户要求优化完善执行框架；顾问（DeepSeek research）+ 文献（ACL2025 Capture the Key / ACL2026 CoT compression / CoTCD / FinNLP2026 PIT / NBER w35247 / FinCutBench / ReasonFlux-PRM） | ①更正 D1 定义：拆 D1-schema（字段块）vs D1-CoT（S1–S11 step_records，target_step 才计 loss；当前 70 样本=5 条 memo 字段块，非 CoT；pilot 只属 smoke）；②删除/更名全部已作废的「short rationale ≤256」（§4/§5/§6/§9/§11/§14）；③PIT 补 `available_at/pub_date`、raw close+as-of 复权因子、PE/PB 口径映射与差异隔离（>0.5% 隔离/0.1–0.5% 人审）；④WorkBuddy 单窗口裁定（用户 2026-12-16）：全部 `context_dirty=1`，⛔ 不进 D1/正式盲测，只作 D2/D3；⑤split v2 未知日期→quarantine（⛔默认 train）；⑥主指标预注册 PGRS 成对胜率（schema 只作硬闸）、功效 n≈100 独立题 5 层各≥20、聚类 bootstrap、judge κ≥0.6、format-only 对照；⑦R21 context_dirty / R22 复权因子 / R23 PE-PB 口径；⑧trainer manifest/ckpt key 必须记录 loss/attention flags 与库版本 |
| v1.6 | 2026-12-16 02:xx | 用户 DeepSeek 思维链蒸馏专项 + 顾问两轮审计 + 文献复核（计划 v2） | 新增 `docs/mc4-deepseek-cot-distill-v2-20261216.md` 与 `docs/mc4-audit-schema-map.md`：定义=content 可审计 S1–S11 摘要（⛔ reasoning_content 入训）；两步 Call1 证据/计算总账 JSON→Call2 分段 schema（S1-S4/S5/S6-S11）；`pit_ledger` EID 台账（available_at/raw 优先/PE-PB未核unknown）；规则审计分层+允许非零隔离；S5 维度行原子/散文降级；题级/簇 split；配比 12/78/10=100%；token 余量；新旧 schema 并行臂+适配器+双评分；样本数字订正 5×27=135/可评≥107/允许≤28不可评；人工 κ 负责人+judge 校准；DMP/API/缓存/成本/注入/覆盖矩阵；新增 `_mc4_audit_prompts.py`、`_mc4_ds_audit_collect.py`、`_mc4_cot_audit_v3.py`、`_mc4_step_buckets.py`、`_mc4_audit_schema_adapter.py`、`_mc4_full_vs_step_check.py`。⚠ legacy_qfq 旧语料不入 v3 主表；是否重采/允许 legacy 待用户裁决 |
| v1.7 | 2026-12-17 00:xx | 用户要求更新执行框架+纠错+任务安排；WorkBuddy 桌面可见深度思考/v56b 适配/PIT 新盲测/i问财 deep/防作弊裁决 | 见 §20：校正 107/135=79.26%、旧15%条款废弃、阈值总表、PIT raw/as-of、契约并行、配比 12/78/10(4/4/2)、WorkBuddy 桌面协议+UI 可见深度思考、v56b 适配 schema(conflicts/tool_call_log/visible_trace)、防作弊/脏数据硬闸、训练器 D16/D08、timeout/队列规则、当前运行状态 |
| v1.8 | 2026-12-17 23:5x | 用户要求再次更新框架+纠错+「变强且无退化」计划；一次思考→查资料→二次思考→问顾问→最终思考 | 见 §21：定义先行（变强/无退化为可检验操作定义，不写绝对/单调断言）；纠错 D20+（json_parse_ok 口径、NLL 跨语料、PE/PB 候选、队列空窗、WorkBuddy v2d/10条、i问财 58 未清洗）；D16/D17 前置闸；GPU/队列真实状态指针；模型迭代 pre-register/guardrail/stop_when |

> 本文件是**活文档**（见 §12）：每次修订加一行版本号+触发+旧→新+证据；预注册冻结件只能新建版本、不可静默改。
> 现状快照（2026-12-16 00:xx 历史快照，已过期；最新核对以 `logs/tmp/_mc4/_data_pipeline_status.json` 与 `docs/mc4-distill-e2e-20261215.md` 为准，见 §21）：batch2 48 条与 DeepSeek 24 条已采；**当前 D1=`v2_d1_raw` 70 样本 = 5 条 DeepSeek memo 的 13 维字段块(65)+weights 对(5)，独立 memo 组仅 5，⛔不是 step级 CoT**；DeepSeek 12 条 CoT（9 条 cot_analysis CLEAN）尚未进 step_records；`v2d1_pilot_train4` 只是 smoke test（⛔不作能力结论）；WorkBuddy W2/W2b 18 题通过 PIT 字段检查但为同会话 `context_dirty=1`（⛔不进 D1/盲测，只 D2/D3）；split/freeze 见 `_v2_split_manifest_v2.json` / `_v2_freeze_1_2.json`。

## 1. 严格定义与输出契约
| 术语 | 定义（可检验） | 度量 |
|---|---|---|
| 蒸馏 | 五元组：教师访问通道（logits/文本/评分/偏好/多采样/拒绝）× 监督位置（序列/过程/偏好/拒绝）× 损失 × 教师是否同源 × 学生推理协议；黑盒无 logits ≠ 只能文本（多采样/best-of-N/偏好/评分/若 API 有 logprob 可用） | 每个实验登记五元组 |
| 训练 | 明确目标函数(loss/mask)、约束(seq/显存/LoRA/量化)、数据顺序、早停、超参搜索空间下的参数更新；泛化是评测结论不是训练定义 | 记录 objective/optimizer/lr/schedule/accum/seed/顺序/搜索空间 |
| **输出契约**（S0 冻结） | `schema_version`（JSON 必填字段/类型/枚举）：单股 `conclusion(买入/不买入/无合格标的)` 或选股 `picks[]` 排序 + weights/prior/dims + data_quality + cot；**无 alpha 下成功标准 = 流程合规/可解释/排序质量/可复现/校准，不是收益** | 契约写进 freeze + 评测逐字段校验 |
| 变强 | 预注册主指标在盲测（新日期+新股+改写题面）显著优于 base/v9（95% CI 排除 0） | 主指标 + CI + 配对检验 + 多重校正 |
| 不退化 | 预注册非劣界 δ：回归指标 95% CI 下界 > −δ；δ 由功效分析/MDE 预先算出（⛔ 拍脑袋 2–3pp） | TOST/配对 bootstrap |
| 超越老师 | 多指标非劣 + 至少一项显著优；无 alpha 不主张收益超越 | 三轴：行为门/规则金标/探索性 alpha |
| 无 alpha | 现有仪器下**未检出**显著超额（CI 含 0）≠ 证明无能力 | 只写「未检出」 |
| 模板坍缩 | 输出多样性/反事实敏感性下降、跨题复制率升高 | 熵、结构同构率、distinct-n、反事实翻转率、改写掉分、复制率 |
| 能力矩阵 | 预定义格：能力×题型×协议(open/closed/book)×难度×时间×拒答，每格有基线/阈值/n/CI | 热图 + 表 |
| 流程正确 | 预注册、数据血缘、盲测隔离、冻结版本、失败案例、回滚阈值、复现 hash 可审计 | manifests + 日志 + 台账 |

## 2. 信息协议与 PIT 双时间戳
| 项 | 规定 |
|---|---|
| 学生协议（**已确认**） | 用户 2026-12-15 确认：**(A) open-book** 评测 prompt 附 PIT 数据包（≤date，与训练同模板同版本）；**(B) closed-book** 只测格式/流程/拒答。训练/评测/探针各自协议独立登记；system 固定「你是金融分析助手。按用户要求输出。」 |
| **双时间戳** | 每条事实：公告时间 `ann_time`（盘后 >16:00 次日可得）、入库 `ingest_time`、修订/重述 `revision_time`、`statDate`（报告期）vs `pubDate`（公告日）、复权因子版本；一律取 ≤date 可得版本 |
| 老师知识截止 | i问财/DeepSeek 参数知识可能含 date 之后：提示只许用包内数据 + 审计包外数字/未来日期 + 教师 LAP/闭卷探针 |
| **DeepSeek 定位** | **非 PIT 老师**：PIT 包只约束输入不约束参数记忆 ⇒ 只作辅助/对照，不得称「PIT 干净标签」；训练主力优先 i问财 deep（需审 CoT 未来引用）或其他可验证 PIT 源，如实标注限制（R16） |
| PIT 包 | 严格 ≤date：行情/估值（raw close 默认；as-of 复权因子证明前 qfq 禁用/unknown；见 §20）、5/20 日收益、60 日高低、资金流 5 日、评级 90 日、finance_pit（pubDate≤date，区分 statDate/修订）、指数、公告覆盖（2026-05-18 起，前此 unknown）；包版本 hash 冻结 |
| 老师 API 非确定 | temp0、锁模型快照/版本、prompt 版本号、缓存键(prompt_sha+model+version+temp)、幂等重试、schema 校验、拒答/幻觉统计；保存原文与请求元数据 |
| **WorkBuddy 单窗口污染（用户裁定 2026-12-16）** | 不在「查询宁德时代当前股价」会话新开窗口 ⇒ 同会话每轮含前题答案/工具结果：全部记录 `context_dirty=1`，⛔ 不进 D1/正式盲测；仅可做 D2/D3 规则/工具能力探索；审计字段 session_id/turn_id/message_hash/tool_result_hash |
| **可得时间（available_at）** | 除 data_date 外必须记 pubDate/公告时间；盘后（>16:00）公告次日可得；财报先按 pubDate≤as_of 过滤再取 statDate 最新；data_date≤题日只是必要条件 |
| **复权因子 PIT** | 前复权价可能用最新复权因子（含题日后分红/拆股）；必须存 raw close + as-of 复权因子版本；无法证明 as-of 则价格字段隔离 |
| **PE/PB 口径** | 建 `pit_calibre_map`（TTM/MRQ、归母/合并、股本、币种、非经常性、摊薄）；同一字段唯一主源；跨源差异>0.5% 隔离、0.1–0.5% 人审；⛔ 跨源混算排名 |

## 3. 方法谱系 × 适配性
| 优先级 | 方法 | 依据 | 适配/限制 |
|---|---|---|---|
| P0 | 离线 SFT：**step 级原链片段**（禁摘要/压缩）+ weights 对；短而完整原链（教师重采样）作候选 arm | 桌面文档 §2.3/R5（禁压缩式 CoT）+ MI-Distillation 2026 | 待消融；完整长链装不下；见 §15 |
| P0 | 拒绝采样/规则过滤 | cleaner v2 + 探针 + DB-PIT | 污染负例不进拒答训练 |
| P1 | 黑盒 On-policy（学生答→老师只评错点→训修正 ≤10%） | OPD survey 2026；Learning from Committee | 另建训练题，⛔ 不取评测错例 |
| P1 | 多老师委员会/peer-review | 多师降幻觉 | DeepSeek 非 PIT 只作辅助/对照；i问财 fast 禁入训 |
| P1 | Curriculum（先短后长/先单维后跨维） | CoTCD | 按能力分桶 |
| P2 | 偏好 DPO/拒答偏好 | 负池配对，双面拒答 | 后置 |
| P2 | RAG/规则（D2/D3 if-then） | 不进权重 | 工程化优先 |
| 后置/不做 | 直接 RL、Mentor-KD、DARE-TIES、白盒 logit KD、多师路由 | 显存/无 logits/无奖励 | 记入预留 |

## 4. 总流程图
```mermaid
flowchart TD
  L0["L0 冻结: 输出契约(schema_version)+信息协议(open-book)+PIT双时间戳+盲测/探针(按功效定n)+主指标/δ/多重校正+超参起点/seed/system+split+embargo+许可/合规/免责 → freeze.json"]
  L1["L1 采集: i问财 fast/deep + DeepSeek(非PIT辅助) + 盲测参考; raw只读+provenance+版本快照+缓存键+额度账本+教师记忆探针"]
  L2a["L2a 切分(split-first): 按date时间外推 + stock组隔离 + embargo"]
  L2b["L2b 去重: 切分后逐split内 sha1+5gram≥0.8; 跨split近重从train删; test重复审计"]
  L2c["L2c 清洗(仅train): 泄漏两层(strict quarantine / repair-audit池); 权重归一留raw; self_check重算; Call1↔CoT/跨师一致; DB-PIT(pubDate/statDate/修订); missing→refusal; 负池; manifest"]
  L3["L3 语料: D1-schema 完整memo JSON/字段块 与 D1-CoT step_records(S1–S11 target_step 计 loss) 分开; 回放10–15% + 负样本/拒答≥15–20%; 硬闸 prompt+target+system≤seq; 丢弃按桶; 分布/多样性/独立组统计"]
  L4["L4 训练: QLoRA 4bit-NF4+bf16 frozen+grad ckpt; r16 α32 dropout.05 lr1e-4 accum16(起点); ≤3ep 早停; ckpt20; 回归非劣(δ)"]
  L5["L5 评测: 协议预注册; 同题vs盲测; 规则金标+人评(双盲 κ≥0.6); LLM-judge控偏; 反事实/删除/缺数据/拒答双面; 校准; 多样性; 遗忘矩阵; 统计功效/CI/校正"]
  L6["L6 交付/二阶段 + stop_when 硬停/软停"]
  RB["回退表 R1–R20 → 改一变量重来并记录"]
  L0 --> L1 --> L2a --> L2b --> L2c --> L3 --> L4 --> L5 --> L6
  L5 -->|FAIL| RB
  L6 -.->|观察→诊断→单变量处置→记录→修订版本 vX.Y| L0
```

## 5. 阶段 SOP（S0–S8）
| 步 | 输入 | 处理 | 输出 | 闸门 | 前置冻结 |
|---|---|---|---|---|---|
| S0 | 模板/题库/DB/许可 | 冻结输出契约、信息协议、PIT 双时间戳、切分+embargo、盲测/探针（n 由功效定）、主指标/δ/校正、超参起点、system、停止条件、合规免责 | freeze.json + manifests | hash 可复算；盲测 sha 与训练 0 命中；δ/功效先写 | 全部评测口径 |
| S1 | 题面+PIT包 | 多老师采集；先报预算后入账；raw 只读；版本快照/缓存键；教师记忆探针 | raw jsonl + provenance | 额度不超；err 不改 raw；未来日期审计；许可检查 | prompt/温度0/模型版本/缓存 |
| S2 | raw 可解析 | 时间外推 split + stock 组 + embargo；split 后逐 split 去重；跨 split 近重从 train 删；test 重复审计 | split manifest | 组/sha/近重零跨 split | 切分规则 |
| S3 | train raw | cleaner v2（§7）；两层泄漏处置；pubDate/statDate/修订分离；DB-PIT 加强；missing→refusal；负池 | clean/negative/dataset manifest | 未来 date=0；selftest 全红；QUARANTINE 不进 SFT | PIT 定义/cleaner 版本 |
| S4 | clean·sft·train | D1-schema（完整 memo/字段块，独立 memo 计数）与 D1-CoT step_records（S1–S11 切步、prefix/tool/schema mask、只算 target_step）分文件；回放+负样本/拒答；硬闸长度；分布/多样性/覆盖统计 | raw.jsonl + step_records.jsonl + d1 manifest | P95≤seq；不左截；无 missing；桶报告；独立组数报告 | seq/system/tokenizer |
| S5 | 语料+回放 | QLoRA；≤3ep；dev 早停；ckpt20；单变量消融；2048 先冒烟 | adapter + TRAIN_MANIFEST | dev 不升停；非劣 δ；OOM=0；无 NaN | 超参/seed/数据 hash |
| S6 | base/v9/v2d1 × 同题/盲题/探针 | 同协议推理；规则金标+人评 κ；反事实/删除/缺数据/拒答双面；校准/多样性/遗忘；统计 | 报告+CI+消融 | 主指标显著升；δ 成立；gap 不放大；多重校正 | 评测脚本/阈值/测试 hash |
| S7 | 负池/CoT/规则 | on-policy（新题）；DPO；D2/D3 规则；课程 | 规则库/二阶段 adapter | 单项 A/B；不阻塞 S5/S6 | 同 S0 |
| S8 | 全部 | card/复现包/台账/合规审查 | 报告 | 复现 hash 一致；无未入账主张 | 最终版本 |

## 6. 域枚举全景表（"等等" = 全域穷举）
| 域 | 必查项 | 状态 |
|---|---|---|
| 1 目标/契约 | 输出契约(schema_version/枚举/排序/空名单)；无 alpha 成功标准=流程/合规/可解释/复现；主指标/δ/功效；非目标；停止条件 | 已入 §1/S0/§12 |
| 2 信息协议 | open/closed-book；PIT 包版本；双时间戳(公告/入库/修订/statDate/pubDate)；老师知识截止；FinCAD 参数记忆；学生/老师协议一致 | 已入 §2 |
| 3 老师 | 8 持有期×散户/专业；防作弊；自检(只信重算)；多老师一致/分歧表；老师错误类型 vs 模型快照 vs prompt 版本；API 非确定/缓存/幂等；额度/成本/限流；拒答/幻觉率 | 已有+补 |
| 4 数据源/合规 | 许可/ToS；隐私/PII（日志脱敏）；MNPI；付费/额度；公告覆盖；数据卡 | manifest 已有；合规补 |
| 5 金融域 | 交易日历；前/后/不复权+复权因子校验；停牌/复牌；ST/退市/幸存者偏差；新股/次新；除权除息/拆并股；涨跌停/T+1/费用滑点；财报 pubDate vs period vs 修订；公告盘后 >16:00 次日可得；分析师预期 PIT；指数成分/行业分类变更；代码变更；宏观修订；regime；PDF/表格解析、单位/币种/财年对齐 | 部分；多数后置到回测/alpha 探索 |
| 6 清洗/去重 | JSON 修复；别名/日期/单位；未来日期（两层处置）；权重归一留 raw；self_check 重算；字段缺/score 越界/占位/重复退化/UI 噪声；结论矛盾/Call1↔CoT/跨师；DB-PIT(pubDate 分离)；missing→refusal(双面)；负池(污染不进拒答)；sha1+5gram；先 split 后 split 内去重；跨 split 从 train 删、test 重复审计；样本权重/类别平衡；manifest/数据卡 | 已有；修正见 §7 |
| 7 蒸馏 | D1-schema（字段块）vs D1-CoT（S1–S11 step_records，只算 target_step loss）；禁压缩式摘要；答案↔step 一致；step 关键性/筛选；拒绝采样；多师；课程；on-policy（新题）；DPO；规则 RAG；负样本构造；类别不平衡；合成多样性/坍塌；教师错误放大；无 logits | 已入 §3/§9/§15 |
| 8 训练 | 4bit NF4+bf16 frozen+grad ckpt；r/α/dropout/目标模块；PagedAdamW8bit；lr/warmup/weight decay/grad clip；accum；seq；batch；packing/padding/loss mask only assistant/EOS/chat template 一致；seed/确定性/数据顺序；早停；ckpt 续/回滚；OOM；adapter merge；eval loader 一致；时间/GPU 预算 | 见 §9 |
| 9 评测/统计 | 盲测 n 由功效定（MDE δ、方差、有效 n）；主指标/非劣/CI/配对/McNemar/Holm-BH；规则金标+人评双盲 κ≥0.6+仲裁；LLM-judge 盲化/位置随机/长度/自偏好；反事实/删除/字段重排探针；拒答 P/R+should-not；校准 ECE/Brier；多样性/模板坍缩；遗忘矩阵；同题-盲题 gap；消融；复现；可解释忠实度 | 见 §8 |
| 10 工程 | 队列锁/fencing/心跳；无弹窗 helper；日志/告警；manifest/hash；磁盘/备份；超时/重试；监控/空卡；额度账本；成本上限 | 已有 |
| 11 治理 | 投资建议牌照/边界/禁止个股建议；数据许可；输出免责；审批边界；审计台账；回滚；事故响应；知识交接 | 见 §10 R19/R20 |
| 12 迭代/停止 | on-policy/DPO/规则库/多师路由（后置）；每轮 review；stop_when 硬/软停；每轮更新版本+memory | 见 §12 |

## 7. 脏数据/重复数据治理（实测：batch2 48 条）
> **适用范围订正（v1.7，2026-12-17）**：下表是 batch2 的实测样例，⛔ 不是只管 DeepSeek/batch2、更不是只管 i问财。**同一套 raw→clean→audit→step_records→buckets 规则适用于所有相关来源**（DeepSeek content CoT、i问财 deep 多 horizon、WorkBuddy 桌面 final JSON+可见深度思考+tool log、负例/拒答/回放、校准/验证/盲测题集）；各来源只做格式适配，硬闸/去重/分组 split/坏样本必红共用。全来源状态板见 `docs/mc4-data-pipeline-sources-20261217.md` 与 `scripts/_mc4_data_pipeline_status.py`。
| 现象（实测） | 动作 |
|---|---|
| fence/尾随文字 (19)、别名 parameter/value/source、中文/月日期 | 剥/归一；最小修复；仍败⇒QUARANTINE |
| 未来 data_date（27 条记录，151 条证据） | **两层**：① strict 池 = 整条 QUARANTINE 不进 SFT（默认）；② repair-audit 池（按字段删未来证据 + 扫 reasoning/CoT 残留未来事实/推导 + 重算结论一致性；审计通过才可单独 arm A/B） |
| weights/prior 和 ≠100/小数（weights 27 / prior 29） | 整数归一=100 留 `weights_repaired_from`；SFT 只用已记录修复后目标，另 arm 不用修复件 |
| self_check 自报 100/0 ≠ 实测 (18) | 重算、flag `self_report_false`，不信 |
| 占位 `"维度"`/非 dict/缺维 (3) | QUARANTINE |
| score 越界（missing 0–10，46） | flag；missing→refusal（须双面评测后才用于拒答训练） |
| counter_evidence 空(4)/缺字段(59)/delta 无 trigger(27) | issues，不 eligible |
| 重复/退化（压缩比<0.08 或 40-gram>0.25） | QUARANTINE→negative |
| 结论 vs 加权分矛盾；Call1↔CoT 矛盾 | flag / QUARANTINE |
| DB-PIT 轻核验（16 条有代码：42 查/30 合/12 差/83 不可核） | 升级：逐条 pubDate/statDate/修订/盘后时间；只 flag 附 details 供人审 |
| 负池 | `_v2_teacher_negative.jsonl`（negative 35/refusal 2/cot_analysis 7）；污染负例不进拒答训练 |
| 去重 | sha1 + 5-gram Jaccard≥0.8；**切分后逐 split 内去重；跨 split 近重从 train 删；test 重复审计**（当前 split：train 36/dev 6/test 6；bad_groups/bad_sha 空） |
| 本轮快照结论 | eligible_for_D1=4（split=train 仅 2 条 → 27 step 样本）⇒ **R1 触发：停训修源**（等 DeepSeek 18:00 采集，且其仅为非 PIT 辅助；主力源仍需 PIT 干净老师） |

## 8. 评测/统计/忠实度计划
- **功效设计**：预注册 MDE δ_min、主指标方差、α=0.05、power 0.8 → 算盲测 n（≥60 只是下限）；配对设计；McNemar（二元）/配对 bootstrap（连续）；Holm/BH 多重校正；人评抽检 κ 样本量 ≥20×20 双盲。
- **主指标预注册（v1.5，先写尺子再训练；见 `docs/mc4-eval-preregistration-20261216.md`）**：唯一主指标 = **PGRS（PIT-Grounded Reasoning Score）成对盲评胜率**（5 项 0–4：证据落地 / 时间有效 / 计算·会计口径 / 备选·失效·不确定性 / 缺数据·越界拒答校准）；**JSON schema/权重/日期字段只作硬闸，⛔ 不计主分**。副指标：PIT 违规=0、schema pass 非劣−2pp 且≥98%、正确拒答非劣−5pp、ECE 差≤+0.05、Brier≤+0.03、step evidence F1、反事实翻转率、缺数据 unknown/abstain、拒答 P/R、排序一致性 Kendall τ、多样性/复制率、遗忘矩阵、同题-盲题 gap、长度。功效：MDE δ 先算，要求最终可评配对≥107（MDE=0.15）；按默认可评率0.80抽样≥135独立题（5×27=135；107/135=79.26%（v1.7 订正；79.85%=107/134）允许≤28不可评；正常/改写未见模板/反事实/缺数据拒答/2026跨年）；按 stock/date 聚类 bootstrap + McNemar/配对检验 + Holm/BH；judge 双评 κ≥0.6；format-only baseline 对照。
- **盲测集**：扩到 ≥n_required（新日期 2024-07 起多个交易日 × ≥8 新股票 × 多模板/改写/持有期）；探针每组 ≥12–15；冻结 hash。
- **金标**：规则金标 + 人工双盲抽检（κ≥0.6，否则仲裁/换标注员）；LLM-judge 若用：盲化/位置随机/长度控制/与人评校准 κ。
- **防污染**：盲测 sha/近重与训练 0；训练后 manifest 比对；老师/学生预训练记忆风险如实标注（FinCAD 参数前视偏差文献）。
- **回测/执行（alpha 探索后置）**：调仓时点、公告可得时点（盘后次日）、停牌/涨跌停不可成交、T+1、费用/滑点、幸存者/历史指数成分、数据窥探（多次试验校正/DSR）。
- **策略回退**：主指标 CI 跨 0 或功效不足 ⇒ 只报描述，扩样再判（R12）。

## 9. 训练配方（起点非结论；QLoRA 细节）
- **D1 拆分（v1.5）**：⛔ 不把 13 维字段块叫 step 级 CoT。**D1-schema** = 完整 memo JSON/字段块（独立 memo 计数；起于格式/接口控制臂）；**D1-CoT** = S1–S11 step_records（按步骤边界切分；输入=题面+as_of+PIT pack/证据 ID+前驱 step 原文不摘要；目标=当前 step ≤256–512 token；只对 target_step 计 loss，prefix/tool/schema key 全 mask；bad→negative）。当前 `v2_d1_raw` 70 样本全为 D1-schema（5 条 memo），**不是 CoT 语料**；DeepSeek CoT 12 条（9 条 cot_analysis CLEAN）待 `_mc4_cot_pipeline` 审查入 step_records。**压缩式摘要/短 rationale 摘要作废**（桌面文档 §2.3/R5）；短而完整原链（教师重生成）仅作候选 arm。回放 10–15%；负样本/拒答 ≥15–20%；on-policy 5–10%（S7 另建训练题）。
- 硬长度闸：`prompt+target+system ≤ seq` 语料侧 tokenizer 实测过滤（trainer 不得触发左截）；丢弃按桶报告；超长→拆 step/拆块（⛔ 压缩/摘要）；⛔ 静默截断。**seq 实测定**（current PIT 包~2.2k token；4096 OOM；3072 PASS；1792 29–36s/micro；seq2048 未实测，先 1 步冒烟）。
- QLoRA：4bit NF4+double quant；bf16 frozen；grad ckpt；r16 α32 dropout.05（起点）；target modules q/k/v/o/gate/up/down；PagedAdamW8bit；lr 1e-4 + warmup 3% + cosine；记录 weight decay/grad clip；accum 16（可 32）；epochs ≤3；seed 固定；数据顺序固定；ckpt_every 20；early stop（dev 连续 2 评不升）；eval 同 loader 口径（记录 4-bit vs upcast 数值差）；adapter merge 后复测。
- 预算：v9 164 样本 1ep=10 opt steps=5740s（seq1024）；推理 m3000 90–235s/题；8GB 显存峰值监控；i问财快照 used 158/200、deep 15/20（剩 57 快 + 5 深，留 ≥20% 给盲测）；DeepSeek sleeper 18:00 已挂（24 任务，非 PIT 只作辅助/对照）。

## 10. 预留/回退 R1–R20
| # | 风险 | 触发 | 动作 |
|---|---|---|---|
| R1 | 数据不够/eligible 低 | 有效 train<300 或 eligible 少 | **停训**；修源（PIT 干净老师）；补采；降 epoch |
| R2 | 老师泄漏/说谎 | 未来 date>0/自报假/探针异常 | 整条隔离（strict）；换源；人工抽检 |
| R3 | 长度超限 | P95>seq | 拆 step/step 块（⛔摘要/压缩）；保规则不截题面 |
| R4 | 过拟合 | dev 连续 2 评不升 | 早停回退 ckpt；降 r/dropout；加数据 |
| R5 | 遗忘/退化 | 能力矩阵掉出 δ | 回放 10–15%；降 lr；回滚 |
| R6 | GPU OOM/坏 | OOM/异常/空卡 | 降 seq/batch；ckpt 续；告警 |
| R7 | 额度耗尽 | 临近上限 | 停批；缓存；保 20% |
| R8 | API 不可复现 | 漂移/超时 | temp0；锁版本；缓存 |
| R9 | 评测污染 | 盲测撞训练 | 隔离重测；重切 |
| R10 | 老师分歧 | Call1↔CoT/跨师/结论↔加权 | 分歧表；降权/剔除 |
| R11 | 进程/环境 | shim crash/弹窗 | 判活；no-window；队列续 |
| R12 | 统计功效不足 | n 不够/CI 跨 0 | 扩盲测/探针；只报描述 |
| R13 | 模板坍缩 | 改写掉分大/复制率高 | 多样性数据+step/证据扰动+反事实；重训；判背题 |
| R14 | fast 污染 | fast 入训 | 禁止；只用 PIT 源 |
| R15 | 合规边界 | 绝对化投资建议/未公开信息 | 免责+评测检查；拒答 |
| R16 | DeepSeek 参数记忆 | 闭卷探针/包外数字/未来事实 | 标非 PIT 辅助；只作对照；教师 LAP 探针；必要时弃源 |
| R17 | 负池污染→拒答先验 | 拒答训练后过度拒答 | 负池分源；双面拒答评测；污染负例不进拒答训练 |
| R18 | judge 偏差/κ 低 | κ<0.6/位置长度偏差 | 盲化+位置随机+长度控制；换人评；只报规则金标 |
| R19 | 输出契约/合规 | 输出越界（个股建议/绝对化） | 契约校验+免责模板+拒答；定位「研究流程演示/非投资建议」 |
| R20 | 成本/密钥/PII/限流 | 预算超 110%/日志敏感 | 硬停；日志脱敏；限流重试；密钥只打 key_len |
| R21 | WorkBuddy 同窗口上下文污染 | 同会话 turn>1 / context_dirty=1 | ⛔ 不进 D1/正式盲测；仅 D2/D3；需 fresh session 或新版本重采 |
| R22 | 前复权含未来公司行动 | 复权因子 as-of 不可证 | 存 raw close + as-of 因子；否则价格字段隔离 |
| R23 | PE/PB 跨源口径差 | 同日同股差 >0.5%（>0.1–0.5% 人审） | 按 `pit_calibre_map` 统一主源/公式；不匹配字段隔离；⛔ 混算排名 |

## 11. 错误审计表
| 错 | 修正 |
|---|---|
| 把格式清洗当蒸馏全部 | 本框架 §1–§9 |
| 同题评测/未盲 | 盲测隔离+gap |
| 先清洗后切分 / 去重顺序 | split-first；split 内去重；跨 split 从 train 删 |
| group=(date,stock) 几乎唯一 | 按 date 外推 + stock 组隔离 |
| 删越界证据留训练 / 「未来日期整条隔离」过严 | 两层：strict quarantine + repair-audit 池（另 arm A/B） |
| 静默丢样/左截题面 | 语料硬闸 + 按桶报告 |
| 信 self_check | 一律重算 |
| 权重归一改目标不记 | 留 raw；SFT 只用已记录修复后目标 |
| missing 当低分 | refusal pool + 双面评测 |
| 老师分歧未处理 | consistency pass + 分歧表 |
| DB 核验映射错/轻核验 | 跳指数/板块/宏观；pubDate/statDate/修订分离；只 flag |
| 定义含糊（蒸馏/训练/变强/超越/无alpha/模板坍缩/能力矩阵/流程正确） | §1 严格定义 |
| 缺输出契约/组合可执行性 | §1 输出契约；§6 域 5（后置回测） |
| 缺信息协议 / 双时间戳 / 老师记忆 | §2 |
| 「盲测≥60」当功效 | §8 MDE δ/方差/有效 n |
| 把 DeepSeek 叫 PIT 老师 | 非 PIT 辅助/对照 |
| 超参当结论 | 起点；单变量消融；2048 先冒烟 |
| 老师错误类型/模型版本/prompt 版本混 | 分开登记 |
| 缺老师 API 非确定/缓存键/幂等 | §2/S1 |
| 缺去污染/格式刷分/长度偏置 | §8 防污染/PGRS/format-only 对照 |
| 缺 QLoRA packing/loss mask/EOS/merge/eval-loader | §9 |
| 缺可解释忠实度 | §8 |
| 缺治理（牌照/许可/免责/PII/成本） | §10 R19/R20 |
| 缺 stop_when | §12 |
| 缺「等等」穷举域表 | §6 |
| 弹窗/模式切换/额度在途浪费 | `_mc4_console.py`、footer JS、重启前查在途 |
| 把 13 维 JSON 字段块当 step 级 CoT（2026-12-16 顾问判偷换概念） | 拆 D1-schema / D1-CoT；独立样本按 memo/session 计（当前 n≈5 非 70）；step_records 只算 target_step loss |
| split 未知日期默认 train | 改 `_v2_split_manifest_v2.json` 显式分组；未知⇒quarantine |
| WorkBuddy 同会话多次提问未审计 | `context_dirty=1` 全隔离，仅 D2/D3 |
| PIT 只看 data_date / 前复权 / PE-PB 混用 | 加 available_at、raw close+as-of 因子、`pit_calibre_map` 与差异阈值 |
| freeze/manifest/ckpt key 不含新 flags | 升 freeze v1.2；trainer manifest/ckpt key 记录 loss/attention flags 与库版本 |

## 12. 动态机制 + 停止条件
- 活文档/版本 `vX.Y`/修订历史/冻结件只能新版本/观察→诊断→单变量处置→记录→更新/权限边界（实现细节我可改；评测口径、阈值、盲测题、花钱、删数据须用户点头）/实验目录/自审 7 问/反馈回路。
- **stop_when**（优化类只写停止条件）：
  - 硬停：PIT/许可/测试泄漏/不可复现/预算超 110%/合规红线。
  - 软停：连续 2 轮盲测主指标增益 < δ/2 且 CI 含 0；探针退化 >5pp；格式错误率 >1%；老师冲突率 >30% 且人工复核不过；成本超预算。
  - 数据冻结后新数据不进主实验（仅进下一版本）。

## 13. 必备图表清单
总流程图（§4 mermaid）；L0–L6 分层表；S0–S8 SOP 表；域枚举全景表（§6）；层面×维度矩阵；污染漏斗图；PIT 双时间戳血缘时间轴；split/泄漏检查表；老师一致率/错误类型表；负池统计表；训练配比/回放表；loss/显存曲线；盲测+探针指标汇总（n/CI/p/校正）；校准曲线；拒答 P/R 曲线；能力/遗忘矩阵热图；反事实翻转率；多样性曲线；消融表；同题-盲题 gap 表；复现矩阵（seed/量化/合并/环境/顺序）；额度成本预算表；合规检查表；版本回滚表；计划 vs 实际偏差表。

## 14. 现在必须做 vs 后置
- **现在（v1.5 更新）**：按已批准计划 `~/.claude/plans/rustling-juggling-hopcroft.md` 执行：框架 v1.5；split v2（未知→quarantine）；D1 builder 修默认 train/context_dirty/独立组计数；freeze v1.2；trainer manifest/ckpt flags；DeepSeek CoT→step_records（核心思维链蒸馏）；PIT calibre map；负样本/拒答≥15–20%；评测预注册 PGRS/功效 n≈100/judge κ；Step1–3 最小实验路线；WorkBuddy 单窗口数据只 D2/D3。
- **后置**：DPO、on-policy 批改（S7）、多师路由、规则 RAG、校准/遗忘矩阵细化、完整回测/组合执行性、复杂监控与治理审批细化。


---

## 15. v1.3：三次思考落稿——桌面文档《AI选股模型-训练蒸馏测评体系-v1》整合 + 思维链蒸馏

### 15.0 三次思考留痕
1. 一次思考 → 2. 查资料：桌面文档全文（545 段/34.8k 字）+ 最新 2025–2026（Post-training 统一 off/on-policy survey、SFT for Reasoning survey、LLM×DATA/Data Preparation survey、Reasoning & TTC review、OPD 2026、MI-Distillation 2026、Agent Distillation survey）+ 经典（FLAN/Flan Collection/InstructGPT/Self-Instruct/CoT fine-tuning）+ 顾问 2 轮 → 3. 二次思考（3 判断，顾问确认）：①「禁止压缩式 CoT」禁摘要/融合/跳步压缩；短链只能是教师重新生成的短而完整原链；② 8GB+seq 硬约束 ⇒ D1 用 step 级原链片段为主（滑窗只算当前 step loss，前驱原文不摘要，离线存全链），短完整原链作候选 arm；③ 轴二一票否决优先，未过门禁不得替换基线 → 4. 顾问裁决 5 条规则（压缩定义/准入 token≤seq−512+数值1e-6+双评/短链候选门禁/教师冲突路由优先禁加权/阶段一 DeepSeek 单师+价量+cutoff 双边+LAP，坏数据→RL 负样本）→ 5. 三次思考落稿（本节）。

### 15.1 桌面文档整合条文
| 条目 | 内容 | 落点 |
|---|---|---|
| D1–D4 | D1 推理→权重；D2 文本→因子卡/规则；D3 平台逻辑→条件 DSL；D4 多教师→偏好排序；D2/D3 显式结构不进权重 | §1、§3 |
| 教师异质 | WorkBuddy=流程清单；i问财=选什么（历史筛选输出不可蒸馏）；DeepSeek=为什么；禁止加权融合 | §2、§3 |
| CoT 证据/禁令 | CoT 蒸馏 72.32→80.18；ODA-Fin 先 CoT SFT 再 RL 74.6%；**禁压缩 CoT**（压缩融合 91.2% 答案准确但 AIME24 7.9/11.9 vs 51.3）；典型失效=中途漏步；数值走执行验证 | §9、§15.2 |
| 筛选四路线 | 执行验证（数值首选）→两轮打分（规则答案→推理分：内部一致/步骤≥3/术语重叠/逻辑/多样性/领域相关/指令一致）→步级质检→LLM-judge；bad→RL 负样本池 | §7、§15.2 |
| 多教师冲突 | 路由选择优先（Plackett-Luce+相似度）；步级仲裁 CoRD（需金标）；分歧负约束 APO；禁止加权平均/压缩融合；MoT 无普遍最好教师 | §3、后置 |
| 轴一因子统计 | RankIC≥0.03/≥0.05，>0.1 查未来函数；ICIR≥0.5/≥1.0，<0.3 否决；5 层单调；扣费后 selection alpha bootstrap CI≠0；成本≥15bp 且吃掉<30%；DSR≥0.95；PBO≤0.5；≥24 期覆盖牛熊震荡 | §8（替代旧阈值）+ `_mc4_phase1_fixture.py` |
| 轴二行为门（一票否决） | cutoff 双边 alpha decay ≤−10pp 否决（通用 LLM −15~−22pp；PiT +0.3~+1.3pp；动量 −2.21pp）；LAP β₃ 显著>0；post-cutoff 安慰剂显著；数值一致 1e-6 100%；反事实无位移；匿名化骤降；过程级差距<15pp | §8、S6 闸门（不加权） |
| 探针五原则 | 信息最小化 outcome-blind；必须有 unknown；对齐实现期 t+h；post-cutoff 安慰剂臂；阴性仅下界/阳性仅符号 | §8 |
| 记忆不可识别定理 | 见过实现值后反事实预测不可识别；提示约束/微调遗忘/小样本 post-cutoff 检验不成立；记忆证据仅下界 | §2、§8 |
| 三阶段 | 阶段一：DeepSeek 单师 + 7B + 价量因子族 + cutoff 双边 + LAP；阶段二多教师/匿名化/反事实/过程级；阶段三 Agent 级 | §5 重排 |
| R1–R9 | 教师 CoT 口径错→步级质检+执行验证+会计 checklist；i问财未来函数→五问自检+延后一天；权重泄露→cutoff+LAP+安慰剂；多师共线 corr>0.8 视为单师；记住结论丢流程→过程级+禁压缩；平台漂移→列白名单/元数据；Skill 稀释→依赖闭包；筛选未验证→筛选前后两套基线；tool_filter 半回溯→price vs data_kline 3 股×3 日交叉核验、fin_date/price_date 分离 | §10 |
| §8 结论 | 只留一个：DeepSeek 推理链蒸馏 + cutoff 双边 alpha decay | 阶段一优先 |

### 15.2 思维链蒸馏流水线（v1.3 订正版）
- D1 形态：① **step 级原链片段（主）**：按 S1…S11/自然边界切分；样本=原题面 + 必要前驱原文（禁摘要/改写）+ 当前 step 原文；只对当前 step 计 loss；token ≤ seq−512；超者拆步/丢弃按桶报告；② **短而完整原链（候选 arm）**：教师重新生成，过同一门禁（过程差距<15pp、双评不降、轴二全过）才能替换；③ 压缩式摘要 **作废**。
- 筛选：两轮打分（第一轮答案：规则/执行验证，数值走程序化执行；第二轮仅对通过者打推理分：内部一致/步骤≥3/术语重叠/逻辑/多样性/领域相关/指令一致）；bad/分歧/反事实失败→RL 负样本池（不丢，不进 SFT/拒答须双面）。
- 多教师：阶段一仅 DeepSeek 单师；阶段二路由优先→CoRD→APO；禁加权平均/压缩融合；相关>0.8 视为单师。
- 过程级：步骤正确率 vs 终答正确率差距 <15pp；反事实/删除/匿名化/数值一致进 S6。
- 验收阈值：schema≥99%；PIT/late_date=0；evidence 可追溯≥95%；反证/缺口≥90%；过程差距<15pp；轴二全过。
- 补缺口：阶段 0 数据卡；off/on-policy 边界与负样本池（暂不 RL）；TTC/验证器预算与早停；data prep 卡（去重/污染/长度/许可）；统计功效+多重比较落地；记忆不可识别下外置检索/审计（PIT 包+RAG 规则外置）。


---

## 19. v1.4：从上至下逻辑/前因后果审计订正摘要（2026-12-15 21:4x）
- 依据：顾问逐条裁决 10 疑点 + 文献（CoT Faithfulness survey EMNLP 2026 黑盒删除/替换/改写与步级；NSF-CoT ACL 2026 findings；Thinking Drafts Faithfulness NeurIPS 2025 Continue/Backtrack；LLMs Don't Know What They Know: Financial Backtesting temporal self-knowledge；OPD/MI-Distillation/记忆不可识别定理）。
- 订正（全部已入框架/数据/文档）：
  1. **阶段一训练 cutoff**：训练数据只取 date ≤ 2024-06-30（c_low，OpenRouter 标注、**未核官方模型卡**，待核）；h=60 (2025-03-17) 移出 train；D1 语料重建：5 记录 → 70 样本（65 维块+5 weights），`_mc4_build_d1_v2.py --max-date 2024-06-30`，manifest rule_version `d1_build_v2.1_20261215_maxdate_2024-06-30`。
  2. **LAP 未校准前不得作否决闸**：本机实测 forced 臂 96% 答 down、unknown 臂 P(unknown)≈0.998–1.0 ⇒ 无动态范围；校准要求：人工平衡集、分臂混淆矩阵/阈值/灵敏度/特异度/校准曲线/跨提示稳定性、弃权复核、正负对照；校准前只报「仪器不可测」。
  3. **数值一致三层**：同源表格精确重算→1e-6；叙述近似→有效数字/相对误差；DB 交叉核验→声明容差（3–10%，复权/源差，details 人审）；⛔ 不跨层。
  4. **step 级 loss 等价条件**：与完整链 NLL 等价仅当每 step 条件于同一完整前缀、mask 一致、无重叠、归一化一致；本处语料构造固定满足（禁重叠滑窗/独立归一化），写成条件性结论并验证。
  5. **短完整原链**：判据=保留全部必要推理节点与可验证中间结论、仅去冗余（步骤覆盖率/信息丢失/重生成一致性），⛔ 不按长度；压缩式=省略/合并/改写路径。
  6. **无 alpha/变强**：报功效、等效界、CI、样本量；变强=预注册主指标权重+盲评+基线+效应量+分项报告；行为门仅验收之一。
  7. **pilot 降级**：`_adapter_v2d1_pilot` 仅可行性/流程/仪器试点，非正式结果、不参与停训规则（明列例外）。
  8. **过程级差距**：金标=人工双标+裁决+κ；LLM-judge 仅辅助（盲化/校准/交叉）；<15pp 作等效/非劣检验（CI）。
  9. **DeepSeek 角色**：阶段一 CoT/流程/证据接地老师（PIT 包+审计+轴二），不用于结果/alpha 标签；「非 PIT」=参数记忆不可控（R16），非「不入训」；6→5 条训练记录用途见 `docs/mc4-teacher-roles-20261215.md`。
  10. **两轨**：一条训练轨 + 一条独立评估/门控轨（同时间切分/hash，blind 不反馈训练，行为门只验收），交叉表见 `docs/mc4-teacher-roles-20261215.md`。
  11. W0 recon 不再写「0 额度」；专家名以 UI 实见为准（`docs/mc4-workbuddy-teacher-20261215.md`）。
  12. 财务日期措辞订正：先按 pubDate≤t 过滤再取 statDate 最新（禁把 statDate 当可得日）。

## 20. v1.7（2026-12-16 23:5x）当前框架修正、WorkBuddy 桌面协议与任务编排
> 本节是当前生效补充；与上文旧条款冲突处以本节+v2.1 裁决稿为准，旧文保留作历史追溯，不静默删。

### 20.1 已知错误/过期订正（已保全旧文）
1. 样本量：**107/135=79.26%**（旧 79.85% 是 107/134 抄错）；28/135=20.74%；旧「不可评率上限≤15%」**废弃**；精确符号检验功效 n=90 .812 / 107 .847 / 108 .874 / 135 .931；n=27→.218；以 `docs/mc4-eval-preregistration-v2-20261216.md`（v2.1）与 `docs/mc4-decision-record-20261216.md` 为准。
2. 阈值（按阶段）：数据/教师准入 schema≥99%；学生终评 schema≥98%；训练验证<95%停训/回滚；人工 Krippendorff α≥0.70；LLM judge 对仲裁 κ≥0.60+macro-F1≥0.70+acc≥0.75；删除 κ/α 比值；具体分母/脚本见预注册 v2.1。
3. PIT：raw close 默认；调整/前复权仅在可证事件级 available_at/生效时间/快照/前缀不变性时使用，否则 unknown/隔离；PE/PB 未核 unknown；`legacy_qfq` 不入主表。
4. 契约：canonical `v2-13dim-1` 与 `audit_extension`/`assessment` 并行；rating 只作研究输出；适配器+双评分回归通过前不替换旧契约；映射见 `docs/mc4-audit-schema-map.md`。
5. 配比：正式 v3 SFT 主训 12% schema/Call1 + 78% CoT step + 10%（回放≥4%/unknown·拒答≥4%/负例≥2%；最小绝对数30/30/15；按 token 主/样本辅）；on-policy/DPO 独立后置；当前 CoT pilot 不回溯改。
6. 计数：旧「当前 v2_d1_raw 70/5 memo」为历史快照，不能写“当前”；以冻结路径+hash+时间+单位重列（v3 schema 25 records/335 samples；v3 CoT train 20q/367 steps、dev 5q/92 steps；step 不计独立 n）。
7. 训练器：D08 manifest `system_prompt` 元数据已在 raw 模式改取实际语料 row system（实际训练数据不变）；D16 `total_opt_steps` floor 与末尾 partial 差异（日志可能 46/45、末步 lr=0），对照/报告须写实际步数；resume `STATE` 记 `optimizer_saved=false`/`optimizer_restored=False`，不可称与不中断逐位等价。
8. 冻结：旧 `_v2_blind_*`/旧 freeze 保留；新 active PIT-ledger 135=`_v3_blind_prompts_ob_pit.jsonl` + `_v3_blind_manifest_ob_pit.json`（active=true）；`_v3_freeze_pit_20261217.json`（旧 20261216 已标 superseded）；校准 `_calib30_pit_*`、独立验证 `_val30_pit_*` 与盲测 stock/date/pair/prompt_sha 全0重叠；calib/val 输出与人工标注仍 pending，不冒充完成。

### 20.2 WorkBuddy 桌面采集协议（非浏览器）
- 入口：已打开桌面 `WorkBuddy-app.exe`（不是 gstack Chromium、不是 workbuddy.cn 网页）；应用内新建任务（不新开应用窗口）；每题一个干净任务；专家固定选 **股票研究专家**（用户点名）；记录 task/时间/截图 hash；旧同会话 W1g/W2/W2b 记录仍 `context_dirty=1` 隔离，不进 D1/正式盲测。
- 可见「深度思考」：点击「已完成 XmXs」下的「深度思考」以及各「继续执行/搜索文件」下的「深度思考」可展开；这是 **UI 可见过程文本**，绝非“完全不可见的私有内部思维”，可与 final JSON 分开保存到 `visible_trace`；第一/第三/最后一个 doc 已与捕获文本逐字符校对一致。仍需过滤 UI/平台噪声、失败重试分支与未解决冲突后才可入 D1-CoT。
- 权限/安全：东方财富妙想智能选股**现已允许**（取代旧禁令）；腾讯自选股-金融数据查询等已加载/授权技能可用；工具只读、调用带 as_of/date、只采用 result_data_date≤as_of、未来/无日期/半回溯丢弃并写 unknown；工具失败写 unknown、不编造；不读 cookie/凭据、不改配置/技能、不用浏览器、不用 live 无日期 WebSearch。
- v56b 适配：保留 13 维/weights/prior/delta/trigger/evidence/S1–S11/反绝对化/unknown/无合格标的；增加 EID 台账、`tool_call_log`、`conflicts`（显式 schema）、无证据 score 可 null、冲突 unresolved 不静默选边、self_check 只自报（独立复算）。模板标题「本工作台当前可用技能和连接器（按实际可见填写）」；去掉“未加载/未授权/不可用的不调用”句；工具记录只放 JSON `tool_call_log`，JSON 外不散落表格。
- 2026-12-17 批量实测与最终裁决（`docs/mc4-wb-desktop-comparison-20261217.md`）：WorkBuddy raw/cases 现 10 条（smoke + batch 3 + v2 1 + v2b 3 + v2c 1 + v2d 1），10/10 结构审计 PASS；v2d 实采 6 次工具调用（data_fund_flow 记 discarded、不用于评分/不写阻塞冲突），0 unresolved，资金面按台账%评分2；下游 resolver 20 条裁决全 resolved-like（含 5 条 `resolved_tool_excluded_official_unavailable`），保留 flags；dirty clean 10/10 `CANDIDATE_FLAGGED`（待人工/QC，不自动入训；无 step_records）。price/rating/valuation/finance 裁决保留 flags；旧台账默认哈希兼容；visible trace 判据修正（v2c 66,830；v2d 38,148/5段）。

### 20.3 思维链蒸馏与防作弊/脏数据硬闸
- 教师通道区分：DeepSeek API `content`（可审计 S1–S11）/ WorkBuddy 桌面 final JSON + visible depth thinking + tool log / i问财 deep；分别标注来源与证据等级。
- D1 候选：经审计 S1–S11/证据/计算/反例/unknown + 经核验的工具取数/校验步骤；D2/D3：工具白名单/参数/日期过滤/拒答规则不进权重；⛔ 不蒸：隐藏 `reasoning_content`、平台 UI/重试噪声、无溯源推荐/结论、未解决冲突当事实、答案 alone。
- 硬闸（任一失败→quarantine）：PIT/日期合规、EID 在台账且数值/单位/日期匹配、tool_call 可复述且 result_date≤as_of、13 维/weights/prior=100/delta/排序/S1–S11 独立复算（不信 self_check）、conflicts 处理、无编造 EID/未来/绝对词、新任务 context 检查、同行/簇不跨 split、去重/模板坍缩。
- 流水线：raw → clean → audit（规则硬/软+人工抽检）→ step_records（按 S1–S11 切分、target 仅当前步、前缀原文不摘要、suffix 静态无未来、不截断）→ buckets；题级/stock-date 分组 split；负池/拒答双面；已知坏样本必须红（未来日期、编造 EID、伪工具、weights≠100、缺 S9、空答、context_dirty、伪造深度、未解决冲突当事实、旧阈值）。
- **全来源适用（不是只针对 i问财）**：同一流水线/硬闸适用于 DeepSeek API content CoT、i问财 deep 多 horizon、WorkBuddy 桌面、负例/拒答/回放池、PIT 校准/验证/盲测题集（题集只评测不入训）、legacy_qfq 隔离。来源专属脚本只是 adapter：DeepSeek 用 `_mc4_teacher_clean.py`/`_mc4_cot_audit_v3.py`/`_mc4_step_records.py`/`_mc4_step_buckets.py`；i问财 deep 用 `_mc4_dirty_data_clean.py`/`_mc4_adapt_iw_deep.py`；WorkBuddy 用 `_mc4_wb_desktop_audit.py`/`_mc4_dirty_data_clean.py`；PIT/split 共用 `_mc4_pit_gate.py`/`_mc4_split_manifest_v2.py`/`_mc4_audit_schema_adapter.py`。全来源状态板与实测计数见 `docs/mc4-data-pipeline-sources-20261217.md`（由 `scripts/_mc4_data_pipeline_status.py` 生成 `_data_pipeline_status.json`）；新增/修改均须同步该状态板，避免只处理 i问财而漏掉其它源。

### 20.4 i问财 deep 多 horizon 当前状态
- 已完成 40 条原始输出（旧账号 20 + 新账号 20；`logs/tmp/_mc4/_v3_horizon_iw_deep.jsonl`）；今日新账号 deep_used=20/20（账本 `_iw_chat_quota_2026-12-16.json`，旧账号 `.acct_old.json` 备份）；fast 未用且禁入训。
- 18 条 pilot 规则审计（`docs/mc4-horizon-iw-deep-pilot-audit-20261216.md`）：S1–S11 18/18、0 编造 EID、0 实际绝对词、无 NO_ANSWER、0 错误、无未来证据（表面日期为窗口标签/覆盖说明）；**仍需数值/口径/人工抽检**，不得称已覆盖/泛化；另 20 条待审。
- 后续扩采：候选池 v2 60 条（`_v3_horizon_pool_pit_v2.jsonl`，6 horizon×10，排除旧池/盲测/校准/验证/训练 stock/date）；需换号/次日 deep；先用 deep、审计后入训。

### 20.5 运行/监控/超时规则
- GPU 不空卡（pending 尽量≥2；队列空/空闲告警要看）；训练 job timeout≥86400s，评测型≥14400s（`_mc4_gpu_queue.py` 已加 `_effective_timeout` 下限；改后需重启 daemon 才对后续新进程加载生效；队列文件已改 current 生效）。
- 长 GPU 作业脱机；判活按命令行/日志/显存；判「卡死/不干活」必须先 `py-spy dump --pid`；改文件≠运行进程已加载；不擅杀非本人进程；在途作业不打断；真实失败/缺失写 e2e 日志，不伪报。
- 当前状态（2026-12-17 00:36）：`v3_cot_pilot_train_rawv1_resume40` 于 00:35:34 DONE rc=0（日志到 opt_step 46/45 lr=0，符合 D16；`_adapter_v3_cot_rawv1_pilot/TRAIN_MANIFEST.json` 已生成）；队列已自动启动 `v3_cot_dev_eval_pilot_rerun`（00:36:04），之后 `v3_calib30_pit_outputs_fast`（timeout 21600）。

### 20.6 「用户经常提到的问题」常驻检查表
- 一次思考→查资料→二次思考→问顾问→三次思考；不懂先问/查，不凭直觉。
- 定义先行：操作定义/分母/必要-充分-充要条件/反例；不妄下断言、不以偏概全、不相关当因果、不把代理当机制、不把未核当已核。
- 旧研究有错分类处置（保留/限定/重算/降级/隔离/撤回），不因一处错全盘否定。
- 结论带范围/n/CI/日期/hash/代码；self_check 不可信；已知坏样本必红；同一量同一函数/唯一生产者；失败/缺失不静默丢。
- 防作弊/脏数据/PIT/泄漏/模板坍塌/context_dirty；人工任务显式提醒；GPU/内存/额度/时间当场读；任何「卡死」先 py-spy；stop_when 优先；版本化/冻结/回滚、改前保全旧件。

## 21. v1.8（2026-12-17 23:5x）定义先行、纠错与「变强且无退化」执行循环
> 本节由批准计划 `~/.claude/plans/rustling-juggling-hopcroft.md` 落实；流程=一次思考→查资料→二次思考→问顾问→最终思考。旧冻结/旧文不删除，冲突以本节+v2.1 裁决为准；尚未核实的标「候选/待核」。

### 21.1 操作定义（不得写成绝对/单调断言）
- **变强（仅限该协议/题集/域）**：固定 open-book 条件、prompt/解码/预算/模型与 tokenizer；在冻结主指标（PGRS 成对盲评，ITT135 固定分母）上，相对冻结基线（base 与上一轮冻结模型；必要时教师参照）的配对效应达到预注册 MDE，且 95% 聚类 bootstrap CI 下界>0、精确检验经多重校正显著，并在独立盲集/验证集复现；同时全部硬护栏过线。**不再写「不断变强/全局变强/全面超越」**；当前仅 pilot 级拟合信号，不构成能力结论。
- **无退化（非劣）**：硬约束=0 PIT 违规/0 编造 EID/工具日期/拒答双面底线；预注册护栏（阶段 schema≥98%、正确拒答非劣 δ、ECE/Brier 差、compute/会计口径、反事实/unknown、抗遗忘/回放、成本/时延）以配对非劣检验（TOST/CI 下界超 −δ）；δ/分母/脚本每轮 pre-register 冻结；任一越界⇒停/回滚。
- **迭代（stop_when，非 done_when）**：每轮一个可证伪假设→预注册→训练→验证→（达标才）blind 确认；多轮校正；连续两轮主效应 CI 跨 0、护栏退化、预算/红线/用户叫停即停。

### 21.2 本轮纠错（D20+，详见缺陷登记册）
1. **D20 现状快照过期**：框架头/§20 的旧计数已落后；运行状态以状态板/e2e 为唯一真相源，框架只保留带时间戳快照；当前：i问财 deep raw 58（clean 40）、WorkBuddy raw/clean 10 全 CANDIDATE_FLAGGED、blind135 schema 270 输出/preflight 57→72、CoT blind 运行中；GPU/队列状态当场读。
2. **D21 指标口径误读**：`json_parse_ok` 只是 `json.loads(ans.strip())` 直接成功（`_mc4_gen_calib_outputs.py`），≠ schema 校验/内容质量；`hit_max_new` 是截断/预算指标，不是成功率；schema 与 CoT 的 NLL 单位不同（66 samples vs 92 steps/5q）不可横比；D17 重叠（stock 5/date 2/pair 0）使 dev NLL 乐观。
3. **D22 口径过度断言**：money_flow 单位=占成交额百分比（`src/data/money_flow.py:3,67,97,380,429`）；westock MainNetFlow 定义官方未公布（用户确认/WorkBuddy 对话）；下游 `resolved_tool_excluded_official_unavailable` 仅排除工具值、保留定义未核 flag；finance_pit 单季度；PE/PB enhanced ledger 仅在 `valuation_baostock_hist` 同日 close=raw 时给 EID，而该表 PIT 可用时点/修订口径尚未独立审计 ⇒ 标候选/待核，不称 PIT 问题已解决。
4. **D23 WorkBuddy 流程**：prompt v1→v2→v2b→v2c（曾硬禁 data_fund_flow，已证明会绕圈）→v2d（允许调用但只 discarded、不用于评分/结论/阻塞 conflicts）；visible trace 必须点开「已完成」→「深度思考」后复制（v2c 66,830 字；v2d 38,148/5段）；采集 `wait_done` 要页面文本含已完成+完整 JSON，不能只看按钮像素；10 条候选待人工复核，未签字不训练。
5. **D24 队列空窗事故**：2026-12-17 08:41→12:59 空窗 4h17m（4 个夜间 job 全成功但无 pending；非 OOM）；规则：GPU 单作业串行，训练 timeout≥86400/生成评测≥21600–86400，`.partial.json` 断点；detached daemon+keeper（仅 GPU 空闲≥120s 且 heartbeat 过期才重启防双 daemon）；**不得用无授权 filler 充数**；无已授权 pending 时须告警/告知用户，不静默空转；未明确同意不建 OS 计划任务。
6. **D16/D17 前置闸**：D16 `mc4_qlora_train.py:554` floor 与 `:694` 收尾导致 367/8 实跑 46 步、末步 lr=0（是否 optimizer.step 执行待核）；D17 train/dev stock/date 重叠；下一轮训练前必须修并加 gate/单测。
7. **评测完整性**：`_v4_freeze_2_0.json` 仍 active=false；30 题只够 pilot/大效应，α 报 CI；blind135 一次性冻结不调参；judge 须先人工双标 α≥0.70 再校准（κ≥0.60、macro-F1≥0.70、acc≥0.75）。

### 21.3 模型迭代执行顺序
- 先 T1 框架/检查脚本纠错 → T2 数据闭环（i问财 58 clean/audit/adapt；WorkBuddy 人工复核；D17 分组 split/去重；12/78/10→4/4/2 池审计；D16 修复）→ T3 错误分桶+人工双标+judge+blind PGRS（不达门槛报未决）→ T4 每轮 pre-register 的单臂训练+护栏矩阵（dev/val 先、blind 后）→ T5 状态板/人工/治理。
- 当前证据边界：schema/CoT pilot dev NLL 下降仅内部拟合信号；preflight `json.loads` 57→72/135 等仅格式/截断；不能据此称变强/无退化。

### 21.4 全来源数据处理统一适用（2026-12-17 23:40 核对，不是只针对 i问财）
> 主框架 §7/§20.3 与 `docs/mc4-deepseek-cot-distill-v2-20261216.md` §2 的 `raw → clean → audit → step_records → buckets → split` 适用于**所有来源**；来源脚本只是 adapter，硬闸/去重/分组 split/坏样本必红/负池双面共用。详细矩阵及实测计数见 `docs/mc4-data-pipeline-sources-20261217.md`，机器可读状态见 `logs/tmp/_mc4/_data_pipeline_status.json`（`scripts/_mc4_data_pipeline_status.py --selftest`）。
- **DeepSeek API content CoT**：`_ds_teacher_clean` 94、`_v2_teacher_clean` 48、旧 `_v3_step_records` 748 旧快照（历史/辅助；仅 PASS 项；隐藏 reasoning 不入训；legacy_qfq 隔离）。
- **i问财 deep 多 horizon**：raw 58（旧 40+12-17 新 18）→ clean/audit **58/58 PASS**（修“唯一确定”语境误报；fast 禁入训）→ `v4_iw_deep_step_records` **665 step_records / 58 题（train 470 步/41 题、dev 195 步/17 题；stock overlap=0；max tokens 2976；S5 prose；规则层候选）**；数值/口径/人工抽检 pending；`人工处理任务\03_i问财58条抽检表.csv`。
- **WorkBuddy 桌面**：raw/clean 10 条全部 `CANDIDATE_FLAGGED`；20 条冲突裁决全 resolved-like（5 条 `resolved_tool_excluded_official_unavailable`，保留 `definition_unresolved_but_tool_excluded` flags）；v2d 允许调用 data_fund_flow 但仅 discarded、不用于评分/结论/冲突；visible trace 必须点开「已完成/深度思考」；人工复核未签字不训练。旧 W1g/W2/W2b context_dirty=1 与 legacy_qfq 隔离。
- **负例/拒答/回放池**：`_v2_teacher_negative` 48、`_v2_cot_negative_v2` 12、`_v3_refusal_pool` 40，仍为候选；按 v2.1 的 12/78/10→4/4/2 子配额审计补足；未校准 judge 不单独生成负例。
- **PIT 校准/验证/盲测题集**：只评测不入训；calib30/val30/blind135 输出与 preflight 已生成（strict/fence/结构错误分桶见 `docs/mc4-preflight-error-buckets-20261217.md`）；人工双标/judge 未做，`_v4_freeze_2_0.json` 仍 active=false；blind135 CoT 生成中。
- **D16/D17 已完成修复落盘**：trainer `plan_opt_steps` ceil+`accum_window_len` 实际末窗归一化（`--selftest-d16` PASS）；v3 schema/CoT `_v3_d1_grouped_split.json` 零 stock/date/pair/record overlap（train 10 records/dev 5；丢弃 10 条 dev 股早期记录，旧 pilot split 保留）。
- 规则：新增/修改任何来源的处理脚本或数据，必须同步 `docs/mc4-data-pipeline-sources-20261217.md` 与状态板；不得只处理最新批次（如只 i问财/只 WorkBuddy）。

