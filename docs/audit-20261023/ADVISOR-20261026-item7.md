# ⚠ 勘误（写于 2026-10-26 18:54，**晚于**下面这份快照；原文一字未改，原样保留在下）

本节由**当天更晚的实测**触发。与本勘误冲突的以本节为准；
⛔ 本节**不动**顾问的口径意见 —— 只标注**它当时拿到的事实有哪几条已经变了**。

| # | 原文那句（逐字） | 现在 |
|---|---|---|
| ① | F5「同一批 304 道工具调用题，底模 **232/304（76.3%）** → 7B 蒸馏 **304/304（100%）**」 | 今天在同一批 **304** 题上实测：底模 `B_nf4` **186/304 = 61.2%** · 蒸馏臂 s20261019 **292/304 = 96.1%** · 老师 **218/304 = 71.7%**。⚠ 另有一处**原文自相**：这批 304 里只有 **268** 是 `tool_call`（另外 36 = classify/extract/format），而 F7② 自己写的是「同一份 **268** 题的工具选择语料」⇒「304 道工具调用题」名不符实。差因**未核**（候选：判据改过四版 / arm 或 seed 不同 / 构成不同）—— ⛔ 我不把「对不上」写成「原文错」。 |
| ② | Q5「两个训练臂在同一份 **300 题**上都拿到 **300/300**（底座 0/300）⇒ 这把尺子已经分不开剂量了」 | 若那 300 题落在 hv2 上 ⇒ **⛔ 不饱和**：同一把尺、同一天，5 个种子 = **279 / 280 / 290 / 292 / 279**（极差 **13 题**），底模 **186/304**。⚠ 若它指另一份 300 题 ⇒ **未核**。⇒ Q5「饱和之后下一步该怎么做」这个**前提**，至少在一个集合上不成立。 |
| ③ | Q7「这 1095 道…**一道都没被跑过**」 | **已跑了一半**：老师腿 2026-10-26 18:47 跑完 **783/1095 = 71.5%**（3285/3285 `finish=stop` · 零截断 · 零非 JSON）；**学生腿仍未跑**（等 GPU 闸）。⇒ Q7「先取读数还是先训」的答案不变（先取读数），但那读数的一半已经在手上。 |
| ④ | F7⑥ / Q8(b)「剔除 **44/268（16.4%）** 白给后报 224 道的率」 | 今天按**另一个口径**（剥掉「[契约补充]」后题面在训练面出现过）量到 hv2 **26/304 = 8.6%**，其中 **22 行集中在 `formal_twin`（40 行）**，对照家族（老师塌的那两族）基本干净。⇒ 两个数**口径不同**（F7 还要求「训练时那个答案判据会判对」）⇒ ⛔ 不可互换、⛔ 不可相减，**必须并列报**。 |
| ⑤ | Q6「工具选择上的『学生 > 老师』：**没有已发表证据**」 | 文献那句**不变**。⚠ 但**项目内**已有一条读数：hv2 上蒸馏 **96.1%** vs 老师 **71.7%**（+24.4 点）；tc1095 老师 **71.5%** 已出、学生腿待跑。⚠ 该读数带两条硬限定：**26/304 题面重文** + **292 是 5 个种子里最大**（最差种子 **279/304 = 91.8%** 仍比老师高 **20.1** 点）。 |

**另有一条今天才定的措辞，重读 Q5/Q6 时请一并套用**：那 **341** 行新 magnet 训练标签是**手写映射表规则生成**的
（生成器文件头逐字「gold 的 `industry` **一律用申万一级名**」·「⛔ 不联网」），
且训练与评测看到的**工具自述段逐字节相同（969 B）** ⇒ 学生学到的是一个**老师在同一条自述下做不到**的动作
（老师在同族题面上 `contract_collq` 25.0% / magnet 61.7%）；
⛔ 不是「把老师的能力搬过来」。⇒ 任何「蒸馏有效」的措辞都要按这条收窄：这是**人工映射目标微调**。

**仍未做的**：本节 ⛔ 不改任何判决、⛔ 不换臂、⛔ 不改预算。
顾问 8 条回答是否需要重读，取决于 ①②③⑤ 是否触到它那条的依据 —— 我只把差异列出来，⛔ 不替你做取舍。

---

# 顾问（DeepSeek · deepseek-flash）· item 7 · 2026-10-26

**落盘时刻**：2026-10-26T18:02:47（与本写入同一条命令）

> ⚠ 提问已抽象化：⛔ 不含项目内部文件名 / id / 凭据。
> ⚠ 这是**顾问意见**，⛔ 不是判决；采纳前须与本仓读数对拍。

---

## 提问（逐字）

```
你是 LLM 蒸馏与小模型评测方向的资深研究员。下面是一个真实项目的六条**实测事实**（不是估计），
请只基于它们回答 8 个问题。要求每条都写成三段：**结论 / 依据 / 会改变哪个决定**。
依据里若引用论文，必须给 arXiv 编号；若**没有已发表证据**，请逐字写「没有已发表证据」——
⛔ 不要用「一般来说」「通常认为」代替证据。

【设定】老师 = 一个强 API 模型（不可微调、拿不到 checkpoint、拿不到 token 级 logprob）；
学生 = 3B 开源模型（LoRA 可训）；任务 = 中文金融字段抽取，短答案。目标：在学生侧超过老师。

【事实 F1】一族题目（7913 道，单实体归类：给股票名→填所属一级行业），金标与该金融数据库的行业列
**逐条 100% 相同**（实测 2744 个字段，0 不一致）。⇒ 查表即 100%，学生 86%、老师 94%。
【事实 F2】同族多实体版（一题 10 只股票、输出 10 个键）训练语料里**一次都没出现过**（2400 行训练 prompt
全部一题一只）。该格式下逐字段 79.0%，而题级全对只有 2/30=6.7%（k=10）。
【事实 F3】错答形态：完全正确 79.0%，答成**另一个行业名** 18.0%，截短+多写合计 0.3%，
答成"同题另一只股票的答案"只有 22%（串位假设要求接近 100%）⇒ 不是格式坏，是选错了类别。
【事实 F4】另一族（2539 道算术/规则题：成本口径、除权价、涨跌停、T+1、最大回撤、夏普、卡玛、
债券应计、转债溢价、基金申赎、维持担保比例、期权盈亏、时段规则、再平衡）——**74% 从未被跑过**。
但该族题面把契约写死了（"成本口径=移动加权平均""合约乘数 10000"）⇒ 确定性脚本也能满分。
【事实 F5】第三族（7478 道工具调用题）：题面是自然语言，金标是「调用哪个工具 + 参数各是什么」，
含 825 道**近义工具陷阱**（两个近义工具只有一个对）、205 道**不该调用工具**的题。判据已成熟
（支持多合法工具、多合法参数组、禁止参数）。
   已评部分：**343 道**被判过（26208 条记录，ok 97.3%；按 id 取「每次都对」= 256/343）。
   ⚠ 三个限定：模型是 **7B adapter**（⛔ 不是我要的 3B）· **NF4 + greedy + max_new_tokens=256** ·
   这 343 个 id **一个都不在**任何训练 prompt 里（实测 0/343），但它们的**骨架/模板**在训练面出现过
   ⇒ 只能算「同模板新实例」，⛔ 不算分布外。
   另有一份真实对照：同一批 304 道工具调用题，底模 **232/304（76.3%）** → 7B 蒸馏 **304/304（100%）**。
   留出上限：7478 道里 **4659 道（62.3%）** 的 id 出现在训练面；余 2819 道是候选留出，
   其中**骨架级也干净**的只有 **1156 道（86 个骨架）** —— 这 1156 道**一次都没跑过**。
   另：目录 `evals/frozen/` 下那批（800 个 id）同时出现在 `train_prompts.jsonl` 里 ⇒ 目录名与用途相反，**不是留出集**。
【事实 F6】同一份产物有两个读数：逐字段 79.0%，题级全对 6.7%（k=10，独立误差可解释）。
项目此前的报数只报题级。
【事实 F7】我今天补了第三、第四条验漏判据，并且它抓到了一条前两条都放过的真泄漏：
   ① 泄漏机理：两个不同的模板 ID 在同一组 slot 上渲染出**一模一样的题面**。
      ⇒ 「题目 ID 不在训练面」与「模板 ID 不在训练面」两条同时通过，题面却是逐字训过的。
   ② 量到的规模（同一份 268 题的工具选择语料）：题面逐字出现在训练面、**且训练时那个答案
      评测判据会判对** = 44 题（16.4%）；训练教「会判错的答案」= 0 题；题面从没出现 = 224 题（83.6%）。
   ③ 另一份 1156 题的候选留出（ID 级 + 模板级都干净）同口径 = 61 题（5.3%）白给 ⇒ 真干净 1095 题。
   ④ 判据演化里我错了四版才定稿：整串子串查找→剥掉共用契约样板再查→按 ID 跨文件 join 金标→
      **按判据自己的接受语义（多合法工具 / 多合法参数组）比，而不是比金标字符串**。
      最后一版把前版 28 条「冲突」全部证伪（它们是同一个答案的两种写法）。
   ⑤ 已知仍查不出的：同义改写、同槽位不同措辞（逐字匹配看不见）。
   ⑥ 这条订正推翻了项目此前唯一一条「蒸馏有效」的读数口径：那条读数是「底模 76.3% → 蒸馏后 100%」，
      而该语料里 16.4% 是白给分 ⇒ 100% 不能再当「泛化到未见题」的证据。

【事实 F8】就在刚才（17:5x）同一台机器上又出了一例 F6 的**加强版**，这次是灾难级的：
   一个真留出集（与训练面 ID 重叠 0、题面逐字重叠 0，共 190 道、每题 10 个字段、k=10），
   两份产物都写「题级 extract 0/190」。看起来是彻底失败。
   我从原始输出复算：底模**字段级 11.9%**（217/1830），蒸馏臂**字段级 67.2%**（1276/1900）。
   ⇒ 真实提升 **+55.3 个百分点**，而产物里一个「0」把它全部藏起来了。
   算术：per-field 0.672、k=10 ⇒ 题级全对期望 = 0.672^10 ≈ 1.6% ⇒ 190 题期望仅约 3 题全对，
   实测 0 题属正常波动 ⇒ **题级指标在这个 k 下是假阴性机器，不是失败证据**。
   另：产物里底模那份的 `adapter` 字段写着那个蒸馏 adapter 的路径，而它自己的 `arm_definition`
   说「无 adapter」⇒ 同一份产物的两个字段互相矛盾。

【事实 F9】同一台机器上还有一条**三层零重叠**的读数，是目前全项目最干净的一条：
   任务 = 给 10 只股票名，填各自的申万一级行业（31 个类别，k=10，短答案，**知识型非推理**）。
   训练集 3631 题 / 3300 只股票；留出集 2092 题 / 1900 只股票。
   实测三层重叠全为 0：① 题 ID 交集 0 ② 题面逐字交集 0 ③ **股票代码交集 0**。
   在留出的 190 题（1900 个字段）上：底模 11.9%，蒸馏臂 **67.2%**；
   常数基线（一律答最高频类）**10.9%**；模型最常答的 3 个类各约 9%（没有塌向少数类）；
   31 类里中位召回约 68%，最差一类 12.5%（n=8）。
   ⚠ 缺的那一半：**没有老师在同一 190×10 上的同口径读数** ⇒ 「学生 > 老师」尚未可判。

问题：
Q1. 在拿不到老师 pre-RL checkpoint、也拿不到 logprob 的前提下，能否构造出类似 Delta-OPD 的 dense reward？
    候选方案：让同一个老师对「学生答案」与「老师答案」做**成对判定**，用判定差当代理信号。这条路可行吗？
Q2. 「知识缺口（学生完全不会，用老师示范）vs 格式缺口（学生会但吐不出形状，用学生自生成 + 老师判定）」
    这个二分，有没有已发表的反例？特别是对 3B 这一量级。
Q3. 3B 学生 + 强 API 老师，在**知识型（非推理型）**抽取任务上，有没有任何已发表的「学生 > 老师」证据？
    有则给 arXiv 编号；没有请明说「没有已发表证据」。
Q4. 多字段任务的最小合规报数形状是什么？（字段名 + 分母 + k + 逐字段率 + 题级率，够不够？还有别的必备项吗？）
Q5. 两个训练臂在同一份 300 题上都拿到 300/300（底座 0/300）⇒ 这把尺子已经分不开剂量了。
    饱和之后，下一个**有分辨力**的实验该是什么形状？（⛔ 不要建议「加档/加数据量」）
Q6. 给定两族：(a) 表背写族 7913 题（查表即 100%，只需记忆）；(b) 工具选择族 7478 题（自然语言 →
    工具+参数，含近义陷阱与"不该调用"子族）。而「学生超过老师」只在 (a) 上可能由系统（给个查表工具）达到、
    在 (b) 上才是实质能力差：**第一枪该打哪一族里的哪个子族？** 并请判断：
    工具选择上的「学生 > 老师」在文献里有没有任何已发表证据。
Q7. 承接 F5 + F7：F5 那 1156 道「ID 级 + 模板级都干净」的题经 F7 复测后只剩 **1095 道**真干净（61 道白给），
    且**一道都没被跑过**。在这个状态下：**先拿这 1095 道去取读数，还是先训？**
    若先取读数，请指出按 100 个模板逐个报率（每模板约 11 题）会不会让结论完全被噪声主导，
    以及该报什么形状（池化率 + 每模板 n？还是别的）。
Q8. 承接 F7：逐字匹配这一层我做到了，但同义改写、同槽位不同措辞仍查不出。
    (a) 在不调用那个老师模型、也不用人工标注的前提下，有没有**低成本、可证伪**的办法把这一层也关掉？
        候选：编辑距离/字符 n-gram Jaccard 阈值？句向量最近邻？槽位集合相等 + 模板指纹？
        每种都要说清**它的假阴性方向**（什么情况下它会误判为「没学过」）。
    (b) F7 ⑥ 那条被推翻的旧读数，正确的**重报形状**是什么？
        把 44 道白给剔除后报 224 道的率，够不够？还需要报出「白给 44 道上的率」作对照吗？

```

---

## 回答（逐字）

## Q1

**结论**：只能构造“成对判定差”的稀疏/成对代理奖励，不能构造 Delta-OPD 式依赖 token logprob 或可微老师分布的 dense reward。用同一个老师对“学生答案 vs 老师答案”做逐字段成对判定，作为辅助信号可行；把它当唯一奖励或当 dense reward 等价物不可行。

**依据**：F1–F9 的前提是老师不可微调、拿不到 checkpoint、拿不到 token 级 logprob；能拿到的只有最终文本和可定义的接受语义。F5/F7 表明工具调用判据已能支持多合法工具、多合法参数组、禁止参数，因此“逐字段/逐参数成对判定”可以定义得比整题二值更细；但这仍不是 token 级奖励。没有已发表证据证明“老师成对判定差”与 Delta-OPD 式 dense reward 等价。

**会改变哪个决定**：先做小规模校准实验：用已有金标/确定性脚本/成熟判据，测“成对判定差”与真实字段正确率的相关性、位置偏置、老师自偏好、老师自身错误率。若相关性低或老师错误被当奖励，就只在有确定性验证器的子族用成对判定，不用它替代 exact-match 主指标。

---

## Q2

**结论**：作为工程分诊，“知识缺口 vs 格式缺口”二分可用，但不能当已证明穷尽的分类。就 3B 这一量级，我没有找到已发表的反例；更准确地说：没有已发表证据。项目内 F2/F3 本身就是二分容易误判的实例。

**依据**：F2 的多实体版训练语料一次都没出现，表面像“格式缺口”；但 F3 显示完全正确 79.0%，答成另一个行业名 18.0%，截短+多写合计仅 0.3%，答成同题另一只股票答案只有 22%，串位假设要求接近 100%。所以主导错因是“选错类别”，不是“吐不出形状”。针对 3B 量级的已发表反例：没有已发表证据。

**会改变哪个决定**：不要因为“多实体格式未训练”就自动走学生自生成+老师判定；先按 F3 做错因分层：若主要是类别选择错误，就优先修知识/检索/类别判别，格式自生成只处理真正形状失败。若错因分层显示串位或截断占主导，再改训练目标。

---

## Q3

**结论**：没有已发表证据表明 3B 学生 + 强 API 老师在知识型、非推理型抽取任务上能做到“学生 > 老师”。项目内 F9 的 67.2% vs 11.9% 只是学生相对底模提升，不是学生超过老师。

**依据**：没有已发表证据。F9 明确缺老师在同一 190×10 上的同口径读数；F1 里老师 94%、学生 86%，查表 100% 是系统外挂而非学生模型能力。F8/F9 的蒸馏臂提升是相对底模，不是相对老师。

**会改变哪个决定**：在补到老师同口径读数前，不对外写“学生 > 老师”。若目标是超过老师，优先用可验证系统路径（查表、确定性脚本、工具选择接受语义判据），并把“模型能力超过老师”和“系统组合超过老师”分开报数。

---

## Q4

**结论**：字段名 + 分母 + k + 逐字段率 + 题级率不够，只是最低骨架；多字段任务必须再加留出/泄漏审计、判据语义、逐字段分母定义、题级全对定义、基线、分类召回、原始输出复算、arm 定义一致性。否则 F8 的“题级 0/190”这类假阴性会继续发生。

**依据**：F6/F8 显示同一产物逐字段 79.0% 与题级 6.7% 必须并列；F8 中字段级 67.2%、k=10 时期望题级全对约 0.672^10≈1.6%，190 题期望约 3 题，实测 0 题正常，题级 0 不是失败证据。F9 还要求报常数基线 10.9%、31 类中位召回、最差类 12.5%（n=8）。F5/F7 要求报 0/343、0/1156、白给 61/1156 这类重叠审计，以及“同模板新实例 ≠ 分布外”。

**会改变哪个决定**：报告模板改为：每个字段名；逐字段分母=题数×k；题级分母=题数；k 明确是字段数还是采样次数；逐字段率与题级全对率并列；同时报 arm_definition/adapter/precision/decoding/max_new_tokens、ID/题面/实体代码三层重叠、白给泄漏数、常数基线、分类召回、原始输出复算。题目级 0 必须被字段级和期望全对率解释，不能单独作为结论。

---

## Q5

**结论**：不要加档/加数据量；下一枪应换成“天花板以下、成对反事实、带弃权/拒调”的诊断实验。核心不是再测总体 300/300，而是测近义工具对判别、禁止调用、参数约束翻转、多字段 k=10 的全对率与字段率。

**依据**：F5 已有 825 道近义工具陷阱、205 道不该调用、成熟多合法判据；F7 已有 1095 道逐字级干净且没跑过的候选留出；F8/F9 表明 k=10 时题级全对会很低，能保留分辨力。两个训练臂在 300 上都 300/300，说明该尺子饱和。

**会改变哪个决定**：实验形状改为冻结 1095 道干净集，按子族分层，配对跑底模/两个 adapter，主终点设为近义工具对判别一致率、不该调用子族的误调率/正确弃权率、参数组接受率、多字段全对率与逐字段率、最差类召回。若该形状仍饱和，判定尺子不敏感并换诊断任务，而不是再扩训练量。

---

## Q6

**结论**：第一枪打 (b) 工具选择族的“近义工具陷阱”子族；把“不该调用工具”作为同一批的硬闸和次要终点。不要先打 (a) 表背写族来宣称模型能力超过老师，因为查表 100% 是系统外挂。

**依据**：F1 中查表即 100%、学生 86%、老师 94%，系统路径能超过老师但不证明学生模型能力；F5 有 825 道近义陷阱，明显大于 205 道不该调用，且 F3 显示本项目主要错因是“选错类别”，近义陷阱正测这种判别。工具选择上的“学生 > 老师”：没有已发表证据。

**会改变哪个决定**：若近义陷阱子族上蒸馏臂不能稳定超过底模或不能缩小与老师差距，就不把“工具选择已获实质能力”写进结论；转向参数约束/弃权训练。若只在“不该调用”上提升，只报为校准/弃权能力，不报为一般工具选择能力。

---

## Q7

**结论**：先拿 1095 道去取读数，不要先训。它是 F7 后当前最干净的候选留出，一旦训掉就失去干净对照；先冻结、先跑底模和现有各臂，再决定训练。

**依据**：F7 给出 1156 道经复测后 61 道白给，剩 1095 真干净且一道没跑过；F5 的 343 道只是同模板新实例，不算分布外；`evals/frozen/` 那批 800 个 id 同时出现在训练面，不能当留出。按 100 个模板逐个报率、每模板约 11 题会被噪声主导：p=0.5 时单模板二项标准误约 sqrt(0.25/11)≈15 个百分点，逐模板排名不可解释。

**会改变哪个决定**：报数形状改为池化率为主，附每模板 n 和原始分子/分母，不按小 n 模板排名；用 86 个骨架做 cluster bootstrap 给池化置信区间，按近义陷阱/不该调用等预定义子族池化；同时报逐项接受语义下的正确率和白给审计。若池化读数已饱和，再换更硬诊断集；若低，再定训练目标，且不把 1095 当训练集。

---

## Q8

**结论**：(a) 可以做一个“保守离线泄漏检测层”，但不能证明关掉所有同义改写；可用“槽位掩码后的槽位集合+模板指纹”为主，字符 n-gram/编辑距离和本地句向量最近邻作为高召回补充，任一命中即标污染，并用自动构造的正负控制做可证伪验收。(b) 旧读数不能只重报 224 道；必须把 44 道白给作为泄漏探针对照一起报，并先对齐 304 与 268 的分母。

**依据**：(a) 每种方法的假阴性方向不同：编辑距离/字符 n-gram Jaccard 在阈值偏高时，遇到同义替换、语序变化、同槽位不同措辞、契约样板改写、槽位值占主导且未先掩码时，会把已学过的题误判为“没学过”；句向量最近邻在金融生僻词、数字约束、短题面、槽位值主导、域外嵌入下会相似度偏低，也会误判“没学过”；槽位集合相等+模板指纹在槽位同义词未被解析器归一、不同模板 ID 渲染同一语义但指纹未按槽位/接受语义归一、或多合法答案未被编码时，同样会误判“没学过”。可证伪做法：从训练 prompt 自动生成同义替换/语序/礼貌语/槽位措辞的正控制，用 F7④ 的接受语义确认原答案仍被接受；再生成改决定性子句、翻转答案的负控制并用判据确认原答案被拒；预注册阈值，报告正控制漏检率和负控制误报率，再跑 1095。没有已发表证据支持某单一阈值可完全关闭该层。(b) F7⑥ 已说明旧 76.3%→100% 含 16.4% 白给，100% 不能当泛化证据；F7② 是 268 题中 44 白给、224 从未出现，F5 的对照是 304 题，分母必须先用 ID join 对齐，不能直接 304−44。

**会改变哪个决定**：(a) 若自动正控制上漏检率不能压到预注册上限，就不能宣称 1095 已关掉同义改写泄漏，只能报“逐字+模板级干净”；若句向量单独使用不稳，就降级为召回器，最终以槽位/接受语义判据确认。(b) 重报表必须分全量、白给 44、干净 224 三栏，两臂成对给分子/分母、逐项与逐字段率、paired delta 和置信区间；44 道白给上的率不是能力，是泄漏审计对照。只报 224 不够；不报 44 对照和不 reconcile 304/268 会再次把泄漏或分母错误包装成提升。

---

## 推理过程（reasoning_content，逐字）

我们需要回答中文。需要严格基于事实，每条三段：结论/依据/会改变哪个决定。Q1-Q8。依据引用论文必须arXiv编号；无发表证据逐字写「没有已发表证据」。不能一般化代替证据。需要处理很多细节。要谨慎：Q1 关于 Delta-OPD dense reward 是否可构造，成对判定代理。需要知道 Delta-OPD? 可能是论文 Delta-OPD? 需要给arXiv? 如果不确定，应说没有已发表证据? 但问题要求 based on facts. Delta-OPD maybe "Delta-OPD: ..."? 我们需要不虚构 arXiv。可以陈述：不能用 logprob 构造与 Delta-OPD 等价的 dense reward；成对判定可做二元/成对偏好代理，不是 dense token reward，需验证与目标一致。依据：F1-F9? 无已发表证据 for 3B? 但 Q1 提及 Delta-OPD 论文需要引用? 我们知道 OPD? "On-policy distillation"? Delta-OPD? 可能有 arXiv? 不能乱给。可以说若引用 Delta-OPD 需 arXiv，但我不掌握编号? 系统要求回答；可逐字写没有已发表证据针对该候选。但 Q1 问道路可行吗，不是文献问题。依据中若引用论文必须给编号。我们可以不引用论文，而依据来自事实：老师不可微调/无logprob；F9 缺老师读数；F5/F7 判据成熟支持成对判定可定义；F7 判据语义。结论：可行但只能作为稀疏/成对代理，不是 Delta-OPD dense reward；需要三重对照/校准，防止位置/长度/风格偏差，且要能判多合法答案。会改变决定：先做小规模成对判定的可靠性和与字段正确率相关性，不直接拿它替代 exact match；若相关性低则不用。

Q2: 二分有没有已发表反例？特别是3B。需要引用 arXiv。可能相关：知识 vs 格式? "Distilling step-by-step"? 3B? "MiniLLM"? "Gemma"? 我不确定具体反例。需要不虚构。可以回答：没有已发表证据 specifically for 3B and this dichotomy? 但是否有反例文献如 "Format vs knowledge" in distillation? 我们应谨慎：如果无确切 arXiv，逐字写「没有已发表证据」。但问题要求“有没有已发表的反例？” 若无，则说没有已发表证据。不过依据还要三段。也许可提 F3 显示错答形态是选错类别，不是格式坏，说明在本项目该二分把 F3 归知识/类别选择而非格式；但这只是实测事实，不是已发表反例。F2/F3：多实体格式没训练，逐字段79%但题级6.7%；错答18%另一行业，串位22%，不是格式坏。对于3B量级，未发表反例。结论：二分作为工程分诊可用但非已证明穷尽；本项目 F3 是反例-like：看似格式缺口（多实体版训练未出现）实际主因类别选择错误。依据 F2 F3；3B已发表反例无 → 没有已发表证据。会改变决定：先按错因分层，不把一个“多实体未训练”直接当格式缺口用自生成；先做类别选择错误修复/检索。

Q3: 3B + API teacher knowledge extraction student>teacher published evidence? Need answer likely no. Must write no published evidence. Could mention F9 only in-project, no teacher same 190x10, so not judge. Need three段. arXiv none. 结论：没有已发表证据。依据：没有已发表证据；F9 缺老师同口径，不能证明。会改变决定：不要以文献背书；要补老师同口径读数/系统查表作为超越路径。 Must include exact phrase.

Q4: 多字段任务最小合规报数形状。Need specify field name + denominator + k + per-field + question-level enough? Need other required: 题ID/arm/model/adapter/precision/decoding/max_new_tokens/prompt template, 留出定义 & 三层重叠 (ID/题面/实体代码), 白给泄漏审计 (F7), 多合法答案判据语义, 分母 field total, n questions, k (fields or samples?), define per-field denominator (n_questions * k_fields?), question-level all fields correct rate and numerator/denominator, expected under independent errors maybe p^k, constant baseline, per-class recall/confusion, missing teacher arm. Since F8/F9 examples. Also report raw output recomputation audit: artifact fields vs arm_definition consistency; no 0. Need include per-field denominator explicit and question-level. Minimum shape maybe:
- arm_definition exactly (base vs adapter path), model size/adapter/precision/decoding/max tokens.
- Held-out provenance: n q, n fields, k=10 fields; overlap 0 for ID, prompt exact, entity code; leakage白给 count under判据接受语义.
- Field-level numerator/denominator p_field; question-level exact all-fields numerator/denominator p_q; expectation p_field^k and CI/range.
- judge semantics and multiple valid answers, prohibited params.
- constant baseline and per-class recall/median/worst with n.
- paired teacher same set or explicitly missing.
- raw output recompute and inconsistency check.
But question asks field name + denominator + k + per-field rate + question-level rate 够不够？还有别的必备项? Answer: 不够。Need mention k here used 10 fields; not sample k? We can say clarify "k=字段数" vs "采样次数", 不能混用. For multi-field, per-field denominator = 题数×字段数; 题级 denominator = 题数, all fields exact under accepted semantics. Must report per-field and question-level; also per-field macro? Because classes imbalance? F9 median recall/worst. Include per-class recall. Also confidence intervals due small all-correct n. Need "题级 extract 0/190" false negative due p^10; must not report only question-level. Include expected all-correct under independent errors. Good.

Q5: two arms 300/300, base 0/300 saturation. Next discriminative experiment shape, not add档/数据量. Need propose harder test or mechanism probes. Based facts: use near-miss tools/inappropriate no-tool, clean held-out 1095, multi-field k=10, three-layer zero overlap, teacher same set, adversarial matched templates, dose response in capability not saturation. Need shape:
- Preselect/holdout stratified by operational subfamilies: near-synonym tool traps (825), no-call (205), multi-valid/param组, forbidden params, multi-entity k=10. Use 2x2 design: arm (base, distA, distB) × task subfamily; fixed n, paired; measure per-field and per-question, per-class recall, calibration/abstention. Need not teach new data; evaluate on hardest clean set (1095) and no-call/synonym; use items where teacher maybe wrong? To distinguish dose, need ceiling-free metric: partial credit or per-field on k=10, or all-or-nothing at smaller k? Better: evaluate per-field on multi-field with k=10 (not saturated), plus error taxonomy (wrong tool vs wrong args vs should not call) and calibrated confidence; use matched counterfactual pairs (near-synonym tool pair same slots) requiring discrimination; use "should not call" as abstention. Also held-out skeleton clean. Also report learning curve? "dose" but not add data: compare arms under stress. Could propose "discriminative benchmark with ceiling below 100, paired counterfactual and abstention, plus field-level/per-class." Need not suggest data addition. It says after saturation next experiment shape. We can say build a *diagnostic* benchmark, not train more: 2x2 factorial arm × subfamily on clean 1095 plus 205 no-call/825 traps? But those may be in F5; F7 says 1095 clean tool selection. Need if using 1095 includes? F5 7478 includes traps/no-call. Clean subset 1095 after F7. Use it.

Need include "会改变哪个决定": if no separation on near-synonym/no-call, don't claim dose; change training objective to discrimination/abstention rather than more SFT. If separation only on easy same-template, reject.

Q6: Which family and subfamily first shot? (a) table lookup 7913, (b) tool selection 7478, near-synonym traps/no-call. Student>teacher only possible on (a) via system lookup; (b) substantive.第一枪打哪一族哪个子族? Need decide. Given goal student surpass teacher and F1 table lookup is 100% via lookup, but that's system, not model capability. Need maybe first shot (b) 工具选择中的"近义工具陷阱" or "不该调用工具"子族? Which subfamily first? Need reason. F5 has 343 evaluated same-template new instance, not distribution OOD, 7B adapter, not 3B, no clean holdout; 304 control raw 76.3→100 contaminated by F7 16.4% white given. F7 clean 1156→1095 never run. The "first shot" likely should be b中的"不该调用工具"子族 (205) because high risk/real capability and not knowledge memorization? Or near-synonym traps because substantive discrimination and has 825. Need choose one. Let's think.

Goal: student>teacher. On (a) impossible to show model > teacher (teacher 94 vs student86) but system lookup gives 100% > teacher 94; trivial and maybe already. On (b) natural language tool selection has real capability. Which subfamily first? To demonstrate substantive capability difference, choose "不该调用工具" (should not call) because teacher API may over-call? But do we know teacher performance? No. Or "近义工具陷阱" because two synonymous tools only one correct; tests discrimination, likely knowledge? It has 825, enough; but need mature judge. F5 has judge for multi legal etc. No-call has 205 and binary abstention; can be checked deterministic. Which is first? For high-signal, low leakage? Both in same 7478; clean 1095 includes some? F7 says candidate holdout 1156 from 7478, after F7 1095. It might include both. We need first shot perhaps not 1095? Need use clean 1095, stratified by subfamily including traps/no-call. But Q6 asks "第一枪该打哪一族里的哪个子族？" Maybe answer: 打 (b) 工具选择族的「不该调用工具」子族? Let's evaluate.

Argument for "不该调用工具" first:
- It has a crisp prohibit-call判据, 205, high business risk; no need teacher? It tests calibration/abstention; F5 judge mature.
- Avoids same-template leakage? Need use clean skeleton subset.
- On (a), success via lookup doesn't test model; on (b) near-synonym traps may be contaminated by template? F7 1095 clean.
- No-call subfamily small (205), but can get first sharp reading. However 205 may be too small, and may not be in clean 1095? Unknown. Need not claim count. 
Argument for near-synonym traps:
- 825 large, exactly substantive discrimination, harder for 3B; can show improvement and maybe student>teacher. But teacher could also be strong. No-call has only 205 and may be easy/shortcut "not call" could bias. For "student > teacher" evidence, no published for tool selection. Need first shot to get signal: near-synonym traps 825 is larger and directly "选错类别" analogous F3. But F3 says errors are wrong category; near-synonym traps test category selection. If we want improve 3B, use teacher demos for knowledge gap? Hmm.

Question wording: "给定两族：(a)... (b)... 而「学生超过老师」只在 (a) 上可能由系统（给个查表工具）达到、在 (b) 上才是实质能力差：第一枪该打哪一族里的哪个子族？并请判断：工具选择上的「学生 > 老师」在文献里有没有任何已发表证据。"

It asks first shot among family/subfamily. Since (a) trivial system and (b) substantive. First shot should be (b) but which subfamily? "近义工具陷阱" is most likely to expose real capability difference. Or "不该调用工具" is stricter and can be deterministic. Need decide.

Could answer nuanced: 第一枪不是打整个(b)，而是打(b)中「近义工具陷阱 × 不该调用」的交集? But there are 825 and 205 distinct; maybe intersection not known. "哪个子族" singular. Could say先打 (b) 的「近义工具陷阱」子族，并嵌套报告「不该调用」子族；不要先打 (a)。 Need justify: near-synonym traps test substantive discrimination; 825 enough; no-call 205 useful as secondary guard but sample smaller. However the phrase "含近义陷阱与'不该调用'子族" maybe they expect choose "不该调用" because it's the hardest and mature judge. Let's think which is more "first shot" for student > teacher: If teacher is strong API, it may be good at near-synonym tools? Maybe teacher can be confused too. "不该调用" often LLM over-calls; 3B蒸馏 could learn abstention; teacher maybe also over-calls. Student could surpass teacher by conservative behavior? But no evidence. "近义工具陷阱" is knowledge discrimination; 3B could memorize from training, but holdout clean. No published evidence.

Need maybe use F5: 343 same-template evaluated: ok 97.3%, per-id all correct 256/343. But 7B not 3B, and clean? Not OOD. F7: 16.4% white given; clean 1095 not run. So first shot should be to get reading on clean 1095, not train. But Q7 asks that. For Q6 maybe first shot: use clean 1095, stratify. Among subfamilies, choose近义工具陷阱 because it's the direct non-memorization discrimination and has larger n; no-call as secondary. Need mention no published evidence.

Q7: 1156 after F7 1095 clean, none run.先读数还是先训? Need answer: 先取读数 (base and current distilled arm, maybe teacher if accessible? But teacher no logprob but can query; for tool selection maybe teacher same set? Need maybe teacher. But state "先取读数" before training, because 1095 is only clean holdout; if train on it, it is consumed and no clean OOD left. Also need get baseline for existing arms. Then decide training. But we may need train? Since 1095 clean never run; use it as frozen test, not train. Maybe split? It has 86 skeletons; if we need training data, could use other 62.3% id overlap? But first read. Also F7 says 61 white given removed; ensure audit. Use 1095 as held-out with lock. Report pooled rate + per-template n, not 100 templates each ~11 because too noisy. Need statistical shape: pool with cluster-robust/bootstrap by template/skeleton, report overall per-field and per-question (if multi-field? tool selection maybe per id single; but judge supports multiple valid; use per-item all-correct and micro over fields/params). Per-template report n and pooled rate; for templates with n small, don't rank; use empirical Bayes/shrinkage or aggregate by skeleton. Provide CI via cluster bootstrap over 86 skeletons. Also stratify by subfamily (near-synonym, no-call) but predefine. Avoid 100x11 independent rates; noise. "池化率 + 每模板 n + 每个骨架 cluster CI" maybe. Need mention if only ~11 per template, binomial SE ~sqrt(p(1-p)/11) ~15 percentage points at p=0.5; huge; template-level ranking meaningless. Pool over 86 skeletons. If need per-template, report n and CI not conclusion; use minimum n threshold. Also keep 1095 locked; split only by skeleton if need dev? But no training on it. "会改变决定": if baseline already saturates, then need new harder holdout; if low, training objective.

Q8: (a) no teacher/no manual annotation low-cost falsifiable methods to close paraphrase/slot wording leakage. Candidates: edit distance/char n-gram Jaccard threshold? sentence embedding NN? slot set equality + template fingerprint? Each must say false negative direction (misjudge as not learned). Need design. Need "关掉这一层" meaning detect semantic/paraphrase duplicates. Need without teacher/manual. Need low-cost falsifiable. Need include thresholds, validation via seed positive controls? Without manual labels, can make falsifiable by:
- Build a "known duplicate" set via controlled paraphrase transformations from training prompts (synonym substitution, slot rewording, template ID remap) with labels by construction. But question says no manual annotation; synthetic pairs can be generated automatically from known training prompts by applying transformations; are they "not learned"? Wait to evaluate recall of detector, we need positive examples (paraphrases) and negative examples (non-duplicates). Synthetically generate positives by synonym replacement; negatives by slot swaps/label changes. This is self-labeled by construction, no manual. Then threshold tuned to achieve zero false negatives on positive control? But false negative direction: detector threshold too strict says "not learned" when it was learned. Need quantify. Use conservative matching (high recall) to flag leakage; then manually? No manual. Need audit by ablation? Let's parse.

(a) "逐字匹配这一层我做到了，但同义改写、同槽位不同措辞仍查不出。 (a) 在不调用那个老师模型、也不用人工标注的前提下，有没有低成本、可证伪的办法把这一层也关掉？候选：编辑距离/字符 n-gram Jaccard 阈值？句向量最近邻？槽位集合相等 + 模板指纹？ 每种都要说清它的假阴性方向（什么情况下它会误判为「没学过」）。"

Need answer yes/approach: Use hybrid, conservative leakage detector; validate with synthetic paraphrase positive controls and counterfactual hard negatives, measure detection/deflection. But cannot prove all paraphrases; can "close" operationally by declaring any high-similarity as contaminated, with error direction. Need discuss each candidate:

- Edit distance/char n-gram Jaccard: cheap, deterministic, no model. False negatives when paraphrase changes wording/word order, synonyms, slot variants; short prompts high similarity across different questions causing false positives, but false negative direction: same template with many slot substitutions can lower char overlap below threshold; Chinese synonyms (股票→证券) changed; so says "没学过" though semantically same. Threshold chosen too high. Also different slots same skeleton? This candidate might catch shared contracts? Need per-slot mask/fingerprint.

- Sentence embedding NN: no teacher, use local open-source embedding (not teacher). Cost low-ish. False negatives when embedding collapses financial synonyms/numbers/long slots; or nearest neighbor training prompt below threshold due domain shift; paraphrase with same slots but different order may be far; unseen wording. Also false positives due generic finance prompts; but question asks false negative direction. Need maybe use retrieval top-k and threshold; validate by synthetic paraphrases and slot-swapped negatives. Need if using external pretrained embedding, not teacher API; but is it "low-cost"? yes. However no published evidence? The method itself not from facts; no citation needed. Could mention no published evidence for this exact leakage audit? Maybe only if citing paper. We can avoid arXiv.

- Slot set equality + template fingerprint: extract slots via deterministic parser/regex and render fingerprints; compare slot-value multiset plus semantic template canonicalization. False negative when same slot set but different wording not mapped to same canonical template; parser misses new synonym; template fingerprint computed on literal tokens; slot values same but phrase changed; or template ID remapping (F7) can create same rendered surface from different IDs—need canonicalize by slots after masking, not ID. False negative: different literal template fingerprint but same acceptance semantics; e.g., "请输出工具名" vs "应返回哪个工具" not canonicalized. Also slot set equality might over-merge? False negative direction: if canonicalizer incomplete, it says "没学过" though same semantics. Need "槽位集合相等 + 模板指纹" may have false positives (says learned when different answer) if slot values same but answer ambiguous; need combine with label acceptance semantics from F7.

Need propose falsifiable procedure:
1. Create positive control set from training prompts: apply automatic paraphrase operations (synonym dictionary, word order, polite prefixes/suffixes, slot wording substitutions) while preserving the same accepted answer under F7 judge. This creates "must flag as learned" pairs. No human labels; labels by construction if transformations are meaning-preserving according to judge? Actually judge could verify same accepted answer without teacher; yes use existing evaluator semantics (F7④). For each transformed prompt, original answer remains accepted. If transformation changes answer, exclude via F7 judge. This uses no teacher/human.
2. Create negative control set by slot replacement to different entity and/or changing tool constraints so answer differs; use judge to ensure answer not accepted. Detector should not flag these.
3. Set thresholds to achieve predeclared false-negative rate (e.g., zero missed positive controls) at controlled false-positive rate; then run on 1095 and report leakage estimate with upper confidence bound, not just point.
But user asks "每种都要说清它的假阴性方向". Need include.

Need also "without calling teacher or manual labeling" yes.

Need (b) F7⑥ old reading: 底模 76.3→100 on 304; 44/268 white given? Wait F7② says same 268题工具选择, 44 white. F7⑥ says old reading 76.3→100 and that corpus 16.4% white. But F5 says 304 control: base 232/304 76.3 → 7B distill 304/304 100. F7② says same 268题, 44 (16.4%). There is inconsistency: 304 vs 268. Need handle: old reading 304 maybe includes 268? F7 says "同一份 268 题的工具选择语料" and "该语料里 16.4% 白给". F5's 304 control. We should note denominators differ; cannot directly subtract 44 from 304? Need answer carefully: correct re-report shape: after F7, remove 44 white-given and report 224 non-white rate; but also report rate on 44 white-given as process/leakage control; and update denominator if old 304 vs new 268. Need not compare across mismatched denominators. Need report both arms (base and distill) on: all 268 (or 304? original), white 44, clean 224, with exact numerators/denominators, judge acceptance, and paired deltas; do not use 100% as generalization. If the 44 were previously included, 100% on all can be decomposed. Need also report per-item paired table, cluster? Since 44 white given is small, rates on it are not capability but sanity; still needed as leakage audit. "够不够?" Not enough to just 224 rate; need report 44对照 to show leakage magnitude and verify removal; plus full denominator reconcile 304 vs 268, arm definitions, overlap audit. Need mention if old 304 corpus and F7 268 corpus differ, must first reconcile ID join; cannot reweight. Good.

Need maybe Q1 mention Delta-OPD paper? Let's search memory. "Delta-OPD" maybe a paper "Delta-OPD: ..." I don't know. The user says "类似 Delta-OPD 的 dense reward". Could be "Delta-OPD" from on-policy distillation with delta reward? Need if citing paper must give arXiv. We can avoid naming paper? But Q asks. We can say "不能复现 Delta-OPD 式 dense reward；若无其 arXiv 编号，我不引用具体论文。" But they require依据里若引用论文必须给 arXiv 编号。We can not cite. But maybe should mention "Delta-OPD" as concept not paper? Better: "结论：只能构造成对判定的二值/偏好代理，不能构造 Delta-OPD 那种依赖 token logprob/可微老师的 dense reward。依据：F1-F9未给老师 logprob；F5/F7 判据成熟但只到题级/字段级接受语义，不是 token 级分布；没有已发表证据证明成对判定差与 dense reward 等价。" Here "没有已发表证据" exact phrase? It says if no published evidence, write exact phrase. We can include. But we do mention "Delta-OPD" not citing. Is that okay? Maybe "若引用 Delta-OPD 需编号；此处不引用其论文。" Hmm.

Need answer each question as three paragraphs labeled 结论/依据/会改变哪个决定. Must be for each. Ensure no extra? Could have 8 sections. Need keep concise but thorough. Desired oververbosity 5. Need include all requested details. Need Chinese.

Need make sure every依据 that cites paper has arXiv. We likely won't cite papers except Q3 "没有已发表证据". Q2 maybe no papers. Q6 no papers. So no arXiv numbers. But question Q1 mentions Delta-OPD; if we say "Delta-OPD" maybe considered paper reference? To be safe, don't cite a paper; say "不把它当作已发表可比对象". But Q1 asks "类似 Delta-OPD 的 dense reward". We can say "不能；这条路只能得到成对偏好代理，不是 Delta-OPD 式 dense reward." In依据: "没有已发表证据表明..." exact phrase. Good.

Need also answer Q2 "特别是对3B量级" -> "没有已发表的反例；对3B这一量级没有已发表证据." But we can cite F3 as in-project counterexample not published. Need exact phrase "没有已发表证据" for published part. Good.

Q3 definitely exact.

Q6: "工具选择上的学生>老师在文献里有没有已发表证据" -> "没有已发表证据." Need exact.

Need Q4: "字段名 + 分母 + k + 逐字段率 + 题级率，够不够？" Answer: not enough. Need list. Maybe include "必须同时报告题级和逐字段，且题级需给出全字段 exact 接受语义；k=10 要说明是 10 字段还是 10 次采样". Since F8 uses k=10 fields and题级 all 10. For tool selection k maybe samples. Need disambiguate.

Need Q5: Need propose shape. Let's design a concrete experiment:
- Freeze clean 1095 tool selection set (F7) and maybe stratify by subfamily: near-synonym traps, no-call, multi-valid/param/forbidden. But Q7 says not run; for Q5 saturation 300/300; maybe use 1095 as next benchmark. It includes 86 skeletons. For dose arms (two adapters) and base; paired on same IDs. Report per-item correct under judge (multi-valid), per-field/param micro, abstention precision/recall for no-call, near-synonym pair accuracy, and error taxonomy (wrong tool/wrong args/should call vs shouldn't). Also use counterfactual pairs: same slots, swap to near-synonym tool? Wait counterfactual "same prompt but answer differs"? Need create matched pairs from existing near-synonym traps: two prompts identical except one constraint word that decides which tool; model must pick different tools. Evaluate pair consistency: both correct; if not, at chance. This gives high resolution even if overall saturated. Also no-call. This is not adding data. The "next experiment shape" should have ability to separate arms if they differ. Use "ceiling-free discrimination set" and "error decomposition." Also use "limit k=10 multi-field" to avoid題级 saturation? Actually 300/300 single-item already saturated. Use multi-field k=10 all-fields correct can be low. But for tool selection maybe one answer. Could combine multiple independent tool calls per prompt? F2 multi-entity. But Q5 general. Use per-field and all-fields. Need "有分辨力" not add data. Maybe "构建配对反事实诊断集：每对仅一个决定性子句变化，答案工具/参数翻转；评估 pair accuracy and consistency; 加上 no-call abstention." This is strong. Mention not additional data quantity but existing heldout transformation. Need maybe "冻结现有1095" because clean. The实验 shape: 2x2 arm×subfamily, paired, pre-registered; primary endpoint = near-synonym pair accuracy and no-call F1? If both arms saturate, then measure calibration/abstention under forbidden params. If still saturate, the benchmark is not sensitive; change task not add data. Good.

Q7: Need answer "先取读数". Then discuss 100 templates each ~11: noise. At p=0.5 SE = sqrt(.25/11)=15.1pp, 95%CI ±29.5pp; even at p=0.9 SE 9pp. So per-template rates dominated by noise; ranking meaningless. Report pooled with cluster bootstrap over 86 skeletons/templates, per-template n and raw numerator/denominator (not just rate), maybe shrinkage. For subfamily pooled. Predefine minimum n. Use Wilson intervals? But cluster bootstrap. Report both per-item (or per-field if multi-field) and question-level? Tool selection likely per id; if multi-field params, per-param. Since F5 judge supports multiple valid. Need mention "按判据的接受语义" and include white-given audit. Since 1095 is clean after removing 61, still need report audit method and maybe remaining undetectable paraphrase risk (Q8). Use heldout locked; do not train. If need train, split by skeleton? But don't consume all; maybe keep 1095 as test only. The question "先拿这1095去取读数，还是先训?" Answer first read, then if training needed use other data, not this. "会改变决定": if pooled baseline low/high, decide train objective; if no separation, not train on it.

Q8(a) Need detailed. Let's craft robust answer:

Conclusion: 可以，但不能声称"关掉所有同义改写"；做法是建立保守的离线泄漏检测层 + 自动构造可证伪的正负控制，把检测到的相似题从留出集中剔除/降级，并报告残余假阴性上界。建议混合：槽位集合相等 + 模板指纹为主，字符 n-gram/编辑距离为召回补充，句向量最近邻为高召回召回器；三者任一命中即标污染（保守）。 The false negative directions:

- 编辑距离/字符 n-gram Jaccard: 阈值过高时，同义替换/语序/同槽位不同措辞/数字和股票名短字符串差异会降低相似度，误判没学过；短题面风险更大。阈值过低会误杀不同题。 Need maybe use after masking slots/contract boilerplate (F7:剥共用契约样板). False negative: slots values dominant? Actually if slot values are many, changing them changes char overlap; but if same template with different slot values is not leakage? F7 wants same prompt exact? For leakage, if template same but slots different, could be learned template but not exact question. But F7 says same template new instance is not OOD; but for holdout "骨架级干净" matters. Need detect template-level leakage, not exact question. Char n-gram on masked slots gives template similarity. False negatives if paraphrase changes contract wording, synonyms, punctuation; if threshold set too high.

- Sentence embedding NN: false negative when paraphrase uses domain synonyms/numeric constraints not captured; embedding similarity below threshold; or nearest neighbor is another finance prompt above threshold but actual answer differs (false positive). False negative direction: wording changed while slots/answer same but embedding separates due rare tokens; short prompts; long slot values dominate; Chinese financial jargon. Also if embedding model not finance-tuned. Need no teacher; use local.

- Slot set equality + template fingerprint: false negative when parser/canonicalizer misses a synonym for slot name or a new renderer maps same slot semantics to different fingerprint; same slot set but different wording not normalized; template ID remap in F7 can still pass if fingerprint uses ID? We must use rendered masked slots + acceptance semantics. False negative: same semantics but canonicalization incomplete → says not learned. False positive: slot set equal but answer ambiguity/multiple tools; need combine with judge acceptance (F7④) to avoid.

Need "可证伪" procedure:
- Build positive control by applying automatic paraphrase transformations to training prompts: synonym substitution from an internal finance synonym list, word order, polite/contract boilerplate insertion/removal; use existing judge acceptance semantics to ensure answer still accepted. This creates pairs that must be flagged as learned.
- Build negative control by changing decisive constraint/slot to flip accepted answer; ensure judge rejects original answer. 
- Pre-register thresholds and measure FN rate on positives and FP rate on negatives; run on candidate 1095; any detector hit -> contaminated; report estimated residual leakage upper bound (e.g., Wilson upper bound on FN times similarity stratum). If no threshold achieves target FN on synthetic positives, method not acceptable. This is falsifiable. Need maybe "no manual labels" yes labels by construction via judge. The judge is existing, not teacher? F7 uses judge acceptance; okay.

Need mention "同义改写用句向量最近邻" maybe cost; no teacher. Good.

Q8(b) re-report shape:
结论: 不能只报224的率；必须报四格/成对：全量(原口径)、白给44、干净224、白给上的两臂对照；并明确分母（304 vs 268需 reconcile）。 The old reading 76.3→100 must be decomposed. Correct shape:
- 先按F7④判据语义 join 训练面，剔除44; denominator 224.
- Table: corpus (all N; white N=44; clean N=224) × arm (base; distilled) × metrics (accepted correct count/N; per-item; if multi-field per-field). Report paired delta and CI on clean 224. Also report white 44 as leakage sanity (expected high for distill; if not high, leakage label suspect). 
- Reconcile 304 and 268: if different corpora, report both separately; do not subtract 44 from 304 unless ID join confirms same set. Use ID-level paired table. 
- Do not use 100% on all as generalization; the clean 224 rate is only capability evidence; white 44 is audit/control. 
- Need also report undetected paraphrase risk (Q8a) and template overlap. 
Is reporting 224 rate enough? Not enough alone; need 44对照 and denominator reconciliation; also per-item/field and judge semantics. 
Could mention if clean 224 still includes same-template new instances? F7 says 268 corpus? It says same 268 tool selection; 44 exact white; 224 exact not appear. But F7⑤ cannot see paraphrase. So clean 224 not fully clean; label "逐字未见" not OOD. Need report that. Good.

Need ensure each Q has exactly three paragraphs? We can format each question with three bullet paragraphs labeled. Should be okay. Need not overly verbose. But there are many details; still.

Let's draft.

Potential issue: Q1 candidate "same teacher pairwise judge student answer vs teacher answer, use判定差 as proxy" Need address feasibility and pitfalls:
- Teacher cannot logprob but can produce answer and judge final answer. You can query teacher to generate answer (no logprob) and query teacher as judge comparing student answer and teacher answer. But judge might have position bias, self-preference, and cannot evaluate on fields where both wrong. Difference is binary preference, not token dense reward. It can be used as reward for RL? But sparse per item; pairwise judge could provide reward +1/-1/0. But if teacher answer wrong (F1 teacher 94% not 100), pairwise can reward wrong teacher. Need use deterministic verifier where available (F1 lookup, F4 script, F5 judge). For knowledge extraction, can use lookup for table family; for open no. Need calibrate with known labels. Candidate feasible only as sparse preference reward plus judge ensemble/swapping positions; not equivalent to Delta-OPD dense token reward. Need mention "dense" if per-field? For multi-field, teacher can judge each field separately → per-field pairwise reward, denser than item-level. But still not token-level. Need "成对判定" can be per field and with multiple valid answers under F7 judge. But no logprob.

Should conclusion be "可行但不是 dense reward; as a proxy yes, with guardrails." Need satisfy "这条路可行吗？" Answer: 可行为辅助/稀疏代理；不可行替代 Delta-OPD dense. Use deterministic verifiers first. Good.

Q2: "知识缺口 vs 格式缺口二分，有没有已发表反例？特别是3B量级." We need maybe there are papers with "format vs knowledge" not exactly. Could cite "LIMA" etc? But no need. We can say no published counterexample. But maybe Q2 expects mention F3 as counterexample: The 10-entity format wasn't in training, so one might call format gap, but errors are wrong industry, not format. This is a project-level counterexample to the dichotomy. For published: none. Need phrase "没有已发表证据" exactly. Good.

Q3: mention F9 no teacher same; in-project 67.2 vs base 11.9 but not teacher; no published. Need exact.

Q4: Need include "字段名" maybe means for each field report? They ask "字段名 + 分母 + k + 逐字段率 + 题级率，够不够？还有别的必备项吗？" Could say minimum shape includes "每个字段的 name 与 denominator; k must be defined as number of fields per question (F9=10) and not sample count." Need "题级率" with numerator all fields correct / n questions; "逐字段率" numerator correct fields / (n questions × k fields). Need "pairwise per-field fractions by field" because aggregate can hide. Also "宏平均/中位召回/最差类 n" due F9. "常数基线" due F9. "judge semantics" due F5/F7. "泄漏审计" due F7. "同老师同口径" due F9 missing. "raw output recompute" due F8. "adapter/arm definition consistency" due F8. "CI". Good.

Need Q5: Use "next experiment shape" maybe mention "not add data". Could include "做剂量分层? The two arms already saturated on 300, so use a difficulty-stratified frozen benchmark with paired counterfactual and abstention, and primary endpoint is not overall accuracy but (i) near-synonym pair discrimination, (ii) no-call F1/false call rate, (iii) multi-field all-fields with k=10, (iv) per-class worst recall." Need maybe "dose" means different training doses; after saturation, need more sensitive metric not more data. Good.

Q6: Need decide. Let's craft conclusion: 第一枪打 (b) 工具选择族的「近义工具陷阱」子族；同时把「不该调用工具」作为硬闸/次级读数。理由: (a) 查表是系统外挂，不是模型能力，无法证明学生模型>老师; (b) near-synonym traps directly test category selection/discrimination where 3B likely fails; 825 larger than 205 no-call; no-call is important but can be secondary. But is choosing near-synonym over no-call correct? Let's see if "第一枪该打哪一族里的哪个子族" maybe they expect "b族中的'不该调用工具'子族" because near-synonym has mature judge and 825, but no-call has clear binary and can be gamed? Hmm.

Let's evaluate from capability: If first shot goal "学生超过老师" maybe we want a subfamily where teacher might be bad and student can surpass due system? But in (b) substantive capability difference; no-call could be achieved by conservative policy. Near-synonym traps require fine-grained knowledge; teacher strong API likely better. No-call? Strong API might over-call, 3B distilled with "do not call" could surpass? But no evidence. Which is more useful? The question says "含近义陷阱与'不该调用'子族" and asks which subfamily first. I can hedge: "先打近义工具陷阱，且以不该调用作为同一批的硬约束/并行次要终点；若只能选一个，我选近义工具陷阱." This gives clear. Need maybe if they expected no-call, could be argued. Let's reason from F5: 825 near-synonym traps, 205 no-call. The first shot should maximize information and avoid small sample. Near-synonym traps are 4x larger and are the core "选错类别" analogous F3. No-call is important but can be dominated by conservative bias; still evaluate. So yes.

Need Q6 literature: "工具选择上的学生>老师有没有已发表证据" no. Maybe if using system lookup it's not model. 

Q7: Need mention "state after F7: 1095 true clean, none run" Use it as frozen test. But "先取读数还是先训?" To know if training needed, read baseline. Also avoid training on test. If need train, use other 62.3% ID overlap? But those are contaminated; maybe use training data already. The decision: freeze 1095 and run current arms/base (and teacher same set? Teacher API maybe can run, no logprob needed; but Q7 maybe not ask teacher. But for student>teacher need teacher same set eventually. Could say add teacher same 1095 if budget; no logprob required. But F5 judge mature. Need "先拿读数" not train. Good.

Need Q8(a) false negative directions for each. Need maybe "假阴性方向" means detector's failure to flag leakage: false negative = says "没学过" when actually learned. Need articulate for each:
- edit distance/char ngram: synonym substitution, word order, slot wording, punctuation, contract paraphrase; low char overlap; threshold too high. Also if slot values masked? If not masked, changing stock names lowers overlap for same template; but template leakage? Need specify "对模板级泄漏，若槽位值占主导且未先做槽位掩码，会误判". 
- embedding: rare jargon/number constraints not represented; short text; sentence embedding dominated by slot values; nearest neighbor threshold too high; domain shift; paraphrase with same accept semantics but embedding far. 
- slot set + fingerprint: parser/canonicalizer misses synonyms, slot extraction errors, same semantics rendered by different template fingerprint, multi-valid answer not encoded; false negative when canonicalizer incomplete. 
Need maybe mention "槽位集合相等" could be robust but false negatives if same slot set but slot names paraphrased. 
Need mention "三者任一命中则污染" gives high recall and reduces FN; but false positives direction? They only ask false negative direction, but can mention FP prevents using as performance? We can mention.

Need answer "低成本、可证伪" with automatic controls. Need maybe include "不要用句向量做唯一判据，因为不可解释且阈值不稳；用作召回，最后用接受语义判据确认（F7④）". But no teacher/human. Use existing judge acceptance semantics. For paraphrases, judge acceptance cannot know if answer unchanged? If we have original answer and transformed prompt, the judge can check if original answer still accepted? F5 judge checks tool+params against gold? Wait F7④ judge accepts multiple valid tools/params; it can judge an answer for a given prompt? It likely uses gold? The judge is evaluator with accept semantics. For synthetic transformed prompt, if it preserves answer, original gold still accepted? Need know. We can use existing gold and judge; but if transformation changes prompt but same semantics, gold same. We can verify automated transformations only if judge says original answer accepted for transformed prompt. But this uses no teacher/human; okay. For negative controls, transformation changes decisive constraint; judge rejects original. Good.

Need mention "阈值预注册 + 正负控制 + 报告FN/FP + 对抗性种子". This is falsifiable.

Need Q8(b) "把44白给剔除后报224的率，够不够?" Answer: 不够; need 44对照 and full decomposition. Maybe "44白给上的率不是能力，是泄漏探针；如果蒸馏臂在44上不是接近100，说明白给标记或判据有问题." Good. Need "白给剔除后 224率" is necessary but not sufficient. Need "分母 268 vs 304" reconcile. Also "两臂 paired; per item." Good.

Need ensure "每条都写成三段：结论 / 依据 / 会改变哪个决定." For Q8 with (a)(b), maybe each Q has three paragraphs, but Q8 has two subparts. Could write Q8 as one set of three paragraphs covering both a,b? They require each "条" maybe each question. But Q8 has (a)(b). To be safe, for Q8 maybe provide three paragraphs, and within依据 include (a) and (b)? Or split Q8a and Q8b with three paragraphs each? The instruction says answer 8 questions; Q8 contains a,b. Each Q should three段. Could make Q8 with three paragraphs, in conclusion mention (a)(b), in依据 detail both, in决定 both. But desired clarity maybe use Q8(a) and Q8(b) each with three paragraphs? That would be 10 responses, not exactly 8. However subparts. Better: for Q8, use three paragraphs with internal labels (a)(b). But ensure "每种候选要 false negative" within依据. Might be long but okay.

Need maybe "依据里若引用论文，必须给 arXiv 编号" We won't cite any papers. But Q1 "Delta-OPD" mention maybe not as citation. To be safe: "我不引用 Delta-OPD 论文；若需引用必须补 arXiv 编号。" But that's meta. Maybe avoid saying "论文". Phrase "Delta-OPD 式" is a term; not a citation. Fine.

Need consider "只基于事实回答" - We can use facts and general statistical calculations. We shouldn't invent teacher behavior. For Q1, we can propose but not claim. For Q2, no published. For Q3, no published. For Q6, no published. For Q8, methods are proposals; no facts needed but based on F7. Need not cite.

Need include "没有已发表证据" exactly in Q2, Q3, Q6. Q1 maybe if mention no published. Ensure exact phrase with Chinese quote? It says 逐字写「没有已发表证据」. We'll include exact string.

Let's draft final in Chinese, with headings Q1-Q8. Each with bold labels.

Need keep not too long? But user wants detailed. Desired oververbosity 5. We can be moderately detailed. We have 8 questions ×3 paragraphs = 24 paragraphs. That's long but acceptable. Need not overdo.

Let's compose.

Double-check facts:
F1 teacher 94, student86, lookup100. Q6 mention.
F2 multi-entity untrained: field 79, question 6.7 (2/30, k=10). Q2/Q4.
F3 error: correct79, another industry18, trunc+extra0.3, same-other answer22% vs串位100. Q2.
F4 arithmetic/rule 74% never run, deterministic script full. Q? Could use Q5/6? Not directly. Maybe Q4 report deterministic verifier? Q5 maybe include script baseline for rule family; but not necessary. Q6 (a) table lookup.
F5 7B adapter NF4 greedy max_new_tokens=256; 343 same-template new, not OOD; 304 base232→7B distill304; 1156 clean candidate; evals/frozen contaminated. Q7.
F6 per-field79 vs题级6.7; old reports only题级. Q4/F8.
F7 leakage: 44/268 white, 0 wrong, 224 never; 1156 ->61 white ->1095; four versions; cannot see paraphrase; old reading invalid. Q7/Q8.
F8 true holdout 190×10: field base11.9, distill67.2,题级0/190 false negative; adapter field contradiction. Q3/Q4/F9.
F9 three-layer zero overlap; base11.9, distill67.2, constant10.9, top3 classes~9, median recall68, worst12.5 n=8; no teacher same. Q3/Q4.

Need Q4 include F8 adapter field contradiction "arm_definition must match adapter path." Good.

Need maybe Q5 use F8/F9 multi-field k=10 to break saturation. If the saturated 300/300 is single answer, use k=10 multi-field all-fields; but if too hard, per-field. Need propose.

Let's write final.

---

**落盘于 2026-10-26T18:02:47**
