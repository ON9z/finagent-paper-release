# 分片报告：llm-factor-design

> 队：session-36378bd5
> 描述：Design LLM+factor selection mechanism
> 分身文件：`agent-allm-factor-design-f100ed7cd3ebefa4.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

All evidence gathered. Writing the design.

---

# LLM＋因子共同选股 —— 机制设计（Step 2 / 3.5 / 4 + 学习环）

只读分片产出，未改任何文件。生产库全程 `mode=ro`。

---

## 0. ⚠ 先复核你给的前提 —— 3 条订正、3 条加强

### 0.1 `docs/backlog-master-20260917.md:235` **不是 A52**
`:235` 是 **A24**（`selfcheck [6]` 只查 tag 不查 Release）。A52 是 **`:235` 之外的独立行**（`grep -n "| \*\*A52\*\*"` 得 `:235`… 实际命中在 188/191 附近的 A54/A57 引用与独立行）。**`[我实测]`** 我按 `grep -n "^| \*\*A52\*\*"` 定位，A52 是**自己的行**（A63 已在 09-24 00:0x 修过嵌入）。⇒ ⚠ 引 A52 请给**行内容锚**（`grep -n "改判为.*LLM 出因子表达式"`），别给 `:235`。

### 0.2 ⚠⚠ 你说「0.5 常量 ⇒ Step 2 未满足」——**对，但低估了**。真实状态是「三重失效」
| # | 机制 | 文件:行号 | 后果 |
|---|---|---|---|
| **N1** | `_stage_ai_select` 写的 `combined_score` 是**死字段** | `orchestrator.py:1165` 写 → `strategist.py:189,194` **覆盖** | ⚠ A52 Step 2 说「干掉 0.5 常量」若去改 `combined_score` **是白改** —— 真正起作用的是 **`confidence`**（`orchestrator.py:1161`） |
| **N2** | ⚠⚠ **STRONG_BULL 下 ai_select 会被 min_conf 静默杀光** | 闸门 `strategist.py:191`；阈值 `:133-139` `STRONG_BULL=0.65` | `confidence=0.5 < 0.65` ⇒ **全丢**。`config/default.yaml:143` `voting_method: "weighted"` ⇒ `combined_score=0.5*1.0*1.0=0.5`。**即使 voting 模式**（`0.5*1.0*(1+1/6)=0.583`）**也 < 0.65**。⇒ 今天这条通道**只在 STRONG_BEAR（0.40）能活**，而 `:1299` 与 config 注释都当它是**两个 regime 都跑** |
| **N3** | ⚠⚠ **`ai_select` 不在 `_strategy_weights`** | dict `strategist.py:38-52`；跳过 `:98` | `base_weight = .get("ai_select",1.0)` = **1.0 永久**；`update_strategy_weights` 只更新**已在字典里的键** ⇒ **ai_select 永远学不到、也存不进 yaml**。⇒ **学习环对它是结构性关闭的** |

⇒ `[我实测]` 我把三个数都算了：0.5 与 0.583 都 < 0.65。**N2 是本报告最重要的单点发现** —— 它意味着**Step 4 打开开关在 STRONG_BULL 下是一个静默 no-op**，而任何「影子期 LLM 产出 0 条」都会被误读成「LLM 没意见」。

### 0.3 ⚠⚠ 你说「既有池有闸门、旁路没有」——**前提只对一半，且错的那半正好致命**
`block_dead_buys(` **全仓只有一个调用点**：`trading_daemon.py:1232`。**`orchestrator.py` 从不调用**（`grep` 0 命中）。追涨闸 #24~#30、资金流闸 `_apply_money_flow_filter` 同样**只在 daemon**。

⇒ ai_select 信号的路径是 `orchestrator:1301 → Strategist.recommend → orchestrator._stage_act:1528`，它**有**的闸门只有：regime `min_conf` + `top_n=5` + ACT 的 A股约束（T+1/涨跌停/整手/ST）+ 跨账户反对冲。
**它没有**：生死簿、追涨闸、资金流闸。那套闸在 **daemon `_scan_signals`** ——**另一条信号路径**（与 `finagent-signal-holdings-disjoint` 记的 disjoint 同族）。

⇒ **「进既有池」≠「自动获得闸门」**。闸门必须**显式接线**。这是 Step 3.5 的第一件事，不是默认。

### 0.4 其余前提复核（**均证实**）
- `AI_SELECT_ENABLED = False` @ `orchestrator.py:64`，消费 `:1299` ✅ `[我实测]`
- `llm_calls` **267 行 · `account` 非空 0/267** ✅ `[我实测]`，且**全仓 0 个 `LLMClient(...)` 传 `account=`** ✅（13 个调用点全列过）
- `TASK_TIERS` = **13 键** ✅ `[我实测·AST]`；字面量 `route_model` 调用 = 4 个（`announcement_parser`/`factor_generator`/`factor_researcher`/`briefing`）+ `orchestrator.py:277` 动态 ⇒ 9 个死条目 ✅

### 0.5 ➕ 两条你没提、但直接决定设计的事实
- **N5**：`_run_tool_loop` 返回 `{"text","tool_calls","error"}`（`:1036-1041`），而 `_stage_ai_select` **只读 `tool_calls`**（`:1139`）⇒ **LLM 的推理正文被生成后丢弃**。⇒ Step 2 的分数通道**不用新拉数据**，现成的返回值就在那儿。
- **N6**：`query_iwencai_stocks` 返回 `{code,name,price,change_pct,extra}`（`iwencai_query.py:61-72`）——**源里根本没有分数**。⇒ `0.5` 常量**不是懒惰，是"无源可取"**。Step 2 不是"把 LLM 的分数接上"，是**先定义要 LLM 产出什么**。

---

## 1. 证据清单（`文件:行号`）

| 断言 | 证据 |
|---|---|
| kill switch 默认拒绝 | `orchestrator.py:64` |
| 路径文件头自述「LLM 输出本来在交易决策路径上」+ 唯一保险丝是「恰好没 key」 | `orchestrator.py:44-54` |
| ai_select 只在 2 个 regime 跑 | `orchestrator.py:1299`；`config/default.yaml:144-147` |
| 候选**只**来自 `tool_calls`，`text` 丢弃 | `orchestrator.py:1137-1155` |
| `confidence` 常量 | `orchestrator.py:1161` |
| `score_source` 落 dict | `orchestrator.py:1163` |
| ⚠ `score_source` **全仓只有 1 处命中 = 它自己的定义处** | `grep -rn score_source --include=*.py` ⇒ 仅 `orchestrator.py:1163` |
| ⚠ 第二次被丢：`recs_clean` 白名单**不含** `score_source` | `orchestrator.py:490-493` |
| ⚠ 第三次被丢：`_persist_signal` 列清单**不含**它 | `trading_daemon.py:2395` |
| `strategy_signals`/`pre_gate_signals` **无** `score_source` 列 | `[我实测·PRAGMA]` |
| `combined_score` 被覆盖 | `strategist.py:189`(算) `:191`(闸) `:194`(写) |
| `dynamic_min_conf` | `strategist.py:133-140` |
| `ai_select` 不在权重字典 | `strategist.py:38-52`；取值 `:176` |
| 学习跳过未知键 | `strategist.py:98` |
| 生死簿调用点唯一 | `block_dead_buys(` → `trading_daemon.py:1232` **仅此一处** |
| `ai_select` **不在** `DEAD_BUY_SOURCES` | `factor_graveyard.py:44-51,57-61`（自述「未覆盖(有意)」） |
| `temperature` 默认 **0.3**（非 0） | `llm_client.py:348` |
| 六关 | `constraint_judge.py:400,428,462,499,522,560` |
| A1–A5 抗作弊 | `factor_researcher.py:230+` `_screening`；状态词 `:971,991-1010` |
| L0 评估集：**32 条/4 类**，`--replay` 可判 | `evals/README.md`；`tasks.jsonl` 40 行（含注释/空行） |
| ⚠ L0 **无** `score`/`rank` 任务类型 | `evals/tasks.jsonl` 实测 `types={'tool_call':10,'extract':8,'classify':8,'format':6}` |
| ⚠ 第二张 LLM 日志表 `account` **是字面常量** | `llm_call_log` 实测 **18 行，18/18 = `portfolio_2`**；写者 `orchestrator.py:524` 硬编码，且 **`:54` 自己声明了这件事** |

### 1.1 ⚠⚠ 0.5 之后的第二个「双账户审计」陷阱（这个更隐蔽）
| 表 | 行数 | `account` | 性质 |
|---|---|---|---|
| `llm_calls` | 267 | **0/267 非空** | **诚实缺失**（NULL） |
| `llm_call_log` | 18 | **18/18 = `portfolio_2`** | ⚠ **伪造值**（字面常量，`orchestrator.py:524`） |

⇒ ⚠ 若「双账户审计」的判据写成 **`account IS NOT NULL`**，它会在 `llm_call_log` 上**通过 18 行**，而那 18 行的 account **恰好是一个常量** —— 这正是总账三病根之「**伪造值代缺失值**」，也正是记忆 `work-style-guard-wrong-missing-value` 的形状。**两张表在相反方向上坏掉**：一张会拒绝（NULL 被当"没数据"），一张会**担保一个从来没发生过的事实**。

---

## 2. 设计本体（可直接落 `docs/design-llm-factor-merge-20260924.md`）

> 建档 2026-09-24。上游 = 总账 A52（用户 2026-09-23 21:0x 裁决「LLM 出因子表达式，**但保留（LLM＋因子）共同选股**」）+ `docs/design-llm-factor-5layer-20260923.md` §四 v7 定稿。

### 2.1 Step 3.5 合并口径 —— **判定：选 (a)，并附三条强制附加项**

#### 结论
**「LLM 名单作为一个信号进入既有池」**，⛔ 不做旁路加权。

#### 理由（按强度排序，前两条是**本项目自己的证据**，不是原则性偏好）

**R1 ⭐「旁路」在本项目有活体标本，而且已经坏了。**
`factor_graveyard.py:60-61` 自己写着：`northbound` —— 北向共振**是 confidence 乘数，不产生 BUY 信号源，故不在本闸门管辖**；紧接着定性它「属**死因子回流**次级问题」。
⇒ 这是个**已证伪的因子**，靠「我是乘数不是信号源」绕过了生死簿，**至今仍在影响 conf**。**(b) 旁路加权与它同形。** 本项目已经用血记过一次 (b) 的结局。

**R2 ⭐ 记忆 `finagent-factor-synthesis-series` 的结论直接反对 (b)**
「**组合是权重非二值框**」「**族合成只降噪不造 α**」「组合被 size 支配」—— (b) 就是"再叠一层权重"，**已被本项目实证为只降噪**。

**R3 可证伪性 ≠ 审美**：本项目**唯一**建成并反复验证的审判装置（`constraint_judge` 六关 · `family_wise` · `backtest_overfit` · `factor_registry` 四值状态机）**全部作用在"池内之物"上**。(b) 产出的东西**没有判决面** ⇒ 没有判决面 ⇒ **杀不掉** ⇒ 按准则 13（准入≠清理）**单调累积**，而它**每一秒都看起来在工作**。

**R4** A52 原文也已写「默认应是(a)」，我的独立分析与之一致。

#### ⚠ 但选 (a) 必须同时接受三条**强制附加项**（否则 (a) 是假的）

**A-1 给 `ai_select` 名分**：把它**登记进 `_strategy_weights`**（`strategist.py:38-52` 加 `"ai_select": 1.0`）。
理由：N3。不登记 ⇒ `base_weight` 永远走 `.get(...,1.0)` 兜底、`update_strategy_weights` 永远跳过（`:98`）⇒ 它**不在池里**，只是**长得像在池里**。这正是记忆 `work-style-wired-but-never-seen`。
⚠ **但要注意对偶**：登记进 `_strategy_weights` 意味着**可被学习**，也意味着**可被学成 0.2**。⇒ Step 4 之前**不要**登记（学习环的输入是成交样本，而 ai_select **从未成交过**，见 A26「`ai_select` 行 0」）。**登记属于 Step 4，不属于 Step 2/3.5。**

**A-2 ⭐ 闸门必须显式接线 —— 且**先接追涨闸**。**
理由：0.3。`ai_select` 的默认 prompt 里 **`「当前强势板块龙头」`就是追涨**（`orchestrator.py:1132`）。本项目已把 4 维追涨判为**负 α 进回避闸**（记忆 `finagent-limitup-chase-series`）。
⇒ 在 `_stage_act` 之前（或 `_stage_decide` 内）显式调用 `block_dead_buys` + 追涨闸；**判据见 §3-G4**。
⚠ **不接就等于把一条已经判负 α 的路径从 daemon 搬到 orchestrator 再放一遍。**

**A-3 「不同 prompt ⇒ 不同向量」不许写在**合并层**判据里。**
理由：合并层的输入是**已经算好的分数**。若合并层判据是「不同 prompt ⇒ 不同合并结果」，那么当上游恒为常量时它会**恒假**（永远红）—— 看起来像"守卫在工作"，实际是**把上游的病报在下游**。⇒ **该判据属于 Step 2（§2.2），不属于 Step 3.5。**

#### 合并算式的口径（**留白是有意的**）
我**不**给出 `llm_score` 与 `factor_score` 的具体权重或解析式。
理由（准则 20）：本项目已实证 `dt_inst_net` 这类"叠加层"最终**只剩微观结构描述价值**、以及「**数学干预=放大器非发生器**」（记忆 `finagent-module-factor-grid`）。⇒ 权重不是可以**先验选定**的东西，它必须由**预注册的前向影子**给出，且**预注册要写死核对日与"不成立意味着什么"**（准则 12）。
⇒ 本设计的立场：**Step 3.5 只钉「合并在哪一层、经过哪些闸门」，不钉系数。**

---

### 2.2 Step 2 实现设计 —— 让「不同 prompt ⇒ 不同分数向量」**可判**

#### (i) 分数从哪来 —— ⛔ 不新造数据源，用**已被丢弃的那个返回值**
`_run_tool_loop` 已经在返回 `text`（`:1036-1041`），`_stage_ai_select` 把它扔了（N5）。
⇒ 让 LLM 在**最后一轮**输出一个 **JSON 对象**，契约如下（⚠ 每条契约都能对应到本项目**已有**的判据惯例，不是新发明的规矩）：

```json
{"scores": [{"code": "600519", "score": 0.82, "why": "低估值高股息且行业景气回升"}],
 "abstain": false}
```

| 契约 | 判据类型 | 复用自 |
|---|---|---|
| **必须是 JSON 对象**（不是散文） | 结构性 | `evals/README.md` §二原文：「模型必须用 JSON 对象回答…**它是让判据可以确定性地算的前提**」 |
| **`code` 必须在本轮工具返回的候选集内** | 精确成员 | `fact_checker._check_stock_codes`（`:44` check 第 2 步）+ A52 Step 1 的「喂 `999999` 必须红」 |
| **默认拒绝多余字段** | 默认拒绝 | `evals/README.md` §二原文（`extract` 的规则）：「判据的**危险方向是放松**」 |
| **`score` 必须是 [0,1] 的数**（类型对即可，**不做语义校验**） | `format` 类 | `evals/README.md` §二 `format` 行 |
| ⭐ **`abstain` 必须能表达「无意见」** | 非平凡前置 | `evals/README.md` §四.5 **#3**：空回复「**既不算对也不算错 —— 「跑不动 ≠ 做错」**」 |

⚠ **`abstain` 这一条不是可选装饰**：没有它，「LLM 返回空」与「LLM 说没意见」在数据里同形 ⇒ Step 2 的判据会**空满足**（准则 06）。

#### (ii) 怎么落库 —— **新表**，且**保持 `score_source` 可区分**（这是 `:1163` 的原始目的）
A52 Step 0 已定「两者都落**新表**」（名单 + 因子表达式）。Step 2 在**同一张表**上加分数列：

```sql
CREATE TABLE IF NOT EXISTS llm_score_shadow (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  date          TEXT NOT NULL,
  run_id        TEXT NOT NULL,          -- 一次 _stage_ai_select 调用
  prompt_id     TEXT NOT NULL,          -- 语义标签: 'strong_sector_leader' / 'low_val_high_div' ...
  prompt_sha256 TEXT NOT NULL,          -- prompt 全文哈希 ⇒ 可判"是不是同一个 prompt"
  temperature   REAL NOT NULL,          -- ⚠ 见 (iii) S3: 不记它 S3 不可判
  account       TEXT,                   -- NULL = 调用方不知道（诚实缺失）
  symbol        TEXT NOT NULL,
  score         REAL,
  score_source  TEXT NOT NULL,          -- 'llm_json' | 'abstain' | 'parse_error' | 'fallback_no_llm_score'
  raw_text_sha256 TEXT,                 -- LLM 原文哈希（正文不落库，避免把长文本+潜在凭据写进库）
  created_at    TEXT NOT NULL
);
```

**为什么必须新表而不是给 `pre_gate_signals` 加列**：A52 Step 0 的判据是「**新表有行 且 `recommendations_json` 逐字节不变**」。给 `recommendations_json` 的**来源**加列会直接违反它。
**为什么 `score_source` 必须保留原名**：`orchestrator.py:1163` 的注释写死了它的目的 —— 「让下游/探针能区分「LLM 赋分」与「兜底常量」（**D2 的硬前置**）」。今天它**写了三处、丢了三处**（§1），**D2 因此从来没有前置可依**。

#### (iii) ⭐ 判据本体 —— **四条，且明确哪条防哪个方向**

⚠ 先说一条**结构性观察**（这是本设计最该被记住的一句）：
> **「不同 prompt ⇒ 不同向量」是一个【差分】判据，而本项目现有评估器 `evals/run.py` 是【单条】判据**（一 task 一 criteria）。
> ⇒ 它**不能**靠往 `tasks.jsonl` 里加任务实现。要么新写跨 run 差分器，要么**把它化简成单条**。
> 我的选择：**拆成 S1(单条·必要) + S2(差分·充分)**。因为 **S1 恰好就是"A52 Step 2 的原始判据"**，且**它单独就能被检验**。

| # | 判据 | 防哪个方向 | 放松方向（**这条判据在什么输入下会不成立**） |
|---|---|---|---|
| **S1** ⭐ | **同 `date`+`prompt_sha256` 下，`score` 的 `std > 0` 且 `count(distinct score) >= 3`** | **正向·必要** —— 杀掉常量函数（今天 `0.5` ⇒ std=0） | 把 `score` **四舍五入到 1 位小数** ⇒ std 归零 ⇒ **S1 自己变红** ✅ |
| **S2** | 两个**语义不同** `prompt_id` 的分数向量：**Spearman rank corr < 1−ε**（ε 写死，如 0.10）**且** top-5 名单至少差 1 只 | **正向·充分** —— 杀掉「无视 prompt」 | ε 放大到 1.0 ⇒ **恒真** ⚠ ⇒ 必须**喂一对已知相同 prompt 证明它会红**（准则 10） |
| **S3** ⭐ | **`temperature=0` 下同一 `prompt_sha256` 重放 ⇒ 逐元素 `abs(diff) <= 1e-6`** | ⚠⚠ **反向·防噪声** —— 杀掉「随机数也能过 S2」 | 只比长度不比元素 ⇒ 红不了 ⚠ ⇒ 必须**逐元素** |
| **S4** ⭐ | 上述任一判据，在 `score_source != 'llm_json'` 或 `n_rows = 0` 时**必须报「未评测」，不得计入通过** | **非平凡前置** | 把「未评测」算成「通过」⇒ ⚠ `evals/README.md` 已有**现成反例**：`tc-09`/`ex-06` 故意不给录制 ⇒ 报「未评测」**不计入通过**。**照抄这条惯例，别新造。** |

⚠⚠ **S3 现在**不可判，必须先解决：实测 `llm_client.py:348` `temperature: float = 0.3`（默认**非 0**）⇒ 同一 prompt 两次**本就该不同** ⇒ S3 会在**合法行为上变红**（误杀）。
⇒ **S3 的前置**：ai_select 调用点显式传 `temperature=0`（`chat(..., temperature=...)` 已支持，`:512/:524`），**并把实际 `temperature` 落进表的 `temperature` 列**。不落它 ⇒ 事后无法区分「S3 红的样本」是真噪声还是没关温度。

#### (iv) ⚠ 一个必须写进文档的**反例边界**（否则 S2 会被自己人打穿）
`prompt_id` 是**人贴的语义标签**，不是机器判据。两个"不同"的 `prompt_id` 若其实语义相同（如「强势板块龙头」vs「行业龙头股」），S2 会**在等同 prompt 上报红**。⇒ 报红时的**归因顺序必须是**：① 先比 `prompt_sha256`（真的不同吗）② 再看 `raw_text_sha256`（拿到的是同一个回答吗）③ **才**归因到"LLM 无视 prompt"。**顺序颠倒 = 把 prompt 撰写错误报成 LLM 缺陷。**

---

### 2.3 Step 4 前置清单（**逐条可核**）

> 🔴 Step 4 = **交易路径** ⇒ 仍需用户点头；本分片不自行开。以下每条**都是"没做就不能开"**。

| # | 前置 | 可核判据 | 双向/放松方向 |
|---|---|---|---|
| **P1** | **S1/S2/S3/S4 全绿**（§2.2-iii） | 跑 §3 的探针 | 每条的"放松方向"列已给 |
| **P2** ⭐ | **N2 必须消除**：STRONG_BULL 下 ai_select 候选**能过 `dynamic_min_conf=0.65`** | 取一天真实 `regime=STRONG_BULL` 的影子数据，断言 `count(combined_score >= 0.65) > 0` | ⚠ **反向**：把该日全部 `score` 填 `0.5` ⇒ 断言**应为 0 条**。若仍是 >0 ⇒ **判据没在看分数**（准则 06 恒真） |
| **P3** ⭐ | **`task='ai_select'` 显式登记进 `TASK_TIERS`** | `TASK_TIERS` 有该键 | ⚠ 理由**来自该文件自己的声明**（`llm_router.py:52-54`）：「⚠ **必须显式登记**，否则落 `DEFAULT_TIER` —— 虽然 DEFAULT 恰好也是 deepseek，但「靠默认值得到正确行为」是本项目记过的一类病」 |
| **P4** | **`account=` 接线**（不是"补个 kwarg"，是**改接口**） | ①`_stage_ai_select` 的**调用方** `:1299` 当前**不接收 portfolio** ⇒ 需**加参数**；②改后断言 `SELECT COUNT(*) FROM llm_calls WHERE task='ai_select' AND account IS NOT NULL` **/ 同条件总数 = 100%** | ⚠ **必须按 `task` 分桶** —— 实测 267 行里 **204 行 `task` 也是 NULL** ⇒ 不分桶的话「补了 ai_select」会被 204 条 NULL **稀释成看不见** |
| **P4b** ⭐ | **双账户审计必须两张表都查，且判据取「类别」不取「非空」** | 判据 = `GROUP BY account` 后**恰好 2 个非 NULL 值**，且 `llm_call_log.account` **不作为证据**（它是字面常量） | ⚠ **反向**：若两账户填成同一个值 ⇒ 只有 1 行 ⇒ **红**。⚠ 这条判据的设计动机见 §1.1：**`account IS NOT NULL` 会被 `llm_call_log` 的 18 行常量满足** |
| **P5** | **L0 评估集加 `score` 任务类型**（S1/S3/S4 的家） | `evals/tasks.jsonl` 含该类型；`--replay known_good` 退出码 0 | ⚠ **判据先自证**（准则 10）：先喂一个"恒定分数"的坏录制证明它会红 —— `evals/README.md` §三 的「喂靶」惯例**照抄** |
| **P6** ⚠⚠ | **上线路径**：`AI_SELECT_ENABLED` 是**模块常量** ⇒ 回滚 = 改代码 + 重启 | 能否指出一条**明确的、不依赖崩溃的**部署路径？ | ⚠ 记忆 `finagent-no-scheduled-deploy` 实测：**工作日无任何按时刻的部署路径**，改动靠「崩溃/冻结」顺带上线（286 次/28 天）。⇒ **若答不出 P6，"开开关"本身就是不可逆操作**，不许当可回滚 |
| **P7** | **A52③ 的约束仍在**：不得用历史回测评估 | 前向影子 + **预注册**（`preregistry.py` 链式哈希） | ⚠ 且 **D1（钉住 LLM 知识窗截止日）仍未做**，而 v7 §4.2③ 说它「**先于一切**」。⇒ **P7 是 P1 的前置**，不是并列 |

---

### 2.4 ⭐ 学习／优化环 —— **先说清复用哪些，⛔ 不新建**

#### 复用矩阵（**全部已存在，逐条给 file:line**）

| 学习对象 | 复用**哪一个** | 位置 |
|---|---|---|
| **B 线：LLM 出的因子表达式** | `factor_researcher._screening` —— 重复提交 / horizon cherry-pick / 方向翻转救活 / 组合重提 / **相关性新颖性**（`NOVELTY_CORR_THRESHOLD`） | `factor_researcher.py:230+` |
| 同上：状态词与拒收 | `rejected@res:A1` / `@res:A4` 一族（**枚举式**，非精确匹配） | `factor_researcher.py:971,991-1010` |
| A 线：表达式 → 生产准入 | `constraint_judge` **六关**（增量/aux/keep/PBO/signflip/mechanism） | `constraint_judge.py:400,428,462,499,522,560` |
| 参数再优化 | `param_tuner`：`tune` / `greedy_stack` / `coord_descent` / `cross_plateau` | `param_tuner.py:453,528,626,488` |
| 多重检验 | `family_wise` BH-FDR 三档 | `family_wise.py` |
| 防过拟合 | `backtest_overfit`（CPCV+embargo） | `backtest_overfit.py` |
| 生死簿 | `factor_registry` state 四值 + PASS→live 需人工 approve | `factor_registry.py` |
| **LLM 输出质量**（新轴） | `evals/` L0（`--replay` 确定性判据） | `evals/run.py` |
| A 线权重学习 | `Strategist.update_strategy_weights`（win_rate/sharpe ⇒ weight∈[0.2,3.0]） | `strategist.py:89-107` |

⛔ **不新建**：不建「LLM 专用审判台」· 不建第二套 learning_params · 不建新的因子登记簿。理由是记忆 `work-style-skill-usage-and-session-recovery` 的「能挂既有通道就别造新文件」+ 本项目已记「别新建入口」。

#### ⭐ 两阶段自我改进（**这个顺序陷阱是本节的核心**）

**阶段 L-A（Step 0–3.5，可逆，无交易）**
- 学习对象 = **prompt 与分数契约**，唯一裁判 = `evals/` 的 `score` 类任务。
- 产物 = **更好的 prompt**，**不碰任何权重**。
- 为什么必须分开：学习环的输入是**已成交样本**，而 `ai_select` **从未成交过**（A26：三表 `ai_select` 行 0）⇒ **L-B 今天没有数据基础**。

**阶段 L-B（Step 4 之后）**
- 学习对象 = `ai_select` 的**策略权重**，走**既有** `update_strategy_weights`。
- ⚠ **前置 = A-1（把 `ai_select` 登记进 `_strategy_weights`）**。今天它不在字典里 ⇒ `:98` 永久跳过 ⇒ **学习环对它是结构性关闭的**（N3）。
- ⚠⚠ **但 L-B 有一个本项目专属的陷阱**：`_strategy_weights` 的**行为**是"可被学成 0.2"，而 `DISABLED_STRATEGIES`（`:31`）是"永久钉 0、学习不得复活"。⇒ 登记 `ai_select` 前必须**先决定**：它要不要进那个对偶面。⛔ **不要**因为「想让它可学习」就顺手把它登记进去，又在发现它被学成 0.2 时把它塞进 `DISABLED_STRATEGIES` —— 那是**用两个开关模拟一个三值状态**（本项目在 `factor_registry` 上已经做对过一次：**四值状态机**，照那个做）。

#### ⚠⚠ 一条必须写死的边界（准则 16）
> **「学习优化」在 Step 4 之前只能作用于 prompt（离线），不能作用于选股质量（在线）。**
> 若把 L-A 的评估集通过率当成「机制在自我改进选股」的证据，就是**代理量当锚点** —— 而代理的坏法不是"偏一点"，是**两个方向都可能骗你**：评估集通过率涨了，选股可能更好，也可能只是模型学会了**评估集的格式**（`evals/README.md` §四.4 自己声明：「`known_good.jsonl` 是**合成**的正确答案，不代表任何模型能达到它」）。

---

### 2.5 风险与已知死路 —— **它凭什么不是下述任何一个的重述**

#### 逐条摘除（**每条的"凭什么"都必须能变红**，不是修辞）

| 已证伪域 | 凭什么**不是**它的重述 | ⚠ 但风险是真的 ⇒ 必须量的判据 |
|---|---|---|
| **技术/量价（21 死 · LMW 马甲）** | `query_iwencai_stocks` 的输入是**自然语言条件**（「低估值高股息」），**不是** `change_pct` 的衍生物；且 `ai_select` **不在** `DEAD_BUY_SOURCES` | ⚠⚠ **最大风险**：prompt 写成「**强势板块龙头**」时**它就是动量**（`orchestrator.py:1132` 的默认 prompt 正是这个）。⇒ **判据**：影子期结束时**必须报告** LLM 名单与 `momentum` 名单的**重叠率**。⇒ ⚠ 但重叠率高**不能直接判死**：重叠可能是"同一个好股票被两条路各自发现" ⇒ **必须同时看「不重叠部分的收益」**（否则就是准则 16 的代理量） |
| **资金流/大宗（死）** | 工具集只有 `query_iwencai_stocks`/`search_iwencai`/`get_industry_stocks`/`get_stock_industry`（`:1124-1127`）⇒ **结构上拿不到资金流数据** | ⚠ 唯一漏洞：LLM 可能从**自己的知识窗**"记得"资金流。⇒ 判据：`raw_text_sha256` 对应原文里出现资金流术语时，**采样人工核**（⚠ 这条**不是机械判据**，必须标注为人工步骤） |
| **板块轮动（全死）** | 有 `get_industry_stocks` ⇒ **可以**退化 | 同上判据，对 `sector_rel_ret` 重叠率。⚠ 记忆 `finagent-sector-regime-conditioning`：`sector_rel_ret` 是**单边负向过滤器** ⇒ **正确的比较对象是"作为排除器的它"不是"作为选股器的它"** |
| **打板/追涨（负 α 进回避闸）** | ⚠ **本域无豁免** —— 默认 prompt 就是追涨 | ⇒ 这正是 **A-2 强制接线**的理由。判据 = §3-G4 |
| **dt_inst_net（只剩描述价值）** | 数据源、构造、方向全不同 | ⚠ 风险 = 被做成"又一个叠加层" ⇒ 由 **(a) 而非 (b)** 结构性地排除 |
| **因子合成（只降噪不造 α）** | ⛔ **本条不适用"摘除"，它直接禁止 (b)** | 见 R2 |
| **size / β 马甲** | ⚠ **真实风险**：LLM 若系统性偏好大盘/低波，它就是 **β 换壳**（记忆 `finagent-consensus-pool-pit`：「β 换壳坐实」） | **判据**：影子期名单的**市值/波动暴露** vs 基准，做中性化后**看残差**。⚠ 记忆 `finagent-split-0.7-reverify` 已定性这类为「raw 显著 net 不显著 = **β 非 α**」 |

#### ⭐ 唯一一条**正向**理由（且它必须可证伪）
本项目已记「**只说「有 α」不算**」（准则 06）。⇒ 我不给 α 主张。我给一条**能变红**的结构性理由：

> **LLM 层的唯一不可替代性 = 「自然语言条件 → 股票集合」这一步，而这一步在本项目里没有任何机械替代品。**
> 它背后是**问财的语义检索**（`iwencai_query.py` 调外部 API），**不是本项目实现的因子**。
> ⇒ 它的价值主张**不是"预测收益"，是"把一个人类可写的条件变成一份可审计的名单"**。
> ⇒ 由此得到一个**可以变红**的判据：
> **这条自然语言条件，本项目的机械因子能不能复现？**
> **能 ⇒ LLM 层无边际价值（可删）。不能 ⇒ 它至少提供了一条机械层拿不到的候选集。**
> ⚠ 注意这个判据**只证明"不可替代"，不证明"有 α"**。后者只能由 §2.3-P7 的前向影子回答。

#### ⭐ 一个与本项目**已裁决结论**对齐的落点（也是唯一一个"方向已被本项目认可"的用法）
记忆 `finagent-factor-dead-alpha-direction-buried` 记：**负 α 唯一可兑现的形式 = 回避/排除**（4/4 翻方向腿 |t|<2）。
⇒ LLM 名单的一个**结构性不同**于所有已证伪域的用法是：**当【排除器】，不当【选股器】**。
⚠ **但这也是最容易被包装成 α 的方向**（"我们避开了差的"几乎不可能被证伪） ⇒ 若走这条，**必须预注册排除名单的判据与核对日**（准则 12）。

---

## 3. 判据汇总（含**双向**验收）

| ID | 判据（正向） | **放松方向**（它必须在什么输入下也变红） |
|---|---|---|
| **G1** | `score_source` 在**落库后**可查：`SELECT DISTINCT score_source FROM llm_score_shadow` 含 `llm_json` | ⚠ **当前必红**：把 `score_source` 填成常量字面量（模拟今天的 `:1163`）⇒ 若查询**仍返回 `llm_json` 以外的值** ⇒ 判据在看**落库**而不是在**看代码** ✅ |
| **G2** | S1：同 `date`+`prompt_sha256` 下 `std(score)>0` 且 `count(distinct score)>=3` | 把 score 四舍五入到 1 位 ⇒ 应变红。**且**先用"全 0.5"录制证明它会红（准则 10） |
| **G3** | S3：`temperature=0` 重放，逐元素 `abs(diff)<=1e-6` | 只比长度 ⇒ 红不了 ⇒ **必须逐元素**。⚠ 前置：`temperature` 已落库，否则**报"未评测"不报"通过"** |
| **G4** ⭐ | **追涨闸接线有效**：构造一只"5 日涨幅 > 阈值 + 在 LLM 名单里"的票 ⇒ **必须被拒**（`gate_rejections` 有行） | ⚠ **关键**：喂一只"5 日涨幅 < 阈值 + 在名单里"的票 ⇒ **必须放行**。**只测"被拒"不测"放行"= 单向守卫** ⇒ 若放宽阈值它也不会红（准则 05） |
| **G5** | N2 消除：STRONG_BULL 下 `count(combined_score>=0.65)>0` | 全填 0.5 ⇒ 应为 0（证明判据在看分数） |
| **G6** | 双账户：`GROUP BY account` **恰好 2 个非 NULL 值** | 两账户填成同值 ⇒ 1 行 ⇒ 红。⚠ **且必须显式排除 `llm_call_log` 作为证据源**（§1.1） |
| **G7** | Step 0 隔离：新表有行 **且** `recommendations_json` **逐字节不变** | ⚠ 把新表的写入**故意**改到 `recommendations_json` 上 ⇒ 必须红。**否则这条判据是"我读代码觉得它对"** |
| **G8** | 生死簿覆盖：`ai_select` 名单进 `_stage_act` 前经过 `block_dead_buys` | 把 `ai_select` **临时加进** `DEAD_BUY_SOURCES` ⇒ 其 BUY **必须被挡**。⚠ **喂靶后必须还原**，且是**在副本上**做（准则：自证不得改生产文件） |

⚠ **G4/G7/G8 三条共同的形状要求**：它们的"放松方向"都必须**真的执行一次**并**贴出那次运行的输出**（准则 10：「**没跑」不等于「通过」**）。

---

## 4. 未核清单 + 卡点

### 4.1 ⚠ 未核（我明确没做成的事）
1. **`IWENCAI_API_KEY` 在我这个 shell 里是 ABSENT**（`[我实测]`，只测了存在性、**没有读值**）。⚠⚠ 但**生产进程**是否经 `.env` 注入我**未核** ⇒ **不排除**。⇒ **这是整个设计最可能静默失效的点**：若 key 缺失，`query_iwencai_stocks` 优雅返回空（`:1119`）⇒ **影子表 0 行** ⇒ **Step 0 的判据「新表有行」空满足**，而 S1/S2/S4 会**报"未评测"而非"通过"**（S4 已覆盖，这正是它存在的理由）。
2. **`recommendations_json` 的确切产生处** —— A52 Step 0 的判据要用它，我只定位到 `orchestrator.py:485-486` 的**读**与 `:490-493` 的白名单，**写**的那一处**未核**。
3. **`evals/run.py` 是否支持跨 task 聚合** —— S2 是差分判据，我**未核**它能否表达；**推断**（`[我推断]`）不能（一 task 一 criteria）。
4. **`_stage_act` 执行 ai_select 信号的完整闸门清单** —— 我读了 `:1528-1560`（约束 + 反对冲），**未穷举**它后面还有哪些过滤。⚠ 按准则 07，我**不断言"就这些"**。
5. **`account` 在 `_stage_decide` 调用栈上是否可得** —— P4 说"需加参数"，**精确的传入链路我未核**。
6. **`config/default.yaml` 的 `strategist` 块是否就是 orchestrator 读的那一份** —— `[我推断]` 是（名字与结构吻合），**未核**加载路径。

### 4.2 卡点（**需外部输入**）
- **C1 🔴 D1 未做**（LLM 知识窗截止日），而 v7 §4.2③ 说它「先于一切」⇒ **P1 的判据在 D1 之前无法定案**。
- **C2 🔴 P6（上线路径）答不出** ⇒ 按 `finagent-no-scheduled-deploy`，**开开关 = 不可逆**。
- **C3** 我**无权**跑影子期（会真调 LLM = 花钱 + 写库）⇒ S1/S2/S3 的**实测未做**，本报告给的是**判据与实现**，**不是成绩**。⚠ 我不把"判据写得对"写成"机制可用"。

---

## 5. 我认为**总账或你**判错的地方

1. ⚠ **A52 原文与文件自述冲突，且冲突未被标注。** `orchestrator.py:470-474`（`_persist_daily_llm_log` docstring）逐字写着 **`recommendations_json: 最终决策(规则打分, LLM 仅顾问文本)`**。⇒ A52 的裁决（LLM 进选股）**是一次契约变更，不是修 bug**。⚠ 按准则 19（先读它自己声明的规矩）—— **这个文件头声明必须在动代码前被显式引用并宣布作废**，否则下一个读 `:470` 的人会以为 A52 没发生过。（A52 Step 0 的「`recommendations_json` 逐字节不变」**恰好就是**这个变更的守卫，所以设计是对的，但**理由没写下来**。）

2. ⚠ **你说「既有池有闸门」—— 对 ai_select 这条池不成立**（§0.3）。⇒ Step 3.5 的权衡前提需要修订：**真正的对比不是「有闸门 vs 没闸门」，而是「有闸门但不在同一条路径上」**。这**加强了**选 (a) 的结论，但**改变了它的工作内容**（A-2 从"可选"变成"必做"）。

3. ⚠ **「0.5 常量 ⇒ Step 2 未满足」应升级为三重失效**（§0.2 N1/N2/N3），其中 **N2（STRONG_BULL 静默杀光）是唯一会让 Step 4 变成静默 no-op 的**。若只按 A52 原判据（"不同 prompt ⇒ 不同分数向量"）验收，**N2 可以完全通过验收**——因为分数向量确实可以不同（STRONG_BEAR 里），而 STRONG_BULL 全丢这件事**没有任何判据在看**。⇒ 建议把 **G5 加进 A52 Step 2 的判据集**。

4. ⚠ **A63 那条「本文件的状态列 = 最后一个裸竖线之后的文本」我复核时又踩了一次**：我引 `:235` 时按总账里的行号直接照抄（转述未复算，准则 02），实测是 A24。⇒ **总账行号不可作为引用锚**，凡是引用都应给**内容锚**（`grep -n "关键词"`）。

---

**关键文件绝对路径**（供后续实现者）：
- `C:/Users/<USER>\finagent\src\agent\orchestrator.py`（`:64` 常量 · `:1116` `_stage_ai_select` · `:1299` 门 · `:1528` `_stage_act` · `:470-530` 第二张 LLM 日志表）
- `C:/Users/<USER>\finagent\src\agent\strategist.py`（`:133-140` 阈值 · `:176-197` 打分与闸 · `:38-52` 权重字典 · `:89-107` 学习环）
- `C:/Users/<USER>\finagent\src\agent\factor_graveyard.py`（`:44-51` 死信号源 · `:57-61` 自述的 `northbound` 旁路活标本）
- `C:/Users/<USER>\finagent\src\agent\tools\iwencai_query.py`（`:61-72` 无分数返回）
- `C:/Users/<USER>\finagent\src\agent\llm_client.py`（`:348` `temperature=0.3` · `:512-578` per-request override · `:238-303` `llm_calls` 双列补丁）
- `C:/Users/<USER>\finagent\src\agent\llm_router.py`（`:37-70` `TASK_TIERS` 13 键 · `:52-54` 「必须显式登记」自述）
- `C:/Users/<USER>\finagent\evals\README.md` + `C:/Users/<USER>\finagent\evals\tasks.jsonl`（L0：32 条 / 4 类 / `--replay` 判据 / §四.5 空回复单列）
- `C:/Users/<USER>\finagent\docs\design-llm-factor-5layer-20260923.md`（§四 v7 定稿：五层 + 时间门禁三值 + `D1`）
- `C:/Users/<USER>\finagent\docs\backlog-master-20260917.md`（A26/A38/A52/A63 行）
