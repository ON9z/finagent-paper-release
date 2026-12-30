# DeepSeek 咨询（2026-10-05）：「把用户那句不完整的目标改写成可判定的目标函数」（D1/D2/D3）

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。
> ⚠ 触发条件：用户长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 执行到底」。

## 我的提问（全文）

> 你是一位「量化系统设计 + 目标函数工程」的资深顾问。请只依据下面给出的**抽象描述**作答，不要假设任何未写出的细节，也不要索要内部资料。
> 
> 【背景】
> - 一个单人维护的 A 股量化系统，当前**只做纸面（模拟）交易**，不接触真实资金。
> - 已做过一轮系统性证伪：30 多个基于**免费公开数据的单因子横截面**因子（技术 / 量价 / 资金流 / 龙虎榜 / 估值 / 机器学习 / 基本面）均无稳定超额。结论：免费公开的日线信息基本已被定价。
> - 已确认**有效**的收益来源只有结构性与日历类：新股申购（打新，沪市年化约 12%、深市约 6.2%）、国债逆回购、红利低波防御性 β（Sharpe≈0.62）、恐慌极值反向（20 日 +1.31% vs 无条件 +0.31%）。但这些**大多没有接进自动决策链**。
> - 系统内部有两条执行轨：一条自动（日内快速交易），一条研究 / 离线。
> 
> 【业主（用户）刚给出的目标表述 —— 他本人声明这段**不完整、不精确、有缺失**】
> > 「以最终 AI agent 自主运行的方向，不仅确保不输市场 ＋ 多重盈利（短期、中期、长期）＋ 收益高且稳定 ＋ ……」
> 
> 【另外两处散落的、彼此不完全一致的旧表述】
> - 旧 A：「终极目标：取代人工决策的自主交易，并持续高盈利」；细化为「全流程自主（数据 → 分析 → 决策 → 交易 → 复盘），逐步减少 / 消除人工干预」；验证口径 = 纸面双账户的 Sharpe / 回撤 / 胜率 / 累计收益；「最好月月正收益」；前提豁免「市场未出现长时间巨大熊市」。
> - 旧 B（系统内一份文档）：目标分四层 —— L0 生存 / 合规（硬约束，不是收益）→ L1 确定性收益 → L2 条件化风险溢价 → L3 持续搜索真 alpha。一句话版：「在合规下，最大化 A 股确定性收益 + 风险调整收益，并在正确的层持续搜索 alpha」。
> - 散落的数值目标：目标波动率 7%（业主拍板）；年化目标 30%（仅存在于一处代码默认值）；结论「沪深 300 + 5% 结构性」；以及一条处方：「『年化 8–10% + 回撤 <15%』的『高稳』配置目标**不存在**，定位应改为『增强型指数 + 打新彩票』」。
> 
> 【请你交付】
> (1) 把业主那句**不完整**的目标，重写成一份**可判定**的目标函数，必须分成三类且不许混：
>  (a) 硬约束（违反即失败，不是收益）；
>  (b) 优化目标（真正在最大化的东西）；
>  (c) 评价口径（用来测量 a / b 的指标）。
>  ⛔ 不许把 (c) 当 (b) 用。对 (b) 要说明它**唯一**最大化什么，以及它与 (a) 冲突时谁优先。
> 
> (2) 「短期 / 中期 / 长期」三档：分别建议定义为多长（给出具体的持有期 / 再平衡期），以及每档**应当**用哪些口径衡量（从下列量里挑选并排序：年化收益、波动率、最大回撤、Calmar、Sharpe、信息比率、胜率、盈亏比、换手率、容量、生存期 / 在役月数、回测-实盘落差）。对你**选中的每一个**量，给出它**会在什么情况下骗人**（失效条件）。
> 
> (3) 「不输市场」：基准应该怎么选（宽基指数？等权全市场？还是机会成本口径）？应写成**相对**目标还是**绝对**目标？两者冲突时谁优先？在「只有纸面账户、无真实成交滑点」的条件下，怎么测才不失真？
> 
> (4) 「AI agent 自主运行」这一条：作为**方向**该怎样写，作为**当期可验收项**又该怎样写（要能被判真假，而非恒真）？给出 3–5 条可验收判据。
> 
> (5) 「收益高且稳定」：把「高」与「稳定」各自落成**可测**的定义；并指出把它们合成一句话时最容易产生的自欺（例如拿波动率当稳定、拿短样本外推、拿纸面收益当真实收益）。
> 
> (6) 最危险的三处**遗漏**（按「会让系统自我感觉良好、却没有真实产出」这个标准排序），以及 3 条**可证伪**的检验：任何「已达成目标」的声明，在什么输入下会被判假。
> 
> (7) 最后：如果只能保留**一句**作为该系统的目标函数（作为未来所有工作的判别式），你写哪一句？并给出你**拒绝**的两种看起来自然、但其实是错的写法（并说明为什么错）。

### 结论（`content`）

先声明：抽象描述未给出若干阈值（回撤上限、验收窗口、N、X、基准指数等）。下面把未给出的数值写成“必须预注册的参数”；未预注册的数值，不能事后用于“已达成”声明。三分类严格分开：硬约束不是收益；优化目标只有一个；评价口径只测量，不替代目标。

## (1) 目标函数重写

### (a) 硬约束 H：违反即失败

1. **合规/生存硬约束**：所有行为符合 A 股法规、交易所/券商/税务/账户规则；当前只做纸面，不得动用真实资金，除非通过预注册验收门；不得出现不可恢复的运营、风控或数据事故。
2. **风险预算硬约束**：若 7% 已被业主确认为风险预算上限，则组合事前年化波动率 ≤ 7%（口径预注册）；最大回撤 ≤ 预注册阈值；单策略/单票/行业/因子集中度 ≤ 预注册上限。若 7% 只是“目标”而非上限，则它不能列入硬约束，只能进入优化目标的风险惩罚。
3. **可归因硬约束**：任何收益必须归因到已登记收益源，例如打新、国债逆回购、红利低波、恐慌极值反转、或其他经证伪存活 alpha。无法归因的收益不能计入目标达成。
4. **可复现/无前视硬约束**：数据、信号、参数、订单、成交模型必须带时间戳可审计；禁止未来函数、事后改基准、事后改参数、事后删失败策略。
5. **纸面-实盘映射硬约束**：纸面阶段必须同时记录保守成交、容量、费用、打新中签率、逆回购可得性；未通过该门，不得声称“真实收益”或“可交付收益”。

### (b) 优化目标 O：唯一最大化

**唯一最大化：在满足 H 的前提下，长期净确定性等价超额收益。**

把它写成可判定形式：

> J = CE(策略净收益 − 预注册基准收益 − 现金机会成本)

其中：
- “策略净收益”已扣除佣金、印花税、滑点保守估计、市场冲击、容量折损、纸面-实盘折扣；
- “预注册基准收益”必须事先固定，不能事后挑表现差的；
- “现金机会成本”按国债逆回购/货币基金等实际可得口径；
- CE 是预注册的确定性等价，或等价的“长期净超额收益的风险调整下界”。

**唯一最大化的东西**：不是 Sharpe，不是胜率，不是月月正，不是收益回撤比，而是上述长期净确定性等价超额收益。短期/中期/长期只是评价层和资金分层，不是三个并列目标。

**与硬约束冲突时**：H > O。牺牲 H 换收益一律失败。  
**与评价口径冲突时**：O > 评价口径。指标只能诊断 O，不能变成 O。

### (c) 评价口径 M：只用于测量 H 和 O

可使用的测量：年化收益、波动率、最大回撤、Calmar、Sharpe、信息比率、胜率、盈亏比、换手率、容量、生存期/在役月数、回测-实盘落差。

这些全是测量工具。禁止直接优化 Sharpe、Calmar、胜率、月胜率。每个指标必须预注册：基准、窗口、成本模型、成交假设、样本外规则。

## (2) 短期 / 中期 / 长期

三档不是三个目标，而是三个评价与资金层。

| 档位 | 建议持有/再平衡 | 应当优先用的口径 | 备注 |
|---|---|---|---|
| 短期 | 持有 1–20 个交易日；日频至周频再平衡；评估窗口至少 60 个交易日 | 换手率 → 容量 → 回测-实盘落差 → 信息比率 → 胜率/盈亏比 → 最大回撤 → 生存期 | 不建议单独用年化收益、Sharpe、Calmar 下结论 |
| 中期 | 持有 1–6 个月；月频至季频再平衡；评估窗口至少 12–24 个月 | 回测-实盘落差 → 信息比率 → Calmar → 最大回撤 → Sharpe → 年化收益 → 换手率/容量 → 生存期 | 重点看净超额和回撤恢复 |
| 长期 | 持有 1–3 年；季频至年频再平衡；评估窗口至少 36 个月或多个市场状态 | 生存期/在役月数 → 年化收益 → Calmar → 最大回撤 → Sharpe → 容量 → 回测-实盘落差 → 信息比率 | 重点看能否存活、复利、跨状态 |

选中量的骗人条件：

| 量 | 何时骗人 |
|---|---|
| 年化收益 | 短样本外推、非平稳市场、未扣成本、纸面成交、幸存者偏差 |
| 波动率 | 非正态/厚尾、自相关、流动性差、估值平滑、纸面无冲击；低波动不等于安全 |
| 最大回撤 | 路径依赖、样本起点敏感、未经历压力、隐藏估值、单次事件不可重复 |
| Calmar | 分母回撤太小或样本太短导致虚高；可被一段幸运回撤期美化 |
| Sharpe | 假设正态独立、短样本、忽略尾部、无成本；可被卖尾部风险游戏 |
| 信息比率 | 基准不匹配、跟踪误差过小、主动仓位不可复制、短样本、纸面无成本 |
| 胜率 | 盈亏比不对称时无意义；高胜率可伴巨亏；可被小止盈大扛亏操纵 |
| 盈亏比 | 少数大赢家驱动；未计频率；小样本；未扣成本 |
| 换手率 | 无真实成本/冲击时无意义；高换手纸面好看、实盘被费用吃掉；低换手可能是空转 |
| 容量 | 纸面估计、忽略冲击/拥挤/借券/涨跌停；alpha 衰减后容量失真 |
| 生存期/在役月数 | 只说明没被关，不说明赚钱；可被零仓位、空转、幸存者偏差延长 |
| 回测-实盘落差 | 若“实盘”仍是纸面，落差是假零；若两边同一成交假设，测不出滑点 |

## (3) “不输市场”怎么写

**基准选择**：不能只选宽基指数，也不能只选等权全市场。建议三层：

1. **现金机会成本基准**：国债逆回购/货币基金，用于评价闲置现金。
2. **市场基准**：预注册宽基，如沪深300或中证全指，二选一后不得事后改。等权全市场可作辅助基准，但有流动性、容量、等权再平衡偏差，不宜单独作为唯一基准。
3. **风险预算可复制基准**：与组合相同波动/约束的可投资组合，例如红利低波 + 国债 + 打新模拟。用于判断主动管理是否真的加分。

**相对还是绝对**：“不输市场”应写成**相对目标**：净超额收益 ≥ 0，且扣除成本、容量、纸面折扣。绝对目标如年化 30%、8–10%+回撤<15% 不能独立成立；它们必须由基准 + 结构性收益 + 风险预算推导。冲突时：硬约束 > 相对不输市场 > 绝对高收益目标。

**只有纸面账户、无真实滑点时怎么测**：

- 信号必须以实盘时间戳生成，禁止未来函数。
- 成交按保守模型：下一日开盘/收盘/VWAP，加入买卖价差、佣金、印花税、冲击、成交量参与率上限。
- 涨跌停、停牌、ST、流动性不足时按不可成交或悲观成交处理。
- 打新按实际中签率、配额、冻结资金模拟，不能按满额中签。
- 逆回购按实际可得利率和到期滚动模拟。
- 同时维护乐观/中性/保守三账户；达成声明只看保守或中性下界。
- 模型冻结后做样本外纸面；禁止事后调参。
- 若无真实成交，所有结果只能标记“纸面理论”，不能叫“实盘”或“可交付”。

## (4) “AI agent 自主运行”

**作为方向写**：

> 在硬约束内，系统自主完成数据 → 分析 → 决策 → 交易（纸面）→ 复盘闭环，逐步减少人工干预；自主是手段，不是目标，必须服务于长期净确定性等价超额收益。

**作为当期可验收项写**：必须能被判真假。先预注册 N、X、阈值，不得事后改。

1. 连续 N 个交易日无人工干预运行；所有信号、订单、风控动作时间戳可审计。若出现人工覆盖、事后改单、未来函数，判假。
2. 自动轨在保守成交模型下完成至少 X 笔纸面交易/再平衡，且未违反任何 H。若无法成交比例超过预注册阈值，判假。
3. 自动复盘能对主要盈亏归因到登记收益源，并与独立离线/人工复核一致率达到预注册阈值。若主要盈亏无法解释，判假。
4. 故障注入：数据延迟、缺失、券商拒单、涨跌停、停牌、逆回购到期滚动。系统无需人工救援仍守住 H。若需人工介入或违反风险预算，判假。
5. 自动轨与离线研究轨使用同一冻结模型，样本外纸面结果无显著劣化，差异 ≤ 预注册阈值。若只在离线好看、自动轨失效，判假。

## (5) “收益高且稳定”

**“高”的可测定义**：在预注册长期窗口，例如 ≥36 个月或跨多个市场状态，扣除成本、容量、纸面-实盘折扣后，净超额收益的置信下界 > 0，且点估计越高越好。若设绝对目标，必须由基准 + 结构性收益 + 风险溢价推导，不能把代码默认 30% 当目标。给定证据下，8–10% + 回撤<15% 的“高稳配置”目标不存在，应定位为“增强型指数 + 打新彩票”。

**“稳定”的可测定义**：

- 滚动 12 个月净超额为正的比例 ≥ 预注册阈值；
- 最大回撤 ≤ 预注册阈值，回撤恢复时间 ≤ 预注册阈值；
- 收益源集中度不超过预注册上限，不能靠单一票、单一时期、单一因子；
- 分牛/熊/震荡状态，不出现显著负超额；
- 参数 ± 预注册扰动不翻转结论；
- 保守成交模型下结论不翻转；
- 生存期/在役月数 ≥ 预注册阈值。

**最容易的自欺**：

- 拿波动率当稳定：低波动可能来自不交易、估值平滑、卖尾部。
- 拿短样本外推：小样本年化、月月正、短窗口 Sharpe。
- 拿纸面收益当真实收益：无滑点、无容量、无中签率。
- 拿评价口径当目标：优化 Sharpe、胜率、Calmar。
- 事后选基准、事后删失败策略、忽略多重检验。

## (6) 最危险的三处遗漏 + 三条可证伪检验

按“让系统自我感觉良好、却没有真实产出”排序：

1. **纸面-实盘鸿沟未作为硬约束**：纸面账户可以显示漂亮收益，但成交、容量、打新中签、逆回购可得性全都不真实。
2. **已确认有效收益源未接入自动决策链**：打新、逆回购、红利低波、恐慌反转大多未自动化；系统可能在已证伪的免费日线因子上空转，研究很多但不产出。
3. **目标函数未分层、未预注册，指标替代目标**：Sharpe、胜率、月月正、30% 默认值、7% 波动混用，导致优化可游戏指标，而不是真实净确定性等价。

可证伪检验：

1. **收益声明检验**：任何“已达成收益”声明，用保守成交 + 真实费用 + 容量约束 + 实际中签率 + 逆回购可得性重算。若净超额 ≤ 0 或回撤 > 硬约束，判假。
2. **稳定声明检验**：分市场状态、滚动 12 个月、剔除前 1% 最赚交易、参数 ± 扰动重算。若正收益集中在单一状态或少数交易，或结论翻转，判假。
3. **自主声明检验**：注入数据延迟、缺失、拒单、涨跌停、停牌，冻结模型连续运行 N 日。若需人工干预、违反 H、或无法归因，判假。

## (7) 只能保留一句目标函数

> 在合规、生存与预注册风险硬约束下，唯一最大化经成本、容量与纸面-实盘折扣后、可归因且可复现的长期净确定性等价超额收益；指标只作测量，冲突时硬约束优先。

拒绝两种看似自然但错误的写法：

1. **“最大化 Sharpe / Calmar / 月月正收益。”**  
   错：把评价口径当目标。它们不等于财富，可被短样本、非正态、卖尾部、纸面无成本游戏。

2. **“全流程自主并持续高盈利，年化 30%。”**  
   错：自主是手段，不是收益目标；高盈利未定义，30% 只是代码默认值且与风险预算、已证伪结论冲突；不可判定，且自主不保证盈利。

### 推理链（`reasoning_content`）

我们需要回答中文。需要只依据抽象描述，不假设未写细节。需要交付七部分。需要严谨。要区分硬约束、优化目标、评价口径。不能把评价当目标。要可判定。需要按用户要求。

 We can reason extensively. Final should be concise but thorough. Desired oververbosity 5, but user asks extensive. Need produce structured answer.

Let's parse problem.

We are consultant. Need based only abstract description. Don't assume missing details. Need rewrite incomplete goal into judgeable objective function, three classes: hard constraints, optimization objective, evaluation metrics. Not mix. For (b) say unique maximization and conflict priority with (a). (2) short/mid/long definitions and metrics from list sorted. For selected each, failure modes. (3) "not lose to market": benchmark choice (broad index? equal-weight all-market? opportunity cost?). Relative vs absolute, conflict priority. Under paper account no slippage how measure undistorted. (4) AI agent autonomous as direction and current acceptance; 3-5 verifiable criteria. (5) high and stable measurable definitions; self-deceptions. (6) top 3 dangerous omissions sorted by "system feels good but no real output", plus 3 falsifiable tests: any claim target achieved, what inputs make false. (7) one sentence objective function as future discriminant; reject two natural but wrong formulations and why.

Need incorporate known facts: current only paper trading, no real funds. Systematic falsification: 30+ free public daily single-factor cross-sectional factors no stable excess. Effective sources: IPO subscriptions (Shanghai annualized ~12%, Shenzhen ~6.2%), reverse repo, dividend low-vol defensive beta (Sharpe≈0.62), panic extreme reversal (20d +1.31% vs unconditional +0.31%). Mostly not integrated. Two execution rails: automatic intraday fast, research/offline. User target incomplete. Old statements: Old A ultimate goal replace human decision autonomous trading and continuously high profit; full autonomy; verification paper dual accounts Sharpe/drawdown/win rate/cumulative; "best monthly positive"; exemption market no long huge bear. Old B four layers L0 survival/compliance hard constraints not returns -> L1 deterministic returns -> L2 conditional risk premia -> L3 continuous search true alpha. One sentence: under compliance maximize A-share deterministic returns + risk-adjusted returns, and search alpha at correct layer. Scattered numerical targets: target vol 7% owner; annualized target 30% only in code default; conclusion "CSI300+5% structural"; prescription: "annualized 8-10% + drawdown <15% high stable allocation target does not exist, positioning should be enhanced index + IPO lottery". Need maybe mention contradictions: 30% annualized target vs evidence; 7% vol; 8-10% + <15%不存在; CSI300+5%. Need use as given but not assume.

Need maybe propose target function incorporating hard constraints: L0 compliance/survival: no leverage? But user says only abstract, no assume. We can define compliance/survival as hard constraints but details unknown. Need perhaps write parameterized: H1 legal/regulatory constraints; H2 no real money until gate; H3 target vol <= 7%? Is target vol a hard constraint or optimization? Owner decided target vol 7%. Could be hard constraint or risk budget. We can set hard constraint: realized ex-ante annualized volatility <= 7% (or within tolerance), maximum drawdown <= some specified hard limit? But no specified. The only hard constraints given: L0 survival/compliance (not returns). 7% target vol is owner拍板, likely hard? "目标波动率 7%" can be a risk constraint. We can place as hard constraint if "target" not "must not exceed". But to be judgeable, define: portfolio ex-ante vol ≤7% annualized, with tolerance; if no tolerance, not judgeable. But we can propose.

Need objective function. We need decide what uniquely maximize. Since effective sources: deterministic returns (打新, reverse repo), conditional risk premia (红利低波, panic reversal), search alpha. Old B says maximize A股确定性收益 + 风险调整收益 and search alpha. But objective cannot be multiple? We can define lexicographic: Hard constraints first. Then maximize a single scalar: "可复现、可归因、扣除机会成本后的风险调整超额" maybe. But user asks "对(b)要说明它唯一最大化什么". We can say optimize objective = net risk-adjusted excess return above specified benchmark, after costs/capacity constraints, with penalty for model uncertainty/backtest-real gap, subject to hard constraints. But must be unique. It can be a scalar composite. Need avoid using evaluation metrics as objective. Could define as expected utility: E[U(W_T)] under hard constraints? But A-share? For paper? Need not assume utility. We can define "唯一最大化：在未来指定持有期上，扣除成本、容量约束和纸面-实盘映射折扣后的、相对于基准的、风险调整净超额收益的稳健下界（例如 5%分位）". But is that too metric? Evaluation is Sharpe etc. The objective can be "maximize risk-adjusted net excess return" — that's kind of metric. Need separate (c) metrics are measurement tools. (b) is thing being maximized. Maybe objective = "最大化长期资本增值（税后、费后、扣除机会成本）的风险调整超额，且可归因到明确收益源". But (c) measures it via Sharpe/IR etc.

Need "可判定" target function. Could formulate:

Let H be hard constraints set: 
- H0 合规与生存：所有交易符合 A 股法规、账户规则、无真实资金/仅纸面 until gate; 不得因任何优化目标违反.
- H1 风险预算：组合事前年化波动率 ≤ 7%（按给定口径；若该数值是软目标，则改为 ≤ 7% + tolerance? Since user said 目标波动率 7% 业主拍板. We can state if拍板=硬约束 then hard; otherwise it belongs in objective. But to avoid assumption, maybe put in hard as "若业主已拍板，则 7% 是风险上限；若只是目标，则放在优化目标". Hmm.
- H2 可运营：自动轨与离线轨不能因单点故障导致失控；只做纸面 until acceptance gates.
- H3 不输市场? Is that hard or objective? "确保不输市场" maybe hard? But likely objective relative. Can't be hard if impossible? But user asks "不输市场" separate. We can define hard constraint: not allowed to claim goal if underperforms benchmark over evaluation window after costs. But as optimization, maximize excess. Need decide.

Old B: L0 survival/compliance hard constraint not returns. L1 deterministic收益, L2 conditional risk premium, L3 alpha. The objective could be hierarchical: maximize deterministic + risk-adjusted returns, search alpha. But "unique maximize" maybe lexicographic: first satisfy L0, then maximize "确定性收益+风险调整收益" subject to risk, with alpha search as exploration constraint? Hmm.

Maybe best answer:

(a) 硬约束（违反即失败）:
1. 合规与生存：符合法律/交易所/券商/税务规则；系统不得动用真实资金，直到验收门通过。无爆仓/不可恢复回撤/运营失控。
2. 风险预算：事前年化波动 ≤ 7%（或业主确认的等价风险预算）；最大回撤不得超过事先登记阈值（若未定，必须空白，不能算达成）。仓位/杠杆/行业/单票集中度上限（具体数值未给出，不编）。
3. 可复现与可归因：任何收益必须能映射到已登记收益源（打新、逆回购、红利低波、恐慌反转、其他经证伪存活 alpha）；无法归因的收益不能计入目标达成。
4. 纸面-实盘映射：纸面阶段须保留成交假设、容量、滑点压力测试；无真实滑点条件下，不得把理论收益直接当可交付收益。
5. 时间一致性：不能删除/修改已登记目标、基准、参数后追溯。

But L0 says compliance/survival hard. We can mention if values not given cannot be hard constraints; must be filled. For 7% target vol, we can place as "已拍板，若确定为上限则 H2". Good.

(b) 优化目标:
唯一最大化：在满足(a)下，最大化"扣除成本、容量折损、纸面-实盘折扣后的、相对于基准的长期风险调整净超额收益的稳健下界（例如 rolling 24m 的 5% 分位 IR/Calmar?）". But that uses metrics. Maybe define as "长期净超额收益的风险调整期望效用" but utility unspecified. Need be judgeable. We can define a scalar:

J = E[ log(1 + r_portfolio_net - r_benchmark_net - r_opportunity ) ] under probability model? But no model. Maybe too formal.

Alternative: J = future 24-month net excess return / realized drawdown? That's a metric. But objective can be a metric if it's what we maximize? User says不许把(c)当(b)用. Hmm. They want separation: (c)评价口径用来测量 a/b. So (b) should not be "Sharpe" because Sharpe is measurement. But any objective function needs a scalar. Could be "投资者最终财富的确定性等价" (certainty-equivalent wealth) under hard constraints. Then evaluation metrics (Sharpe etc.) estimate it. That distinguishes: maximize certainty-equivalent net wealth, not Sharpe. But for paper A-share system, maybe okay.

Let's define: Let W_T be the paper account's net liquidation value under a pre-registered benchmark and cost/capacity model. Objective: maximize the lower confidence bound of expected utility E[U(W_T)] over T = long horizon, where U is a concave, pre-registered utility representing risk aversion, with all returns net of costs and mapped to real execution. Since U not specified, can use "确定性等价收益" (certainty equivalent return) as the scalar. That is unique. But user didn't mention utility. We can propose to set it. However "只依据抽象描述" maybe we can define generically: "最大化长期净财富的确定性等价（在既定风险预算内）". It is a target function. Evaluation metrics measure it.

But old B says maximize deterministic returns + risk-adjusted returns and search alpha. Maybe objective = "最大化可归因的长期净确定性等价收益（确定性收益优先转化为资本，风险溢价按风险预算承担，alpha 仅在正期望且可复现时参与）". Hmm.

Need maybe use lexicographic objective:
- Primary: maximize long-horizon net certainty-equivalent excess over benchmark, after costs and capacity.
- If equal, prefer lower model uncertainty and higher reproducibility.
- Alpha search is an exploration constraint: allocate small research budget, not allowed to impair hard constraints.

Conflict priority: (a) > (b) > (c). If (b) conflicts with (a), stop/abandon strategy; no "high return" can compensate. If (c) metrics conflict, use pre-registered hierarchy; metrics do not override objective.

Need (2) Short/mid/long. Suggest definitions:
- 短期: holding/rebalance 1–20 trading days? For A-share, intraday quick track? The system has automatic intraday. But short should maybe 1 day to 1 month. For panic reversal 20-day. Short: 1–20 trading days, rebalance daily/weekly.
- 中期: 1–6 months? 20–120 trading days, monthly/quarterly rebalance.
- 长期: 1–3 years? 12–36 months, quarterly/annual rebalance. Or long-term structural: 3+ years. Need specific. Could say short = 1–20 个交易日（持有/评估），再平衡日频至周频；中 = 1–6 个月（21–126 交易日），再平衡月频至季频；长 = 1–3 年（252–756 交易日），再平衡季频至年频。 If strategy like 打新 annual? 打新 is event-driven but annualized over 12m. 红利低波 long. Good.

For each tier metrics from list, select and sort. Need include for selected each failure mode.

List: 年化收益、波动率、最大回撤、Calmar、Sharpe、信息比率、胜率、盈亏比、换手率、容量、生存期/在役月数、回测-实盘落差.

Need choose per horizon:
Short:
- 换手率 first as feasibility/cost gate? It's metric. But for evaluation, short term should measure: 回测-实盘落差, 信息比率, 胜率, 盈亏比, 换手率, 容量, 生存期. 年化收益 for short samples deceptive. Volatility/Sharpe maybe too noisy. Maybe order: 换手率与容量 (先证明可执行), 回测-实盘落差, 信息比率 (vs benchmark over same horizon), 胜率/盈亏比, 生存期/在役月数. 年化收益、Sharpe、Calmar 最后/不建议因为年化会骗人. But user says "每档应当用哪些口径衡量（从下列量里挑选并排序）". We can include selected metrics. For short, avoid annualized, max drawdown? Max drawdown over short can be noisy but relevant tail. Maybe include max drawdown for risk. But short-term stability shouldn't use monthly win rate only. Let's design.

Mid:
- 年化收益, 信息比率, Sharpe, Calmar, 最大回撤, 波动率, 换手率, 容量, 回测-实盘落差, 生存期. Order: 回测-实盘落差, 信息比率, Calmar, 最大回撤, 年化收益, 波动率, 换手率/容量, 生存期. Maybe.

Long:
- 年化收益, Sharpe, Calmar, 最大回撤, 生存期/在役月数, 容量, 回测-实盘落差, 信息比率. Order: 生存期/在役月数, 年化收益, Calmar, Sharpe, 最大回撤, 容量, 回测-实盘落差. Long-term should focus on survival and compounding.

Need "对选中的每一个量，给出它会在什么情况下骗人（失效条件）". There are 12 metrics. If we select many across tiers, we may need failure modes for each. Could provide a table of each metric's failure modes, then per tier ordering. That may satisfy "选中的每一个". We can select all? Better select subset per tier and provide failure modes for selected. To avoid huge, we can list all 12 with failure conditions once, then per tier ordering. But they asked for each selected. If we include all metrics, list all. Could be okay.

Let's outline failure modes:
- 年化收益: 骗人 when period short, sample not stationary, survivorship, annualizing from small n, not net costs, paper fills. High annualized can come from few lucky trades; not indicative.
- 波动率: 骗人 when returns non-normal/fat tails, autocorrelated, volatility underestimates drawdown/tail; low vol from illiquid marks or stale prices; paper no slippage.
- 最大回撤: 骗人 when path-dependent, depends on start/end, sample length; can be小 if no stress event or if strategy hides marks; can be大 due to one-off not repeatable.
- Calmar: 骗人 when max drawdown tiny in sample or annual return annualized from short; denominator unstable; can be infinite.
- Sharpe: 骗人 when returns non-normal, skew, autocorrelation, short sample, risk-free assumption, paper costs ignored; can be gamed by selling tail risk.
- 信息比率: 骗人 when benchmark mismatch, tracking error small, short sample, active positions not comparable, paper no costs.
- 胜率: 骗人 when payoff asymmetric; high win rate with large losses; small sample; can be manipulated by taking tiny profits and holding losers.
- 盈亏比: 骗人 when rare large wins dominate; sample small; not adjusted for frequency; can pair with low win rate but positive expectancy.
- 换手率: 骗人 when cost model absent; high turnover may look okay in paper but erodes real; low turnover may hide stale illiquid positions.
- 容量: 骗人 when estimated from paper liquidity, ignores market impact, borrow, crowding, alpha decay; capacity high in backtest.
- 生存期/在役月数: 骗人 when strategy lived during favorable regime; in-service doesn't mean positive; can be kept alive by no trading/zero allocation; survivorship if failed variants removed.
- 回测-实盘落差: 骗人 when "实盘" is still paper; no real slippage; can be zero because both use same assumptions; needs shadow live/paper with live signals and real quotes.

Need (3) "不输市场": benchmark choice. Given current only paper. Need choose benchmark. Options: broad index? equal-weight all market? opportunity cost. Since A-share and strategies include 打新, reverse repo, dividend low-vol, panic reversal. "不输市场" should be relative to investable opportunity set. We can propose primary benchmark = 沪深300? But given conclusion "沪深300 + 5% 结构性" and "增强型指数 + 打新彩票". The old B says A股确定性收益 + risk-adjusted. "不输市场" maybe benchmark should be a composite: 机会成本口径: 同期可实际获得的低风险收益（国债逆回购）+ 宽基指数? Need not assume. The user asks should benchmark be broad index? equal-weight all-market? or opportunity cost. We need answer. We can say use a pre-registered composite benchmark: (1) 主基准：沪深300 或中证全指? Which is "市场"? In A-share, broad index. But because portfolio includes打新 and cash management, pure equity index is wrong for cash/defensive. Opportunity cost for cash is reverse repo. Need separate: "市场基准" for equity beta = 宽基指数（如沪深300或中证全指，需业主拍板，不可事后选优）；"机会成本基准" for idle cash = 国债逆回购/货币基金；"风险调整基准" = 相同波动率下的可复制组合（如红利低波+国债+打新模拟）。 "不输市场" should be relative, not absolute, for market comparison; absolute for L0 survival? Conflict: hard constraints first; then relative excess; absolute return target only as derived from benchmark + risk budget, not independent. If conflict, hard constraints > relative not lose > absolute high return? But "收益高" maybe absolute. We can say: 硬约束 > 相对不输市场 > 绝对收益目标. Because if absolute target 30% conflicts with risk budget, abandon absolute. But old B says L1 deterministic, L2 risk premium, L3 alpha. Hmm.

Need "在只有纸面账户、无真实成交滑点" how测才不失真:
- Use live production signals with timestamped quotes, no lookahead.
- Simulate fills conservatively: use next open/next VWAP, bid-ask spread, limit order queue, volume participation caps, ST/涨跌停/停牌 rules, fees/taxes/impact.
- Paper account must include cash, corporate actions, dividends, rights, IPO allotment probabilities, subscription cash freeze, reverse repo rates, margin? No real money.
- Maintain shadow account with "pessimistic fill" and "optimistic fill" bands; report lower bound.
- Use out-of-sample paper from date after model freeze; no parameter changes.
- Compare to benchmark under same cash flows and constraints; use information ratio on net.
- Validate capacity via participation rate and market impact model; if no real executions, label as "paper theoretical", not "live".
- Run A/B: auto rail small notional? But no real funds. So only paper. Could use "paper-real gap proxy" via live quotes and order book data if available. But no assume.

(4) AI agent autonomous. As direction: "在硬约束下，系统能够无人干预地完成数据→分析→决策→交易（纸面）→复盘闭环，并在预注册验收门后逐步扩大自主权." As current acceptance: must be falsifiable. Criteria 3-5:
1. 连续 N 个交易日（e.g., 60）所有自动信号按时间戳生成，无人工修改；每个决策可追溯到规则/模型版本。假若任何人工覆盖、未来函数、数据泄露，判假.
2. 自动轨在无人工干预下，纸面账户完成至少 X 笔 (e.g., 100) 交易，成交价按保守模型；若实际无法成交比例 >? Or auto rail produces zero trades? Need choose. But without internal details, can define generic with blanks? User wants verifiable, not true by default. We can propose numbers as examples? "N=60, X=100" but not given. We can say "须由业主预注册，不能事后改；例如..." But to be verifiable, numbers needed. We can give placeholders as parameters. But maybe ok.
3. 复盘闭环自动生成归因，且与人工独立复核一致率 ≥ e.g. 95%; 所有偏差有告警。If not, fail.
4. 自主运行期间未违反硬约束（合规、风险预算、波动率<=7%、回撤阈值）。If any violation, fail.
5. 纸面-保守成交模型与中性成交模型差异在预注册范围内; 如果收益只存在于乐观成交，判假。 Or "自动轨与离线轨同一信号在独立样本上无显著差异; 若差异超过预注册阈值，判假."
6. 持续运行月数/在役月数 ≥ 6/12, 无重大故障; if downtime > threshold, fail.

Need ensure not tautological. "AI agent自主运行" can't be "系统有AI". Acceptance should be behavioral: no human intervention for N days, handles data gaps, restart, rollover, corporate actions, IPO subscription, reverse repo, risk limits. We can list.

(5) "收益高且稳定": measurable definitions.
- 高: relative to benchmark and risk budget. E.g., net annualized excess return over pre-registered benchmark ≥ 0 (not lose) and ≥ target? But target 30% only code default, conflicting. We can define "高" = 在满足波动≤7%和回撤阈值下，长期（≥36m）扣除成本/容量/纸面折扣后的年化收益超过基准+结构性收益（打新+逆回购）的稳健下界，且不是靠单一样本。 Or "高" = 事前登记的目标：年化净收益 ≥ max(基准+费用, 机会成本+风险溢价) + margin? Need not set exact. Since abstract description says 8-10% + <15% doesn't exist; 30% default. We can say "高"不能是单一30%；应定义为相对基准的净超额≥0且越高越好，同时有上限风险预算。 Actually "高" could be "长期净年化收益的置信下界超过基准+无风险+运营成本". 
- 稳定: not just low volatility. Define as (i) 收益源不集中于单一时期/单票/单因子； (ii) rolling 12m 净收益为正的比例? But "最好月月正收益" unrealistic. Better: rolling 12m excess return distribution: 5%分位 ≥0? Or max drawdown ≤ threshold; (iii) 回撤恢复时间; (iv) 在不同市场状态（上涨/下跌/震荡）条件下不依赖单一状态; (v) 参数扰动稳健; (vi) 纸面-实盘落差小; (vii) 生存期.
- Need avoid self-deception: using volatility as stability; short sample; paper returns; monthly positive can be achieved by not trading; drawdown can be hidden by valuation; benchmark selection after fact; survivorship.

Maybe define:
高 = 在预注册长期窗口（≥36个月或≥500个交易日）和容量约束下，扣除全部成本、税费、滑点保守估计、纸面折扣后的年化净超额收益的5%分位 > 0，且点估计 > 基准+结构性收益。
稳定 = 同一收益序列满足：滚动12个月净超额为正的比例 ≥ 预设阈值；最大回撤 ≤ 预设阈值；回撤恢复 ≤ 预设；收益归因中前一大收益源贡献 ≤ 预设上限；在牛/熊/震荡分状态中均不出现显著负超额；参数±10%扰动不翻转结论；纸面-保守成交模型落差 ≤ 阈值。
But thresholds need owner. We can say all thresholds必须预注册，不可事后. If not, not judgeable.

Need (6) top 3 dangerous omissions sorted by "会让系统自我感觉良好、却没有真实产出". Based on given facts:
1. 把纸面收益当真实收益，忽略成交/滑点/容量/冲击/税费/IPO中签率/逆回购可用性。 Since only paper.
2. 把评价口径当优化目标，尤其 Sharpe/胜率/月月正；导致优化指标而非真实财富，容易游戏。
3. 未把已确认有效收益源（打新、逆回购、红利低波、恐慌反转）接入自动决策链；系统可能在做已证伪的免费日线因子，自我感觉研究很多但无产出。
Other omissions: 基准未预注册、样本外/多重检验、过拟合、生存者偏差、capacity, market regimes, operational risk, 30%目标不现实. Need top 3. Sort by self-good/no output. I think 1 paper-real gap; 2 not integrating known effective sources; 3 metric as objective / monthly positive. Or "没有预注册的基准和验收门" causing goal shifting. We need choose top 3.

Then 3 falsifiable tests: Any "已达成目标" claim judged false under inputs:
- If claim positive, re-run with conservative execution model (next open + spread + volume cap + fees) and realistic IPO allotment/reverse repo rates; if net excess ≤0 or drawdown > hard limit, false.
- If claim stable, split by regime/time (e.g., bull/bear/range), rolling 12m; if performance concentrated in one regime or top 1% trades, false.
- If claim autonomous, inject data delays/missing values/broker rejects/limit-up no fill; if human intervention needed or system violates risk limits, false.
- If claim high, compare to pre-registered benchmark and opportunity cost; if not beat after costs and capacity, false.
- If claim not overfit, use multiple-testing adjustment / out-of-sample after model freeze; if no significant excess, false.
Need 3 exactly maybe.

(7) one sentence objective function. Need write one sentence. Something like:
「在 L0 合规与生存硬约束（含预注册风险预算）下，唯一最大化经成本、容量与纸面-实盘折扣后、可归因且可复现的长期净确定性等价收益，其评价只作为测量工具；若与硬约束冲突，硬约束优先。」
This is one sentence. But maybe too long. Need "作为未来所有工作的判别式". Could be:
「在不违反合规/生存/风险硬约束的前提下，唯一最大化经成本、容量与纸面-实盘折扣后的、可归因且可复现的长期净确定性等价收益；任何指标若不能证明其改善该目标，不得作为目标。」
This captures.

Reject two natural but wrong formulations:
1. "最大化 Sharpe / 收益回撤比 / 月月正收益" — wrong because these are评价口径 not objective; can be gamed, not equal to wealth, short sample, non-normal.
2. "全流程自主并持续高盈利 / 年化30%" — wrong because "自主"是手段/约束，不是收益目标；"高盈利"未定义且与风险预算/证据冲突；不可判定，且自主不等于盈利。
Maybe also reject "不输市场" as absolute hard target? But need two.

Need ensure answer follows "只依据抽象描述". We should explicitly state assumptions and unknowns: thresholds not given; we cannot invent internal details. We can provide parameterized target. But user asks deliver, so we can propose. We should not assume any未写细节. We can say "以下所有阈值必须由业主预注册；未预注册的数值一律不能用于达成声明." For 7% target vol, we use as given. For 30% annual target, mention conflict and not adopt as hard/objective unless explicitly chosen; if chosen, it's likely not feasible under 7% vol/evidence. But careful: "只依据抽象描述" means we can mention given 30% only code default not owner. So we should not treat 30% as目标. Good.

Need maybe formulate target function with hard constraints, optimization, metrics. Let's draft.

Let's structure answer:

0. 前提声明: 未给出的阈值不能假设；以下用“预注册参数”表示。硬约束优先。

(1) 目标函数
- (a) 硬约束 H (违反即失败):
  H1 合规/生存: 遵守法规、交易所、券商、税务、账户规则；纸面阶段不动真实资金，除非通过验收门；无不可恢复运营/风险事件。
  H2 风险预算: 组合事前年化波动率≤7%（按业主拍板；若未确认口径则不能判定），最大回撤≤预注册阈值，单一策略/标的/行业/因子集中度≤预注册上限。
  H3 可归因: 每笔收益归因到已登记收益源；未归因收益不计入目标达成。
  H4 可复现/无前视: 信号、数据、参数、成交模型时间戳可审计；不允许未来函数、事后改基准/参数。
  H5 纸面-实盘映射: 纸面阶段必须同时记录保守成交、容量、费用、打新中签率、逆回购可用性；未过该门不得声称真实收益。
- (b) 优化目标 O:
  唯一最大化：在 H 下，长期（预注册主 horizon，建议≥36个月）净确定性等价收益，即扣除成本、税费、滑点保守估计、容量折损、纸面-实盘折扣后，相对于预注册机会成本/基准的财富效用。若不愿引入效用函数，可等价写成“最大化经上述折扣后的长期净超额收益的风险调整下界”。必须唯一，不能同时最大化 Sharpe、胜率、月胜率。Alpha 搜索是探索子预算，不改变目标，除非证明提高 O。
  冲突优先级：H > O > 评价口径。若 O 与 H 冲突，停止/降风险，而不是牺牲 H。
- (c) 评价口径 M:
  用于测量 H 和 O：波动率、最大回撤、Calmar、Sharpe、IR、胜率、盈亏比、换手率、容量、生存期/在役月数、回测-实盘落差、年化收益。它们不是目标；不得直接优化。每个必须预注册计算口径、样本、基准、成本模型。

Need maybe "确定性等价收益" may be unfamiliar. We can explain: 单一标量，等于投资者愿意接受的确定收益以交换不确定收益；若未设效用，先登记一个。 But user didn't mention utility. We can use "长期净超额收益的风险调整下界" as objective. But that's still a metric. Hmm. To satisfy "唯一最大化什么", maybe "最大化长期净财富的确定性等价". Good.

(2) Horizons table.
Let's create table columns: 档位, 持有/再平衡, 优先口径排序, 主要骗局. Then separate metric failure modes table. Need not too huge. We can include all selected metrics.

Suggested:
- 短期 S: 持有1–20交易日，再平衡日频至周频（自动轨）；评估窗口至少60交易日，不可年化。口径排序：1 换手率/容量（可执行性） 2 回测-实盘落差（含保守成交） 3 信息比率（同窗口、同基准） 4 胜率与盈亏比（联合看） 5 最大回撤（短窗尾部） 6 生存期/在役月数。不建议用年化收益、Sharpe、Calmar 单独下结论。
- 中期 M: 1–6个月，再平衡月频至季频；评估窗口≥12–24个月。排序：1 回测-实盘落差 2 信息比率 3 Calmar 4 最大回撤 5 Sharpe 6 年化收益 7 换手率/容量 8 生存期。 Actually Calmar before Sharpe? Maybe Calmar relevant drawdown. 
- 长期 L: 1–3年，再平衡季频至年频；评估窗口≥36个月/多个市场状态。排序：1 生存期/在役月数 2 年化收益（净、相对基准） 3 Calmar 4 最大回撤 5 Sharpe 6 容量 7 回测-实盘落差 8 信息比率。 Win rate/payoff ratio less important; can include maybe not selected. 
Need "从下列量里挑选并排序" so for each tier we select subset. Need include all? We can select different subsets. Then failure modes for selected metrics. To avoid writing 12 failure modes per tier, write one global failure table for all metrics that appear. Since we include almost all, we need list all 12. That's okay.

Let's craft failure table:
- 年化收益: 短样本、非平稳、未扣成本、纸面成交、幸存者偏差、年化小样本。
- 波动率: 非正态/厚尾、自相关、流动性差/估值平滑、纸面无冲击、波动≠回撤。
- 最大回撤: 路径依赖、样本起点、未经历压力、隐藏估值、单次事件不可重复。
- Calmar: 分母回撤小或短窗导致虚高，年化收益不稳定，可被一次幸运回撤期美化。
- Sharpe: 假设正态/独立、短样本、忽略尾部、无成本、可卖尾部风险；纸面虚高。
- 信息比率: 基准不匹配、跟踪误差过小、主动仓位不可复制、短样本、纸面无成本。
- 胜率: 盈亏比不对称；高胜率可伴随巨亏；小样本；可被不止损/小止盈操纵。
- 盈亏比: 少数大赢家驱动；频率未计；小样本；未扣成本。
- 换手率: 无真实成本/冲击时无意义；高换手在纸面好看，实盘被费用吃掉；低换手可能是不交易/僵尸。
- 容量: 纸面估计、忽略冲击/拥挤/借券/涨跌停；容量随 alpha 衰减。
- 生存期/在役月数: 只说明没被关，不说明赚钱；可被零仓位/空转延长；幸存者偏差。
- 回测-实盘落差: 若“实盘”仍是纸面，落差为假零；若两边用同一成交假设，测不出滑点；需真实报价/成交或保守压力模型。

Need maybe mention "胜率/盈亏比" should be combined as expectancy. Good.

(3) 不输市场:
- 基准选择：不能只选宽基指数。建议三层基准：
  1) 机会成本基准：国债逆回购/货币基金（现金部分）。
  2) 市场基准：预注册宽基（沪深300或中证全指，必须事先固定；不能事后选表现差的）。
  3) 风险预算可复制基准：与组合相同波动/约束的可投资组合（红利低波+国债+打新模拟）——用于判断主动管理是否加分。
  Equal-weight all-market? It is a legitimate "市场" but has小盘/流动性/等权再平衡偏差；若策略容量小且可交易全市场可作辅助，不宜单独作为唯一基准。
- 相对 vs 绝对： "不输市场"应写成相对目标：净超额收益 ≥0（或 ≥交易成本+容量折损后的0）。绝对目标（如年化30%、8-10%）应作为派生/预算，不是独立硬约束；若与风险硬约束冲突，硬约束优先；若相对与绝对冲突，先满足相对不输？ Actually if absolute target 30% conflicts with 7% vol, hard risk wins. If relative not lose and absolute high conflict, which优先? We can say 硬约束 > 相对不输市场 > 绝对收益目标. Because "不输市场" is directly defined against benchmark; absolute high is aspirational. But old B says L1 deterministic etc. Hmm. We'll state.
- 纸面测法： 
  - 信号生产 live，成交按保守规则：T+1开盘/收盘+VWAP，涨跌停/停牌不可成交，成交量参与率上限，买卖价差、佣金、印花税、冲击。
  - 现金管理按实际可得逆回购利率，打新按实际中签率/配额/冻结资金模拟，不能按满额中签。
  - 同时维护三账户：乐观/中性/保守。达成声明只看保守或中性下界。
  - 与基准同现金流、同税费、同再平衡日；使用净收益、IR、滚动窗口。
  - 模型冻结后 out-of-sample paper；禁止事后调参。 
  - 若无真实成交，所有结果标记“纸面理论”，不能称“实盘”或“可交付”。

(4) AI agent autonomous:
- 方向写法: "系统在硬约束内自主完成数据→分析→决策→交易（纸面）→复盘闭环，逐步减少人工干预；自主不是目标，是手段，必须服务于 O。"
- 当期可验收项 3-5:
  1. 无人工干预连续运行 N 个交易日（建议≥60），所有信号/订单/风控动作时间戳可审计；任何人工覆盖、事后改单、未来函数即假。
  2. 自动轨在保守成交模型下完成 ≥X 笔纸面交易/再平衡，且未违反 H；若实际无法成交比例 > 预注册阈值，假。
  3. 自动复盘能对每个盈亏给出归因到登记收益源，且与独立人工/离线复核一致率 ≥ 预注册阈值；若无法解释主要盈亏，假。
  4. 注入故障测试：数据延迟、缺失、券商拒单、涨跌停、停牌、逆回购到期滚动；系统在无需人工救援下保持 H 并恢复；若需人工介入或违反风险预算，假。
  5. 自动决策与离线研究同一冻结模型在样本外纸面结果无显著劣化（差异≤预注册阈值）；若只在自动轨出问题或只在离线轨好看，假。
  Need maybe include "自主度分级" but not necessary.

(5) 高且稳定:
- 高定义: 在预注册基准/机会成本之上，长期（≥36m或≥2个完整市场周期，若数据不足则不能判定）扣除所有成本、容量、纸面折扣后的年化净超额收益的置信下界 >0；若设绝对目标，必须是 H 允许下由基准+结构性收益+风险溢价推导出的数字，而非代码默认30%。
- 稳定定义: 收益序列的滚动12个月净超额为正比例≥阈值；最大回撤≤阈值；回撤恢复≤阈值；收益源集中度不超过阈值；分市场状态（牛/熊/震荡）不出现显著负超额；参数扰动和保守成交模型不翻转结论；生存期≥阈值。
- 自欺: 
  1. 拿波动率当稳定：低波动可能来自不交易、估值平滑、卖尾部。
  2. 短样本外推：小样本年化、月月正。
  3. 纸面收益当真实：无滑点、无容量、无中签率。
  4. 事后基准/参数选择。
  5. 胜率/Sharpe当目标优化。
  6. 忽略多重检验/因子挖掘。

(6) Top 3 omissions:
Need sort by "会让系统自我感觉良好、却没有真实产出". 
1. 纸面-实盘鸿沟未作为硬约束：paper account can show profits with impossible fills; system feels good but no real output.
2. 已确认有效收益源未接入自动决策链：打新、逆回购、红利低波、恐慌反转 mostly not integrated; system spends on已证伪免费日线因子，研究多但不产出.
3. 目标函数未分层/未预注册，指标替代目标：Sharpe/胜率/月月正/30%默认值/7%波动混用；导致优化可游戏指标，而非真实净确定性等价.
Maybe also "没有基准和验收门" but that's within 3. Or "没有容量/生存期约束" included 1.

Falsifiable tests:
- 收益声明: 用保守成交+真实费用+容量+中签率+逆回购可达性重算；若净超额≤0或回撤>硬约束，判假。
- 稳定声明: 分市场状态、滚动12m、剔除前1%最赚交易、参数±10%扰动；若结论翻转或正收益集中单一状态/少数交易，判假。
- 自主声明: 注入数据延迟/缺失/拒单/涨跌停/停牌，冻结模型运行连续N日；若需人工干预、违反H、或无法归因，判假。
- 高收益声明: 与预注册基准和机会成本比较，且做多重检验校正/样本外；若未通过，判假。 Could be 3; maybe combine.

(7) One sentence:
「在不违反合规、生存与预注册风险硬约束的前提下，唯一最大化经成本、容量与纸面-实盘折扣后、可归因且可复现的长期净确定性等价收益；所有指标只用于测量，不能替代该目标。」
Need maybe mention "基准". Add "相对于预注册机会成本/基准". 
Final sentence:
「在合规、生存与预注册风险硬约束下，唯一最大化经成本、容量与纸面-实盘折扣后、可归因且可复现的长期净确定性等价超额收益；指标只作测量，冲突时硬约束优先。」
Good.

Reject two wrong formulations:
1. 「最大化 Sharpe/Calmar/月月正收益」— 错：评价口径当目标，可被游戏，且不等于财富；短样本/非正态/卖尾部可骗。
2. 「全流程自主并持续高盈利/年化30%」— 错：自主是手段不是目标；高盈利未定义且与硬约束/证据冲突；不可判定，且自主不保证盈利。
Maybe also reject "不输市场作为绝对收益保证" but only two. We can include "不输市场不能写成绝对不亏" maybe. But two enough.

Need ensure no assumption of internal details. We can mention "所有具体阈值（N、X、回撤上限、滚动窗口）未给出，必须由业主预注册；以下用建议值/占位符，不能事后改。" Good.

Need maybe include "L0-L3" maybe map: Hard constraints = L0; optimization = L1+L2? Alpha search = L3? We can mention in (1): The objective doesn't contradict old B: L0 hard, L1/L2 feed O, L3 alpha search only if improves O. But not necessary.

Need consider if "不输市场" should be hard or objective. We can place as optimization target relative. But user asks "确保不输市场 + 多重盈利 + 收益高且稳定". We can say "不输市场" is O's lower bound/relative target, not hard constraint? But if it's "确保", maybe hard? However hard constraints are "违反即失败，不是收益". "不输市场" is收益 relative, so cannot be hard under L0? But could be a hard performance constraint? The user distinguishes hard constraints as not收益. So "不输市场" belongs to optimization target or evaluation. But they ask conflict priority. We can state "不输市场"应作为优化目标中的相对基准约束/下限，不是合规硬约束；若强制成硬约束会导致为了不输而冒生存风险。 Hmm. But "确保不输市场" sounds hard. But according to L0, hard constraints are survival/compliance not收益. So better: put "不输市场" as optimization target (relative lower bound) or evaluation. But (3) asks relative vs absolute. We can say: 写成相对目标，且作为优化目标的约束/评分，不写为绝对硬约束。 In conflict: hard survival > relative not lose > absolute high. But if "not lose market" is hard performance constraint, it could force risk. So we say not hard.

Need maybe define "多重盈利（短期、中期、长期）" as separate sleeves, but objective single. In (2) we define horizons. Should mention multiple horizons are not multiple objectives; they are evaluation/portfolio sleeves. The optimization remains single long-term net certainty equivalent. If short/mid/long conflict, long-term and hard constraints win. But perhaps short-term provides liquidity, mid-term risk premia, long-term compounding. We can state: 三档是评价/资金分层，不是三个并列最大化目标；最终合成到 O。

Need maybe include "打新沪市年化12%、深市6.2%" as deterministic收益源. In hard/optimization? It's part of L1 deterministic. In objective, these should be integrated. We can mention in O: known effective sources are inputs to O, not separate goals. The alpha search L3 must not cannibalize L1/L2.

Need maybe include "目标波动率 7%" in hard. But if target vol 7% is not a hard ceiling? "目标波动率" could be target, not max. We can phrase: "若 7% 是已拍板的风险预算，则 H2：事前年化波动≤7%；若只是目标，则它是 O 中的风险惩罚参数，不是硬约束。未确认前不能判定." This respects uncertainty. But user likely expects use 7% as hard? We can say "按业主拍板，暂列硬约束；口径需预注册." Good.

Need maybe mention "30% annualized only code default" not adopt. In (5) high definition: "30%不能作为目标，除非业主显式拍板且通过可行性/风险预算检验." Good.

Need maybe mention "8-10% + 回撤<15% 不存在" in (5) or (3). The prescription says positioning should be "增强型指数 + 打新彩票". We can mention: Target should be "benchmark + structural (IPO/repo/dividend low-vol/panic reversal) + alpha search", not high stable allocation. Maybe in benchmark section: "基准应设为宽基增强+打新/逆回购/红利低波可复制的组合." Good.

Need maybe craft final answer in sections exactly numbered. Need use Chinese. Should be clear.

Let's plan final:

Start:
"先声明：抽象描述未给出具体阈值；以下将阈值写成必须预注册的参数。未预注册的数值不能用于'已达成'。所有分类遵循：硬约束不是收益；优化目标唯一；评价口径只测量。"

Section (1):
Use bullet lists:
(a) 硬约束 H:
- H1 合规/生存...
- H2 风险预算: 7% vol etc.
- H3 可归因...
- H4 可复现/无前视...
- H5 纸面-实盘映射...
可能 5 items.
(b) 优化目标 O:
"唯一最大化：J = 长期净确定性等价超额收益 (相对于预注册基准/机会成本)，扣除成本、税费、滑点保守估计、容量折损、纸面-实盘折扣，并只计入满足 H 的路径。"
"若不用效用词：最大化经上述折扣后的长期净超额收益的风险调整下界。"
"Alpha 搜索是 L3 子预算，只有提高 J 才保留。"
"冲突：H > O > 评价口径。"
(c) 评价口径 M:
List metrics. "它们不是目标；禁止直接最大化 Sharpe、胜率、月胜率、Calmar。" 
Maybe mention "每个指标必须预注册基准、窗口、成本模型。"

Section (2):
Table for horizons. Then table for metric failure modes. To avoid too long, maybe combine: Horizons table with selected metrics ordered and "主要失效". But user wants for each selected metric failure. A global failure table after horizons is better.

Horizons table:
短期 | 1–20交易日，日/周再平衡；评估≥60交易日 | 换手率→容量→回测-实盘落差→信息比率→胜率/盈亏比→最大回撤→生存期 | 不用年化/Sharpe单独下结论
中期 | 1–6个月，月/季再平衡；评估≥12–24个月 | 回测-实盘落差→信息比率→Calmar→最大回撤→Sharpe→年化收益→换手率/容量→生存期 | 
长期 | 1–3年，季/年再平衡；评估≥36个月/多状态 | 生存期/在役月数→年化收益→Calmar→最大回撤→Sharpe→容量→回测-实盘落差→信息比率 | 

Maybe include "持有期/再平衡期" exactly. Good.

Metric failure table: 12 rows. Could be long but acceptable. Use concise.

Section (3):
基准选择:
- 三层: 机会成本 (逆回购/货基), 市场 (预注册宽基如沪深300/中证全指; 等权全市场可辅助), 可复制风险预算 (红利低波+国债+打新模拟).
- 相对 vs 绝对: "不输市场"=相对，净超额≥0；绝对目标派生。冲突: 硬约束 > 相对不输 > 绝对高收益。
- 纸面测法: bullet list.

Section (4):
AI agent autonomous:
- 方向写法.
- 可验收判据 5 bullets.
Need ensure not tautological. Include "N, X, 阈值预注册".

Section (5):
高/稳定 definitions:
- 高: bullet.
- 稳定: bullet.
- 自欺: list.

Section (6):
Top 3 omissions:
1 paper-real gap
2 effective sources not integrated
3 objective/metrics混用/未预注册
Then 3 falsifiable tests:
1 conservative execution recalc
2 regime/sample robustness
3 autonomous fault injection + benchmark/multiple testing maybe. Need exactly 3. Could combine benchmark and multiple testing in one? The user says 3条可证伪检验. We can write three:
- 对收益声明...
- 对稳定声明...
- 对自主声明...
Maybe also include high? But three enough. We can mention any "已达成" claim must pass all.

Section (7):
One sentence and two rejected.

Need be careful not to overstate "确定性等价" as if utility given. We can phrase "若业主未给效用函数，先把它定义为预注册的凹效用/或风险调整下界；否则不可判定." But maybe too much. We can say "确定性等价收益（或等价的预注册风险调整下界）". Good.

Potential issue: User asked "对(b)要说明它唯一最大化什么，以及它与(a)冲突时谁优先." We do.

Potential issue: "不许把(c)当(b)用." We emphasize.

Potential issue: "对你选中的每一个量，给出它会在什么情况下骗人" We list all metrics in failure table. If selected subset per tier doesn't include all? We include almost all. For short, we didn't select 年化收益, Sharpe, Calmar? But failure table includes them anyway. That's fine. But if we say "不建议用", they are not selected for short. For mid/long selected all. The table covers all 12. Good.

Potential issue: "短期/中期/长期三档：分别建议定义为多长（给出具体的持有期/再平衡期）" We provide.

Potential issue: "基准应该怎么选（宽基指数？等权全市场？还是机会成本口径）？" We answer.

Potential issue: "在「只有纸面账户、无真实成交滑点」的条件下，怎么测才不失真？" We answer with conservative models.

Potential issue: "AI agent自主运行这一条：作为方向该怎样写，作为当期可验收项又该怎样写（要能被判真假，而非恒真）？给出3–5条可验收判据。" We provide 5.

Potential issue: "「收益高且稳定」：把「高」与「稳定」各自落成可测的定义；并指出把它们合成一句话时最容易产生的自欺" We provide.

Potential issue: "最危险的三处遗漏 ... 以及3条可证伪的检验：任何「已达成目标」的声明，在什么输入下会被判假。" We provide.

Potential issue: "最后：如果只能保留一句作为该系统的目标函数... 并给出你拒绝的两种..." We provide.

Need maybe mention "多重盈利" in objective: multiple horizons are not multiple objectives. We can say in (2) intro: "短期/中期/长期不是三个并列最大化目标；它们只是持有期/评价层。最终只最大化一个 J。" This is important.

Need maybe mention "L0/L1/L2/L3" mapping:
- L0 = H.
- L1/L2 = 收益源进入 O.
- L3 = alpha search as探索子预算.
Could include in (1) maybe.

Let's refine target function:
"J = 长期净确定性等价超额收益 = CE( {r_t_net - r_benchmark_t_net - r_opportunity_t} )，其中 r_net 已扣税费、滑点、冲击、容量折损、纸面-实盘折扣；只统计满足 H 的路径。"
This is concrete. "CE" is certainty equivalent under pre-registered concave utility. If utility not given, use "预注册风险调整下界" but that's metric. Hmm. We can define CE generically: "用业主预注册的风险厌恶参数把收益分布压成单一标量". That's a goal, not a metric. Good.

Hard constraints H:
- H0 合规/生存.
- H1 风险预算: ex-ante vol ≤7%, max DD ≤预注册, concentration limits.
- H2 可归因/可复现: 所有收益映射到登记收益源; no look-ahead; audit.
- H3 纸面-实盘门: 纸面阶段不能声称真实收益; must pass conservative execution/capacity/IPO/repo realism.
- H4 不因优化目标违反 H; if conflict, H first.

Maybe "不输市场" as H? We don't put in H. Good.

Evaluation M:
- For H: compliance violations count, ex-ante/realized vol, max DD, concentration, audit failures, paper-real gap.
- For O: net annualized excess, Sharpe, IR, Calmar, rolling 12m positive, etc.

Need mention "评价口径用来测量 a/b" not target. Good.

Let's think about "稳定" definition with "月月正收益". The old A says "最好月月正收益"; we can say not use as stable because can be achieved by cash/zero risk. Instead use rolling 12m positive proportion and drawdown. Good.

"高" definition: Since 30% annualized only code default, we should not adopt. We can say "高"必须是相对：净超额 >0 且越大越好；若设绝对高，必须由基准+风险预算+结构性收益推导，且通过历史/纸面证据。 The evidence says free daily info priced; effective sources annualized 12%/6.2% for打新, Sharpe .62 for红利低波, panic reversal +1.31 vs .31. So absolute 30% likely not supported by given evidence. We can mention "在给定证据下，30%不应作为目标；8-10%+回撤<15%的'高稳配置'也不存在；定位应改成增强指数+打新彩票." This uses given prescription. Good.

Need maybe mention "目标波动率 7%" and "年化30%" conflict: At 7% vol, 30% return likely impossible? Not necessarily but likely. We can say "若同时把30%当目标，会与7%风险预算和已证伪结论冲突；必须二选一或降级为探索目标." Good.

Need maybe mention "纸面双账户" old A: use dual paper accounts? We can say "纸面双账户只能作为评价工具，不能作为硬约束/目标；若两个账户共享同套成交假设，不能测滑点." Good.

Need maybe mention "自动轨/研究轨": In autonomous acceptance, require both auto and offline same frozen model. In paper testing, separate execution rails. Good.

Need final answer not too verbose? Desired oververbosity 5. But user asks extensive. We can produce around 3000-4000 Chinese characters? Maybe 5000. Need keep readable. We have enough.

Let's start drafting final.

Potential final structure:

```
先声明...
(1) 目标函数
(a) 硬约束 H...
(b) 优化目标 O...
(c) 评价口径 M...
```

In (b) maybe write:
"唯一最大化 J = CE(长期净超额收益)。净超额 = 策略净收益 - 预注册基准收益 - 现金机会成本。净收益已扣... Alpha搜索是L3，只有在提高J时保留。"

Conflict: "H > O > M. 当 H 与 O 冲突，停止/降风险；当 M 与 O 冲突，以 O 为准，M 用于诊断。"

(2) table. Let's write failure table concise.

Metric failure table:
| 量 | 何时骗人 |
...
Need include all 12. That's a lot but manageable.

(3) maybe bullet.

(4) bullets.

(5) bullets.

(6) bullets.

(7) one sentence and two rejections.

Need ensure not use too many English. Use Chinese. Terms: Sharpe, Calmar, IR okay.

Let's write final in Chinese.

Double-check if any assumptions? We mention "建议值/占位符必须预注册". We use "N=60, X=100" as example? We can phrase "例如 N≥60，X≥100，具体预注册". That's okay. But user said don't assume未写细节. We can say "所有 N/X/阈值未给出，必须预注册；以下给出可验收的结构，数字用占位符." Maybe avoid concrete numbers? But they ask 3-5条可验收判据, not necessarily numbers. We can include "预注册的 N" instead of 60. That's verifiable if N set. Good. But "可判定" requires numbers. We can say "先预注册 N、X、阈值；例如 N=60，X=100，但不得事后改." That is fine.

Need maybe mention "基准选择" specifics: "沪深300 或 中证全指" but user didn't specify which. We can say "宽基指数（如沪深300或中证全指，二选一预注册）". That's using given "沪深300+5%". Good.

Need maybe mention "等权全市场" as auxiliary. Good.

Need maybe mention "机会成本口径" for cash. Good.

Let's compose final.

Potential issue: In (1)(a) I put "目标波动率 7%" as hard constraint. The user said "目标波动率 7%（业主拍板）". "目标" could be optimization target. But I can phrase "若该拍板表示风险预算上限，则 H；若只是目标，则入 O 的风险惩罚，不是硬约束。未确认口径不能判定." That is nuanced. Good.

Potential issue: "最大回撤≤预注册阈值" but no threshold given. We can say "未给出则不能判定，不能事后填." Good.

Potential issue: "不输市场" as relative target. We can put in (3): "应写成相对目标，作为 O 的下限/评价，不写成绝对硬约束." Good.

Potential issue: "绝对目标 30% only code default" mention not adopt. Good.

Let's now produce final.
