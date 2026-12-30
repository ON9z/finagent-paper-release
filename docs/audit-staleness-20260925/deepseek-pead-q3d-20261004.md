# DeepSeek 咨询（2026-10-04）：**PEAD 残项收口最后一条阻塞 —— Q3d 缺公告时分**

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 喂进去的实测**本笔已自核**（今日现场跑三个免费通路 + 库内普查，数字见提问段）。
> ⚠ 触发点：用户授权「裁决/设计/冻结类 ⇒ 先分析 → 外部顾问 → 决策最优 → 执行到底」。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。我会按你的判据动手，所以请把「动手条件/停手条件」写清楚。
> 
> 【场景】单人-单机 A 股**量化研究**项目，一个 Agent 维护。有一份**事件研究**（PEAD：盈余公告后漂移）
> 的**「残项收口」审计程序**：早前一份外部评审列了 11 项（5 条缺陷 + 4 项独立复核 + 2 项已裁「不在范围」），
> 逐项做完全部有落点即算「闭行」。
> 
> 【闭行硬门（逐字，来自那份外部评审的计划）】
> 「若 D-5 对账残差非 0，**或 Q3d 输出 `not_computable`**，或任一 hash 变化但无新运行编号，则**不许闭行**。」
> 
> 【Q3d 是什么】第 4 项独立复核 = 给**每一条事件**判定它是「盘前 / 盘中 / 盘后（或非交易日）」发布的。
> 该评审给的完成判据逐字：
> 「100% 事件有 `pre/intra/post/unknown`；`unknown` 必须有缺料原因；**分类规则来自预注册/外部定义**；
> 不进入主判决。**若已落盘无公告时间戳 ⇒ 输出 `not_computable`，闭行判据②未满足**」。
> （其余三项独立复核 Q3a/Q3b/Q3c 已完成；5 条缺陷也都已做完勘误/只读落点。）
> 
> 【已实测（今天现场跑的，⭐ 三个免费通路）】
> 1. 巨潮资讯（cninfo）公告检索 API 的 `announcementTime`（毫秒时间戳）→ 转东八区后
>    **72/72 条定期报告公告全部 = `00:00:00`**（3 只股票 × 4 类定期报告 × 2017–2026）。
> 2. 深交所**官方**公告 API 的 `publishTime` → **50/50 条 = 「… 00:00:00」**。
> 3. `akshare` 的巨潮定期报告接口 → **55/55 条**「公告时间」字段长度 = 10（**仅到日**）。
> 4. 上交所那条通路我测了，**返回 0 条** ⇒ 记「**未核**」，⛔ 不写「上交所没有」。
> 5. 本地库里确有一张公告表（3,109 行 / 592 只 / 2026-05-23~09-30），有 `publish_time` 列，
>    但 **3,109 行全部长度 10（仅到日）**，且与 `ann_date` **逐行相同**。
>    ⚠ 我此前在报告里写过一句「**全库扫『含 ann_time/pub_time/announce_time/disc_time』的列名 = 0 命中**」——
>    ⭐ 事后自查发现它是**猜词扫描**：列真名叫 `publish_time`，**不含** `pub_time` 子串，所以扫不到。
>    结论（没有时分）是对的，**依据句是误导的**，我这轮要出勘误。
> 
> ⇒ 我的读法：定期报告的公告时间戳，在**测过的免费通路**上都只到「日」。我怀疑这**不是我们没取到**，
> 而是**交易所的「披露日」本身就是日粒度**（巨潮由两家交易所共同运营，深交所官方 API 与它可能**共享同一个因**）
> ⇒ 那三条通路**可能是「假独立」**（我自己的规矩：换通路复核**只有换掉共因才算数**）。
> 
> 【我的四个可选方案（请批判，并给出你推荐的唯一一个）】
> (A) **维持 `not_computable`**，把依据从「本库没这个字段」升级为「测过的免费上游都不带时分」+ 写明未核通路。
> (B) **规则替代**：若 A 股定期报告被**交易所规则**要求在**非交易时段**披露（需从一手规则文本核实），
>     则分类可由**规则**给出（完成判据确实写着「分类规则来自预注册/**外部定义**」）
>     ⇒ 100% 事件 = `post` 或非交易时段，`unknown = 0`。
>     ⚠ 我担心这是「**拿手里的规则去凑一个自己想要的答案**」。
> (C) **替代检验**：不问「什么时候发的」，改测「**事件当日 T 的收益是否已反映盈余意外**」
>     （若未反映 ⇒ 支持盘后发布 ⇒ 支持现有 T+1 进场）。
>     ⚠ 我自己认为它被 **PEAD 自身的慢扩散**混淆（就算盘前发布，T+1 之后仍会漂移）
>     ⇒ 我怀疑这是「**拿代理量当锚点**」（代理在两个方向上都会骗我），请判。
> (D) **改硬门的规则**：它是我自己登记的一条判据（来自外部评审计划，**⛔ 不是用户裁的**）。
>     若 Q3d 的缺料是**世界本身**的性质（而非我们没去取），那这条硬门等于让整条审计**永远关不掉** ——
>     而「**没有做完判据的条目结构上永远关不掉**」正是我记忆里一条明确的病。
> 
> 【约束（⛔ 硬）】
> · 项目处于「**机制冻结**」：⛔ 不新增守卫/闸/条目，⛔ 不生成待办。
> · 「**关记录**」（关格 / 写库 / 解冻）**归用户**；我只有「**做事**」的授权（补分析 / 修 / 勘误 / 只读复核）。
> · 用户已关闭「买数据」，**只许免费途径**。
> · 我自己的规矩：⛔ 不写生产库；⛔ 不打印凭据。
> 
> 【请回答（逐条，短）】
> 1. A/B/C/D 里你推荐哪个（或哪个组合应按什么顺序），为什么？
> 2. 若选 B：**判据**是什么才不叫「凑答案」？（例：规则必须来自哪一级文本？必须逐字引用？必须可复跑？）
> 3. 若推荐 D：改这条硬门算不算「**改判据以迎合结果**」？那条边界在哪？
> 4. 这一轮我该**产出什么工件**、在**哪一步停下**（「关格归用户」的边界）？

### 结论（`content`）

结论：**唯一可执行推荐 = A**。  
B 只能作为 A 之后的“条件性只读核规”，不能直接拿来闭行；C 弃；D 不自行改，只出裁定包给用户。

1. **A/B/C/D 取舍**
- **A：推荐落点。** Q3d 维持 `not_computable`，依据升级为：测过的免费上游均只到日；上交所记“未核”，不写“没有”。
- **B：不直接采用。** 现判据最后一句是硬覆盖：**“无公告时间戳 ⇒ not_computable”**。除非评审/用户明文澄清“外部规则可覆盖此句”，否则 B 不能自行把 Q3d 改成 computable。
- **C：弃。** T 日收益是否反映盈余意外，不能判定发布时间；会被 PEAD 慢扩散、意外度量误差同时污染。代理量当锚点，双向都会骗。
- **D：不由我改。** 最多产出“硬门结构性死锁说明”，交用户裁定。改硬门归用户/评审，不归执行 Agent。

2. **若走 B，什么才不叫“凑答案”**
必须同时满足：
- 来源是**一手正式文本**：交易所/证监会规则、交易所信息披露指引；非二手文章、非经验说法。
- **逐字引用**条款，带文号/版本/生效日/URL/存档 hash。
- 条款必须明确：定期报告在**收市后/非交易时段**披露，或给出可映射到 `pre/intra/post` 的明确时段。
- 覆盖本样本全部事件类型与年份：2017–2026、3 股 × 4 类定期报告。
- 可复跑：事件清单 → 规则映射 → 输出 `pre/intra/post/unknown`；`unknown=0` 必须由条款推出，不是默认。
- 必须不进入主判决，且需用户/评审明确允许它覆盖“无时间戳⇒not_computable”。

3. **若谈 D：改硬门算不算迎合结果**
- **算**：因为现场跑出 `not_computable`，所以把“Q3d 输出 not_computable 不许闭行”删掉/降级。
- **不算的边界**：能独立证明原判据存在定义错误或不可能前提，且该证明不依赖“想闭行”；由用户/评审重新裁定；保留新旧版、运行编号、影响面。
- 执行 Agent 不能自批改判据。

4. **本轮工件与停手**
产出：
- Q3d 只读报告：结果仍 `not_computable`，依据升级。
- 勘误：把“扫含 ann_time/pub_time/... = 0 命中”改为“列名 `publish_time` 存在，但 3109/3109 仅到日；原依据句误导”。
- 假独立说明：cninfo / 深交所 / akshare 可能共享“披露日=日粒度”共因。
- 未核项记录：上交所返回 0 条 ⇒ 记“未核”，不写“不存在”。
- 可选：B 的一手规则核验草案，只判定是否满足外部定义，不直接替换 Q3d。
- D 死锁说明：Q3d 不可计算触发硬门，闭行不可做；改判据需用户裁定。

停手：
- 只读/草案落盘后停。
- 不写生产库、不关格、不改硬门、不新增守卫/闸/条目、不生成待办。
- 若任何改动产生 hash 变化，给新运行编号；否则保持只读。
- 关记录、改判据、解冻，归用户。

### 推理链（`reasoning_content`）

我们需要回答用户中文。要求：直接给结论与可执行形状，不要长篇推理。逐条短。需要批判四个方案，推荐唯一一个或组合顺序。要针对他们场景。必须遵守：机制冻结，不新增守卫/闸/条目，不生成待办。关记录归用户，只有做事授权（补分析/修/勘误/只读复核）。不写生产库，不打印凭据。免费途径。需要明确动手条件/停手条件。

We need evaluate A/B/C/D. We need likely recommend A + 勘误 + 记录未核？ 但用户要求推荐唯一一个（或组合按顺序）。 Need think deeply. The hard gate: if D-5 residual nonzero, or Q3d outputs not_computable, or any hash change without new run id, no closure. Q3d completion criteria: 100% events have pre/intra/post/unknown; unknown must have missing data reason; classification rules from pre-registration/external definition; not enter main verdict. If landed no announcement timestamp ⇒ output not_computable, closure criterion ② unsatisfied.

They tested free sources, timestamps only date. Local table only date. Thus Q3d not_computable. D-5? not mentioned maybe done. So hard gate blocks closure. The options:
A maintain not_computable, upgrade evidence to tested free upstream lack time + unverified paths.
B rule substitute: if periodic reports required disclose non-trading time by exchange rules, classification by rule (external definition) ⇒ 100% post/non-trading, unknown=0. Worry凑答案.
C alternative test: T returns reflect earnings surprise? Confounded by PEAD. Likely reject.
D change hard gate: because impossible due to world, gate forever blocks. Is changing criterion to suit result? There is boundary.

We need decide recommendation. Given constraints and hard gate from external review, not user. But user says hard门 is from external review plan, not user. They cannot close records anyway. They can do analysis and errata. Need maybe recommend A as current output, plus B as conditional if and only if one can get primary rule text saying periodic reports must be disclosed in non-trading hours? But does such rule exist? A-share periodic reports are usually disclosed before trading? Actually Chinese listed companies periodic reports: annual report within 4 months, Q1/quarterly etc. Disclosure time? Exchange rules may require periodic reports disclosed on designated website and media; often after 3pm? Let's recall. SSE/SZSE rules: "上市公司定期报告应当在指定媒体披露，且披露时间不得晚于..."? For periodic reports, maybe disclosure after market close? I know in China, listed company announcements are published on exchange website at noon or after market close? There is "信息披露时段" maybe 15:00-19:00? Actually SSE info disclosure: announcements submitted before 15:30? Let's think. Many announcements appear after market close, some before market open, some during lunch? Periodic reports often released after market close (evening) or before market open. The exchange rules may say "定期报告应当在每个会计年度前3个月、9个月结束后的1个月内..." not exact time. There is "上市公司应当确保在第一时间将公告文稿和相关备查文件报送本所，并经本所登记后披露。公司不得以新闻发布或答记者问等形式代替信息披露。" Timing? SZSE "上市公司应当在交易日收市后至次一交易日前，或非交易日的指定时段..."? Hmm.

But user wants direct answer, not long. We should not falsely assert B's rule exists. Since they haven't verified primary rule text. B could be acceptable if external definition from exchange rule explicitly gives classification and time bucket, not if infer "periodic reports must be non-trading so post." Need require primary source: exchange listing rules / disclosure guidelines, exact article, version/date, retrievable URL, and mapping pre/intra/post/unknown. Also if rule says "periodic reports shall be disclosed outside trading hours" and covers these events, then using rule to set category is not凑答案; it's satisfying "分类规则来自外部定义." But if rule only says "disclose on websites" or "after 15:30" for submissions, not actual timestamp, maybe not enough? The completion criterion expects per-event classification. If rule universally assigns all periodic reports to post/non-trading, then 100% events have post/non_trading? The allowed labels are pre/intra/post/unknown, not non_trading. They said "盘前/盘中/盘后（或非交易日）". Might map non-trading to post? Need clarify. If event date is non-trading, maybe label unknown? Actually criterion says pre/intra/post/unknown, so non-trading maybe post? They mention "或非交易日" in Q3d description. The completion criteria has pre/intra/post/unknown. If rule says periodic report disclosure must occur after trading hours on disclosure date, then label post. If disclosure date is non-trading, maybe post? Need not overcomplicate.

D: Changing hard gate? The hard gate is from external review plan. They cannot change user-owned? They say it is self-registered, not user裁. But "机制冻结" says no new guards/gates/items, but changing existing? Maybe not allowed? Also "关记录归用户". They could produce an errata/analysis showing gate unsatisfiable due to world, but not change it. The boundary: Don't change criterion after seeing output to make it pass. But if the criterion's premise is factually impossible and the evidence shows it, you can report "硬门不可满足/结构性死锁" and ask user to revise; you don't self-modify. The boundary is: revision is based on an independently verified impossibility/definitional error, pre-existing before results, preserves auditability, and does not flip not_computable to pass. If you change because you want closure, that's迎合. If change from "must have timestamp" to "rule-based classification allowed" because criterion already includes external definitions? That's B not D. D would be "remove Q3d not_computable blocks closure" which is changing acceptance to fit result. Should not self-execute. Could recommend D as escalation? But user asks recommend唯一. We need decide.

Let's parse constraints: "机制冻结：⛔ 不新增守卫/闸/条目，⛔ 不生成待办." D is changing hard门 rule, not new guard? But still altering mechanism maybe not allowed. "关记录归用户；我只有做事授权（补分析/修/勘误/只读复核）." So cannot change hard gate. Thus D not executable by agent. Could recommend D only as user decision? But answer should be executable within authority. We can recommend A as the only defensible executable now. Then if B's primary rule verification succeeds, produce a supplemental analysis that Q3d may be computable by external rule; but don't self-close. However user asks "A/B/C/D里你推荐哪个（或哪个组合应按什么顺序）". We can say: 推荐 A 为当前落点；B 只作为条件性后续只读核规（若成功，产出“可替代分类依据”提案，由用户决定是否关格）；C 否；D 不由我改，最多出结构性死锁说明给用户。 But they want唯一一个. Hmm.

Need maybe answer "推荐 A（升级依据+勘误+未核通路），不选 B/C/D 作为闭行手段。若你坚持要唯一闭行路线，则先做 B 的只读一手规则核验；只有满足判据才可把 Q3d 从 not_computable 改为 rule-based computable；否则仍 A。" That might be combination with order.

But the hard门 says if Q3d outputs not_computable,不许闭行. If B succeeds, Q3d outputs not not_computable; closure possible. Is B legitimate? Completion criteria explicitly says "分类规则来自预注册/外部定义". So if external definition says all periodic reports are post, then Q3d can output post for 100% without timestamp. That satisfies "分类规则来自外部定义". But the latter sentence "若已落盘无公告时间戳 ⇒ 输出 not_computable，闭行判据②未满足" seems to say if no timestamp, must not_computable. Wait conflict: completion criteria includes "分类规则来自预注册/外部定义"; but then "若已落盘无公告时间戳 ⇒ 输出 not_computable". How to interpret? It says if landed no announcement timestamp => output not_computable. That seems specific: no timestamp means not_computable, regardless of rule? But maybe "已落盘无公告时间戳" means in local data? They have no timestamp. The criterion says if no timestamp, not_computable. Then B would violate explicit hard criterion. Unless external definition can classify without timestamp, but the sentence says no timestamp => not_computable. The user says completion判据逐字: 「100% 事件有 pre/intra/post/unknown；unknown 必须有缺料原因；分类规则来自预注册/外部定义；不进入主判决。若已落盘无公告时间戳 ⇒ 输出 not_computable，闭行判据②未满足」. That indeed mandates not_computable when no timestamp. So B may be disallowed by the criterion itself, even if external rule exists, because "若已落盘无公告时间戳 ⇒ not_computable". But maybe "已落盘" refers to Q3d's required input if expected timestamps absent; if using rule, no need timestamp? The "若...无公告时间戳" is conditional. If no timestamp, output not_computable. It doesn't say unless rule. So B would be bypassing. Need mention: B cannot override the explicit no-timestamp => not_computable clause unless the criterion's "分类规则来自外部定义" is interpreted to allow no timestamp. But since the hard门 includes Q3d output not_computable blocks closure, B is likely not allowed under current wording. However the user asks critique. We should point out: B is only legitimate if you first get an external definition that **defines the classification for these events without timestamp** AND the review criterion's no-timestamp clause is not a strict override. But it reads as strict override. So B likely not allowed; or need user/评审 to clarify. Since user says not to change criteria. So recommend A.

C definitely confounded. D: gate forever unsatisfiable. But D is about changing hard gate. Since hard门 from external review plan, not user. The agent cannot change. Could document "结构性死锁" and ask user. But if the gate is self-registered and not user裁, maybe agent can amend errata? Yet constraint机制冻结 and关记录归用户. Also "闭行硬门"来自外部评审计划, not user. The agent has authority to修/勘误/只读复核, not change gates. So D not executable. Maybe if D is "改硬门规则", that is changing audit criterion to fit result; not allowed by agent. Boundary: revise only if source plan itself has clerical/definitional error, with pre-existing evidence, and user approves; not if evidence of impossibility after running Q3d.

Need answer four bullets short. They want "动手条件/停手条件". Need include in answer maybe after each. We can structure:

1. 推荐：A 作为唯一可执行落点；B 只做“条件性只读核规”，不用于本轮闭行；C 弃；D 不由我改，最多出“死锁说明”交用户。
   - 若 B 核到一手规则逐字且能覆盖全部事件，才可另起运行编号产出 Q3d 的 rule-based 替代结果；否则停 A。
   - 动手：更新 Q3d 依据、出勘误、列未核通路；不写生产库。
   - 停手：工单/报告落盘为只读/草案；不关格、不改硬门、不生成待办。

But they ask "若选 B：判据是什么才不叫凑答案？" Need answer even if not chosen. Provide criteria:
- 文本层级：交易所业务规则/信息披露指引/证监会规章等一手正式文本；或交易所官方公告 API 文档? Not secondary blog.
- 必须逐字引用条款，含文号/版本/生效日/URL/存档 hash。
- 必须明确说定期报告在交易日收市后（或非交易时段）披露，或明确披露时点/时段；不是“应当及时”这种模糊。
- 必须覆盖本样本的事件类型（年报/季报/半年报等）和时间范围（2017-2026）。
- 必须可复跑：抓取/解析/映射脚本，输入事件清单，输出 pre/intra/post/unknown。
- unknown=0 的理由来自条款，不是默认。
- 不进入主判决；若条款只给“应”，未给“实际”，只能算外部定义规则，不是实测时间戳；需评审明文允许覆盖 no-timestamp=>not_computable。

But if completion criterion says no timestamp => not_computable, B likely fails. We can say "按现逐字判据，B 不成立，因为最后一句是硬覆盖。"

3. If recommend D? We likely don't recommend D. But they ask "若推荐 D：改这条硬门算不算...边界". We can say "不推荐 D；若你问边界：算改判据以迎合结果，除非..." Need answer.
- 算，若理由是“现在跑出 not_computable，所以把 not_computable 从硬门拿掉”。
- 不算，若你能证明原判据有定义错误/不可能前提，且该证明独立于期望闭行，并且由用户/评审重新裁定，保留旧版和新版、运行编号、影响面。边界是“改的是事实认定错误，不是结果阈值；且不能由执行者自批。”

4. Artifacts and stop:
- 工件：
  1) Q3d 现状只读报告：not_computable，依据升级：cninfo 72/72, SZSE 50/50, akshare 55/55, local 3109/3109 date-only; SSE 未核（0条，不写不存在）。
  2) 勘误：修正“猜词扫描=0命中”的误导句，改为“列名 publish_time 存在但全到日；未做全列语义扫描”或类似。
  3) 未核清单：上交所通路/其他免费官方通路；但机制冻结不生成待办，只作为边界说明? They said不生成待办. But artifact can include "未核通路" as status, not todo. Avoid "待办". Maybe "未核项记录".
  4) 假独立说明：三通路可能共享交易所披露日粒度，不能算独立时间戳来源。
  5) 条件性 B 核规草案（可选只读）：若你要试 B，只做一手规则检索与逐字摘录，产出“是否满足外部定义”的判定；不直接改 Q3d。
  6) 死锁/边界说明给用户：Q3d not_computable 触发硬门，闭行不可做；改判据归用户/评审。
- 停手：在“只读报告/勘误/建议”落盘后停；不写生产库、不改 hash? Wait hash变化? They mention if any hash change but no new run id. If they produce artifacts, need new run notation? They can produce new run编号 if needed. But not write prod. Stop before关格/写库/解冻/改硬门/新增守卫/生成待办. If B rule verification succeeds, stop at producing替代分类结果作为候选，等用户/评审决定是否替换 Q3d output? But Q3d output not_computable is already. Could produce "Q3d-R" new run? The hard门 says if any hash changes but no new run编号 no close. We can say如果产出任何改变 Q3d 判定依据的文件，给新运行编号，避免 hash 变更无编号。 But "不新增运行编号"? Actually they said if hash变化但无新运行编号不许闭行. So if we change, need new run编号. But mechanism freeze doesn't forbid new run? It forbids new guards/gates/items. New run编号 likely okay. But "不生成待办". We can mention.

Need maybe discuss D more. The gate: "若 D-5 对账残差非 0，或 Q3d 输出 not_computable，或任一 hash 变化但无新运行编号，则不许闭行。" If Q3d not_computable due to world, then gate永远关不掉. This is indeed a known pathology "没有做完判据的条目结构上永远关不掉". But the user's options include D change hard门. However hard门来自外部评审计划, not user裁. The user said "它是我自己登记的一条判据（来自外部评审计划，⛔ 不是用户裁的）." Does that mean agent can change it? Maybe because it's agent's own registration, not user裁? But constraints: 机制冻结：不新增守卫/闸/条目. Changing existing hard gate? Not explicitly forbidden. "关记录归用户；我只有做事授权（补分析/修/勘误/只读复核）." Changing a hard gate is not "做事"? It's mechanism. So not authorized. Also closing records not allowed. Could produce "勘误" if the hard gate was mis-transcribed? If external review plan didn't actually say that, then correct. But they said逐字来自计划. So cannot.

Maybe the right meta answer: The gate says Q3d not_computable blocks closure. The correct action is not to try to force Q3d to computable via B/C. It is to report "闭行不可达" due to hard gate. That's A. The user can then decide D. Since user asks for recommendation, we can recommend A and escalate D as user decision. This aligns with authority.

But they ask "A/B/C/D 里你推荐哪个（或哪个组合应按什么顺序），为什么？" We can say: 推荐 A 为落点，顺序：A →（可选只读）B 判据核验 → 若 B 满足且评审/用户允许，才可重跑 Q3d；C 不采；D 不由我执行，只出给用户的裁定包。 That's not "唯一一个" but combination. They allowed "或哪个组合应按什么顺序". So okay.

Need be concise. Desired oververbosity 5; user asks short. We can answer with headings 1-4. Need include "动手条件/停手条件" clearly. Maybe after answer list "动手/停手" global.

Let's formulate.

Need ensure no long推理. Use bullets.

Potential final:

1) 推荐：A 落点；B 只作条件性只读核规；C 弃；D 不自行改，升级给用户。
- A：Q3d 继续 `not_computable`，但依据升级为“测过的免费上游均日至”：cninfo 72/72 00:00:00、SZSE 50/50 00:00:00、akshare 55/55 长度10、本地 3109/3109 与 ann_date 同行日粒度；上交所=未核（0条，不写没有）。
- B：只有一手交易所规则逐字规定“定期报告披露时段为非交易时段/收市后”，且覆盖样本，才可做 rule-based 分类；但现判据最后一句“无公告时间戳⇒not_computable”是硬覆盖，所以 B 不能自行用来闭行。除非评审/用户明文澄清。
- C：弃。T 日收益是否已反映盈余意外不能判定发布时间，受 PEAD 慢扩散和意外度量误差双重污染。
- D：不由我改。最多出“硬门结构性死锁”说明，交用户裁定。

2) B 判据（不叫凑答案）:
- 来源：交易所/证监会一手规则或交易所信息披露指引，非二手文章/口语。
- 逐字条款+文号/版本/生效日/URL/存档 hash。
- 条款必须明确“定期报告在交易日收市后/非交易时段披露”或等价时段，不是“及时/指定媒体”这种模糊。
- 覆盖 2017-2026、年报/半年报/季报等本样本全部事件类型。
- 可复跑：输入事件清单→规则映射→输出 pre/intra/post/unknown；unknown=0 是条款推出，不是默认。
- 且需评审/用户明确：该外部定义可覆盖“无时间戳⇒not_computable”。否则不成立。

3) D:
- 若因为今天跑出 not_computable 就把该硬门删掉/降级，是改判据迎合结果。
- 边界：只有当原判据存在可证明的定义错误/不可能前提，且证明独立于“想闭行”，并由用户/评审重新裁定，保留新旧版、运行编号、影响面，才不是迎合。执行者不能自批。

4) 工件与停手:
- 本轮产出：Q3d 只读复核报告（not_computable）；勘误（“猜词扫描=0命中”改为“列名 publish_time 存在但全到日，依据句误导”）；三通路同因/假独立说明；未核通路记录（上交所 0 条记未核，不写不存在）；可选 B 一手规则核验草案；D 死锁说明给用户。
- 停手：只读/草案落盘后停；不写生产库、不关格、不改硬门、不新增守卫/闸/条目、不生成待办。若任何输出改变 hash，给新运行编号。关格/改判据/解冻归用户。

动手条件/停手条件:
- 动手：只做上述只读工件；B 核规需先满足一手逐字来源。
- 停手：Q3d 仍 not_computable 或 B 规则未逐字覆盖 ⇒ 停，不闭行；B 规则满足但评审未澄清 no-timestamp 覆盖 ⇒ 停，交用户；不得自行把 Q3d 改 computable。

Need maybe mention "不进入主判决" in B. Good.

Need maybe answer "推荐唯一一个" maybe start: "唯一推荐：A。B 只能作为 A 的可选只读补充，不是推荐闭行路径。" That satisfies.

Potential issue: They asked "直接给结论与可执行形状，⛔ 不要长篇推理。" So keep concise. We can use bullet list. Avoid too much explanation. But include necessary. Final should be in Chinese. Use exact terms. No code.

Need ensure not to say "上交所没有". Good.

Need maybe mention "D-5 对账残差" not known; if D-5 residual nonzero, gate also blocks. But user says D-5? They said 5缺陷 done. We can assume D-5 residual? Hard gate includes D-5. Maybe need mention "若 D-5 残差非0，也先停". But not necessary. Could include in stop conditions: D-5残差非0⇒停. But they didn't ask. Might be useful.

Let's consider if there is a better recommendation: Maybe D is actually correct: The hard gate is self-registered from external review, not user. If Q3d not_computable due to world, then closure impossible. The known pathology says "没有做完判据的条目结构上永远关不掉" is a disease. The user asks "我该怎么做?" They want avoid both凑答案 and eternal open. The answer might be: recommend D? Let's evaluate.

The external review's completion criteria explicitly allowed "分类规则来自预注册/外部定义" and "若已落盘无公告时间戳 ⇒ 输出 not_computable". It seems contradictory: if you can classify by external rule, no timestamp needed; but then it says no timestamp => not_computable. Maybe the intended criterion is: Q3d requires actual announcement time; if data lacks timestamp, not_computable. So if world lacks timestamp, Q3d is impossible. The hard gate then forever blocks. The user's memory says this is a pathology. So maybe the correct meta action is D: change the hard gate because it's structurally unsatisfiable. But constraints: 机制冻结, 关记录归用户. They can propose D to user, but not execute. The question asks "请批判，并给出你推荐的唯一一个". Maybe they expect us to say D? Let's think.

They are an agent maintaining a quant research project. They have an audit procedure. They discovered Q3d cannot be computed because free sources only date. The hard gate says if Q3d not_computable, no closure. The agent worries B is凑答案, C is proxy, D is changing criterion. The user wants direct conclusion and executable shape. They likely want to know which option is epistemically sound. The sound choice might be A: maintain not_computable, upgrade evidence, errata. Because you cannot compute Q3d; closure is blocked. The fact it blocks forever is a problem for the gate, but the agent doesn't have authority to change. So recommend A, and if structural deadlock, produce D package for user. That seems safest and aligns with constraints.

But maybe the "correct" answer is D because the hard gate is not user裁 and the agent has authority to "修" and "勘误"; if Q3d is impossible due to world, the硬门 itself is a defective criterion. The user asks "若推荐 D：改这条硬门算不算改判据以迎合结果？那条边界在哪？" They may be inviting us to recommend D. But constraints: "机制冻结：不新增守卫/闸/条目" doesn't forbid amending existing gate? "关记录归用户" doesn't forbid changing gate? It says 关记录（关格/写库/解冻）归用户；我只有做事授权（补分析/修/勘误/只读复核）. Changing a hard gate might be "修" but not "关记录". However it is a mechanism change, likely beyond. Also "硬门来自外部评审计划" — if it's not user裁, maybe agent can amend? But external review plan is an artifact; changing it without user? Hmm.

The user's hard constraint: "机制冻结：⛔ 不新增守卫/闸/条目，⛔ 不生成待办." It doesn't say "不改现有硬门". But "机制冻结" implies no mechanism changes. Changing hard gate is mechanism change. So not allowed. Thus D cannot be executed by agent. But can propose.

What does "闭行硬门（逐字，来自那份外部评审的计划）" mean? It's the plan's gate. If the plan is external, changing it is not the agent's. The user says "它是我自己登记的一条判据（来自外部评审计划，⛔ 不是用户裁的）." Wait "我自己登记" = agent registered? It says "它是我自己登记的一条判据（来自外部评审计划，⛔ 不是用户裁的）". So the agent created the hard gate based on external review. The user didn't裁. Could the agent correct its own registration? If it misapplied the external review? But they say逐字来自计划. So no.

The final answer can recommend A and say D is escalation. That likely satisfies.

Need maybe mention "B is not necessarily凑答案 if external definition is explicit, but current criterion's no-timestamp clause blocks it. So B is not a path now." Good.

Let's refine final.

We need answer逐条，短. Could use numbered list with headings.

Let's draft final:

```
结论：唯一可执行推荐 = A。B 只作“条件性只读核规”，C 弃，D 不自行执行，只交用户裁定。

1) ...
```

Need maybe include "动手条件/停手条件" at end or integrated.

Let's ensure "not_computable" output remains. "Q3d 输出 not_computable" triggers hard gate. We don't close. We produce artifacts. Stop.

Potential issue: They asked "若选 B：判据是什么才不叫「凑答案」？" Since we don't select B, still answer. We can phrase "B 若要成立，必须同时满足..." Good.

Potential issue: "若推荐 D：改这条硬门算不算..." We don't recommend D, but answer boundary. Good.

Potential issue: "这一轮我该产出什么工件、在哪一步停下" We answer.

Let's maybe add "D-5 残差非0" in stop condition: If D-5 not reconciled, also stop. But maybe not needed.

Need not mention "hash变化" except if produce artifacts, assign new run编号. They said if any hash changes but no new run number no close. We can say "若改动落盘，打新运行编号；否则只读不改". Good.

Let's final with concise bullets. No long reasoning. Ensure no "待办" wording? We can say "未核项记录" not "待办". Avoid "TODO". Good.

Let's produce final.
