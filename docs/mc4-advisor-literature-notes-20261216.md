# S2 顾问与资料记录（2026-12-16）

> 目的：为 S1 的 open questions 取得外部/独立校验。**顾问和文献都只是一类证据，不是裁判**；本文件只记录答复/检索、分歧与未决，不直接改框架。
> 时间：2026-12-16 13:40–13:47（本地）；静默时段规则：工作日 14:00 后不再发计费 API，后续检索另排谷时。未打印任何 key 值（key_len=35）。

## 1. 顾问调用元数据
| 轮次 | 时间 | 脚本 | 模型/接口 | 输出 | 备注 |
|---|---|---|---|---|---|
| 1a | 13:40 | `_ask_advisor.py --domain research` | `deepseek-v4-flash` @ api.deepseek.com | 未落盘（`finish=length` 截断，exit 2） | 首答被 max_tokens=12000 截断；不作为结论 |
| 1b | 13:42–13:44 | 同上，max_tokens=30000 | 同上 | `docs/mc4-advisor-round1-20261216.md` | 落盘；提问 `docs/mc4-advisor-question-round1-20261216.md` |
| 2 | 13:45 | 同上，max_tokens=16000 | 同上 | `docs/mc4-advisor-round2-20261216.md` | 对抗性审稿；提问 `docs/mc4-advisor-question-round2-20261216.md` |
- ⚠ 脚本未返回/未打印 `system_fingerprint` → **fingerprint 未记录（N）**；模型名称为脚本路由值，后端是否漂移未核。
- 顾问自述只依据给出的文本判断；多处结论含「现信息不足/未核」，已原样保留，不把顾问当事实裁判。

## 2. 第 1 轮顾问要点（原文见 `docs/mc4-advisor-round1-20261216.md`）
1. **算术/缺失**：`107/135=79.26%`（非 79.85%，后者是 107/134）；`28/135=20.74%`；15% 硬上限与允许 28 不可评不能同时成立（若无阶段区分）。20% 缺失应除 0.8：84.8/0.8≈106→107（注：按脚本未四舍五入 n=84.8130 → /0.8=106.016 → ceil 107；用四舍五入 84.8 得 106，须在预注册写清公式/取整）。
2. **阈值**：κ 0.6 vs 0.7、schema 98/99/95%、格式错误 1% vs 2% 若指同阶段同指标是真冲突；若分阶段（数据准入/评测/停训/标注）可并存，但必须写阶段/分母/动作。
3. **PIT**：同一合同写「注明前复权」与「raw close + as-of 因子」冲突；前复权可能含未来公司行为；不能证明 as-of 则隔离（第 2 轮对此加了条件）。
4. **契约**：canonical conclusion/rating 与 audit assessment 可能是输出层/审计层，但映射+适配器+双评分不等于等价；未回归前降级为未验证对齐。
5. **配比**：若两套都是最终训练批次配比则条件矛盾；若一套是候选池/采样前、另一套是最终下采样批次则可能并存，但原文本未写阶段/分母。
6. **版本/计数**：框架「当前 v2_d1_raw 70/5 memo」与磁盘 manifest 15 records/200 samples 不能同时作「当前」；records/samples/questions/steps 单位不同不可互抵；需冻结路径/hash/时间戳重列。
7. **旧解剖 pilot**：R1–R4 是 n=10 旧模型；strict JSON 5/10 与 answer-only 5/10 相等，不能证明 strict JSON 相对 answer-only 更差，只能作假设；NO_INSTRUMENT 不能做层/头解释。
8. **NLL**：full-vs-step NLL<0.05 是弱诊断；不是全链等价/下游能力的充分条件，一般也非必要；n=20 需配对 CI/分布。
9. **迁移判据**：`iff f(载荷,预算,时间)` 中 f 未定义/变量不可测/未证必要充分，不能叫 iff；「行数≡步数」错（token 数/packing/batch/seq/epoch/schedule 都会破坏等价）。
10. **范围**：能力矩阵「通用推理不管」与当前审计 S1–S11 CoT 可能因版本/目标不同并存，但需写清哪个版本/能力域；format 饱和只说明该集合/模板饱和，不证明鲁棒。
11. **判据**：EID 存在只是可追溯必要项，不是落地充分条件；教师一致是共错风险/质量信号，不是正确性；schema 通过只是可解析硬闸；PGRS 需构念效度/评分者信度。
12. **步数**：367 micro / grad_accum 8 = 45.875；drop_last→45，收尾累积可能 46；须写清 micro/opt step、有效 batch、packing、epoch；pilot 不作能力结论（这一条顾问按你给的信息提示核对，当前日志确为 45 opt steps）。

### 第 1 轮建议的逻辑类型（待 S3 再定义）
- **变强**：范围受限经验命题；预注册协议/分布/预算下主终点过 MDE 且 CI 支持优越 → 对「该协议下变强」是操作充分判据，不是全局 iff。
- **超越老师**：同题/同提示/工具/解码/预算/ITT 下学生−教师主指标 CI>0 → 对「该协议下优于老师」是操作定义/充分证据，不是总体能力超越充要。
- **教师可达性**：存在合规配置在预注册搜索空间/预算内达到 teacher−δ → 存在可达的充分证据；找不到不是不可达的充分证据；稳定可达用分位数/CI。
- **证据落地**：完整条件 = EID 可解析到权威原始来源 + 可核 span/hash + as-of 合法 + 语义支持 + 未被更强证据否定；EID 存在仅必要。
- **NLL 代理**：固定语料/tokenization 下的分布接近度弱诊断；非必要/非充分（除严格定义全链等价为同分布时另说）。
- **不退化**：护栏指标非劣+硬约束不越线是发布闸门式的操作充分条件；不是整体提升必要条件。
- **校准**：按预注册分组同时报 reliability/ECE(分箱+CI)/Brier/LogLoss/条件校准；低 ECE 对 OOD/条件校准不充分。

## 3. 第 2 轮顾问要点（对抗性审稿；原文见 `docs/mc4-advisor-round2-20261216.md`）
**第 1 轮自身也有过度断言，已记下：**
1. **「PIT 前复权只能作 display」过绝对**：用仅含 `known_at≤t`、`effective_at≤t` 的公司行动事件构建的 as-of 总回报指数，或原始价+as-of 因子可作特征；最小证据包括事件级表（公告/生效时间/版本）、可重放 as-of 快照、前缀不变性测试、训练/服务同公式、除权/停牌/退市/时区/重述规则。证明不了 known_at 时隔离是保守默认，不是逻辑必然。
2. **15% 与 28 不可评的冲突是条件性的**：只当同分母同阶段且 15% 覆盖同一类不可评时成立；若 15% 指别类/别阶段则可能不互斥（当前文本信息不足，S3 要明确阶段/分母）。
3. **「教师一致不是质量」改为「不单独证明构念效度」**：若研究目标就是蒸馏保真度，一致率可作主指标或必要证据之一，但不能替代目标能力/校准/人工质量。
4. **「无 as-of 因子则隔离」是风控规则，不是逻辑必然**：若有事件时间戳不可变/前缀不变性证据可不隔离。
5. **严格 JSON 复现实验**：三臂 A=自然语言/仅答案、B=严格 JSON 仅承载同答案、C=严格 JSON 且允许/要求推理字段（或 JSON 外草稿）；另分离 grammar-constrained decoding 与 prompt-only；同题/同模型/tokenizer/template、随机臂序、答案语义/键名中性/数值/舍入/单位/few-shot 一致；ITT 主分析（解析失败/截断/拒答/超时按失败），per-protocol 次要；不做语义修复，最多一次性确定性语法修复并作敏感性；同 token/计算/重试上限；预先定最小效应与样本量；20–30 对只够暴露工程问题，30–50 对仅粗估方差，不能替代功效；确认 n 由 pilot 的 s_d/Δ 或 discordant 率算；n 未核。
6. **训练动力学最易误读为实现变化**：loss 归约（sum/sum vs mean-of-means）、padding/ignore/loss mask 覆盖、tokenizer；有效 batch、变长/packing 后每步监督 token、按 step 还是 token 走 LR schedule、warmup、grad clip、优化器精度；seq3072 截断率/packing 边界/位置 id/丢弃/重复/每 epoch 监督 token；LoRA rank/alpha/scale/目标模块/dropout/bias/dtype/merge、NF4/bf16/double quant、冻结是否真冻结、训练-推理量化一致；bf16 CE 上采样、溢出、dropout、确定性 kernel、last/best ckpt 选择、dev/test 隔离。最小 manifest 字段与按步记录（LR/grad norm/监督 token/截断跳过/loss 分子分母）。
7. **最易漏且直接翻转结论的 5 项**：非时间性污染/泄漏；提示/工具/API 合约及版本漂移；解码/终止/评分合约；人工标注/金标治理；服务化公平与许可。
8. **处置表纠正**：隔离不等于撤回；撤回需精确定位具体主张/版本、可复核致命错误证据/关键原始物不可得说明、独立复算失败排除替代解释、实质性而非笔误、限定/重算/更正均不足、原作者/团队回应与仲裁；**暂时核不了只能隔离，不能撤回**。
9. **三个易偷换口径坑**：换分母/删失败样本（用 ITT 固定分母堵住）；给一方更多预算/重试/挑最好种子或 ckpt（同快照/工具/token/重试/选择规则堵住）；事后移动阈值/终点（看结果前锁定并 hash）。
10. **顾问不确定项**：比例总体/分母/阶段、版本/种子/提示/工具/解码/重试/ckpt 规则、R1–R4 题数/题型/schema/评分、教师模型/预算/输出/PGRS 信效度/人工金标、公司行动 known_at/许可/PII/标注一致性/独立重跑证据——均未核。

## 4. 三次思考记录
- **第 1 次（我的初始理解）**：旧框架有不少互相矛盾的阈值/数字；应先统一并重写框架。
- **资料/复算后修正**：`107/135=79.26%` 是直接算术；但 `84.813/0.8=106.016→ceil 107`；15%/20.7% 是否冲突取决于阶段/分母；旧 R1–R4/70 格/马拉松读数多数是旧模型/旧快照，不能直接判错，也不能直接继承。
- **问顾问后第 2 次修正**：第 1 轮顾问也有过度断言（PIT display 绝对化、15% 冲突无条件化、教师一致全盘否定）；第 2 轮明确隔离≠撤回、条件要标阶段/分母/逻辑类型。**改为：先做条件表与版本链，不先改阈值/判据；把顾问意见也标证据来源与未决。**
- **第 3 次（当前定稿状态）**：进入 S3 前，只保留「可复算 E0」与「条件性候选」两类；不把顾问当裁判；待 S3 定义与 S2 资料补齐后再决定改哪些文档。

## 5. 文献检索记录（`logs/tmp/_ds_search.py`，未用 wigolo；条目标题/摘要为检索条目，⚠ 未读全文）
| 查询词 | 命中（示例） | 与本题关系（谨慎） |
|---|---|---|
| `LLM judge human calibration Cohen kappa reliability evaluation` | 1) *Reliability without Validity: ... LLM-as-a-Judge ...*（Zenodo 23988547, 2026-11-05）；2) *LLM-as-Judge Item-Level Blinded Scoring and Inter-Rater Reliability*（Zenodo 21323822, 2026-07） | 摘要称 exact-match agreement 校正 chance 后常高估判别力；支持「judge 需 chance-corrected 校准、不能只看精确一致」，但未读全文，具体阈值不能抄 |
| `JSON format constraint reasoning performance chain of thought language model` | 1) *The Schema Tax Is a Schema Design Tax*（Zenodo 23755087）；2) *Structure Tax: How Structured Output affects LLMs Performance*（ACL 2026 AACL long.209 / arXiv 2610.12056）；3) *Constrained Decoding: Harmful or Beneficial?*（arXiv 2610.35328） | 摘要称格式税取决于 schema 设计/字段顺序（reasoning-first 可匹配/超过自由文本，answer-first 在小模型降幅大）；支持把「严格 JSON」拆成格式/字段序/推理空间/约束解码多个因子；未读全文，不能直接当本模型结论 |
| `teacher student knowledge distillation reachability upper bound student capacity` | 1) *Towards the Law of Capacity Gap in Distilling Language Models*（ACL 2025 long.1097）；2) *Train What You Deploy: Closing the MLP Reachability Gap...*（arXiv 2609.02006）；3) *Teacher Distillation Limits in RL...*（Zenodo 21469770） | 摘要涉及 capacity gap / 可达自由度 / 容量限制；支持把教师可达性/学生容量作为分层变量，不支持「教师 0 ⇒ 学生永远 0」的无条件断言；未读全文 |
| `intention to treat missing outcomes paired trial sample size attrition pre-registration` | 多篇临床试验方法（含 ITT/per-protocol 固定分析集、缺失/脱落讨论） | 支持预注册 ITT/PP 分母与分析集；具体样本量公式仍需按配对二值/连续指标单独确认；未读全文 |

## 6. 分歧/未决（不得悄悄消解）
1. 顾问第 1 轮 vs 第 2 轮：PIT 前复权「只能 display」vs「有 as-of 事件合同可作特征」；以第 2 轮条件化处理，待 S3 定义最小证据包。
2. 15% vs 20.7%：需先查清各自阶段/分母（读预注册上下文与脚本），再决定是重算还是限定。
3. 教师一致：是「质量信号」还是「若目标为保真度可作主指标」——取决于构念定义，S3 定。
4. 迁移判据：旧 iff 已被顾问指出过强；改写成操作命题还是直接弃用，等 S3/S4 讨论并找反例。
5. `deepseek-v4-flash` 名称/fingerprint 未核；顾问输出只作参考，不当作可复现实验记录。
6. 文献只检索到摘要/条目，未读全文；在 S3/S5 引用时只能标「检索条目，未核全文」，不能作数量结论。
