# 马拉松训练学 → LLM 全生命周期 · 推进记录（2026-11-05）

> **只读 · 零 GPU · 零 API · 未改任何冻结件 / 判据 / 预注册 / 源码 · 未做 git 写操作 · 未碰期货**。
> 写盘时刻（本段，`datetime.now()` 现读，与写入同一进程）：**2026-11-05T00:51:13**。
> 本文件是**新建**件；`QUEUE-20261104.md` 只读未写。
> 上游：`mar/LIFECYCLE-MATRIX-MARATHON-AXES-20261104.md`（23 面 × 8 维）、`mar/LIFECYCLE-MATRIX-20261104.md`（15 面）、
> `mar/LIFECYCLE-GAP-DIAGNOSIS-20261103.md`（蒸馏面 7 字段）。

⚠ **章节序号为何倒着走**：§3（预注册）在 **00:51:13** 写盘，§1/§2 在 **00:53:57** 追加，§5 在 **00:54:44**。
这是**故意的** —— 判据必须在任何测量之前落盘。序号保留写作顺序，⛔ 不要按序号读时间线。

## 0 · 三条口径

| 标记 | 判据 |
|---|---|
| `[实测]` | 本文件本轮**亲手跑过命令**并得到该数；命令与输出原样贴在 §5 |
| `[转述]` | 引自上游件，**本轮未复算**；引用时必须带「未复算」 |
| `[未检索到]` | 外部检索**跑过若干查询但无命中**。⛔ 不许读成「不存在」 |

⚠ 本文件所有「字符」数 = **监督目标串的字符数**（`json.dumps(y_hard, ensure_ascii=False)`，
训练器 `scripts/mc4_qlora_train.py` 的 `encode()` 就是这么序列化的）。
⛔ **不是 token 数**（token 数要过 tokenizer，本轮没跑）。准则 16：这是**直接量**，不是代理。

---

## 3 · 预注册实验设计（阶段 c）—— **判据写死在测量之前**

> 本节在本轮**任何测量之前**写盘（时间戳见文件头）。§5 只填结果，⛔ 不改本节判据与分母。

### E1 · 「强度」逐行计量与难度梯度检验

- **事实的最小单位**：一行训练样本的**监督目标字符数** `I(row) = len(json.dumps(y_hard, ensure_ascii=False))`。
  这个串**逐字节等于**训练器喂给 cross-entropy 的那一段（`encode()`：`json.dumps(row["answer"], ensure_ascii=False)` + `<|im_end|>`；此处只数 JSON 部分）。
- **判据的匹配单位**：`difficulty` 分箱（仅 `difficulty` 非空的 1200 行：easy/medium/hard 各 400）。
- **统计量**：`R = max(中位数_e, 中位数_m, 中位数_h) / min(...)`；置换检验 **10,000 次**（打乱 difficulty 标签，统计量取同样的 max−min of bin medians），双侧 p。
- **判决规则（写死）**：
  - **「负载平坦」**：`R ≤ 1.10` 且 `p ≥ 0.01`
  - **「存在负载斜坡」**：`R ≥ 1.25` 且 `p < 0.01` 且中位严格递增 `easy < medium < hard`
  - **否则「判不了」** —— ⛔ 不许写成结论
- **这条判据在什么输入下为假**：`R` 小时为「平坦」；`R` 大且单调时为「斜坡」；两者都不满足时它输出「判不了」。
  ⇒ 它不是恒真式（三种输出都可能）。
- **混杂与作废条件（也写死）**：若 easy/medium/hard 的 `type` 构成**不平衡**，且**按 type 分层后的 R** 与合并 R 相差 **> 0.05**，
  则**合并判决作废**，只报分层结果。理由：类型（extract 的答案比 tool_call 长）可能是强度的真因，而不是 difficulty。

### E2 · 训练程序的**真实分期**剖面

- **事实的最小单位**：一个**优化步** = 文件序里连续 16 行（末组 4 行；`grad_accum=16`，无 shuffle，`mc4_qlora_train.py:482` 逐字「顺序固定（无 shuffle）」）。
- **判据的匹配单位**：该步内 16 行的 `difficulty` 计数向量。
- **判决规则（写死）**：
  - **「分块周期化」**：每个 epoch 内 phase 转换 ≥ **6** 次，且存在**重复的块长度序列**
  - **「交错/均匀」**：转换 = 0（每步构成相同）
  - **否则「混合」**
- **什么输入下为假**：均匀语料 ⇒ 转换 0 ⇒ 输出第二种；随机打乱 ⇒ 转换极多但**无重复块长序列** ⇒「混合」。⇒ 非恒真。

### E3 · 减量（taper）与峰值快照的落点算术

- 用训练器**自己的**公式复算（⛔ 不手算）：
  `total_steps = (n*epochs)//grad_accum`、`warm = max(1,int(total_steps*warmup_ratio))`、
  `lr_at(step) = lr0*0.5*(1+cos(pi*min(1,(step-warm)/max(1,total_steps-warm))))`、
  执行的最优步数 = `ceil(n*epochs/grad_accum)`、存盘点 = `opt_step % ckpt_every == 0 且 opt_step < total_steps`。
- **判决规则（写死）**：唯一保留的 `_ckpt` 落在 `opt_step = ((total_steps-1)//ckpt_every)*ckpt_every`。
  若该步的 `lr_at / lr0 < 1%` ⇒ **「唯一保留的快照在减量尾部，不构成峰值候选」**；
  若 `≥ 5%` ⇒ **本判决作废**（说明它还在高原上）。
- **什么输入下为假**：`ckpt_every` 很小或 `total_steps` 很小 ⇒ 落在高原 ⇒ 判决作废。⇒ 非恒真。

---

> **结果段写盘时刻（`datetime.now()` 现读，与写入同一进程）：2026-11-05T00:53:57**

## 1 · 域名清单与覆盖计数（阶段 a）

### 1.1 先列名字（准则 24），再数

本仓把生命周期切成**两套互不替代的矩阵**，⛔ 数不许相减（两个分母都对）：

| 矩阵 | 结构 | `[实测]` | `[设计]` | `[空白]` | 我本轮怎么数的 |
|---|---|---:|---:|---:|---|
| `LIFECYCLE-MATRIX-MARATHON-AXES-20261104.md` | 23 面 × 8 维 = **184 格** | **108** | **13** | **63** | 本轮脚本逐格重数（§5-R0），108+13+63=184 ✅，无一行列数不符 |
| `LIFECYCLE-MATRIX-20261104.md` | 15 面 + 2 竖切，**按面** | **有 5** | — | — | `半 8` · `无 4`；面本身：**有 3 / 半 8 / 无 4** |

**按面（15 面，去竖切）**：`有` = 3（4 语料构建 · 6 推理/解码 · 7 评测/课程）· `半` = 8（1 设计 · 2 蒸馏 · 8 上下文/记忆 · 9 量化压缩 · 10 持续学习 · 12 安全护栏 · 14 版本管理 · 15 硬件拓扑）· `无` = 4（3 结构 · 5 对齐/RLHF · 11 多模态 · 13 服务化/观测）。
另两条竖切（成本/预算、复现性审计）都是 `有`。

### 1.2 逐列分布 —— 这才是本轮真正的诊断

| 马拉松维度 | `[实测]` | `[设计]` | `[空白]` |
|---|---:|---:|---:|
| 周期/阶段 | 18 | 1 | 4 |
| 负荷与强度 | 19 | 1 | 3 |
| **恢复与回滚** | **6** | 0 | **17** |
| 评估节点 | 14 | 1 | 8 |
| **峰值与交付** | **1** | 6 | **16** |
| 防过拟合/防退化 | 11 | 1 | 11 |
| 观测指标 | 19 | 2 | 2 |
| 失败模式 | 20 | 1 | 2 |

⇒ **本仓在「观测/失败模式」最满（19–20 行有读数），在「恢复/峰值」最空（17/16 行空白）**。
一句话：**生命周期研究只做了「测」，没做「周期安排」。**

### 1.3 用户点名而 23 面里**没有行**的面（这是真正的空白，⛔ 不是「不覆盖」）

我先 grep 了 23 面矩阵与三份生命周期件（准则 24），命中如下（`grep -ic`）：

| 面 | 23 面矩阵命中 | 说明 |
|---|---:|---|
| tokenizer / 词表 / vocab | **0 / 0 / 0** | 只在 `marathon-lifecycle-spec-20261101.md` 出现 1 次（在 7B tokenizer 编码的口径说明里），**没有成为一面** |
| RAG / 检索 / retrieval | 1 / 0 / 0 | 仅 1 次，且是反例讨论（「服务端缓存/检索索引刷新」），**不是面** |
| 数据许可 / 来源血统 / license | **0** | 完全没有 |
| 合成数据自我吞噬 / model collapse | **0** | 完全没有 |
| 投机解码 / KV cache / 批处理 | **0** | 完全没有（面 6 只有「预算 k」，面 8 只有「seq 长度」） |
| 越狱 / jailbreak | **0** | 面 12 只有管线白名单 |
| 差分隐私 / 隐私 / 联邦 | **0** | 完全没有 |
| 剪枝 / pruning / 混合精度 | **0** | 面 9 只有 bf16/nf4 两条 |
| 吞吐 / throughput | 1 | 只在「util 100% ≠ 核吃饱」的注里出现；本地 serving **无计时器** |

⚠ 已读过这些对象的**自述范围**（准则 19）：`marathon-lifecycle-spec-20261101.md:96` 逐字声明自己是「16 面 = /goal §五 的 15 面 + 仪器单列的『部署』」，
`:387/:504` 逐字声明「文献深度一律是**检索条目**（标题+摘要片段，**未读全文**）」。
⇒ 所以上表**不是**「他们写漏了」，而是：**23 面是按「本仓有装置」选的，不是按「生命周期完整」选的**。这本身是论文可以立住的一句话。

---

## 2 · 外部检索（阶段 b）

> 引擎：wigolo `search`，`category=papers`，**6 次调用 / 17 条查询**（另 1 次 `cache` 预检，0 命中）。
> ⚠ 上一稿写的「4 次 / 11 条」是我**没数就写**的，本行已按实际调用重数（准则 02）。
> **语义学者、dblp、openreview 三个引擎全程 breaker-open（`engine_pool.healthy=2/5`）** ⇒ 覆盖面天然偏窄，这一点写进 §8。
> 深度：**标题 + 摘要片段**（`fetch_failed: timeout`，我没读到全文）。⛔ 不用于支撑任何数量结论。

### 2.1 命中的（每条一句结论 + URL）

| # | 标题 | 一句结论 | URL |
|---|---|---|---|
| L1 | DoReMi: Optimizing Data Mixtures | 「配比」是被优化的**域权重**，不是**单次训练的负荷** | arxiv.org/abs/2305.10429 |
| L2 | Explaining Data Mixing Scaling Laws | 2026 年才有人给出混合律的理论解释 —— 混合律仍是**域级** | arxiv.org/abs/2606.08167 |
| L3 | How Does Critical Batch Size Scale in Pre-training? | **临界批大小**是最接近「强度」的既有量，但它是**优化效率**概念 | arxiv.org/abs/2410.21676 |
| L4 | Curriculum Learning for Small Code LMs | 课程学习在 LLM 上存在，但都以**数据顺序**实现，不以「负荷」实现 | arxiv.org/abs/2407.10194 |
| L5 | R³: Reverse Curriculum RL | 课程 = 由易到难的**样本重排**，仍是排序问题 | arxiv.org/abs/2402.05808 |
| L6 | FOREVER: Forgetting-Curve Memory Replay | **把遗忘曲线当作重放调度** —— 这是最接近「恢复」的一条 | arxiv.org/abs/2601.03938 |
| L7 | Revisiting Catastrophic Forgetting in LLM Tuning | 抗遗忘的度量本身在被重新审视 | doi.org/10.18653/v1/2024.findings-emnlp.249 |
| L8 | TFGN: Task-Free, Replay-Free Continual Pre-Training | 声称无重放也不遗忘 ⇒ 与 L6 方向相反，领域未定论 | arxiv.org/abs/2605.15053 |
| L9 | NLP Evaluation in trouble (contamination) | 污染的**最坏情形**是测试题进了训练 —— 对应面 22 | arxiv.org/abs/2310.18018 |
| L10 | Student Capacity Moderates KD Effectiveness | **容量差**调节蒸馏效果 —— 与「装备/体型」最贴近的一条 | arxiv.org/abs/2605.31191 |
| L11 | TeacherGRPO: Closing the Capacity Gap | 「Gap Curse」：老师越强，学生越接不住 | doi.org/10.18653/2026.findings-emnlp.261 ⚠ 标识符形态可疑（缺 `v1/`），**未核** |
| L12 | Understanding Warmup-Stable-Decay (River Valley) | **WSD 的 decay 段就是「减量期」**，且它给出机制解释 | arxiv.org/abs/2410.05192 |
| L13 | Training Dynamics of the Cooldown Stage in WSD | 专门研究 **cooldown** —— 与本文的 taper 面正面对撞 | arxiv.org/abs/2508.01483 |
| L14 | Don't stop me now: Validation Criteria & Checkpoint Selection | 选点**判据**会影响结论 —— 与本文「峰值交付」正面对撞 | arxiv.org/abs/2602.22107 |
| L15 | Practical Scaling Laws in a Data-Constrained World | 数据受限下重复 epoch 的缩放律 —— 与「3 epoch 满量重训」相关 | arxiv.org/abs/2605.09189 |
| L16 | Measuring Five-Nines Reliability in Saturated Benchmarks | **饱和基准**上仍要求高可靠 —— 与本仓老师 597/601 的天花板同题 | arxiv.org/abs/2605.11209 |
| L17 | PIXIU / InvestLM / FinEval | 金融域 LLM 的三件标准基准/指令数据 | arxiv.org/abs/2306.05443 · 2309.13064 · 2308.09975 |
| L18 | Sequential Data Poisoning in LLM Post-Training | 多阶段后训练里，**阶段顺序**本身是攻击面 | arxiv.org/abs/2606.04929 |

### 2.2 ⛔ 未检索到的 —— 这一条是本轮最重要的外部结果

- **`periodization` 作为 LLM 训练结构维度：未检索到。**
  我用 2 条查询（`periodization neural network training microcycle mesocycle`、`training load monitoring deep learning analogy sports periodization supercompensation`）
  在 `category=papers` 下打；返回的前 6 条是：GNN 训练系统对比、证据深度学习、脉冲神经网络+HMM、深度学习数学、空气污染预测、设备负载监测 —— **全部无关**。
  ⇒ ⚠ 按准则 8：这是 **「未检索到」**，⛔ **不是「不存在」**。它**不足以**证明本工作新颖，只能证明「我没找到」。
- 同时**没有检索到**：把「恢复窗口 / 超量恢复（supercompensation）」直接用于 LLM 微调的论文；把「训练负荷 = 监督 token 数 × 难度」作为二维量的论文。

---

## 4 · 红队（阶段 d）—— 6 个角色，每个 3–5 行

> 我自扮。⛔ 不是走过场；下面每条都是我认为**真能打进来**的。

### 4.1 统计

1. `difficulty` 是**位置桶**（见 §5-E1c，1200/1200 命中生成器 `:118`）⇒ 把它当随机因子做的任何检验，**零假设都建错了**。我第一版就是错的。
2. 我改用**块内置换**（在 120 行块内打乱 complexity）重跑，`r=+0.1670, p=0.00005 (N=20000)` —— 结论没变，但这说明**必须报块置换，不能报朴素置换**。朴素版 p=0.0001 只是碰巧同向。
3. `median=47` 三箱全等**太干净**，干净到可疑。拆开看才知道是 **schema 决定**（1/2/3 字段 → 31/50/73 字），三箱的 schema 构成**恰好完全平衡**（160/200/40）。⇒ 如果构成不平衡，合并数会被辛普森悖论骗。**本例没有，但判据必须带这个体检。**
4. 所有 p 值来自我自己的置换代码（机器无 scipy），seed 已写死（20261105 / 7）。**换 seed 不重跑就不算独立复现。**

### 4.2 训练

1. **「最后一步 lr=0」在数学上是真的（我读了日志 `lr=0.00e+00`），但它对权重无害**（AdamW 解耦权重衰减也乘 lr）。⇒ ⛔ 不许写成「训练坏了」。
2. 它的真代价是**读数**：那一行打印的 `loss=0.0060` 不是**交付权重**的 loss（交付权重停在 `opt_step 227`，那行是 `0.0068`）。**「日志不是结果」的又一例。**
3. `total_steps` 只用于 LR 表，不用于循环终止 ⇒ off-by-one 是**结构性的**，15/15 臂都有（我算的 exec = total+1，与日志 37 次 `228/227` 一致）。
4. 「3 epoch 满量重训」意味着**每一代都重新见一遍全部数据** ⇒ 本文说的「抗遗忘」只在**跨语料世代**成立，⛔ 不是权重级灾难性遗忘（上游件自己的口径边界）。

### 4.3 对齐

1. 面 5（RLHF）`preference_pairs = 0`。**任何**「SFT→偏好→退火」的三段式说法在本仓**没有第二段**。⛔ 不许把马拉松的三期计划写成「本仓已完成两期」。
2. 一旦引入 DPO，**老师的三票自洽性 10.49% 不一致**会直接变成偏好噪声 —— 用「多数票」造 chosen/rejected 等于**把投票噪声固化成梯度**。
3. 安全面（12）只有**管线白名单**，是建尺期离线判据（`evals/run.py:80` 自注），⛔ 不是运行期准入。⇒ 「每次工具调用一次准入」这句在论文里只能写成**设计意图**。

### 4.4 安全 / 可复现

1. 「逐字节可复现」的 n=1 对（`534910a9…`）作用域是**单 seed / 单机 / NF4 / 无 shuffle**。换 batch 组成就没了 —— 而我刚证明 **epoch 间 batch 组成会漂 12 行**（2412 mod 16 = 12）。
2. 构建闸曾是**退出码反转**（坏放行、好阻断），且自检 4/4 全绿。⇒ 本仓的「闸绿」不能当证据用，只能当**线索**。
3. `_ckpt` 单槽滚动 ⇒ 历史 14 臂的 per-checkpoint 评测**已不可能**（权重不在盘上）。⛔ 不许把「没做」写成「做了没差别」。

### 4.5 部署

1. 面 13 的 `llm_calls` 有 10391 行，但那是**生产 DeepSeek 调用**，⛔ 不是本地 7B 的 serving。代理量对象不同。
2. spec `:1345` 有一个 94.6 tok/s 的读数，但那是**一次性测量**，不是生产者。⇒ 「有吞吐」这句要限定成「有一个读数，没有计时器」。
3. 本地 7B 无 batch、无 KV cache 复用（seq=1024 占 132/134）⇒ **任何「部署成本」结论都不可外推到生产**。

### 4.6 金融域

1. 老师缺口已被归因为**数据版本**（920 新码 10.45% vs 对照 94.37%），⛔ 不是能力。任何「学生超过老师」必须先在 P9 对照上不自相矛盾。
2. 本题面是**结构化抽取 + 数值计算**，不是金融推理。⛔ 不许写成「金融能力」。
3. `*ST` / 新上市 / 改号（920 重编号）是**移动目标**：354 已经从 356 剔过 2 次。任何以「今天的代码表」为分母的比率都会**随时间漂**。
4. 时序数据不可随机划分 ⇒ purge/embargo 必须写进预注册，否则「留出 25%」是自欺。

---

> **执行段写盘时刻：2026-11-05T00:54:44**（`datetime.now()` 现读，与写入同一进程）

## 5 · 本窗口实际跑掉的实验（阶段 e）—— 原样输出

> 全部 **stdlib-only · 零 GPU · 零 API · 只读**，用 `python -I -X utf8 -` 从 stdin 跑（⛔ 不落脚本文件 ⇒ 不会污染它自己扫描的目录，准则 31）。
> 机器无 `scipy`（`ModuleNotFoundError`），置换检验是自写的，seed 写死。

### R0 · 两套矩阵的逐格重数（不沿用文档自报的数）

```
rows: 23  col-mismatch rows: []
TOTAL: {{'实测': 108, '设计': 13, '空白': 63}} sum 184
周期 实测 18 设计  1 空白  4 | 负荷 实测 19 设计  1 空白  3
恢复 实测  6 设计  0 空白 17 | 评估 实测 14 设计  1 空白  8
峰值 实测  1 设计  6 空白 16 | 防过拟合 实测 11 设计 1 空白 11
观测 实测 19 设计  2 空白  2 | 失败 实测 20 设计  1 空白  2
```

### E1 · 强度计量与难度梯度（预注册判决）

```
E1  INTENSITY (supervised target chars)  corpus=v7exp_mixed  n=2412
  overall chars: min=17 p10=31 median=52 p90=74 max=174 mean=52.73 sum=127181
  --- by type ---
    extract    n=1327  median= 49  min= 27 max= 75
    tool_call  n= 921  median= 61  min= 17 max=109
    classify   n= 118  median= 46  min= 40 max= 56
    format     n=  46  median= 87  min= 76 max=174
  --- by difficulty (non-null only) ---
    easy    n= 400 median= 46 mean=44.66 min=27 max=74
    medium  n= 400 median= 46 mean=44.75 min=29 max=75
    hard    n= 400 median= 46 mean=44.79 min=27 max=75
    bin medians: {{'easy': 47.0, 'medium': 47.0, 'hard': 47.0}}  R=max/min=1.0000
  --- type x difficulty ---
    easy    {{'extract': 400}} / medium {{'extract': 400}} / hard {{'extract': 400}}
  permutation: obs max-min median = 0.000   p = 1.0000  (N=10000, seed=20261105)
  --- stratified by type ---
    extract  medians e/m/h=[47, 47, 47]  R=1.0000
  VERDICT E1: 负载平坦（无负载调制） (R=1.0000, p=1.0000, monotone=False)
  VOID-CHECK: type-composition unbalanced=False  max|R_strat - R_pooled| = 0.0000
```

⇒ 按预注册规则：**输出「负载平坦」**。混杂体检通过（类型构成完全平衡，分层 R 与合并 R 相差 0.0000）。

### E1b · 难度标签 vs **实测** complexity，以及「强度由什么决定」

```
E1b  difficulty vs MEASURED complexity (non-null, n=1200)
  easy    n=400 mean=8.588  median= 7.0 p90=16 max=26
  medium  n=400 mean=10.240 median= 7.5 p90=23 max=36
  hard    n=400 mean=12.137 median= 7.5 p90=29 max=46
  point-biserial r(difficulty_ordinal, complexity) = +0.1670
  permutation two-sided p = 0.0001 (N=10000 seed=7)          <- 朴素置换，见下
  BLOCK-permutation r = +0.1670  p = 0.00005 (N=20000, 在 120 行块内打乱)   <- 正确零假设
```

**强度到底由什么决定（本轮新增）**：

```
inner answer-field count by difficulty:
  easy   {{1: 160, 2: 200, 3: 40}}
  medium {{1: 160, 2: 200, 3: 40}}
  hard   {{1: 160, 2: 200, 3: 40}}      <- 三箱的 schema 构成**逐格相同**

supervised chars by (difficulty, n_fields):
  easy   nf=1 median=31.0 | nf=2 median=50.0 | nf=3 median=73.0
  medium nf=1 median=31.0 | nf=2 median=50.0 | nf=3 median=74.0
  hard   nf=1 median=31.0 | nf=2 median=50.0 | nf=3 median=74.0
```

⭐ **监督长度是「答案 schema」的纯函数（1/2/3 字段 → 31/50/73 字符），在三个难度箱里逐层相同。**
而 complexity 在**层内**仍然上升：

```
complexity by (difficulty, n_fields):
  nf=1  easy 9.61 | medium 12.10 | hard 15.22
  nf=2  easy 6.62 | medium  6.80 | hard  6.80     <- 这一层**根本没有难度阶梯**
  nf=3  easy 14.35| medium 20.00 | hard 26.50
```

### E1c · 标签的来源（准则 19：读对象自己声明的规矩）

生成器 `_s116_compute_corpus_20261102.py:118` 逐字：

```python
r["difficulty"] = ("easy", "medium", "hard")[min(2, k * 3 // len(items))]
```

本轮复核：**1200/1200 行**都满足 `difficulty == ("easy","medium","hard")[(idx-1212) % 120 // 40]`。
⇒ **`difficulty` 是「120 行块内的位置三等分」，不是任何被测量的难度量。** 它对 complexity 的相关（r=+0.167）来自生成器碰巧按复杂度排序，⛔ 不是它测了复杂度。

### E2 · 训练程序的**真实分期**剖面（预注册判决）

```
E2  real periodization profile (v7exp, 2412 rows x 3 ep, grad_accum=16, no shuffle)
  executed opt steps = 453 (total_steps formula = 452)
  phase transitions over the whole run = 170
    epoch 0: 151 steps, 61 transitions
    epoch 1: 151 steps, 46 transitions
    epoch 2: 151 steps, 61 transitions
  distinct step-compositions = 19 ; first 8 runs (len): [75, 1, 2, 1, 1, 1, 2, 1]
  n steps entirely NONE (v6 rows) = 225 ; entirely compute = 151
  NULL (shuffled rows): transitions = 449, distinct compositions = 181
```

⇒ 按预注册规则：**输出「分块周期化」**（每 epoch 转换 >=6 成立，且块长序列重复成立），
但**必须同时报**：它与**随机打乱**的距离是 170 vs 449 —— 也就是说它**确有块结构，但只有随机的 38%**。
⚠ 三个 epoch 的转换数不同（61/46/61）**不是**调度造成的：`2412 mod 16 = 12` ⇒ epoch 边界不落在 **step 网格上**，
同一条数据在不同 epoch 里被**装进不同的 batch**。这是本轮新发现的一条结构事实。

### E3 · 减量（taper）与保留快照的落点算术

```
  arm                            n steps  exec  save   lr%  saves  verdict
  arms_aa_20261026            1212   227   228   220  0.25     11  taper尾(<1%)
  arms_d1_20261027            2062   386   387   380  0.06     19  taper尾(<1%)
  arms_v7exp_20261102         2412   452   453   440  0.18     22  taper尾(<1%)
  arms_v7full_20261102        2772   519   520   500  0.35     25  taper尾(<1%)
  ...（其余 11 臂同形：exec = total+1，lr% 在 0.06-0.35 之间）

  last executed opt step uses lr_at(total_steps) = 0.000000e+00  (i.e. 0.0000% of peak)
```

**15/15 臂**：唯一保留的 `_ckpt` 落在 **0.06%–0.35% 的峰值学习率**上 ⇒ 预注册判决 **「唯一保留的快照在减量尾部，不构成峰值候选」**（未触发 >=5% 的作废条）。

**负控（准则 10）：拿真实日志验一遍「闸会不会红」**：

```
$ grep -nE "opt_step (227|228)/227" logs/tmp/_mc4/arms_v6_20261030/s20261019/train.log | tail -3
250:  ep2 opt_step 227/227 loss=0.0068 lr=5.05e-09 t=15575s
251:  ep2 opt_step 228/227 loss=0.0060 lr=0.00e+00 t=15595s
$ grep -rhoE "opt_step (227|228|452|453)/(227|452)" ... | sort | uniq -c
     37 opt_step 227/227     37 opt_step 228/227
      1 opt_step 452/452      1 opt_step 453/452
```

⭐ 这**同时**证实三件事：
1. `opt_step 228/227` —— **执行步数 = 调度步数 + 1**，硬编码在循环终止条件里（`:490`），不是偶发。
2. 那一步 `lr=0.00e+00` ⇒ **不改变任何权重**（AdamW 解耦权重衰减也乘 lr）⇒ ⛔ 不是「训练坏了」。
3. 但它打印的 `loss=0.0060` **低于**真正最后一步的 `0.0068` ⇒ **日志里那个「最终 loss」不是交付权重的 loss**。这是「日志不是结果」的又一例。

### E4 · `_ckpt` 保留数的负控

```
arms_v6_20261030          total=2 ckpt=1 final=1  dirs=['s20261019\_ckpt']
arms_v9dose_n200_20261103 total=1 ckpt=1 final=0
...（共 16 个臂有 adapter：15 个 = 1 份 _ckpt + 1 份 final；1 个（v9dose_n200）只有 _ckpt，没有 final）
```

⇒ 「22 次写盘只剩 1 份」**在本轮独立复核**（不是转述）：v7exp `saves_ok=22` 对上盘上 **1** 份 `_ckpt`。
⇒ 且**每臂的 `_ckpt` 数恒为 1**，16/16 —— 没有一条臂保留了两份以上。

---

## 6 · 可发表级的候选贡献点（3 条）

### C1 · **课程与负荷在本装置里是正交的 —— 而且是可证伪地正交**

一句话说清「新在哪」：**以往把 curriculum 当「样本排序」问题（L4/L5），本文把「负荷」（监督 token 数）单独量出来，证明它在难度阶梯上恒定（三箱中位 47 字符，R=1.0000，p=1.0）**，
并且**监督长度是输出 schema 的纯函数**（1/2/3 字段 → 31/50/73 字符，层内逐层相同）。
⇒ 结论不是「课程没效果」，而是**「训练负荷在这套表示里根本不可调制」** —— 要加负荷只能改 schema，而 schema 由评测契约冻结。
这条把「无周期化」从一个**设计批评**升级成一个**表示层的不可能性**，且给出 falsifier（见 E1 的作废条）。

### C2 · **峰值选择在当前保留策略下是算术上不可用的，不只是没做**

一句话：**15/15 臂的唯一保留快照都落在峰值 LR 的 0.06%–0.35%**，而**执行步数恒比调度步数多 1 且那一步 lr=0**。
⇒ 与 L14（`2602.22107`，研究「选点判据」）相比，本文指出一个**更前置**的问题：**你连候选集都没有**（22 次写盘 → 1 份留存，且那 1 份在 taper 尾部）。
现有工作假设「有多个 checkpoint 可选」，本装置**不满足这个前提**。这是一条可复现、可审计的**仪器结论**。

### C3 · **「真实的周期化剖面」是文件拼接顺序的副产品**

一句话：v7exp 的 453 步里有 **170 次批组成切换**（随机打乱是 449 次）、**19 种不同批组成**，
且**epoch 之间批组成漂移 12 行**（`2412 mod 16 = 12`）—— 同一道题在 3 个 epoch 里被装进**不同的 batch**。
⇒ 「课程」在这条管线里的实际形态是 **easy40→medium40→hard40 的 120 行微周期重复 10 次**，
**没有任何阶段切换点、退出条件或负荷调制**，而训练器对 `difficulty` **零消费**。
这把「没有周期化」从一句断言变成了**一张可复现的剖面图**。

> ⚠ 三条都建立在**单一语料 + 单一装置**上。⛔ 不可外推为「LLM 训练都没有周期化」。这是本文的 scope，写在 limitation 里。

---

## 7 · 需要 GPU 的项与排队建议

> ⛔ 本轮**没有起任何 GPU 作业**（满载）。下面只写建议，⛔ 未执行。

| 优先级 | 实验 | 何时 | 为什么排这里 |
|---|---|---|---|
| **P1** | 评测 `aa_step080_ep1`（跑到 35.24% 时的那份快照）在 **532 题微尺**上 | r11 结束后**第一个** | **约 13.3 min、只评测不训练、权重已在盘**；它把「35% 处已拿到最终值的多少」变成曲线上的第一个点 -- 这是全表最系统空白（恢复 17/23、峰值 16/23）的**最便宜的一刀** |
| **P2** | 把盘上 **9 个中途 step 值**逐点评完（约 9x13.3 ≈ 2.0 h） | P1 之后 | 先把「峰值是否存在」变成一条曲线；⚠ **必须先按 corpus/seed 分组**，⛔ 不许把不同臂的点连成一条线 |
| **P3** | `exam_v5` 学生侧种子地板 **δ(D)**（真新 draw = `_r2`/`_n3` 两个，⛔ `r1` 是同 seed 对照） | 与 P1 并行（都要卡） | **在此之前不许用任何 +pp 谈「能力」**；这是所有增益句的分母前置 |
| **P4** | DPO **10 步冒烟** | 最后，且单独占卡 | 8 GB 上 NF4 7B 做 DPO 可能起不来（ref model 不能常驻）⇒ 先测显存，⛔ 别直接开正式臂 |

**共同理由**：P1–P3 都是**只评测**，不改权重、不产新臂 ⇒ **不会污染主判面**（若在开发池上做）。P4 是唯一会训练的一项，风险最高，排最后。

---

## 8 · 未核清单（⛔ 不把「判不了」写成结论）

| # | 判不了的是什么 | 我做到哪一步 | 缺什么 |
|---|---|---|---|
| U1 | **外部文献的全文** | 6 次 `search` 调用、17 条查询（已按实际调用重数），**全部 `fetch_failed: timeout`** | 只拿到标题+摘要片段 ⇒ ⛔ 不能支撑任何数量结论（与 spec `:387` 同一档深度） |
| U2 | **检索的完备性** | semantic-scholar / dblp / openreview **全程 breaker-open**，`healthy=2/5` | 三引擎未参与 ⇒ 「未检索到」的作用域只是 **arxiv + openalex** |
| U3 | L11 的 DOI 形态 | `10.18653/2026.findings-emnlp.261` 缺 `v1/`（对照 L7 的标准形态） | 可能是我检索层的转写问题，**未核** |
| U4 | 「difficulty 按复杂度排序」的**原因** | 我只验了 `:118` 与 1200/1200 的位置命中 | 没有读生成器全文件确认 `items` 的排序依据 ⇒ ⛔ 不写成「故意按复杂度排」 |
| U5 | E3 的「70.6 s/步」 | 本轮**没有计时**，只在 §7 用上游 `†` 数做量级参考 | 一次真实墙钟 |
| U6 | `_ckpt` 的**内容** | 只数了文件（16 臂各 1 份） | 没算 sha、没比对它与最终件是否不同（上游 `FINDING-CHECKPOINT...` 算过，本轮未复算） |
| U7 | GPU 占用 | ⛔ 本轮没跑 `nvidia-smi` | 「满载」是任务背景 + 上游件的前提，**未当场核实** |
| U8 | 置换检验的**多重比较** | 本轮跑了 E1 / E1b(朴素) / E1b(块) / E2 四组 | ⛔ 没做 Holm 校正；E1 的 p=1.0 与 E1b 的 p=5e-5 都在**各自预注册判据**下读，不作族错误率声明 |

---

## 9 · 一句话给下一轮

**别再加面了 —— 先花 13 分钟把「35% 处的快照值多少」评出来。**
本轮的三个结果（负荷不可调制 · 峰值算术上不可选 · 周期化是拼接副产品）都指向同一件事：
**这条管线缺少的不是「更多语料」，是「时间轴上的取点」。**
