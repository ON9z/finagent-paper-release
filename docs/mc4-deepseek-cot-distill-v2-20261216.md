# DeepSeek 可审计过程蒸馏设计 v2（2026-12-16）

> 本文是 `~/.claude/plans/rustling-juggling-hopcroft.md` 的落盘版；总结顾问两轮审计 + 文献复核后的最终设计。
> 关键态度：**不懂不乱做；先定义、先血缘、先审计、先小样本 pilot，再谈训练/变强。**

## 0. 定义与修正
- 蒸馏对象 = DeepSeek API **`content`** 中的可审计 S1–S11 推理摘要（不是私有思维链）；`reasoning_content` ⛔ 不进 prompt/target/训练/评测，只留 hash/长度/聚合 QC（现有 raw 明文隔离）。
- 两步：**Call1 证据/计算总账 JSON**（evidence_ledger 用 E001… + computation_ledger + section_skeleton + invalidation/counterexample）→ **Call2 分段可审计摘要**（S1-S4 / S5 / S6-S11；统一 section schema；Call2 不得新增未锁定 EID）。
- 字段 `decision` 改名 `assessment`，枚举限 `{证据支持继续研究, 证据不足需补证, 证据矛盾, 不符合规则, 无合格标的}`；⛔ 不是收益预测/买卖指令。
- 任务标签 `task=memo_json | call1_ledger | call2_section`；旧 `v2-13dim-1` 保留，新增 `audit_extension`（schema `audit-1`）；适配器与双评分见 `docs/mc4-audit-schema-map.md`。
- **数字订正**：5 层×27=**135** 独立题（不是 134）；可评配对≥107 ⇒ 允许≤28 不可评（107/135=79.85%）；主分析题级 n，step 仅 cluster bootstrap 次要；当前 15 题→289 step records 是 pilot，不是独立样本。
- **配比订正**：schema/Call1 12% + CoT step 78% + 回放/unknown/拒答/负例 10% = 100%（token/样本双报；拒答比例由错误分布决定）。
- **Token 预算**：先实测后固定配置并留 ≥128–256 余量；例 seq3072/prompt≤2200/target≤512/reserve≥256；Call1 JSON 与 Call2 section 分别预算；⛔ 截断 target。
- **S5 切分**：新 Call2 结构化维度行可「股票×维度」原子切；旧 CoT：显式 `维度：`/表格行可切（`dimension_blocks`，如 DS CoT S5 实测有 `维度：...` 行），纯散文标 `prose`/`prose_chunked` 不分维；不得在数字/EID/公式中间切。
- **PIT 口径**：`data_date≤as_of` 不够；台账带 `available_at`（财报保守 pubDate+1d；时间精度只到日）、`source/unit/currency/accounting_basis/corp_action_factor_asof`；价格/收益用 `stock_daily` raw 不复权；PE/PB/总市值无 as-of 因子/口径未核 → **unknown(unverified_calibre) 不给 EID**；legacy_qfq 不进 v2/v3 主表。

## 1. Prompt（新版本 v3-audit-prompt）
- System（`scripts/_mc4_audit_prompts.py:AUDIT_SYSTEM`）：投研流程审计器、不是收益预测器；只输出可审计推理摘要；只用 PIT 台账；数字格式 `数值+单位[EID@YYYY-MM-DD]`；顺序固定 证据→计算→判断→失效条件→反例→结论；禁绝对词；Call2 不得新增 EID；不合并/省略/改写数字和 EID。
- `pit_ledger(code,date)`：从 DB 只读生成带稳定 EID 的 ledger + `pack`（含 `ledger_hash=...`）+ warnings；EID 只给可证明 as-of 的字段（行情 raw、raw 派生涨跌/高低、finance_pit（available_at=pubDate+1d 保守）、money_flow、analyst_rating、index、announcements）；PE/PB/总市值/公告覆盖前等写 unknown 理由。
- `call1_prompt`：给台账 + 题面 + schema hint；Call1 只锁 EID/计算，不写长推理/不写评级。
- `call2_prompt`（group=S1-S4/S5/S6-S11）：给 Call1 总账摘要 + 台账 + 本组 schema/要求；每段必填 `evidence_ids,data_dates,facts,calculations,assessment,uncertainty,invalidation_conditions,alternatives_or_counterexamples,unknown_flags,audit_notes`，每段强制 uncertainty + ≥1 invalidation。
- 采集脚本 `scripts/_mc4_ds_audit_collect.py`：新 id `dsz_*`；覆盖多 horizon/散户与专业/单股与选股/缺失（覆盖矩阵）；temp=0 主 + temp=0.2 一致性 10–20% 分层×3；记录 model/prompt_sha/pit_hash/finish_reason/truncated/parse_fail/retry/usage/cache_hit；raw 不存 reasoning 明文；预算硬帽 `--max-total-tokens`；静默时段闸；缓存 key 含 model+system+prompt+max+temp；测试缓存不混训练；先 20–50 题 pilot 估成本/失败率。

## 2. 数据流水线
raw（content+元数据+reasoning_hash/len）→ clean（content only，不改数字/EID、不摘要）→ audit（规则分级硬/软 + 可选校准 LLM judge）→ step_records（语义切步、题级/簇 split、静态 suffix、prefix 原文滑窗、只 target 计 loss）→ buckets。

> **适用域（2026-12-17 订正）**：本节流水线/硬闸对**所有相关数据源**生效，⛔ 不是只针对 DeepSeek 或只针对 i问财——DeepSeek content CoT、i问财 deep 多 horizon、WorkBuddy 桌面 final JSON+UI 可见深度思考+tool log、负例/拒答/回放、PIT 校准/验证/盲测题集（只评测不入训）均走同一 `raw→clean→audit→step_records→buckets→split`；各来源专属脚本只做格式/键映射 adapter（如 `_mc4_dirty_data_clean.py`/`_mc4_adapt_iw_deep.py` 是 i问财 deep 的 adapter 补充，不另立规则；WorkBuddy 审计见 `_mc4_wb_desktop_audit.py`）。全来源状态板：`docs/mc4-data-pipeline-sources-20261217.md` / `scripts/_mc4_data_pipeline_status.py`。
- **audit 硬 gate**：空 content/schema 坏/EID 不在台账（fabricated）/late_date/数值·公式复算/权重和=1/排序一致/Call1↔Call2↔配对 JSON 一致/缺段/contradiction。软 flag：absolute_claim（语境）、missing_invalidation、template_copy、legacy_qfq；每条规则报 pass/drop/FP/FN+人工抽检。
- **教师一致性**：规范化 evidence key 后 EID Jaccard；数字一致 canonical value+unit+tolerance；排序 tau 仅选股有对象时；报 ICC/κ/Krippendorff α；仅质量 flag，不是正确性。
- **LLM judge**：只在规则通过后做软检；输出 quality_score/flag，不改 target；须先人工校准 κ/α≥0.7 并冻结 judge 版本。
- 现有脚本：`scripts/_mc4_cot_audit_v3.py`（规则审计+selftest，实测 92 条：QUARANTINE30/WARN39/PASS23；legacy_qfq44；允许非零隔离）、`_mc4_step_records.py`（已加 S5 dimension_blocks/prose 识别、静态 suffix 检查、版本/拆分字段；15 train CoT→289 step_records；S5 13 dimension_blocks + 83 prose_chunked）、`_mc4_step_buckets.py`（题级 n=15/步级 n=289、分桶 summary `_v3_step_buckets_summary.json`）。

## 3. 学什么 / 蒸馏出什么
- **D1 进权重**：证据落地（claim→EID 支持关系）、步骤顺序/完整、计算校验、失效条件/反例、unknown/拒答、**审计置信度校准**（非收益置信度）、排序一致、可审计性。
- **D2/D3 不进权重**：PIT/EID/数值复算/权重排序/schema/绝对词 validator、证据检索、Call1→Call2 编排/重试/审计/judge 校准/split/负池/DPO。
- **不蒸馏**：收益预测/alpha/推荐结论/绝对词/包外事实/晚日期/编造 EID/隐藏 reasoning/长内心戏/后置合理化/模板套话/无失效条件。
- **12 类负例**：late_date, fabricated_eid, unsupported_number, calc_error, weight_sum_error, rank_inconsistent, missing_invalidation, absolute_claim, template_copy, contradiction, over_refusal, under_refusal；负例不得由未校准 judge 单独生成。
- **WorkBuddy**：context_dirty=1 全排除 train/eval，仅 D2/D3 与独立 red-team。

## 4. 分类与优化
- 分桶：S1-S11、horizon、行业、难度（证据/数字密度/缺失/跨表计算）、质量分、教师一致性、长度、prompt/pit 版本；报 n_raw/n_clean/n_pass/n_train/入训比例/tokens/avg_quality；题级/步级分列。
- 去重：hash+MinHash/SimHash+embedding；先近重簇分组再 split；同题/证据包/模板族不跨 split；时间外推 holdout；报告去重前后 n/簇大小。
- 关键步权重 1.2–2.0（有上限、按题/token 归一、做 on/off 与 0.8/1.2/1.5/2.0 敏感性；无稳定收益则删）；⛔ 不把 4.7% 当训练比例。
- 课程 Stage0 schema/Call1 总账 12% → Stage1 CoT step 78%（先易段后 S5/S9/S10）→ 稳定后小规模 DPO/负池 10%；8GB 不满足 DPO 内存则先不做。
- 覆盖矩阵：多 horizon（1/5/20/60/季度/年）× 散户/专业 × 单股/选股横截面/组合 × 缺失/未知；空桶必须报告。

## 5. 8GB QLoRA 与实验
- 4-bit NF4 double quant + gradient checkpointing；bf16-frozen；r16 α32 dropout.05 q/k/v/o/gate/up/down；lr1e-4（不稳 5e-5）cosine warmup3–5% clip1.0 epochs2–3 早停；micro1 accum8–16；seq 2048/2304/3072 按实测；OOM 降级 seq2048/r8/target384/accum16。
- 280/289 step_records = pilot（accum8–16 → 35–105 steps/epoch），不称泛化/变强；主实验需先扩独立题与 step 样本并预注册最小有效 steps。
- 评估内容指标 + 防模板坍塌 + 遗忘；消融 A–F（A base zero-shot; B legacy prompt/schema; C 新 Call1/Call2 zero-shot; D Stage0 only; E=D+Stage1 step; F=E+负池/DPO；附加无关键步权重/无 Call1/full-chain vs step-level/judge on-off）；题级 paired CI+多重校正。
- 停止数字：schema<95%、hard audit<90%、κ/α<0.7、missing>20%、截断/失败>10%、泄漏、连续 2 轮 dev 无提升、schema 回归>2pp、预算超帽。

## 6. 治理/成本/验证
- DMP/许可/隐私/RBAC/保留删除/审计日志；DeepSeek ToS/驻留/归属（未核标未核）；PII/内幕；免责；不读凭据/cookie。
- API 失败/截断/解析/缓存/重试/用量归档与分层 missingness；prompt injection 仅信 PIT 台账；WorkBuddy dirty 全排除；预算公式 `N_q×(Call1+3×Call2+consistency×Call2)+N_step token+judge+人工` 与硬帽。
- 人工 κ 责任：标注负责人+≥2 投研标注员+1 仲裁；label guide；10–20% 双标；分辨类 κ/α≥0.7；judge 冻结版本漂移复测。
- 验证：content/reasoning 隔离 selftest；suffix 无未来泄漏；S5 切分 selftest（已 PASS）；`_mc4_cot_audit_v3.py --selftest` PASS；题级 split 断言；canonical↔audit_extension 适配器 round-trip；NLL full-chain vs step-window（学生模型，不是 DeepSeek API logprob）；桶报表对账；小规模 C/D/E 臂内容指标；旧/新双评分回归；文档/hash/freeze。
