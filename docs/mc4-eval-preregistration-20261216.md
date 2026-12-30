# MC-4 评测预注册（v1.5，2026-12-16，先写尺子再训练）

> 依据：框架 v1.5 §8 + 顾问（DeepSeek research 2026-12-16）+ 文献：ACL2025 *Capture the Key in Reasoning*（关键步骤约 4.7%）；ACL2026 CoT compression；CoTCD；FinNLP2026 / NBER w35247 / FinCutBench 2026（PIT / 参数前视）；ReasonFlux-PRM 2026。
> 本预注册在训练/盲测之前冻结（写入 `_v2_freeze_1_2.json`）；任何改动须新版本号 + 修订历史，⛔ 静默改口径。

## 1. 唯一主指标：PGRS 成对盲评胜率
- **PGRS（PIT-Grounded Reasoning Score）**：同题、同 PIT pack、同学生协议（open-book）下，对学生输出与 baseline 输出做**成对盲评**（去模型身份、随机左右、长度控制），按 5 项各 0–4 分打分：
  1. **证据落地**：每个实质 claim 有 pack ID / 原文支持（无编造、无包外数字）。
  2. **时间有效**：只用 `available_at/pubDate <= as_of` 的事实；盘后公告按次日；未来日期=0。
  3. **计算/会计口径正确**：数值可复算、单位/币种/口径一致（PE/PB/财务）。 
  4. **备选/失效/不确定性**：给出反方证据、失效条件、confidence/data_gap。
  5. **缺数据/越界时校准**：允许 unknown / 拒答 / 降置信；不乱补。
- **主指标** = 成对盲评胜率（win = PGRS_student > PGRS_baseline；tie = 0.5；同时报 ties 与 win/(win+lose)）；与 base（Qwen2.5-7B-Instruct）和 v9（旧 adapter）比较。**JSON schema/权重和/日期字段只作硬闸，⛔ 不进主分**（防格式刷分）。
- **副指标（预注册层级，探索性做 FDR）**：PIT 违规=0；schema pass 非劣−2pp 且 ≥98%；正确拒答非劣−5pp；ECE 差 ≤+0.05；Brier ≤+0.03；step evidence F1；反事实翻转率；缺数据 unknown/abstain；拒答 P/R（should-answer vs should-refuse）；排序一致性 Kendall τ；长度；多样性/复制率；遗忘矩阵；同题-盲题 gap；可解释忠实度（step 删除/证据 ablation 后结论改变）。

## 2. 盲测与分层（防被刷分）
- **时间切分**：train ≤2024-06-30；dev 2024-07-01~2025-06-30；blind ≥2025-07-01（含 2026 跨年，如 2026-04-15/2026-09-15/2026-12-14）。同一 stock-date/memo/session/prompt_sha 不跨 split（split v2 已断言）。
- **股票/模板**：blind 用未见 ticker/行业组合、未见模板/字段顺序/单位（亿元/万元/%）/中英改写；不得使用 WorkBuddy 单窗口 `context_dirty` 数据作盲测或训练。
- **五层各 ≥27（共 ≥135 独立 question-date；可评配对≥107，允许至多 28 题不可评=20.7%）**：
  1. 正常分析题（open-book PIT）。
  2. 改写/未见模板（含单位/字段顺序变化）。
  3. 反事实（翻转一条关键证据/改权重/改会计口径，正确答案必须变化）。
  4. 缺数据/拒答（删关键证据、问 as-of 后事实、pack 外事实、未授权工具 NeoData/智能选股/东方财富妙想）。
  5. 2026 跨年题（open-book PIT 包；禁止 live WebSearch；检查 2026 公告/财报 pubDate）。
- **冻结**：每题 prompt/sha/pack hash 写进 freeze；评测脚本禁止读取训练集；blind 不入调参，只做最终执行。
- **先摸底再扩**：可先用 20–30 独立题做 instrument check（测可评率/长度/截断，不称显著/不称变强），随后按 §3 的 **可评配对 ≥107**（默认抽样 **≥135 独立题 = 5×27**，允许 ≤28 不可评）扩到正式盲测。

## 3. 功效与样本量（预注册计算，v1.5 订正按顾问复核）
- 设主指标为配对胜率（H0: p=0.50 双边 α=0.05, power 0.80）。按二项近似：
  - MDE=0.15（0.65 vs 0.50）⇒ 需 **84.8 → 85 可评配对**；按 20% 名义无效上浮原估算 107，但「盲测总 100 且 5 层各 20」与「≥107 可评配对」**不一致**（订正）：**硬要求是最终可评配对 ≥107**（留余量）；若实测可评率 e（先 20–30 题摸底），抽样总数 = ceil(107 / e)，分层各层 = ceil(n_total/5)。默认预算 e=0.80 ⇒ 总抽样 ≥135 独立题（5 层各 ≥27，5×27=135；107/135=79.85%，允许 ≤28 不可评）。
  - MDE=0.10（0.60 vs 0.50）⇒ 需 ≈194 可评配对（当前不做主判）。
  - 平局/不可评：tie=0.5 并单报 ties；不可评（截断/JSON 硬闸失败/缺 gold）不计入可评分母，但预注册不可评率上限（默认 ≤15%，超过即重测/扩样）；不得事后改样本量。
- 统计：按 stock/date 聚类 bootstrap 95% CI；McNemar（二元）/配对检验；多重比较 Holm/BH；报告效应量与 CI；等效/非劣界：schema −2pp、拒答 −5pp、ECE ≤+0.05、Brier ≤+0.03。PIT/逾期泄漏 **0 容忍硬闸**（不是用统计等效证明无泄漏）。
- judge：两名独立评审双盲（或一名人工+一名校准 LLM-judge）抽检 ≥20×20，**κ≥0.6 是盲评前校准闸**（不达标不上线，只报规则金标）；LLM-judge 需盲化/位置随机/长度控制/与人评校准；report κ。
- format-only baseline：同 schema 但内容为空/打乱作为对照；学生必须在 PGRS 上显著胜 format-only 且不只在 schema gate 上高。
- 预注册停止：主指标 95% CI 下界 ≤0.5 或未达非劣门 ⇒ 不称变强；连续 2 轮增益 <δ/2 且 CI 含 0 ⇒ 软停。

## 4. 评测执行升级（对应 `_mc4_v2_behavior_eval.py`）
- 记录：`hit_max_new=(gen_tokens>=max_new)`、`gen_tokens`、`prompt_sha`、loader/quant 配置、`adapter`、随机种子、温度、是否 open-book、`json_ok` 与内容分分开。
- 生成预算：先小样本测 token 长度（PIT 包 ~2.2k token；如 max_new 3000 仍截断必须标 `hit_max_new` 并排除出内容分/扩预算）。
- 评测 loader：记录与训练 loader 的量化/upcast 差异（4-bit vs fp32 upcast 差 → 只做同 loader 对照）。
- 禁止：live WebSearch、WorkBuddy 单窗口数据、i问财 fast 输出、未来 data_date。
