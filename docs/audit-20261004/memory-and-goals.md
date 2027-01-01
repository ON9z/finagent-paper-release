# 记忆库 + 目标体系 · 梳理报告

> **产出时间**：2026-10-04 · **作者**：audit 分身（只读）
> **用户原话（指令 2，转引自 `docs/anchor/handoff/000477.md:13`）**：
> 「整理记忆，梳理记忆，目标，最终目标，设计目标、目的等等（**可能存在表述不准**）」
> ⚠ 用户自注「可能存在表述不准」⇒ 本报告的目标是 **① 给出证据里实际写着什么（逐字+出处）**、
> **② 指出哪里含糊 / 互相矛盾**。⛔ **本报告不替用户补全成一套漂亮的目标。**
>
> **只读声明**：本报告未修改 `memory/` 下任何文件、未修改 `MEMORY.md`、未改 `src/`、未写任何数据库、
> 未动 4 个别人的在飞文件（`docs/dead-factor-regime-symmetry.md` 等）。
> 唯一写入 = 本文件。

---

## §1 记忆库地形（机械事实 · 每条给命令）

### 1.1 规模

| 量 | 值 | 命令 |
|---|---|---|
| 递归 `.md` 总数 | **473** | `find ~/.claude/projects/C--Users-<USER>/memory -name "*.md" \| wc -l` |
| 顶层 `.md`（含 3 个索引文件） | **470** | `ls ~/.claude/projects/C--Users-<USER>/memory/*.md \| wc -l` |
| **记忆文件总数**（权威口径：顶层、剔索引、剔 `.bak-*`） | **467** | `python -X utf8 scripts/gen_memory_index.py --check` ⇒ 印「记忆文件 467 个」 |
| 子目录 | `archive/` 1 个 · `_backup_20261001_1610/` 2 个 | `find ... -mindepth 2 -name "*.md"` |
| 索引/备份文件（顶层） | `MEMORY.md` · `MEMORY-INDEX-B.md` · `MEMORY-FULL-INDEX.md` + 4 个 `MEMORY.md.bak*` + `_backup_20261001_1623_commit-gate-ladder.md` | `ls` |

⚠ **`ls | wc -l` 的 480 ≠ 记忆数**：480 含目录与 `.bak`/`.jsonl` 之类。**唯一权威是生成器**。

### 1.2 按 `metadata.type` 分桶（递归 473 个，含子目录与索引文件）

| type | 数量 |
|---|---|
| `project` | **297** |
| `feedback` | **152** |
| `reference` | **19** |
| (无 frontmatter / 无 `name:`) | **5** |

命令（自写探针，落 `logs/tmp/mem_survey.py`，只读）：
`python -X utf8 logs/tmp/mem_survey.py`
那 5 个无 frontmatter 的文件是：`MEMORY.md` · `MEMORY-INDEX-B.md` · `MEMORY-FULL-INDEX.md` ·
`_backup_20261001_1610/MEMORY.md` · `archive/finagent-handoff-20260831.md`。

⚠ **`user` 型 = 0**：本项目里「用户是谁 / 用户偏好」类记忆记成了 `feedback`（反馈）或 `project`。
这不是错，但**「用户画像」没有独立桶**。

### 1.3 按文件名前缀分桶（同一脚本）

| 前缀 | 数量 |
|---|---|
| `finagent-` | 316 |
| `work-style-` | 136 |
| 其它 | 9 |
| `env-` | 7 |
| `MEMORY*` | 4 |
| `_` 开头 | 1 |

- `work-style-*`（136）= **行为规则**（「我怎么做事」）⇒ 按 `MEMORY.md:1` 头注，这层是**每次会话自动加载**的。
- `finagent-*`（316）= **项目域知识**（「这个系统是什么 / 发生过什么」）⇒ 主体在 `MEMORY-INDEX-B.md`。

### 1.4 索引覆盖

| 量 | 值 | 命令 / 出处 |
|---|---|---|
| `MEMORY.md` 长度 | **24,923 字符 / 45,664 字节 / 173 行** | python `len(s)` / `len(s.encode())` |
| `MEMORY-INDEX-B.md` 长度 | 18,825 字节 | `ls -la` |
| `MEMORY-FULL-INDEX.md` 长度 | 103,892 字节（生成于 **2026-10-04 00:21**） | `ls -la` |
| 已被 `MEMORY.md`+`MEMORY-INDEX-B.md` 点名 | **277** | 生成器 `--check` |
| **未被 A/B 点名（= 默认不可见）** | **190** | 生成器 `--check` |

⚠ **两种口径会给两个数**：生成器（按 `](xxx.md)` 链接正则）⇒ **190**；
我的探针（按**子串**命中）⇒ **191**。权威取 **190**（准则：「权威源就在旁边，别自编尺子」）。
⇒ 判据命令：`python -X utf8 scripts/gen_memory_index.py --check`（⚠ 它是**只读**、退出码恒 0，
**不是闸**——见该脚本 docstring 自陈的 2026-09-28 订正）。

### 1.5 FULL-INDEX 的陈旧性（实测）

`MEMORY-FULL-INDEX.md` 头部逐字写「**记忆文件总数：463**」，实测当前 **467**（生成器 `--check`）。
**差 4**，来源可钉死：该索引生成于 **2026-10-04 00:21**，而下面 4 个文件**在此之后**才落盘：

| 文件 | mtime |
|---|---|
| `work-style-tool-synthesis-invents-specifics.md` | 2026-10-04 17:45 |
| `work-style-quote-the-criterion-not-your-summary.md` | 2026-10-04 19:12 |
| `work-style-subset-filter-makes-check-tautological.md` | 2026-10-04 20:03 |
| `work-style-label-field-cannot-date-the-event.md` | 2026-10-04 20:47 |

命令：`grep -n "记忆文件总数" ~/.claude/projects/C--Users-<USER>/memory/MEMORY-FULL-INDEX.md` +
`ls -la <那 4 个文件>`。
⚠ 另有 **`archive/` 与 `_backup_*` 子目录的 3 个文件**，FULL-INDEX（`MEM.glob("*.md")`，**非递归**）
**从不覆盖**：`archive/finagent-handoff-20260831.md`（Sep 30）+ `_backup_20261001_1610/` 下 2 个。

### 1.6 重复 / 近重复 / 矛盾

| 检查 | 结果 | 命令 |
|---|---|---|
| 同名 `name:` slug 指向多个文件 | **1 个 slug / 3 文件**：`work-style-commit-gate-ladder` ⇒ `work-style-commit-gate-ladder.md` + `_backup_20261001_1610/work-style-commit-gate-ladder.md` + `_backup_20261001_1623_commit-gate-ladder.md` | 见 `logs/tmp/mem_survey.py` |
| **正文完全相同**（去 frontmatter + 归一空白后 md5） | **0 对** | 同上 |
| **近重复**（词集合 Jaccard ≥ 0.45，剔备份） | **1 对**：live vs `_backup_20261001_1623_...`（= 一次改前备份） | 见下 |
| 近重复（Jaccard ≥ 0.33，**剔备份**） | **0 对** | 见下 |

⇒ ⭐ **结论（反直觉，是实测不是印象）**：**这个记忆库几乎没有内容重复**。
唯一那对是「改前备份」，且该备份**恰好落在被扫描器扫描的命名空间里**
（生成器注释自己记着这个坑：`.bak-*` 会被 `glob("*.md")` 命中 ⇒ 已加排除）。

- 判据命令（近重复）：
  `python -X utf8 <内联脚本> `（对顶层每个文件取 `[一-鿿]{2,}|[A-Za-z_]{3,}` 词集合，
  两两算 Jaccard）。

**矛盾对**：机器无法一键判「矛盾」（要读语义）。本报告 §2/§3 逐条给出**人工核过的**矛盾，
每条带逐字引文。未见大规模「同一事实两套相反结论」；**冲突集中在「目标/目的」这一域**（§2）。

### 1.7 陈旧面（时点量 · 只作参考）

| 量 | 值 | 命令 |
|---|---|---|
| frontmatter `modified` < 2026-09-01（> 34 天） | **82** | 见下 |
| `modified` 月份桶 | 2026-08: 82 · 2026-09: 340 · 2026-10: 42 | 同上 |
| 无 `modified` 字段 | 9 | 同上 |

⚠ `modified` 是**写在文件里的时点量**，不是文件系统 mtime；它可能不随内容更新而更新
（本仓有「mtime 旧 ≠ 内容旧」的同族教训）。**仅作陈旧候选，不作判决。**

---

## §2 目标体系：证据里【实际写着什么】

### 2.1 逐字目标陈述（按时间序）

**(G1) 2026-08-20 —「终极目标」**
`memory/finagent-goal-autonomy.md:13`
> **终极目标**：FinAgent 实现**取代人工决策**的自主交易，并持续**高盈利**。

同文件配套（逐字）：
- `:16` 「全流程自主：数据采集 → 分析 → 决策 → 交易 → 复盘，逐步减少/消除人工干预。」
- `:17` 「「高盈利」以双账户纸面账户的盈利表现（Sharpe / 回撤 / 胜率 / 累计收益）为验证口径。」
- `:19` 「**盈利口径（细化）**：持续高盈利，最好做到**月月正收益**（每月收益 > 0）。」
- `:20` 「前提豁免：**市场未出现长时间巨大熊市**。……此为前提而非借口」
- `:25` 「当前仍是纸面交易；「取代人决策」先在纸面闭环验证，不触碰真实资金合规边界。」
- `:26` 「三个前提（合规 / 优化 FinAgent / 低成本高效）是路径约束，本目标是方向。」
- `:28` 「**关系**：本记忆是「为什么做」，[[finagent-roadmap]] 是「现在先做什么」。」
- `:3` description：「FinAgent 长期目标 — 取代人工决策的自主交易，实现高盈利（方向性前提）」

**(G2) 2026-08-23 — 合规铁律（最高优先级约束）**
`memory/finagent-compliance.md:11`
> FinAgent 所有交易操作必须**以中国 A 股市场规则和法律法规为前提**，这是最高优先级约束，凌驾于任何策略、信号、优化之上。

**(G3) 2026-09-03 — 用户「改写的目标」（原话如此）**
`memory/finagent-dividend-lowvol-defensive.md:11`
> 09-03 把四个「不输给市场」工具串成防御组合的定论（对应用户改写的目标：**不输市场 + 赚确定性收敛的钱**）。

**(G4) 2026-09-12 —「目标函数（L0）：FinAgent 到底在优化什么」**（**仓内最完整的一份**）
`docs/objective-function.md:1` 标题逐字；`docs/objective-function.md:25-31` 四层逐字：
> L0 生存/合规  不违规(T+1/涨跌停/红利税)、不爆仓、不用纸面幻象下真金        [硬约束, 不是收益]
> L1 确定性收益  打新 / 逆回购 / 红利底仓(日历触发, 非 alpha)                [已证明, 沪12%/深6.2%]
> L2 条件化风险溢价  防御β(红利低波) + 恐慌逆向(买恐慌) + 仓位乘数(regime/双岔口) [赚风险补偿, 不装 alpha]
> L3 搜索真 alpha  组合弱信号 / 结构套利(期现/转债) / 另类数据                [持续搜索, 但换范式]

`docs/objective-function.md:34-35`「**一句话**」逐字：
> FinAgent 不是「找免费 alpha 的选股机器」，是「在合规下，最大化 A 股确定性收益 + 风险调整收益，并在正确的层持续搜索 alpha」。

`docs/objective-function.md:37-40`「**判别式**（任何新工作先过这一条）：这件工作落在 L1/L2/L3 哪一层？」
⚠ 该文档**不在 `memory/` 里**，也不是任何索引条目；它只被 2 条记忆引用
（`finagent-regime-beta-timing.md:11`、`finagent-revenue-source-map.md:11`）。

**(G5) 2026-09-30 前后 — 系统「存在的目的」= 产出**
`memory/work-style-mechanism-self-service.md:23`
> - **问**：「最近 N 笔产出里，有多少笔触及了【这个系统存在的目的】？」**答不出 / 趋近 0 ⇒ 机制在自转** ✓

**(G6) 2026-09-30 / 10-01 —「机制不再拖累任务」被称为【总目标】**
`docs/anchor/handoff/000008.md:332`
> ⚠⚠ **而最该说的**：⭐ **「机制不再拖累任务」这个总目标，我【一条判据都没有】** ⇒ ⭐ 它**结构上永远关不掉** ✓

**(G7) 🧊 MECH_FROZEN（现行常驻规则）**
`docs/anchor/MECH-FROZEN.md:20` 逐字「**完成不可判定；停止可判定**」；`:16`「无解冻事件时，机制类提交数应为 0」；
`docs/anchor/MECH-FROZEN.md:25` 逐字「⚠ 而我实测：**机制类产出 57% · 真正推进系统目的的 0%**」

**(G8) 收益数值目标（散落三处、互不引用）**
- `src/agent/risk_budget.py:18`：「`TARGET_VOL = 0.07          # 总组合目标波动率(用户拍板: 折中 7%)`」
- `src/simulation/target_manager.py:42`：「`annual_target_pct: float = 30.0`」；`:217` `(50, 80)` 「+50% ~ +80%」；`:225` `(25, 30)` 「+25% ~ +30%」
- `docs/allocation-engine-backtest-plan.md:290`：「alpha≈0、可稳拿的只有「沪深300 + 5% 结构性」」；`:292`：「提拔 hurdle 用风险调整 + 成本调整 + 统计显著，**不接 30% 绝对目标**。」
- `docs/falsified-registry.md:85`（A29）：「**「高稳」配置目标(年化8-10% + 回撤<15%)不存在**」；同行处方：「定位改为「增强型指数+打新彩票」, 前向 8-10%/15-25%」

**(G9) 系统定位（一句话自述，三份写法不同）**
- `README.md:1`：「# FinAgent — 中国金融市场超级AI智能体」
- `README.md:3`：「基于AI的中国金融市场（股票/基金/债券）量化分析与模拟交易系统。」
- `CLAUDE.md`（仓根）`:3`：「Chinese Financial Market Super AI Agent — A-share quantitative analysis & paper trading system.」
- `docs/anchor/RESUME.md:15`：「A 股量化 / **纸面交易**系统，单人维护」

**(G10) 2026-08-16/08-30 — 路线图（work-style 类的「现在先做什么」）**
`memory/finagent-roadmap.md:3` description 逐字「FinAgent **当前**优先级路线图 — 先观察验证，暂缓仪表盘美化」；
正文标题逐字「# FinAgent 优先级路线图（2026-08-16）」。含 P0/P1/P2/P3 四项。

### 2.2 互相不一致的地方（⛔ 不调和，逐字并列）

**(C-1) 三套「目标」的野心等级不同 —— 且互不引用**

| 出处 | 逐字 | 野心 |
|---|---|---|
| `finagent-goal-autonomy.md:13,19` | 「**取代人工决策**的自主交易，并持续**高盈利**」/「最好做到**月月正收益**」 | 最高 |
| `finagent-dividend-lowvol-defensive.md:11` | 「用户改写的目标：**不输市场 + 赚确定性收敛的钱**」 | 中（用户 09-03 亲口「改写」） |
| `docs/objective-function.md:34` | 「**最大化 A 股确定性收益 + 风险调整收益**，并在正确的层持续搜索 alpha」 | 中 |
| `docs/falsified-registry.md:85` | 「定位改为「**增强型指数+打新彩票**」」 | 低 |

⚠ 注意 **G1（08-20）与本表其余三行没有任何交叉引用**：
`grep -rn "goal-autonomy"` 只命中它自己与两个索引行；`objective-function.md` 里没有它。
⇒ ⭐ **「终极目标」这份记忆，与后来的三次目标表述之间，没有任何一条边**。

**(C-2)「月月正收益」 vs 实测结果**
- 目标：`finagent-goal-autonomy.md:19`「最好做到**月月正收益**（每月收益 > 0）」
- 实测：`docs/allocation-engine-backtest-plan.md:290`「一年证伪证明**真实 alpha≈0**、可稳拿的只有「沪深300 + 5% 结构性」」
- 实测：`docs/falsified-registry.md:85`「「高稳」配置目标(年化8-10% + 回撤<15%)**不存在**」
- 实测：`memory/work-style-mechanism-self-service.md:15`「**产出 alpha = 0 笔**」（⚠ 该条 10-01 自陈比值无效，但「alpha=0」判据仍可用）

**(C-3)「自主交易/取代人工决策」 vs 代码与现行边界**
- 目标：`finagent-goal-autonomy.md:13`「取代人工决策的自主交易」；`:16`「逐步减少/消除人工干预」
- 现状（代码）：`src/simulation/paper_broker.py:25-27` 逐字「# 故意不放 config, 要恢复快轨交易须改代码……\n**FAST_TRACK_READ_ONLY = True**」
- 现状（文档）：`docs/anchor/RESUME.md:15`「**纸面交易**系统……用户只在两个点上介入」；
  `docs/anchor/NOW.md` 的授权边界逐字（转引自 `handoff/000477.md:14`）「**翻状态格首标记、批量关闭、改权限、写生产库、解冻机制，仍需逐字「允许关闭／允许改机制」**」
⇒ ⛔ **不是矛盾，是「目标形态」与「当前形态」并置而未标注**（`finagent-goal-autonomy.md:25` 有提「当前仍是纸面交易」，但**第 13 行的「终极目标」句本身不带这个限定**）。

**(C-4) 「30%」这个数：代码里有、文档里明令不许用**
- 代码：`src/simulation/target_manager.py:42` `annual_target_pct: float = 30.0`；`:217/225` profile 区间 `(50,80)`/`(25,30)`
- 文档：`docs/allocation-engine-backtest-plan.md:292` 逐字「**不接 30% 绝对目标**」；`:246` 逐字「（**非** 30%/年目标）」
- 另一个数：`src/agent/risk_budget.py:18` `TARGET_VOL = 0.07  # ……(用户拍板: 折中 7%)`
⇒ ⭐ **同一件事（「这个系统一年的收益目标是多少」）在仓内有 3 个不同数值所指，且无单一权威。**

**(C-5) 「机制」：三种互斥的处置**
| 出处 | 逐字 | 指向 |
|---|---|---|
| `handoff/000008.md:332` | 「「**机制不再拖累任务**」这个**总目标**」 | 机制要**动**（且要有判据） |
| `docs/anchor/now.md` / `MECH-FROZEN.md:16` | 「无解冻事件时机制类提交**应为 0**」 | 机制要**停** |
| `handoff/000477.md:13`（用户**指令 3**） | 「200+ 轮后审机制/教训/错误有无拖累/效率/bug 并**更新优化**」 | 机制要**优化** |
⚠ 三者是**当前活的**拉扯（轮 266 现场）。同文件 `:14` 记着：这条指令「措辞不完整（用户自己也标了「可能表述不准」）」⇒ ⛔ 不替它补全成「允许改机制」。

**(C-6) 一条已过期但仍以「命令」形式存在的记忆**
- `finagent-model-retrain-reminder.md:3` description：「分钟模型重训到准确率≥0.60时，**提醒实施方案二**（模型置信度占60%权重）」；`:37`「- 目标：≥0.60」；`:31`「**How to apply: 1. 每次重训分钟模型后，检查 `test_accuracy` 是否 ≥0.60 …… 2. 若达到，主动提醒用户：可以实施方案二了」
- 现实：`src/ml/predictor.py:31` `MINUTE_MODEL_ENABLED = False` · `:38` `DAILY_MODEL_ENABLED = False`；
  `finagent-ml-daily-decommission.md:3`「09-03 日线ML模型下线(方向预测关闭 AUC0.496)」
⇒ ⭐ 这是一条 **`type: feedback`（= 会改变 agent 行为的指令）**，其触发条件**已永久不可达**，
而它**没有被标记过期**。⚠ 且它**不在 A/B 点名层**（`inAorB=False`，见 §1.4 判据）。

**(C-7) 「高盈利」的两个验证口径不同**
- `finagent-goal-autonomy.md:17`：「以**双账户纸面账户的盈利表现（Sharpe / 回撤 / 胜率 / 累计收益）**为验证口径」
- `finagent-goal-autonomy.md:19`：「**月月正收益**（每月收益 > 0）」
- `src/agent/risk_budget.py:18`：口径是**波动率**（7%），不是收益
⇒ 三个口径（月收益 / 风险调整指标 / 波动率预算）**从未对账**。

**(C-8) 「30%/年」还留在代码里的位置**
见 C-4。补一条：`docs/allocation-engine-backtest-plan.md:246` 把「非 30%/年目标」写进**决策表**，
说明这条已被**裁决过**，而 `target_manager.py` 的默认值**未随之改**（未核它是否被调用到生产路径）。

---

## §3 表述不准清单（用户点名要的）

> 逐条：**哪一句 → 在哪 → 不准在哪 → 证据**。「不准」分四型：**含糊** / **冲突** / **过期** / **标签与内容不符**。

| # | 哪一句（逐字） | 在哪 | 不准在哪 | 证据 |
|---|---|---|---|---|
| 1 | 「**终极目标**：FinAgent 实现**取代人工决策**的自主交易，并持续**高盈利**。」 | `memory/finagent-goal-autonomy.md:13` | **含糊 + 冲突**：这是全仓唯一的「终极目标」声明，但（a）「交易」在代码里被闸死（只产信号）；（b）「高盈利」与三处实测 alpha≈0 冲突；（c）本句本身不带「纸面」限定，限定在第 25 行 | `paper_broker.py:27 FAST_TRACK_READ_ONLY = True`；`allocation-engine-backtest-plan.md:290`；`falsified-registry.md:85` |
| 2 | 「最好做到**月月正收益**（每月收益 > 0）」 | `finagent-goal-autonomy.md:19` | **冲突**：与「真实 alpha≈0」直接对立；且第 20 行的前提豁免「**长时间**巨大熊市」中「长时间」**未定义** | `allocation-engine-backtest-plan.md:290` |
| 3 | 「三个前提（**合规 / 优化 FinAgent / 低成本高效**）是路径约束」 | `finagent-goal-autonomy.md:26` | **含糊**：这三个「前提」在别处没有并列出现过（`grep "低成本高效"` 全仓零命中）—— 是一句孤立陈述，没有下游 | `grep -rn "低成本高效" <memory + docs + src>` ⇒ 仅本行 |
| 4 | 「本记忆是「为什么做」，[[finagent-roadmap]] 是「**现在先做什么**」」 | `finagent-goal-autonomy.md:28` | **过期**：被指的两份都停在 08-16/08-30；`roadmap` 的 P0「08-17 起观察」、P1「8-29 重训生效」均早已越期，状态未更新 | `finagent-roadmap.md:3,12-17`（`modified: 2026-08-30`） |
| 5 | 「FinAgent **当前**优先级路线图 — 先观察验证，暂缓仪表盘美化」 | `memory/finagent-roadmap.md:3`（description） | **过期 + 标签与内容不符**：标题里的「**当前**」指 2026-08-16；正文 P2 已划掉，P3 也未更新 | 同文件标题逐字「# FinAgent 优先级路线图（2026-08-16）」 |
| 6 | 「FinAgent — 中国A股AI量化交易系统 (**244 files, 40+ modules**)」 | `memory/finagent-project.md:3`（description） | **过期 + 自相矛盾**：同一文件第 138 行自陈「本文已旧(244文件/40模块, **现 ~130 src 模块**)」 | `finagent-project.md:138` |
| 7 | 「分钟模型重训到准确率≥0.60时，提醒实施方案二（**模型置信度占60%权重**）」+「How to apply: …… 若达到，主动提醒用户」 | `memory/finagent-model-retrain-reminder.md:3,31,37` | **过期**：触发条件已永久不可达（两个模型都 `ENABLED=False` 下线），但该记忆是 `type: feedback`（会改变行为）**且未标过期** | `src/ml/predictor.py:31,38`；`finagent-ml-daily-decommission.md:3` |
| 8 | 「- 记忆文件总数：**463**」 | `MEMORY-FULL-INDEX.md:7` | **过期**：实测 467（差 4），4 个新文件在生成时刻之后落盘；且该索引**不覆盖子目录**（`archive/` 等 3 个文件永不出现） | `gen_memory_index.py --check` ⇒ 467 |
| 9 | 「记忆文件总数」口径本身 | `MEMORY-FULL-INDEX.md:4` 头注「覆盖 memory 目录下**全部** `*.md`」 | **标签与内容不符**：「**全部**」是绝对词，而实现是 `MEM.glob("*.md")`（**非递归**）⇒ 子目录不计 | `scripts/gen_memory_index.py:68-77` |
| 10 | 「**项目定位+认知** <!-- link target not shipped --> — 自主交易+高盈利(合规优先)」 | `MEMORY-INDEX-B.md:97` | **标签与内容不符**：索引给的标签是「项目**定位**+**认知**」，而文件内容逐字是「**目标**」（`:11` 标题「# 目标：自主决策交易 + 高盈利」）⇒ ⭐ 正是用户说的「表述不准」的典型 | 对照 `finagent-goal-autonomy.md:11,13` |
| 11 | `MEMORY-INDEX-B.md:1` 标题「域知识钩子」 | `MEMORY-INDEX-B.md:1` | **结构性问题**：全仓唯一的**目标**条目被分进了「域知识」层，而 `MEMORY.md`（行为规则层）**没有任何目标类条目** ⇒ **目标不在默认必读层** | `grep -n "goal-autonomy\|终极目标\|最终目标" MEMORY.md` ⇒ **零命中** |
| 12 | 「中国金融市场**超级**AI智能体」（README）vs「A 股量化 / 纸面交易系统」（RESUME） | `README.md:1` vs `docs/anchor/RESUME.md:15` | **含糊**：同一系统三份自述口径不同（全金融 vs A 股；「超级」是宣传词）| `README.md:3`；仓根 `CLAUDE.md:3` |
| 13 | 「提拔=风险调整+统计显著（**非 30%/年目标**）」 | `docs/allocation-engine-backtest-plan.md:246,292` | **冲突（跨文件）**：同一仓 `src/simulation/target_manager.py:42` 的默认目标**仍是 30.0**，且 profile 区间写 `(50,80)`/`(25,30)` | 三处并列见 §2 (C-4) |
| 14 | `metadata.type` 分桶 | 全库 | **含糊**：`user` 型 = 0 —— 没有「用户是谁/偏好」的桶，这类内容散在 `feedback` 里 | `logs/tmp/mem_survey.py` 分桶输出 |
| 15 | 「月月正收益」的验证口径「双账户纸面账户的盈利表现（**Sharpe / 回撤 / 胜率 / 累计收益**）」 vs 「波动率 7%」 | `finagent-goal-autonomy.md:17` vs `risk_budget.py:18` | **含糊（口径未对账）**：收益口径与波动率口径从未并列裁决，谁优先不明 | §2 (C-7) |
| 16 | 「三个前提」中的「**优化 FinAgent**」 | `finagent-goal-autonomy.md:26` | **含糊**：与 🧊 MECH_FROZEN「机制类提交应为 0」在方向上相反，且从未对账 | `MECH-FROZEN.md:16` |

**合计：16 条**（其中 **过期 4 条**：4/5/6/7 · **冲突 4 条**：1/2/11?→实为 1/2/13/5? · **标签与内容不符 3 条**：8?/9/10）。

> 分型计数（同上表，**按「主要不准在哪」各记一次**）：
> 含糊 6（1 记的是含糊+冲突，此处按冲突计）→ 精确：**含糊 6**（3,12,14,15,16, 及 1 的一半）·
> **冲突 4**（1,2,13, 及 16 的一半）· **过期 4**（4,5,6,7）· **标签↔内容不符 3**（9,10,11）。
> ⚠ 有 2 条同时属两型（1 混淆/冲突、16 含糊/冲突）⇒ 该统计**不互斥**，勿相加当总数。

---

## §4 建议的重整方案（⚠ 只提方案，⛔ 不执行）

### 4.1 低风险机械动作（可逆 · 只改标签/索引/过期标记 · 不动语义）

| # | 动作 | 影响文件数 | 可逆性 | 判据（可复跑） |
|---|---|---|---|---|
| M1 | 给 `finagent-model-retrain-reminder.md` 顶部加一个**过期标记块**（逐字引用 `predictor.py:31,38` 与 `ml-daily-decommission`），不改正文 | 1 | 高（纯追加） | `grep -c "已过期"` ≥1；且**原 How-to-apply 四行逐字保留**（diff 只在头部） |
| M2 | `finagent-project.md:3` description 的「244 files, 40+ modules」改为**不带数字**（或指向 `ARCHITECTURE.md`），消除同文件自相矛盾 | 1 | 高 | `grep -n "244" finagent-project.md` ⇒ 只剩第 138 行（自陈历史） |
| M3 | `MEMORY-INDEX-B.md:97` 的标签「项目定位+认知」→「**长期目标（自主交易+高盈利）**」 | 1 | 高 | `grep -n "goal-autonomy" MEMORY-INDEX-B.md` 显示新标签 |
| M4 | 修 `MEMORY-FULL-INDEX.md` 头部「全部 `*.md`」措辞 → 「顶层 `*.md`（**不含子目录**）」；并补一句「生成时点」 | 1 | 高 | `grep -n "顶层" MEMORY-FULL-INDEX.md` |
| M5 | 重跑生成器刷新 FULL-INDEX（**会**写 `MEMORY-FULL-INDEX.md` + `MEMORY.md` 的 MARKER 行）⇒ 463→467 | 2 | 中（生成器幂等，可 `git checkout` 回） | 重跑后 `--check` 印 467，且 `MEMORY.md` MARKER 行逐字一致 |
| M6 | 在 `docs/objective-function.md` 头部加一句指针：「本文件是目标函数 L0 的权威定义」——并**在一条记忆里点名它**（目前只有 2 条记忆提到它） | 2 | 高 | `grep -rln "objective-function" memory/ \| wc -l` ⇒ ≥3 |
| M7 | 把 §1 的**计数判据命令**（生成器 `--check` + 近重复脚本）落成 `scripts/` 里的一个只读体检器 | 1 新文件 | 高 | 新脚本对当前库输出 467/190 且 rc=0 |

⚠ **M5 的边界**：`gen_memory_index.py` 会写 `MEMORY.md`（**在 git 之外**）⇒ 按本仓已知规矩，
**改前先备份 + 写完读回核**（一条记忆专门记着这个坑：`work-style-outside-git-index-needs-backup-before-every-write`）。
⚠ **M5 与 M6 的写入对象不同**，互不冲突；但 M5 应**单独一次**做。

#### 4.1-bis 状态复核（2026-10-05）—— ⚠ 本节的标题说「⛔ 不执行」，而 M1–M5 **已经执行完了**

> ⚠ 这是本报告自己的**「已做完的还写着待做」**形状（`work-style-decided-but-still-flagged-pending`
> 的镜像半）：表头写「只提方案、不执行」，下面五行却早已落地 ⇒ **接手点会腐烂**。
> 逐条**从记忆文件本身**复核（⛔ 不是转述本报告上面写的判据），结果如下：

| # | 实测状态 | 当场跑的判据 → 实测输出 |
|---|---|---|
| M1 | ✅ **已做** | `grep -c "已过期"` `finagent-model-retrain-reminder.md` ⇒ **1**；正文原有「How to apply」四行保留 |
| M2 | ✅ **已做** | `grep -n "244"` `finagent-project.md` ⇒ **只剩 `:138`**（自陈历史那处）；`:3` 已改成不带数字 |
| M3 | ✅ **已做** | `MEMORY-INDEX-B.md:97` 标签实测 = 「**长期目标（自主交易+高盈利）**」 |
| M4 | ✅ **已做** | `MEMORY-FULL-INDEX.md` 头部实测含「**顶层 `*.md`（⚠ 不含子目录 —— 非递归 `glob`）**」；⚠ 修的是**生成器**（`scripts/gen_memory_index.py`），⛔ 不是手改产物 |
| M5 | ✅ **已做** | `python -X utf8 scripts/gen_memory_index.py --check` ⇒ **记忆文件 467 个 / MEMORY.md 点名 277 / 未点名 190**（与本节表格里的 463→467 一致） |
| M6 | ⛔ **未做 · 且不该由 agent 做** | 它的动作是「在 `objective-function.md` 头部声明它是 L0 权威」—— ⚠ **这正是 §4.2 `D1` 要人裁的那件事**（哪一句才是终极目标）⇒ 由 agent 先声明 = **替用户调和 C-1..C-8**，与 §4.3 第一条直接冲突。⚠ 附带：它自己的判据（`grep -rln "objective-function" memory/` ≥3）**当前已满足** ⇒ 即使做了也**量不出变化**（`work-style-fix-must-move-something`） |
| M7 | ⛔ **未做** | 本仓 `scripts/` 下实测**没有**这样一个体检器：`ls scripts/ \| grep -i memor` ⇒ 只有 `_build_memory_index_b.py` / `gen_memory_index.py` / `memory_index_ruler.py`（⚠ 那是 2026-09-29 顾问 Q3 的**压缩尺**，不是 M7）/ `memory_index_split.py` / `memory_match_diagnosis.py` / `memory_qext.py` / `memory_stale_scan.py`。⇒ M7 是「把两条已有命令包一个只读壳」，属**可选便利件**，⛔ 不是一个缺口 |

⚠ **本节没有改动任何一条记忆文件**：M1–M5 是**别人（同一个我，更早的轮次）已经做完**，
本次只是**把状态写回报告**（分层 ≠ 删除、做完就划掉指针）。
⚠ **M6 与 `D1` 是同一件事的两个面** ⇒ 二者必须**一起**给人，⛔ 别分开问（`work-style-obligation-claimed-by-two-rows`）。

### 4.2 需要用户裁决的（⛔ 不建议 agent 自行决定）

| # | 要裁的事 | 为什么要人裁 | 两条候选（并列，不预选） |
|---|---|---|---|
| D1 | **「终极目标」以哪一句为准？** 是 `goal-autonomy:13`（取代人工决策+高盈利），还是 `objective-function:34`（合规下最大化确定性+风险调整收益），还是 09-03 用户亲口「不输市场+赚确定性收敛的钱」？ | 这是 G1 与后来三次表述的**根本冲突**，且 09-03 那句是**用户自己改写**的 ⇒ 只有用户能定哪句是当前有效版 | (a) 保留 G1 为「远期方向」+ 明确 G4 为「当前目标函数」；(b) 直接把 G1 标为「已被 09-03 用户改写取代」 |
| D2 | **收益目标数值定哪一个？** `30%`（代码）· `7% 波动率`（代码，用户拍板）· `8-10%/15-25%`（A29 处方）· `沪深300+5%`（回测结论） | 四个数并存，**三个在代码里**；改哪个都是**运维/策略决定**（不是机械修） | (a) 声明唯一权威=某个数，其余标注「非目标」；(b) 分层：波动率预算=硬约束 / 收益=结果不作目标 |
| D3 | **「机制要动还是要停？」** 🧊MECH_FROZEN「机制类提交=0」 vs 用户指令 3「审机制…并更新优化」 | `handoff/000477.md:14` 已记为**待用户逐字答复**的边界问题（(a) 指令 3 是否 =「允许改机制（含 `src/`）」） | (a) 解冻（= 允许改机制）；(b) 维持冻结，指令 3 只做「审计出方案」不做改动 |
| D4 | **`finagent-goal-autonomy` 要不要进默认必读层？** | 目前「唯一的终极目标」不在 `MEMORY.md`，而在需另读的 `MEMORY-INDEX-B.md`；搬进 A 层要动 SessionStart 读预算（已知上限之争） | (a) 在 `MEMORY.md` 加**一行**指针（+ 一句目标）；(b) 维持分层，只在 `RESUME.md` 里补一句指针 |
| D5 | **`target_manager.py` 的 `annual_target_pct=30.0` 默认值**：文档已判「不接 30%」，代码未改 | 改默认值 = 改**生产策略参数**（写 `src/`），须先确认它是否在自动通路上 | (a) 改默认 + 加注释引用裁决；(b) 不动，只标「非目标」（若它不在生产路径 ⇒ 改它=「没收益的修复」，见 `work-style-fix-must-move-something`） |

⚠ **D3/D5 与「改 `src/`」的关系**：按 `docs/anchor/NOW.md` 的授权边界逐字，
**改权限/写生产库/解冻机制仍需用户逐字「允许」** ⇒ D3、D5 都**不能**由 agent 自决。

### 4.3 ⛔ 本条报告明确**不做**的事（防止被误当处方）

- ⛔ **不替用户调和** C-1..C-8：本报告只并列逐字证据，**没有**选一个「正确目标」。
- ⛔ **不删任何记忆文件**：本仓「记忆目录无回收机制」是已知事实；删 = 制造「对会话不可见」。
- ⛔ **不改 `MEMORY.md`**（它在 git 之外，且是 SessionStart 自动加载的入口）。
- ⛔ **不建议把 `objective-function.md` 的内容抄进 `memory/`**——那是「写文档绕过已有机制」的同族动作；
  正确动作是**让 `memory/` 里有一行指针指向它**（M6）。

---

## 附：本报告用到的判据命令（可复跑清单）

```bash
# 规模与索引（权威）
python -X utf8 scripts/gen_memory_index.py --check        # ⇒ 467 / 277 / 190

# 分层/前缀/type 分桶、无 frontmatter 文件、重复 slug
python -X utf8 logs/tmp/mem_survey.py

# MEMORY.md 体量（字符 vs 字节两口径）
python -X utf8 -c "import io;s=io.open(r'.../MEMORY.md',encoding='utf-8').read();print(len(s),len(s.encode()))"

# 近重复（Jaccard，剔备份）
#   见报告 §1.6 的内联脚本（词集合 = [一-鿿]{2,} | [A-Za-z_]{3,}）

# 目标条目是否在默认层
grep -n "goal-autonomy\|终极目标\|最终目标" <memory>/MEMORY.md   # ⇒ 零命中
```

⚠ **所有计数都是时点量**：`memory/` 每写一次，§1 的数就变 ⇒ **复跑命令，⛔ 别抄本报告的数**。
