# DeepSeek 咨询（2026-10-13 · 第 68 轮）：(甲)到期后下一杠杆 —— (丙)外置验器 vs 锁v3（喂全·含校准文献）

> ⚠ 触发：即将更新【下一杠杆裁决/设计】。
> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> ⭐ MC-4 第 68 轮。只问一件：**rank 消融(甲)到期后，下一杠杆取哪条 —— (丙) 外置小验器/路由器，还是【锁 v3】，还是别的？** 请逐条裁，⛔ 别顺着我。
> 
> 【A. 在册已闭轴（⛔ 别再提；逐条给过出处）】
> · 数据侧 tool_call 剂量-反应 = 闭：尺伪影(census f5·cf5/6 缺契约句) · iwencai 线索-语义冲突两修法皆封(f12) · 造冲突消解样=闭(round-60 自推翻 round-59)。
> · ⭐ cl_tsign **面形轴 = 闭**（在册·我本轮②复核过）：eval=**符号面** / 训练=**散文面**(44 条全散文·符号 **0**)；跨面迁移 = **尺子设计**(`evals/_gen_mc4_corpus_v2.py:5`)；
>   受控 A/B 门败 **两面全败** ⇒ 非 OOD/面形产物；cl_tsign = **非遗忘**(base 亦败 ⇒ replay 治不了) ⇒ ⛔ 别再提「改靶/面形/措辞」。
> · ⭐ 「12 真缺口」**逐条精确** == (base败 ∧ arm 4seed败 ∧ ctrl 4seed败)(三方皆败) ⇒ ⛔ 无少算（我本轮②复核过；cf7 稳定失败实测 15 里多出的 3 条 = arm 回归·base✓）。
> · 同分布加样无通道(§30)。容量(=teacher 自解)被指污染(census f14)。提示轴=闭(round-64)。
> · 7B 支2(teacher→3B 蒸馏)停：7B 在 held-out cl_tsign 仅 14/60=23% ≪ 90% 门。
> · 放大臂 STOP 已裁：其 STOP 由【4 类等权 macro·两类恒定 100% ⇒ 硬类增益被 ~4× 压缩】的低功效驱动；⛔ 但【不能】据此翻判决(改尺=事后挑口径·round-67 C2)。
> 
> 【B. 本轮新证据（可核）】
> · r64(rank=64) 4-seed 终审：4-seed 终审(cf5/6/7·n=4): Δ per ruler = cf5 −7.75[4,−13,−6,−16] / cf6 −7.75[3,−14,−5,−15] / cf7 −12.25[−8,−10,−13,−18] · pooled −3.21pp ⇒ rank64【净亏·非增益】。12 缺口 cf7 逐 seed r64 新解=5/2/2/1(均 2.5<4 ⇒ 证伪腿成立) · 并集=6(≥4 ⇒ 不证伪) ⇒ 口径依赖。cf7 族净: 墙族 −2 · news族 −17。真正分量: to_0005 3/4 · to_0039 3/4(读表/复制)。
>   —— 我另做了【族分解】(interim 2/4 seed·cf7)：r64 失分跨 seed 一致(news_cat/cl_sentiment/index_name_days 两 seed 皆负)；
>   得分多为单-seed(仅 index_name 两 seed +1)。
>   ⭐ 缺口腿【口径依赖】(3 见盘 seed 只读实测)：per-seed 新解 = 5/2/2(均 3.0 <4 ⇒ round-64 证伪腿成立)；
>   并集 = 6(≥4 ⇒ 不证伪)。⇒ (甲) 是否证伪**取决于口径**，⛔ 我不挑口径(并集读法=事后挑口径)。
>   ⭐ rank=64 不是「空」是「**交易**」：`to_0039` **3/3 seed 稳定真解**(r16 全错「期望 399005 实得 000905」近名混淆；r64 全对=会读对照表并复制)、`to_0005` 2/3；余 4 条仅 s11。
>   ⇒ 「rank 不入墙」偏强；正确表述=「r64 换到几道 tool_call 墙题(读表/复制)，却在 classify 与其余 tool_call 上净亏到 Δmacro<0」。
> · (甲) 绑定诊断 diag：(甲) 绑定诊断 6 组合 (23 题 = 11 cl_tsign + 12 cl_ma · **拟合门禁·n 小·仅现象·⛔非提分**)。真规则(cl_tsign) = |t|<1 ⇒「中性」；否则 te_ex>0⇒「看多」/te_ex<0⇒「看空」(=两步: 门(t) → sign(te))。【cl_tsign 跟随哪条特征】格式 ok/sign(t)/sign(te)/AND(sign t,sign te)/门命中: r16base 7/8/7/10/1-4 · r16v1 6/8/6/10/0-4 · r16v2 8/5/10/7/1-4 · r64base 7/5/11/7/0-4 · r64v1 4/6/4/8/0-4 · r64v2 7/5/11/7/0-4。⇒ ① **两臂绑不同特征**: r16≈AND(两条符号取交)(10/11); r64=**sign(te) 单特征**(11/11)且弃 sign(t)(5/11)。② **两臂皆不跟 |t|<1 中性门**(0–1/4) ⇒ 真规则是【两步】; r64 学到第 2 步(sign(te) 满)漏第 1 步(门); r16 两步皆不清(学成 AND 的错组合 ⇒ ok 也停在 7/11)。③ v1(规则/数据重排) 重创 r64(ok 7→4)·轻创 r16(7→6); v2(显式[规则]/[数据]标记) r16 ok 7→8·sign(te)→10/11·r64 不变 ⇒ 重排/标记**不能稳健改绑**。④ cl_ma 近饱和(两臂 base 11/12)·干预无显著移动。
>   —— round-65 逐字：若 r16 在 v1/v2 下【仍】只跟随 AND(signs)、r64【仍】只跟随 sign(te_ex) ⇒ 「模板/注意力绑定」假说被证伪 ⇒ (甲)到期。
> · ⭐ 文献输入(已 fetch 全文)：arXiv 2609.00949v2 *Calibration is the Bottleneck*。
>   四类动作空间 tool_call/ask/refuse/confirm；把失败正交分解为【动作类误校准】vs【执行失败】；GAR≤Acc，Acc>GAR ⇒ grader 掩盖误校准。
>   ① 校准【可被 context-only 扰动重塑】但【异质】：同 scenario 同扰动令不同家族准确率【反向】动(+11.5 vs −21.0pp)。
>   ② 干预：SRI/CRI；机制结论 = **retry 提 GAR 但轨迹准确率几乎全家族变差；bypass 不改 emission 却保住/提升准确率**。
>   ⭐ 但**我实测了 (丙) 的天花板**（先量后判·准则01）：cl_tsign 上把【题面逐字规则】当 oracle 应用 ⇒ 命中 **11/11**、模型 7/11
>   ⇒ **规则可完全从题面算出** ⇒ **(丙) 在【规则型】墙族 = 任务简化**（规则引擎重算答案），⛔ 非能力增益；
>   【语义型】墙族(iwencai 线索冲突)则**无确定性规则可外置** ⇒ (丙) 无力。⇒ 该文 bypass 映射**不成立**(它定「何时行动」，本案要定「答案是什么」)。
>   ⭐ 12 缺口逐题分类(细读题面·已订正)：**6 规则可算**(cl_0065/67/71=cl_tsign 逐字规则 · to_0039=题面给对照表 · to_0005=引号内关键词逐字+契约句 · to_0060=引号内串逐字) /
>   **6 语义**(cl_0015 域归类 · to_0030–0034 问财vs新闻线索冲突 ×5) ⇒ **(丙) 合法天花板 ≈ 0**（规则题=替模型答题=任务简化；语义题=无确定性规则可外置）。
> · ⭐ 文献输入②(已 fetch 全文·content_verified)：arXiv **2605.02028v2** *Language models fail at extended rule following*。
>   126 模型变体做「数长串」；全部在【模型相关·语法敏感】阈上**骤败**；⭐ 失败在【增大模型/增推理算力/外置工具】下**都持续**；
>   机制=模型用**有限内部状态【模仿】规则**、耗尽即败。⇒ 与我方**逐项同向**：容量=null(§31) · 提示面=null(判决3) · 外置工具=(丙)无力。
>   ⚠ **边界**：该文「extended」= **长链多步**，我方 cl_tsign = **单步**门 ⇒ 机制可映射、**强度不可搬**；⛔ 不据此说「需换架构」。
>   ⚠ 另一件 **2505.24850v2**(*Harnessing Negative Signals*)：标准做法**丢弃错误推理轨迹**是浪费 ⇒ 若走 (乙) 不能只喂正确轨迹。
>   ⇒ 这两件把**三轴已封**再独立加固一次，并把**唯一未直接测**的线指向 **(乙) 权重级训练**。
> · ⭐⭐ **文献输入③（本轮 fetch·content_verified·3 篇·直命 (乙) 的【形状】）**：
>   · **2512.17053v3** *KD with Structured Chain-of-Thought for Text-to-SQL*（同型任务：结构化输出 SLM 蒸馏）：
>     SLM 从大 LLM 蒸馏时，用【非结构化 CoT】=「inherently ambiguous」；改喂【结构化推理】(以 query execution plan 为 blueprint)
>     ⇒ **+8.1% 绝对** vs 非结构化 CoT 基线，增益主因 =【语法错误下降】。
>     ⇒ 对 (乙) 的**设计精化**：**轨迹应是【结构化蓝图】(字段/规则→判定)，⛔ 不是自由散文**（我方即结构化输出任务 ⇒ 同型）。
>   · **2604.14164v2** *TESSY*：SFT 用 teacher 合成数据**常不涨反跌**（Qwen3-8B：LiveCodeBench −3.25 / OJBench −10.02）；
>     根因 = teacher 与 student 的**风格发散**；修法 = teacher/student token 交错。
>     ⇒ ⚠ **对 (乙) 的风险**：我方轨迹由 DeepSeek(teacher) 产、student=Qwen2.5-3B ⇒ 风格发散面存在；
>     但 (乙) 的**作答部分 = gold（⛔ 非 teacher 产）**，只有 `_trace` 来自 teacher ⇒ 发散面**限于轨迹**（与我方语料构造逐字相符）。
>   · **2605.21127v2** *Reasoning-Trace Collapse*：无轨迹的 SFT 令显式推理崩塌，而**答案指标掩盖之**；
>     ⭐ 且 **loss-masking 可在【不产 teacher 轨迹】下缓解**。
>     ⇒ 对我方：冻结评测**只读最终 JSON** ⇒ **答案指标可能掩盖轨迹效应**（双向：既可能掩盖 (乙) 的益、也可能掩盖其害）。
>   ⇒ ⭐ **步3 二次思考（我综合后的假设，请裁）**：(乙) 若做，**轨迹宜【结构化+短】**（拟 Struct-SQL 的 blueprint 形）；
>     并**必须**在 §3 闸之外**另报轨迹结构指标**（有效/空/截断率），因为**答案指标不足以判 (乙) 的机制**；
>     ⚠ 反向也成立：**答案指标若不动，⛔ 不能据此断言 (乙) 机制证伪**（该文明确「答案指标会掩盖」）。
> · ⭐⭐ **本轮新增实测（GPU-free·可复跑·准则10 自证 8/8·known-good ∧ known-bad）**：(乙) 的 round-64 腿①【契约冲突】= **证伪**。
>   证据：把过程轨迹作**顶层 JSON 字段**(如 reason) ⇒ tool_call / classify / format / extract **四类冻结 scorer 全过**
>   (它们只读各自必填键，顶层多余键被忽略)；冻结 SYSTEM 仍「只输出一个 JSON 对象」逐字合规。
>   ⛔ 唯二失败形：reason 塞进 extract 的 fields 子字典(default-deny 多余字段)、或轨迹**含花括号**的裸文(解析器取首花括号)。
>   ⇒ **存在一个【契约安全】的 (乙) 形状** ⇒ round-64 腿① 不构成对 (乙) 的否决。
>   落盘 `docs/audit-20261013/mc4-yi-trace-contract-feasibility-20261013.md`（脚本 `_yi_trace_contract_probe.py`）。
>   ⚠ 残余风险【未核】: eval MAX_NEW=256 贪心 ⇒ 轨迹过长会**截断 JSON** ⇒ 该类归零（本页无 GPU，未实测 token 预算）。
>   ⚠ round-64 腿②【提示面脚手架败法相同】仍是**推断·未测**(准则08)：它针对**推理期 prompt 脚手架**，
>     与 (乙) 的**权重级训练轨迹**是不同干预类 ⇒ ⛔ 腿② 不能自动迁移否决 (乙)，但也未据此断言腿② 假。
>   ⭐ **补证（准则19：读它自己声明的话）—— round-64 同一文件的【定义】排除了腿② 所引的证据**：
>     · 第 37 行把 (乙) 定义成「**训练侧推理轨迹（不是我刚闭的输入侧脚手架** —— 让老师产的训练 response 里带出推理轨迹，输出契约仍是裸 JSON）」；
>     · 但第 53 行裁 (乙) 的理由之一 =「提示面同题推理脚手架已实测败法相同」（= 第 19–20 行：同臂同 11 题 冻结 7/11 vs 脚手架 6/11）
>     ⇒ **拿【被自己定义明确排除的干预类】去否决 (乙)** = 内部不一致。
>     · 且同文件第 38 行**自己引了支持 (乙) 的文献**（arXiv 2503.03669 · 结构化推理提升指令遵循），却被上面两条压倒。
>   ⇒ 若你判腿② 仍站得住，请说清它**如何覆盖「权重级训练轨迹」这一干预类**（⛔ 不能只答「脚手架败了所以轨迹也败」）。
> 
> 【C. 我(步3二次思考)倾向、请推翻】
> · 我把 cl_tsign 残败读成【动作类误校准】：gold=中性(|t|<1)，模型吐 看多/看空 = 发错动作类 ⇒ 非容量问题,故 rank 不救(与 r64 一致)。
> · 故倾向下一杠杆 = **(丙) bypass 式外置验器**：不改模型输出，另置一个决定性判定「门是否激活 / 该发哪个动作类」的部件。
>   ⚠ 但 §B 天花板测量**削弱了这条**：规则题上 (丙)=任务简化、语义题上 (丙) 无力 ⇒ 我**不再确信 (丙)**，请裁。
> ⭐ **指令② 复核（本轮·读了 (丙) 天花板件自己声明的规矩）**：(丙) **维持否决** —— 天花板≈0
>   （规则题 oracle **11/11** = 规则逐字印在题面里 ⇒ 外置验器=替模型答题=任务简化；语义题无确定性规则可外置）。
>   该件 §2b 把 12 缺口逐题分两类 = **6 题规则可算**（cl_0065/0067/0071 · to_0039/0005/0060）+ **6 题语义/线索冲突**。
>   ⇒ ⛔ 不再把 (丙) 当提分手段；⭐ **(乙) 的合法靶 = 那 6 题规则可算缺口**（trace 让**模型自己**说出「|t|<1⇒中性」这类门 —— 模型侧学得，⛔ 非替答）。
> · 但 ⚠ 两点我自己判不动，交你：
>   (i) 校准文献说【可被 prompt 重塑】—— 这与「提示轴已闭」直接顶。重述 cl_tsign 规则句的【机制】(不只是「有/没有」)，
>       是【新维度的合法杠杆】，还是【事后挑口径】(改题面当提分手段)？给判据。
>   (ii) (丙) 不是训练。而用户指令③要求【蒸馏/训练一定要做、长期做、不断进步】⇒ 若走 (丙)，训练该在【哪条新线】继续？还是说「锁定 v3」就是本子线的【停止条件】、训练转到别线？
>   (iii) ⭐ rank=64 有**真实正分量**（`to_0039` 3/3 seed：会读对照表并复制；r16 不会）⇒ 是否应在「rank 收手」与「锁v3」**之外**留一条【把该正分量单独做成训练杠杆】的路（⛔ 不靠改靶）？即分叉是**三选一**而非二选一？
> 
> ════ 请逐条裁（⛔ 别顺着我；宁可说「你问错了」）════
> 【Q1】(甲)到期后下一杠杆：**(丙) 外置验器 / 锁 v3 / 把 rank 正分量单独立成训练杠杆 / 别的**？一句话 + 判据。（⛔ 别用「如果效果好」。）
>   ⚠ 我另问 Q7 = **(乙) 过程轨迹是否重开**；若你 Q7 判「重开」，请说清它与 Q1 所选杠杆的**先后 / 替代**关系（⛔ 别给两个并列的「都可以」）。
> 【Q2】(i) 那个 prompt 机制问题：给判据区分「合法新维度」与「事后挑口径」。
> 【Q3】(ii) 若走 (丙)，用户指令③的「训练继续」落在哪条线？给一个具体到「改什么、判什么」的动作。
> 【Q4】给所选杠杆一个【可证伪判据】(能被一个输入弄红)。
> 【Q5】什么【可观测】会证明「(丙) 优于 锁 v3」是错的？⛔ 不要「如果效果不好」。
> 【Q6】若最终就是【锁 v3】：请写出本子线的【停止条件】(优化类任务只写停止条件)，并说清它与「用户指令②还在查否定」如何并存。
> 【Q7】⭐ **(乙) 训练侧推理轨迹**：round-64 以「与冻结裸 JSON 契约冲突 + 提示面脚手架败法相同」裁掉它。⚠ 在新证据下——文献 2605.02028v2(机制=模仿非执行) + 2505.24850v2(负轨迹有训练价值)——**该裁是否仍站得住**？给**唯一结论** + 一个**可证伪判据**(能被一个输入弄红)。⛔ 若重开，说清「输出契约仍裸 JSON」如何不被破坏。
>   ⭐ 并且（文献③后新增）：若重开，轨迹**形状**取 **(a) 现状=散文短句** 还是 **(b) 结构化蓝图**（Struct-SQL 2512.17053 结构化 CoT **+8.1%**）？
>   一句话裁 + 判据。⚠ 我已在飞一个 **(a) 散文版试点**（预注册冻结 · ⛔ 未跑）；请说明 **(b)** 是「取代 (a)」还是「(a) 平后升级」。
> 
> ════ 共同约束 ════
> · 结论不随口径变就不该事后挑口径 · 可见阈值会被优化掉(准则21) · 代理量当锚点双向错(准则16) ·
>   判据粒度不得粗于事实粒度(准则29) · 优化类任务只写停止条件 · 一条不在通路(且没喂靶)的断言=不存在 ·
>   先读它自己声明的规矩 · 半个修复比没有修复更误导 · 判据会不会恒真/恒不开 · 轮次号大≠更权威(以被喂全那轮为准)。

### 结论（`content`）

先总裁，避免并列：**Q7 重开 (乙)，唯一结论；因此 Q1 = 别的 —— 取 (乙)-b 训练侧结构化蓝图。**  
不是 (丙)，不是锁 v3，也不是把 rank 正分量单独立项。锁 v3 是 (乙)-b 触红后的 fallback 停止条件；rank 正分量只能并入 (乙)-b 的 tool_call 子步骤，不能独立成下一杠杆。

---

## Q1 — 下一杠杆
**裁：取 (乙)-b：训练侧结构化推理轨迹，让权重自己学会 `gate(|t|<1)→中性` 与 `sign(te)→动作`。**  
**判据**：只有这条在 **eval prompt / scorer / target 不变** 下，能把 6 个“规则可算”缺口的题面规则从“外置 oracle”改成“模型自算”。  
- (丙)：6 规则题 = 替模型答题；6 语义题 = 0 确定性规则可外置。  
- 锁 v3：不是下一杠杆，是触红后的停止。  
- rank 正分量：`to_0039` 3/3 是真，但整体 `Δmacro<0` 且口径依赖；单独立项就是过靶。

---

## Q2 — prompt 重述规则句：合法新维度还是事后挑口径？
**裁：在 eval prompt 里重述 cl_tsign 规则句，判为事后挑口径/提示轴复辟，不是合法提分杠杆。**  
**判据**：  
1. 预注册？事后看到哪 6 题失败再重述 = 挑口径。  
2. 对 12 题统一施加？只重述规则题 = 挑题。  
3. 加入题面没有的信息？规则已在题面，oracle 11/11，只是模型 7/11；重述不增任务信息。  
4. 机制预测是“改变门/符号绑定”，还是只把规则题从 7 拉到 11、语义题不动？后者 = 任务简化。  
5. 能否在 v1/v2 与 r16/r64 两臂上复现？不能，则只是局部注意力扰动。  

合法位置不是 eval prompt，而是 **(乙)-b 的训练轨迹**：让模型自己产出 `gate→sign→action`，而不是推理时把答案规则再喂一遍。

---

## Q3 — 若走 (丙)，指令③的训练继续落在哪？
**若硬走 (丙)，训练不能落 (丙) 本身；只能配套开 (乙)-b。具体动作：**  
把 6 个规则缺口的 teacher response 改成顶层 `_trace` 结构化蓝图，例如：  
`_trace: "gate:|t|<1? yes; sign_te:+; action:neutral"`  
required JSON keys 不变，禁止塞进 `fields` 子字典。  
**判什么**：冻结 scorer 的 final JSON + `_trace` valid/empty/truncated 率 + held-out 中性门命中。  
不做这个，(丙) 与用户指令③“训练继续”冲突，不能选。

---

## Q4 — 所选杠杆的可证伪判据
**红判据（能被一个输入弄红）：**  
预注册一个 held-out cl_tsign 输入：`|t|<1` 且 `te_ex>0`，gold=中性。冻结 seed、MAX_NEW、prompt。  
若 (乙)-b 后最终 JSON 仍为“看多/看空”，且 `_trace` 无中性门步骤，或 `_trace` 空/截断导致 JSON 解析失败，则“结构化轨迹教得会第 1 步门”的核心机制被这一条输入弄红。  
阈值只作判死线，预注册后不得改，不得拿来调参。

---

## Q5 — 什么可观测会证明“(丙) 优于锁 v3”是错的？
**可观测：**  
1. 在 6 个语义/线索冲突缺口上，(丙) 的确定性规则覆盖 = 0/6。  
2. 在 6 个规则缺口上，屏蔽题面逐字规则、禁止 oracle 抽取后，(丙) 的增益归零回 base。  
3. (丙) 一旦开火，输出与题面 oracle 1:1，而模型本体仍 7/11。  

任一出现，即证明 (丙) 的“优越性”来自替答/任务简化，不是能力杠杆。

---

## Q6 — 若最终锁 v3：停止条件
**停止条件：**  
所有已登记轴均为闭；对 exact 12 缺口，在冻结 scorer / prompt / target 下，任何非 oracle、权重级训练干预预注册复跑两次均无增益，或触发 Q4 红线；且无新证据重开闭轴。  
**与指令②并存：**  
锁 v3 = 停优化，不是停审计。指令②的否定检查作为独立 audit 线继续；若审计推翻闭轴，再解锁回 Q7 判据。v3 参数冻结，但否定搜索不冻。

---

## Q7 — (乙) 是否重开？形状 (a) 还是 (b)？
**唯一结论：round-64 裁掉 (乙) 不站得住；重开 (乙)，取 (b) 结构化蓝图，取代 (a) 散文短句。**  
理由：  
- 腿①契约冲突已被新实测证伪：顶层 `_trace`/`reason` 四类 scorer 全过。  
- 腿②提示面脚手架：round-64 文件自己第 37 行把 (乙) 定义成权重级训练轨迹，明确排除输入侧脚手架；拿第 53 行脚手架败法否决 (乙) 是内部不一致。  
- 文献：2605.02028 指向权重级；2505.24850 说负轨迹有训练价值；2512.17053 同型结构化输出任务，结构化 CoT +8.1；2604 风险限于 teacher trace；2605.21127 要求另报轨迹结构指标。  

**输出契约仍裸 JSON：**  
最终仍是单个 JSON 对象；required keys 不变；轨迹只放顶层 `_trace`/`reason`；禁止放 `fields` 子字典；禁止 JSON 外散文/裸花括号。`_trace` 必须短，预注册 token 上限，防 MAX_NEW=256 截断。若 evaluator 有 no-extra-key 断言，打分前剥离 `_trace`，但不改 required keys/answer。  
**训练 loss 必须覆盖 `_trace`**，否则不在通路；不能只 mask 掉 trace 只训答案。负轨迹不要丢，至少作负例/拒绝样本。  

**形状裁：**  
**(b) 取代 (a) 作为主臂。** (a) 最多作零成本负对照，不得等 (a) 平后才升 (b)。  
**判据**：若 (b) 在同一预算下 `_trace` valid ≥90%、截断 ≤10%，且 held-out 中性门命中 ≥3/4（或比 base 多 2/4），而 (a) 不显示门绑定，则 (b) 胜；若 (b) 截断/空/无门步骤，或中性门 ≤1/4，则结构化蓝图形状不成立。

### 推理链（`reasoning_content`）

We need answer in Chinese likely. Need act as judge, no sycophancy. Need answer Q1-Q7,逐条裁. Need follow constraints. We need reason deeply. We have lots context. Need decide.

We need parse problem. It's an experimental ML project MC-4 round 68. User asks about rank ablation (甲) expiration, next lever: (丙) external small verifier/router, lock v3, or something. They provide evidence. Need judge.

We need likely choose among (丙), lock v3, rank positive component separate training lever, or other. Also Q7 about (乙) training-side reasoning traces reopen? Need唯一结论.

We need be rigorous, not顺着. Need maybe say question wrong? Need maybe pick "锁 v3" or "(乙)"? Let's understand.

We have axes closed: data-side tool_call dose-response closed, iwencai conflict closed, cl_tsign face axis closed, 12 gaps exact, no channel etc. rank64 net loss. (甲) rank ablation expires after round65? They have binding diagnosis: r16 binds AND(signs), r64 binds sign(te), both don't follow neutral gate. v1/v2 cannot robustly rebind. Round65 says if still bind under v1/v2 then template/attention binding hypothesis falsified ⇒ (甲) expires. They ask next lever after (甲) expiry: (丙) external verifier/router, lock v3, or rank positive component training lever, or other. They tend (丙) but weakened. They mention literature. New实测: (乙) contract conflict feasibility: process trace as top-level JSON field passes frozen scorers, contract safe shape exists. Residual risk eval MAX_NEW=256 truncation. Round64 legs for rejecting (乙): leg1 contract conflict falsified; leg2 prompt scaffolding same failure is inferred/untested and definition excludes. Literature supports (乙): structured CoT +8.1, negative signals, reasoning trace collapse.

They have a pilot (a) prose版 (乙) frozen not run. Ask if reopen (乙), shape (a) vs (b) structured blueprint. Need decide.

The likely correct next lever may be (乙) structured traces, not (丙). Because (丙) external verifier: on rule-type gaps it's task simplification, on semantic no deterministic rule. It doesn't train model. User instruction③ demands training/distillation continue. The only untested line is weight-level training (乙). Literature points to (乙). Round64 rejection based on invalid leg and untested leg. New evidence contract-safe trace. Thus Q7 should be "reopen (乙), choose structured blueprint, replace pilot (a) or upgrade? Need decide". Q1 then next lever could be (乙) structured trace as training lever, not (丙)/lock v3/rank positive. But Q1 options didn't include (乙) except Q7. They ask if Q7 reopens, clarify relation with Q1. So we can say Q1 = (乙) structured blueprint (training-side trace) as next lever, not (丙), not lock v3. Or maybe Q1 = "rank positive component training lever" if (乙) separate? Need analyze.

Let's think about what "下一杠杆" should be. They want after (甲) rank ablation expires. Candidate:
- (丙) external verifier/router: no training, likely not legitimate for scoring, ceiling ~0 as improvement.
- 锁 v3: stop optimizing? But user instruction② still looking for negatives? Stop condition.
- rank positive component single training lever: e.g., to_0039 read table/copy. But rank=64 net loss, positive component only few seeds. Is there a way to isolate? Need not改靶. Could train to improve tool_call read table/copy? But evidence: r64 gains to_0039 and to_0005, loses elsewhere. Maybe a training lever targeting "read table/copy" with balanced data? However axes: data-side tool_call dose-response closed? 12 gaps exact. rank is not data, it's capacity? Actually rank=64 (LoRA rank?) The positive component shows rank 64 can solve some tool_call wall questions. Could isolate by training on tool_call? But "同分布加样无通道" closed, capacity polluted. "rank not in wall" maybe. But if rank positive component is stable, could train specifically for table lookup/copy? Need be careful: 12 gaps exact. to_0039 is one of 12. rank64 solved it. But overall net loss. A separate training lever to capture that positive while avoiding losses might be possible, but evidence insufficient. Also it might be改靶? If train on to_0039-like examples, that's targeting eval gap, likely overfit. The constraint says no改靶. The 12 gaps are exact; adding samples no channel. So maybe not.

- (乙) training-side reasoning traces: weight-level training. This is the only untested training line. Literature supports. Contract safe. Need design structured trace short. The "rank positive component" could be subsumed by (乙): if traces include structured blueprint for tool_call table lookup/copy and rule gate, model may learn. But Q1 asks next lever. Q7 asks whether (乙) reopens. If yes, Q1 likely (乙) structured blueprint. Need specify relationship: (乙) replaces (丙) as next lever; rank positive component is not separate unless used as a metric/target within (乙) (e.g., include tool_call read/copy traces). But not a separate third arm.

Need answer Q2: prompt mechanism issue. Calibration literature says context-only perturbations can reshape calibration. They ask: restating cl_tsign rule sentence mechanism (not just have/not) is legitimate new dimension or post hoc口径? Need give criterion. We need distinguish. A legitimate new dimension: it is a mechanism-level intervention specified pre hoc, applied to all arms, doesn't use eval labels/gold, not selected per-gap, doesn't change scorer or target, and tests a causal variable that is part of the rule (e.g., explicit neutral gate vs not) while keeping answer contract and task fixed. Post hoc口径: choosing subset of gaps/seeds, changing prompt after seeing failures, only restating rule for failed items, evaluating with per-seed/union choice, or using prompt to encode the answer for rule-type gaps. Also if it merely recites the rule text already present in题面, it's task simplification? Need criterion: If the prompt change adds information not derivable from original input or changes the task's mapping, it's post hoc/cheating. If it changes the model's internal binding mechanism without adding answer info, maybe legitimate. But in cl_tsign, the rule is already in题面? Actually cl_tsign: eval=符号面, training=散文面. The rule |t|<1 ⇒ 中性 else sign(te) is "真规则" and model 7/11, oracle 11/11. The题面逐字规则? They measured oracle applying题面逐字规则 hits 11/11. So rules are in题面. If we restate rule in prompt, it's adding a duplicate of already present rule; not new information but may aid attention. Is that legitimate? It might be prompt engineering, but提示轴 closed round-64. They closed prompt axis. The literature says calibration can be reshaped by context-only perturbations; but if prompt axis closed, reopening needs mechanism and pre-registered. Criterion: If it only helps rule-type gaps by making the rule more salient, and does not help semantic gaps, it's likely task simplification/attention, not new capability. If it changes binding across both r16/r64 in a pre-specified way and survives v1/v2, maybe. But "提示轴=闭" already. We might rule it as not legitimate now unless it's (乙) training trace, not inference prompt. The prompt mechanism question: The legitimate lever is not prompt restatement; it's weight-level training to bind gate. Prompt restating is post hoc because it uses the fact that rules are in题面 and only helps gaps with explicit rules; it doesn't address semantic conflicts. So判据: pre-register before seeing per-gap results; apply to all items, not just failed; no gold/rule oracle; measure on held-out; mechanism predicts both arms and both families; if only rule-type gaps improve, it's task simplification. Also if the same prompt change makes semantic gaps worse or unchanged, not a general lever. So answer: not legitimate new dimension for scoring; can be used as diagnostic/negative control, not as lever.

Q3: If走 (丙), user instruction③ training continue on which line? We will likely not走 (丙). But if forced, we can say if (丙) then training line = (乙) structured traces, because (丙) is runtime non-training. But Q3 asks "若走 (丙)，用户指令③的「训练继续」落在哪条线？给一个具体到「改什么、判什么」的动作。" We can answer: If you insist on (丙) as runtime component, training cannot be (丙); the only compliant training line is (乙) structured trace SFT/KD with blueprint, where you change training responses to include a top-level `reason` field with structured gate→sign steps, keep final JSON bare in required keys; judge by frozen scorer plus trace structure metrics (valid/empty/truncated) and held-out 6 rule gaps + 6 semantic gaps. But if we choose (乙) as main, Q3 maybe conditional. Need phrase.

Q4: Give selected lever a falsifiable criterion (can be red by one input). If selected lever = (乙) structured blueprint. Need define. Falsifiable: Pre-register a single held-out input (or small set) where the original题面 contains |t|<1 neutral gate and sign(te). Train with structured blueprint traces. At eval, model should output neutral for that input and not just sign(te). If it outputs看多/看空 (sign(te)) despite correct trace format or if trace is absent/truncated, lever falsified? Need one input can red. But need careful: a single input is too coarse? They ask "能被一个输入弄红". So yes: take one cl_tsign item where |t|<1 and te sign positive; gold=中性. If after (乙) model still emits看多 (sign(te)), while control? Hmm one input could be due noise. But as a red-line, any single input? Maybe "one input" means a falsifiable test, not statistically. We can specify a pre-registered single item (e.g., cl_0065 or cl_0071) with |t|<1 and correct rule; if model's final JSON is non-neutral, the claim "structured traces teach the gate" is false. But one input may not falsify entire lever; it falsifies the specific mechanism if deterministic? The model is stochastic? Greedy eval. If deterministic and the item is in training? Need held-out. If held-out and model fails, but maybe many other items pass. To falsify "lever works", one input might be too strong. But request says can be red by one input. We can define "the claim that this lever is needed for the neutral gate" red if a single pre-registered neutral-gate item still fails after (乙) with valid trace? Hmm.

Maybe better: Falsification criterion for (乙): If training with structured blueprint traces never produces a valid trace at inference under MAX_NEW=256 (or >X% truncated/empty), then the intervention is not on the通路; lever dead. Or if on a held-out neutral-gate input, the model outputs sign(te) and no gate token in trace, that single input falsifies the "structured trace teaches gate" hypothesis. Need include contract: final JSON still parseable. The criterion should be observable and not恒真. We can state: Pre-register one item `cl_0065` (|t|<1, te_ex>0, gold中性). Before running, freeze prompt, seed, MAX_NEW. If after (乙) the model's final JSON is `看多` (or any non-中性) and its trace has no neutral-gate step, then the lever's core claim "structured blueprint can bind step1 gate" is falsified. To avoid one-item overclaim, say it falsifies this exact mechanism claim, not all training. But they asked can be red by one input. Good.

Q5: What observable would prove "(丙)优于锁v3" is wrong? If (丙) external verifier/router. Need specify not "效果不好". Since (丙) doesn't change model output? Actually bypass external verifier:不改模型输出,另置决定性判定. How would it be evaluated? If (丙) applied to eval by overriding actions? Then it's task simplification. Observable: On a pre-registered semantic-conflict input with no deterministic rule (e.g., to_0030-0034 iwencai vs news conflict), the external verifier either (a) abstains/no rule, so it cannot improve over lock v3; or (b) emits a decision, but if you ablate the verifier's access to gold/answer or restrict to题面 deterministic rules, its accuracy drops to base. If on rule-type inputs it exceeds base only when you allow oracle rule extraction from题面 (which is already gold), then (丙) is task simplification. So observable that proves (丙) > lock v3 is wrong: the verifier has zero coverage on the 6 semantic gaps and its gains on the 6 rule gaps vanish when the verifier is denied the题面's verbatim rule/oracle, leaving only base model accuracy. Or if the evaluator counts verifier output, then it's not the same model; compare model-only. We can phrase: If you apply (丙) as an external patch at inference, on the 6 semantic gaps its coverage is 0/6 by construction; on the 6 rule gaps, replacing the model's answer with the题面-derived oracle is indistinguishable from changing the scorer to a rule engine. Observable: (丙) improves only the subset where title/body contains an explicit rule and only if you read that rule; on the complement it cannot fire. Therefore "优于锁v3" false as capability claim. If "优于锁v3" means end-task score, it may be true by task simplification, but not legitimate. Need answer.

Q6: If final lock v3: write stop condition for this subline (optimization task only stop condition), and how coexists with user instruction② still checking negatives. Stop condition: Lock v3 when no remaining unclosed axis can produce a pre-registered, non-oracle, training-side intervention that changes the frozen scorer on held-out exact 12 gaps without changing target/scorer/prompt at eval; and all candidate levers are either closed or have falsified mechanism. But user instruction② still checking negatives: stop optimizing v3 does not stop auditing/negative-checking. The subline's training stops; the negative search continues as a separate audit line with stop condition: stop when all registered axes have either closed or produced a reproducible falsifier, and no new evidence reopens a closed axis. But if lock v3, Q7 maybe not. Need maybe say lock v3 is not chosen if (乙) reopens. But they ask if最终锁 v3. We can give stop condition.

Q7: Critical. Need唯一结论. Should reopen (乙)? Based on new evidence: round64 leg1 contract conflict falsified by top-level reason field passing scorers. Leg2 prompt scaffolding same failure is invalid (definition excludes) and untested. Literature: 2605.02028v2 says failure persists under increased model/tool, mechanism mimic finite state; but boundary: extended long chain, ours single-step, mechanism maps but strength not transfer. 2505.24850v2 negative signals train value. 2512.17053 structured CoT +8.1. 2604 risk style divergence limited to trace. 2605.21127 loss masking. Therefore round64裁掉 (乙) no longer stands.唯一结论: reopen (乙) as weight-level training with structured blueprint, not prose. But need be cautious: The question asks "该裁是否仍站得住？给唯一结论 + 可证伪判据. ⛔ 若重开，说清「输出契约仍裸 JSON」如何不被破坏." So answer: No, the裁 does not stand. Reopen (乙). Output contract preserved by keeping final response's required keys as before; place trace only as an optional top-level field `reason` (or `_trace`) that all frozen scorers ignore, or better generate trace in training and then mask/remove? Wait "输出契约仍裸 JSON" means final output still bare JSON? They say "输出契约仍是裸 JSON" in definition of (乙): training response里带出推理轨迹，输出契约仍是裸 JSON. But new实测 says top-level JSON field reason passes scorers. That's not "裸 JSON"? It is still JSON object, but with extra top-level key. The original SYSTEM says "只输出一个 JSON 对象" — extra key still a JSON object. But if they mean "裸 JSON" as no prose/CoT outside JSON, top-level `reason` field is contract-safe. If they mean "only required keys", then extra key may violate? They实测 scorers ignore. Need clarify: Use top-level `_trace`/`reason` field inside the same single JSON object; no text outside JSON; required keys unchanged. For eval, if strict contract says only required keys, you can strip trace at inference or after training? Wait if training includes trace, model may output trace at inference. If eval scorer ignores extra keys, safe. If some checker enforces no extra keys, then not safe. But they say frozen SYSTEM "只输出一个 JSON 对象" and scorers只读 required keys. So contract safe. To be extra safe, train with trace but at inference use a wrapper that allows top-level `_trace` and strips before scoring? But that would be inference prompt/decoding change. The user says output contract still bare JSON. We can say: put trace as top-level `_trace` field inside the same JSON object; never put it in `fields`, never emit prose/braces outside JSON. If the contract must be literally only required keys, then train with trace and at serving time strip `_trace` before scorer—but that is not "output contract" if scorer ignores. Hmm.

Need decide shape (a) vs (b). They have pilot (a) prose short frozen not run. Ask (b) structured blueprint (Struct-SQL +8.1) one sentence裁 +判据. Should we say (b) replaces (a) or (a)平后升级? We need not顺着. Literature strongly says structured CoT > unstructured; same task type structured output. So choose (b) structured blueprint, not (a). But they already have (a) pilot flying? Wait "我已在飞一个 (a) 散文版试点（预注册冻结 · ⛔ 未跑）" — they haven't run. We can say (b) replaces (a) now. But need consider: (a) pilot may provide baseline; but if resources limited, running (a) is waste? The question asks if (b) is "取代 (a)" or "(a) 平后升级". Need judge. Based on literature, for same structured output task, unstructured CoT is "inherently ambiguous"; structured blueprint +8.1. Our task is structured JSON; (a) prose short likely suffers style divergence and doesn't teach gate binding. So (b) should replace (a), not wait. But if pilot already frozen and cheap, could run as negative control? They ask one sentence裁 +判据. I can say: (b) 取代 (a) 作为主臂；(a) 只可作为预注册的负对照，不得作为上线/晋级前置；判据是若 (a) 在 trace 结构指标上有效/截断率达标但 neutral 门仍 0/4，而 (b) 在同一预算下 neutral 门 ≥? Need threshold. But they ask one sentence +判据. We can specify: if (b) fails to produce valid structured traces or does not beat (a) on the two-step gate metric (e.g., neutral gate命中 ≥3/4 on held-out rule gaps) while truncation ≤10%, then structured shape not justified. But maybe no need.

Need answer Q1 overall. We should probably structure answer: 先总裁: 你问错了? Actually Q1 options omit (乙), but Q7 reopens (乙). We can say Q1: 下一杠杆不是 (丙)，不是锁 v3，也不是把 rank 正分量单独立项；是 **(乙)-结构化蓝图**（训练侧推理轨迹）。 rank 正分量并入 (乙) 作为工具读表/复制子靶，不作为独立杠杆；锁 v3 是 fallback 停止条件，不是下一杠杆。 (丙) 否决维持。判据: 只有权重级干预能同时覆盖 6 规则缺口（教门）和 6 语义缺口（无确定性规则可外置）；(丙) 在语义题覆盖 0，规则题=题面 oracle，故不满足。 (乙) 是唯一未测且不与契约冲突的干预类，文献③直命其形状。 Need mention if Q7 reopens, it is Q1. Relationship: Q7重开 ⇒ (乙) 取代 Q1 其他选项；不并列。 If Q7 not reopen, then lock v3? But we will say reopen.

Need be careful: The user asks "只问一件：rank 消融(甲)到期后，下一杠杆取哪条 —— (丙) 外置小验器/路由器，还是【锁 v3】，还是别的？" So Q1 answer: "别的：(乙) 结构化蓝图训练侧轨迹". Need justify.

Need also address "rank 正分量单独做成训练杠杆" option (iii). We can say no as separate; rank positive component is not a lever because it is a per-seed/口径-dependent effect, net Δmacro<0; to_0039 3/3 is real but one gap. You can include it as a sub-target/metric in (乙): structured traces should include table lookup/copy steps for tool_call. But if you try to train only on that positive component, you violate "不改靶" and likely overfit to to_0039/to_0005. So no separate arm. Criterion: If you ablate the to_0039-like examples from (乙) and the gain disappears, then it was target leakage; if gain persists across held-out tool_call read/copy and doesn't hurt classify, then it's a mechanism. But as next lever, not separate.

Need also handle (甲) expiration. They ask after (甲) expires. We can say (甲) can be marked expired because binding diagnosis under v1/v2 shows no robust rebinding? Actually they haven't run? They have diagnosis. We can say "若 round65 的 v1/v2 复核仍显示 r16≈AND、r64≈sign(te)，则 (甲) 到期，不再加 rank/模板/重排；不要再做 rank 调参." But the question assumes到期. We can accept. Need maybe mention "rank 消融不放下一杠杆，只封口".

Need answer each Q with clear裁.

Let's outline final:

Start: "先裁总：Q1 = 别的，(乙) 结构化蓝图；Q7 = 重开且 (b) 取代 (a)。(丙) 维持否决；锁 v3 仅当 (乙) 可证伪判据变红后的停止条件，不是并列选项。"

Then Q1: one sentence +判据. "下一杠杆取 (乙) 训练侧结构化推理轨迹，不是 (丙)/锁v3/rank正分量独立线。判据：唯一能同时 (a) 保持 frozen scorer/裸 JSON 契约, (b) 覆盖 6 个规则缺口的 gate 机制, (c) 对 6 个语义缺口提供权重级泛化而非外置规则；rank正分量是单题现象且 net negative，不能独立立项."

Q2: prompt mechanism. "合法新维度"判据:
- pre-registered before seeing per-gap results, applied to all arms and all 12, not just failed.
- intervention is on mechanism (e.g., explicit neutral gate binding) not on answer info;题面已含规则 ⇒ restating it adds no task information.
- no use of gold/oracle/verifier; no scorer/target change; eval held-out.
- if it improves only 6 rule-type gaps and not semantic, or only when rule is verbatim in题面, it's post hoc/task simplification.
- must survive v1/v2 and both r16/r64? Actually prompt restatement at inference is closed. We can say: "重述规则句作为推理期 prompt：若只是把 |t|<1 的规则再强调一次，我判为事后挑口径/提示轴复辟，不是合法新维度。合法位置在 (乙) 的训练轨迹里，让模型自己学门，不在 eval prompt 里." Need clarify.

Q3: If走 (丙), training line. "若硬走 (丙)，训练不能落 (丙)；按指令③必须另开 (乙) 结构化蓝图：改训练 response，加顶层 `_trace` 字段，内容为 `gate:|t|<1?; sign(te); action`；判 frozen scorer + trace valid/empty/truncated + 6规则缺口 neutral门命中。若不做这个，则 (丙) 不满足训练继续要求，不能选." But since we don't choose (丙), maybe conditional.

Q4: Falsifiable criterion for selected lever. Need one input. "预注册一个 held-out 中性门题（例 cl_0065，|t|<1 且 te_ex>0，gold=中性）。冻结 seed/MAX_NEW。若 (乙)-b 后最终 JSON 仍为看多/看空，且 `_trace` 无中性门步骤或截断/空，则该杠杆的核心机制被一条输入弄红。辅助红线：trace valid率<80%或截断率>10%则形状不合格." Need ensure not恒真. Good.

Q5: Observable prove (丙)优于锁v3 wrong. "在 6 个语义缺口（to_0030–0034 等）上，(丙) 的规则库覆盖 0；在 6 个规则缺口上，若把题面逐字规则从 verifier 输入中删掉/禁止 oracle 提取，(丙) 的增益消失并退回 base。任一发生即证明 (丙) 的优越性来自替答/任务简化，不是能力杠杆." Maybe "若 (丙) 只在有题面显式规则时开火且开火后与 oracle 答案 1:1，而语义题不开火，则 (丙) 优于锁v3 为假（作为能力项）." Good.

Q6: If lock v3. Stop condition. "停止条件：所有已登记轴均为闭；对 exact 12 缺口，在冻结 scorer/target/eval prompt 下，任何非 oracle、权重级训练干预预注册后连续两次无增益或触发 Q4 红线；且无新证据重开闭轴。满足则锁 v3，停止本子线优化。用户指令②并存：锁 v3 只停优化/训练，不停审计；否定搜索作为独立 audit line，继续查已闭轴是否被新证据推翻，不打分不改靶。" Need mention "优化类任务只写停止条件" so no optimization objective.

Q7: Main. "round-64 裁 (乙) 不站住。唯一结论：重开 (乙)，取 (b) 结构化蓝图，取代 (a) 散文；输出契约保持：最终仍是单个 JSON 对象，轨迹只放顶层 `_trace`/`reason`，required keys 不变，禁止 fields 子字典和裸文/花括号外露；scorer 若严格，可在评分前剥离 `_trace`，但训练/推理都不得破坏 JSON 解析。" Need mention why round64 legs fail:
- leg1 contract conflict: new实测 falsified.
- leg2 prompt scaffolding: definition excludes weight-level training; not tested; cannot否决.
- Literature 2605.02028 maps mechanism but long-chain, not enough to reject single-step; actually it supports that prompt/tool won't fix, so weight-level is the line.
- 2505.24850 negative trajectories have value.
- 2512.17053 structured CoT +8.1; same structured output task.
- 2604 risk style divergence limited to `_trace`; 2605.21127 answer metric may mask trace effects, so require trace structure metrics.
Then shape: (b) replaces (a). 判据: "若 (b) 在同一预算下 valid trace ≥90%, truncation ≤10%, 且 held-out 中性门命中 ≥3/4 或比 base 提升 ≥2/4，而 (a) 只提升散文格式/无门，则 (b) 胜；若 (b) 截断导致解析归零，或中性门仍 ≤1/4，而 (a) 同样，则结构化形状不成立." But they asked one sentence +判据. Need maybe "一句话裁 + 判据". We can include.

Need be careful: The user says "⛔ 若重开，说清「输出契约仍裸 JSON」如何不被破坏。" They define (乙) as "输出契约仍是裸 JSON". But they also say new实测 top-level JSON field reason passes. We can say: "裸 JSON" means no prose outside JSON; not "only required keys". Put trace as optional top-level key; required keys unchanged. If they insist only required keys, then at eval you can generate with `_trace` and strip before scoring? But that would mean model outputs extra key; scorer ignores. Is that contract safe? They tested. Let's phrase: "不是在 JSON 外吐 CoT；是同一 JSON 对象内多一个顶层 `_trace` 键。冻结 scorer 只读必填键；若某处有严格 no-extra-key 断言，则在那里先剥离 `_trace` 再判，但这属于 scorer 前处理，不是改靶/改答案." Hmm. But if evaluator has strict no-extra-key, stripping before scorer changes output? But only removes trace, not answer. That's okay. However the user says "输出契约仍裸 JSON" maybe they want no extra key. Wait "裸 JSON" could mean the model's response is bare JSON without markdown/prose. Top-level extra key still bare JSON. Good.

Need also mention residual risk MAX_NEW=256. We need address: trace过长会截断 JSON. We must make trace short/structured. "约束：`_trace` ≤ 40 tokens, no nested braces? Actually if JSON, nested braces okay. But parser取首花括号; if trace contains braces in string? Need avoid raw braces? The probe says if trace含花括号的裸文 parser取首花括号. But if trace is a JSON string value, braces inside string? The parser may take first `{`; if the whole response starts with `{`, it's fine. If trace field value contains `{` inside string, parser might still parse correctly if proper JSON. But their parser取首花括号? They said "轨迹含花括号的裸文(解析器取首花括号)". So avoid bare text with braces. Inside JSON string braces are escaped? Actually braces don't need escaping in JSON strings. But parser taking first `{` is fine because first char is root `{`. If it scans first `{` anywhere before root? No. So okay. But to be safe, avoid braces in trace; use plain terms. Short. Also MAX_NEW=256: final JSON + trace must fit. So structured blueprint short.

Need decide if we should mention "你问错了" maybe because Q1 options omit (乙). We can say "你 Q1 的选项漏了 Q7 已重开的 (乙)，所以若 Q7 重开，Q1 不能选 (丙)/锁v3/rank 正分量独立线；否则就是并列。我的裁是 Q7 重开，故 Q1=别的=(乙)-b." This addresses.

Need also maybe address "rank 消融(甲)到期后" - (甲) expiration. We can mention "rank=64 净亏，且绑定诊断显示 v1/v2 不能稳健改绑，故 (甲) 到期；不要再给 rank 加维度。rank 的真实正分量 to_0039 不是下一杠杆，只能作为 (乙) 轨迹里的一个子指标/负控."

Need maybe address "12真缺口 exact" and "6规则/6语义". Use that in Q1判据. The selected (乙) can target 6 rule gaps because model can learn gate; semantic gaps maybe no deterministic rule but weight-level training may improve? Actually if no deterministic rule, can (乙) help? Literature says negatives have value; maybe model can learn from traces of semantic conflict? The teacher (DeepSeek) may produce traces for semantic conflicts? But if the task is ambiguous, maybe teacher also fails? We need not claim (乙) will solve semantic. The "12 gaps" include 6 semantic. If (乙) only helps 6 rule gaps, is that enough? The user says (丙)合法靶 = 6规则可算缺口. But if (丙) is disallowed because task simplification, (乙) can target same 6 by letting model learn gate. What about 6 semantic? There is no deterministic rule, but weight-level training might learn pattern from data? However if it's a true semantic conflict, maybe no channel? But not closed? They closed iwencai线索-语义冲突两修法皆封 (f12). Maybe semantic gaps are closed? Wait B says 12 gaps include 6 semantic: cl_0015 域归类 · to_0030–0034 问财vs新闻线索冲突 ×5. The iwencai conflict axis closed. So (乙) may not target those? But if closed, no. However (乙) as weight-level training might still be the only line for rule gaps. Need be precise: The next lever should target the 6 rule-computable gaps via (乙) to teach gate; semantic gaps remain closed unless new evidence. But the user asks next lever after (甲) expiry. The literature says three axes closed and only untested line is (乙) weight-level training. So choose (乙) even if靶 is 6 rule gaps. But need not overclaim all 12.

Wait: They said "⭐ (乙) 的合法靶 = 那 6 题规则可算缺口（trace 让模型自己说出「|t|<1⇒中性」这类门 —— 模型侧学得，⛔ 非替答）." So they already think (乙)靶=6 rule gaps. We can affirm.

Need maybe distinguish (丙) vs (乙): (丙) external verifier computes rule for model; (乙) trains model to compute rule. (丙) is task simplification; (乙) is legitimate if it doesn't leak oracle at inference. Good.

Need Q2: "校准文献说【可被 prompt 重塑】—— 这与「提示轴已闭」直接顶。重述 cl_tsign 规则句的【机制】(不只是「有/没有」)，是【新维度的合法杠杆】，还是【事后挑口径】(改题面当提分手段)？给判据。" We can say: "重述规则句在 eval prompt 里 = 事后挑口径/提示轴复辟，除非它满足: (1) 预注册且对所有 12 题统一施加; (2) 不加入题面没有的信息; (3) 机制预测是改变门/符号绑定，而不是只对规则题变好; (4) 在 v1/v2 与两臂上可复现; (5) 不改 scorer/靶。按现有证据，cl_tsign 规则已在题面，oracle 11/11，模型 7/11；再重述只会把 7→11 的规则题拉高，语义题不动 ⇒ 判为任务简化，不是合法新维度。合法位置是把该机制放进 (乙) 的训练轨迹，让权重学绑定，不在 eval 改 prompt." This gives判据.

Need Q3: If走 (丙), user instruction③ training line. We can say: "若你仍选 (丙)，训练线只能是 (乙)-b 作为配套；动作：把 6 规则缺口的 teacher response 改成结构化蓝图 `{gate: |t|<1?; sign_te: ...; action: 中性/看多/看空}` 放顶层 `_trace`，required keys 不变；判：冻结 scorer 答案 + `_trace` valid率/截断率 + held-out 中性门命中。若不做这个，(丙) 与指令③冲突，不能选." This is clear.

Need Q4: Falsifiable criterion for selected lever. We need decide exact threshold. Since they want one input can red. We can say:
- Primary red input: a held-out cl_tsign item where `|t|<1` and `te_ex>0`, gold=中性. After (乙)-b, if final JSON is 看多/看空 and `_trace` lacks gate step (or is empty/truncated), lever core mechanism is falsified.
- Shape red: if on any pre-registered input the response is not parseable as single JSON because `_trace` causes truncation/braces, then the contract-safe shape is falsified.
This meets "能被一个输入弄红". But one input failing might not falsify entire lever if other inputs pass. We can phrase "falsifies the exact claim 'structured trace teaches step1 gate' for that input; if you want lever-level, require pre-registered 4-item neutral-gate panel, but you asked one input." The user asked "给所选杠杆一个可证伪判据(能被一个输入弄红)". So okay.

Q5: Observable prove (丙)优于锁v3 wrong. We can say:
- On the 6 semantic/clue-conflict gaps, (丙) has no deterministic rule; if you evaluate it, it either abstains or must use model/heuristic. If its coverage is 0/6 and it cannot alter those answers, then any aggregate advantage over lock v3 comes from the 6 rule gaps. On those 6, if you hide the题面's verbatim rule from the verifier (or replace with base model's parsed rule? Hmm), its accuracy collapses to base. That observable proves the advantage is task simplification, not capability. Also if (丙) output is exactly the oracle rule answer 11/11 while model 7/11, then comparing (丙) to lock v3 is comparing rule engine to model; not a valid lever. Need phrase succinct.

Q6: Stop condition. Since we choose (乙), lock v3 is fallback. We can write as conditional. "若 (乙)-b 触发 Q4 红线或两次预注册复跑均无增益，则锁 v3. 停止条件: ..." Need include user instruction②. "锁 v3" doesn't stop negative audit. The audit continues with stop condition: all axes closed/reopened by evidence; no active pre-registered intervention. But user instruction② "还在查否定" means keep searching for negative results? Actually "用户指令②还在查否定" maybe means they want continue checking negatives. We can say: "锁 v3 = 停优化，不是停审计；指令②的否定检查作为独立 audit 继续，不进入打分/提分循环。并存条件：审计若发现闭轴被新证据推翻，可解封并回到 Q7 判据；否则 v3 参数冻结."

Need Q7 details. Let's develop fully.

Q7裁:
- Round64裁 (乙) 不站得住. Why:
  1. Leg1 contract conflict: new GPU-free probe shows top-level `_trace`/`reason` passes all four frozen scorers. Only failures: trace inside `fields` or bare text with braces. So contract-safe shape exists.
  2. Leg2 prompt scaffolding: The file's own definition excludes input-side scaffolding; prompt scaffolding same failure is not evidence against weight-level training. It is untested for (乙). Thus cannot否决.
  3. Literature: 2605.02028 supports that prompt/tool/capacity won't fix; weight-level is only untested. 2505.24850 says negative traces useful. 2512.17053 structured CoT +8.1. 2604 risk limited. 2605.21127 requires trace metrics.
- Therefore唯一结论: 重开 (乙)，取 (b) 结构化蓝图，不是散文. 
- Output contract: final answer is a single JSON object with required keys unchanged; trace in top-level `_trace` (or `reason`) as string/object; no prose outside; no trace in `fields`; avoid raw braces; length capped (e.g., ≤40 tokens) to fit MAX_NEW=256; if strict no-extra-key scorer, strip `_trace` before scoring (but answer keys unchanged). Maybe "裸 JSON" means no markdown.
- Shape: (b) replace (a). One sentence: "(b) 取代 (a) 作为主臂；(a) 最多做负对照，不作为晋级前置." 判据: "若 (b) 在同一预算下 valid trace ≥90%、截断 ≤10%，且中性门命中 ≥3/4 或比 base 多2/4，而 (a) 无此效应，则 (b) 胜；若 (b) 截断或门命中 ≤1/4，则结构化形状不成立." Need maybe if (a)平后升级? We say replace because literature same-type task says unstructured CoT inherently ambiguous; waiting wastes a run. But if they already have (a) frozen, can run as control? We can say "取代主臂；若已有 (a) 预注册且零边际成本，可并行作负对照，但不得等它平后才升 (b)." This answers.

Need also mention "Q1 and Q7 relation": "Q7重开 ⇒ Q1= (乙)-b；不是并列。若 Q7 不重开，才轮到锁 v3；但我不判不重开." Good.

Need maybe address "rank 正分量单独立成训练杠杆" in Q1 and maybe Q7. We can say:
- "rank正分量单独立项" = 否. Reason: to_0039 3/3 is a single gap; rank64 net Δmacro<0 and per-seed/union口径依赖. A separate training lever targeting to_0039/0005 would be改靶/事后挑题. If you want to keep it, include it as a **sub-metric** in (乙): structured traces must contain `read_table→copy` steps for tool_call; judge on held-out analogous tool_call items and classify side effects. But not a separate arm. If you must run a separate arm, pre-register a held-out table-copy split and require no loss on classify/tool_call rest; but current evidence doesn't justify it as next lever.

Need also maybe mention "锁 v3" not chosen because (乙)唯一未测. Stop condition if (乙) fails.

Need ensure no "如果效果好" phrasing. Use concrete thresholds/observables.

Need maybe mention "准则21可见阈值会被优化掉" - our thresholds may become targets. Need be careful. If we specify thresholds like ≥3/4, they may optimize to that. But the user asks判据. We can say "阈值只用于判死，不用于调参；预注册后不再改." That's good. Also "可见阈值会被优化掉" means don't use visible threshold as objective. We can note: "以下阈值是红/绿判死线，不作为训练目标；一旦用于调参即失效." Good.

Need maybe mention "代理量当锚点双向错" - trace structure metrics are proxies; cannot use as primary anchor. We should say "trace结构指标只作机制旁证，主判仍是冻结 scorer 的 final JSON; 代理量不能替代答案指标." Good.

Need maybe mention "判据粒度不得粗于事实粒度" - our criteria are per-item/seed? We can mention "按题/seed 报，不改用 macro 粗粒度掩盖硬类." Good.

Need maybe mention "一条不在通路(且没喂靶)的断言=不存在" - (乙) must feed target? We can say "若 (乙) 的 `_trace` 不包含 gate/sign 步骤，或训练 loss 对 trace 无梯度（被 mask 掉），则它不在通路；不算干预." Good. This is important: loss masking can be used; if trace masked, it won't train. Need specify: "必须让 `_trace` 参与 loss（或至少用结构化 loss），否则不在通路." But the definition says training response includes trace. If loss masks all but final answer, then trace not trained. Literature 2605.21127 says loss-masking can mitigate collapse; it doesn't say mask trace. We need decide. For (乙) to work, trace must be trained. But if answer metric masks trace effects, we need trace metrics. So we can say "trace 必须在训练 loss 中（可加权），否则不在通路；不能只在数据里存在而 mask 掉." This is a key criterion.

Need maybe address "negative signals" from 2505.24850: if走 (乙)不能只喂正确轨迹. So we should say "纳入错误轨迹 as negative examples? The paper says standard discarding wrong reasoning trajectories is waste; if走 (乙)不能只喂正确轨迹." But careful: We are doing SFT/KD from teacher. Negative signals maybe use DPO/RL? The user says "若走 (乙) 不能只喂正确轨迹." We can incorporate: "(乙) 若只做 SFT on teacher correct traces, ignore 2505; at minimum include failed traces with error labels or use negative-signal training." But the next lever maybe (乙) structured blueprint. Need mention in design. Could be part of Q3 or Q7. Let's include: "训练数据不能只留正确轨迹；负轨迹至少作为对比/拒绝样本或标注错误类型." But if we are using teacher-generated traces, teacher may be correct? The paper suggests negative signals from student failures. We can say "把 r16/r64 已产生的失败轨迹作为负信号，不要丢." This is concrete.

Need maybe address "文献 2605.21127 loss-masking" - we can say "答案指标可能掩盖轨迹效应; 必须另报 trace valid/empty/truncated and gate命中; but these are proxies, not primary." Good.

Need maybe answer "Q2 (i) prompt mechanism" with "合法新维度" vs "事后挑口径". We can include判据 list. Let's formulate elegantly.

Potential final structure:

```
先给总裁：
- Q7：重开 (乙)，唯一结论；形状取 (b) 结构化蓝图，取代 (a)。
- 因此 Q1：下一杠杆 = (乙)-b，不是 (丙)，不是锁 v3，不是 rank 正分量独立线。rank 正分量并入 (乙) 子指标；锁 v3 是 (乙) 触红后的 fallback 停止条件。
- (丙)：维持否决。
```

Then Q1-Q7.

Need ensure answer to Q1 "一句话 + 判据". We'll write:

Q1:
"取别的：(乙)-b 训练侧结构化蓝图；rank 正分量不独立立项。(丙) 在 6 规则题=替模型答题、6 语义题=0 覆盖；锁 v3 不是下一杠杆而是触红后停止；rank 正分量是 net negative 下的单题/口径依赖，单独做会改靶。判据：唯一干预类能同时保持 eval prompt/scorer/靶不变，且让模型权重在 held-out 中性门上学会 |t|<1 门，而非在题面外读 oracle."

Q2:
"重述规则句在 eval prompt：判为事后挑口径/提示轴复辟，除非满足 5 条... 合法位置在训练轨迹。判据：若只提升 6 规则缺口且 oracle 规则逐字在题面，语义 6 不动，即为任务简化；若机制是权重级绑定且跨 v1/v2/两臂可复现，才算新维度."

Q3:
"若走 (丙)，训练线只能配套 (乙)-b：改 teacher response 加顶层 `_trace`，内容 gate→sign→action；判 frozen scorer + trace valid/trunc + held-out 中性门。若不做，违反指令③."

Q4:
"红判据：预注册一个 held-out |t|<1, te>0, gold=中性 的 cl_tsign 输入。冻结 seed/MAX_NEW。若 (乙)-b 后 final JSON 非中性且 `_trace` 无 gate 步/空/截断，则该杠杆核心机制被一条输入弄红。另一条：单 JSON 解析失败（truncated/extra braces）即契约形状红。"

Q5:
"(丙)优于锁v3 为假的可观测：在 6 语义缺口 coverage=0；在 6 规则缺口，屏蔽题面逐字规则或禁止 oracle 抽取后增益归零回 base；或 (丙) 输出与 oracle 11/11 1:1 而模型 7/11。任一出现即证明其优势来自替答/任务简化。"

Q6:
"若锁 v3：停止条件=所有轴闭；对 exact 12 缺口，在冻结 scorer/prompt/target 下，任何非 oracle 权重级干预预注册复跑两次无增益或触 Q4 红；无新证据重开闭轴。锁 v3 只停优化，不停指令②审计；否定检查作为独立 audit 线继续，若推翻闭轴再解锁。"

Q7:
Detailed. Need maybe break into "裁" and "形状". 

Let's write Q7:

```
Q7 裁：round-64 裁掉 (乙) 不站得住。唯一结论：重开 (乙)，取 (b) 结构化蓝图，不是 (a) 散文；输出契约保持裸 JSON。
理由：
1. 腿①契约冲突已被 new probe 证伪：顶层 `_trace`/`reason` 四类 scorer 全过；只需不塞 fields、不吐花括号裸文。
2. 腿②提示面脚手架：该文件第37行自己把 (乙) 定义为权重级训练轨迹，明确排除输入侧脚手架；用第53行脚手架败法否决 (乙) 是内部不一致，且未测权重级。
3. 文献：2605.02028 说 prompt/tool/capacity 不救，指向权重级；2505.24850 说负轨迹有训练价值；2512.17053 同型结构化输出任务，结构化 CoT +8.1；2604 风险限于 teacher trace 风格，答案 key 是 gold；2605.21127 要求另报轨迹结构指标。
```

Then contract:
```
输出契约：最终仍是单个 JSON 对象；required keys 不变；轨迹只放顶层 `_trace`（或 `reason`）；禁止放 fields 子字典；禁止 JSON 外散文/花括号；`_trace` 预算 ≤ 40 tokens 或按 MAX_NEW=256 实测留出余量。若 evaluator 有 no-extra-key 断言，则在打分前剥离 `_trace`，但不得改 required keys/answer。训练 loss 必须覆盖 `_trace`，否则不在通路。
```

Then shape:
```
形状： (b) 取代 (a) 作为主臂；(a) 可作零成本负对照，但不得等 (a) 平后才升 (b)。判据：若 (b) 在同一预算下 valid trace ≥90%、截断 ≤10%，且 held-out 中性门命中 ≥3/4（或比 base 多 2/4），而 (a) 不显示门绑定，则 (b) 胜；若 (b) 截断/空/无门步骤或中性门 ≤1/4，则结构化蓝图形状不成立。
```
Need maybe "≥3/4" is threshold. But user said "结论不随口径变就不该事后挑口径". We pre-register. Good.

Need maybe mention "negative signals": "训练数据不要只喂正确轨迹；把 r16/r64 失败轨迹作为负信号/拒绝样本，至少不能丢弃." Add.

Need maybe mention "Q1-Q7 relation": "Q7 重开 ⇒ Q1 已定；不是两个都可以。若 (乙)-b 触 Q4 红，才转 Q6 锁 v3."

Need maybe mention "rank positive component": "rank 正分量并入 (乙)-b 的 `_trace` 子步骤：对 tool_call 表题 trace 必须显式 `read_table→copy`；判 held-out 同类，不看 to_0039 单题。若只在 to_0039/to_0005 好看，则判为过靶." This is good. Put in Q1 or Q7.

Need maybe address "Q1 options: 别的" explicitly. Yes.

Need maybe mention "⛔ 别顺着我" - we can be decisive. "我不选你倾向的 (丙)."

Let's ensure no contradictions:
- We say Q1 = (乙)-b. But Q1 asks "rank 消融(甲)到期后，下一杠杆取哪条". Q7 asks if (乙)重开. If Q7重开, Q1 = (乙). Good.
- Q3 asks "若走 (丙)，训练继续落在哪条线". We say if走 (丙), training line is (乙)-b. But since we don't走 (丙), this is conditional.
- Q6 "若最终就是锁 v3". We give stop condition. But our main choice is (乙). Good.

Need maybe mention "停/锁 v3" relation to user instruction②. We can phrase.

Let's think if there is any alternative: Could the correct answer be "锁 v3" because (丙) and (乙) both weak? But evidence strongly points to (乙) reopen. User likely expects us to overturn their (丙) tendency and choose (乙) structured. They provided new evidence specifically to challenge round64 rejection of (乙) and ask Q7. So yes.

Need maybe mention "Q2 prompt mechanism: calibration literature says context-only can reshape but heterogeneous. This doesn't force reopening prompt axis because heterogeneity and our task is single-step structured output; prompt restatement is not new capability. The legitimate mechanism is training trace." Good.

Need maybe mention "判据粒度不得粗于事实粒度" - our Q4 one input is fine. Q5 observable per family/coverage. Q7 thresholds per item. Good.

Need maybe mention "代理量当锚点双向错" - trace metrics as secondary. We'll include.

Need maybe mention "一条不在通路(且没喂靶)的断言=不存在" - For (乙), if trace not in loss, no effect. We'll include.

Need maybe mention "半个修复比没有修复更误导" - We can say "不要把 (丙) 作为 half-fix; if (丙) only rule gaps, it's task simplification." Good.

Need maybe mention "轮次号大≠更权威" - We can say "以本轮新证 + 被喂全的那轮为准; round64 的定义自相矛盾." Good.

Let's draft final answer in Chinese, with headings. Desired oververbosity 5, but this is complex; we can be thorough but not too long. Need maybe around 2500-3500 Chinese chars? The user expects detailed. We have enough.

Let's ensure no "如果效果好" phrasing. Use concrete.

Potential final:

```
先总裁，避免并列：
Q7：重开 (乙)，唯一结论；形状取 (b) 结构化蓝图，取代 (a)。
因此 Q1：下一杠杆 = (乙)-b，不是 (丙)，不是锁 v3，不是 rank 正分量独立线。锁 v3 是 (乙)-b 触红后的停止条件；rank 正分量并入 (乙) 的 tool_call 子步骤。
```

Then Q1-Q7.

Need be careful in Q1: "一句话 + 判据". We'll write one sentence then判据.

Let's elaborate Q1:
"下一杠杆取 (乙)-b：训练侧结构化推理轨迹，让模型权重学会 `gate(|t|<1)→中性` 与 `sign(te)→动作`；不是 (丙)、不是锁 v3、不是 rank 正分量独立线。判据：只有这条在 eval prompt/scorer/target 不变下，能把 6 个规则缺口的题面规则从『外置 oracle』改成『模型自算』； (丙) 在语义 6 题覆盖 0，在规则 6 题=替答；rank 正分量是 Δmacro<0 下的单题/口径依赖，单独立项即过靶。"

Q2:
"给判据...". We'll list 5 criteria.

Q3:
"若走 (丙)，训练线只能是配套 (乙)-b...". Good.

Q4:
"红判据...". Good.

Q5:
"可观测...". Good.

Q6:
"停止条件...". Good.

Q7:
Detailed.

Need maybe include "负轨迹" in Q7. Add:
"训练数据不丢 r16/r64 失败轨迹；至少作为负例/拒绝样本，因为 2505.24850 明确丢弃错误轨迹是浪费。"
Also "loss masking" maybe:
"不要只 mask 掉 `_trace` 只训答案；那样 (乙) 不在通路。2605.21127 的 loss-masking 是缓解 collapse 的手段，不是让你把 trace 从 loss 里删掉。"
This is a strong point. Include.

Need maybe mention "答案指标掩盖轨迹效应": "主判仍看 frozen scorer final JSON；另报 `_trace` valid/empty/truncated 率，但不能用代理量替代答案."

Need maybe mention "MAX_NEW=256": "`_trace` 必须短，预注册 token 上限；若截断 JSON，判红."

Need maybe mention "structured blueprint content": e.g.,
```
_trace: "gate:|t|<1? yes; sign_te: +; action: neutral"
```
or for tool_call: "read_table: 399005; copy: 399005". Keep short.

Need maybe mention "for semantic gaps": If (乙) cannot cover, don't claim. "语义 6 题仍按已闭轴；除非新证据，不把 (乙) 当语义杠杆." This is important. Add in Q1 or Q7: "合法靶先限 6 规则缺口；语义 6 题不在本轮 (乙) 承诺内." But the user asks next lever after (甲) expiry; maybe (乙) should target 6 rule gaps. We'll state.

Need maybe mention "rank 正分量 to_0039": "把它作为 (乙) 的子指标：tool_call 读表/复制。若 (乙) 在 held-out 表题提升且 classify 不降，保留；若只在 to_0039 3/3，判为过靶." Good.

Need maybe mention "锁 v3" stop condition and user instruction②. "锁 v3 不是不查否定；指令②的否定检查继续，但不进入提分循环." Good.

Let's compose final. Need avoid too much verbosity? The user asked detailed. We'll include all.

Potential final answer:

```
先裁总：Q7 重开 ⇒ Q1 已定，不是三选一。
...
```

Let's write in Chinese. Ensure no markdown table? Maybe headings.

Double-check Q2: "校准文献说【可被 prompt 重塑】—— 这与「提示轴已闭」直接顶。重述 cl_tsign 规则句的【机制】(不只是「有/没有」)，是【新维度的合法杠杆】，还是【事后挑口径】(改题面当提分手段)？给判据。"
Our answer: "在 eval prompt 重述 = 事后挑口径; 在 training trace = legitimate." Need maybe say "如果重述的是机制变量（例如显式门）且预注册、对 12 题统一、不看 gold，可能算诊断，但在本子线已不够开新杠杆，因为题面已含规则；它只能解释注意力绑定，不能作为提分手段." Good.

Q3: "若走 (丙)，用户指令③的「训练继续」落在哪条线？给一个具体到「改什么、判什么」的动作。" Our answer: "改 teacher response 加 `_trace` structured; 判 frozen scorer + trace metrics." Good.

Q4: "给所选杠杆一个可证伪判据(能被一个输入弄红)." Our answer: one input. Good.

Q5: "什么可观测会证明「(丙) 优于 锁 v3」是错的？" Our answer: coverage 0 on semantic; gains vanish when denying题面 rule. Good.

Q6: "若最终就是锁 v3：写出停止条件，并说清与用户指令②还在查否定如何并存." Our answer. Good.

Q7: "唯一结论 + 可证伪判据 + 输出契约 + 形状 (a)/(b)." Our answer. Good.

Need maybe note "Q1 一句话 + 判据" and "Q7重开与Q1关系". We'll explicitly say: "Q7 重开，所以 Q1= (乙)-b；不是并列。若 Q7 不重开，才谈锁 v3。我的裁是重开." Good.

Let's ensure no "如果效果好". We use "若...则" which is conditional but not "如果效果好". That's okay.

Need maybe mention "先读它自己声明的规矩" - We cite round64 file lines. Good.

Let's produce final.
