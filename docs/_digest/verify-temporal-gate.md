# 时间门禁 · 来源核验 + 检验力审计

**核验人**：证据核验/检验力审计队员 · **时刻**：2026-09-23 22:0x–22:3x
**对象**：用户 v4 的「时间门禁 = 唯一生产准入」四规则 —— 不足 12 个月拒绝 · 方向不一致拒绝 · 前向 IC 不显著拒绝 · 负贡献拒绝
**方法**：全部现拉现核。每条标 **`实测` / `转述` / `拉不到`**。

---

## 0. 判决表（先说结论）

| # | 问 | 判决 | 关键证据 |
|---|---|---|---|
| ① | 两个新来源真实吗 | **两条都真实**，但**都不到位**（详见 §1） | arXiv API + OpenAlex 逐字命中 |
| ② | 「不足 12 个月」有独立依据吗 | **没有。** 溯源到 Alpha-R1 的**单篇用法**，且**文献一致指向相反方向** | §2 · MinTRL 文献 + 2604.17327 |
| ③ | 「前向 IC 不显著拒绝」的假阴性率 | ⭐ **算得出。12 个月窗口下 FNR = 83–95%** | §3 · 公式 + 已复算；**该项目自己的脚本早就这么判** |
| ④ | 中金 FSA 两个数字 | **在可及转述里不存在**；原件拉不到 | §4 · 仓库零命中 + 内证 |

**一句话**：③ 是最要命的一条，而它**不需要外部文献就能判死** —— **本项目自己的预注册脚本里已经写着正确做法（`只记录不判定`）**，v4 把它反过来了。

---

## 1. 两个新来源 —— `实测`

### 1.1 *Temporal Leakage in LLM Backtesting*

| 项 | 值（OpenAlex/arXiv 逐字） |
|---|---|
| **全名** | **Temporal Leakage in LLM Backtesting: Measurement, Validation, and Adjusted Scores** |
| arXiv | **`2608.02985`** v1 · `2026-08-04` · `cs.LG` / `cs.CL` / `stat.ML` |
| 作者 | **Zeyu Zhang**（一作，Northwestern Univ. 统计与数据科学系）· **Bradly C. Stadie**（末作） |
| **venue** | **arXiv (Cornell University) 预印本** —— ⚠ 走 **OpenAlex**：`primary_location.source = arXiv`、`type=preprint`、`is_published=False`、`is_accepted=False`。**没有任何期刊/会议**。 |
| DOI | 无（OpenAlex `doi: null`） |
| 页数 | 正文 12 页 / 全文 45 页（arXiv comment） |
| 代码 | `github.com/ZeyuZhang1901/Temporal-Leakage-Backtesting`（正文明示） |

⚠ **这是用户 v4 里唯一一条「venue 核过了」的来源，而它的 venue 就是「预印本」**——按本项目 08-30 之后的口径（`type=repository` 不算已发表），它属**未过审**档。

### 1.2 *Forward-Registered, Auditable LLM-Assisted Research*

| 项 | 值 |
|---|---|
| **全名** | **Forward-Registered, Auditable LLM-Assisted Research: A Reliability Methodology, with a Capital-Markets Testbed**（⚠ 用户引的短名**截断了副标题**，副标题才是"资本市场测试台"） |
| **venue** | **SSRN Electronic Journal**（`issn_l 1556-5068`，publisher RELX Group） |
| DOI | `10.2139/ssrn.7017500`（`实测`：`doi.org` 解析 **302 → `ssrn.com/abstract=7017500`**，DOI 有效） |
| 作者 | **Yixing Zheng**（单作者，New York University） |
| 年份 | OpenAlex：`publication_year 2026`、`publication_date 2026-01-01`（⚠ 1 月 1 日是 SSRN 的**占位日期**，非真实投稿日） |
| 状态 | ⚠ OpenAlex：`type=preprint`、`is_published=False`、`version=acceptedVersion`、**`cited_by_count=0`** |
| **全文** | ❌ **拉不到**。`papers.ssrn.com` 直连 **超时（curl exit 28，size=0）** —— 与 `verify-llm-factor.md` 记录的同一故障（`WinError 10060`）**复现**。OpenAlex **无摘要**（`abstract_inverted_index = null`）。⇒ **机制/数字一个字未核**。 |

### 1.3 ⚠⚠ 最要紧的一条：**用户引的 ① 本身就否定了「不显著⇒拒绝」**

`实测`（我下载了 `2608.02985v1` 全文 PDF 并抽取，第 6.2 节 / 第 9 节）：

> **"A null bounds; it does not certify. Every null in Section 7 comes with a power floor: the smallest effect the design would have detected."**
> *"A null therefore excludes code-domain-sized leakage (about 0.09) for the best-powered cells and **says nothing about smaller leakage. No cleanliness certificate is issued below the power floor.**"*
> **"a null matrix cell bounds the effect but certifies nothing."**

⚠ **这是「不显著 ≠ 拒绝、必须报 power floor」的正式文献表述，出自用户自己拿来支撑时间门禁的那篇论文。**
⇒ 若 v4 用 ① 做依据，就必须同时接受 ① 的结论：**低于 power floor 的窗口，不得签发任何「通过/拒绝」证书**。
（论文自己给的做法：每个 null 附 **80% power 的 minimum detectable effect**，逐格报 `0.054 / 0.077 / 0.097 / 0.108`，并明说哪个 null「对更小的泄漏什么都没说」。）

---

## 2. 「不足 12 个月拒绝」这个阈值从哪来？ —— `实测`

### 2.1 结论：**没有独立依据**

| 检 | 结果 |
|---|---|
| 12 个月在文献里的唯一出处 | **Alpha-R1**（`arXiv:2512.23515`）的 OOS 测试窗。`实测`（arXiv API 摘要逐字）：*"Under a **12-month out-of-sample** evaluation, Alpha-R1 achieves annualized returns of 47.87% on S&P 500…"* |
| 有没有文献论证过「时间门禁需要多长窗口」 | **有，而且结论与 12 个月相反**（见 §2.3） |
| 有没有「12 个月」的规范依据 | ❌ **未找到**。12 是 Alpha-R1 的一次**用例时长**，不是被推导出来的界。 |

team-lead 的怀疑 **成立**：这个阈值是**抄时长**，不是**抄判据**。

### 2.2 对照实验（`实测`，arXiv API 摘要逐字）

`arXiv:2604.17327`（*Signal or Noise in Multi-Agent LLM-based Stock Recommendations?*，Fatouros & Metaxas，`q-fin.PM`/`cs.AI`/`q-fin.ST`，2026-04-19）：

> *"On the S&P 500 cohort (**19 months**) … ranks at the 99.7th percentile of 10,000 Monte Carlo portfolios (**p=0.003**). The S&P 100 cohort (**35 months**) delivers a +30.5% compound excess over EQWL with consistent direction but **formal significance not reached**, limited by the small average selection of ~10 stocks per month."*

⭐⭐ **⚠ 但仓库现有文档对这条的读法是错的，必须纠正**（准则 16：别拿代理量当锚点）

`docs/_digest/stress-5layer.md:251` 与 `docs/design-llm-factor-5layer-20260923.md:107` 都写成：

> ~~「同系统，**样本从 19 个月拉到 35 个月就失去形式显著性**」~~

**这是跨宇宙的比较，不是同一样本延长**：19 个月 = **S&P 500** 队列；35 个月 = **S&P 100** 队列。宇宙不同、窗口不同、选股宽度不同（论文自己说「limited by the small average selection of ~10 stocks per month」）。**不能读成"窗口变长 → 显著性消失"** —— 那会推出「窗口越长越不显著」的荒谬结论（真实机制是效应量本身在长样本里缩小了）。

⇒ **对本决策的影响**：这一条**不能**用来支持「12 个月太短」；它只能说明**该系统的效应量不稳定**。把它当门禁论据是**误用**。**建议改注**。

### 2.3 文献怎么说「窗口要多长」—— `实测` 公式 + `实测` 原文

**有正式提法，而且它就是为这个问题造的**：**Minimum Track Record Length (MinTRL)** / **Minimum Backtest Length (MinBTL)**。

| 来源 | 核验 |
|---|---|
| Bailey & López de Prado, **"The Sharpe Ratio Efficient Frontier"**, *Journal of Risk* 15(2), 2012 | `实测`：从 `davidhbailey.com/dhbpapers/sharpe-frontier.pdf` 下载并抽取（HTTP 200, 2.21 MB） |
| Bailey, Borwein, López de Prado, Zhu, *Notices of the AMS* 61(5):458–471, 2014 | `实测`（OpenAlex 元数据 + 文内引用行）；⚠ AMS 官网 PDF 直连 **403**，未取到原件 |
| Bailey & López de Prado, **"The Deflated Sharpe Ratio"**, *JPM* 40(5):94–107, 2014 | `实测`：下载自 `davidhbailey.com/dhbpapers/deflated-sharpe.pdf`；关键词行逐字含 **"Minimum Track Record Length, Minimum Backtest Length"** |

**逐字原文**（`sharpe-frontier.pdf`，`实测`）：

> *"We formally define the concept of **Minimum Track Record Length (MinTRL)** needed for rejecting the null hypothesis of 'skill beyond a given threshold' with a given degree of confidence. **The question of how long should a track record be in order to evidence skill** is particularly relevant…"*
> §4：**"if a track record is shorter than MinTRL, we do not have enough confidence that the observed SR is above the designated threshold."**
> ⚠ *"It is important to note that MinTRL is expressed in terms of **number of observations**, not annual or calendar terms."*

⭐ **这里有两条可直接搬的**：
1. **「短于 MinTRL ⇒ 不是拒绝，是"信心不够"」** —— 文献里就是**「未定」语义**，不是二值拒绝。
2. **窗口长度的单位是「观测数」不是「月」** —— 「12 个月」这种日历阈值，**频率一变就没意义**（日频 12 个月的观测数是月频的 ~21 倍）。**v4 用日历月写门禁，从量纲上就是错的。**

**MinTRL 公式**（`实测`，我按论文自己的数值例**反推验证**）：
`MinTRL = 1 + [1 − γ₃·SR + ((γ₄−1)/4)·SR²] · (Z_α/(SR − SR*))²`
**验证**：论文原文给例「an annualized Sharpe of **2** to be considered greater than **1** at a 95% confidence level」需 **2.73 years**。我代入日频 IID 正态（γ₃=0, γ₄=3）：`1 + [1+0.5·(2/√252)²]·(1.645/(1/√252))² = 687.9 obs ÷ 252 = **2.73 years**` —— **逐位吻合** ⇒ 公式与我的读法一致。

**MinBTL**（Bailey et al. 2014，`实测` 值但公式**部分转述**）：`MinBTL ≲ 2·ln(N) / (E[max_N SR])²`（年）。⚠ 我**没能取到 AMS 原件**（403），此式标 **`转述`（来源二手）**，**未复算**。

---

## 3. ⭐ 「前向 IC 不显著拒绝」的假阴性率 —— **算得出**

### 3.1 公式（自推 · `实测`复算）

对 T 个**独立** IC 观测，检验 H₀: IC=0：

```
t = ICIR·√T          (ICIR = mean(IC)/sd(IC)，与观测同频)
FNR = 1 − Φ( t_true − z_crit )
```

这是一阶统计事实，不需要引文献。**关键点：t 只随 √T 增长，而 FNR 随 t_true 掉得非常慢。**

### 3.2 结果（月频 IC · α=0.05 双侧 · z_crit=1.96）

| 窗口 Y | T | ICIR_ann=0.3 | 0.5 | 0.8 | 1.0 | 2.0 |
|---|---|---|---|---|---|---|
| **1 年** | 12 | **95%** | **93%** | **88%** | **83%** | 48% |
| 1.9 年 | 23 | 94% | 90% | 80% | 72% | 21% |
| 2 年 | 24 | 94% | 89% | 80% | 71% | 19% |
| 3 年 | 36 | 93% | 86% | 72% | 59% | 7% |
| 5 年 | 60 | 90% | 80% | 57% | 39% | 1% |
| 10 年 | 120 | 84% | 65% | 28% | 11% | 0% |

**读法**：一个**年化 ICIR = 1.0 的强因子**（已强于多数发表因子），在 **12 个月**窗口下**有 83% 概率被判"不显著" ⇒ 被 v4 拒绝**。ICIR=0.5（一个体面的因子）⇒ **93%**。

### 3.3 要多少窗口才够 80% power（月频）

| 真实 ann ICIR | 需要窗口 |
|---|---|
| 0.3 | **87 年** |
| 0.5 | **31 年** |
| 0.8 | **12 年** |
| 1.0 | **7.8 年** |
| 1.5 | 3.5 年 |

⚠ 注意方向：**这是 80% power 的下界**，而 v4 的规则给的是 **12 个月**。**差 1–2 个数量级。**

### 3.4 换到本项目自己的量纲（日频 + 自相关膨胀）—— `实测`

本项目实测参数（来自 `scripts/prereg_flow_chase_correction.py`，`实测`读码）：
`σ_daily_IC = 0.1004` · `ICIR_daily = 0.416`（main）· `NW 膨胀 ≈ 9.2` ⇒ `N_eff = 245Y/9.2`

| 窗口 Y | N_eff | 80%-power 可探测的下界 \|日 IC\| |
|---|---|---|
| 0.5 | 13.3 | 0.082 |
| **1** | 26.6 | **0.058** |
| 1.9 | 50.6 | 0.042 |
| 3 | 79.9 | 0.033 |
| 5 | 133.2 | 0.026 |

⇒ **12 个月门禁 = 要求日频 IC ≥ 0.058**，而本项目实测到的真因子 ICIR_daily 只有 **0.416**（即 IC ≈ 0.042）⇒ **连已验证存在的因子都过不了这道门**。

### 3.5 ⭐⭐ 最有价值的一条：**本项目自己早就写对了，v4 把它反过来了**

`实测`（读 `scripts/prereg_flow_chase_correction.py`）：

```
"data_insufficiency_threshold": "未来交易日 <466(main) 只记录不判定; 满 466 一次性判定(a)"
```

> **「只记录不判定」= 未定（inconclusive），不是拒绝。**

而且 —— **我独立复算了它，逐位吻合**：

| 量 | 脚本值 | 我算的值 |
|---|---|---|
| ICIR_daily | 0.416 | 0.4163 |
| NW t (存量 N_eff=281) | −6.98 | 6.979 |
| N_power | 51 | 50.88 |
| 年限 | 1.92 | 1.91 |

⇒ 本项目**唯一一次真 OOS 预注册**，用的正是 **「样本不足 ⇒ 判未定」**，且**为此专门算过检验力**。
**v4 的「前向 IC 不显著 ⇒ 拒绝」与它直接冲突。**

### 3.6 文献支持「未定」这个判决 —— `实测`

| 来源 | 逐字 |
|---|---|
| **Bailey & López de Prado 2012**（`实测`，见 §2.3） | *"if a track record is **shorter than MinTRL**, we **do not have enough confidence** that the observed SR is above the designated threshold."* ⇒ 是「信心不够」，不是「无技能」 |
| **Altman & Bland, BMJ 311:485, 1995** — *"Absence of evidence is not evidence of absence"*（`实测`，OpenAlex 元数据 DOI `10.1136/bmj.311.7003.485`） | 经典锚点 |
| **等价性检验 / TOST**（`实测`，OpenAlex 有：Lakens 2017 *Equivalence Tests*，*SPPS* 8(4)，被引 2219） | 只有**预先指定"可忽略效应边界"**，才能"接受无效应"；否则低 power 的 null **什么都没证明** |
| **`arXiv:2608.02985` §6.2**（`实测`，用户自己引的那篇） | *"**A null bounds; it does not certify**… No cleanliness certificate is issued below the power floor."* |

### 3.7 可执行判据（给 v4 的替换条款）

**把「前向 IC 不显著 ⇒ 拒绝」改成三值判决**：

```
前置：预注册一个「最小经济上值得交易」的效应下界 IC_min
      （由本项目的成本模型导出，不是拍的）

设 T_eff = 有效独立观测数（= 交易日 ÷ NW 膨胀；月频则 = 月数）
    MDE80(T_eff) = (z_{1−α/2} + z_{0.80}) · σ_IC / √T_eff
    ← 这就是第 0 步该算出来的「power floor」

判决：
  if T_eff < T_required(IC_min)        → 【未定】不拒绝、不准入、如实报 MDE80
  elif IC 显著 且 方向一致              → 准入下一关
  else                                  → 【拒绝】（此时拒绝才有信息量）
```

**两条机械要求**（否则新判据会重犯旧病）：
1. **单位是「观测数」不是「月」**（§2.3 逐字：MinTRL 是 observations）。⇒ 若一定要写日历，必须**按频率换算**，并把 `σ_IC` 与 `T_eff` 一起写进登记簿。
2. **任何 null 必须随附 `MDE80`**（照 `2608.02985` 的做法）⇒ 否则它是一张**无界证书**。
   ⚠ 这正是**准则 05（单向失明）/ 准则 18（单向守卫）**：一道只会「拒绝」的门，在样本不足时**每一秒都看起来在工作**，而它杀掉的是全部真因子。
3. **⚠ 别忘了多重检验**：v4 若同时测 k 个因子，`z_crit` 要上抬（本项目预注册用的是 **k=3 单侧 ⇒ 2.128**）。上抬 `z_crit` **只会让 FNR 更差**（§3.2 表在 1.96 下算的，2.128 下更糟）。

---

## 4. 中金 Loop Engineering 的 FSA 两个数字 —— `拉不到` + 内证反驳

用户 v4 写：`minsup 0.25% → 0.20%`、`频繁子树 3,999 → 102,571`。

| 检 | 结果 |
|---|---|
| 仓库既有核验里的中金原文引句（`docs/_digest/verify-llm-factor.md:107`，出自**东财资讯聚合**，本就是 `转述`） | 逐字包含：**581 轮迭代 · 16,939 候选因子 · 保留 69 个 · 成功率 0.41% · 平均夏普 1.63 · 年化超额 14.5% · Top5 夏普 3.14 · 18.3% · 2025/2026 超额 17.3%/13.9% · FSA 频繁子树规避机制**。⚠ **不含** `minsup`、`0.25%`、`0.20%`、`3,999`、`102,571` 中**任何一个**。 |
| 全仓库 grep（`102571` / `3,999` / `minsup` / `频繁子树`） | **除上述那一句外，零命中**（唯一形近命中 `_insider_out.txt` 的 `1025713`，是巧合子串）。 |
| 再取原件 | ❌ **拉不到**。`data.eastmoney.com/report/zw_*` = **404**；`pdf.dfcfw.com/pdf/H3_AP202608041827606419_1.pdf` = **HTTP 200 但 33 字节 JSON `{"msg":"鉴权失败","code":403}`**；百度/Bing 对 `AP202608041827606419` **零命中**；`research.cicc.com` 需机构权限。 |

### 4.1 ⚠ 内证：这两个数字**不像同一次实验**（`推断`，标注）

若真是「同一次 FSA 实验，只把 `minsup` 从 0.25% 降到 0.20%」，则频繁子树数应满足 `count ∝ minsup^(−α)`：

```
ln(102571/3999) / ln(0.25/0.20) = 3.244 / 0.2231 = α ≈ 14.5
```

⇒ **需要幂指数 α≈14.5** 才能由「只降 20% 支持度」解释 25.6 倍的增长。频繁子树的支持度分布是重尾（典型 α = 1–3），**14.5 不可信**。

**更可能的解释**（与 team-lead 的怀疑一致）：
- 两个数字来自**不同轮次/不同因子库规模**（Loop 系统逐轮累积，子树集本就单调增长）；
- 或来自**换库/换参数**（观察窗、深度上限、AST 规范化口径变了）；
- 或其一为**别的量**（候选/去重前后的计数口径）。

⇒ **`3,999 → 102,571` 不能当作「同一实验的参数敏感性」引用**。若 v4 要用它，**必须先拿到原件核对两点：(a) 是否同一次运行 (b) 口径是否同一**。
（旁证：`docs/design-llm-factor-5layer-20260923.md:114` 红队原文已写「① 的 **FSA 部分 — 设计未定义**，补齐前不该进实现」。）

---

## 5. 诚实边界

**算了但没引到原件的**
1. `MinBTL ≲ 2·ln(N)/(E[max SR])²` —— **`转述`**（AMS 原件 403 未取）。MinTRL 公式是 **`实测`+数值复算**。
2. `2604.17327` 我**只读了 arXiv 摘要**，未读全文 ⇒ §2.2 的「跨宇宙比较」结论基于**摘要自述的 cohort 定义**（"S&P 500 cohort (19 months)" / "S&P 100 cohort (35 months)"）。若全文显示两 cohort 是同一窗口的不同子集，我的纠正要撤回。

**算不出 / 拉不到的**
3. **来源 ② 的正文一个字未核**（SSRN 超时）。⇒ **它对「forward-registered」的具体做法、判据、可否定证，我全部不知道**。用户 v4 引它做门禁依据，**当前处于"标题可用、内容未知"状态**。
4. **中金 FSA 两个数字：拉不到原件**。§4 的 "不像同一次实验" 是**纯推断**，未证。
5. **我没有算「非重叠 vs 重叠」的完整推导**。§3.2 用「T 个独立 IC」；本项目日频真实情况有 ρ₁≈0.91 的自相关（§3.4 用 NW 膨胀 9.2 近似）。⚠ **月频 IC 我也未实测其自相关** ⇒ 若月频 IC 也有正自相关，§3.2 表的 FNR **只会更高**（我的表是乐观下界）。
6. **`σ_IC` 我只用了本项目一个因子的实测值（0.1004）**，未普查全库 σ 分布 ⇒ §3.4 的 MDE80 是**单点估计，不是分布**。

**没做的（超出授权）**
7. 未改仓库任何文件（含 `stress-5layer.md:251` / `design-llm-factor-5layer-20260923.md:107` 里 §2.2 指出的误读）—— **建议由 lead 决定是否改注**。
8. 未重启任何进程、未写任何库表。本次为**纯只读核验 + 自算**。

**一条元观察**
9. ⚠ 「不足 12 个月拒绝」里唯一那个数字（12），**在可及范围内只追到一个"某篇论文用了 12"**。⇒ 这与 `work-style-guard-shape-default-deny` 记的形状同族：**阈值从用例里抄，不从判据里推**。**判据建议**：任何写进 v4 的数值阈值，登记时**必须附它的推导**（`T_required = ((z_α+z_β)·σ/IC_min)²` 这类），否则**下一版还会再抄一个**。
