# 设计 / 设计文档 审计 —— 冲突 · 缺陷 · 落后 · 遗漏（只读取证）

> 审计者：本轮只读分片。时间 2026-09-26。⛔ 全程未编辑任何被审文件、未跑 git 写、未跑整套 pytest、未碰生产库写。
> ⚠ 引用一律 `文件:符号名`，行号只作附注（本仓规矩）。凡拿不到一手证据的，在本页末尾「未核项」里点名。
> ⚠ 本页**自己也遵守**「能派生的数写命令」—— 但被审的那些文档**没有**遵守，这正是 §3 的主因。
>
> ---
>
> ⭐ **后续状态注记（2026-09-26 夜 · 分片 `fix-caliber` 加 · ⛔ 原文一字未删）**
>
> ⚠⚠ **本节记的是【收口状态】，⛔ 不是【推翻】**（「被推翻」= 结论不成立；「已收口」= 结论成立且**之后**被修）。
> 理由：本报告写在 14:21 前后，而修复发生**在它之后** ⇒ 下一个读者会照已做完的结论重查。
>
> | 本报告的对象 | 状态 | 一手依据 |
> |---|---|---|
> | **C1 接手入口链三处互指**（本页判「CLAUDE.md 落后」） | ✅ **已收口** | `412746f`（14:49）提交正文**逐字点名**「三、入口链（**audit-design C1**）」；它改了 `CLAUDE.md`（现 `HANDOFF-20260926` 出现 **2** 次）+ 两份 `pending-decisions`。⚠ 其中一处**我未核**：`MEMORY.md` 那条索引是否也改了 |
> | **T1 ②** `MEMORY.md` 的 162/358 那条 → 本页**自己已推翻并撤回**（见 §5-T1 的删除线） | ⭐ 本页已叠层，⛔ 无需再动 | 本文件 §5-T1 |
> | **T1 ③** `AUDIT_BRIEF.md` 的 `unknown 520 / 451` | ⛔ **未核**（未复核是否已被处理） | —— |
> | C2–C6 · D1–D12 · S1–S9 · T2–T6 的其余项 | ⛔ **未核** | 本分片**没有**逐条复核它们的当前状态 |
>
> ⚠ 本表只列**我用提交名 + 文件清单核过**的；⛔ 没核过的一律写「未核」。

---

## 0. 【名字清单】设计文档都有哪些（按用途分类）

`ls docs/*.md | wc -l` = **154**（另有 5 个子目录：`audit-staleness-20260925/` · `handoff-20260925/` · `handoff-20260926/` · `openitems-triage-20260926/` · `_recon/`）。
⚠ **不按文件名，按用途分类如下**（⚠ 只列与「设计」有关的；`evidence-*` 28 份 / `verify-round*` 是**取证**不是设计，未计入）：

| 类 | 文件（代表） | 性质 |
|---|---|---|
| **A 目标/蓝图** | `objective-function.md`(L0 四层) · `full-roadmap-20260906.md` · `factor-secular-trajectory.md` | 设计意图的**最上游** |
| **B 架构图/模块图** | `ARCHITECTURE.md` · `factor-architecture-map.md` · `factor-architecture-v2/v3-20260918.md` · `factor-environment-map.md` · `capability-map.md` · `module-factor-grid-report.md` | 「一张图看懂全系统」 |
| **C 子系统设计规格** | `design-llm-factor-5layer-20260923.md` · `d5-execution-gate-spec.md` · `replay-engine.md` · `learning-loop.md` · `dynamic-constraint-evolution.md` · `factor-generation-loop-design.md` · `factor-composite-framework.md` · `token-routing.md` · `signal-vs-execution-disjoint.md` · `allocation-engine-backtest-plan.md` · `apocdata-wiring-plan-20260922.md` | 有「实现层」指向的规格 |
| **D 决策页/待裁清单** | `decision-*.md`(6) · `decisions-pending-20260919/20260922.md` · `decision-sheet-20260924.md` · `pending-decisions-20260925.md` | **入口性质**（⚠ 本类最多入口问题） |
| **E 交接/作业单** | `HANDOFF.md` · `HANDOFF-20260926.md` · `plan-20260924-sleep-round.md` · `night-run-20260925-report.md` · `agent-brief-template.md` | 每轮新增，**追加式** |
| **F 审计/裁决** | `audit-staleness-20260925/`(AUDIT_BRIEF + T-类 + D-类) · `AUDIT_BRIEF.md` · `ai-agent-structure-audit/review-20260923.md` · `falsified-registry.md` · `dead-factor-regime-symmetry.md` | 判据定义的**权威** |
| **G 记忆/教训** | `lessons-taxonomy.md` · `session-lessons-20260918.md` · `what-to-learn-avoid.md` · `methodology-audit-218.md` | 与 `~/.claude/CLAUDE.md` 的准则块**同域** |
| **H 入口/约束** | `CLAUDE.md`（**仓根**）· `C:/Users/<USER>/.claude/CLAUDE.md`（**全局**）· `.claude/skills/*.md` | **两份 CLAUDE.md 不是同一份**（见 §1-C5） |
| **I 数据/表清单** | `db-inventory.md` · `data-source-map.md` · `factor-33-inventory-20260916.md` · `revenue-source-map.md` | 数字密集，**最易腐烂** |

⚠ **不在库里的同类**：`logs/tmp_handoff/`（263 文件 / 396 个 id，`git add -A --dry-run` 报 **ignored**）· `docs/_recon/` · `D:/opensource-agent-lessons/guidelines/`（**准则的真正单一事实源，在仓外**）。

---

## 1. 冲突（两处各说什么 + 一手证据 + 谁对/待裁）

### C1 ⚠⚠ **接手入口链三处互指 —— 09-26 的作业单没被写进入口**（判：CLAUDE.md 落后）

| 处 | 逐字 | 一手证据 |
|---|---|---|
| `docs/HANDOFF.md:1` | 「**新窗口请第一句就读它**」 | 文件 mtime 09-25 11:27 |
| `docs/HANDOFF-20260926.md:1` | 「⚠ **新窗口第一句读这份**」 | mtime 09-26 13:15；`git ls-files --error-unmatch` ✅ **已 tracked** |
| `CLAUDE.md`（仓根）「交接（2026-09-25）」节 | 「新窗口先读这两份：`docs/HANDOFF.md` + `docs/pending-decisions-20260925.md`」 | `grep -c "20260926" CLAUDE.md` = **0**；`git log -1 -- CLAUDE.md` = `ff60f48 2026-09-25` |
| 记忆索引 `MEMORY.md` | 「**新窗口第一句读 `docs/HANDOFF.md`**」 | 同条 |

⇒ ⭐ **三处声明 + 一处索引，没有任何一处指向 09-26 那份**，而 09-26 那份自称是入口。
⚠ **加重项**：`CLAUDE.md` 是**被自动加载**的那一份（其余三份都要人主动去读）⇒ **读者按自动入口进来，永远读不到最新作业单**。
**谁对**：`HANDOFF-20260926.md`（最新，且它自己 §1 第 24 条已在订正 09-25/09-26 早场的结论）。
**待裁**：`CLAUDE.md` 的交接节要不要改成指向 `HANDOFF-20260926.md`（⚠ 改它 = 改仓级入口，且它昨天才被 `ff60f48` 动过）。

### C2 ⚠⚠ **`#170`/`#152` 的处方「会不会写生产库」：同一份待裁清单里两个不相容结论**

| 处 | 逐字 |
|---|---|
| `docs/pending-decisions-20260925.md`【2026-09-26 第三件】 | 「`dead_factors()` 第一句就是 `_init_db()`…+ `_migrate()`（内含 **`ALTER TABLE factor_hypotheses ADD COLUMN …`**）⇒ ⛔ **一次「只读对账」会真对生产库做 DDL/ALTER**」 |
| `docs/HANDOFF-20260926.md` §1 第 24 条 | 「⛔ **原写…这个【无条件】的说法是错的**…三条 `if` 全跳过、**一条 `ALTER` 都不执行**…⭐ 真实形状 =【**条件性安全**】」 |

**一手（我读的源码）**：`src/agent/factor_researcher.py:_migrate` —— 三条 `ALTER` **各自包在 `if "<col>" not in cols:` 里**（`components` / `logic_score` / `semantic`），且 `:SCHEMA` 逐字是 `CREATE TABLE IF NOT EXISTS factor_hypotheses`。
⇒ ⭐ **代码支持 HANDOFF 的「条件性」读法**；`pending-decisions` 的**无条件**写法与源码不符。
⚠ **两个 mtime**：`pending-decisions` **09-26 12:18** < `HANDOFF-20260926` **09-26 13:15** ⇒ 后者更新，但 **C1 说的入口指向的是前者** ⇒ ⭐ 这个冲突**不会被入口链自愈**。

### C3 ⚠⚠ **研究轨两账户「能不能下单」：`ARCHITECTURE.md` 与代码/`CLAUDE.md` 相反**

| 处 | 逐字 |
|---|---|
| `docs/ARCHITECTURE.md` `:11` `:34` `:37` `:90` `:94` `:115` `:147` | 「盘中两只『脑』分别…跑信号/**下单**」·「盘中两账户**都走 daemon 下单**」·「### 3.4 盘中 daemon 扫描循环（**猎豹真正下单的地方**）」·「`trading_daemon`(**盘中下单**)」 |
| `CLAUDE.md`（仓根） | 「**两个账户的下单入口被代码闸死**…⇒ **只产信号、不下单**。⛔ 别把 0 笔成交读成「通路坏了」」 |
| `src/simulation/paper_broker.py` 模块头 `:19-22` | 「快轨…**自 09-05 起永久降级为『研究轨』: 只产信号、不下单、不改持仓**。`place_order` 入口在此闸死」 |

**一手**：`src/simulation/paper_broker.py:FAST_TRACK_READ_ONLY = True`（`:27`）+ `FAST_TRACK_ACCOUNTS = {"main_paper","portfolio_2"}`（`:28`）。
⚠ **加重项**：`ARCHITECTURE.md` mtime = **Sep 10** —— **晚于它自己应当反映的那个 09-05 闸门 5 天**。⇒ ⛔ 不是「写在闸门之前」，是**写完之后没跟上**。
**谁对**：代码 + `CLAUDE.md`。**待裁**：无（`ARCHITECTURE.md` 该改，改法显然）。

### C4 **生死簿闸门的开关注释与代码相反（且日期也反）**

| 处 | 逐字 |
|---|---|
| `docs/ARCHITECTURE.md` §6「关键约束（铁律，勿破）」 | 「因子生死簿闸门 `RECORD_ONLY=True`（observe-first），**09-14** 自动生效挡死因子 BUY」 |
| `src/agent/factor_graveyard.py` | `FACTOR_GRAVEYARD_RECORD_ONLY = False`（`:33`）· 上方注释逐字「`RECORD_ONLY = True` 只记录不真挡(observe-first, **已弃用**)」（`:29`）· `FACTOR_GRAVEYARD_ACTIVATE_DATE = "2026-09-06"`（`:34`） |

⇒ ⭐ **值反了**（True → False）**且日期差 8 天**（09-14 vs 09-06）。⚠ 这条尤其贵：它写在标题为「**铁律，勿破**」的一节里 ⇒ 读者会把它当**当前生效的约束**。

### C5 ⚠⚠ **全局 `CLAUDE.md` 的准则块落后 3 个版本，且缺 3 条准则**（判：派生块未同步）

| 处 | 值 | 一手命令 |
|---|---|---|
| 全局块头 `C:/Users/<USER>/.claude/CLAUDE.md:63` | `<!-- agent-lessons:BEGIN **v1.3.3** teams=ask -->` | `grep -n "v1\.[0-9]\.[0-9]" ~/.claude/CLAUDE.md` |
| 单一事实源 `D:/opensource-agent-lessons/install/core.py:47` | `VERSION = "1.3.6"` | `grep -n "^VERSION" D:/opensource-agent-lessons/install/core.py` |
| 准则源目录 | **24** 个 `.md` | `ls D:/opensource-agent-lessons/guidelines/*.md \| wc -l` |
| 块内**实际列出的**编号 | `[01]…[21]` + `[teams]` | `grep -oE "^\s*- \*\*\[[0-9]+\]" ~/.claude/CLAUDE.md` |

⇒ ⭐ **缺 `22-a-delimiter-in-the-content-re-partitions-the-row` · `23-a-rule-you-wrote-must-name-where-it-applies` · `24-list-the-domain-before-you-search` 三条**。
⚠ **讽刺点**：缺的 `#24` 正是本仓记忆里反复复发的那一条（「进域先列名字再搜索」）⇒ **用户全局规则里没有这条**。
⚠ 记忆 `oss-agent-lessons-repo` 自己已写「版本单一事实源 = `install/core.py:47 VERSION`，2026-09-25 实测 `1.3.6`」⇒ **知道但没同步**。
**修法**（⚠ 有边界）：`install/core.py sync --apply`，但 ⛔ **`--agent claude` 会写用户配置**（该脚本 `core.py:1076` 逐字「改用户配置属于要人点头的一类」）⇒ **待用户点名**。

#### C5-追加 ⭐ **这个漂移【工具自己早就知道，而且一直在报】—— 只读即证**

⭐ 我发现生成器有只读子命令 `status`（`install/core.py:cmd_status`，**函数体内零写面**：只 `load_guidelines` + `print`）。实跑（⛔ 未跑 `selfcheck` —— 它有 `write_text`/`mkdir`，属「要写路径」的一类，按纪律不跑）：

```bash
cd D:/opensource-agent-lessons && python -X utf8 install/core.py status
```
逐字输出（节选，rc=0）：
```
agent-lessons v1.3.6
准则 : 24 条（来自 D:\opensource-agent-lessons\guidelines）
       [01]…[21]（21 条）· [22] 内容里的分隔符… · [23] 你造了一条判据… · [24] 进任何域之前，先列出它的名字…
------------------------------------------------------------
  claude    C:/Users/<USER>\.claude\CLAUDE.md  —— [OK] 已装（⚠ 与 guidelines 不一致，跑 sync）
  codex     C:/Users/<USER>\.codex\AGENTS.md   —— 文件不存在（未安装）
  cursor    D:\opensource-agent-lessons\AGENTS.md  —— [OK] 已装（与 guidelines 一致）
  generic   D:\opensource-agent-lessons\AGENTS.md  —— [OK] 已装（与 guidelines 一致）
```

⇒ ⭐ **这把 C5 从「静态比对」升级成「工具自报」**，三个新事实：
1. **生成器侧是好的** —— `AGENTS.md:1` 逐字 `<!-- agent-lessons:BEGIN v1.3.6 teams=ask -->` ⇒ **仓库自己的 generic/cursor 目标已同步到 1.3.6**。
   ⇒ ⭐ **所以这不是「忘了跑 sync」，而是「跑了 sync，但 claude 这个目标没跟上」** —— 位置更精确了。
2. **`codex` 目标根本没装**（`~/.codex/AGENTS.md` 不存在）—— ⚠ 我不知道那是不是有意（**未核**），仅登记。
3. ⚠⚠ **`[OK]` 这个符号在这里一义二用** —— 同一行里 `[OK]` 与「⚠ 与 guidelines 不一致」并存：
   `[OK] 已装（⚠ 与 guidelines 不一致，跑 sync）`。⇒ `[OK]` 判的是「**块存在**」⛔ 不是「**内容一致**」
   ⇒ 扫 `[OK]` 的读者（包括 agent）会把三个目标都读成「没问题」。
   ⭐ 与仓根 `CLAUDE.md` 自己那条「**状态符号一义**」是同一个病；也与准则 06（判据会不会恒真）同族 —— `[OK]` 对「漂移」方向**失明**。
   ⚠ 我据此**不把那个 `[OK]` 当证据**，判据取的是它括号里那半句。

### C6 **分钟线条数：三处各写一个不同的旧值**

| 处 | 值 |
|---|---|
| `docs/ARCHITECTURE.md` §6 | 「分钟线永不删除（**329 万条** = ML 训练数据）」 |
| `CLAUDE.md`（仓根）技能节引用 | 「样例里的分钟线 `5,104,962` 实测已 **16,626,364**（3.3×）」 |
| **实测（只读）** | `minute_bars` = **17,829,911** · `minute_bars_hist` 1,522,896 · `futures_minute` 56,632,579 |

**现算命令**：`python -c "import sqlite3;print(sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro',uri=True).execute('select count(*) from minute_bars').fetchone())"`
⇒ 329 万 → 1783 万 = **5.4×**；即便 `CLAUDE.md` 里那个「实测」值也已旧 7%。

---

## 2. 缺陷（文档说的与代码做的不一致）

| # | 文档断言 | 代码事实 | 一手证据 |
|---|---|---|---|
| D1 | `ARCHITECTURE.md`:「根部脚本 **166** 个 `.py`」 | **238** | `ls *.py \| wc -l` |
| D2 | `ARCHITECTURE.md`:「`market_data.db` **~70 表**」 | **106** 张用户表（108 含 `sqlite_*`）；`db-inventory.md` 自己写「共 **95** 表」 | `select count(*) from sqlite_master where type='table'`（`mode=ro`） |
| D3 | `ARCHITECTURE.md` §5：「10 层 **~170 模块**」 | `src/**/*.py` = **230** | `find src -name '*.py' \| wc -l` |
| D4 | `ARCHITECTURE.md` §5.4：「`src/agent/`（**52 模块** + 7 tools）」 | 顶层 **91** / 递归 **98**（tools=7 ✅ 对） | 见 §3 表 |
| D5 | `ARCHITECTURE.md` §5.6：「`src/simulation/`（**14** 模块）」 | **15** | 同上 |
| D6 | `ARCHITECTURE.md` §5.8：「`src/utils/`（**10** 模块）」 | **15** | 同上 |
| D7 | `ARCHITECTURE.md` §5.2：「`src/data/`（~**44** 模块）」 | **58** | 同上 |
| D8 | `ARCHITECTURE.md` §5.3：「`src/analysis/`（**15** 模块）」 | **17** | 同上 |
| D9 | `ARCHITECTURE.md` §5.7：「`src/replay/`（**8** 模块）」· §5.5「`src/ml/`（**7** 模块）」 | **8** ✅ · **7** ✅ | 同上（⚠ 这两条**准确**，说明作者当时确实数过） |
| D10 | `docs/design-llm-factor-5layer-20260923.md`：引 `paper_broker.py:81`（`min(Q/V*0.02, 0.02)`） | 该式现在在 `src/simulation/paper_broker.py:**102**`（**+21 行漂移**） | `grep -n "0.02" src/simulation/paper_broker.py` |
| D11 | C4 的 `RECORD_ONLY=True` / `09-14` | 见 §1-C4 | `src/agent/factor_graveyard.py:33-34` |
| D12 | C3 的「都走 daemon 下单」 | 见 §1-C3 | `src/simulation/paper_broker.py:27` |

⚠ **D1–D8 的共同形状**：`ARCHITECTURE.md` 里**一条现算命令都没有**，全部是写死的数 ⇒ 与仓根 `CLAUDE.md` 自己定的规矩（「**任何 N 个因子/N 条/N 行都不许写死** —— 要么给一行派生命令，要么显式标日期快照」）**直接冲突**。

---

## 3. 落后（旧数字；能现算的给现算命令）

| # | 处 | 文档写 | **现测** | 现算命令 |
|---|---|---|---|---|
| S1 | `objective-function.md`（`L0` 目标函数页，09-12） | 「**32** 原子因子：live=0、observing=5、wired=2、**dead=27**」·「那 **27** 个因子」 | `FACTORS`=**44** · `DEAD_EVIDENCE`=**28** | `python -c "import ast,pathlib;s=pathlib.Path('src/agent/factor_library.py').read_text(encoding='utf-8');[print(len(n.value.keys)) for n in ast.walk(ast.parse(s)) if isinstance(n,ast.AnnAssign) and n.target.id=='FACTORS']"` |
| S2 | `factor-architecture-map.md`（09-18） | 「`factor_library.FACTORS` (**33条**, 代码内 dict **:378**)」 | **44 条**，定义处 `src/agent/factor_library.py:**712**`（+334 漂移） | 见上 |
| S3 | 同上，另 **3 处** | 「**33** 个已证伪因子」（`:39` `:106` `:121`） | 同 S1 | — |
| S4 | `factor-architecture-v3-20260918.md` | 「总账 `backlog-master-20260917.md`（**198 项/未收口 130**）」 | **515 / 204** | `python -X utf8 scripts/backlog_status.py \| head -2` |
| S5 | 同上 | 「`db-inventory.md`（**95 表**/**8023 万行**/11 关联键）」 | 95 表**对**（但含 `sqlite_*` 口径差：实测用户表 106）；**行数未核** | 见 §2-D2 |
| S6 | `ARCHITECTURE.md` | 分钟线 **329 万条** | **17,829,911** | 见 §1-C6 |
| S7 | `docs/openitems-triage-20260926/README.md` | 「账本 **`docs/backlog-master-20260917.md:4529`** 的 `W32` 逐字」 | `:4529` 实为表头 `\| # \| 项 \| 状态 / 判据 \|`；**`W32` 在 `:4546`**（**+17**） | `python -c "import pathlib;L=pathlib.Path('docs/backlog-master-20260917.md').read_text(encoding='utf-8').splitlines();print([i for i,l in enumerate(L,1) if '**W32**' in l])"` |
| S8 | `HANDOFF-20260926.md` §5 | 「真实分解（五片分诊，**143 个不重复对象**）：**可执行 106** · **必须人裁 26**」 | ⚠ **106+26 = 132 ≠ 143**，且**没有第三个类** | 见下 |
| S9 | `AUDIT_BRIEF.md` 头（抢救时加） | 「内容指纹 `sha256[:16]`=…· 字节=**10468** · 行数=**129**」 | ✅ **精确复现**（见 §「没问题」） | 见下 |

⭐ **S8 溯源（一手）**：`docs/audit-staleness-20260925/DEEPSEEK-SECOND-OPINION-20260926.md:14` 逐字
「我把账本里的 **200 项**按性质分了类：可执行 **106** 条 · 必须人裁 **26** 条 · **其余为记录类**。」
⇒ ⭐ **源里是 106 + 26 + 其余 = 200**；`HANDOFF` §5 把「**其余为记录类**」丢了、把分母换成「**143 个不重复对象**」
⇒ 读者会得到「143 被 106+26 分完」的**伪完备**印象。⚠ **143 的出处我未找到**（见未核项）。
⚠ 另一路交叉证据：`backlog-master-20260917.md:W32` 给的是 `T-真 106`（**真的问题**类），与「可执行 106」**可能同源但口径不同** —— ⚠ **未核**。

### ⭐ 做得好的一处（反例，值得保留）
`HANDOFF-20260926.md` §0 的**四条现算命令**：第①条我实跑过 —— `python -X utf8 scripts/backlog_status.py` **rc=0**，输出逐字
`📋 总账状态机 —— 515 项 / 未收口 204 项`，且它**自己写明**「⛔ 别引用本页写死的数」。
⇒ ⭐ **它的写死数（500/202）确已过期（→515/204），但因为给了命令 + 明确禁止引用，这个过期是【无成本】的** —— 与本页 §2/§3 其它文档形成对照。

---

## 4. 遗漏（子系统 ↔ 设计文档 对照表）

⚠ 做法：先从 `src/` **列包**（⛔ 不猜名字），再问「每个包在哪份设计文档里被描述过」。

| 子系统 | 模块数（实测） | 被哪份设计文档描述 | 判定 |
|---|---|---|---|
| `src/agent/` | 顶层 91 / 递归 98（+tools 7） | `ARCHITECTURE.md` §5.4（数错，见 D4）· `design-llm-factor-5layer` · `d5-execution-gate-spec` · `dynamic-constraint-evolution` | ⚠ **有文档**，但 **~91 个模块里被逐条描述的不到一半** |
| `src/data/` | 58 | `data-source-map.md`(37KB) · `db-inventory.md` · `data-source-schedule-audit` | ✅ 有 |
| `src/analysis/` | 17 | `ARCHITECTURE.md` §5.3 · `factor-environment-map.md` | ✅ 有 |
| `src/simulation/` | 15 | `ARCHITECTURE.md` §5.6 · `live-trading-manual.md` · `d5-execution-gate-spec.md` | ✅ 有 |
| `src/replay/` | 8 | **`replay-engine.md`（专门一份）** | ✅ **最好的一例** |
| `src/ml/` | 7 | `ARCHITECTURE.md` §5.5 · `.claude/skills/ml-training.md`（⚠ **扁平型，未注册，须 Read**） | ⚠ 设计只在 skill 里 |
| `src/utils/` | 15 | `ARCHITECTURE.md` §5.8 | ✅ 有 |
| `src/cli/` | 9 | `ARCHITECTURE.md` §5.1 | ⚠ 仅一段 |
| `src/web_server.py` + `src/web/` | 1 + 0 | `ARCHITECTURE.md` §5.9（「20+ API 端点」）· `.claude/skills/dashboard.md` | ⚠ **没有专门的 API 规格页**；⛔ `src/web/` 里 **0 个 `.py`**（只有 static） |
| 根脚本 | 238 | ⛔ **无任何文档** | ⚠ 见下 |

⭐ **本类最该记的一条**（不是「某子系统没文档」，而是**没有契约**）：
> 仓根有 **238 个 `.py`**（回补/回测/诊断/采集器），**没有任何一份文档**定义「根脚本 vs `scripts/` vs `src/`」的**收纳规则**。
> ⇒ ⚠ 后果可观测：`docs/openitems-triage-20260926/gapfix-2.json` 逐字记着一处**由此产生的定位错误** ——
> 「`backfill_valuation_universe.py` 在【**仓根**】（⛔ 不在 `scripts/`，行内引的 `scripts/` 前缀是错的）」。
> ⇒ ⭐ 这是「**遗漏**」类里少见的**能追到真实伤害**的一条：**没有归属规则 ⇒ 引用者按惯例猜目录 ⇒ 引错**。

---

## ⭐ 5. 我这一类【漏掉的问题类型】（第三问）

⚠ 上面的「冲突/缺陷/落后/遗漏」是按**单个对象**切的。以下 6 类是我认为**这四类盖不住**的，每类**至少一个本仓实例**（没有实例的不写）：

### T1 派生块 / 派生索引 **与单一事实源不同步**（实例 = C5）
特征：**每一处看起来都正常** —— 块里 21 条准则条条有据、格式完整，**没有任何一处「像坏了」**。
⇒ ⭐ 只有把「**它的单一事实源在哪**」找出来量，才看得见。本仓**两个实例**（⚠ 原写三个，其中一个经复量后撤回，见下 ②）：
① 全局 `CLAUDE.md` 准则块 v1.3.3 vs `VERSION` **1.3.6**（缺 3 条）；
② ~~`MEMORY.md`（唯一自动注入的索引）说「另有 **162** 个未列入（共 **358**）」而 `HANDOFF.md` 实测 **397**~~
   ⇒ ⛔ **本条【已被我自己复量推翻，撤回】** —— 我原样引了 `HANDOFF.md` 的「MEMORY.md 那句已过期」**而没有复量**（⚠ 正是 `HANDOFF` §1 第 24 条自己那条判据要防的错）。复量结果见 §「没问题」N13：**该 stats 行有自动刷新机制，现盘上 414 与工具输出逐字一致** ⇒ **它自 09-25 起已被修好，不再是实例**。
③ `AUDIT_BRIEF.md` 注释里的 `unknown 520 / 451`（HANDOFF 标未核）。
**判据**：*这份文档有没有一个「它由谁生成」的声明？有 ⇒ 去量那个生成器的当前值，⛔ 别读文档里的数。*

### T2 **交接/作业单是追加式生长，没有「谁取代谁」的登记**（实例 = C1）
本仓已有「带日期的历史实例要保留」的规矩（✅ 对），但**没有配套的「当前生效入口」指针**。
⇒ 结果：`HANDOFF.md`(09-25) · `HANDOFF-20260926.md`(09-26) · `pending-decisions-20260925.md`(09-25，含 09-26 追加节) **三份都自称入口**。
**判据**：*新增一份交接单时，有没有**同一个提交**里改掉旧那份的「第一句读我」？* 没有 ⇒ 入口数会随轮次**单调增长**（准则 13 的形态）。

### T3 **同页「叠层订正」⇒ 相反结论并存，读到的哪一条由【位置】决定**（实例 = C2）
本仓规矩「历史实例保留」+「订正写在格尾/文末」⇒ 一份文件里可以同时存在**结论 A** 与 **⛔ 结论 A 是错的**。
⚠ 危险不在「保留」，而在**推翻它的那句长在别处**：C2 里，推翻 `#170` 那句在 `HANDOFF §1#24`，而**入口指向的是 `pending-decisions`**。
**判据**：*一条结论被推翻后，「推翻它的那句」是否落在**原结论的同一页**？* 不在 ⇒ ⭐ **需要的是条目级的「当前口径」指针，不是靠读者读到第几行**（本仓准则 19 的读法要求，在这里会失效）。

### T4 **文档公布的「现算命令」本身没有守则**（本仓有「验脚本七条守则」，文档侧是空的）
实测两个方向都有样本：
- ✅ **正面**：`HANDOFF-20260926.md` §0 四条命令**可跑**、且明写「⛔ 别引用写死的数」⇒ 数过期**零成本**。
- ⛔ **反面**：`ARCHITECTURE.md` · `factor-architecture-map.md` · `objective-function.md` **一条命令都没有**，全是写死的数 ⇒ **必然腐烂，且已全部腐烂**（§2/§3 共 14 处）。
**判据**：*文档里每一个数，能不能回答「从哪来、怎么重算」？* 答不出 ⇒ 它是**快照冒充当前值**（仓根 `CLAUDE.md` 自己已写死这条规矩，而 `ARCHITECTURE.md` 没执行）。

### T5 **「设计已定 / 未部署」的可见性不对称**
- ✅ **正面**：`docs/d5-execution-gate-spec.md` §九 逐字「**D5 接线到生产** ⛔ 未做，且【故意】」+「消费者审计 ✅ 独立通路确认『只有它自己』」+「对线上行为的影响 ⛔ 零」⇒ **规格页自报部署状态**，另附 `tests/test_d5_execution_gate.py` 逐字「**没有任何消费者**（不接生产）」。
- ⛔ **反面**：`docs/design-llm-factor-5layer-20260923.md`（**30KB**，五层设计）**没有「实现状态」一节** ⇒ 除 D5 外的**四层到没到代码，文档里无从判断**（⚠ 我只核到「没有该节」，**没核那四层是否真无实现** ⇒ 见未核项）。
**判据**：*读一份设计规格，能不能在不读代码的前提下回答「它现在生效吗」？* 答不出 ⇒ 它会被下游当作**已生效**引用。

### T6 **「权威关系登记页」自己犯了它要防的错**（实例 = S7）
`docs/openitems-triage-20260926/README.md` 做的事**完全正确** —— 它主动声明「⛔ 本目录不是权威」「三套分类不可相加、不可顶替」、「权威 = `audit-staleness-20260925/`」。
⚠ **但它引权威时用的是行号 `:4529`，而 `W32` 已在 `:4546`（+17）**。
⇒ ⭐ **一份专门用来防「读者走错路」的页，用了一个会漂的引用方式** —— 而本仓规矩逐字是「引用一律 `文件:符号名`，行号只作附注」。
**判据**：*这份文档要求别人怎么做引用？它自己做到了吗？*

---

## 未核项（+ 原因）

1. **`HANDOFF-20260926.md` §5 的「143 个不重复对象」出处** —— ⚠ 未核。查过：`docs/openitems-triage-20260926/*.json` 全 15 个文件、两份 `pending-decisions`、`DEEPSEEK-SECOND-OPINION`，**143 未出现在任何一处**；`triage-A/W/U` 实测 25+19+8=**52**，`classify-open-*` 实测 57+54+85=**196**（⚠ 这两个数与 HANDOFF §2 自报**逐字相符** ✅）。⇒ 143 与 106/26 的关系**判不了**，因此 §3-S8 我只报「132≠143 且缺第三个类」，⛔ **不写「HANDOFF 错了」**。
2. **`db-inventory.md` 的「8023 万行」** —— 未核。⚠ 逐表 `count(*)` 需遍历 106 张表且含大表（`futures_minute` 单表 5663 万行），超本次只读取证预算。
3. **`ARCHITECTURE.md` §5 里其余写死数**（`strategist` 13 策略 · `factor_backtester` 10 闸门 · `signal_engine` 4 层 · `tools/registry` 13 工具 · `llm_client` 8 provider · `models` 28 ORM / `repositories` 13 repos · `scheduler` 4 事件 · `chase_filters` 6 道 · `DualPortfolioManager` 5 铁律 · `~170 模块` 的分层明细）—— ⚠ **未逐个核**。原因：每个都要先定位「那个数由哪个对象产生」，本次只核了包级模块数（§2-D4..D9）。⇒ ⛔ **不写「这些也错」**。
4. **五层设计里除 D5 外四层「是否真无实现」** —— 未核。我只核到 `design-llm-factor-5layer-20260923.md` **没有实现状态一节**（§5-T5 的反面样本），⛔ 没去 `src/` 逐个找它们的落地符号。
5. **`ARCHITECTURE.md`「09-14 自动生效」那半句的原始出处** —— 未核。我核到的是**代码里没有 09-14**（`FACTOR_GRAVEYARD_ACTIVATE_DATE = "2026-09-06"`），但**没有**去追「09-14 是不是另一个开关的日期」（`hunter_strategy.RECORD_ONLY_AGGRESSIVE` 存在且 = `True`，⚠ 但它没有日期常量）。
6. **另一并发会话是否正在改这些文件** —— ⚠ 未核。`HANDOFF` §1 第 18 条说「09-26 我在自己的两条提交之间发现一条不是我做的」。我全程只读、**没有**在读数前后各查一次 `git log`。⇒ ⭐ 我的读数绑定的 HEAD = **`9cd7062`（2026-09-26 14:07:14）**，⚠ 以本页为准复算时请核该 sha。

---

## 我认为【没问题】的（⚠ 也写）

| # | 对象 | 为什么判「没问题」 | 一手证据 |
|---|---|---|---|
| N1 | `docs/audit-staleness-20260925/AUDIT_BRIEF.md` 的**抢救头部指纹** | ✅ **精确复现**，三个数全对：`sha256[:16]` **需按 LF 归一**后才等于 `b571f4b12bf85941`；`11435 − 839(头) − 128(CRLF) = **10468**` 与声明**逐字节相等**；行数 128+1 = **129** | `python -c "import hashlib,pathlib;b=pathlib.Path('docs/audit-staleness-20260925/AUDIT_BRIEF.md').read_bytes();i=b.find(b'---\r\n');print(hashlib.sha256(b[i+5:].replace(b'\r\n',b'\n')).hexdigest()[:16], len(b[i+5:])-128)"` → `b571f4b12bf85941 10468` |
| N2 | 同上，**「正文逐字未改」这句** | ✅ 成立（N1 的哈希就是逐字未改的**充分**证据 —— 一个字节不同哈希就变） | 同上 |
| N3 | `docs/openitems-triage-20260926/README.md` 的**权威关系表** | ✅ 做法正确：主动声明「⛔ 本目录不是权威」「三套**不可相加、不可顶替**」，并给「什么情况引哪一套」。⚠ 唯一瑕疵是它自己的行号引用（S7），**那是引用格式问题，不是判断问题** | 读全文 4KB |
| N4 | `docs/d5-execution-gate-spec.md` §九 | ✅ 自报「未接线 / 对线上行为影响零 / 消费者审计只有它自己」，且**与测试文件逐字一致**（`tests/test_d5_execution_gate.py:5`「没有任何消费者（不接生产）」） | 两处对照 |
| N5 | `docs/decision-coverage-floor-20260919.md` | ✅ 标题下第一段就写「**状态：✅ 已裁决并已实现（2026-09-25 复核确认）—— 本页已不是待办**」⇒ 未挂在待裁里（本仓 `work-style-decided-but-still-flagged-pending` 那类病**在这份上不成立**） | 读 `:1-6` |
| N6 | `python -X utf8 scripts/doc_consistency_check.py` | ✅ **全部一致**（检查 3 处显式声明：`work-style-*` 89 条 · R 规则 13 条 · 错误类型 13 类）。⚠ 但它**只对显式声明**，本页 §1/§2/§3 的 20 项它**一处都不管** ⇒ ⛔ 别把「它绿」读成「文档没冲突」 | 实跑，rc=0 |
| N7 | `pending-decisions-20260925.md` 对 `factor-architecture-map.md` 的**订正** | ✅ **订正方向正确**：该 map **逐字**写「JSON **3** 条」而实测 **32** 条。⚠ 且它引的 `:109` **行号也准确**（我核过那一行就是这句） | `sed -n '109p' docs/factor-architecture-map.md` + `json.load('docs/factor-resurrection-registry.json')['factors']` = 32 |
| N8 | 同一张 map 的另三个数 | ✅ **准确**：`DEAD_EVIDENCE` **28**（声明 28）· `DEAD_BUY_SOURCES` **6**（声明 6）· `factor_resurrection_registry` 死因 **6 类**（声明 6）。⇒ ⭐ **同一行里 4 个数，3 个对 1 个错** —— 正因如此「抽样看起来没问题」不可靠 | `ast` 解析 `factor_registry.py:100` / `factor_graveyard.py:46` / `factor_resurrection_registry.py:37` |
| N9 | `HANDOFF-20260926.md` §0 的现算命令 | ✅ 可跑（第①条实跑 rc=0）；⚠ 其写死基线 500/202 **已过期**为 515/204，但**文件自己禁止引用** ⇒ 过期**无成本** | 实跑 |
| N10 | `src/simulation/d5_execution_gate.py` 存在且与规格同口径 | ✅ `P_MAX_DEFAULT = 0.10` 与 `d5-execution-gate-spec.md`「`P_max` 默认 10%」**一致** | 两边对照 |
| N11 | `pending-decisions` 声称的 `mechanism_defaulted` 修法 | ✅ **已在代码里**（`src/agent/factor_env_map.py:106`），且该文件 `:52` 注释与之一致 | `grep -n mechanism_defaulted` |
| N12 | 仓根 `CLAUDE.md` 与全局 `CLAUDE.md` 的**分工** | ✅ 两者**不冲突**：仓根 = 项目上下文/双账户/命令/skill 注册面；全局 = Wigolo + gstack + 工程准则。**唯一交叉点**是「skill 注册面」（仓根 §Available Skills ↔ 全局 §gstack 的 `/browse`）—— ⚠ 两处说法**一致**（都要求先看系统提示的 skill 清单）。⛔ 真正的冲突不在分工，在**全局块自身的版本与源不同步**（C5） | 两文件全文对照 |
| N13 | ⭐ **记忆索引的 stats 行有自动刷新机制，且现盘上一致** | ✅ 工具自报 `记忆文件 **414** 个 / `MEMORY.md` 点名 **230** / 未点名 **184**`，与 `MEMORY.md` 盘上 MARKER 行逐字（`另有 **184** 个…（共 **414** 个）`）**完全一致** ⇒ **无漂移**。⭐ 且我核过一个**看起来像冲突**的数：`ls *.md \| wc -l` = **417** vs 工具 **414** —— ⛔ **不是矛盾，是口径**：`scripts/gen_memory_index.py:57-58` 逐字排除三个索引文件本身（`MEMORY.md` / `MEMORY-FULL-INDEX.md` / `MEMORY-INDEX-B.md`）⇒ **417−3 = 414** 恰好相等。（⚠ 我若不复算这一步，就会报一条**假冲突** —— 本仓 `work-style-flip-same-caliber`「跨口径只能叫口径变化」） | `python -X utf8 scripts/gen_memory_index.py --check`（⚠ 该脚本 `--check` 自述「**只报告不写**」，写面只在 `gen`/`_refresh_marker` 里） |
