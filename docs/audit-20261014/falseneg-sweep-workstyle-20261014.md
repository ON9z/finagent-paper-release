# 假阴性补扫 —— 【work-style 准则族】的过度概括复查（2026-10-14）

> 问句（lead 2026-10-14 裁定）：**「这条准则是否从单一事故过度概括 ⇒ 把本该放行的情形也挡了」**
> （⛔ 不是「这条准则对不对」）。
> **硬约束**：只读记忆文件 · ⛔ 不改任何 `work-style-*` · ⛔ 不改 src/闸/账本 · ⛔ 不写生产库 · ⛔ 期货不做。
> **产出**：本文件（新建）。⛔ 未改 `falseneg-sweep-nonmc4-20261014.md`。

---

## 0. 结论（一句话）

**120 件里，9 件「会挡住本该放行的情形」**（过度概括成立：**7 件强/中 + 2 件弱**），**108 件「否」，3 件「判不了」**。
⚠ **本族整体健康**：大多数准则是**测量式/复核式**（只加测量，⛔ 不禁止动作），结构上不可能挡住任何放行；
真正会挡的只有两类 —— **「绝对禁令式」（`⛔一律/永远/必须`）** 与 **「单一场景判据式」**。
**最强 3 条**：`log-is-not-result`（与 `table-stop-may-be-observation-face` 逐字相抵）·
`fix-must-move-something`（与本仓预防性守卫相抵，且**它自己 09-30 订正过**）·
`intermediary-eats-signal`（`|` 后禁读 `$?`，误伤 `cmd | grep -q` 的合法 rc）。
⚠ **lead 点名的四族**：①**命中**（`fix-must-move-something` 是本族一次**已被作者自己捕获**的实例）·
②**命中**（9 条里 **6 条**是「不做」式禁令）· ③**未坐实** · ④**未坐实**（③④ 详见 §5）。

---

## 1. 分母（⚠ 含一次**口径订正**，准则 08/29）

| 量 | 数 | 怎么来的 |
|---|---|---|
| `work-style-*.md` 总数 | **170** | `ls -1 work-style-*.md | wc -l` |
| 带负/批评标记（推翻\|翻转\|证伪\|订正\|被否\|判败\|虚假\|伪\|FAIL\|失败） | **120** | 与 `falseneg-sweep-nonmc4` §2 **同一把尺子** |
| 其中被 `nonmc4` 的「非 MC-4/factor」**反筛**掉的 | **57** | ⚠ 只因全文**顺带提过** `factor/因子/MC-4/蒸馏`（多是**举例**，不是主题） |
| 我第一轮实际逐条读的 | **63** | = 120 − 57（⚠ lead 给的 55 是估数；差 8） |

⚠⚠ **口径订正（我自己抓的）**：我最初按 `nonmc4` 的**残余候选表**取 work-style 子集 ⇒ 得 **63**，
但那个「排除 MC-4/factor」那一步**是为【判决型记忆】设计的**，对【准则】没有理由 ——
一条讲 `guard` 的准则顺带提一次 factor，仍是**准则域内**。
⇒ 本报告**已补齐**：**§2 = 63 件（逐条读 description+首节+How-to-apply）**，
**§2b = 另 57 件（仅读 description，判据基础较弱，已逐行标注）**。两段合起来 = **120 件**。

---

## 2. 逐件表 A（63 件：**读过** description + 首节 + `How to apply` 头部；「是」的 7 件另**整份 grep 过豁免词**）

列 = `文件名 | 事故出处 | 过度概括形状 | 会挡住? | 判据`

| # | 文件 | 事故出处 | 过度概括形状 | 会挡住? | 判据 |
|---|---|---|---|---|---|
| 1 | `a-rule-not-on-a-path-is-not-a-rule` | 2026-09-29 一夜两次违反 pre-commit ASCII-only | 「不在自动通路上的断言=不存在」 | 否 | 文件自带两条出口：`不能从「没进钩子」推出「忘了接」` + `第一步⛔不是去接线，而是先看现在允不允许改机制` |
| 2 | `arg-is-not-the-write-set` | 2026-10-09 qfq 回补写出窗口外 +939 行 | 要求读每个缺口分支的锚点 | 否 | 纯测量式 |
| 3 | `ask-deepseek-is-action-triggered` | 2026-09-26 用户批评；DeepSeek 推翻 3 处落地形状 | 「凡自定实现形状…动手前先问」 | 否 | 自带 `判「不需要问」也要写下理由` ⇒ 与用户「显然题⛔不许问，自己判+写明依据」**相容**（⛔ 不是相抵） |
| 4 | `brief-template-must-be-used` | 2026-09-20 建了 template 却零引用 | 「派 agent 前**必须**过六节模板」 | **是**·弱 | 47 行全文豁免词 **0 命中** ⇒ 派 1 行只读 agent 也被强制六节 = 纯开销 |
| 5 | `cell-split-redefines-status-column` | 2026-09-24 A63 被 4 个裸竖线翻转 | ⛔ 正文绝不写竖线 | 否 | 规则**自带合法替代形状**（写「竖线」二字 / `U+007C`） |
| 6 | `closure-claim-scope-vs-sites` | 2026-10-02 D3「等待循环」scope 过宽 | 作用域词须与站点数对上 | 否 | 纯测量式 |
| 7 | `column-identity-needs-the-header` | 2026-10-07 状态取到第 3 格；10-10 `[-2]` DB 参数 | 按声明的名字表取名 | 否 | 纯测量式 |
| 8 | `commit-gate-ladder` | 2026-09-25 三道 pre-commit；10-01 TOCTOU | 「只 stage 自己的路径」 | 否 | 规则自带例外（`--no-diff` 刷新快照 + `git add snapshot`） |
| 9 | `constant-evidence-cannot-decide-the-change` | 2026-10-03 qfq：拿消费侧 6 处过滤论证基金段塌陷 | 「变化前后读数相同的证据判不了这次变化」 | 否 | ⭐文件**自带修订节**（同一不变量换成**对照组**用就是判别器，`与开头不矛盾——它管的是【用法】`）⇒ carve-out 在件内 |
| 10 | `correction-sibling-in-same-artifact` | 2026-10-07 addendum 键 | — | **判不了** | 只读 description+首节；「同处一份产物」是否排除 append-only 账本（本仓正要求 in-cell 订正）**未读到** |
| 11 | `counting-guard-must-assert-its-floor` | tokenize 丢空白，16→1 hits 仍全绿 | 数出来的闸须断言下界 | 否 | 纯测量式 |
| 12 | `criterion-scope-from-modifier` | 2026-09-25 S4 撤回 95/67 | 判据作用域由修饰语定 | 否 | 纯测量式 |
| 13 | `decision-update-process` | 2026-10-07 用户**逐字**定的五步 | 「更新裁决/设计/推荐」一律走五步 | 否 | ⭐是**用户原文**，⛔ 不是我的概括；且自带 `判「不需要问」也要写下理由` |
| 14 | `env-claims-need-env-crosscheck` | 2026-10-02 #211 与 planner.py:36 逐字同错 | 环境断言用环境本身复核 | 否 | 纯测量式 |
| 15 | `explain-anomaly-mechanism-not-phenomenon` | 2026-09-20 四层 | 追到机制行 + 可证伪预测 | 否 | 纯测量式 |
| 16 | `facts-fed-to-outsider-need-selfcheck` | 2026-09-28 ETF 溢价口径；1 实例下类结论 | 喂外部前自核事实 | 否 | 纯测量式 |
| 17 | `feed-test-syntax-error-masquerades-as-red` | 2026-09-27 8 条红全是 SyntaxError | 喂靶后看红了几条/哪条 | 否 | 纯测量式 |
| 18 | `fix-class-then-regrep` | 2026-09-20 改第 28 行、漏第 14 行 | 修一类后全文 grep 复查 | 否 | 纯测量式 |
| 19 | `fix-must-move-something` | 2026-09-27 `sina_prefix` 920 段「修了也无收益」 | **「当前数据上无可观测变化 ⇒ 别修，且比不修更坏」**（**注入用的 description 无豁免**） | **是** | ⛔ 与 `guard-wrong-missing-value`（预防性守卫，当前数据零收益）相抵；⭐**文件自己 09-30 订正过**（`:59` `不是「永远不可达」，而是「还没轮到」`+`有到期日的修复`）—— **但注入走的是 description，那半没带** |
| 20 | `flip-same-caliber` | 2026-09-16 三次跨口径当翻转 | 翻转须同口径 | 否 | 测量/命名式 |
| 21 | `freeze-the-file-shards-read` | 2026-09-26 分片边界漂移 | 「派片期间**冻结**那个文件」 | **判不了** | 未读全；它与 `parallel-sessions-share-worktree`（同文件并发写**是被允许的**）是否冲突**未读到裁决** |
| 22 | `global-switch-first` | round-8 七轮深度测量全叠在错前提 | 顺序=全局开关→代码→数据 | 否 | 触发器**已限定**为「下『X 失效/没跑/覆盖不全』结论前」 |
| 23 | `guard-deletion-needs-reachability` | 2026-09-29 外部复核推翻「12 条都不能删」 | 「答不出四判据任一 ⇒ 保留」 | 否 | ⭐它**就是**对过度概括（「出处新鲜⇒不能删」）的**修正件**；判据③给了回收路径 |
| 24 | `guard-satisfied-by-the-claim-itself` | 2026-09-28 `defect_claim_gate: absence` 子闸 | 量词须紧邻查询动作 | 否 | ⭐**它量过爆炸半径**（1473 语料：新拦 16 条 2.1% / 邻近版 15 条 1.9% 且保留合法形态） |
| 25 | `guard-shape-default-deny` | 2026-09-20 `freshness_sentinel` 38 张零覆盖 | 「守卫的形状**必须**默认拒绝」 | 否 | ⭐文件**自己**点名过拦风险（`「所有已登记表都必须被扫到」= 过度声明 ⇒ 会反过来挡住合法登记`）+ 预填 day-1 基线法 |
| 26 | `guard-wrong-missing-value` | 2026-09-20 #104 `turnover` 被伪造成 `0.0` | 先实测上游吐什么缺失值 | 否 | 纯测量式（⚠ **它正是 #19 会挡掉的那种预防性修复**） |
| 27 | `handoff-cost-must-stay-flat` | 2026-09-29 锚点 993,873B / 190 块 | 接手成本须不随轮次上升；修法=定长+**旧内容归档不删** | 否 | 有修法（定长指针 + 归档）⇒ 分层不是删，不挡动作 |
| 28 | `identifier-name-is-not-its-scope` | `recommend-content-wrap` 差点下假订正 | 判「在不在里面」只读结构 | 否 | 纯测量式 |
| 29 | `intermediary-eats-signal` | 2026-09-26 `$?` 被 `tail` 吞；10-01 第三天再犯 | ⛔**「这行命令里只要出现 `|`，就不许在它后面读 `$?`」** | **是** | 豁免词唯一命中 `:158` 讲的是**另一条子规则**（head vs 下断言），**不覆盖本禁令**；合法反例 = `if cmd | grep -q pat; then`（要的正是 grep 的 rc；`PIPESTATUS[0]` 那条替代法在这里不可用） |
| 30 | `itick-nine-errors` | 2026-09-17→18 itick 抢拉连犯 9 错 | 三条根因 | 否 | 纯测量式 |
| 31 | `label-field-cannot-date-the-event` | 2026-10-04 PEAD「入场锚晚 1 交易日」 | 「⛔ 不能用标签字段判事在何时」 | 否 | 前置是一问（`这字段量的是那个事本身，还是它的标签？`）⇒ 当字段**就是事件自身的时戳**时不触发 |
| 32 | `ledger-fullseries-recon` | 2026-09-17 单日看差异永远停在「可能」 | 判污染须全序列逐日对账 | 否 | 纯测量式 |
| 33 | `log-is-not-result` | 2026-09-18 itick 上连错 6 次（全同源） | **「有库表的状态**一律** COUNT 库」「结果**永远**问库」** | **是** | ⭐与 `table-stop-may-be-observation-face` **逐字相抵**（后者 `:25`：`这条【修订】了 …适用面：那句「结果永远问库」成立，⚠ 但「库」答的是【这条管道过滤后】的结果`）；而 #33 全文**未引用**它（`grep -c 观测面` ⇒ **0**）。豁免词 4 命中**全讲 UTF-8 合法性**，与本条无关 |
| 34 | `long-txn-across-io-starves-writers` | 2026-09-21 tqsdk 长事务饿死写者 | 提交粒度 = 写锁持有时长 | 否 | 纯测量式 |
| 35 | `lookup-miss-masquerades-as-false` | 2026-10-08 日历 `is_trading_day('字符串')` 全 False | 全同值输出 ⇒ 先怀疑量具 | 否 | 纯测量式 |
| 36 | `no-regression-must-be-measured-old-vs-new` | A117 用 diff 级推理冒充「无回归」 | 无回归 = 拿改动前那版同参实测比 | 否 | 纯测量式（⚠ 与 #9 的**表面**张力已由 #9 自带的「用法」修订节解除） |
| 37 | `one-sided-assertion-blind-to-loosening` | 2026-09-20 `_calib_universe_ratio.py` 只断言 `fp==0` | 判据（双向夹逼）安全；**理由句**「危险方向**恰是**放松」为绝对式 | 否 | 它本身**就是**家族①的修法（双向都测）⇒ 不挡；⚠ 仅**理由句**对「止损类闸」过概括（那类危险方向是误杀），**判据不变** |
| 38 | `outside-git-index-needs-backup-before-every-write` | 2026-09-27 `MEMORY.md` 被清成 183 字符 / 4 行 | 「任何改它的脚本必须先备份 + 同一次调用」 | 否 | 成本极低且有实测实伤 |
| 39 | `parallel-means-table` | 2026-09-18 用户要求把并行手段纳入机制 | 五手段触发判据表 | 否 | **授权式**（开并行）；⚠ 它**缺**用户明文前置「并行前先问」（那条在 `CLAUDE.md`/`teams-authorization-standing`）——**缺口在别处，不是过概括** |
| 40 | `parallel-sessions-share-worktree` | 2026-09-25 两会话同账本；09-26 一天两次 hunk 被卷 | 「保护来自共享工作树 + git 线性历史」 | 否 | 事实陈述；⚠ **它**是 #21 冻结式可能误伤的那一方 |
| 41 | `patch-the-tested-object` | 2026-09-26 一天三个变体 | patch 的对象须 = 被测对象 | 否 | 纯测量式 |
| 42 | `point-in-time-vs-state` | 2026-09-29「分支债=0」其实是 16/19 | 「刚做完量的数=时点量，⛔ 不是状态量」 | 否 | ⭐文件给了完整修法（`要写成状态，必须再量一次（且中间没有别的提交/写入）`）⇒ 纪律不是禁令 |
| 43 | `powershell-ascii-and-msys-pathconv` | 2026-10-13 迁移 C:→D: 各踩一次 | 「本机 .ps1 **一律**纯 ASCII」 | 否 | **自带合法替代**（UTF-8 带 BOM / `MSYS_NO_PATHCONV=1` / `//E`） |
| 44 | `quantized-baseline-detects-corruption` | 2026-09-26 百分比字段写坏 100 倍、逐行看不出 | 用邻格平坦性当基线 | 否 | 纯测量式 |
| 45 | `reconcile-prior-audit-verdicts` | 2026-09-26 77 个 `stale` 里只剩 2 条真待办 | 先对旧审计 verdict 与账本取交集 | 否 | 纯测量式 |
| 46 | `removal-needs-dependents-census` | 2026-10-08「33% 废动作⇒排除」**用户照批了**，而它是 1252 只基金唯一覆盖路径 | 删前先量「谁靠它活」 | 否 | ⭐它**本身就是**对过度概括（「混进来了⇒可以拿掉」）的修正件 |
| 47 | `requirement-in-doc-is-not-implemented` | 2026-10-01 A61 拿「规范里逐字写着」当实现证据 | ⛔ 不许拿文档里的字当「做完了」+ **镜像** | 否 | **两向共用一条**（要一个输入让实现变红）；纯规范项本来就不该收口成「已实现」 |
| 48 | `reverify-must-not-trigger-the-ban` | 2026-09-29 连发 8 次触发 eastmoney 封禁（200→000） | 复测前先看源有没有封禁机制 | 否 | 纯测量式 |
| 49 | `scope-resolution-must-use-ast` | 2026-09-26 缩进启发式对「已结束的嵌套块」失明 | **「一律用 ast，⛔ 禁止任何启发式」** | **是**·弱 | 79 行全文豁免词 **0 命中** ⇒ 快速近似、`ast` 不可得的场合被一并禁掉 |
| 50 | `selfcheck-zero-findings-is-not-clean` | 2026-09-29 四问犯三问，**三件全是外部抓的** | 用外部通道当期命中数校准自查 | 否 | 纯测量式 |
| 51 | `silent-drop-confident-total` | 2026-09-19 一小时内 4 次（我×2 + 两 agent + 一脚本） | 比率变了先拆分子分母 | 否 | 纯测量式 |
| 52 | `status-cell-natural-language` | 2026-09-24 `_is_done` 子串匹配藏掉 `C3`/`C8` | 读首标记 + 无标记默认拒绝 | 否 | ⭐**在 410 条【正确总体】上量过 delta** 才改 |
| 53 | `status-glyph-one-meaning` | 2026-09-19 A7/A8 用 `✅` 标「已授权」 | 一个符号一个语义；修法=**改文案** | 否 | 修法明确且**⛔ 不许改消费侧 `DONE_MARKS`** ⇒ 域界定清楚 |
| 54 | `table-stop-may-be-observation-face` | 2026-10-02 账本 58「anomaly 自 09-04 起不再产 BUY」 | 库表 = **被过滤之后的观测面** | 否 | ⭐它是 **#33 的修订件** ⇒ 家族①在本仓**有**自愈实例 |
| 55 | `tier-not-delete` | 2026-09-18 用户当场抓「这些是没有问题吗？为什么删了？」 | **「『削减』的默认手段是分层，不是移除」** | **是**·弱 | 70 行豁免词 **0 命中**；对**确已死**的内容也不删 ⇒ 归档类单调累积（准则 13/26 的形状） |
| 56 | `timestamp-each-subtask` | 2026-09-18 用户追问 3 小时做了什么、我答不出 | 每完成一子任务记一次时刻 | 否 | 成本极低 |
| 57 | `tool-layer-degradation-not-absence` | 2026-09-25 MCP 两 fetch 各静默 1800s；搜索池 `pool_collapsed` | 降级 ≠ 没有；判未核须写失败通路+替代通路 | 否 | 纯测量式 |
| 58 | `transcript-human-vs-agent-messages` | 2026-09-23 我给的判据被**两个队员各自独立推翻** | 真人类 = `origin.kind=='human' && promptSource=='typed'` | **判不了** | 只读 description+首节；`typed` 是否漏掉**合法的人为来源**（粘贴/IDE/语音）要看那份「非人类来源四种」枚举表**全文** |
| 59 | `two-guards-caught-me-module-scope-and-cell-split` | 2026-09-25 两次被本仓守卫抓 | 机械坑：守卫读的是**字节**不是意图 | 否 | 机械事实 |
| 60 | `verify-script-mechanics` | 2026-09-21 一天 5 次同机械毛病 | f-string 禁反斜杠等 | 否 | 语法事实，⛔ 无可放行面 |
| 61 | `widening-a-filter-needs-blast-radius` | 2026-09-26 ISO 形状限定使「已完成」从 6560 掉到 0 | 改过滤器前先在真实数据上量爆炸半径 | 否 | ⭐**本身就是**对过度概括的修正件（与 #19 配成双向：爆炸半径 × 收益半径） |
| 62 | `wired-but-never-seen` | 2026-09-20 哨兵 24.8s > hook 20s；09-25 输出被截在 2KB 折叠线以下 | 接线后须量「它真的出现在被消费的输出里吗」 | 否 | 纯测量式 |
| 63 | `writing-a-doc-bypasses-the-mechanism` | 2026-10-02 PEAD 写 23KB/14 节「预注册」，绕过已有的哈希链登记簿 | 「写文档 = 绕过机制」 | **是**·弱 | 89 行豁免词 **0 命中** ⇒ 无「不必登记的轻量说明性文档」豁免 |

---

## 2b. 逐件表 B（另 57 件：⚠ **判据基础较弱** —— 只读了 `description`，⛔ 未读首节/How-to-apply）

⚠ **本段的读入深度低于 §2**（准则 25）。列同 §2，但「事故出处」取自 description 的概括。

| # | 文件 | 事故出处 | 过度概括形状 | 会挡住? | 判据 |
|---|---|---|---|---|---|
| 64 | `lesson-must-be-global` | 2026-09-20 fixture 里拷 10.85GB 生产库、几次把 C 盘写到 0 | 「教训写在局部 docstring 里 = 没写；**必须**落到每次都会跑的机制」 | **是**·弱 | 绝对「必须落到机制」⇒ 与 #1 自带的 `不能从「没进钩子」推出「忘了接」` 相抵；会把**该只读不强制**的规则一并推去接线（准则 26） |
| 65 | `short-sample-rate-extrapolation` | 2026-09-20 用头几十个组合的 18s/组合报 ETA 30h，真值 23.2s / 39h | 「短样本**不能**外推」 | **是**·弱 | 绝对式；**已标定**的短样本（有 `n`+分母+收敛证据）本可外推 ⇒ 无该 carve-out |
| 66 | `guard-face-vs-guarded-class` | 2026-10-02 同轮两个方向各一次（枚举面太窄=假绿 / 判据面太宽=假红） | 五方向失效目录 | 否 | 它是**双向目录**（含「太宽=假红」）⇒ 本身即反过度概括件 |
| 67 | `no-overfalsification` | 2026-09-13 + 09-24 用户方法论批评（单变量证伪的谬误） | 「证伪/判死」须多因素 | 否 | ⭐**它是本任务的祖宗**（用户永久生效的批评）⛔ 不是过度概括 |
| 68 | `guard-must-fail-on-known-bad` | 守卫需自证 | 新守卫须喂已知坏样本；守『类别』非『形状』 | 否 | 纯测量式（且**它正是**防过度概括/防恒真的那一类） |
| 69 | `trimming-failures-kills-the-gate` | 剔失败项 ⇒ 判据恒假 | 剔前问「阈值要靠几个可失败对象才够」 | 否 | 纯测量式 |
| 70 | `vacuous-criterion-census` | 空满足是可普查的类 | 逐闸量通过率、逐闸读 docstring | 否 | 纯测量式 |
| 71 | `half-closed-gate-has-no-symptom` | 闸门落地让「建好了吗」全绿而数据源仍开着 | 判「缺口已关」须同问它的输入从哪来 | 否 | 纯测量式 |
| 72 | `obvious-vs-must-ask` | 把显然题当必答题上报=挤占裁决带宽 | 能从当前阶段推出唯一答案 ⇒ ⛔ 不许问 | 否 | 它**是**「不许问」一侧 ⇒ 与 #3 相容（见 #3 行） |
| 73 | `self-proof-must-not-touch-prod` | 2026-09-20 用 `sed -i` 改生产文件自证 | 自证不得修改生产文件 | 否 | **自带替代**（参数注入 / `git show` 到临时文件） |
| 74 | `collect-without-consume` | 2026-09-20 用户「买菜回来不做饭」 | 产出与消费脱节 | 否 | 用户原话**自己**列了例外（「为未来、之后等特殊情况」） |
| 75 | `deep-divergent-innovative` | 09-01 用户工作方式指令 | 深度/发散/创新/多维 | 否 | **用户原文**，⛔ 不是我的概括 |
| 76 | `external-research-source-classes` | 派 agent 取精华 | 源清单**必须**含五类 | 否 | 触发器已限定为「外部学习/取精华」的派工 |
| 77 | `forward-looking` | 2026-09-19 用户永久要求 | 做任何事都要考虑未来 | 否 | **用户原文** |
| 78 | `list-domain-files-before-grep` | 2026-09-25 一天内同型四次 | 进域前先列名字（准则 24） | 否 | 纯测量式 |
| 79 | `count-claims` | 计数声明附三件套 | 计数须带来源/版本/差异 | 否 | 纯测量式 |
| 80 | `caliber-vs-consumer-domain` | 判据口径 ≠ 服务对象域（横向/纵向两形态） | 下结论前先问口径是否同套 | 否 | 纯测量式 |
| 81 | `authority-source-bypassed` | 2026-09-24 自编正则算「210」当实测订正 | 对象有权威源时 ⛔ 不自编度量 | 否 | 纯测量式 |
| 82 | `authority-is-the-fed-full-round-not-the-latest` | 2026-10-13 差点采纳 round-67（号更大但没被喂全） | 权威=被喂全事实的那一轮 | 否 | 纯测量式 |
| 83 | `attribution-needs-the-owner-file` | 「评价正确但主体挂错」 | 转述「谁做了什么」须查**那个谁**的产出文件 | 否 | 纯测量式 |
| 84 | `check-memory-before-writing-instructions` | 2026-09-24 复核单里写着已被证伪的做法 | 写作业单前先查记忆库 | 否 | 纯测量式 |
| 85 | `citation-needs-symbol-not-line` | 2026-09-24 裸 `:35-36` 差点读出无关代码 | 引用须写「符号名（文件:行）」 | 否 | **自带正确形状**（给了该写什么） |
| 86 | `claim-of-verification-must-be-run` | 2026-09-20 一天犯 3 次 | 写下「已验证」须当场跑+留输出 | 否 | 纯测量式 |
| 87 | `defect-claim-needs-scope-and-contract` | 2026-10-14 一夜两例（跨骨架 r 判死骨架内 / 设计内共享 slot 当泄漏） | 缺陷断言须解析成五元组对拍契约 | 否 | **它就是**防过度概括的闸 |
| 88 | `diagnosis-needs-a-done-criterion` | 只给诊断不给做完判据 ⇒ 结构上关不掉 | 补可复跑的做完判据 | 否 | 纯测量式 |
| 89 | `done-marker-only-for-terminal-jobs` | 「完成标记」短路用在周期性 job = 假阴性 | 修法是**换判据形状**，⛔ 非放宽 | 否 | 它**是**修正件 |
| 90 | `edited-is-not-loaded` | 改了文件 ≠ 行为变了 | 从跑着的那一方核对 | 否 | 纯测量式 |
| 91 | `existence-is-not-design` | 2026-09-27 用户点破「把代码库当考古现场」 | 存在 ≠ 有意 | 否 | **用户原文** |
| 92 | `fed-target-must-isolate-the-assertion` | 喂靶后先红的那条不一定是你要证的那条 | 逐条问「这次红的是哪一条」 | 否 | 纯测量式 |
| 93 | `finish-then-read-user` | 2026-09-19 qfq-rootcause 插话 | 先收口手上的活再读新话 | 否 | **自带例外**（「停/打断」指令） |
| 94 | `fixing-test-can-hide-defect` | 把失败测试改绿前先问是测试错还是生产错 | 修测试=掩盖缺陷 | 否 | 它**是**防掩盖的闸 |
| 95 | `flip-needs-verdict-impact` | 被其他闸已否决因子上的翻转 | 翻转只在能改判决时有意义 | 否 | 纯测量式 |
| 96 | `git-commit-backtick-mangling` | 反引号被命令替换吞、提交信息静默缺字 | 机械事实 | 否 | 语法事实 |
| 97 | `git-write-isolation` | `GIT_INDEX_FILE` 空索引=声称全删（真删 1083 文件） | 测试 git 写操作须用 worktree/clone | 否 | **自带替代**（worktree/clone） |
| 98 | `grep-hit-may-be-a-comment` | 注释与 docstring 也命中 grep | 须读赋值上下文 | 否 | 纯测量式 |
| 99 | `half-fix-claim-needs-a-possibility-test` | 判「半个修复」前先测 B 处改得了吗 | 先做可能性检验 | 否 | 纯测量式 |
| 100 | `id-space-collision` | 2026-09-24 多套编号空间（`A61` vs `#61`） | 按编号的自动动作会静默串味 | 否 | 纯测量式 |
| 101 | `instrument-calibration-first` | 2026-09-19 单日 7 次（跨表搬判据/字段无区分度） | 判据/基线先校准 | 否 | 纯测量式 |
| 102 | `mechanism-must-be-measured` | 机制是量的还是推的 | 结论对 ≠ 机制对 | 否 | 纯测量式 |
| 103 | `net-positive-hides-per-item-regressions` | 2026-10-14 MC-4 4-seed WIN 净 +147 而 12 条逐题回归 | 净额为正 ≠ 处处为正 | 否 | 纯测量式 |
| 104 | `obligation-claimed-by-two-rows` | 2026-10-01 同义务被两格各记一次 | 闭之前问判据全文还有未做项吗 | 否 | 纯测量式 |
| 105 | `parallel-agent-file-ownership` | 「按文件域划片」是假隔离 | 须列共享热文件并指定唯一所有者 | 否 | 纯测量式 |
| 106 | `probe-must-use-the-objects-own-builder` | 2026-10-14 手搓 prompt 喂 teacher，漏契约句 | 探针须用被评对象**原装**构造器 | 否 | **它就是**防过度概括的件 |
| 107 | `read-artifact-own-rules` | 改文件前先读它自己声明的约束 | 表头/docstring/钩子消息 | 否 | 纯测量式（⚠ 本报告 §1 的口径订正就是靠它） |
| 108 | `rename-moves-key-not-value` | 键改名只搬了键、值文本留在原地 | 整份相等断言才能抓 | 否 | 纯测量式 |
| 109 | `resolvable-is-not-member` | 裸序号在多表账本跨表撞号 | 「落到 ✓」只证可解析 ⛔ 不证属于 | 否 | 纯测量式 |
| 110 | `second-channel-must-change-the-confounder` | 2026-09-26 两量机制独立但共因（当天活动量） | 换通路须换掉共因 | 否 | 纯测量式 |
| 111 | `select-star-positional-coupling` | SELECT * 位置解包/换语句静默置 NULL | 形状依赖已两次咬人 | 否 | 纯测量式 |
| 112 | `selfheal-needs-target` | 首次启动失败 ⇒ 守卫判空而永不介入 | 自愈前提是被守护对象存在 | 否 | 事实陈述 |
| 113 | `status-vs-body-desync` | 状态列与正文不同步 ⇒ 未收口数系统性偏高 | 两向偏同时存在 | 否 | 纯测量式 |
| 114 | `subagent-citation-format` | 转述分身结论须标验证状态 | 「必须用四种格式之一」 | 否 | 触发器限定为「转述分身结论」，且**自带四格式** |
| 115 | `undersampling-needs-a-competitor` | 2026-10-14 MC-4 同为 n=1 两格一坏一好 | 支持数小 ⛔ 不预测失败 | 否 | **它就是**防「小样本 ⇒ 判死」的件 |
| 116 | `verify-source-liveness` | MAX(date) 落后先问有几天是交易日 | 「停了」要分数据序列/进程 | 否 | 纯测量式 |
| 117 | `zero-four-kinds` | 报「0」须注明四类中哪一类 | 别语义级「都是 0」 | 否 | 纯测量式 |
| 118 | `baseline-snapshot-timing` | 晚几小时的备份让中间写入伪装成差异 | 基线快照须紧随首次重算 | 否 | 纯测量式 |
| 119 | `decided-but-still-flagged-pending` | 写着「待裁」而裁决已在代码里实现 | 裁决前先 grep 代码里的裁决记录 | 否 | 纯测量式 |
| 120 | `decided-verdict-as-discovery` | 用户第二次抓到把 09-19 已裁的「蒸馏=不做」写成「我刚发现」 | 从总账翻到裁决**必须带出处** | 否 | 纯测量式 |

---

## 3. 最强 3 条

1. **`log-is-not-result`（#33）** ★★★
   - 形状：**一律 / 永远** 级绝对式 ⇒ 挡住整个「生成层还在不在产」的问题域。
   - **反证一手可达**：`table-stop-may-be-observation-face`(#54) `:25` **逐字**「这条**修订**了 …适用面」；而 #33 全文 **0 次**引用它。
   - 判据（可复跑）：`grep -c "观测面" work-style-log-is-not-result.md` ⇒ **0**；
     `grep -n "修订" work-style-table-stop-may-be-observation-face.md` ⇒ `:25` / `:55`。

2. **`fix-must-move-something`（#19）** ★★★
   - 形状：把「当前数据上无可观测变化」直接判成「⛔ 别修，且比不修更坏」——
     **注入用的 `description` 不带「预防性 / 有到期日」豁免**。
   - **反证**：① 兄弟件 #26（`turnover` 的 `None` 守卫）**正是**当前数据零收益的预防性修复；
     ② ⭐**文件自己 09-30 已订正**：`不是「永远不可达」，而是「还没轮到」` + `有到期日的修复`。
   - 判据（可复跑）：`grep -n "到期日" work-style-fix-must-move-something.md` ⇒ `:59/:68`。

3. **`intermediary-eats-signal`（#29）** ★★
   - 形状：**「这行命令里只要出现 `|`，就不许在它后面读 `$?`」** —— 把「被中间层吞掉」的诊断
     升格成**形状禁令**，而**它误伤的对象与真凶同形状**。
   - **反证**：`if cmd | grep -q pat; then` 里**要的正是 grep 的 rc**；文件给的替代法
     （`cmd > f 2>&1; echo $?` / `${PIPESTATUS[0]}`）**替换不了**这个用法。
   - 判据（可复跑）：`grep -nE "grep -q|PIPESTATUS|允许" work-style-intermediary-eats-signal.md`
     ⇒ `:28` 只有替代法、`:158` 讲的是另一条子规则 ⇒ **无** `grep -q` 的豁免。

**次强 3 条**：`scope-resolution-must-use-ast`(#49，一律禁启发式) ·
`tier-not-delete`(#55，默认不删 ⇒ 归档类累积) · `lesson-must-be-global`(#64，必须落到机制)。

---

## 4. lead 点名的四族 —— 命中情况

| 族 | 命中 | 说明 |
|---|---|---|
| ① 「照你看见过的那一次失败造的守卫只在那个方向有效」 | **命中** | `fix-must-move-something`(#19) 是本族一次**已被作者自己捕获**的实例：它的「无可观测变化⇒不修」只看见**当天那个方向**，漏了**到期日/预防性**那半；⚠ **且本族有两条修正件**（#46 依赖普查 · #61 爆炸半径）⇒ 本仓对族①**有部分自愈** |
| ② 「一条错的『不做』理由比错的『做』理由活得久」 | **命中** | 9 条「会挡住」里 **6 条**是「不做」式禁令（#4 必须过模板 · #19 无收益别修 · #29 禁读 `$?` · #49 禁启发式 · #55 默认不删 · #63 文档走机制 · #64 必须落到机制）；共同点 = **只写了「⛔」那半边，没写「✅ 何时可以」** |
| ③ 「准入 ≠ 清理」 | ⛔ **未坐实** | 本族 120 件内**没有**找到「只准入、无回收」的守卫：`guard-deletion-needs-reachability`(#23) **自带回收判据③**；`tier-not-delete`(#55)/`handoff-cost-must-stay-flat`(#27) 都留了**可逆路径**（un-tier / 归档指针）。⚠ **只报「本族内未坐实」**（准则 08：⛔ 不写成「不存在」）；尺子 = §2 逐件读 + §2b 读 description |
| ④ 「代理量当锚点会双向错」 | ⛔ **未坐实** | 带「代理」义的规则（#31 标签字段 · #51 比率拆分子分母 · #44 邻格基线 · #35 全同值探针 · #65 短样本）**全部**以「先问一句」开头 ⇒ 是**判别式**不是**禁令式**；#31 在字段就是事件本身时不触发 ⇒ 不构成过度概括。⚠ `short-sample-rate-extrapolation`(#65) 是**最接近**的一条（「不能外推」是禁令式），但**弱** |

---

## 5. 判不了（3 件，准则 08：⛔ 不把「判不了」写成结论）

| 件 | 缺什么 |
|---|---|
| `correction-sibling-in-same-artifact` (#10) | 只读了 description+首节。「addendum 与原件同处一份产物」的适用边界 —— 是否**排除** append-only 账本（而本仓 `CLAUDE.md` 正要求**在格内**订正）—— 未读到 |
| `freeze-the-file-shards-read` (#21) | 只读了 description+首节。「派片期间**冻结**该文件」与 `parallel-sessions-share-worktree`(#40) 的「同文件并发写**是允许的**」之间是否已有裁决 —— 未读到 |
| `transcript-human-vs-agent-messages` (#58) | 只读了 description+首节。`promptSource=='typed'` 是否漏掉**合法的人为来源**（粘贴/IDE/语音）—— 要看那份「非人类来源四种」枚举表的**全文** |

---

## 6. 判据（整节可复跑，⚠ 已实测跑过，输出如括号内）

```
cd ~/.claude/projects/C--Users-<USER>/memory/
ls -1 work-style-*.md | wc -l                                            # ⇒ 170
ls -1 work-style-*.md | while read f; do \
  grep -qiE "推翻|翻转|证伪|订正|被否|判败|虚假|伪|FAIL|失败" "$f" && echo "$f"; \
done | wc -l                                                             # ⇒ 120
# 「是」的 7 件（§2）：确认无自带豁免（豁免词命中数如括号）
for f in brief-template-must-be-used fix-must-move-something intermediary-eats-signal \
         log-is-not-result scope-resolution-must-use-ast tier-not-delete writing-a-doc-bypasses-the-mechanism; do
  printf "%-45s %s\n" "$f" "$(grep -cE "例外|豁免|不适用|合法|允许|无需|轻量" work-style-$f.md)"; done
# ⇒ 0 / 0 / 1 / 4 / 0 / 0 / 0   （⚠ #29 的 1 → 讲另一子规则；#33 的 4 → 全讲 UTF-8 合法性 ⇒ 均不覆盖被判的那条）
# 最强条 #33 的相抵证据（一手）
grep -n "修订" work-style-table-stop-may-be-observation-face.md   # ⇒ :25/:55 逐字「这条【修订】了 log-is-not-result 的适用面」
grep -c "观测面" work-style-log-is-not-result.md                   # ⇒ 0（#33 未引用 #54）
# 最强条 #19 的自我订正证据（一手）
grep -n "到期日" work-style-fix-must-move-something.md             # ⇒ :59/:68
```

⚠ **边界（准则 08/25/29）**：
- **§2（63 件）** 的读入窗口 = `description` + 首个「事故/Why」节 + `How to apply` 头部；
  **「是」的 7 件另整份 grep 过豁免词**。⛔ 我**没有逐字读全**这 63 件的正文 ⇒ 若某件**尾部**藏着 carve-out，
  我的 `是` 有被推翻的余地（#9/#25 就是这样被我**从 是 改判成 否**的）。
- **§2b（57 件）** 只读了 `description` ⇒ **判据基础更弱**，`是` 的两条尤其只够当**候选**（准则 29：候选集 ≠ 计数）。
- ⛔ 本表**答不了**「准则**数目**该不该这么多」（那是 `mechanism-self-service`/准则 26 的问题域），
  也**答不了**「某条准则的**内容**对不对」（lead 已裁定：那不是本问句）。
