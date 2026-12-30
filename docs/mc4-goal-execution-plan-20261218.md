# /goal 执行计划与队列（2026-12-18，内容能力优先）

## 目标重述
- 金融领域提高：训练/蒸馏模型的**分析、预测、判断能力**；不再把 JSON 格式/长 rubric/格式合法率当主目标。
- 主任务（当前选定）：**历史风险事件预测/判断**——给定 as_of 可见的 PIT 财务摘要 + 历史风险公告统计，判断未来 180 天内是否出现重大风险事件（立案调查 / 行政处罚或监管措施 / 风险警示或退市 / 审计意见异常），给出风险等级与依据。
- 标签客观：CNINFO 历史公告标题事件；特征只用 `pubDate≤as_of` 的 `finance_pit` 与 `event_date<as_of` 的公告；未来事件仅作标签。
- 成功判据（内容）：时间外 test 上的 PR-AUC/ROC-AUC/Recall@FPR 1%/5%、证据/理由可核率；相对强基线（规则+SQL、XGBoost/Logistic、DeepSeek、base Qwen）有可检测增量；护栏不退化；未过闸不宣称超越。

## 队列/依赖与调度理由
| 优先级 | 任务 | 资源 | 依赖 | 预期收益/理由 |
|---|---|---|---|---|
| P0 | CNINFO 历史公告采集（运行中；2018–2026 严格风险关键词） | CPU/网络 | 无 | 补齐 2.16 历史正例/多年时间切分；当时最大阻塞是历史不足 |
| P0 | 事件标签聚合 + 人工抽检（30–50条） | CPU | 采集完成 | 校验规则误报/重复；保证训练标签不是噪声 |
| P1 | `(stock, as_of)` 面板构建（finance_pit PIT 特征 + 未来事件标签） | CPU/DB | P0 | 生成可训练/可评测的客观样本 |
| P1 | 规则+SQL / Logistic / XGBoost 强基线（时间切分 train≤2022/calib2023/test2024-25） | CPU | P1 | 先量 headroom，防止无信号硬训；提供强对照 |
| P2 | LLM prompts + DeepSeek 老师基线（小样先 50–300） | API（谷时） | P1 | 量教师是否有分析/预测增量；决定蒸馏目标 |
| P2 | base Qwen2.5-7B 内容基线 | GPU 单作业 | P1 | 量本地学生基线；同 prompt/同解码对照 |
| P3 | QLoRA 单变量训练（label/teacher 目标；seq≤1536；D16 修复；断点） | GPU 单作业 | P1/P2 | 训练分析预测能力；若前序基线无 headroom 则按 stop_when 不硬训 |
| P3 | 时间外 test 生成评测（规则解析风险等级；不考格式） | GPU/CPU | P3 | 与基线同尺比较；记录 PR-AUC/Recall/校准 |
| P4 | 惰性/护栏回归 + 记录 | CPU/GPU | P3 | 防退化；保留失败/回滚记录 |
| P1(并行) | Track B 许愿式编程：全 12 题 DeepSeek 基线 + base Qwen 基线 | API/CPU/短 GPU | `research/vibe_coding` 已建 | 继续新研究方向；不占金融 GPU 训练窗口，先 API/CPU |

## 优先级/抢占/断点规则
- GPU 单作业；训练作业一旦开始不被评测抢占；网络/CPU 采集可与 GPU 并行；内存不足时先停 CPU 浏览器任务，不杀训练。
- 任何长作业需 `.partial`/checkpoint；`mc4_qlora_train.py` timeout≥86400；失败快速停并记录原因。
- 队列无已授权 pending 时 GPU 空转并告警；不跑 filler；不建 OS 计划任务。
- 每轮记录假设→数据版本→命令→结果路径→指标→结论/失败原因→补救/部署（见 docs/mc4-goal-state-snapshot-20261218.md 与 e2e）。

## 生命周期维度（对应 /goal §五，当前执行落点）
- 设计：目标=风险事件分析预测（非格式）；能力矩阵=分析/预测/判断；红队/停止见闸。
- 蒸馏：老师候选=DeepSeek（API 谷时）；先量老师时间外 AUC/Recall，再决定是否蒸馏；数据筛选/去重/标签审计。
- 结构/语料/对齐：Qwen2.5-7B 4bit NF4，文本内容目标（短），seq≤1536；只训内容，不做格式；PIT/时间零泄漏。
- 推理/解码/评测：greedy、同 prompt/预算；解析风险等级；时间外 test；PR-AUC/ROC-AUC/Recall@FPR/ECE/Brier。
- 上下文/记忆：输入限于 PIT 财务摘要+历史事件统计；不使用未来公告/未来报表。
- 量化/压缩/部署：训练与评测同 4bit loader；评测记录 base/adapter 同 loader；后续再谈 merge/量化对照。
- 持续学习/抗遗忘：若训练，保留旧能力护栏小矩阵与回滚；不覆盖 base/旧 adapter。
- 多模态/安全/服务/版本/硬件：本轮文本；护栏含未来数据/泄漏检查；记录 manifest/seed/hash；8GB 单卡。
