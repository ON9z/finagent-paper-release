# BCHECK-OUT-1 —— B 栏 B1–B14 下游误杀核验

> **总体**：`docs/falsified-registry.md` §2 B 栏第 **B1–B14** 条（共 14 条，本片范围）。
> **产出人**：B 栏核验片 1。**只读**，未改账本 / `src/**` / `tests/**` / 记忆库 / git。
> **取证时刻**：2026-09-25（本文所有行号均为该时刻读数；记忆文件的 `modified` 时间戳另标）。
> **机读件**：`docs/audit-staleness-20260925/BCHECK-OUT-1.json`（同内容，逐条含 `searched`）。

## 三数

| 判决 | 条数 | B 编号 |
|---|---|---|
| `MIS_KILL` | **4** | B2 · B4 · B5 · B6 |
| `CONSISTENT` | **10** | B1 · B3 · B7 · B8 · B9 · B10 · B11 · B12 · B13 · B14 |
| `UNDECIDABLE` | **0** | —— |
| **合计** | **14** | ✔ = B1–B14 |

## 最值钱的 3 条

1. **`B4` `sector_rel_ret` —— 状态列 `dead` 是全称判决，吞掉了它的负向过滤器用法。**
   死判决：`src/agent/factor_registry.py::DEAD_EVIDENCE["sector_rel_ret"]`（`:107`）「**双探针均证伪**」；
   机器可读态 `dead`（生产库 `factor_registry` 只读实读 `sector_rel_ret|dead|2026-09-16`，5 态里无第 6 态）。
   B 用法：`docs/falsified-registry.md:111` 负向过滤器真信号 —— **且已落地**：`src/analysis/chase_filters.py::_check_sector_winner`（`#29 板块内胜者追高回避闸`）。
   ⚠ 减轻情节：同一行 note 尾部写了「价值=负向过滤器非正 alpha 源」⇒ 内容未丢，被吞的是**状态列这个全称标签**；`docs/backlog-master-20260917.md` P0-G-1（`:3798-3815`）已独立识别该结构性缺陷，**建议未做、归用户裁**。

2. **`B5` `main_net_flow` —— `DEAD_EVIDENCE` 把「显著负 α」写成「无 alpha」。**
   死判决：`factor_registry.py::DEAD_EVIDENCE["main_net_flow"]`（`:101`）逐字「主力净流入水平=追高马甲, **无 alpha**」。
   B 用法：`falsified-registry.md:112` 负向α回避用法 —— **已落地** `src/analysis/chase_filters.py::_check_money_flow_chase`（`#30`）+ `#27` 主力净流出段（`:79-101`）。
   本仓 **09-24 已自证此病**：`memory/finagent-factor-dead-alpha-direction-buried.md` 逐字点名 `factor_registry.py:101` 与 `:107`「**这两条没有**」（指没记方向）——**但至今未改**。

3. **`B2` 连板/打板 —— 被一份「已死清单」按执行墙判死，而 B2 的实测正面驳掉该前提。**
   死判决：`docs/evidence-20260919-futures-cup.md:236`「**已死清单（不重复）**：追涨/**打板/连板**、资金流…」，紧接 `:237` 自述死因 =「**「买不到」不可交易性**」。
   B 用法：`falsified-registry.md:109` 打板口径正向独立 α，**可买占比 70-76%**、`b_board=+0.0066 t=+16.78`(n=1403) ⇒ 死因前提被实测驳倒。
   ⚠ 该文件 09-25 仍被 `docs/handoff-20260925/DIGEST/S06.md:40/251`、`S12.md:73` 引用为在用底稿 ⇒ 清单仍在生效。

**第 4 条 MIS_KILL（`B6` 恐慌反弹）**：`src/agent/briefing.py::ALLOCATION_FORWARD_RISK`（`:155-166`，**系统固化、每日推飞书的用户可见文本**）逐字「**择时全证伪：均线/恐慌/估值股息率都防不住外生宏观崩盘**」。该尺（防崩盘）来自 `memory/finagent-regime-beta-timing.md`，其**全篇无恐慌**（实测只有 小盘β / MA200 / 红利低波），A 栏 `A30` 亦只列三路且无恐慌；而 `panic_extreme` 是 `wired`、`docs/allocation-engine-riskbudget.md:45` 把「打新/恐慌的规则性」列为「真正结构性的只有三样」之一 ⇒ **文件间自相矛盾**。

## 规律（与 lead 的判断有出入的两点）

### ① 这 4 条误杀**没有一条在内容层丢掉了 B 用法**
- `B4`/`B5`：生产代码（`chase_filters.py`）**已经在按 B 用法跑**，被吞的是**标签**（状态列 / 死因措辞）。
- `B2`：`short_term_sentiment.py:576-590` 观察层保留连板为独立第二因子；缺的是**变现载体**（`backlog:3788` ★3）。
- `B6`：`panic_extreme` 已 `wired` 且在跑。

⇒ **`MIS_KILL` 若被 lead 当作「等级/损失量」用会偏大**。建议在台账里把 `MIS_KILL` 再分两档：
`MIS_LABEL`（标签层误杀、用法已在生产里活着）vs `MIS_LOST`（连用法一起被埋）。本片 **4 条全属 `MIS_LABEL`**。

### ② 「没有作用对象」这一整类**在判据里无处可放**
`backlog-master-20260917.md` P0-G（`:3777-3796`）实测结论：§5 那 8 条里**没落的 3 条全是「正向可交易 α」，其中 2 条根本原因是「没有作用对象」**（= 「真·待办」，不是「被杀」）。
本片里 `B2`（无打板策略载体）、`B13`（零对象/数据墙）各占一头。判据三态里的 `CONSISTENT` 语义是「死判决只针对正向选股」，装不下「**根本没人判它死，是没载体所以搁置**」。⇒ 建议加第 4 态 `NO_CARRIER`（或把本片这类统一并入 `CONSISTENT` 并在台账里注明），否则下一片会为了三态齐整而把「待办」写成「一致」或误报成「误杀」。

## lead 的总体/判据里我实测到的问题

1. **范围切掉了最大的一簇。** B 栏共 **27** 条（`falsified-registry.md` §2），本片只到 B14。**B15–B21 是同一个病最密的一段**：B15 游资+北向拥挤规避 · B16 低开排除 · B17 高杠杆排除 · B18 资金流净流出规避 · B21 涨停反向规避 —— 它们**全部是「排除/过滤器」型**，正是 `factor_registry` 5 态**无权表达**的那一类（同一处结构性缺陷，`backlog` P0-G-1）。若要回应用户「其他乱下论断还藏着掖着」，**B15–B21 的期望误杀率高于 B1–B14**，建议优先补片。（⚠ 未实测，仅按结构推断 —— 标「未核」。）

2. **`B8` 的『窄而真』标签与其自身出处冲突 —— 方向与误杀相反（可能是过度捞回）。**
   B8 的证据引自 `memory/finagent-factor-vs-index-benchmark.md`（`modified` **2026-09-11**）；
   而它自己列的另一个出处 `memory/finagent-dtinstnet-overlay-reframe.md:13`（`modified` **2026-09-14T23:25 = 09-15**，**晚 4 天**）逐字写「**不是「窄而真的候选」**」「三条都不冻」，只保留「理解层行为洞察 + medium 层净卖回避候选」。
   ⇒ registry 采了 09-11 的旧标签、未采 09-15 的定案。**这是 registry 侧可能过宽，不是下游误杀** —— 按本片判据会落 `CONSISTENT`（没错），但若 lead 想抓「乱下论断」的反向，这里是候选。⚠ 我只核了原文与 mtime，**未核** 09-15 定案是否已被后续推翻。

3. **`B10` 有一处措辞风险，我按规则没报成 MIS_KILL，请 lead 复核。**
   `docs/allocation-engine-backtest-plan.md:28` 逐字「| **红利低波 = 防御 β** | 已证伪（Sharpe 0.62 vs 0.48，**无 α**）|」。
   我把死亡尺读作**括号里的「无 α」**（与 B10 自认的 `t≈0` 同尺）⇒ 判 `CONSISTENT`。
   但该格把**信念名**「红利低波 = 防御 β」与「已证伪」并置，粗读会读成「防御 β 信念已证伪」，而括号内数据（0.62>0.48）实际**支持**防御 β。⇒ 若不接受我的读法，`B10` 应改判 `MIS_KILL`（则三数变 5/9/0）。

4. **命名空间撞车风险（非 B 栏问题，顺手记）**：`src/agent/risk_manager.py::check_market_breadth` 与 `src/analysis/market_breadth.py::compute_daily_breadth` **同名不同物**；`docs/backlog-master-20260917.md:4690` 实测前者生产调用者 = 0。核 B14 时这是最容易把「前者死了」误读成「市场宽度死了」的位置（= 编号/命名空间撞车）。

## 逐条三数之外的细节

见 `BCHECK-OUT-1.json` 的 `death_claim` / `b_usage` / `why` / `searched` 四栏（每条 `searched` 都写明 grep 了哪些文件、哪些词、命中数，以及生产库 `factor_registry` 的**只读实读**结果）。

### 搜索面（本片统一口径）

- `src/agent/factor_registry.py` —— `DEAD_EVIDENCE`（`:70-115`）· `ROLE`（`:122-125`）· `STATES`（`:53`）· `seed()` / `annotate_dead()`（`:250-339`）
- `src/agent/factor_graveyard.py` —— `DEAD_BUY_SOURCES`（`:44-51`）
- `src/agent/factor_library.py` —— `FACTORS` 定义 + `FACTOR_DIRECTION`（`:1085-1111`）+ 因子画像 v1/v2 口径注记（`:395-486`）
- `docs/backlog-master-20260917.md` · `docs/falsified-registry.md` · `docs/*.md`（152 个）
- `~/.claude/projects/C--Users-<USER>/memory/` —— **先 `ls | grep -iE "域词"` 列名**，再 grep 正文（408 个 `.md`）
- 生产库 `<EXCLUDED_DATA_ROOT>/database/market_data.db::factor_registry` —— **`mode=ro` 只读连接实读**（46 行，未写）
- 全仓扫描：`src/ docs/ scripts/ tests/` 共 **1088** 个 `.py/.md/.json`，按 `B1..B14` 主题词 + 死语（`证伪|已死|判死|全证伪|废弃|作废|归零|无价值|不投`）配对筛

### ⚠ 本片的限度（未核就写未核）

- 只做了「下游产物把它当死没有」的**文本/状态层**核验；**没有重跑任何回测**。凡「口径是否覆盖」的判断都是**读原文**得出的，不是实测得出的。
- `B2`/`B6` 我判 `MIS_KILL` 的核心依据是**口径错配**（死因写的尺 ≠ B 的用法）；这不需要重跑，但**B2 的 t=+16.78 本身我没复算**（引自 registry 与源记忆）。
- 记忆文件我按 `modified` 时间戳判新旧；**未核** `finagent-four-charges-resolution.md`（09-13 07:01）之后是否有更新的记忆覆盖它（我 grep 了 `连板` 全域，只有 `theme-engine-leader-dead` 的 09-13 14:43 复审修正，我据此判它过期）。
