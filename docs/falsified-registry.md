# FinAgent 证伪登记簿 (falsified-registry)

> **生成时刻**: 2026-09-19 (本表是 point-in-time 快照; 记忆文件自带 modified 时间戳, 引用时以记忆头标注的日期为准)
> **输入**: `C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\` 共 **323** 个记忆文件 (ls 全量), 逐文件读 judgement 正文
> **入库条目**: **85 条** —— A 真死 40 · B 有条件活 27 · C 证据不足 18
> **2026-10-31 复算订正**: 原值 **A41 / B27 / C17** → 新值 **A40 / B27 / C18**。怎么数的: 按 `## 1/2/3` 各栏表格逐行取行首编号(A/B/C 前缀+数字) —— A 栏物理 41 行, 其中 `A34` 已被划改为 `~~A34~~ → **C18**`(2026-10-16 判据: 未回测 ⇒ 不得判死) ⇒ A 活条目 40; B 栏 27; C 栏 18(含新增 C18); 合计 40+27+18 = 85 = 表头总数。命令: `python311 -X utf8 -c` 内联计数, rc=0。
> **唯一目的**: 防止后来者 (或下一次的我) **重走死路**, 同时**防止把真信号当死路扔掉**。

---

## 0. 读法与三条纪律 (先读这里, 否则本表会被误用)

本表**不是死清单**。三条纪律来自用户两条永久生效的方法论批评
([[work-style-no-overfalsification]] 2026-09-13, 永久生效) 与第三条批评
([[finagent-single-factor-to-composite]] 2026-09-14):

> **① 单变量证伪谬误**: 判死前先问「这个结论是单变量得出的吗(没控 市值/连板/行业/题材/regime)?」
> **② 只认「正向选股」为活**: 是不是只把「正向/可交易/全市场」当活?
> 反向信号 / 回避信号 / 理解层发现 / 窄而真(子集) **都必须单独计价**, 不能一概归「死」。
> **③ 代理≠维度**: 「dt_inst_net 死了」≠「机构资金持续性这个维度死了」——
> 每维度只造了一个粗糙代理, 拿代理的失败宣判维度死亡 = 范畴错误。

**分栏判据**:

| 栏 | 含义 | 判据 |
|---|---|---|
| **A 真死** | 有 OOS/多变量/多口径证据支持 | 四问全过 + 多因素边际不显著 + 多执行方式全负 + 反向也≈0 |
| **B 有条件活** | 窄而真 / 特定 regime / 反向 / 回避 / 理解层 / β(非α但真) | **本栏最容易被误归「死」** |
| **C 证据不足** | 单变量 · 样本塌缩 · 窗口自设 · 口径混用 · 未测 | **不该当结论用** |

**报「0」必注类型**(四条): ①测了没翻 ②数学不可能 ③零对象 ④零触发 —— 见 §4。

**元限制(必须与 A 栏一起读)**: [[finagent-factor-library-oos-audit]] 的 33 因子审计结论是
**全部「形式切分·实质全样本」, 0 强 OOS 0 弱 OOS**。即: A 栏绝大多数「真死」的「OOS」实际是
60/40 单次时间切分且 horizon/存活在全样本上反复偷看 —— **是「弱 OOS」不是「预注册 OOS」**。
唯一真正的强 OOS 动作是 #311 资金流追高预注册([[finagent-flow-chase-preregistration]])。
⇒ 读 A 栏时把「OOS」降一档理解; 但**「降一档」不等于「推翻」**——A 栏多数结论同时有
机制(+ 多口径 + 独立数据源复现)支撑, 不只是显著性。

---

## 1. A 栏 —— 真死 (40 条)

### A-1 因子族: 稠密日频/季频信号

| # | 原结论 | 判据/证据 | 证伪方法 | 影响面 | 出处 |
|---|---|---|---|---|---|
| A1 | **资金流因子** `main_net_flow`/`super_large_flow`/`moneyflow_surge` 无做多α | 高组净超额 −0.58%~−1.25%, **t≈−8~−12**(5年窗口); sfc=1.0(100%方向稳定)+置换 p=0.01 → 排除 regime 依赖, **是结构性负α非β非α** | **多口径**: 水平/突变/做多/做空全负; 翻转(做多净流出)也不成立(低组毛≈0 被非流动性成本吃掉)。**非单变量**: 已做 Spearman vs 5日动量 +0.59(追高马甲)+置换 | 稠密日频资金流整族判死; 唯一用法=回避(见 B3)。因子池决策=不更新 | [[finagent-moneyflow-factor-dead]] · [[finagent-gf-p0p1-falsified]] |
| A2 | **revenue_growth** 是 look-ahead 马甲 | h20 毛超额 **+1.18% t=4.7 → +0.029% t=0.11**(真实披露日 pub_date 口径替换法定截止日口径后); 10年重验 t≈0 sfc=0.5 | 机理=**水晶球**: 坏公司常逾期披露, 截止日口径提前「知道」坏消息→虚增 long α。**多口径**: 行业中性化后仍归零(85%个股α是真的但 alpha 本身是假的) | 财报基本面家族**全死**(42条全 FAIL); 「营收成长有 alpha」规律撤销 | [[finagent-fundamental-factor]] · [[finagent-revenue-growth-regime-downgrade]] · [[finagent-10yr-backfill-reverify]] |
| A3 | **质量/利润增速** roe/roa/net_margin/profit_growth 全证伪 | 白马拥挤: 做多高质量**系统性跑输**(PandaAI 5年 q_roe_adj −11.3% / q_roa −11.5%); roe h5 净 −0.0031 t−3.88 毛α就负 | **独立数据源复现**: FinAgent reverify + PandaAI 27因子 5年回测双确认; 机制=核心资产拥挤 | 质量/成长/杠杆三族 5年全 NEGATIVE; ROE 是「拥挤的错误质量度量」 | [[finagent-fundamental-factor]] · [[finagent-pandaai-5yr-value-only]] |
| A4 | **dt_inst_net 作为可交易信号已死** | sub-period: train h5 **+2.06%(t=11.3)** vs test **−0.87%(t=−7.2)**; 分年 2016 +4.8%/2017 +9.2% → **2021 起全负**; #312 分母shift修复后 h20 净 NW t **1.74<2**; #366 全量 99条 FAIL | **多口径多轮**: ①纯统计(sub-period t=−6~−8) ②机构组成漂移 ③窗口错位 bug 修复 ④预注册后作废(supersede 链)`6f890ce0→3f9c83f5` | 「唯一真信号」降为 **2016-17 历史 relic**; 活信号清单归零 | [[finagent-dt-inst-net-factor]] · [[finagent-dtinstnet-overlay-reframe]] · [[finagent-split-0.7-reverify]] |
| A5 | **insider_net(股东增减持)彻底证伪** | 10年 15/15 配置 **全 FAIL**, 决定性闸门「动态成本后净超额>0」全挂; 增持净 −0.29~−0.53%, 减持 d=60 连毛都转负 | **多方向多窗口**: 增持(象征性)+减持(动态成本杀短窗口) × d=10/20/60 × h=5/10/20。动机判据=**动作罕见性/成本**(增持 54.5% <0.1% 仓位=护盘做样子) | 第三个「稠密事件」家族证伪; 「实名(粒度清)≠信息含量高」 | [[finagent-insider-net-factor]] |
| A6 | **analyst_upside 无可交易α** | 毛超额 +0.756%(h20 test t7.37)但 **净≈0**: top10% 净 +0.114% t=1.11; top5/10/20 净全负; 净t 1.21/1.33/1.41 全<2 | **多口径**: ①集中化扣动态成本 ②零售可执行性四问(top50 行业≤2只后 t5.15→t2.02) ③2025-09-05 gate2 加显著性检查时**唯一 PASS→FAIL 翻转** ④复权口径错配 bug(未复权÷前复权)修复重跑 | 毛 0.76% 拆解 = 费用0.20% + 流动性溢价0.44% + **行业动量β 0.36%** + 残差0.20%(不显著) | [[finagent-analyst-upside-coverage]] · [[finagent-net-gate-significance-flaw]] |
| A7 | **size 作为可交易 alpha 死** | 幸存者修正后 test 超额 +1.581%→**+0.734%**, 净 **+0.70%→−0.205% 转负**; NW t 翻号 **7.20→1.82 PASS→FAIL** | **三层假象各自剥掉**: ①幸存者偏差(加入 341 北交所微盘 + 147 退市票) ②低估动态成本(短窗口) ③β非α。**多信号源**: 10yr PASS 高度依赖 2016 壳资源暴涨(一次性) | size 从活信号清单**降级为 β tilt**(见 B8) | [[finagent-size-survivorship-bias]] · [[finagent-nw-t-regime-harness]] · [[finagent-cost-kill-rerun-complete]] |
| A8 | **估值/价值因子**(pe/pb/ps/pcf) 是小市值马甲 | train 正 test **反转**; RANK(v)±RANK(size) 分解: 剥规模后价值归零转负; v_bm_large −5.4% / v_gross_large −11.96% | **两个独立数据源**: FinAgent 4年 + PandaAI 5年(价值 P1 +6.5~+10.8% → **P2 全归零/转负**) | 「价值唯一活口」结论被推翻; 价值+毛利率质量=100%小市值马甲 | [[finagent-size-value-validation]] · [[finagent-pandaai-5yr-value-only]] · [[finagent-pandaai-size-dominates]] |
| A9 | **组合/因子族合成不造 α** | 4/4 族 net 全 FAIL + **3/4 净增量为负**(比最强单代理更差); size+analyst_upside 组合 h20 净 +0.492% 仅 size 单独(+1.307%)的 **1/3**, vs_best_single 增量 −0.815% | **多族多口径**: 等权 z-score; 关键测度=净增量(非「更平滑」); 「组合零α因子仍是零α」在 LLM 闭环 Phase2 独立复现 | P0 路线(维度复用→合成)定案为死; **组合是降噪/风险预算工具不是 alpha 发生器** | [[finagent-factor-family-synthesis-p0]] · [[finagent-composite-no-increment-float32]] · [[finagent-llm-researcher-phase1]] |

### A-2 因子族: 价格/量价/技术面

| # | 原结论 | 判据/证据 | 证伪方法 | 影响面 | 出处 |
|---|---|---|---|---|---|
| A10 | **7 个纯量价技术因子**全部负超额=反转 | 4年重验 **21/21 全 FAIL**; 最强反转: vol_ratio 放量 t=−7.14/−8.31/−8.91, turnover_zscore t=−7.58/−7.50/−7.21 | 覆盖 0.995-1.000, gate9 全过(无缺失偏倚), data_contract 全 True → **不是数据问题** | 追高/放量/高换手做多 = 系统性反转亏损 | [[finagent-price-available-since-stale]] |
| A11 | **LMW 经典 K 线形态**无方向性预测力 | 9 形态日均超额**全为负且显著**(|t| 1.8~11.1), 无论看涨看跌; 样本巨大(锤子 85.9万次/十字星 111万次/2590 交易日) | 事件研究 + 横截面超额, 乐观 MOC 入场(若此口径都证伪则必然死); 机制=形态股=近期异动落刀**马甲** | 「比 LMW 原文更彻底证伪」; 与稠密价格信号死二分一致 | [[finagent-lmw-candlestick-dead]] |
| A12 | **gap 开盘跳空因子**16 组合全死 | 做多低开 **t=−6.02/h5, −5.66/h10**; 高开也无α; **全 16 组合净超额为负** | IC 符号随入场时点翻转(当日开盘 IC −0.066 vs 次日开盘 +0.016)两方向都远低于成本门槛; pre_close 除权日口径已核实 | 低开低吸(方向B)证伪 + 镜像也无α; 唯一活口=**低开当排除过滤器**(B栏) | [[finagent-gap-factor-dead]] |
| A13 | **量比**不作独立闸门 | 控制涨幅后「放-缩」20日前向差随涨幅**单调递增**至 9-11% 桶 **−15.61%**; 增量被 size 放大 **~12x**(小盘 −26.9% vs 大盘 −2.16%) | **真机制=流动性幻觉**: 缩量涨停(一字板买不进)+17.4% vs 放量涨停 +1.8% —— 负差是「买不到的收益」造成的 | 被「价维#24 + size + 涨停次日不追」三重覆盖, 不单独 ship | [[finagent-volume-ratio-independent]] |
| A14 | **参数调优「因子自身态」5 干预是幻觉** | look-ahead bug: net[t] 是前向 h 日收益却只 `shift(1)`; 修 `.shift(h)` 后**自身态全塌回基线**(analyst own_ma 0.568→0.083, insider kelly +0.138→−0.203) | 三条铁证: lag-1 自相关 0.80; P(net[t]<0｜net[t−1]<−1%)=0.793 vs 基线 0.206; 正确对齐后预测力消失 | dt_inst_net 最优组合 **0.584/0.572 → 诚实 0.512**; 旧记忆需修正 | [[finagent-param-tuner-lookahead-bug]] |
| A15 | **数学干预=放大器非发生器**(单数学粒度) | 12 数学干预逐个单扫 23 死因子: **无单一数学能翻正**; 翻正多的 kelly/own_dd_off/own_ma 全 boundary/peak + keep 塌缩到 5-15%; own_vol_target 翻正 **0 个**(尺度不变量) | **两层一致**: 单数学层(23因子) + 2/3 组合层(全部 top 组合 †boundary 且 sharpe 仍负) | 「加大数学干预能造出第二个信号」被否; 瓶颈在可部署信号数量不在数学 | [[finagent-dead-factor-single-math]] · [[finagent-module-factor-grid]] |

### A-3 数据域/策略/模型

| # | 原结论 | 判据/证据 | 证伪方法 | 影响面 | 出处 |
|---|---|---|---|---|---|
| A16 | **ML 方向预测四题面全部证伪** | GBDT AUC **0.496**(低于掷硬币)/日线LSTM 0.498/分钟 MCC 0.007; OOS ic_excess3d **−0.0045**(318K 样本); 横截面 rank AUC **0.523→0.487**(rank归一化本身也证伪) | **强模型对照隔离变量**: GBDT(能捕捉任意非线性)同特征同目标 → **不是模型弱, 是特征无信号**; 四题面(绝对方向/超额方向/横截面rank/分钟)全死 | 日线ML模型 09-03 下线(`DAILY_MODEL_ENABLED=False`+权重 0.7→0.0); 分钟模型 08-29 下线 | [[finagent-ml-no-alpha-conclusion-20260828]] · [[finagent-valuation-ab-20260829]] · [[finagent-ml-daily-decommission]] · [[finagent-ml-critique-verified-20260829]] |
| A17 | **事件驱动「次日延续」三条路全证伪** | 涨停日线派生 / 龙虎榜席位(2年 25560条) / 封板时间(1年 17397条) 三回测**全无次日可交易α**(扣 0.3% 双边后全负) | 结构性根因: A股 **T+1 + 涨跌停** 把「当日封板买→次日高开卖」的正期望变成散户「次日开盘追入」的负期望 | 方向预测+事件驱动双双死后, 剩余唯一杠杆=LLM 研究员化 | [[finagent-event-driven-dead-20260829]] · [[finagent-limitup-no-chase]] |
| A18 | **涨停次日追入死** | 可交易子集(次日开盘买)**无一突破 0**; 最高「早封×开板」+0.24% 但胜率 48.9%<50% + 中位 +0.00%(右尾驱动), 扣摩擦 **−0.06%** | **切片穷举**: 早封/下午封/一字/早封×换手/早封×开板/早封×非一字 全列; 「早封板+5.7%」定位=一字板隔夜跳空(+5.89%)买不进 | 已落地「涨停次日不追」硬过滤(超级牛市豁免), 回测坐实拦对了 | [[finagent-limitup-no-chase]] · [[finagent-seal-time-backtest]] |
| A19 | **龙虎榜「对手盘结构」三席位是负向拥挤** | 严格回测(open[t+1]入场+动态成本+中性化+DSR): hot_north(游资+北向) test 超额 −0.315% t=−5.49 **6闸门全崩 DSR≈0**; smart(机构+游资+北向) t=−2.00 | **裸回测 vs 严格回测的完整反转**: 裸回测 IC 翻倍 0.055→0.091 是**假阳性**(close[t] 入场=look-ahead + 捕获追高跳空) | 「加入游资+北向会稀释/摧毁机构-only α」(t=+8.63 → −2.00); 留口子=拥挤规避过滤器(B14) | [[finagent-seat-structure-5d-alpha]] |
| A20 | **LLM 读龙虎榜对手盘 → 方向, 零增量** | v2 定案 200 样本: LLM down 命中 **53.2% ≈ 量化基线(53.3%/54.3%) ≈ 掷硬币**(基线 55.5%); v1 的 75% 是 8 样本偶然 | **靶子自认错误**(比证伪更重要): 用「次日方向」测一个「5日持有」因子=在无信号靶子上找增量=必然证伪; 且 5日口径也独立证伪 | 「读博弈」正路已封; 教训=靶子选错会伪造死刑 | [[finagent-llm-event-reader-dead]] |
| A21 | **大宗交易数据域全域证伪** | 折溢价率 + 机构专用净买入 **两维度 12 回测全 FAIL**; 净超额全负 −0.10~−0.30%; **PBO=1.0** | 机制对照: 龙虎榜是**触发式披露**(异动日真金白银) vs 大宗是**日常议价通道**(机构专用常双边出现, 净额抵消 74% 为 0) | 「机构净买入有α」精确到「**龙虎榜机构席位**」, 非泛「机构事件」 | [[finagent-blocktrade-domain-dead]] |
| A22 | **GARCH 动态止损无风控价值** | 前提成立✓(α+β=0.999); 但**所有止损规则总 PnL 全负**; 关键证伪=ATR 缩放单腿最大亏损(−6433/−8232/−8976)**比固定止损更宽**(−3312/−3400/−5454) | 「高波动放宽止损」不但没保护左尾反而放大最大亏损; 与「卖太早成本>保护收益」一致 | 风控叠加非α; 「加止损」不是修复手段(见 A23 同结论) | [[finagent-garch-stop-loss-dead]] · [[finagent-grid-structural-rejection]] |
| A23 | **网格交易 = 结构性否决**(做空波动率) | 10年牛熊全周期: **网格α(相对同敞口半仓)在所有熊市场景都是负的**(−2%~−26%); 真实 ETF 重跑 9 只验证; 超额与「持有收益」**反相关**(钉死半仓暴露假象) | ①index_daily 代理 vs 真实 ETF 逐位吻合(代理没骗人) ②martingale 不爆(现金封顶=满仓套牢) ③5 缺陷逐条验证全成立 | 归档进「已证伪死策略」; 定位=防御性暴露管理工具(且防御性依赖波动率 regime) | [[finagent-grid-backtester]] · [[finagent-grid-structural-rejection]] |
| A24 | **vol targeting 全局部署证伪** | **指数依赖**: 上证 Sharpe 0.45→0.56 但**中证1000 0.22→−0.13**(CAGR +2.1%→−2.7%); 慢(L=60)>>快(L=20) | 逐年拆解机制: 牛市让出 −50~−70% 收益, 熊市只救回 +13~+23% —— A股泡泡更大更频繁 | 不部署全局 position_multiplier; 它恰好在小盘高波动=唯一活口期降杠杆 | [[finagent-nonquant-research-20260903]] |
| A25 | **行业/板块轮动全死** | 申万 L1(32行业) spread −0.101% 分年 sign-flip; **L2(131行业) −0.106%**(细粒度不救); 行业内中性动量 −1.253%; **地域(32省市) −0.036%** 分年 sign-flip | **四级粒度穷举** + subagent 学术交叉验证(陈克 WmL 19.68%→−6.06%); 板块动量×12 数学干预复验=放大器非发生器 | 分组轮动纯 regime 顺风无结构截面α; 板块**维度**有意义但**选股α**无可部署增量 | [[finagent-sector-index-precious-metals]] · [[finagent-sector-regime-conditioning]] |
| A26 | **题材发动机 v1 概念平均收益弱** | N=5/h=5 IC 0.0159/ICIR 0.09/spread t=1.27 不显著; N=20/h=20 转负 −0.03; 且是静态成分快照**上界**(幸存者高估) | 用当日补完的概念成分(16862行)重测 | v1 真死(区别于 v2 连板=口径错误, 见 C5) | [[finagent-theme-engine-leader-dead]] |
| A27 | **可转债 T+0 涨停动量追涨证伪** | 毛 −0.527%/匹配超额 −0.638%/**双重差分 −0.536%(t=−3.66, bootstrap p=0.004, 置换 p=0.0000)**; 前后子区间全负; 涨停质量分层=干净反转梯度 | **幸存者偏差专门修**: 早先用集思录当前快照得「0只强赎退市」是错的; tushare cb_basic 全量(816已退市)修正后 **幸存者偏差=0**(用 cb_daily 回填 272 个 case 核对, 0 个真可交易) | 动量追涨死; **溢价率坍缩机制也证伪**(t=−0.97 不显著)=转债下跌只是跟随正股高开低走 | [[finagent-convertible-bond-assessment]] |
| A28 | **组合层混合被纯防御支配** | 30/50/20(analyst top20) Sharpe **0.55 < 纯防御 0.62**, 年化 7.88% < 9.40%; 把 32%波动/−54%回撤的资产塞进防御组合=价值毁灭 | 104 月实测 + 诚实标注(红利腿用 decile 代理=防御腿上界); **结论对 analyst 不利却仍成立=稳健** | 最优防御形态=红利低波+现金 **80/20**(Sharpe 0.65 > 0.62, 回撤 −15.4% < −19.3%) | [[finagent-portfolio-mix-sim]] |
| A29 | **「高稳」配置目标(年化8-10% + 回撤<15%)不存在** | 黄金去泡沫(15%→2%)后 **96 网格组合 0 个命中**; 等权 40/20/20/20 从 9.75%/13.64% 跌到 7.13%/15.34% | **压力测试**: 不动历史数据只动「黄金长期真实回报」这一个假设 → 复活 100% 靠黄金牛市 regime 顺风; 国债 50-80% → 收益锁 5-7% | 定位改为「增强型指数+打新彩票」, 前向 8-10%/15-25%; 精力转执行+成本 | [[finagent-regime-dependence-verdict]] · [[finagent-multiasset-riskparity]] |
| A30 | **择时防御三路全证伪** | ①MA200 择时(牛小盘/熊现金) CAGR **−0.6% Sharpe −0.04**(比 buyhold 更差) ②红利 MA200 清仓: 2020 闪崩防不住反更差(17.5%→20.6%, whipsaw)+收益崩(7.6%→1.7%) ③**估值择时**: 2018-2026 一次没触发(红利低波构造使其永远便宜) | 分面收益 smoking gun: **小盘「熊市」(300<MA200)年化 +9.9% > 牛市 +1.6%** —— MA200 是滞后指标, 跌破时段大量是崩盘后反弹; 估值择时死因更根本=外生宏观冲击非估值泡沫 | 「择时防不住外生宏观崩盘, 唯一真防御=资产本身(国债负相关)+现金」 | [[finagent-regime-beta-timing]] · [[finagent-allocation-engine-p2]] |
| A31 | **日频横截面「免费公开单因子」搜索空间闭环** | **0/11 存活**(MAX/IVOL/特质偏度/Amihud/涨跌量比/应计/资产增长/净资产增长/流动比率/速动比率/营业利润率); LLM 生成 6 候选 0 存活; 加历史 27 全死 | **三路独立研究收敛到同一批**教科书异象 + 同审判台; 边际信号最接近的 amihud 毛 t=+2.07 但净 −0.0024 转负 | 「别再跑同类创新批次」; 真 α 只在稀疏机构事件; 转组合/regime条件化/数据墙新维度 | [[finagent-research-fusion-backtest]] · [[finagent-factor-gen-first-run]] |
| A32 | **33 原子因子全库 OOS 无活口** | 99/99 条(33 因子×h5/10/20)**实测 verdict 全 FAIL**; 8 条方法变化翻转(NW t)全部集中在 h=20 | 全表口径签名唯一(cost 5 常量 + split=0.7 一致); **但 DSR n_trials 逐行漂移(98行98个T, 286→386)** → 见 C14 | 此前只是「基于旧口径推测」, 现为已测事实 | [[finagent-split-0.7-reverify]] |
| A33 | **机构共识池 = β 换壳** | 池内均值市值 **730亿 vs 池外 91亿(8×)**, 换手 0.0297 vs 0.0480(−40%); 前10 全 AI/芯片/医药龙头 | 定量坐实(非叙事): 机构共识池 ≈ 大盘+低换手(机构锁仓低波)+优质 | momentum×consensus 必须 neutralize sector,size 且**仍极可能剩防御β非α** | [[finagent-consensus-pool-pit]] |
| ~~A34~~ → **C18** | **持仓高度集中的基金数据无因子价值** | ⛔ **2026-10-16 订正**：原判「真死」，实为**侦察级(未回测)** ⇒ **移至 C 栏 C18**（判据：**未回测 ⇒ ⛔ 不得判死**） | **已移出本栏**（⛔ 不再计入 A 栏 40 条） | 见 **C18**（原文逐字见 §6 第 6 条） | [[finagent-blocktrade-domain-dead]] |
| A35 | **「净被成本吃光→死」批次已无残留(诊断层真死)** | 14 因子×3 h = **42 条全重跑全 FAIL**; ±50% 成本敏感性: **无一个**满足「半价成本下 net 从不显著翻显著正(t≥2)」的假阴性签名 | **解析式缩放**(净序列=毛−成本, 成本线性) 替代逐档重跑; **32 原子因子全枚举**: 只有 size+analyst_upside 死亡是成本驱动(beta_disguise)且已重跑 | 成本修正是真修复(确实 2× 高估)**但不改变任何因子的 OOS 判决** | [[finagent-cost-kill-rerun-complete]] · [[finagent-cost-sensitivity-sweep]] |
| A36 | **9 个「未开采数据域」全部穷尽, 无新 α** | 价量/估值/龙虎榜/增减持/资金流/基本面/分析师/大宗交易/基金持仓 —— **全死或 β**; 唯一近-α=dt_inst_net(且已 A4 判死) | 逐域普查(每域都做了数据本体体检 + 多配置回测)。⚠ **限定（2026-10-16 订正）**：⛔ **基金持仓域从未回测** —— 该域只做了储量侦察 + 定性类比（原 A34，现移 **C18**） | 「per-stock 数据域全部普查完毕」=换 alpha 类型路线闭合（⚠ **基金持仓域例外：仅侦察未回测**，见 C18） | [[finagent-blocktrade-domain-dead]] · [[finagent-reverify-all-factors]] |
| A37 | **分钟线深历史回补不可行** | tushare `stk_mins` 免费 **1次/小时**(非先前误记的1次/分钟, 错读60倍); 付费 2000元/年; baostock 5min 只回 ~半年; akshare/东财/新浪/腾讯全无深度 | **源空间穷举**(这正是 negative-claim-gate 要求); 用户决定不付费搁置 | 分钟模型早已下线, 无消费者; 脚本留档 dormant | [[finagent-minute-data-infeasible]] |
| A38 | **网格/情绪反侧的 ETF 日线深度墙** | ETF 日线**仅 8 个月**(2026-01-05起); 可转债双低/REITs/期权 = **schema 墙卡死**(数据不存在, 回补救不了) | 表结构 + 行数实测, 非凭记忆猜 | ①可转债双低②REITs③期权=schema墙 ④情绪⑤网格=depth墙(后经回补已解) | [[finagent-5-strategies-data-triage]] |
| A39 | **折价收敛(封闭式基金)载体已消亡** | 封闭式基金当前列表 89 只(濒死); `fund_etf_hist_em` 历史净值返回 **0 行**; **0/89 在 stock_daily 宇宙** | akshare + tushare 免费接口实测(每接口守护线程 join(25s) 防挂死) | 优先级反转: 「纪律/风控(仓位)」这种零新数据路径反而最畅通 | [[finagent-nonquant-research-20260903]] |
| A40 | **akquant 与 FinAgent 全冗余** | 模块解剖: 因子 DSL 全教科书算子 / ParquetDataCatalog **不是数据源** / futures+stock 目录空 / 唯一编译核在 .pyd | 实机 0.3.58 安装实测(非文档推断, GitHub 被墙走 pip) | 唯一边际价值=Alpha#101 表达式 DSL 作 factor_generation 参考; 现不采用 | [[finagent-akquant-assessment]] |
| A41 | **外部提案/工具链的批量证伪** | ①QLSTM/VQC 先验判死 ②CPD 急变探测器接线后**方向正确率≈掷硬币**(向上翻 5日52.3%/10日55.4%), 默认关闭 ③13 角色分工=多为现有确定性模块冗余 ④AlphaSchema 靶子=已判死的因子挖掘 ⑤「换 LightGBM」已试过且失败 | 逐项实机核查(非采信提案文档) | 「检测结构≠交易α」铁律第 N 次应验; 减少研究带宽浪费 | [[finagent-regime-override-no-signal]] · [[finagent-riskmanager-wiring]] · [[finagent-alphaschema-semantic-card]] |

---

## 2. B 栏 —— 有条件活 (27 条) ★ 本栏最容易被误归「死」

> 判据: **窄而真 / 特定 regime / 反向 / 回避 / 理解层 / β(非α但真)**。
> 这些条目在历史上一度或多次被写成「死」, 复审后**保留价值**。

| # | 结论 | 为什么不是死 | 活的方式(口径) | 出处 |
|---|---|---|---|---|
| **B1** ★ | **amihud_illiq h=60 净 PASS**(t=3.40, net+5.07%, DSR0.968) | 被判死是**主观**「容量墙」判断——而 gate11 的容量假设「¥50万仓位=该股日成交额5%」**把账户总资金 50 万错当单票金额**(实际分散几十只每只 2~5 万, 占 1000万成交额仅 **0.25%** 零滑点)。崩盘实测进一步削弱担忧: 多仓市值中位 **22亿非微盘**, 2024崩盘窗口只多亏 6.56pp(比小盘β少亏 4.11pp), **崩盘年 2024 全年仍 +10.73% 跑赢**, 分年 11 年 **9正2负** | **窄而真 + 有条件可交易**(h=60 长持有 + 接受最不流动尾 + 2026 −5.05% 近期衰减待观察) | [[finagent-amihud-turnover-retest]] · [[finagent-overfalsification-review]] · [[finagent-fm-regression-11factor]] |
| **B2** ★ | **连板高度在「T日打板」口径下是正向独立α** | 上一轮把结论简化成「连板越高越亏/亢奋反转」= **丢了「T+1开盘追入」这个前提**。两口径都对: 「次日追入」连板越高越亏; 「T日涨停买入」连板越高越强(1板+1.78%→6板+4.88%) | 控市值 Fama-MacBeth **b_board=+0.0066 t=+16.78**(n=1403日); 连板 vs log市值相关仅 −0.018 = **非 size 马甲**; 可买占比 70-76%(非一字板) | [[finagent-theme-engine-leader-dead]] · [[finagent-overfalsification-review]] |
| **B3** ★ | **封板时序(t=-15.93)三样价值** | 「正向选股不可行」被误扩成「整条线证伪」。真实=三样: ①**最强次日收益预测因子**(理解层) ②"信息在隔夜跳空定价"的**微观结构事实** ③**亢奋反转的反向回避信号**(题材龙头→跟风股 IC −0.021 ICIR −2.30 分年全负, 可执行) | 多因素边际 b_seal=−0.0172 **t=−15.93**(控市值+连板) = 信号真实独立非单变量误杀 | [[finagent-seal-time-backtest]] |
| **B4** ★ | **sector_rel_ret = 单边负向过滤器(真信号)** | 被「**对红利低波篮子 0/8 冗余**」降级成死 —— 但红利低波本就「零动量、天然在输者侧」, 过滤器对它冗余 = **「没有作用对象」非「信号无价值」** | 做多「板块内近期胜者」**全样本 −1.5%(net-of-cost), size 中性化完全不缩水**(−1.525%→−1.571%), 危机越深越强(ir −0.95); NWt −8.4; 越窄越强(sel=0.05 → −2.10% NWt −8.30) | [[finagent-sector-regime-conditioning]] · [[finagent-overfalsification-review]] |
| **B5** | **资金流追高 = 负向α的回避用法** | 负α「唯一用法=排除项」已由 [[finagent-chase-tail-filters]]/#30 落地计价; 且**控 5 日动量后的独立负α增量尚未测**(资金流 vs 动量 Spearman +0.59 有 **41% 秩不重叠**, 可能有独立维度回避增量) | 已落 #30 闸(主力净流入近5日均>+8%≈p95 → 否决), 与 #27(流出)是同一 main_net 两端 | [[finagent-moneyflow-factor-dead]] · [[finagent-chase-multidim]] |
| **B6** | **恐慌反弹成立(买恐慌 > 空亢奋)** | 「恐慌逆向」曾被和「亢奋顶证伪」**打包**埋掉。两者独立计价: 亢奋顶真死(A 栏口径), 恐慌买是**真正向信号** | 跌停 z>2 后 20日 **+1.33% = 4x 基线**(n=67, 反转命中率 60/57/58% vs 基线 53/54/52%); z>3.5 尾部中位转正 +0.94%; 退出 **fixed_20 完胜 trail_ma10**(累计 +10.45% vs −10.48%) | [[finagent-sentiment-extreme]] · [[finagent-overfalsification-review]] |
| **B7** | **2016-17 dt_inst_net 高 α = 真实 regime, 非数据伪影** | 四个伪影假设**全被数据推翻**: H1 覆盖塌缩(2016 覆盖 54.6% 全期最高)/H2 幸存者(退市占比 6.8% vs 6.8%)/H3 集中度(top5 仅 4.7%)/H4 beta 时代(熊市+牛市都高超额) | **关键反证**: 2016-17 机构整体净卖出 −1076 亿, 但做多「机构净买强度最高」少数股仍 +8-9% = 横截面选股特征 | [[finagent-early-data-authenticity]] |
| **B8** | **dt_inst_net 的窄而真/理解层价值** | 被杀的三刀都是「窄而真+条件化」特征非「无α」: ①覆盖 3.7% = 机构席位**事件本质稀疏**(每日仅 ~25 只 distinct, 结构性) 非数据缺失偏倚 ②DSR 低是 **alpha 衰减(fading 非 sign-flip)** 需条件化 ③最强描述性分面 = **低波动率 ir0.517 vs 高波 0.224** | 独立验证: **跑赢 HS300 +2.37% t2.98 / 中证1000 +2.56% t3.63 且非小盘β马甲**; 裸因子 PBO=0.133(OOS 正占比 87%)=非 data-snooping; 三口径会员效应(可见性 −1.19%/净买>0 h5 转正/净卖 −1.38%) | [[finagent-dtinstnet-overlay-reframe]] · [[finagent-factor-vs-index-benchmark]] · [[finagent-dtinstnet-regime-deepening]] |
| **B9** | **size = 真风险补偿 β(非可 ship α, 但不是零)** | 月频毛超额**全时段正**(2016-2021 年化+28% / 2022-23 +28% / 2024-26 +15%, 正胜率 58-71%) = **小盘溢价真实存在** | 定性=β(风险暴露)非α; 正确用法=β tilt / 风险预算输入, 不是选股信号 | [[finagent-size-survivorship-bias]] · [[finagent-pandaai-size-dominates]] |
| **B10** | **红利低波 = 真防御 β** | 超额尺(alpha)确实 t≈0, 但**「不输给市场」尺**成立: Sharpe **0.62 vs 等权市场 0.48**, 最大回撤 **−19.3% vs −29.5%**(砍 1/3) | 是「降波动载体」不是超额来源; 结构校验判 FAIL 是**未达标的告警**非「无价值」(近2年牛市回撤 15.96%≈沪深300 15.66% = 防御 β 退化, 需按相对回撤判) | [[finagent-dividend-lowvol-defensive]] · [[finagent-track-d-e-p1]] |
| **B11** | **国债 = 唯一真分散器(结构性)** | 与 A股日收益 **−0.23 负相关**; 2018 慢熊 **−1.33%** / 2020 闪崩 **−1.28%** 几乎不动 | 是**定义性/制度性**结构(不依赖某历史 regime); 但 20% 仓位上负相关分散被 80% 权益崩盘淹没 → 需 50-80% 才显现(收益随之锁定) | [[finagent-multiasset-riskparity]] · [[finagent-regime-dependence-verdict]] |
| **B12** | **打新 = 真实结构性红利** | 每万元市值期望收益: 沪(60/688) **12.0%/年**、深 6.2%/年(7年); 近三年 沪8.5%/深4.8%; 市值配售**零资金占用、零预测、零新数据**(tushare new_share 免费) | 部署为低成本 add-on(`ipo_reminder.py`); 但依赖政策(注册制收紧后 17%→5-8%)+门槛(科创50万/创业10万) | [[finagent-nonquant-research-20260903]] |
| **B13** | **可转债低价半 = 债底 carry(非α非现金的中间层)** | 价格 <110 桶: 前向20日 **+1.25%**(剔尾仍 +0.63%), 非重叠 t=+4.33; **债底封底真实**(回撤 −17.9% vs 高价 −39.4%); 凸性=真 carry 非彩票(高价中位 −1.35% 纯右尾) | 定位=**现金(逆回购1.8%)与股票之间的债性中间层**; regime 依赖(2024-25 相对高价转负); 启用需补退市债/流动性/历史溢价率 | [[finagent-cb-low-price-bond-floor]] |
| **B14** | **市场宽度是监控层一等公民(极端区有 edge)** | 极端区成立: 恐慌 up_ratio<0.15 → 反弹(已接 C2); 亢奋连板集群 → 反转。**只有「中间衰减」区无可交易信号** | 已落地 `market_breadth.py` + regime 加 `daily_breadth` 正交项(w=1.5): 09-09(64%个股跌) 旧版 WEAK_BULL(+1.40) → 新版 RANGING(+0.97) | [[finagent-index-vs-breadth-blindspot]] · [[finagent-four-charges-resolution]] |
| **B15** | **游资+北向拥挤 = 规避过滤器** | hot_north 负 **t=−5.49 显著**(作为正向因子已彻底证伪) → 可作**拥挤规避**: 做多时排除被游资+北向追高的股票 | 可对照做「inst_net 做多 + 排除 hot_north 拥挤」组合 | [[finagent-seat-structure-5d-alpha]] |
| **B16** | **低开 = 排除过滤器** | gap 双向都无α(A12), 但**「低开=排除」是唯一活口**(同 debt_to_asset 高杠杆当过滤器) | 过滤器用法(非 long α) | [[finagent-gap-factor-dead]] |
| **B17** | **高杠杆 = 排除过滤器** | debt_to_asset 做多低杠杆仅 +0.1% 无α, 但高杠杆**显著跑输**(h20 −0.82% t=−4.76) | 排除项用法 | [[finagent-fundamental-factor]] |
| **B18** | **资金流净流出 = 规避过滤器** | 广发 P0 方向翻转尝试失败, 但 **super_large 净流出 t=−3.15** 可做「规避重仓流出」 | 非 long α, 可折进风控闸门 | [[finagent-gf-p0p1-falsified]] |
| **B19** | **现金管理/逆回购 = 唯一真确定性** | 双账户闲置 ¥528,713 裸躺 → 逆回购 1.8%/年白丢 ¥9,517/年 | 纯确定性收敛、零预测 | [[finagent-nonquant-research-20260903]] |
| **B20** | **排雷护栏(红旗)= 潜伏件非信号** | 高债务率>70/利润深跌<−50/预增但现金流恶化/经营现金流负 → 防爆雷 | 定位=护栏非选股(非 alpha 是其设计而非缺陷) | [[finagent-nonquant-research-20260903]] |
| **B21** | **涨停/封板家族的反向规避信号** | 封板强度→次日高开别追(**可复用负信号**); 炸板+0.39% / 连板炸板+1.54%(断板反包=抄底, 非追涨) | 「避开」用法可执行; 「反手做多」不可 | [[finagent-limitup-no-chase]] · [[finagent-convertible-bond-assessment]] |
| **B22** | **打板收益区间 [+0.80%, +5.67%] 视排板能力** | 「龙头封死买不到」是**过度悲观**: 一字板仅 **7.3%**, 非一字板 92.7%; 修正=排板核心障碍是**封单厚度**非「是否炸板」(炸板差仅 0.16pp) | 厚封单 +4.11% 最难排 / 薄封单 +0.80% 易排; 秒板+厚封单 **+5.67%**; 封单厚度 t=**85.84**(最强第三因子) | [[finagent-seal-executability]] · [[finagent-daban-strategy]] |
| **B23** | **打板 3板+ 次日卖 = 7 年全正的净期望** | 3板+ 打板开盘卖净每年 >+3.6%(2020 +5.83% → 2026 +3.80%); 6板 80% 概率次日高开; 分年**非 regime 依赖** | 但三个 caveat 真实: 可成交率是上界 / 30%低开率+9%深跌 / 2026 衰减(越来越拥挤) | [[finagent-daban-strategy]] |
| **B24** | **封板质量/打板机会清单 = 理解层变现** | 「封板时间=次日溢价最强预测因子」在不能交易(排板卡死)前提下的**理解层变现**——不触发交易, 只给分析层客观语义 | 已落地 `seal_quality()` + `daban_opportunity()` record-only 观察层 | [[finagent-daban-strategy]] · [[finagent-daban-buy-end]] |
| **B25** | **LOF 折价收敛 = 留口待验(非死)** | 「折价收敛载体已消亡」**对封闭式基金对, 对 LOF 是错的**——LOF 是另一类仍活跃载体, akshare 有专属接口(`fund_lof_hist_em` 可算历史折溢价), 只是东财 em 当前限频(25s 超时) | 用户 09-03 指出「LOF 折价数据免费(集思录/东财)」是对的; 待限频缓解后重测 | [[finagent-nonquant-research-20260903]] |
| **B26** | **分钟线近端单日缺口可补** | 「深历史免费源不存在」只针对 **2016 起年际回补**; 近端 ~35 天缺口完全可补(Sina `getKLineData` scale=5 datalen=1023) | 表里 5.7M 行就是它 + live 混写; 09-07 早盘断流当天即用此法补齐 | [[finagent-minute-data-infeasible]] · [[negative-claim-gate]] |
| **B27** | **ETF/国债 sleeve 升级 = 小但真的免费午餐** | 20% 现金(2% flat) → 511010 国债ETF: 全收益口径白捡 **+0.62pp 年化**(S2 +7pp), 回撤 9.15→9.22 不降反微升 | 结论=确定性+0.6pp/年, 但**不解决崩盘回撤**(仍 ~9%, 真实崩盘 ~20-30%) | [[finagent-allocation-engine-p2]] |

---

## 3. C 栏 —— 证据不足 / 不该当结论用 (18 条)

> 判据: **单变量 · 样本塌缩 · 窗口自设 · 口径混用 · 未测/推测**。

| # | 自称的结论 | 为什么证据不足 | 正确状态 | 出处 |
|---|---|---|---|---|
| **C1** | 「题材/概念成分股与已全死的 L1/L2/行业内/地域轮动**同属**死亡模式」 | **这是推测不是实测**——原话「概念大概率与…同属『分组轮动纯 regime 顺风』死亡模式」; 且「投入产出比极低」所以从未真跑 | **未测**; 用户已定(09-10): 板块+概念两维度**保留**(不删不关闭, 不接生死簿), 待有源或反爬突破再重测 | [[finagent-sector-index-precious-metals]] |
| **C2** ★ | 「追涨闸 8 道 6 道 **0 触发** = 冗余/装饰」 | **零对象**: 08-26 下沉修复后鳄鱼只有 **300327×2 笔 BUY**, 全通过(正确)。0 触发不是阈值太极端也不是冗余, 是**没有样本可触发** | 「零触发」必须注明类型=**零对象**; 且「51/84」是当前数据近似(=错), as-of 复验才是 **58/84(69%)** | [[finagent-chase-filter-live-audit]] |
| **C3** | 「盘中真实打板被三堵墙证死」 | **执行墙偷换嫌疑**(六类②): 三堵墙 = 数据墙(Sina无封单金额) + 执行墙(分钟级滞后) + **成交假设墙**(paper broker 假设涨停价挂单=成交会严重高估) —— 前两堵是「当前实现」不是「信号无价值」 | 已按诚实出口落地为盘后 record-only 观察层; 但**不构成「打板信号死」的证据** | [[finagent-daban-buy-end]] |
| **C4** | 「8 条**翻转**」的读法 | **口径混用风险**: 这 8 条(naive t≥2 → NW t<2)**必须按「方法变化」读, 不是 A/B/C 口径翻转**(同口径同数据, 只是 naive t 换 NW t)。**禁止与成本/split 口径翻转混计** | 方法变化记录, 非口径翻转 | [[finagent-split-0.7-reverify]] · [[work-style-flip-same-caliber]] · [[work-style-flip-needs-verdict-impact]] |
| **C5** | 「连板高度反向/亢奋反转」原结论 | **口径错误**: 只测了「T+1开盘追入 h20」一个口径 → 误判「连板高度=应回避」。同上 B2 | **已废弃**(不是「信号死」); 但 `trading_daemon.py:1098` 涨停次日不追过滤器**是对的、不需撤销**(它禁的是「追高行为」) | [[finagent-theme-engine-leader-dead]] |
| **C6** | 「封板资金 seal_money t=85.84 ⇒ 打板第三因子」 | 控了市值+连板(非单变量)✓, 但 **「排板成交率」无法量化** = 执行墙; 且该结论建立在「收益区间视排板能力」的**上界假设**上 | 可作为理解层第三维; 不可当可交易因子 | [[finagent-seal-executability]] |
| **C7** | 炸板次数 break_count 的相关结论 | **样本墙**: 东财 `limitup_pool_daily` 只保留 ~1 月(实测 916 行/15 日), 不能回测 6 年 | 每日积累 1-2 月后才可统计验证 | [[finagent-seal-executability]] |
| **C8** | smart_analyst 因子 | **多输入因子支配测试**: 被 analyst_score 支配(dt_inst_net ~0.001 × (3−analyst_score) ~±2); 且覆盖 3.7%→**3.0% 被压窄** | 支配关系坐实; 非独立因子 | [[finagent-nw-t-regime-harness]] · [[finagent-gf-p0p1-falsified]] |
| **C9** | 行业景气度(碳酸锂价→锂电股)证伪 | **单变量 + 1年窗口 + 窗口自设**: 修正重叠窗口伪影后负 lead(−0.077~−0.191)。作者自陈「1年窗口=单个锂周期」; 但**负 lead 在短窗口反而更强=短窗口会虚增任何伪领先, 没虚增说明真没有**(弱反证) | 弱证伪; 结论「同期同涨同跌 + 无正向领先」可信, 「有反向预测力」不可信 | [[finagent-industry-prosperity-dead]] |
| **C10** | 「质量/成长 3月 +13% vs 5年 −11%」 | **窗口自设**: 两个窗口结论相反本身就是 regime 依赖的证据, 单取哪个都不成立 | 正确读法=**强 regime 依赖**; 比赛用 5年窗口是**外部规则**不是统计判据 | [[finagent-pandaai-5yr-value-only]] · [[finagent-whatdoc-review]] |
| **C11** | rating_upgrade(研报评级上调) | **稀疏 + 未预注册**: 覆盖仅 **0.42%**; 前视修正后会员溢价 +0.24%/t1.84 → +0.09%/**t0.71 不显著**; 「会员溢价前视虚增 62%」只在 IC 口径虚增 20% | 死结论不变, 但**「升级事件前向收益」的原效应量不可用**(被前视虚增过) | [[finagent-factor-library-oos-audit]] |
| **C12** ★ | 「覆盖闸门 20%/5% 一刀切」导致 dt_inst_net 判 FAIL | **口径混用**: 不区分「**数据缺失稀疏**(偏倚不可外推)」vs「**事件本质稀疏**(定义域内成立)」。dt_inst_net 每日机构席位 distinct 中位 **25 只**(p10=10/p90=41) = 结构性稀疏非数据缺口 | 过不了 20% 闸门=**对的非误杀**; 但「FAIL」≠「信号死」→ 正确出口是条件化观察信号 | [[finagent-overfalsification-review]] · [[finagent-single-factor-to-composite]] |
| **C13** ★ | 「容量闸门 CAPACITY_MIN_AMOUNT=1e7」 | **假设本身错**: 「¥50万仓位=该股日成交额5%」把**账户总资金**当**单票金额**(实际分散几十只每只2~5万, 占1000万成交额仅 0.25%) | 是 D1 缺陷, 直接导致 amihud 被误杀(B1); 该常量已需重估 | [[finagent-overfalsification-review]] |
| **C14** ★ | 「99 条 FAIL 的口径统一」 | **口径混用**: 成本/切分两轴确实唯一✓, 但 **DSR 闸门 `n_trials` 逐行漂移** —— 98 行有 98 个不同的 T(286→386), **每行在不同多重检验阈值下判**。实测量级: sr=0.55/n_eff=60 时 T=50 DSR=0.9516(PASS) vs T=386 DSR=0.8323(FAIL) → **判决可仅因评测顺序翻转** | 99 条 FAIL 在成本/切分轴统一, 但 **DSR 相关的跨期比较一律不可用**; 且**成本口径 B/C 仍未重跑(#362 未落地), 成本层当前不可用** | [[finagent-split-0.7-reverify]] · [[finagent-p08-dsr-drift-already-fixed]] |
| **C15** | 「微盘β / 2024-02 崩盘反噬」作为 amihud 死亡理由 | **未实测的猜测**: 复审用 close-to-close 直测 2024-02 崩盘窗口后, **该 caveat 被削弱**(只比市场多亏 6.56pp, 比小盘β少亏 4.11pp; 崩盘年仍 +10.73%) | 已修正为「尾部风险是月级冲击, 非微盘β级别崩盘」 | [[finagent-amihud-turnover-retest]] |
| **C16** | 「低波分面 ir 0.517」作为 dt_inst_net 有效证据 | **样本塌缩**: 该切片每日 **<15 只**, 作者自陈「探索性**不可称有效**」; 另「2016-17 早期峰值」做衰减分母的任何指标都**必须带早期数据质量 caveat** | 探索性; 不可作决策输入 | [[finagent-single-factor-to-composite]] · [[finagent-constraint-p6]] |
| **C17** | 「0/32 因子存活」作为「市场无 α」的证据 | **数学/框架产物, 非市场事实**: ①OOS 审计=33 因子全「形式切分·实质全样本」(0 强 OOS/0 弱 OOS) ②覆盖/容量闸门假设错(C12/C13) ③成本曾高估 2× ④「显著α」这个 bar 本身是「全能因子」幻想。作者自陈=**同一套过度证伪机器的产物** | **类型=零对象/测了没翻, 非「市场无 α」的测量结果**; 正确读法=「单因子单打全场的题面已闭合」 | [[work-style-no-overfalsification]] · [[finagent-overfalsification-review]] · [[finagent-single-factor-to-composite]] |
| **C18** ★ | 「持仓高度集中的基金数据无因子价值」(原 **A34**) | **未测/侦察级**：只做了**储量体检**（fund_holdings 1106只基金×4294股×42季，前5=中际旭创324/宁德260/新易盛232/药明145/寒武纪143家基金）+ **定性类比**（size/quality/动量 β 马甲 + 季频42截面慢 → 与已证伪 roe/roa 白马拥挤**同构**）。⛔ **从未回测**——共识池脚本 `scripts/spike_consensus_pool.py:4` 逐字自陈「**不做动量×共识的因子回测(等 fund_holdings 回补完)**」；`factor_registry` 无 fund_holdings 行 | **未测**；⛔ 不可当「真死」用（判据：未回测 ⇒ 不得判死）。仅可作**负预期价值的先验** | [[finagent-blocktrade-domain-dead]] |

---

## 4. 附录 —— 报「0」必注的四类(本项目的 0 值清单)

| 0 值声明 | 类型 | 说明 |
|---|---|---|
| 0/32 因子存活 | **零对象 + 测了没翻** | 见 C17: 33 因子全形式切分实质全样本; 闸门假设错; bar 本身错 |
| 0 买入(鳄鱼/猎豹) | **零触发** | 猎豹=`FAST_TRACK_READ_ONLY=True`(1923 BUY SKIPPED); 鳄鱼=分级/生死簿/追涨闸(0 BUY **到达 place_order**), READ_ONLY 从未拦过鳄鱼 BUY。**不是「无信号」的证据** — [[finagent-crocodile-zero-buy-rootcause]] |
| 追涨闸 6 道 **0 触发** | **零对象** | 样本塌到 2 笔(300327×2 全通过) — [[finagent-chase-filter-live-audit]] |
| 全市场涨停次日「可交易子集无一突破 0」 | **测了没翻** | 6 个切片穷举全 ≤0 — [[finagent-limitup-no-chase]] |
| 0/96 组合命中「MDD<15% 且年化≥8%」 | **数学不可能**(given 资产池) | 收益与稳定在纯 beta 互斥; 除非赌黄金/美股 regime — [[finagent-multiasset-riskparity]] |
| 0/11 研究因子存活 | **测了没翻** | 三路独立研究收敛同一批教科书异象 — [[finagent-research-fusion-backtest]] |
| 0 强 OOS / 0 弱 OOS(33因子) | **零对象** | 预注册 OOS 从未做过(唯一 #311 是第一个) — [[finagent-factor-library-oos-audit]] |
| 覆盖闸门 0 通过(dt_inst_net) | **零对象(事件本质稀疏)** | 每日机构席位 ~25 只 = 结构性, 非数据缺口 — C12 |
| 排板成交率 0 可量化 | **零对象(数据墙)** | 分钟级封单序列免费源不存在 — C6 |
| 概念成分股 0 通路 | **零对象(源穷举后)** | 东财封 IP + 同花顺无成分函数 + tushare 无权限; **但 ≠ 概念维度死** — C1 |

---

## 5. 最容易被误归「死」的前 5 条 ★

> 排序依据: ①历史上**已被误杀过**一次或多次 ②误杀理由属于六类过度证伪标准(单变量/执行墙偷换/反向被埋/成本高估/过度中性化/regime降级) ③捞回后**有独立验证**支撑 ④误杀代价高(错过真金白银)。

### ★1 `amihud_illiq` h=60 —— 被「容量墙」这个**错误假设**误杀 (B1)
- **误杀路径**: gate11 容量闸门把「¥50万仓位=该股日成交额 5%」的假设套上去 → 判定容量墙 → 归死。
- **错在哪**: 那个假设**把账户总资金 50 万当单票金额**; 实际 50 万分散买几十只, 每只 ¥2~5 万, 占 1000 万成交额仅 **0.25%**。且「剔尾 net 降」只证明盈利在「成交额 1000万~3735万」段 —— 这段对 50 万账户**完全可交易**。
- **捞回证据**: h=60 净 PASS(t=3.40/net+5.07%/DSR0.968, **已过 gate11**); 崩盘实测多仓市值中位 22 亿**非微盘**, 2024 崩盘只多亏 6.56pp(比小盘β**少亏** 4.11pp), **崩盘年全年 +10.73% 跑赢**, 分年 11 年 9正2负。
- **正确状态**: 窄而真 + 有条件可交易(h=60 长持有 + 接受最不流动尾)。残余真 caveat 三条(剔尾净降/h 敏感/DSR 贴阈值)仍成立。
- ⚠ **2026-10-31 记录层标注（用户逐字点名 ⑥·甲；⛔ 未写生产库、⛔ 未改本条任何数）**：本条的 h=60 PASS **从来没有进入 `factor_registry`** —— 实测该行 `state='untested'`、note 逐字「未测: 已入库但从未在当前口径下过闸(09-19 登记)」、`factor_interventions` 里 **0 行**。
  ⚠ **两者不必互相推翻**：它们可能量的是**不同口径 / 不同 horizon** 的两件事（本仓没有 horizon 字段，见 FN-10），我**没有**核过本条证据的日期与口径 ⇒ 这半边标 **未核**。
  ⇒ 本行只登记一个**事实**：「这条结论没有被写进登记簿」。⛔ 它不是「登记簿判错了」的判决。出处：`docs/audit-20261031/negverdict-fn-audit-20261031.md` §4 FN-3 · §13 FN-10。

### ★2 `sector_rel_ret` —— 被「**没有作用对象**」误判成「**没有价值**」 (B4)
- **误杀路径**: 评估为负向过滤器时发现「对红利低波篮子 **0/8 冗余**」→ 降级为死。
- **错在哪**: 红利低波篮子本就「零动量、天然在输者侧」(全市场分位 8%~43%), 过滤器对它冗余 = **缺进攻载体**的牺牲品, 不是信号无价值。这与「连板打板口径无策略」「amihud 无载体」「dt_inst_net 无载体」是**同一个真缺口**的两面。
- **捞回证据**: 做多「板块内近期胜者」全样本 **−1.5% net-of-cost**, **size 中性化完全不缩水**(−1.525%→−1.571%, 非 size β), 危机越深越强(ir −0.95); lookback×selection×权重三维穷尽后负向仍最稳(NWt −8.4; sel=0.05 → −2.10%/NWt −8.30)。
- **正确状态**: 负向过滤器真信号, 已落 #29 闸(未验证代理代表性, 可留不可宣称验证过)。

### ★3 连板高度 / 打板口径 —— 被**单一口径**扣上「亢奋反转」帽子 (B2)
- **误杀路径**: v2 只测「**T+1开盘入场 h20**」→ 连板越高越亏 → 简化成「连板高度=逆向/应回避」→ 回避闸 #284 建立在**错误前提**上。
- **错在哪**: 丢了「T+1 开盘追入」这个前提。两口径都真实且相反: 「次日追入」连板越高越亏(高开已 price in); 「T日涨停买入(打板)」连板越高越强(1板+1.78% → 6板+4.88%)。
- **捞回证据**: 控市值 Fama-MacBeth **b_board=+0.0066 t=+16.78**(n=1403日); 连板 vs log市值相关 **−0.018** = 独立 alpha 非 size 马甲; 分年 2020-2026 全正; 可买占比 70-76%(**推翻「高连板封死买不到」**)。
- **正确状态**: 正向独立 α(**打板口径**)。真缺口 = 缺「打板策略」这个变现载体。残余风险真实: 妖股断板尾部(≥3板 20日中位 −12.6%)+ 可成交性上界。

### ★4 封板时序 —— 「正向**不可交易**」被误扩成「整条线**证伪**」 (B3)
- **误杀路径**: 龙头封死买不到(执行墙) → 「正向不可交易」→ 写成「封板时序证伪」→ 连**理解层/反向层**一起埋。
- **错在哪**: 六类过度证伪的②(执行墙偷换)+③(反向/理解层被埋)。**枚举三路全堵 ≠ 信号无价值**。
- **捞回证据**: 多因素边际(控市值+连板+市值) **t=−15.93** = 信号**真实独立, 非单变量误杀**; 且有三样被错杀的价值: ①**最强次日收益预测因子**(0.41%~4.71% 严格单调, 市值中性化后 IC −0.094 几乎不衰减) ②「信息在隔夜跳空定价」的**微观结构事实** ③**亢奋反转反向回避信号**(题材龙头强度→跟风股 IC −0.021 / ICIR −2.30 / 分年全负 = 可执行)。
- **正确状态**: 正向不可交易 + **反向可执行** + **理解层最强**。

### ★5 `dt_inst_net` —— 「**fading** 被当 **死**」、「**事件本质稀疏** 被当 **数据缺失**」、「**真实 regime** 被当 **数据伪影**」三重误判 (B7/B8, 与 A4 并存)
- **误杀路径(三重)**:
  1. **DSR 低 → 判死**: 实际是 **alpha 衰减(fading 非 sign-flip)** —— 全 regime 桶都净正(熊市 ir0.227/危机桶 ir0.265), 需**条件化**不是判死。
  2. **覆盖 3.7% < 20% 闸门 → 判 FAIL**: 实际是**事件本质稀疏**(龙虎榜机构席位每天就是 ~25 只 = 3.8%), 是**定义域内成立**非数据缺失偏倚 → 过不了 20% 闸门=对的, 但 FAIL≠死。
  3. **2016-17 高 α → 疑数据伪影**: 四个伪影假设**全被数据推翻**(覆盖 54.6% 全期最高 / 退市占比一致 / top5 仅 4.7% / 熊牛都高超额) → 是**真实 re-pricing**。
- **捞回证据**: 跑赢 HS300 **+2.37% t2.98** + 中证1000 **+2.56% t3.63** 且**非小盘β马甲**(中性化后净超额仅缩水 24%, 毛 t 2.358→2.322 存活); 裸因子 **PBO=0.133**(OOS 正占比 87%)=非 data-snooping; 置换 p=0.0099; 最强描述性分面=低波动率 **ir 0.517 vs 高波 0.224**(2.3×)。
- **正确状态(口径分层, 别混)**:
  - **作为可交易信号 = 死**(A4: test 段 2021 起转负 t−6~−8; 净 NW t 1.74<2; #312 定案「只剩微观结构描述价值」)。
  - **作为窄而真/理解层/条件化观察 = 活**(B8)。
  - **作为 2016-17 的历史真实 regime = 真**(B7)。
- **额外行为洞察(理解层, 勿丢)**: 机构**买与卖是两种行为**而非同一信号两端(净卖 −1.384% NWt −5.62 是净买 −0.773% 的 **1.8 倍**/t 值 2.2 倍) → 未来挖机构资金因子应**买卖分开建代理**。

**次席(第6-8, 值得同样警惕)**: ⑥ **恐慌买**(B6, 曾被和「亢奋顶证伪」打包埋掉) ⑦ **红利低波/国债**(B10/B11, 「无 alpha」被当「无价值」, 实际是真防御/唯一真分散器) ⑧ **size 小盘 β**(B9, 从「FinAgent 最强因子 t=8.6」被三层剥到「不是可 ship α」, 但**月频毛超额全时段正 58-71% 胜率**=真风险补偿不是零)。

---

## 6. 元教训(写 本表 时提炼, 供下次判死前自查)

1. **一个信号只给一个判决 = 系统性错误源**。真实 α 是**口径依赖**的(追入口径死/打板口径活; 正向死/反向活)。判死前必须落 **「正向/反向/理解层」三分账 + 分口径**。
2. **代理 ≠ 维度**。「dt_inst_net 死了」≠「机构资金持续性死了」; `main_net_flow` 失败 ≠「资金流维度死」。每维度只造一个粗糙代理, 拿代理失败宣判维度死亡 = 范畴错误。
3. **「没有作用对象」不是「信号死」**。信号的价值要按「有载体时会怎样」计价, 不能因为当前缺载体就降级丢弃(amihud/sector_rel_ret/连板打板三例同型)。
4. **负面结论是最容易错的一类**(`negative-claim-gate`)。下「X 不可/不存在/已死」前必须: ①源空间穷举 ②时间采样正确(not-available-yet ≠ never) ③核对记忆 scope。**09-07 分钟线误判 = 只查 Baostock 漏 Sina**。
5. **「测得不对」≠「信号不对」**。⚠ **2026-10-02 逐条复核后订正**（原文逐字见本条第 ④ 段；⛔ 本条是**元教训**，订正**不动** A/B/C 任何一栏的判决文本）。
   ① ⭐ **判据（本条的核心，必须写清楚）**：**未重跑 ⇒ ⛔ 不得判死**；**已重跑仍死 ⇒ 维持原判**。
   ② ⚠ **本表 A 栏里【4】条**属 bug 修正：`revenue_growth` pub_date(**A2**) · `dt_inst_net` 分母 shift(**A4**) · `analyst_upside` 复权口径(**A6**) · `param_tuner` look-ahead(**A14**)。
   ⭐ **这 4 条【各自的格子里】都已经记下了「修复后重跑」，而重跑后【仍然是死的】**（A2 `h20 毛超额 t 4.7→0.11`；A4 `#312 分母修复后 t 1.74<2`；A14 `修 .shift(h) 后塌回基线`）⇒ ⛔ **它们不是「死得冤、可重开」的理由**。
   ③ ⛔ **原文列举的第 5 例「ST 闸门 is_st 全 0」【不是本表的条目】** —— 实测本表 A/B/C 栏均无此条（该串在本表**仅出现在本条自身**）⇒ 其真归属是**另一份仍开着的类级追踪条目**（账本 `#201`；其中单处那条 = `#200`，2026-09-28 以守卫收口）⇒ ⭐ **此处改列指针**，不再当作本表条目。
   ④ **版本记录 —— 原文逐字（2026-09-19 版）**：
   > 「**「测得不对」≠「信号不对」**。本表 A 栏里有一批条目其实是**bug 修正**(param_tuner look-ahead / analyst_upside 复权口径 / ST 闸门 is_st 全 0 / revenue_growth pub_date / dt_inst_net 分母 shift) —— 它们证明的是**旧结论不可靠**, 不是「信号必然不存在」; 修完必须重跑再判。」

6. **「侦察级」不是「真死」—— 未回测不得判死**（2026-10-16 用户裁；本表 **A34 → C18** 的订正）。
   ① ⭐ 判据同第 5 条：**未回测 ⇒ ⛔ 不得判死**；**已回测仍死 ⇒ 维持原判**。
   ② ⛔ **A34（基金持仓域）被误列 A 栏**：它的证据 = fund_holdings **储量体检** + 「与 roe/roa 白马拥挤**同构**」的**定性类比** ⇒ **从未回测**（共识池脚本 `scripts/spike_consensus_pool.py:4` 自陈推迟；`factor_registry` 无该行）⇒ ⭐ **移至 C18**；A 栏由 41 条订正为 **40 条**、C 栏由 17 条订正为 **18 条**。
   ③ **连带订正 A36** 的证伪方法：其自称「每域都做了数据本体体检 + **多配置回测**」**对基金持仓域不成立**（该域只做了储量侦察）。
   ④ **版本记录 —— 原文逐字（2026-09-19 版）**：
   > 「| A34 | **持仓高度集中的基金数据无因子价值** | fund_holdings: 1106只基金×4294股×42季, 但前5=中际旭创324/宁德260/新易盛232/药明145/寒武纪143家基金 | 定性=size/quality/动量 β 马甲 + 季频(42截面)慢 → 与已证伪的 roe/roa 白马拥挤**同构** | 不做成因子(负预期价值); 至此 per-stock 数据域全部普查完毕 | [[finagent-blocktrade-domain-dead]] |」

---

## 附: 本表覆盖的记忆文件清单(按栏)

**A 栏**: finagent-moneyflow-factor-dead · finagent-gf-p0p1-falsified · finagent-fundamental-factor · finagent-revenue-growth-regime-downgrade · finagent-10yr-backfill-reverify · finagent-pandaai-5yr-value-only · finagent-pandaai-size-dominates · finagent-dt-inst-net-factor · finagent-dtinstnet-overlay-reframe · finagent-split-0.7-reverify · finagent-insider-net-factor · finagent-analyst-upside-coverage · finagent-net-gate-significance-flaw · finagent-size-survivorship-bias · finagent-nw-t-regime-harness · finagent-cost-kill-rerun-complete · finagent-cost-sensitivity-sweep · finagent-size-value-validation · finagent-factor-family-synthesis-p0 · finagent-composite-no-increment-float32 · finagent-llm-researcher-phase1 · finagent-price-available-since-stale · finagent-lmw-candlestick-dead · finagent-gap-factor-dead · finagent-volume-ratio-independent · finagent-param-tuner-lookahead-bug · finagent-dead-factor-single-math · finagent-module-factor-grid · finagent-ml-no-alpha-conclusion-20260828 · finagent-valuation-ab-20260829 · finagent-ml-daily-decommission · finagent-ml-critique-verified-20260829 · finagent-event-driven-dead-20260829 · finagent-limitup-no-chase · finagent-seal-time-backtest · finagent-seat-structure-5d-alpha · finagent-llm-event-reader-dead · finagent-blocktrade-domain-dead · finagent-garch-stop-loss-dead · finagent-grid-backtester · finagent-grid-structural-rejection · finagent-nonquant-research-20260903 · finagent-sector-index-precious-metals · finagent-sector-regime-conditioning · finagent-theme-engine-leader-dead · finagent-convertible-bond-assessment · finagent-portfolio-mix-sim · finagent-regime-dependence-verdict · finagent-multiasset-riskparity · finagent-regime-beta-timing · finagent-allocation-engine-p2 · finagent-research-fusion-backtest · finagent-factor-gen-first-run · finagent-consensus-pool-pit · finagent-5-strategies-data-triage · finagent-minute-data-infeasible · finagent-akquant-assessment · finagent-regime-override-no-signal · finagent-riskmanager-wiring · finagent-alphaschema-semantic-card

**B 栏**: finagent-amihud-turnover-retest · finagent-overfalsification-review · finagent-fm-regression-11factor · finagent-theme-engine-leader-dead · finagent-seal-time-backtest · finagent-sector-regime-conditioning · finagent-moneyflow-factor-dead · finagent-chase-multidim · finagent-chase-tail-filters · finagent-sentiment-extreme · finagent-early-data-authenticity · finagent-dtinstnet-overlay-reframe · finagent-factor-vs-index-benchmark · finagent-dtinstnet-regime-deepening · finagent-size-survivorship-bias · finagent-dividend-lowvol-defensive · finagent-track-d-e-p1 · finagent-multiasset-riskparity · finagent-regime-dependence-verdict · finagent-ipo-allotment-scheduler · finagent-cb-low-price-bond-floor · finagent-index-vs-breadth-blindspot · finagent-four-charges-resolution · finagent-limitup-no-chase · finagent-seal-executability · finagent-daban-strategy · finagent-daban-buy-end · finagent-nonquant-research-20260903 · negative-claim-gate · finagent-minute-data-infeasible · finagent-allocation-engine-p2

**C 栏**: finagent-sector-index-precious-metals · finagent-chase-filter-live-audit · finagent-daban-buy-end · finagent-split-0.7-reverify · work-style-flip-same-caliber · work-style-flip-needs-verdict-impact · finagent-theme-engine-leader-dead · finagent-seal-executability · finagent-nw-t-regime-harness · finagent-gf-p0p1-falsified · finagent-industry-prosperity-dead · finagent-pandaai-5yr-value-only · finagent-whatdoc-review · finagent-factor-library-oos-audit · finagent-overfalsification-review · finagent-single-factor-to-composite · finagent-p08-dsr-drift-already-fixed · finagent-amihud-turnover-retest · finagent-constraint-p6 · work-style-no-overfalsification · finagent-crocodile-zero-buy-rootcause · finagent-blocktrade-domain-dead

**方法论底稿**: [[work-style-no-overfalsification]](永久生效) · [[finagent-overfalsification-review]] · [[finagent-single-factor-to-composite]] · [[negative-claim-gate]] · [[finagent-factor-library-oos-audit]] · [[work-style-zero-four-kinds]] · [[work-style-flip-same-caliber]] · [[work-style-flip-needs-verdict-impact]]
