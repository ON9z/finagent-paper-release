# 五层门禁设计 — 红队压力测试

**日期**: 2026-09-23 | **角色**: 红队（任务=找它坏在哪，不是背书）
**被测对象**: 用户 2026-09-23 21:2x 给出的「五层门禁 + 双层级准入」
**标注约定**: `实测` = 我这次拉到的原文/代码/库表；`转述` = 引他人结论；`拉不到` = 没拿到

---

## 0. 三句话结论

1. **Alpha-R1 确实存在，但用户那句「证明语义推理可训练为确定性二值筛选器」在原话里找不到支撑。** 论文全文抽文中 `binary` 命中 **0 次**；机制是 **top-40 预筛池内的 top-k 排序**，不是逐因子二值门。论文自己把结论限定为「**bounded candidate-pool** 下的二阶语义重排」。
2. **lead 怀疑的②循环，在源头被证实**：Alpha-R1 的训练标签就是**后验实现收益**（代码级证据见 §1.3）。论文用「测试期 2025 晚于所有模型 cutoff(≤2024-11)」挡住了它 **——但这个挡法本项目用不了**，因为本项目全部回测史(2016–2025)都在它所用 LLM 的知识窗内。**技术可迁移，安全性不可迁移。**
3. **五层本项目已经重了 3.5 层**，真正的净新增是 **①语法层 + ②语义层**（外加 ③④⑤ 的三个判据）。而 ①② 恰恰是本次被打穿最狠的两层。

---

## 1. Alpha-R1 核验

### 1.1 实体（`实测`，arXiv API + OpenAlex + GitHub API）

| 项 | 值 |
|---|---|
| 标题 | **Alpha-R1: Alpha Screening with LLM Reasoning via Reinforcement Learning** |
| arXiv | `2512.23515` v1 `2025-12-29` → **v2 `2026-09-07`**（本稿基于 v2） |
| 作者 | Zuoyou Jiang, Li Zhao, Rui Sun, Ruohan Sun, Zhongjian Li, Jing Li, Daxin Jiang, Zuo Bai, Cheng Hua |
| 分类 | q-fin.TR, cs.AI, cs.CE, cs.LG |
| **出处** | OpenAlex `primary_location.source` = **arXiv (Cornell University)**，`type = preprint`，`cited_by_count = 0` ⇒ **未经同行评审、零引用** |
| 代码 | `github.com/FinStep-AI/Alpha-R1`，99 stars / 16 forks，created 2025-12-18，pushed 2026-09-09 |
| 骨干 | Qwen3-8B（自述 cutoff **2024-09**），本地托管权重 |
| 状态合成/因子画像 | Claude 3.7 Sonnet，快照 `claude-3-7-sonnet-20250219`（cutoff **2024-11**） |
| 一致性 judge | Claude 3.5 Haiku（cutoff 2024-07） |
| 时间切分 | 系数估计 2020–2023 / **训练 2024.07.01–2024.12.31** / **测试 2025.01.01–2025.12.31**（12 个月） |
| 候选池 | Alpha101 → Rank IC 预筛 **top-40**，2025 测试期冻结 |
| 主结果 | S&P500 AR **47.87%** / SR **1.62**；CSI300 AR **40.57%** / SR **2.23** |

拉取通路：`https://export.arxiv.org/api/query`（**必须 https**——http 版本返回 0 字节，正是 lead 预警的 301 吞 body）。

### 1.2 用户那句话 vs 原话（`实测`）

用户原话：「证明：**语义推理可训练为确定性二值筛选器（semantic gating）**」

**逐词核对：**

| 用户措辞 | 论文实际 | 判定 |
|---|---|---|
| 「语义推理」 | ✅ 有。「semantic gating」「semantic profile」「economic reasoning」 | **支撑** |
| 「可训练」 | ✅ 有。GRPO 训练，`w/o RL Optimization` 消融掉 35.02pp | **支撑** |
| 「**确定性**」 | ⚠️ 仅指**推理期**：`greedy decoding with temperature=0`、表 10「deterministic decoding」。训练期 `temperature: 1.0`（`training/configs/grpo_alpha_r1.yaml`）。 | **部分支撑**（推理期成立，训练期不成立） |
| 「**二值**」 | ❌ **全文 `binary` 命中 0 次**。机制是 `select at most 10 factors`（prompt 硬上限）+ `top-40` 池内排序。实测选择数中位数 **N=9/3/9/3**，逐日 Jaccard 0.594–0.715 | **不支撑** |
| 「筛选器」 | ⚠️ 是**排序取 top-k**，不是逐因子独立开关 | **口径不同** |

**关键差异（这才是要害）**：用户的②写的是「语义画像×市场状态 → **激活/停用**」，即每个因子有一个独立的 开/关。Alpha-R1 做的是 **在 40 个候选里排进前 k**——「停用」是**相对的**（没排进 k 个），不是**绝对的**。后果：

> **Alpha-R1 的门控无法表达「今天没有任何因子该激活」。**
> 代码级佐证：`training/reward.py` 的 `compute_score()` 对**空选择直接返回 `MIN_SCORE = -10`**，注释原文：
> *"An empty selection is allowed at inference time (the prompt permits "select none"), but during training it is treated as a structural violation: the policy must learn to commit to a non-empty subset."*
> ⇒ prompt 里第 4 条写着 "If you believe no factor can deliver positive returns, select none"，但**训练把这条路径按 -10 分压死**。推理期形式上可选，行为上被训没了（论文报告的逐日选择数从未出现 0）。

**这不是风险规避机制，是仓位分配机制。** 用户若打算用②在坏 regime 里「停用全部因子」当防守，那这一层**结构性做不到**。

论文自己的收敛声明（`实测`，§3.3 + §G.1 两处）：
> "our empirical claims concern **second-stage semantic reranking within this controlled candidate budget**, **not** unrestricted LLM reasoning over the full factor zoo."
> "We therefore interpret the reported results as evidence for the second-stage semantic gating mechanism **under a controlled candidate budget** …"

### 1.3 训练标签从哪来 —— `代码级证据`（`实测`）

**来源 = 后验实现收益，逐字可查。** `training/reward.py` 是论文 §3.4.2 的参考实现：

```python
def holding_returns(self, date):
    """Per-stock and benchmark returns from `date` close to close+H."""
    start, end = self.prices.iloc[pos], self.prices.iloc[pos + HOLDING_DAYS]
    ...
    return end / start - 1, float(bench_end / bench_start - 1)
```
```python
pred  = context.beta0 + values[available].mul(context.betas[available], axis=1).sum(axis=1)
top   = pred.nlargest(TOP_N).index
port_return = float(stock_returns.reindex(top).mean())
r_base = (port_return - bench_return) * 100          # Eq. 7
```
摘要原话亦确认：*"trained via group relative policy optimization (GRPO), using **realized portfolio returns as the primary reward signal**."*

⇒ **②的循环在源头成立**：语义门控的记忆参数，是用「决策日之后 H=5 天的真实收益」塑造的。

**两处附带发现（都是缺陷向）：**

- **(a) 参考实现的奖励与论文执行协议不一致** `实测`：代码用 `date` 收盘 → `date+H` 收盘；论文 §3.5/图 5 写的是 **day t 09:31–10:00 VWAP 成交**。⇒ 拿这份代码去复现，奖励口径就和论文对不上。数字依赖你自己的数据（文件头自己声明 "numeric results depend on your factor data"），**不能当复现基线**。
- **(b) LLM-judge 默认关闭** `实测`：`grpo_alpha_r1.yaml` 里 `enable_llm_judge: false`，`llm_judge_penalty()` 是 `return 0.0` 的 stub。⇒ 参考实现里奖励 = **纯后验收益**，连那个一致性正则都没有。

### 1.4 它怎么处理 lead 怀疑的那条 —— 论文**确实处理了**，但有个洞（`实测`）

**论文的防线有两道：**

**(i) 附录 G.4「Forward-Looking-Content Audit」** —— 这是我预期它没有、结果它有的：
> 审计了决策管线消费的**每一个文本输入，2,690 个文件，跨 2024-01 → 2025-12**……协议 = **100% 规则扫描**「文件日期之后的日期提及」+ **人工复核全部 632 条命中**……"**No post-decision information was found in any file.**"

**(ii) 时间切分 + cutoff 表** —— 附录 G.3 表 10：决策链所有组件 cutoff ≤ 2024-11，**测试期 2025 整体晚于所有 cutoff**。

> ⭐ **这才是 Alpha-R1 结果可信的真正原因：`测试窗口 > 所有 cutoff`。不是架构安全，是时间轴安全。**

**洞在哪（论文自认 + 我补一刀）：**

- **论文自认**（§G.3 原话）：*"For proprietary models, the stated cutoffs are taken from official provider documentation and **cannot be independently verified** beyond the provider's disclosure; if future evidence reveals that any model had access to 2025 information through its pretraining corpus, the anti-leakage guarantee for the affected module would be weakened."*
- **G.4 的方法学边界**（我的判断）：它扫的是**输入文本里有没有后置日期字样**——是**内容扫描**，不是**参数记忆检验**。一个模型完全可以在文本里不出现任何后验日期，却在读到「2024-08-05 状态描述」时凭参数记忆知道八月发生了什么。G.4 对这条**原理上失明**。
- **训练窗与 cutoff 有重叠**：骨干 cutoff 2024-09、合成器 cutoff 2024-11，而训练窗是 **2024.07–2024.12** ⇒ 训练期前段（2024-07 ~ 2024-09）**落在骨干自身知识窗内**。训练奖励在那几个月里既可「推理」也可「回忆」。这一项论文**没有讨论**。

### 1.5 ⚠ 本项目视角：这个技术**能不能搬**（本次最重要的结论）

**搬不过去，且不是工程问题，是时间轴问题。**

| | Alpha-R1 | 本项目 |
|---|---|---|
| 测试窗口 | **2025**（12 个月） | 回测史 **2016–2025**（据 `src/agent/environment_encoder.py:185` 起点 2016-01-04） |
| 所用 LLM | Qwen3-8B(2024-09) / Claude3.7(2024-11) | `factor_researcher` → **deepseek-v4-flash(T2)**；T1 → **qwen-turbo**（`src/agent/llm_router.py:6-7,39`） |
| 测试窗 vs cutoff | **测试窗 100% 晚于所有 cutoff** ✅ | **回测史 100% 落在知识窗内** ❌ |

⇒ 在 Alpha-R1 里，门控**不可能**记得答案，因为答案还没发生。
⇒ 在本项目里，门控**可以**记得答案，因为 2016–2025 全部发生过、且全部在 deepseek-v4-flash / qwen-turbo 的预训练语料里。

**推论（对设计本身的影响）**：②搬进本项目后，「激活/停用」的输出**无法区分**是推理还是回忆。而且——

> **这个污染在本项目的数据条件下【原理上不可测】。** 检验「记忆 vs 推理」唯一干净的判据是 **cutoff 前后性能差**（见 §6 判据 e）。本项目的回测史**没有任何一段晚于所用 LLM 的 cutoff**，且日后新数据也只能积累到「日/周」量级，凑不出一个 12 个月的 post-cutoff 样本。**⇒ 不是"暂时测不了"，是"按现有数据源测不了"。**

α 结论：**② 的收益（语义条件化）与其污染风险，在本项目里是同一个不可分的量。** 论文能切开是因为有时间轴；本项目切不开。

---

## 2. 五层逐层打穿（准则 06：这条判据**在什么输入下会为假 / 恒真 / 空满足？**）

### ① 语法层 — AST 规范化 + 子树哈希 + FSA → 生产准入

**这条我没能完全打穿，因为它自己没定义完**——「FSA」在本设计里没有给用途（是校验算子序列合法性？还是识别某类结构？）。**这是设计未定义，不是我能证伪的**。以下打我能判的部分。

- **空满足风险（高）**：本项目的因子表达式**谁产出的**？`src/agent/factor_library.py` 是**手写注册表**（如 `_sector_rel_ret`），`src/agent/factor_generator.py:95,122` 用 `ast.parse` 但**只做合法性检查**，不做骨架去重。⇒ 若人口是手写因子，**没有「自由生成的代码」可规范化**，①层的 AST/子树哈希部分**人口 ≈ 0**，整层空转。**必须先答：人口是谁？** 若人口 = LLM 自由生成的代码，①才成立——而按 §4，本项目 LLM 产出目前是**假设+参数**，不是自由代码。
- **恒真/恒假风险（高）**：「骨架频次 > 15% 禁用」，**判据在什么输入下为假？** 取决于**当前因子库的骨架分布**。若某个骨架（如 `rank(ts_corr(...))` 这类 Alpha101 常见型）在**现有库里已经 >15%**，那这条规则对**任何**新因子都恒真 ⇒ 等价「全禁」。反之若骨架分布极分散（top-1 占比 3%），则这条规则**几乎不触发** ⇒ 恒过。**⇒ 必须换成相对增量口径**（新因子不得抬高某骨架的**边际**占比），并按现状实测阈值，否则它非恒真即恒假。
- **与已有结论冲突（`转述` 自本项目记忆）**：「模块×因子排列组合」结论是「**数学干预=放大器非发生器**」。若骨架本身是放大器载体，**禁骨架 = 禁放大器，不是禁噪声**。这条规则会系统性砍掉一类真结构。

### ② 语义层 — 语义画像×市场状态 → 激活/停用

- **循环**：见 §1.3，源头证实（标签=后验收益）。
- **恒真/空满足（最狠的一条）**：Alpha-R1 的**训练把「全部停用」压死**（§1.2）。若本项目照搬，则**「停用」分支从未被执行** ⇒ 用户设计里用②规避回撤的那一半是**空集**。**可执行判据**：统计门控输出中「停用（选择集为空/低于最小仓位）」的比例。**若 ≈ 0，则②不是闸，是排序器**，设计文档里「激活/停用」二值描述是**纸面二值**、实现单值。
- **口径错配**：②的定位是「**研究**准入」（不直接上生产）。但语义门控的价值**全部来自 RL 对后验收益的拟合**（消融：`w/o RL` 47.87%→**12.85%**，**低于 Buy&Hold 的 19.34%**）。⇒ 一个**零样本**的语义门控是**负收益**的。若把②放在研究准入层，等于承认它要被同一批后验收益训练——**研究层与生产层用的是同一份污染**，分层并没有隔离污染。
- **额外反证（`实测`，论文自己的消融）**：`w/o Factor Semantics`（把自然语言画像换成裸公式，状态文本不动）仍有 **40.45% / 35.67%** AR，SR 1.37/1.94。**语义通道的净贡献只有 7.42pp / 4.90pp，是四个组件里最小的一个。** ⇒ 用户把②当成核心机制引入，而论文数据显示「语义」是**最弱的一条腿**，最强的腿是 RL 拟合后验收益。**引入②带来的是 RL 拟合后验收益的能力，不是语义推理能力。**

### ③ 统计层 — 相关性/互信息聚类；正交化残差 IC/t → 生产

- **恒真/恒假风险（高，且是本项目踩过的坑）**：「相关性 > 0.70 同簇」——**0.70 是点估计还是置信下界？** 若是点估计，n 小时的抽样误差下，真相关 0.5 的因子对会被**误并入簇**（误杀），真相关 0.85 的会**漏过**。**判据在什么输入下会为假？** ⇒ 需要一个「即使最坏情况也不该并簇」的反例，即 **CI 下界 > 0.70** 才并簇。**本项目已有先例且口径不一致**：`constraint_judge.py:462 _gate3_keep` 用的是 **`_keep_bootstrap_ci` 的 CI 落区间**（`lo >= _KEEP_LO and hi <= _KEEP_HI`），而③这里退回点估计。**同一项目里两个阈值一个用 CI 一个用点估计。**
- **正交化残差 IC/t**：若先正交化再算 t 而**不扣残差化损失的自由度**，t 会被系统性高估。本设计没写自由度怎么处理 ⇒ **判据不完整**。
- **空满足（高）**：若因子库规模是 28（`转述`，`family_wise.py` 注释提到「28 因子基础库」），则相关矩阵 = 28×28 的 378 对，**簇数可能只有 2–3 个**。⇒ 「同簇只留一个」会把 378 对压成个位数 ⇒ **下游④⑤人口塌掉**。**必须先量簇结构再定阈值**，否则③是「把因子库压成一」的机器。
- **反例支撑**：`arXiv:2606.14386`（见 §5）明确说 **"novelty alone is insufficient"**、正交跳转「expand coverage but do not improve yield without predictive alignment」⇒ **正交性本身不是充分判据**，而③正是一个「按正交性/相关性删」的层。

### ④ 组合层 — 边际夏普/换手/回撤/有效下注 → 生产

- **恒真风险（本项目已实证过一次同类事故）**：「成本后边际夏普不增 → 拒绝」。**边际夏普的估计误差远大于其增量** ⇒ 容差若不按 Sharpe 尺度校准，就是恒真。**本项目刚踩过**：`constraint_judge.py:440-447` 注释实测——`_UTIL_TOL` 派生自 Sharpe 量纲却被拿去比收益量纲，**通过率 99.91%（仅 1 条 FAIL）**，修成同量纲后降到 **79.51%（236 FAIL）**。⇒ ④若不在**设计时**就声明「容差单位 = 被比量的单位」，**必然重演**。
- **⚠ 结构性恒过（我最想打穿的一条）**：「**有效下注不增 → 拒绝**」。**有效下注在增加一个因子时通常单调不减**（多一个下注来源，集中度不升）。若定义是 `1/Σw²` 那类集中度倒数，加因子 ⇒ 集中度降 ⇒ 有效下注 **必增** ⇒ **该判据恒过**。这正是准则 05 说的「单向断言对『放松』方向失明」。**判据在什么输入下会为假？** 答不出 ⇒ 它可能恒真。**必须先写出一个能让它 FAIL 的构造样本**（准则 10）。
- **空满足（高）**：④跑在「已过①②③的因子」上。若③把簇压到 1–2 个，④的边际比较**没有第二个对象**。
- **部分已存在**：`param_tuner.py:84 TOL = {"sharpe": 0.02, "max_dd": 0.005}`，`greedy_stack()`（:528）已有「拒绝 maxDD 恶化超 tol 的组合」，注释（:535）明确写了理由「sharpe 是尺度不变量，挡不住 leverage 吹大回撤」。⇒ ④的 sharpe/max_dd 部分**已落地**。新增的是**换手**与**有效下注**两个判据。

### ⑤ 逻辑代理 — 方向符号/条件IC/跨市场一致/单调性；FaVOR Validation → 半机械，分层

- **大部分已存在**：`constraint_judge.py:522 _gate5_signflip` 已做「方向符号 + 4 干预轴跨环境不 sign-flip」，且**修过**（09-17 #109：原为异常时 `{"pass": True}` 静默通过，现改 **fail-closed** `{"pass": False, "skipped": True}`，注释理由「算不出来 ≠ 算出来没翻」）。`_gate6_mechanism`（:560）覆盖机制检查。⇒ ⑤的「方向符号/跨环境一致」**是重复的**。
- **恒真风险**：「单调性」。**判据在什么输入下会为假？** 答：**非单调因子**。但被送进⑤的因子**在设计上多已假设单调**（分位收益单调是多数因子的构造前提）⇒ 对这类因子**恒过**；而对**反转/非线性**类因子会**误杀**。⇒ 它不是一个「检查」，是一个**隐含的因子族假设**。
- **⚠ FaVOR 的核心判据无机械判据（`实测` + `转述` peer）**：FaVOR = *Factor Validation through Observable Reasoning*，`arXiv:2608.30192` v1（2026-08-31，Hyeonjin Kim et al.，CSI500 + S&P500 2025）。核心主张原文：
  > *"these automated approaches **optimize directly for returns** and rarely check whether a generated factor still expresses the economic hypothesis that motivated it. **We identify this inconsistency between mathematical form and economic meaning as a structural failure mode of return-oriented automation.**"*
  
  同批审计的 peer 结论（`转述`，`docs/_digest/verify-llm-factor.md`）：「数学形式↔经济逻辑是否一致」这一**核心判据本身是人读的**，「经济含义保真」**没有机械判据**。⇒ 用户把⑤标为「**半机械**」是准确的，但**「半机械」放进自动门禁 = 在管线里插一个不可复现的人读步骤**，与同设计里的「预注册 / 可复现」直接冲突。
- **⚠⚠ 用户引的两条源互相矛盾（这是我认为最关键的一击）**：
  - ② 引 **Alpha-R1** —— 它的奖励**就是**后验收益（§1.3 代码级）。
  - ⑤ 引 **FaVOR** —— FaVOR 把「**直接为收益优化**」定义为**结构性故障模式**。
  ⇒ **⑤ 的文献，把 ② 的做法判为病。** 两者不能在同一个设计里同时当「依据」引用，除非明确说明是「②做筛选、⑤做纠正」的分工——但设计文档没写这层关系，而按五层串行顺序，⑤在②**之后**，纠正不了②已经删掉的东西。

---

## 3. 层间连锁：串行会不会把真信号层层筛掉？

**会。而且本项目有直接数据点。**

**(a) 乘法衰减。** 五层 fail-closed 串行 ⇒ 总存活 ≈ ∏ pᵢ。
- 每层 0.8 ⇒ **33%**
- 每层 0.5 ⇒ **3%**

**(b) 已有实测通过率（`实测`）**：
| 闸 | 修前 | 修后 | 出处 |
|---|---|---|---|
| `_gate2_aux` | **99.91%**（1 FAIL / 1152 点） | **79.51%**（236 FAIL） | `constraint_judge.py:440-447` |
| 成本修正 vs 42 条 OOS | **全 FAIL，救不活** | — | `转述` 本项目记忆 `finagent-cost-series` |

⇒ 本项目**已有 4–6 关**的情况下，因子存活率**已经很低**。再加 ①② 两层 + 3 个判据，边际人口可能归零。

**(c) 误杀代价最大的一层 = ③（相关性聚类）**，理由三条：
1. ③是**唯一按相关性删除**的层，而**相关性最高的因子对恰恰可能是互补的**——同一经济机制的两种测量，组合起来**降噪**。本项目已有结论（`转述`）：**「族合成只降噪不造 α」**。⇒ 「同簇只留一个」会**丢掉降噪的那一半**，留下噪声更大的单因子。
2. **②③串联放大误杀**：②按语义筛过一遍后，**剩下的因子在语义上更同质** ⇒ ③面对的簇更少、更密 ⇒ 同簇裁剪**更集中**。两层**不是独立的**，串联是**相长**的（对误杀方向）。
3. ③的输出直接决定④⑤的人口（§2.③空满足）。

**(d) 次序问题（结构性）**：设计把 ①（骨架频次）放**第一**，而它是**唯一按「与历史同构」删**的层。但本项目的结论是「**边际因子重跑冗余**」「骨架=放大器」（`转述`）。⇒ ①先删掉同构因子，③再删掉相关因子，②再删掉语义不符因子——**三层都在删「相似的东西」，删的是同一个方向**，而真信号往往正藏在「与已知相似但略有不同」的区域。这三层**没有一层在保护「差异」**。

---

## 4. 本项目重叠分析：已有几层？净新增哪几层？（全部 `实测`，含 file:line）

| 五层 | 本项目现状 | 判定 |
|---|---|---|
| **① 语法层** | `factor_generator.py:95,122` 有 `ast.parse`/`ast.walk`，但**只做合法性检查，不建子树哈希、不去重、无 FSA** | **🆕 全新** |
| **② 语义层（LLM 门控）** | 项目 **没有** LLM 语义门控。LLM（`factor_researcher.py:502 propose()`，走 deepseek T2）只**提假设**，不进筛选回路 | **🆕 全新** |
| **③ 统计层** | 相关矩阵**已存在但是「建议」不是「闸」**：`factor_researcher.py:16`「相关矩阵喂 LLM…引导 LLM 提正交组合」；**无 MI 聚类、无自动同簇裁剪** | **🟡 部分新**（把建议升级为拒绝） |
| **④ 组合层** | `param_tuner.py` 已有 `tune`/`greedy_stack:528`/`combos:587`/`coord_descent:626`，`TOL={"sharpe":0.02,"max_dd":0.005}:84`，已含「拒绝 maxDD 恶化」。**换手/有效下注无** | **🟢 大部分已有** |
| **⑤ 逻辑代理** | `constraint_judge.py:522 _gate5_signflip`（方向符号+4 干预轴跨环境，**fail-closed 已修**）+ `:560 _gate6_mechanism`。**单调性/FaVOR 三段循环无** | **🟢 大部分已有** |

**已有配套（用户设计里的通用规则，项目大多已落地）：**

| 用户规则 | 项目实现 | 硬/软 |
|---|---|---|
| Purged K-Fold + embargo | `backtest_overfit.py:26 cpcv_paths(n_blocks=6, n_test_blocks=2, embargo=0)`；`pbo_single:49` 默认 `embargo=max(1, n*0.01)`（:85-86） | ✅ 硬 |
| Deflated Sharpe（按搜索配置数通缩） | `factor_backtester.py:215 **DSR_N_TRIALS = 44**`，`:180 _DSR_MIN_PROB = 0.95`，闸名 `DSR>=0.95(去膨胀,T=44)`（:984），判据含 `dsr is not None` ⇒ **算不出=FAIL（fail-closed）** | ✅ **硬闸** |
| PBO | `backtest_overfit.py:49 pbo_single`，定义含**符号翻转**：`PBO = Pr(OOS≤0 或 该路径 IS/OOS 符号翻转)`（:9） | ⚠️ **软** |
| 相关性>0.70 同簇 | — | ❌ 无 |
| BH-FDR | `family_wise.py`（三档：A 跨因子 BH / B 全局 BH / C Bonferroni，`ALPHA=0.05`:42）+ `backtest_overfit.py:108 bh_adjust` | ⚠️ **observe-first**（只报告+flag，不自动降级 PASS） |
| 预注册 | `preregistry.py`：append-only JSONL + **链式哈希** + `tier`(high/medium/low) + `construct_semantics`/`construct_impl_check`/`construct_data_check` + `economic_significance_floor`；**缺必填字段拒绝登记** | ✅ 硬 |
| 隐藏测试区 | `factor_researcher.py:385-386`：validate 段只给人审/约束审判看，**LLM 提议阶段不可见**（防「间接 fit validate 段 = 伪 OOS」） | ✅ 硬 |
| 生产准入 | `factor_registry.py`：`state ∈ {live, observing, wired, dead}`（:48,132）；**未显式登记者一律视为 `untested`**；`PASS→live 必须显式 approve`（:350-351「死→活 = 过拟合红旗」）；契约 §1「FAIL→PASS 永不自动」 | ✅ 硬 |

**⚠ 与本会话记忆不符，以我实测为准**：记忆 `finagent-p08-dsr-drift-already-fixed` 记「DSR 常量已改 **33**」，**实测当前是 `DSR_N_TRIALS = 44`**（`factor_backtester.py:215`）。代码注释（:205-214）显示 33→44 是**带翻转窗口分析的刻意变更**（「33→44 只在 DSR@33 ∈ [0.95, 0.959972) 内才可能翻号」）。**记忆滞后于代码；DSR 闸从未是任何已测判决的唯一失败闸门。**

**⚠ `_gate4_pbo` 软闸确认（`实测`，`constraint_judge.py:499-520`）**：docstring 与代码双向确认 always pass——
> 「所以这里**不 fail** 任何候选(always pass), 只在 pbo>0.5 时给 warning 供人审, 硬判决交给 gate1/2/3/5/6 + 全局 Bonferroni。」
> 降级理由（#218 审计）：「0.5 是任意硬切点, 且 pbo_single 是非标单策略 CPCV 变体…**没有理论校准的 null 分布**」

**净新增 = ① 语法层 + ② 语义层 +（③的自动同簇裁剪、④的换手/有效下注、⑤的单调性/FaVOR）三个判据。**
⇒ 而 **①② 恰好是 §1、§2 里被打穿最狠的两层**。用户设计里真正「新」的部分，正是风险最集中的部分。

---

## 5. 反例：≥2 条「LLM 因子挖掘 + 多层门禁」失败/回退

**反例 1（最强）—— 「Time Travel is Cheating: Going Live with DeepFund」** `实测`
`arXiv:2505.11065v2`，NeurIPS 2025 Datasets & Benchmarks Track。原文：
> *"A fundamental limitation of existing benchmarks … is their reliance on historical back-testing, **inadvertently enabling LLMs to 'time travel'—leveraging future information embedded in their training corpora**, thus resulting in possible information leakage and **overly optimistic performance estimates**."*
> *"even cutting-edge models such as **DeepSeek-V3 and Claude-3.7-Sonnet incur net trading losses** within DeepFund real-time evaluation environment"*

**为什么这是对本设计最致命的一条**：
1. 它把 lead 怀疑的机制**命名了**（"time travel"），并证明它是 LLM 回测的**系统性**偏差，不是个别失误。
2. **Claude-3.7-Sonnet 正是 Alpha-R1 用来做状态合成/因子画像的那个模型**（§1.1）。Alpha-R1 用时间轴把它挡住了；**无泄漏实时评估下，同一个模型是亏的**。
3. 对本项目：回测史全在知识窗内（§1.5）⇒ 本项目处于 DeepFund 批评的**正中靶心**。

**反例 2 —— 多智能体 LLM 推荐系统，样本一大就不显著** `实测`
`arXiv:2604.17327` "Signal or Noise in Multi-Agent LLM-based Stock Recommendations?"（MarketSenseAI 组合级验证）：
> S&P 500 队列（**19 个月**）strong-buy 等权 **+2.18%/月** vs 被动 +1.15%，p=0.003，"ranks at the 99.7th percentile of 10,000 Monte Carlo portfolios"
> **S&P 100 队列（35 个月）："+30.5% compound excess … but formal significance not reached"**

⇒ 同系统，**样本从 19 个月拉到 35 个月就失去形式显著性**。对照 Alpha-R1 的 **12 个月** OOS——**比失败的那条还短**。

**反例 3 —— 正交性/新颖性本身不是充分判据** `实测`
`arXiv:2606.14386` "Discovery under Hypothesis Redundancy: A Geometric Theory of Discovery Bottlenecks"（**含 A 股大规模因子发现**）：
> *"**novelty alone is insufficient**: random orthogonal jumps expand coverage but **do not improve yield without predictive alignment**"*
> *"hybrid gains concentrate in weakly represented but target-bearing directions and **vanish as the hypothesis space approaches full rank**"*

⇒ 直接打在 **③**（按正交性/相关性删）和 **①**（骨架新颖性）上：**正交/新颖是必要不充分**，缺了「残差信号对齐」这个条件，正交化只是扩大覆盖、不提高产出。

**反例 4 —— 低相关筛查的回报结构本身可能是启发式** `实测`
`arXiv:2604.26747` "From Hypotheses to Factors: Constrained LLM Agents in Cryptocurrency Markets" 摘要里对领域现状的定性：
> *"**These pipelines expand the factor zoo but leave zoo-level selection to correlation thresholds or heuristic screening modules**"*
> 且该文自己的**正向做法**是：*"a **deterministic engine** enforces fixed data splits, selection gates, transaction costs, and portfolio tests. Candidate actions are **restricted to a point-in-time factor DSL**"*

⇒ 这一条其实是**支持**「LLM 提议 / 确定性引擎把关」的分工，但它同时指出：**「相关阈值」属于 heuristic，不是被验证过的机制。**

**正向对照（说明纪律确实有效，不是全盘否定）** `实测`
- `arXiv:2510.26228` "ChatGPT in Systematic Investing"：*"delivering higher Sharpe and Sortino ratios both in-sample and **in a truly out-of-sample period after the model's pre-training cut-off**"* ⇒ **cutoff 之后**的 OOS 是它敢下结论的前提。
- `arXiv:2604.26747`：ridge 组合**仅在 2020–2022 训练**，2024–2026 **纯 OOS** 拿 44.55% AR / SR 1.55（扣 5bp 单边成本），**且限定在 point-in-time factor DSL 内**。

⇒ **两个正向案例的共同点都不是"多层门禁"，而是"样本外窗口晚于知识源"或"生成空间被 DSL 硬限定"。** 前者本项目拿不到（§1.5），后者是 ①层真正的价值所在。

---

## 6. 检测「门控被污染」—— 可执行判据（不写「要小心」）

按**可执行性**从强到弱排。**(e) 是唯一双向夹逼的，(a)-(d) 都只能单向。**

**(e) cutoff 前后性能差 —— 唯一双向判据 ★**
- 做法：取 t < cutoff 与 t > cutoff 两段，同一门控、同一构造，分别算 OOS 表现。
- 读法（**双向**）：
  - `perf(t<cutoff) >> perf(t>cutoff)` ⇒ **记忆的直接证据**（图灵式：它只在"见过"的地方好）。
  - `perf(t<cutoff) ≈ perf(t>cutoff)` 且都显著 ⇒ 与「推理」一致（**不能证明**是推理，但排除纯记忆）。
- **⚠ 本项目可执行性**：deepseek-v4-flash / qwen-turbo 的 cutoff 覆盖 2025 及以前，本项目回测史 2016–2025 ⇒ **t > cutoff 的样本量为 0，该判据当前不可执行**。**这本身是结论**：不是「暂时没测」，是「按现有数据源与现有模型测不了」。

**(a) 标签前移/置换 placebo —— 可执行，单向**
- 做法：把训练标签从「决策日后 H=5 天的真实收益」替换为**与决策日无关**的序列（如打乱日期的同一收益分布），**其余全部不变**，重训门控。
- 读法（**必须双向夹逼**，准则 05）：
  - 若表现**显著下降** ⇒ 门控确实在用决策日可得信息（好）。
  - 若表现**不下降** ⇒ 门控在用它自己的别的信息源（**记住的**）⇒ **污染**。
  - ⚠ **空满足检查**：若替换后门控表现**恰好不变且原本就≈随机**，这个判据什么也没证明 ⇒ 必须同时报告「真标签下的表现显著优于随机」这一入口条件（准则 10：入口条件不成立时也必须变红）。

**(b) 状态描述「去日期/去可定位事件」消融 —— 可执行，单向**
- 做法：从市场状态描述里删除所有日期串、指数点位、"某月某政策"等**可定位线索**，只留统计特征（波动率分位、宽度分位、趋势分位）。
- 读法：若性能**显著下降** ⇒ 它在用可定位线索 ⇒ **记忆风险升高**。若**不下降** ⇒ 与推理一致。
- **这正是 Alpha-R1 附录 G.4 审计的加强版**：G.4 只**扫输入文本里的后置日期字样**（内容扫描），本消融测的是**模型是否依赖可定位线索**（行为测试）。**补上了 G.4 原理上失明的那一半。**
- 边界：只能证明「线索有用」，**不能证明「模型记得」**——有用也可能是合法的历史先验。

**(c) 假日期探针 —— 可执行**
- 做法：保持同一份因子画像与统计特征，**把目标日期改成一个未来日期**（如 +3 年后的同一天，状态描述用真实那天的可得数据），让门控判。
- 读法：若对「未来 > cutoff」的日期也能给出**显著优于随机**的输出 ⇒ 必然不是记忆 ⇒ **是推理**。若退化到随机而 cutoff 前显著 ⇒ **记忆的直接证据**。
- ⇒ 这是 (e) 的单点廉价版本，**同一个前提**：需要一个 post-cutoff 日期。本项目仍受同一限制。

**(d) 停用率普查 —— 可执行，且立刻能做**
- 做法：统计门控输出里「激活集为空 / 低于最小仓位」的比例。
- 读法：**若 ≈ 0**，则②的「停用」分支**从未被执行** ⇒ 设计文档里「激活/停用」是纸面二值（§2.②）。**这条不需要任何新数据，现在就能打。**

**(f) 门控与「纯统计基线」的增量 —— 可执行，是对②的存在性检验**
- 做法：把门控的激活集，与一个**不含 LLM、只用统计量**的基线选择器（滚动 IC / Lasso / BM25）对比，同一执行协议。
- 读法：**Alpha-R1 论文自己做了这个**：BM25 strawman「trails Alpha-R1 by 24.7–56.7 pp in every universe」——**但**：*"on **Russell 2000** the paired interval **includes zero**, reported as-is"* ⇒ **四个宇宙里有一个，关键词匹配与语义门控在统计上不可区分**。
- ⇒ 对本项目的含义：②上马前**必须先交 (f) 的结果**，而不是先交架构图。

---

## 7. 诚实边界

**我没能打穿的（这也是结论）：**

- **①的 FSA 部分**：设计里「FSA」没有给用途，我**无法判**它是恒真还是有效。**这是设计未定义，不是我能证伪的**；补齐定义前它不应进入实现。
- **④「成本后边际夏普不增 → 拒绝」**：若按项目已有的**同量纲**口径实现（参照 `constraint_judge.py:440-447` 的修复），它**可以真拒**。我在假设口径正确的前提下**没能打穿它**——它确实是一条有效约束。我打穿的是它的**兄弟判据**「有效下注不增」（§2.④）。
- **⑤的 `_gate5_signflip`**：已 fail-closed，且修过静默通过的老毛病。**这层我没能打穿。**

**未核 / 拉不到：**

- Alpha-R1 的 **v1**（2025-12-29）与 **v2**（2026-09-07）之间改了什么 —— **未核**（我读的是 v2）。
- 论文声称的 **DSR 0.39–0.85 / PBO 0.016–0.133 / 配对数检验 p 值** —— 我**只读了摘要与正文的自我报告，未复算**。⚠ 注意：**其自报 DSR 0.39–0.85 全部 < 0.95**，论文解释为「single-year window under conservative multiple-testing correction」的固有性质。**⇒ 按用户自己设计里的 Deflated Sharpe 判据，Alpha-R1 的招牌结果过不了本项目 `factor_backtester.py:180` 的 0.95 硬闸。** 这一条值得单独提出来问用户。
- 用户提到的「FaVOR Validation」我核到实体（`arXiv:2608.30192`）与其核心判据无机械性（`转述` peer 实测），但**未读原文全文**。
- 我**没有**读 `docs/external-research-20260923.md` 里可能存在的设计出处 —— grep 显示该文件不含「五层/Alpha-R1/语义门控」字样，⇒ **五层设计只存在于对话里，未落盘**。

**产出物**：本文档。**未改仓库任何文件，无 git 写操作。**
