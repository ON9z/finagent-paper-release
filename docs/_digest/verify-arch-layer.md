# 证据核验 + 红队：v6 第④层（架构性防泄露／FinCAD 式「推理层抑制记忆激活」）

> 建档 2026-09-23 22:2x。任务：核三条主张 + **打穿**用户设计里最新、最可能是纸面的那一层。
> 标注约定：**【实测】**=我拉了原文/跑了复算；**【转述】**=引自他人未经我复拉；**【拉不到】**=通路失败。
> ⛔ 本文件不含任何凭据；⛔ 我只写了本文件，未改仓库任何其它文件，无 git 写操作。

---

## 零、判决表（先给结论）

| # | 主张 | 判决 | 一句话 |
|---|---|---|---|
| ①a | FinCAD 提出 `parametric look-ahead bias` | ✅ **【实测·真】** | 摘要逐字有 |
| ①b | in-sample 收益削减高达 **67.1%** | ⚠️ **【实测·真但被抽掉了限定】** | 原文是「**最大的模型级平均**修正」（5 模型里的最大值），不是典型值 |
| ①c | FinCAD 提出「**推理层抑制记忆激活**」这个**做法** | ✅ **【实测·真】** | **这条不是转述失真**——原文自陈 inference-time、不要重训。**用户这层没有编造** |
| ①d | 但④可用作「防泄露层」 | 🔴 **【实测·不可】** | 原文自陈「**无法排除**残留记忆在未被探针覆盖的通路上」+ 被评测配置是 **transductive（用了未来）** |
| ② | Bailey & López de Prado：**MinTRL 必要非充分** | 🔴 **【实测·术语张冠李戴】** | 那句「necessary, non-sufficient」**原文有**，但主语是 **MinBTL**（最小回测长度），**不是 MinTRL**；而**同一篇同一段**恰好就是区分这两个量的那篇 |
| ③ | Alpha-R1（**regime shift 场景**） | 🔴 **【实测·谈≠测】** | 全文 20 次 "regime"、13 次 "shift" **全是动机/声称**；**没有任何 regime-shift 场景实验** |
| ④ | 打穿：抑制可靠吗？ | 🔴 **【实测·无独立验证 + 作者自陈不可辨识】** | OpenAlex 引用 **0**；GitHub **2★/0 fork/0 issue**；作者自己写「no counterfactual ground truth」 |
| ⑤ | 打穿：第③层状态覆盖条件 | 🔴 **【实测·两半自相矛盾 + fail-open 分支】** | 24–36 个月**短了 2–3 倍**；fallback 支在**0 次切换**时也会通过 |

---

## 一、① FinCAD 到底说了什么

**源**：arXiv **2605.24564v2**《Summoning the Oracle to Slay It: Mitigating Look-Ahead Bias in Financial Backtesting with Large Language Models》
作者 Weixian Waylon Li / Mengyu Wang / Tiejun Ma（University of Edinburgh）。v1 **2026-05-23**、v2 **2026-08-29**。
分类 cs.AI / cs.CE / cs.LG。**【实测】**（arXiv API + 全文 HTML 581KB，非摘要）

### 1.1 三个子主张逐字核

| 子主张 | 原文 | 判 |
|---|---|---|
| `parametric look-ahead bias` | *"We name this failure **parametric look-ahead bias**"* | ✅ 逐字在 |
| −67.1% | *"Across five 7–14B LLMs and five mega-cap equities, the **largest model-level mean** in-sample return correction is **−67.1%**."* | ⚠️ 在，但被抽掉限定 |
| 「推理层抑制记忆激活」是**做法** | *"propose **FinCAD**, an **inference-time adaptation of Context-Aware Decoding** that **attenuates contributions from memorised historical outcomes without retraining**."* | ✅ **是做法，不是只诊断** |

⚠️ **对 ①b 的必要限定（实测）**：−67.1% 是 **5 个模型里的最大值**。原文正文给的分项是：
- Qwen2.5-14B（高记忆）：mega-cap 均值 **−45.4%** 收益、**−25.6%** Sharpe；
- Phi-4-14B（中记忆）：mega-cap 均值 **−19.1%** 收益、−6.3% Sharpe；
- 且**分层衰减**：Qwen 从 mega −45.4% → mid −26.7% → small **−0.9%**。

⇒ 拿 −67.1% 当「本项目的量级」是**取上界当典型值**。

### 1.2 ⚠️ 本项目内部已经存在一处对 FinCAD 的过度解读（【实测·我读的仓库文件】）

`docs/_digest/learn-agent-architecture.md:99-106`（前一轮队员产出，我 **Read 过**）写：

> 「**做 PIT 校正，样本内收益掉最多 67%**。这就是「**回测出来的 alpha 有多少是记忆**」的量级。」

🔴 **后半句正是 FinCAD 原文明确拒绝的读法**。原文 Limitations 逐字：

> *"**no counterfactual ground truth permits identifiable precision or recall for α(s,t), or an exact decomposition of a portfolio change into memorised and context-grounded components.** We therefore interpret the results as **system-level mitigation evidence rather than pointwise causal attribution or an exact estimate of contamination**."*

⇒ **FinCAD 的修正量是「做了某个干预之后收益掉了多少」，不是「原始收益里有多少是记忆」。** 这两件事在原文里被作者明确分开。**项目里已经有一处把它们混了。**

### 1.3 它到底给的什么解法（实测）

**推理期/解码期（logit 层）**，不是训练层，也不是提示词层：
- 两分支 logit 相减：`x_ctx = T_ctx ⊕ (s,t) ⊕ F_task ⊕ D(s,t)`（带行情上下文）
  vs `x_prior = T*_prior ⊕ (s,t) ⊕ F_task`（**剥掉行情**、换成「对抗式搜索出来的记忆激活指令」）
- 自适应强度 `α(s,t)`：由 completion probe 的**方向熵** + 实体级熵均值/方差 + 模型特异归一化决定
- **代价**：「one prior-branch forward pass per generated token plus one probe per (entity, date) decision」

**没有**训练层方案，**没有**提示词层方案（论文顺带测了提示词层，效果是**反的**：anonymisation ρ̄ +0.779→+0.547，prompt-injection →+0.482）。

### 1.4 ⚠️ 一处**框架措辞**上的张力（不是事实错误，但值得点出）

用户把第④层叫「**架构性**防泄露……**独立于统计管线**」。对照原文【实测】：
- 论文自己的用词是 *"an **inference-time decoding scheme**"* / *"decoding-time adaptation of CAD"* —— **解码期（logit 层）干预，不是模型架构（architecture）**。叫「架构性」是把「推理层」提级了。
- 且 §4.4 原文把它定位为 *"a contamination control **conceptually parallel to** the deflated Sharpe (Bailey and López de Prado, 2014) and survivorship corrections"* ⇒ **作者把它摆在**与统计校正**同一族**里（"parallel to"，不是 "outside of"）。
- 「独立于统计管线」这一半**站得住**（它确实不作用在收益序列上，原文也明确说 pipeline audits 看不见权重内偏差）；「架构性」那一半是**借来的标签**。

⇒ **不影响①c 的「真」，但「架构性」这个词会让读者以为它比实际更根本。**

---

## 二、② 「MinTRL 必要非充分」——原文有没有这句意思

**我拉了三篇原文**【实测】：
1. Bailey & López de Prado (2012) **The Sharpe Ratio Efficient Frontier**（MinTRL 定义出处，21 次 MinTRL）
2. Bailey & López de Prado (2014) **The Deflated Sharpe Ratio**（SSRN 2460551）
3. Bailey, Borwein, López de Prado, Zhu **Pseudo-Mathematics and Financial Charlatanism**（Notices AMS 2014）
（另拉了 The Probability of Backtest Overfitting / Statistical Overfitting and Backtest Performance / Online tools for demonstration of backtest overfitting 作旁证）

### 2.1 MinTRL 原文的定义（逐字）

> *"We formally define the concept of **Minimum Track Record Length (MinTRL)** needed for **rejecting the null hypothesis of 'skill beyond a given threshold'** with a given degree of confidence."*（§1）
> *"A first practical implication is that, **if a track record is shorter than MinTRL, we do not have enough confidence that the observed SR is above the designated threshold**."*（§4）

### 2.2 🔴 判决：那句「必要非充分」**存在**，但**主语不是 MinTRL**

【实测】在 **Pseudo-Mathematics and Financial Charlatanism** 里逐字有：

> *"Of course, a backtest may be overfit even if it is computed on a sample greater than **MinBTL**. From that perspective, **MinBTL should be considered a necessary, non-sufficient condition to avoid overfitting.**"*

⚠️ **主语是 `MinBTL` = Minimum Backtest Length（最小回测长度），不是 MinTRL = Minimum Track Record Length**。
而**同一篇、紧挨着的前文**恰好就在区分这两个量：

> *"Bailey and López de Prado [2] derived an estimate of the **Minimum Track Record Length (MinTRL)** needed to reject the hypothesis that an estimated Sharpe ratio is below a certain threshold… **MinTRL was developed to evaluate a strategy's track record (a single realized path, N = 1).** The question we are asking now is **different**, because we are interested in the backtest length needed to avoid selecting a skill-less strategy among **N alternative specifications**."*

⇒ **「必要非充分」判的是 MinBTL（多试验/过拟合长度），MinTRL 在原文里被划到另一个问题（单条已实现路径的显著性）。**
⇒ **把这句话安到 MinTRL 头上，是术语张冠李戴；而原文本身就是区分它们的那一篇。**

**旁证计数【实测】**：在 MinTRL 的定义出处（Sharpe Ratio Efficient Frontier）里，`necessary` 只出现 1 次（数学附录里 mixture 分布的存在条件）、`sufficient` 只出现 1 次（讲的是 **SR**：「having a high SR may not be sufficient warranty of its statistical significance」）——**都与 MinTRL 无关**。

**要给用户记的功**：用户想表达的**实质**是对的 —— MinTRL 不控制多重检验，那是 DSR(2014) 与 PBO 的事。**错的只是归属与主语**。

---

## 三、③ Alpha-R1 有 regime shift 的内容吗

**源**【实测】：arXiv **2512.23515v1**（**2025-12-29**），9 作者（上海交大 + StepFun/FinStep），backbone Qwen3-8B。全文 HTML 262KB 我拉了。
**统计【实测】**：`regime` **20** 次、`shift` **13** 次、`contamin` **0** 次、`memor` 18 次（全在别处）。

### 3.1 所有 regime/shift 出现的位置，**全是动机、声称、或附加解释**

| 位置 | 原话 | 性质 |
|---|---|---|
| 摘要首句 | *"Signal decay and **regime shifts** pose recurring challenges for data-driven investment strategies in non-stationary markets."* | 动机 |
| 结果宣称 | *"demonstrating robustness to alpha decay … performance across **market regimes**"* | 声称 |
| §3.3 | *"allows the system to **navigate regime shifts** without the instability of purely numerical re-estimation"* | 声称 |
| §4.3.2 | *"qualitative news data serves as a superior leading indicator for **detecting regime shifts** than historical price momentum alone"* | 附加解释 |
| §4.5.2 | *"**Despite the significant shift in asset characteristics**, the heatmaps display a consistent distribution…"* | ⚠️ **横截面换股票池**，不是时序 regime 切换 |

### 3.2 🔴 判决

**Alpha-R1 【谈】regime shift，但【没有】评测 regime shift 场景。**
- **没有**按时点把时间轴切成标注过的 regime；
- **没有** per-regime 的评估表；
- **没有** regime 切换前后对比；
- 它的 robustness 只有两块：(a) 参数敏感性热图（§4.5.1），(b) **零样本换资产池** CSI 300→CSI 1000（§4.5.2，**横截面域迁移**）；
- OOS 只有 **一个** 窗口（2025.01.01–2025.06.30，6 个月）。

⇒ 若用户拿它当「**≥2 个完整市场状态切换**」这类设计的**先例** ⇒ **该先例不存在**。「谈」与「测」是两件事。

### 3.3 ⚠️ 顺带（与本层③直接相关）：Alpha-R1 自身的语义画像层有**全样本信息**疑点

【实测·原文】§3.1.2 / §3.1.3：
> *"After iterating through **the entire backtest period**, we obtain the comprehensive backtest period market description (M_global)."*
> *"we perform a backtest on the entire factor pool over **the historical window**"* → 得 `P_i`

§3.2.1：`α_des,i = F_LLM(M_global, P_i)`，且 *"These semantic descriptions serve as an **instruction manual** for the reasoning core in subsequent decision-making."*
§3.3：决策上下文 `C_t = {α_des,i} ⊕ S_t`。

⇒ **用「整个回测期」的因子表现生成的画像，被逐日喂进决策上下文**；原文**没有**给出 `P_i` / `M_global` 的 PIT 边界。
**标注：这是【推断】，不是【实测】** —— 原文未明写窗口边界；但「the entire backtest period」的措辞很难读成「仅训练期」。

---

## 四、④ 打穿：若「推理层抑制记忆激活」为真，它可靠吗

### 4.1 独立验证：**0**（实测）

| 通路 | 结果 |
|---|---|
| OpenAlex（按题名） | 2 条记录，`type=preprint`，**`cited_by_count=0`** |
| OpenAlex `cites:W7162446488` | **count = 0** |
| OpenAlex 全文检索 `"parametric look-ahead bias"` | 命中 **2 条 = 只有它自己**（两条重复记录）⇒ **术语未被他人采用** |
| GitHub `waylonli/FinCAD` | **2 star / 0 fork / 0 issue / 0 PR**；`pushed_at` = v2 同日（2026-08-29）⇒ **无独立复现活动** |
| Look-Ahead-Bench（arXiv 2601.13770，标准化 look-ahead 基准） | `fincad` **0 命中**、`context-aware decoding` **0 命中** |

### 4.2 ⚠️ 必须公平：**零引用在很大程度上是「太新」，不能读成「没人信」**

**实测日期**：FinCAD v1 = **2026-05-23**，v2 = **2026-08-29**，今天 **2026-09-23** ⇒ v2 只有 **~3.5 周**。
**实测反证**：Look-Ahead-Bench 发布于 **2026-01-20**，**早于 FinCAD 4 个月** ⇒ **它不引 FinCAD 不构成「未复现」证据**，只是时间上够不着。我在这一行**主动否掉自己最有攻击性的那条证据**。
⚠️ **【拉不到 / 未独立确认】**：FinCAD 仓库描述自报 **`[EMNLP 2026 Main]`**（作者自述）。我**没有**独立核到 EMNLP 2026 接收列表 ⇒ **标未核**。若属实 ⇒ 有同行评审；若只是自报 ⇒ 仍是 preprint。

### 4.3 ⭐ 真正的结论不是「没人验证」，而是**作者自己说这件事不可辨识**

FinCAD Limitations 逐字（【实测】）：

> *"First, FinCAD **only partially mitigates** parametric look-ahead bias: the calibrated logit subtraction reduces the contribution of memorised future knowledge but **does not guarantee its complete removal**. **Residual memorisation may persist** whenever the prior prompt fails to fully activate the model's parametric recall, or whenever **memorisation is encoded in pathways that the chosen probe does not detect**."*

> *"The entropy-based signal is a heuristic proxy for date-specific recall: **no counterfactual ground truth permits identifiable precision or recall for α(s,t)**, or an exact decomposition of a portfolio change into memorised and context-grounded components."*

⇒ **团队 lead 的怀疑（「抑制会不会只是把污染推到看不见的地方」）——原文自己没有排除它，而且把它写进了 Limitations。**
不是「未验证」，是「**机理上不可辨识**」：没有反事实真值 ⇒ 既算不出 precision/recall，也算不出「收益变化里记忆占多少」。

### 4.4 ⚠️ 被评测的那个 FinCAD 配置，在本项目的情形下**不可部署**（实测·原文自陈）

α 的归一化需要 `σ_ref`，原文：

> *"We set `σ_ref` to the standard deviation of the **post-cutoff** entropy distribution… **using post-cutoff model confidence** makes this normalisation label-free and **transductive**. An inductive variant can instead estimate `σ_ref` on an earlier post-cutoff calibration window and freeze it before evaluation on a later window; **we do not evaluate that variant here**."*

⇒ **被评测 = 用了「模型知识截止之后」的数据来标定强度。** 两条路都不通：**

| 本项目的用法 | 后果 |
|---|---|
| **前瞻**（形如 A38 的前向影子） | 「post-cutoff」数据**当时还不存在** ⇒ 只能走 **inductive 变体** ⇒ 而该变体 **原文明确未评测** |
| **历史重放** | `σ_ref` 需要**重放窗之外的后置数据** ⇒ **引入另一种真实的前视**（正是这条层要防的东西） |

⚠️ 这和第⑤层的循环问题（见 §五）**是同一族**：**校准量取自被保护对象的时间之外**。

### 4.5 🔴 可实现性：本项目当前形态下**落不了地**（实测）

| 要求 | 本项目实测 |
|---|---|
| 需要 **next-token logits** 的双分支同 token 全词表相减 | `grep -rn -iE "logprob" src/` = **0 命中** ⇒ 项目**没有任何读取 logits 的机制** |
| 主模型 | `src/agent/llm_router.py`：T1 `qwen-turbo`、T2 **`deepseek-v4-flash`** ⇒ **闭源 API** |
| 本地模型 | `~/.ollama/models` 只有 **`qwen2.5-3b-instruct`**（~2.0G）⇒ **3B，低于原文评测的 7–14B 下界** |
| 原文对黑盒的态度 | *"FinCAD also requires access to next-token logits. APIs exposing action-token log probabilities could support paired external contrasts, while text-only APIs would require repeated sampling with greater cost and variance; **neither black-box variant is evaluated here**."* |

⇒ **能落地的只有原文未评测的那一支**（黑盒/文本 API）。这不是「实现难」，是**证据链断在最需要它的那一环**。

### 4.6 ⚠️ 前提缺失：本项目**不知道自己的知识窗边界**

第④层的存在理由是「统计校正管不到**模型权重内部**记忆」⇒ 前提是**你知道那个内部记忆覆盖到哪一天**。
【实测】`grep -rn -iE "cutoff|知识窗|training_cutoff" src/` 的全部命中都是**无关项**（数据保留窗口 `data_lifecycle.py`、印花税时点 `STAMP_DUTY_CUTOFF`、记忆老化 `memory.py`）。
⇒ **主力模型 `deepseek-v4-flash` 的训练截止日，项目里没有记录。**
⇒ **「知识窗」在本项目侧是无界的** ⇒ **无法判定哪些自有回测落在窗内** ⇒ 第④层连**作用域**都划不出来。

### 4.7 ④ 的最终判决

> **第④层目前只有【设计意图】，没有【独立验证】，而且作者本人声明该效果【无法逐点辨识】、被评测配置【用了未来】、本项目【取不到所需 logits】、【知识窗无界】。**
> **我打不穿的不是「它错了」，而是「它不可判」—— 这一层在现阶段是【不可证伪的承诺】，不是【可用的防线】。**

---

## 五、⑤ 打穿第③层「状态覆盖条件」

用户原文：「前向窗口覆盖 **≥2 个完整市场状态切换**，每状态样本 ≥ 该状态 MinTRL；无法标注时，用**基于历史 regime 平均持续时长**的保守下界（如 12–18 个月切换 → 24–36 个月）」

### 5.1 ⚠️ 先回答 team lead 的怀疑：「用被污染的历史决定防多久」是同一类循环吗

**判决：不是同一类。这一点 team lead 的怀疑不成立，我明说。**

- **regime 持续时长是【已实现价格的属性】，不是【LLM 记忆的属性】。** 只要 regime 标注是**规则式**的（HMM／波动率阈值／确定性算法），标注步骤**不经过 LLM** ⇒ 与知识窗污染**无关**。
- ⇒ 「用历史 regime 时长决定防多久」**不构成**「用被污染的历史决定防多久」的循环。
- **唯一会变成同类的条件**：如果 regime 标注**是 LLM 做的**、或**阈值是看着全样本挑的**。后者的确是同族问题（研究者自由度），但那属于**统计管线的多重检验**，**不是第④层的权重记忆问题** —— 是**旧病，不是新病**。

### 5.2 ⚠️ 但有一个**更坏**的结构：**自我拆台**

这个条件的**目的**是「不假设未来像过去」（对非平稳稳健）；而它的**标定**恰恰假设「未来 regime 时长 ≈ 历史平均」。
⇒ **用一个平稳性假设，去守一个反平稳性目标。** 这不是循环，是**自相矛盾**。
判据：**若 regime 时长分布本身发生位移（正是该条件要防的那件事），该下界失效，而且【没有任何告警】** —— 它每一秒都看起来在工作。

**要给用户记的功**：用户自己给的 fallback（历史平均下界）**恰好是为了避免「事后数切换 = 事后选窗口」** ⇒ 这个动机是**对的**，是全文里最扎实的一处设计直觉。

### 5.3 🔴 numeric kill（主产出）：**两半在用户给的尺度上互相矛盾**

用原文 Eq.(13) 复算。**先拿原文自报的 3 个锚点校准**（【实测】，我的实现与原文字面**完全一致**）：

| 锚点 | 原文字面 | 我复算 |
|---|---|---|
| daily, annSR 2 vs 1 | 2.73 年 | **2.73 年** ✓ |
| weekly, annSR 2 vs 1 | 2.83 年 | **2.83 年** ✓ |
| monthly, annSR 2 vs 1 | 3.24 年 | **3.24 年** ✓ |

⇒ 实现可信，往下算（IID 正态）：

| 频率 | 年化 SR vs 基准 | **MinTRL** |
|---|---|---|
| daily | 1.0 vs 0 | **2.71 年** |
| monthly | 1.0 vs 0 | **2.90 年** |
| daily | 2.0 vs 0 | 0.69 年 |
| daily | **1.0 vs 0.5** | **10.85 年** |
| monthly | 1.0 vs 0.5 | 11.36 年 |

用户写「12–18 个月一个状态 → 24–36 个月」⇒ **每状态只有 1.0–1.5 年**。

⇒ **要同时满足「每状态样本 ≥ 该状态 MinTRL」，每状态 Sharpe 必须 ≥ 约 2（对基准 0）。**
⇒ 若按本项目实际可达到的水平取 annSR≈1 vs 0 ⇒ 每状态需 **2.7–2.9 年** ⇒ **用户给的短了约 2–3 倍**。
⇒ 若基准不是 0 而是「跑赢 0.5」（本项目历史上大量因子落在这个档）⇒ 每状态需 **~11 年**，**差一个数量级**。
⇒ 且以上是 IID 正态；**A 股厚尾会再抬高**（原文：HFR 式偏度/峰度使 MinTRL 3.24→4.99 年，**+54%**）。

**要两半同时为真，总窗口至少 ≈ 2×MinTRL ≈ 6–8 年**，而不是 24–36 个月。**用户给的两个数字不能同时为真。**

### 5.4 🔴 结构性 kill 一：**「≥2 个完整切换」只能事后判，不能当停止规则**

- 「覆盖 ≥2 个**完整**切换」== 窗口的**结束时刻 = 第 2 次切换发生的时刻**。
- ⇒ **窗口长度是一个由市场决定、你无法控制的随机变量** ⇒ **不能预注册长度、不能事先算检验力**。
- ⇒ 且**终止状态必然被截断**（你在第 2 次切换时停下，第 3 个状态刚刚开始）⇒ 「每状态 ≥ MinTRL」对**终止状态永远不可查**（要查就得等它走完，那时你已经在下下个状态里）。
- ⇒ 它**只能在看到整段实现之后评估** ⇒ 用作**前瞻停止规则**时，它**要求你知道未来**。

**唯一站得住的用法**：**预注册一个固定窗口** + 事后把「是否覆盖 ≥2 次切换」当**有效性标记**（不满足 ⇒ 结论记 inconclusive）。**此时它不再是停止规则** —— 而用户文档把它写成一个条件句，**两种读法混在一起**。

### 5.5 🔴 结构性 kill 二（**最锐**）：**fallback 支与主支不等价，且 fallback 是【失败开放】**

- **主支**测的是「**真的发生了 2 次切换**」；
- **fallback 支**（无法标注时用 24–36 个月）测的是「**窗口够长**」。
- ⚠️ **fallback 支在 0 次切换时也会通过**：24 个月的单边单边牛市，一次切换都没有，但「历史平均 12–18 个月 → 24–36 个月」⇒ **照过**。
- ⇒ **fallback 支默默丢掉了「≥2 次切换」这个要求，换成了一个长度代理**。
- ⇒ 这正是本项目自己记过的两族病：**准则16（代理量当锚点会双向错）** + **`work-style-guard-shape-default-deny`（守卫形状：默认拒绝 > 白名单自洽）** —— **这是一条 fail-open 分支**。

⇒ **条件句的两支不等价**：主支**默认拒绝**（没数到 2 次切换就不过），fallback 支**默认通过**（够长就过）。**用户把两者写成同一条件的两半。**

### 5.6 5.4 与 5.5 合起来的最终判决

> **第③层现在是两条互斥的规矩被写成了一条：**
> **(A) 主支** —— 真判「≥2 次完整切换」：**只能事后判，不能当停止规则**；且与「每状态 ≥ MinTRL」在 24–36 个月的尺度上**算不平**（短 2–3 倍）。
> **(B) fallback 支** —— 判「窗口够长」：**在 0 次切换时也通过**，是一条 fail-open 分支，**恰好放行它存在的理由所要排除的那一类样本**。

---

## 六、诚实边界

### 6.1 【实测】我做过什么

- 拉了 FinCAD 全文 HTML（581KB，非摘要）；arXiv API 元数据；v1/v2 日期
- 拉了 Alpha-R1 全文 HTML（262KB）；arXiv API 元数据；对 `regime`/`shift`/`memor` 逐处取上下文
- 拉了 Bailey/LdP 四篇 PDF 并 `pdftotext`；对 `MinTRL`/`necessary`/`sufficient` 逐处取上下文；**逐字定位到「necessary, non-sufficient」那句并确认主语 = MinBTL**
- **复算 MinTRL** 并用原文 3 个自报锚点校准到小数位一致
- OpenAlex（题名 / `cites:` / 全文术语检索）；GitHub API（repo / issues / forks）
- 读仓库：`docs/_digest/learn-agent-architecture.md`、`docs/backlog-master-20260917.md`、`src/agent/llm_router.py`、`src/agent/llm_client.py`；`grep -rn logprob src/`

### 6.2 【拉不到 / 未核】

1. **EMNLP 2026 接收列表**：仓库描述自报 `[EMNLP 2026 Main]`，**我未独立确认** ⇒ 标未核。
2. **Semantic Scholar API**：HTTP **429**（限流）⇒ 未被该通路复核。**我另走了 OpenAlex + GitHub 两条通路**，但那不等于穷尽。
3. **FinCAD Appendix C（Algorithm 1）全文**：我只取到它的小标题与前半句；**logits 要求我是从 Limitations 正文取的**，不是从 Algorithm 1 取的。
4. **DuckDuckGo**：`html.duckduckgo.com` **连接超时**（21.2s，退出码 28）⇒ 未走通用网页搜索复核「MinTRL 必要非充分」这个措辞是否在他处流行。**我是靠拉原文（而非搜二手说法）得到 ② 的结论的**，但**「别处有没有人也这么说」我未核**。
5. **本项目 `deepseek-v4-flash` 的实际训练截止日**：我**没有去查**（不在本任务范围），我只核了「项目里**没有记录**」这一事实。
6. 我**没有跑**任何 LLM 推理、**没有跑** pytest、**没有**对 FinCAD 做复现实验。

### 6.3 【推断】（无直接来源）

- §3.3 Alpha-R1 语义画像层的全样本疑点 = **从原文措辞推断**，原文**未明写** `P_i`/`M_global` 的窗口边界。
- §5.1「只要 regime 标注是规则式的就与知识窗无关」= **我的推理**，无外部来源。
- §4.4 「历史重放会引入另一种前视」= **我的推理**（从 `σ_ref` 需要窗后数据推出），原文**没有**讨论「重放」这一场景。

### 6.4 ⛔ 我**没有**做的事

- ⛔ 没改仓库任何文件（**只写了本文件**）；⛔ 无 git 写操作；⛔ 没碰交易路径与任何开关
- ⛔ 本文件不含任何凭据

### 6.5 ⚠️ 本任务失败模式的自查

> **失败模式 = 替用户的设计背书。**
> - ①**c**（「推理层抑制记忆激活」是做法）我**本以为是转述失真、结果是真** —— 我按原样报了「真」，**没有为了凑红队结论而否定它**。
> - ⑤**1** team lead 的怀疑（同一类循环）**我判它不成立** —— 我**否掉了自己队伍最有攻击性的那条怀疑**，并且**主动给用户的设计记了两处功**（fallback 的动机对、①c 不是失真）。
> - ④**2** 我**主动否掉**自己最有力的证据（Look-Ahead-Bench 不引 FinCAD 是**因为该基准早 4 个月**，不构成未复现）。
> - **打不穿的**：第④层「抑制是否真的把污染推到看不见的地方」—— **原文自己说这件事不可辨识**。**我没有打穿它，我也没能替它证伪。** 这一层现在的状态是**不可判**，不是**已被驳倒**。
> - **我给的是【不可判】这个结论，不是【假】这个结论。**

---

## 七、附：本项目能自己做的检测判据（可执行）

⚠️ 前提：④ 想量的是「LLM 的记忆有没有影响**决策**」。以下**不依赖 logits**，用现有材料可跑。

**D1（前提，先做）—— 钉住知识窗**
把 `deepseek-v4-flash` 的官方训练截止日**写进库表**（不是写在注释/文档里），并让任何回测断言 `max(回测日) < cutoff`。
**判据**：拿不到官方截止日 ⇒ 记为 `UNBOUNDED`，**任何「已验证 / 已去偏」措辞自动禁用**。⚠️ 现状 = **UNBOUNDED**（§4.6 实测）。

**D2（直接回答 team lead 的怀疑）—— 文本/分数解耦探针**
对同一 (标的, 日期)：①给真日期 `t`；②把 `t` 换成一个同标的的**错日期** `t'`（同期日历里另取）。
取**两个东西**：(a) 模型的**排序/分数向量**；(b) 它的**文本理由**。
**判据（双向）**：
- **正对照（必须先跑）**：把输入行情 `D(s,t)` 换成一组明显不同的数据。若**连正对照都不动** ⇒ **探针没接线**，本次作废（不是「通过」）。
- **负对照**：`t` vs `t'` 若**分数向量显著变化而文本理由不变**（或反之）⇒ **文本与分数解耦** ⇒ **记忆影响仍在分数里** ⇒ 任何「只压文本」的抑制方案**无效**。
⚠️ **前置条件（硬）**：必须先干掉 `src/agent/orchestrator.py:1143/1145` 的**硬编码 `confidence`/`combined_score` = 0.5 常量**（见 `docs/backlog-master-20260917.md` A52）。**否则没有分数向量可比，本探针恒绿** —— 这正是 A52 说的「形状对了，意见是常量函数」。

**D3（直接量污染上界）—— memory-only 基线相关**
构造 memory-only 基线 `M`：**不给任何行情数据**，只问模型「凭记忆给这 N 只标的按 P 期收益排序」。
算 `corr(agent_score, M)`，分别在**窗内**与**窗后**（`max(日期) < cutoff`）比较。
**判据**：窗内显著高于窗后 ⇒ 差额 = **说得出来的**记忆贡献。
⚠️ **只给下界**：它测不到「说不出来但影响排序的记忆」（= §4.3 原文说的 "pathways that the chosen probe does not detect"）⇒ **结论措辞必须写成下界，不许写成「污染已量化」**。

**D4（守卫）—— 禁用无对照的「去偏已生效」断言**
任何「(推理层)去偏已生效 / 记忆已抑制 / 知识窗已处理」类断言，必须附 **D2 或 D3 的实测输出 + 对照**；无对照 ⇒ 判 **FAIL**。
**守卫自证（硬）**：拿「FinCAD 已解决知识窗污染」这句**已知坏样本**喂进去，**必须红** —— 贴出那次运行的输出。
⚠️ 形状取自 `work-style-guard-shape-default-deny`：**默认拒绝**，不是「命中关键词表才拦」（关键词表本身是一份会漏的名单）。
