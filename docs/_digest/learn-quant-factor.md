# 外部学习：PBO 翻号否决（#354）与因子挖掘第 0 层输入（#352）

- **产出日期**：2026-09-23
- **对应待办**：`docs/backlog-master-20260917.md` P0-5(#354) / P0-2(#352)
- **证据标注**：【实测】= 我亲自拉取并读到原文；【转述】= 只读到二手中介（别人对原文的总结）；【推断】= 我基于读到的材料做的推理，非任何来源原话
- **⚠ 本文所有「值得做/不该做」的结论都标了出处档位；凡无出处者一律标【推断】**

---

## 0. 相对本项目现状的定位（先说结论，避免重复劳动）

本项目已有的事实（【实测】，读自 `memory/finagent-pbo-cpcv-gate.md` + 本仓 backlog）：

- PBO/CPCV 闸已装，但**是软闸 observe-first**，`constraint_judge._gate4_pbo` 恒 pass；`reverify_split_0.7.py:57` 的 `PBO_VETO=0.8` 只是**展示标签**，不写登记簿、不改 verdict、从未触发。
- 本项目 09-07 已做过一次 PBO 分布校准：12 个真实因子 h=20，分布强双峰 min=0 / median=1 / max=1；**11/12 与净超额符号完全冗余**；唯一增量区 = 「净小幅为正但 net_t<2」的假阳区（唯一样本 analyst_upside）。

**⇒ 本文的增量不是「要不要装 PBO」（已装），而是：外部文献对「IS 显著 / OOS 翻号」这件事的判据是**什么量**、阈值取多少、以及各来源在哪里打架。**

---

## 1. #354 的答案：翻号该怎么处置？

### 1.1 一句话结论

**【推断】「翻号」本身不是一个可用的统计判据 —— 五个来源没有一个定义「翻号」这个量。** 文献里被明确定义、可计算、有阈值的是另外四个量：

| 量 | 定义 | 谁能算 |
|---|---|---|
| **PBO** | IS 最优配置落到 OOS 中位数**及以下**的比例（即 `P[λ ≤ 0]`，λ=ln(w/(1−w))） | Bailey et al.；`pypbo`；`quantskills/skill-backtest-overfit` |
| **Prob[OOS<0]** | OOS 绝对收益为负的比例（`pypbo` 里叫 `prob_oos_loss`，阈值参数=0） | `pypbo` |
| **DSR** | 扣掉「试了 N 次」的选择偏差后，真 SR>0 的概率 | Bailey & LdP；quantskills；本项目已有 DSR 闸 |
| **IC 周胜率 / sign hit rate** | 因子 IC 符号为正的周占比 | 中文卖方（方正金工本报告用 78%~85%） |

**⇒ 建议（【推断】）：把「翻号」这个触发词换成显式统计量。** 现在项目里 `PBO_VETO=0.8` 之所以「从未触发」，可能不是阈值太高，而是**触发条件本身没有被定义成一个可算的量**（对照本仓 `work-style-guard-shape-default-deny` §8：措辞无闸 = 零守卫）。

---

### 1.2 三个以上独立来源，含判据与阈值

#### 来源 A —— Bailey, Borwein, López de Prado & Zhu（2015）《The Probability of Backtest Overfitting》【实测】
- URL：`https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf`（已下载 1,145,522 B，`pdftotext -layout` 出 69,204 字符）
- **判据原文**（逐字）：
  > "In accordance with standard applications of the Neyman-Pearson framework, **a customary approach would be to reject models for which PBO is estimated to be greater than 0.05**."
- PBO 定义（逐字）：*"the rate at which optimal IS strategies underperform the median of the OOS trials"*；*"λ<0 … For PBO→0, a low proportion of the optimal IS strategy outperformed the median of trials in most of the testing sets indicating no significant overfitting. On the flip side, PBO→1 indicates high likelihood of overfitting."*
- 同文还有独立的 **`Prob[R̄n_c < 0]`**（OOS 为负的概率），作者明确说它与 λ 是**两件事**：*"even if λ≈0, Prob[R̄n_c<0] could be high, in which case the strategy's performance OOS is poor for reasons other than overfitting."* ← **这一句很关键：OOS 差 ≠ 过拟合。**
- 论文自己的实证例子：Figure 2 的策略 PBO=74%（坏）；Figure 3 的真实策略 PBO=0.04%、OOS 亏损概率约 3%（好）。
- ⚠ 我标注为【推断】的一点：0.05 在原文里是 `a customary approach`（惯例做法），**不是从 PBO 的分布推导出来的临界值**。PBO 是一个「比例/概率估计」，不是通常意义上分布已知的检验统计量，所以拿 0.05 当 p 值用是一种类比。

#### 来源 B —— 开源实现 `quantskills/skill-backtest-overfit`（GPL-3.0，36 ★，2026-09-20 更新）【实测】
- URL：`https://raw.githubusercontent.com/quantskills/skill-backtest-overfit/HEAD/references/methodology.md`（另读了 `references/anti-patterns.md`、`SKILL.md`、`scripts/pbo_cscv.py`）
- **判据原文**（`methodology.md` §3）：
  > "PBO ≈ 0.5 means the IS winner is a coin flip OOS (pure overfit). PBO near 0 means the winner generalises. **Flag at PBO > 0.5.**"
- §2：`SR0 = sqrt(V) * [ (1-γ)*Z⁻¹(1-1/N) + γ*Z⁻¹(1-1/(N*e)) ]`，`DSR = PSR(SR0)`，**"Pass at DSR ≥ 0.95."**
- 同文 §5 给了 Harvey-Liu 的三种多重检验 haircut：Bonferroni / Holm / BHY；§6 给 MinTRL。
- §2 有一条**实现层的警告**值得本项目注意：「必须喂进真实的 per-trial Sharpe 数组让 V 被实测，否则代码退化成单估计方差，**低估 V ⇒ DSR 过于宽松**」——【推断】这和我们 P0-8「`n_trials` 逐行漂移」是同一类病（分母/参数不冻结 → 判决可因评测顺序翻转）。
- **⚠ 分歧 1（本节最重要）：** 同一篇 Bailey 原文说 PBO>0.05 拒绝，这个实现说 PBO>0.5 才标记。**差 10 倍。** 两者哲学不同：0.05 = 把 PBO 当 p 值（除非明确非过拟合，否则拒绝）；0.5 = 只在「与抛硬币不可区分」时才标记（宽得多）。【推断】对**已有的、要淘汰的**因子，0.5 是「不冤杀」档；对**新入库**的因子，0.05 是「假设检验」档。项目若只在「入库」这一个环节上闸，两档的差别就是「通过率」的差别。

#### 来源 C —— Harvey, Liu & Zhu（2016）《…and the Cross-Section of Expected Returns》（RFS）【实测】
- URL：`https://people.duke.edu/~charvey/Research/Published_Papers/P118_and_the_cross.pdf`（已下载 969,629 B，出 247,940 字符）
- **判据原文**（摘要逐字）：
  > "A new factor needs to clear a much higher hurdle, with **a t-statistic greater than 3.0**. We argue that **most claimed research findings in financial economics are likely false**."
- 扫描 313 篇论文；给出 1967 至今的推荐阈值，并**外推到 2032 年**（假设因子产出速率不变）。
- **⚠ 分歧 2（反否决的一条，很重要）：** 原文自己写了 caveat（逐字）：
  > "our tests focus on **unconditional tests**. While the unconditional test might consider the factor marginal, it is **possible that this factor is very important in certain economic environments and not important in other environments**."
- 【推断】这条直接支持本项目现有的 `regime_warning` 定位：**「全样本不显著 / 全样本翻号」不等于「该因子该死」**，它可能只是一个条件因子。把「翻号」直接接到「否决」会误杀这一类。

#### 来源 D —— 方正证券金工（曹春晓，S1220522030005）《股票舆情热度的反转效应与"热点反应"因子构建——多因子选股系列研究之二十二》【实测】
- URL：`http://finance.sina.com.cn/roll/2025-03-13/doc-inepnyni3523740.shtml`（新浪财经全文转载方正 2024-03-13 报告，12,492 字符）
- **这是中文卖方对「IS 显著→OOS 失效」的处置范本**（逐字）：
  > "'凸显效应'因子在发布后表现符合预期，但在 2024 年 9 月市场反弹以来，该因子的 IC 呈现横盘态势，表明其在该阶段内**阶段性失效**。我们认为，失效的原因主要源于**市场微观交易结构的变化**。"
- **处置方式 = 不否决，而是**：① 归因（空头组合超额收缩 + 市场偏好高热度股）② 在同族里**造新因子**（热点漂移 → 热点反转 → 热点反应）③ 用 **IC 周胜率** 作为稳健性口径：
  - 热点漂移：周 IC 3.7%，年化 ICIR 5.53，**IC 周胜率 78%**，多空年化 27.3%
  - 热点反转：周 IC 4.54%，年化 ICIR 6.14，**IC 周胜率 80.99%**，多空年化 19.1%
  - 热点反应（等权合成）：周 IC 5.08%，年化 ICIR 7.34，**IC 周胜率 85.21%**，多空年化 20.05%，IR 2.9
- 风险提示（逐字）：*"历史规律未来可能存在失效的风险…**各驱动因子受环境影响可能存在阶段性失效的风险**。"*
- 【推断】卖方的口径是**「因子族 + 阶段性」**，不是「单因子 + 生死」。他们**保留了失效因子**，只是把它降格为「需要条件化」的输入。这和本项目 `negative-claim-gate` / `dead-regime-symmetry` 的「别过度证伪」是同一条直觉。

#### 来源 E（跨域，非金融）—— CSDN 文库问答：U 型回归一次项**符号反转**且拐点落在样本外【实测】
- URL：`https://wenku.csdn.net/answer/9xzgv9jtnjnz`
- ⚠ **这不是金融来源，是计量经济学/回归设定的问答**，我把它列为独立来源只因为它对「符号反转」这件事给出了一套**可操作处置流程**，且与金融文献独立：
  - 诊断：样本分布偏斜（数据集中在 U 型单侧）、X 与 X² 共线（常 r>0.8）、遗漏变量、测量误差
  - 处置：**中心化 X** 后再生成 X²；改样条回归 / GAM / 阈值模型；**报告 X 在观测区间两端的边际效应（∂Y/∂X = β₁+2β₂X），而不是报告拐点**
  - 判据：拐点 = −β₁/(2β₂) **超出数据范围 ⇒ 统计推断无效**，需声明外推局限
- 【推断】可迁移的一句话：**翻转 + 拐点在样本外，标准处置是「换设定 + 报区间边界上的效应」，不是「判决模型死」。**

---

### 1.3 各来源分歧一览（这是本题的核心产出）

| 分歧点 | 来源 A（Bailey 原文） | 来源 B（开源实现） | 来源 C（Harvey-Liu-Zhu） | 来源 D（方正金工） |
|---|---|---|---|---|
| **阈值量级** | PBO > **0.05** 拒绝 | PBO > **0.5** 标记 | t > **3.0** | IC 周胜率 **78%~85%** 为达标 |
| **翻号/OOS 差的归因** | 可能是过拟合，**也可能是**「OOS 差而非过拟合」(λ≈0 时 Prob[R̄n<0] 仍可高) | 一律归入 overfit 信号 | **可能是条件因子**（只在某些经济环境有效） | **市场微观结构变化**导致的阶段性失效 |
| **处置动作** | 拒绝模型 | 标记，交人判 | 提高门槛，但承认无条件检验会漏掉条件因子 | **不否决**，归因 + 造同族新因子 |
| **哲学** | 假设检验（除非证明清白，否则拒绝） | 不冤杀（与抛硬币不可区分才标记） | 多重检验折价（但承认条件性） | 组合管理（因子是输入不是判决） |

**【推断】对 #354 的可用结论（三档，不是单一阈值）：**
1. **不设「翻号」触发器** —— 没有来源定义它。改成算 **PBO** 与 **Prob[OOS<0]** 两个显式量。
2. **硬否决只留给最窄的角落**：`净超额 ≤ 0 且 PBO 高`（本项目 09-07 校准早就指出，此时 PBO 与净符号**完全冗余**，硬闸不带来任何增量信息）。这恰好等于本项目记忆里已经写下的「未来若要升硬唯一合理窄口径 = `net>0 且 net_t<2 且 PBO>0.5` → 假阳拦截」—— **外部文献与项目自校准在这里是一致的**，唯一增量区就是那个假阳区。
3. **「全样本翻号」不能直接否决**，因为来源 C 明写无条件检验会漏掉条件因子、来源 D 明写失效常是结构性的。翻号该走的是**条件化**（本项目已有的 regime 路径），不是删除。

---

## 2. #352 的答案：别人从哪些第 0 层原始输入造因子

共 **29 条**（远超要求的 8 条），按要求**具体到数据字段**，逐条附来源。

### 2.1 中文卖方金工（方正金工同一份报告 + 同系列）【实测】
| # | 原始输入（字段级） | 来源 |
|---|---|---|
| 1 | **同花顺个股舆情热度（15 分钟频）** —— 明确说「借助**同花顺**的高频股票热度数据…直接获得结构化数据，且该数据能够足够高频」 | 方正金工 多因子选股系列之二十二 |
| 2 | **新闻文本逐条 LLM 打分**（新闻数量 + 传播热度），原文：*"利用大模型对每天数以万计的新闻文本进行逐条打分"* | 同上 |
| 3 | **热度变化 × 同期涨跌幅的交叉项**（把 15 分钟热度变化超 ±5 倍均值标准差定义为「剧烈变化时段」，再取该时段个股平均涨跌幅）—— 这是把「事件窗口」当字段 | 同上 |
| 4 | **分析师预期调整明细**（同系列之十二：「剥离分析师预期调整中的动量效应与真知灼见因子」） | 方正金工 系列报告目录 |
| 5 | **大单成交后的跟随效应**（之十一「待著而救」因子） | 同上 |
| 6 | **个股成交额的市场跟随性**（之九「水中行舟」） | 同上 |
| 7 | **个股股价跳跃**（之六，用于改进振幅因子） | 同上 |
| 8 | **成交量的潮汐变化**（之二「潮汐」因子） | 同上 |
| 9 | **个股波动率的波动率**（之五，投资者模糊性厌恶） | 同上 |

### 2.2 实践者社区 —— 蒙玺投资（真实私募）《如何用另类数据，挖掘量化投资中的超额收益》【实测】
URL：`https://caifuhao.eastmoney.com/news/20230821160149145012010`（东方财富财富号，2023-08-21）

原文把另类数据来源分三类，我逐类落到字段：

| # | 原始输入（字段级） | 原文依据 |
|---|---|---|
| 10 | **社交媒体帖子文本**（NLP 处理） | 「个人生成数据，比如社交媒体帖子」 |
| 11 | **产品评论文本** | 「产品评论」 |
| 12 | **互联网搜索趋势（热词）** | 「互联网搜索趋势（热词）。大多是非结构化的文本数据」 |
| 13 | **公司用电量 / 用水量** | 「业务流程生成数据，比如公司用电/水量」 |
| 14 | **商业交易流水** | 「商业交易」 |
| 15 | **超市订单数据** | 「超市订单数据等」 |
| 16 | **卫星图像**（数停车场车辆数、油罐阴影） | 「传感器产生数据，比如卫星图像…计算图片中汽车、船的数量」 |
| 17 | **人流量传感器计数** | 「人流量（可以在需要监测的地方放个传感器，踩一脚计数一次）」 |
| 18 | **船舶位置** | 「船舶位置等」 |
| 19 | **电商平台 SKU 价格与销量**（淘宝/天猫/京东/唯品会） | 案例：「监控淘宝、天猫、京东、唯品会等电商平台上**每一个商品的价格与销售数量**」 |
| 20 | **手机信号密度**（Thasos 案例：监控 Tesla 工厂内员工手机信号量 → 推产量） | 案例原文 |
| 21 | **天气数据**（农产品产地气候 → 产量 → 期货价格） | 案例原文 |

### 2.3 开源项目 —— `hugo2046/QuantsPlaybook`（6,230 ★，「量化研究-券商金工研报复现」）【实测】
URL：`https://api.github.com/repos/hugo2046/QuantsPlaybook/git/trees/master?recursive=1`（2,742 个节点；顶层有 A-量化基本面 / B-因子构建类(25) / C-择时类(29) / D-组合优化 / hugos_toolkit）

这个目录本身就是一份**「券商金工用了哪些第 0 层输入」的清单**，每条 = 一份券商报告：

| # | 原始输入（字段级） | 对应目录（即来源报告） |
|---|---|---|
| 22 | **逐笔买卖压力（量价关系度量）** | `B/基于量价关系度量股票的买卖压力` |
| 23 | **高频价量相关性** | `B/高频价量相关性，意想不到的选股因子` |
| 24 | **隔夜收益 vs 日间收益分解** | `B/基于隔夜与日间的网络关系因子` |
| 25 | **上下影线结构** | `B/上下影线因子` |
| 26 | **筹码分布（持仓成本分布）** | `B/筹码因子` |
| 27 | **股票关联网络中心度** | `B/股票网络与网络中心度因子研究` |
| 28 | **公募基金重仓超配明细** | `B/基金重仓超配因子及其对指数增强组合的影响` |
| 29 | **北向资金流** | `C/北向资金交易能力一定强吗` |
| 30 | **期权隐含波动率（C-VIX 编制）** | `C/C-VIX中国版VIX编制手册` |
| 31 | **指数高阶矩** | `C/指数高阶矩择时` |
| 32 | **投资者情绪指数** | `C/投资者情绪指数择时模型` |
| 33 | **羊群效应（CCK 模型）** | `C/基于CCK模型的股票市场羊群效应研究` |
| 34 | **企业生命周期阶段** | `B/企业生命周期` |
| 35 | **处置效应** | `B/处置效应因子` |
| 36 | **凸显理论 STR** | `B/凸显理论STR因子` |

（编号 30~36 属 #352 的答案范围；B 类 25 项、C 类 29 项我没有逐条读完源码，只读了**目录名**——目录名即报告标题，标【实测：目录名】，未标【实测：内容】。）

### 2.4 开源项目 —— Microsoft Qlib 的 `Alpha158DL` / `Alpha360DL`（字段级定义）【实测】
URL：`https://api.github.com/repos/microsoft/qlib/contents/qlib/contrib/data/loader.py`（16,080 B，已读全文）

| # | 原始输入 | 定义处 |
|---|---|---|
| 37 | **日频 OHLC + VWAP + volume**（原始字段，`$open/$high/$low/$close/$vwap/$volume`） | `Alpha360DL`：`Ref($close,i)/$close`、`Ref($vwap,i)/$close`、`Ref($volume,i)/($volume+1e-12)` |
| 38 | **K 线形态族**：`KMID`=(C−O)/O、`KLEN`=(H−L)/O、`KMID2`=(C−O)/(H−L)、`KUP`、`KLOW`、`KSFT`=(2C−H−L)/O 等 9 项 | `Alpha158DL.get_feature_config` 的 `kbar` 段 |
| 39 | **滚动算子族**：ROC / MA / STD / **BETA(Slope)** / **RSQR** / **RESI** / MAX / MIN / **QTLU(0.8分位)** / **QTLD(0.2分位)** / RANK / **RSV** / **IMAX/IMIN/IMXD(Aroon)** / **CORR(价-量对数相关)** / **CORD(价变率-量变率相关)** / **CNTP/CNTN/CNTD(涨跌天数占比)** | 同上 `rolling` 段，窗口 `[5,10,20,30,60]` |

### 2.5 学术 —— Kakushadze《101 Formulaic Alphas》(arXiv:1601.00991)【实测】
URL：`https://arxiv.org/pdf/1601.00991`（已下载 244,416 B，出全文）
- 原文（逐字）：*"These alphas are mostly **'price-volume' (daily close-to-close returns, open, close, high, low, volume and vwap)** based, albeit **'fundamental' input** is used in some of the alphas, including **one alpha utilizing market cap**, and a number of alphas employing some kind of a **binary industry classification such as GICS, BICS, NAICS, SIC**, which are used to industry-neutralize various quantities."*
- **⇒ 字段：`close-to-close returns` / `open` / `close` / `high` / `low` / `volume` / `vwap` / `market cap` / `行业分类`** —— 即 **#40 价量七件套 + #41 市值 + #42 行业分类**。
- 【推断】这条对 #352 的意义是**反向**的：Alpha101（业界最常被抄的那份）**几乎没有第 0 层新输入**，它全部的信息量来自「同一组价量字段的不同算式」。**如果本项目的缺口是「第 0 层输入不够」，那抄 Alpha101 补不了这个缺口。**

---

## 3. ⚠ 反例：有没有人论证过「因子挖掘这条路本身不划算」？

**有，而且不止一个。** 以下 6 个来源都指向「这条路比看起来难得多/成本高于收益」，我同时给出**反向证据**（有人不同意）——分歧本身是信息。

### 反对派

| 来源 | 主张（关键数字） | 档位 |
|---|---|---|
| **Bailey / Borwein / López de Prado / Zhu《Pseudo-Mathematics and Financial Charlatanism》**（Notices of the AMS, 2014）`davidhbailey.com/dhbpapers/backtest-pseudo.pdf` | **MinBTL**。命题 2.1：`E[max_N] ≈ (1−γ)Z⁻¹(1−1/N) + γZ⁻¹(1−1/(N·e))`，上界 `sqrt(2 ln N)`。**逐字**：*"if the researcher tries only **N = 10** alternative configurations…, he or she is expected to find a strategy with a Sharpe ratio IS of **1.57**, despite the fact that all strategies are expected to deliver a Sharpe ratio of **zero OOS**"*。第 7 节标题就是 *"how backtest overfitting can be used to commit fraud"* | 【实测】 |
| **Bailey et al.《The Probability of Backtest Overfitting》** | 同上 PDF；例句 *"The implication is that investors can be easily misled into allocating capital to strategies that appear to be mathematically sound"*；回归斜率在多数实务情形为负（过拟合越重、未来越差） | 【实测】 |
| **Harvey, Liu & Zhu (2016)** `people.duke.edu/…/P118_and_the_cross.pdf` | **t > 3.0**；*"most claimed research findings in financial economics are likely false"*；扫 313 篇，阈值外推至 2032 | 【实测】 |
| **蒙玺投资**（东方财富财富号，2023-08-21） | 另类数据**四大瓶颈**（逐字）：①「系统搭建成本高…数据投入成本过大，一定程度抵消了绝对收益」②「高价值数据获取难」③「**易获取数据质量低**…从数据供应商处购买…真实性存疑；权威公开数据…市场时效性和策略同质化方面表现弱，实际使用价值一般」④「从业人员综合能力要求高」。另：*"即使使用简单的模型，也会导致过拟合或不一致的结果"* | 【实测】 |
| **量化投资与机器学习（公众号）/ 腾讯云转载**《量化论文不可复现是人品问题，赚不赚钱不是评价它的标准！》`cloud.tencent.com/developer/article/2024525` | 转述 Harvey：*"金融领域大约一半的实证研究结论可能是错误的"*；*"**400 多种因子**被发表在顶级期刊上，其中大约一半是在过去 10 年中发现的"*（来源标注 *A Census of the Factor Zoo*）；*"给定 20 个随机选择的策略，其中一个可能由于偶然因素而超过 2Sigma 阈值"*；举了一个荒谬例子：按股票代码首字母做多 A / 做空 B 的策略「效果却出奇的好」 | 【实测】+ 内嵌【转述】（该文本身是二手） |
| **`quantskills/skill-backtest-overfit` 的 `references/anti-patterns.md`** | 10 条陷阱清单，含「只报最好的一张图」「同一数据反复迭代 = 隐式多重检验」。自查口诀：*"报告里的 Sharpe，是'试了一次就这么好'，还是'试了两百次里最好的一个'？"* | 【实测】 |

### 反-反对派（**这条必须一起给，否则就是单边证据**）

| 来源 | 主张 | 档位 |
|---|---|---|
| **Jacobs & Müller (2020, JFE 135(1):213-230)《Anomalies across the globe: Once public, no longer existent?》** —— 我通过 BigQuant 的转述读到 | 241 个异象 × (美国 + 38 个国际市场)：**① 美国是唯一一个「发布后收益大幅下降」在统计上显著的市场**；② 控制相似因子与风险调整后美/国际差异仍部分存在（结构性跨境壁垒）；③ **异象收益主要归因于错误定价，而不是数据挖掘** | 【转述】⚠ 原文我**没拿到**（JFE 付费墙 + SSRN 本机不可达） |
| **McLean & Pontiff (2016)**（同 BigQuant 文转述） | 美国 97 个收益预测指标，因子多空收益在论文发布后大幅缩水 | 【转述】 |

**【推断】对 #352 的净含义**：反例不是「别挖因子」，而是「**别用价量算式加法的路子挖**」。Alpha101 那条路（同一组 OHLCV 换算式）恰好命中 Harvey-Liu-Zhu 的「400 个已发表因子」分母；而 Jacobs-Müller 说「异象收益主要来自错误定价而非数据挖掘」→ 支持**去找尚未被定价的第 0 层输入**（即 #352 本身的方向），同时说明**成本/质量瓶颈**（蒙玺）是真实约束。

---

## 4. 诚实边界

### 4.1 没拿到的源（逐条说明原因）

| 想拿的源 | 状态 | 原因 |
|---|---|---|
| **SSRN**（SSRN 是 PBO/DSR 原文的首发地，如 `ssrn.com/abstract=2460551`） | ✗ **不可达** | 【实测】连通性探测 `https://papers.ssrn.com` 返回 `000`，12s 超时。**替代路径已找到**：`davidhbailey.com` 有全部 Bailey 系论文的公开 PDF（已下载 4 篇） |
| **Hou, Xue & Zhang《Replicating Anomalies》** | ✗ **拿到文件但读不了** | 【实测】文件从 `theinvestmentcapm.com` 下载成功（769,795 B→933,635 B 两次），但 `pdftotext` 报 `Couldn't read xref table / PDF file is damaged`；该文件可能是扫描版或传输截断。**⇒ 我没有读过它，故本文正文未引用其任何数字。** |
| **华安证券金融工程「学海拾珠」系列之二百五十《如何压缩因子动物园》** | ✗ **只拿到标题** | 【实测】Baidu 搜索命中标题；`doc88.com` 镜像页返回 404。**⇒ 只有标题，没有内容，未引用。** |
| **雪球（xueqiu.com）** | ✗ **被反爬拦截** | 【实测】`msedge --headless=new --dump-dom https://xueqiu.com/k?q=多因子` 返回「请求异常已被安全策略拦截」。首页 `curl` 返回 200 但搜索结果页为空壳（48 字符） |
| **知乎（zhihu.com）** | ✗ **403 / 空壳** | 【实测】`zhihu.com/search` → HTTP 403；`zhuanlan.zhihu.com/p/72957469` 与具体回答页经 `curl` 均只回 650 B 空壳。**多条好线索（如「大家都是从哪些地方挖掘量化因子的?」）因此只拿到标题。** |
| **聚宽（joinquant.com）** | ✗ **页面不存在/需登录** | 【实测】`/search?q=` → 「页面错误 页面不存在」；搜到的社区帖 `/view/community/detail/37fda...` 只回 3,359 B / 14 字符 |
| **`eslazarev/purged-cross-validation`、`mnemox-ai/deflated-sharpe`** | △ **只有元数据** | 【实测】经 GitHub API 拿到 description/stars，**未读源码** |
| **`esvhd/pypbo` 的 `perf/metrics.py`（21,671 B）** | △ **只读了 `pbo.py`** | 【实测】读了 `pbo.py`（含 `prob_oos_loss` 实现），未读 metrics 模块 |
| **arXiv API 全文检索** | △ **时好时坏** | 【实测】同一 URL `search_query=all:%22backtest%20overfitting%22&max_results=5` 两次成功（各回 5 篇），但换词（`replicating anomalies` / `replication crisis`）连续多次返回 **0 entries**。**⇒ 我无法断言「arXiv 上没有某主题」，只能说我没检索到。** |

### 4.2 工具层实测（供后续复用）

| 通道 | 实测结果 |
|---|---|
| `C:/Users/<USER>\fetch_page.py`（强制 IPv4 + certifi） | ✅ **可用**。arXiv abs 页 200 / 5,056 字符；百度搜索页 200 / 86k~137k 字符 |
| `msedge --headless=new --dump-dom` | ✅ 对 `so.eastmoney.com` 可用（渲染出搜索结果）；❌ 对 `xueqiu.com` 被拦 |
| **wigolo MCP `search`** | ⚠ **退化**（与记忆 `env-wigolo-fetch-broken-workaround` 一致）：`engine_pool.healthy=1/5`，`degraded:true`，`pool_collapsed`；唯一可用引擎 bing 对技术查询返回**词典页等无关结果**（例：查 "probability of backtest overfitting" 返回 Cambridge 词典的 probability 词条）。**本文未采用任何 wigolo 搜索结果。** |
| **wigolo MCP `cache`** | 空（本会话开始时 `results: []`） |
| **Bing（`bing.com/search?ensearch=1`）** | ❌ **不可用**：中英查询均返回无关商业结果（查中文因子问题返回 `icgoodfind.com` 电子元件分销商；查 PBO 返回印度 NSE IPO） |
| **DuckDuckGo（`html.duckduckgo.com` / `lite.`）** | ❌ 连接超时（WinError 10060） |
| **Brave Search / Mojeek** | ❌ Brave 超时；Mojeek HTTP 403 |
| **百度（`baidu.com/s`）** | ✅ **可用且是本文中文来源的主通道**。注意：需带 UA、有频率限制（连续请求会退化到 `chat.baidu.com` 跳转） |
| **GitHub API + raw.githubusercontent.com** | ✅ **最稳**。注意：`/git/trees/main` 对默认分支为 `master` 的仓库返回 404，须先查 default_branch |
| **eastmoney `reportapi.eastmoney.com/report/list`** | ⚠ **只能枚举，不能检索**：`searchText` / `keyword` / `title` / `search` **四个参数名全部被静默忽略**（四种写法的 `hits` 完全相同，均为 50348）。`beginTime` / `endTime` 生效。**⇒ 与记忆 `finagent-apocdata-source` 的「传错参数静默忽略」是同一类坑，本次是第二次撞到。** |
| **`so.eastmoney.com/yanbao/s`** | ⚠ 只覆盖**个股研报**（搜「金工」出来的全是「硬质合金工具」）。**⇒ 东方财富研报通道拿不到金工研报。** |
| **慧博 hibor.com.cn** | △ 首页 200（GBK 编码，114,283 B），有「金融工程」频道；但 `/report/` 403、`/yanbao/` 404、`/search?q=` 500。**分类页 URL 是 `/microns_XX.html` 形式，本次未逐一打开 ⇒ 未从中取到任何一篇报告。** |
| **`pdftotext`（`/mingw64/bin/pdftotext`）** | ✅ 可用（`pymupdf`/`pypdf`/`pdfminer` 均**未安装**，Python 侧无 PDF 能力） |

### 4.3 我标为「推断」而非「实测」的关键结论（防误引用）

1. 「0.05 是惯例做法而非推导出来的临界值」—— 这是我的解读，原文只说 `a customary approach`。
2. 「0.05 与 0.5 的差别 = 入库档 vs 淘汰档」—— 我的分层建议，无来源这么说。
3. 「Alpha101 补不了第 0 层缺口」—— 我的推断，基于原文对输入字段的自述。
4. 全文第 1.2 节末尾、1.3 节的三档建议 —— **全部是【推断】**，不是任何来源的原话。
5. 来源 E（CSDN 计量问答）是**跨域迁移**，不是金融证据。

---

## 5. 源清单：五类各用了哪些站点、各拿到什么

| 类 | 站点 | 是否达成 | 拿到什么 |
|---|---|---|---|
| **① 中文卖方金工研报** | 新浪财经（转载方正证券金工全文） | ✅ **达成** | 方正金工《多因子选股系列研究之二十二》**全文**：舆情热度因子族构建全过程、IC/ICIR/胜率全套数字、对「因子阶段性失效」的完整处置逻辑、第 0 层输入清单 |
| | 东方财富（`reportapi` + `so.eastmoney`） | ⚠ 部分 | **只有枚举能力，无检索能力**（4 个检索参数名全被静默忽略）；且 `so.eastmoney` 研报搜索只覆盖个股研报，**拿不到金工研报** |
| | 慧博 hibor.com.cn | ✗ 未达成 | 首页可达（GBK），金融工程频道存在，但报告列表页与搜索接口均不可用；未取到任何一篇 |
| | 华安证券（经 doc88 镜像） | ✗ 未达成 | 只有标题，镜像 404 |
| **② 实践者社区** | 东方财富财富号（蒙玺投资） | ✅ **达成** | 私募视角的另类数据全景：三类来源、三种结合深度、四大瓶颈、具体案例（Thasos/天气/电商） |
| | 腾讯云开发者社区 | ✅ **达成** | 2 篇：AI 量化实战指南（含 akshare/TA-Lib 因子代码与未来函数陷阱）；量化论文不可复现（Harvey 二手转述 + P-hacking + 因子动物园） |
| | BigQuant 量化平台 | ✅ **达成** | 《全球因子异象检验：真的一旦发表就失效?》—— 给出 McLean-Pontiff 与 Jacobs-Müller 的反例 |
| | 雪球 | ✗ 未达成 | 被安全策略拦截（headless 与 curl 均失败） |
| | 知乎 / 聚宽 | ✗ 未达成 | 403 / 页面不存在；多条好线索只有标题 |
| | CSDN 文库（跨域计量问答） | △ 旁证 | 拿到「符号反转 + 拐点样本外」的处置流程，但**非金融域** |
| **③ 开源项目** | GitHub（`hugo2046/QuantsPlaybook`，6,230★） | ✅ **达成** | 2,742 节点、A/B/C/D 四类共约 60 个目录 = **一份券商金工研报的输入清单** |
| | GitHub（`quantskills/skill-backtest-overfit`，36★） | ✅ **达成** | `methodology.md`（PSR/DSR/PBO/CSCV/PurgedKFold/haircut/MinTRL 全套公式 + 阈值）、`anti-patterns.md`（10 条陷阱）、`SKILL.md`、`scripts/pbo_cscv.py` |
| | GitHub（`microsoft/qlib`） | ✅ **达成** | `loader.py` 的 `Alpha158DL` / `Alpha360DL` **字段级定义**（kbar 9 项 + rolling 算子族 + 原始 OHLCV/VWAP） |
| | GitHub（`esvhd/pypbo`，140★） | △ 部分 | `pbo.py` 全文（含 `prob_oos_loss` 实现）；未读 `perf/metrics.py` |
| | GitHub（`eslazarev/purged-cross-validation`、`mnemox-ai/deflated-sharpe`） | △ 元数据 | 只有 description/star/更新日期 |
| | gitee / pypi 源码 | ✗ 未展开 | ①②③ 在 GitHub 侧已达成，按约束未展开（次要通道） |
| **④ 学术** | `davidhbailey.com/dhbpapers/` | ✅ **达成（替代了不可达的 SSRN）** | 3 篇原文 PDF 全读：PBO 论文、DSR 论文、Pseudo-Mathematics 论文 |
| | Duke（`people.duke.edu/~charvey`） | ✅ **达成** | Harvey-Liu-Zhu《…and the Cross-Section of Expected Returns》全文 |
| | arXiv（`arxiv.org/pdf/1601.00991`） | ✅ **达成** | 《101 Formulaic Alphas》全文 + 输入字段自述 |
| | arXiv API | △ 不稳定 | 短语查询时好时坏（成功 2 次 / 失败多次），**不能用于否定性结论** |
| | SSRN | ✗ **不可达** | 探测返回 000 / 12s 超时（与任务书预警一致） |
| | JFE / RFS 付费墙（Jacobs-Müller、Hou-Xue-Zhang） | ✗ 未达成 | Replicating Anomalies 文件下载成功但 PDF 损坏无法解析；Jacobs-Müller 只有二手转述 |
| **⑤ 反爬工程** | —— | ⏸ **未展开（按约束：①②③④ 均已拿到材料）** | 但过程中**顺带实测**记录见 §4.2（百度限频、雪球/知乎拦截、eastmoney 静默忽略参数、wigolo 池崩塌）—— **这几条建议回写记忆** |

---

## 6. 每个 URL 拉过吗（逐条 ✔/✗）

### ✔ 拉到了且**读到了内容**（本文引用所依据）
1. ✔ `https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf`（1,145,522 B）
2. ✔ `https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf`（1,048,118 B）
3. ✔ `https://www.davidhbailey.com/dhbpapers/backtest-pseudo.pdf`（5,119,935 B）
4. ✔ `https://www.davidhbailey.com/dhbpapers/overfitting.pdf`（624,778 B）〔实际是《Statistical Overfitting and Backtest Performance》，非 PBO 原文〕
5. ✔ `https://people.duke.edu/~charvey/Research/Published_Papers/P118_and_the_cross.pdf`（969,629 B）
6. ✔ `https://arxiv.org/pdf/1601.00991`（244,416 B）
7. ✔ `http://finance.sina.com.cn/roll/2025-03-13/doc-inepnyni3523740.shtml`
8. ✔ `https://caifuhao.eastmoney.com/news/20230821160149145012010`
9. ✔ `https://cloud.tencent.com/developer/article/2718392`
10. ✔ `https://cloud.tencent.com/developer/article/2024525`
11. ✔ `https://bigquant.com/wiki/doc/5ywo55cd5zug5a2q5byc6lgh5qoa6aqm77ya55yf55qe5lia5pem5yr6kgo5bcx5asx5pwipw-zMpfeshD2Q`
12. ✔ `https://wenku.csdn.net/answer/9xzgv9jtnjnz`
13. ✔ `https://raw.githubusercontent.com/quantskills/skill-backtest-overfit/HEAD/references/methodology.md`
14. ✔ `https://raw.githubusercontent.com/quantskills/skill-backtest-overfit/HEAD/references/anti-patterns.md`
15. ✔ `https://api.github.com/repos/quantskills/skill-backtest-overfit/contents/SKILL.md`
16. ✔ `https://raw.githubusercontent.com/quantskills/skill-backtest-overfit/HEAD/scripts/pbo_cscv.py`
17. ✔ `https://raw.githubusercontent.com/esvhd/pypbo/HEAD/pypbo/pbo.py`
18. ✔ `https://api.github.com/repos/microsoft/qlib/contents/qlib/contrib/data/loader.py`
19. ✔ `https://api.github.com/repos/quantskills/skill-backtest-overfit/git/trees/HEAD?recursive=1`
20. ✔ `https://api.github.com/repos/hugo2046/QuantsPlaybook/git/trees/master?recursive=1`
21. ✔ `https://api.github.com/repos/{esvhd/pypbo, quantskills/skill-backtest-overfit, eslazarev/purged-cross-validation, mnemox-ai/deflated-sharpe}`（元数据）
22. ✔ `https://html.duckduckgo.com/...`→✗（连接超时，仅记录）
23. ✔ `https://www.hibor.com.cn/`（GBK 首页）
24. ✔ `https://so.eastmoney.com/yanbao/s?keyword=…`（3 个关键词，经 msedge 渲染）
25. ✔ `https://reportapi.eastmoney.com/report/list?...`（含 4 种检索参数写法对照）
26. ✔ `https://www.baidu.com/s?wd=…`（6 组关键词）
27. ✔ `https://www.bing.com/search?...&ensearch=1`（2 组，结果无关）
28. ✔ `https://www.sogou.com/web?query=…`（1 组，可用但未采用）
29. ✔ `https://api.semanticscholar.org/graph/v1/paper/search`（HTTP 429 限流，仅记录）

### ✗ 试图拉取但**失败 / 无有效内容**（故本文未引用其内容）
| URL | 结果 | 原因 |
|---|---|---|
| `https://papers.ssrn.com` | ✗ | HTTP 000 / 12.0s 超时 |
| `https://theinvestmentcapm.com/uploads/1/2/2/6/122679606/zhang2020ore.pdf` | ✗ | 下载成功但 PDF 损坏，`pdftotext` 无法解析（两次尝试均失败：769,795 B 与 933,635 B） |
| `https://doc88.com/p-90870102955624.html`（华安「压缩因子动物园」镜像） | ✗ | HTTP 404 |
| `https://www.hibor.com.cn/report/` | ✗ | HTTP 403 |
| `https://www.hibor.com.cn/yanbao/` | ✗ | HTTP 404 |
| `https://www.hibor.com.cn/search?q=因子` | ✗ | HTTP 500 |
| `https://www.joinquant.com/search?q=多因子` | ✗ | 「页面错误 页面不存在」 |
| `https://www.joinquant.com/view/community/detail/37fda2cdda4ddccb8f70af2c66125fa4` | ✗ | 仅 3,359 B / 14 字符（空壳） |
| `https://xueqiu.com/k?q=多因子` | ✗ | 被安全策略拦截（curl 空壳 48 字符；headless 返回拦截页） |
| `https://www.zhihu.com/search?q=多因子` | ✗ | HTTP 403 |
| `https://zhuanlan.zhihu.com/p/72957469` | ✗ | 空壳 650 B |
| `https://zhuanlan.zhihu.com/p/2045819013050152785` | ✗ | 空壳 650 B |
| `https://www.zhihu.com/question/1932017396304016893/answer/1984297708337533695` | ✗ | 空壳 650 B |
| `https://lite.duckduckgo.com/lite/?q=…` | ✗ | 连接超时 |
| `https://www.mojeek.com/search?q=…` | ✗ | HTTP 403 |
| `https://search.brave.com/search?q=…` | ✗ | 连接超时 |
| `https://search.marcia.com` | ✗ | 域名停放页（我误输入的无效域名） |

### △ 拉到了但**只用了有限部分**
- `https://api.github.com/repos/microsoft/qlib/contents/qlib/contrib/data/handler.py` —— 5,092 B 读到，但**不含字段定义**（定义在 `loader.py`，已补拉）
- `https://raw.githubusercontent.com/microsoft/qlib/main/qlib/contrib/data/handler.py` —— 返回 0 B（raw 路径未命中），改用 contents API 成功
- `https://www2.zhihu.com/question/32247137` / `zhidao.baidu.com` / `wenku.baidu.com` 等 —— 只在 Baidu 结果里出现，**未逐个打开**

---

## 7. 给项目的三条可操作建议（全部标【推断】）

1. **#354 落地**：不要引入「翻号」这个新触发词（无来源定义它，会变成第二条恒不触发的守卫）。改成在现有软闸里**额外输出两个已定义的量**：`PBO`（已有）与 `Prob[OOS<0]`（可照 `pypbo.prob_oos_loss` 实现，阈值=0）。硬否决只保留本项目自校准已经划出的窄口径（`net>0 且 net_t<2 且 PBO>0.5`），并**明确写进登记簿**而不是留在 `reverify_split_0.7.py` 的展示标签里。
2. **#352 落地**：抄 Alpha101 补不了第 0 层（它自述输入只有 OHLCV+VWAP+市值+行业）。可行的增量在 §2.2/§2.3 那批**非价量**字段。但先读 `hugo2046/QuantsPlaybook` 的 B/C 类目录——那是 25+29 份券商报告的现成选题清单，**比从零想输入便宜**。
3. **回写记忆**（本次新撞到的坑）：`eastmoney reportapi` 的 `searchText/keyword/title/search` **四个参数名全被静默忽略**——这是记忆 `finagent-apocdata-source`「传错参数静默忽略」的**第二次实例**，建议合并进同一条记忆。
