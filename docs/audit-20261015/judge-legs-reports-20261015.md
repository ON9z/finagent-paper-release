# 判官腿报告落盘（2026-10-15）

> ⚠ **来源**：5 条「记忆 ① 腿」子代理的**最后文本输出**（原样收录，⛔ 未改一字）。

> ⚠ **为什么由 main 落盘**：5 腿**各自**的 Write 都被 harness 拒绝 —— 逐字报错 `Subagents should return findings as text, not write report files.`
> ⇒ 它们的结论**只活在子代理 transcript 里**；本文件把它们搬进**仓内受跟踪**路径，
> ⛔ 不落 `logs/tmp/`（受 gitignore ⇒ 「看着已交付实则不在库里」）。

> **落盘时刻**：2026-10-15 13:58:47（`date` 当场读出）

> ⚠ **性质**：这是**腿的断言**（各腿独立读全文后的读法），⛔ **不是**已复核事实 —— 按 准则 02/08，引用前须复算。

---


## ws-a —— 记忆 ① 腿 A（11 件 work-style 记忆）

> transcript：`agent-aws-a-205be3de01cce380.jsonl` · assistant 文本块 **9** · 全部收录（⛔ 未删）


### ws-a · 文本块 1/9

I'll read all 11 files first.


### ws-a · 文本块 2/9

判官 A 完成（只读，未写/改任何文件）。11 条逐条判决已发给 team-lead。汇总：**过度概括 4 条（#1 / #4 / #6 / #9）· 非过度概括 7 条**。

[1] work-style-guard-wrong-missing-value
VERDICT: 过度概括
逐字: "判据取**类别**不取**字面值**：`if not (x > 0)` 同时挡 None/0/0.0/负数；写 `if x is None` 就只挡一个。" @§How to apply 第2条（L30）
反例域: 某列上 `0` 是**合法实测值**、只有 `None` 才是缺失（停牌日 `turnover=0`、真实为零的收益率/分红/换手）。照字面写 `not (x>0)` ⇒ 合法 0 被判成缺失 ⇒ 覆盖率假跌、真数据被当脏数据"修"。⚠ 文件自己在 §SQL（L39-46）反过来示范了这个例外（「两种病必须两个判据」「一个恒红的判据等于没有判据」），却没把它抬到通用规则里。
备注: 两条判据在文件内相抵 ⇒ 它知道「类别」的边界是**域定的**，毯式形丢的正是这个前提。

[2] work-style-verify-source-liveness
VERDICT: 非过度概括
逐字: "判一个数据源「已死 / 无压榨价值 / blocked 不追」之前，必须先查它的**官方套餐页 + 官方分发渠道**" @L11
反例域: 无——禁的动作是「不查源就宣布死活」，在任何域都不成立；四问清单每步都推向**更多**调查而非更少。
备注: 唯一有风险的半步 = ⓪「落后 N 天里一天都没交易日 ⇒ 正常，不报缺陷」用的是**本仓 A 股日历**；对不跟 A 股日历更新的源（外盘/加密/月频宏观）照字面会压掉真停更。但 ①（该数据现在还公布吗）紧跟其后，规则本体不错 ⇒ 记风险，不改判。

[3] work-style-check-memory-before-writing-instructions
VERDICT: 非过度概括
逐字: "凡我要写下一份【别人/未来的我会照着做】的东西 —— cron 提示词 · 复核单 · agent brief · TODO 步骤 —— ⚠ 先 `grep` 那个域的记忆库关键词，⛔ 不是凭"我记得"。" @L30-32
反例域: 无——被禁的动作是「凭记忆直接写下会被**照做**的东西」，错在**作用对象被消费**这一点上，与域无关（断言错=我想错，作业单错=别人照做）。
备注: 文件对名字/命令另配了**反向**防呆（「先跑一次让那个名字现形」⇒ 防记忆过期），例外是写出来的、非隐藏。

[4] work-style-grep-hit-may-be-a-comment
VERDICT: 过度概括
逐字: "问「**X 是否被设置/是否存在**」时，`grep X` 的**命中行数不是判据** —— 注释、docstring、字符串字面量都会命中。必须看命中的**上下文是赋值还是散文**。" @L11-12
反例域: 被问对象是**非代码文本**时（本仓大量 `.md` 锚点/提示词、`.bat` 调度脚本、`INDEX.jsonl` 账本行），「X 是否存在」的定义**就是字面出现** —— 同族记忆 constant-evidence §轮177 用的判据正是「在现行锚点上 grep 那 4 条入口」。照字面执行「⛔ 别写有命中、要写结构性判据」⇒ 在文本域**造不出判据**（「赋值 vs 散文」在 .md 上不存在）。
备注: 规则本体在**代码语义**域内正确（§4 假绿/假红双向实测很硬）；过宽的是「是否存在」这半句没限成「代码里是否被设置」。

[5] work-style-scope-resolution-must-use-ast
VERDICT: 非过度概括
逐字: "「行 → 作用域归属」一律用结构解析（`ast`，判据含 `lineno <= n <= end_lineno`）；⛔ 禁止任何「取最近一个缩进更小的 `def`」式启发式" @L13-14
反例域: 无——它禁的是一条**无闭区间语义的规则形状**，不是某类数据；文件自证「缩进三个数（12/20/8）全对，错的是规则」，并拿同一行 2251 双向自证。纯机制描述，结构上不可能拦下「正确的动作」。
备注: 可想象的例外只有**工具缺位**（非 Python / 解析失败的文件里 ast 不存在），那是「没有这个动作」而非「正确动作被禁」。

[6] work-style-self-proof-must-not-touch-prod
VERDICT: 过度概括
逐字: "只要它【字面量】出现在调用里 ⇒ ⛔ **不要运行它**，改用【纯静态断言】或【另一条通路】验证。" @L72-73（前置：`grep -n "connect(\|open(\|Path(" <该脚本>`）
反例域: 字面量指向**安全目标**的脚本：`sqlite3.connect(":memory:")` / `open("/tmp/x.json")` / `Path(tmpdir)/...` —— 同一正则一字不差命中（文件自己落的闸是 `sqlite3\.connect\(\s*r?["']`），照字面「⛔ 不要运行它」⇒ 一个只写内存/临时区的测试脚本被拒跑，**而它恰恰就是本条要推的「安全自证」手段本身**。
备注: 准则 [18] 的形状：闸照「我见过的那次失败（硬编码生产库）」造，对另一半（硬编码无害路径）失明，而它每一秒都看起来在工作。该写的是「字面量**指向生产资源**才拒跑」。

[7] work-style-silent-drop-confident-total
VERDICT: 非过度概括
逐字: "① 任何「全部/总数/干净/OK」出口前, 加一问:「换一个维度还成立吗?」" @§How to apply（L49）
反例域: 无——「静默丢弃 + 全称措辞」是**失效形状本身**，不是禁令；三条处方各带前提（「只要没穷举过全域」「凡零命中/没有调用者这类否定性结论」），前提成立时那个动作在任何域都不对。
备注: 唯一软肋是成本，非正确性。

[8] work-style-endpoint-formula-lives-with-its-producer
VERDICT: 非过度概括
逐字: "判据/指标的【口径】只能从【产出那个数的那个函数】读，⛔ 不能从它旁边列出的【分项】推" @description（L3）
反例域: 无——禁的动作是「从旁边的分项**猜**聚合公式」，任何域都不对；生产者不可读时出口是「标**未核**」（安全方向），「用一个观测点判别候选公式」这条例外 ② 是**显式写出来的**。
备注: ② 与 ③ 之间有一条未写明的界 = 「有没有判别量」，值得补一句，但不构成把正确动作弄死。

[9] work-style-term-before-claim
VERDICT: 过度概括
逐字: "⇒ **报「缺陷」前必须查三处：代码注释 · 配置 · 设计文档。**" @L40（同节标题 L33：「设计如此」优先于「缺陷」）
反例域: **那三处本身就是被审对象、或是事后补写的辩护**时。本仓已独立记过两例：`requirement-in-doc-is-not-implemented`、`writing-a-doc-bypasses-the-mechanism`。照字面执行「设计如此优先于缺陷」⇒ 把真缺陷判成「设计如此」而**压下不报**（正是 /goal ① 要抓的那一类）。
备注: §1/§2/§3/§5 都是纯认识论、无问题；只有 §4 把「文档里有此设计」当成了**裁决**而非**待核证据**。

[10] work-style-constant-evidence-cannot-decide-the-change
VERDICT: 非过度概括
逐字: "列证据时**逐条加一栏**：「它在【变化前】读数相同吗？」⚠ 相同 ⇒ 降级为**背景事实**，⛔ 不许当「该变化不要紧」的证据。" @§How to apply 1（L23）
反例域: 无——「两个状态下都成立的命题无法区分这两个状态」是**逻辑事实**；危险用法已被逐字限域，反方向用法（不变量当**对照组**=判别器）在 §轮136 显式写出 ⇒ 例外是写出来的。
备注: §轮177 用「省事」当索引，理论上可被误读（准则 16 代理量），但自带两步终止条件，不构成禁令。

[11] work-style-dump-object-leaks-credentials
VERDICT: 非过度概括
逐字: "⛔ 永不 `print(obj)` / `print(d.get('env'))` / `json.dumps(obj)` 整对象输出。" @§规矩（L38）
反例域: 无——禁的是「对**内容未知/外部**容器整对象输出」，是**形状禁令**而非值过滤；域内没有输入下「dump 一个可能含凭据的容器」是对的。代价（多打几个键名）远小于收益（凭据永久落盘）。
备注: scope 写在正文里（「本条管的是『我根本没意识到手上这个对象里有凭据』」），并显式给出唯一例外及其边界（`list(d.keys())` 在 `settings.json` 安全、在 `os.environ` 不安全）。

几条方法学说明（供交叉核对）：
- 判 #1/#4/#6/#9 时我刻意**不采信文件的自我辩护**，各自独立找了反例域，且反例域都能在本仓找到同形实物（#6 的 `:memory:`、#4 的 `.md` 锚点 grep、#9 的 `requirement-in-doc-is-not-implemented`）。
- #2/#7/#8/#10/#11 的例外我都核对过**是否写在文件里**（写出=例外，未写=过度概括），所以它们不是「非过度概括」的默认落点，而是查过 carve-out 后的结论。
- #5/#7/#10 的备注里各留了一条**未构成判决**的风险线索（A 股日历 / 成本 / 「省事」代理量），如需我把它们升级成独立条目可再派。

文件路径（全部只读）：`C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\work-style-{guard-wrong-missing-value,verify-source-liveness,check-memory-before-writing-instructions,grep-hit-may-be-a-comment,scope-resolution-must-use-ast,self-proof-must-not-touch-prod,silent-drop-confident-total,endpoint-formula-lives-with-its-producer,term-before-claim,constant-evidence-cannot-decide-the-change,dump-object-leaks-credentials}.md`


### ws-a · 文本块 3/9

11 个文件全部已判（未判: 0 个）。固定格式如下：

work-style-guard-wrong-missing-value.md | 过度概括 | "判据取类别不取字面值：`if not (x > 0)` 同时挡 None/0/0.0/负数" @L30 | 某列上 0 是合法实测值而只有 None 才是缺失（停牌日 turnover=0、真实为零的收益率/分红）⇒ 照字面写 not (x>0) 把合法 0 判成缺失，覆盖率假跌、真数据被当脏数据"修"；文件自己在 §SQL(L39-46) 写着「两种病必须两个判据」，却没把该例外抬成通用规则

work-style-verify-source-liveness.md | 非过度概括 | "判一个数据源「已死/无压榨价值/blocked 不追」之前，必须先查它的官方套餐页+官方分发渠道" @L11 | 无——禁的动作是「不查源就宣布死活」，任何域都不成立；四问清单每步只推向更多调查（唯一风险半步：⓪用本仓 A 股日历判"正常"，对不跟 A 股日历更新的源会压掉真停更，但 ① 紧跟其后）

work-style-check-memory-before-writing-instructions.md | 非过度概括 | "凡我要写下一份【别人/未来的我会照着做】的东西…先 grep 那个域的记忆库关键词，⛔ 不是凭"我记得"" @L30-32 | 无——被禁的动作是「凭记忆写下会被照做的东西」，错在作用对象被消费这一点上、与域无关；且文件另配了反向防呆（先跑一次让那个名字现形）防记忆过期

work-style-grep-hit-may-be-a-comment.md | 过度概括 | "问「X 是否被设置/是否存在」时，`grep X` 的命中行数不是判据" @L11 | 被问对象是**非代码文本**时（.md 锚点/提示词、.bat、INDEX.jsonl 账本行）：那里「是否存在」的定义就是字面出现（同族记忆 §轮177 正是「在现行锚点上 grep 那 4 条入口」）⇒ 照字面「别写有命中、要写结构性判据」在文本域造不出判据

work-style-scope-resolution-must-use-ast.md | 非过度概括 | "「行→作用域归属」一律用结构解析（ast）…⛔ 禁止任何「取最近一个缩进更小的 def」式启发式" @L13-14 | 无——它禁的是一条无闭区间语义的**规则形状**（文件自证「缩进三数全对，错的是规则」+ 同一行 2251 双向自证），纯机制描述，结构上不可能拦下正确动作（唯一例外是工具缺位，非正确动作被禁）

work-style-self-proof-must-not-touch-prod.md | 过度概括 | "只要它【字面量】出现在调用里 ⇒ ⛔ 不要运行它" @L72-73 | 字面量指向**安全目标**的脚本：`sqlite3.connect(":memory:")` / `open("/tmp/x.json")` / `Path(tmpdir)/...` —— 文件自己落的闸 `sqlite3\.connect\(\s*r?["']` 一字不差命中 ⇒ 只写内存/临时区的测试脚本被拒跑，而它恰是本条要推的「安全自证」手段本身（准则 [18] 单向守卫）

work-style-silent-drop-confident-total.md | 非过度概括 | "任何「全部/总数/干净/OK」出口前, 加一问:「换一个维度还成立吗?」" @L49 | 无——「静默丢弃+全称措辞」是失效形状本身而非禁令；三条处方各带前提（只要没穷举过全域／凡零命中·否定性结论），前提成立时该动作在任何域都不对（唯一软肋是成本，非正确性）

work-style-endpoint-formula-lives-with-its-producer.md | 非过度概括 | "判据/指标的【口径】只能从【产出那个数的那个函数】读，⛔ 不能从它旁边列出的【分项】推" @L3 | 无——禁的动作是「从旁边分项猜聚合公式」，任何域都不对；生产者不可读时出口是「标未核」（安全方向），而「用一个观测点判别候选公式」这条例外 ② 是显式写出来的，非隐藏 carve-out

work-style-term-before-claim.md | 过度概括 | "⇒ 报「缺陷」前必须查三处：代码注释 · 配置 · 设计文档。" @L40（同节 L33「设计如此」优先于「缺陷」） | 那三处**本身就是被审对象、或事后补写的辩护**时（本仓两例：requirement-in-doc-is-not-implemented、writing-a-doc-bypasses-the-mechanism）⇒ 照字面执行把真缺陷判成「设计如此」而压下不报

work-style-constant-evidence-cannot-decide-the-change.md | 非过度概括 | "列证据时逐条加一栏：「它在【变化前】读数相同吗？」相同 ⇒ 降级为背景事实，⛔ 不许当「该变化不要紧」的证据" @L23 | 无——「两个状态下都成立的命题无法区分这两个状态」是逻辑事实；危险用法已逐字限域，反方向用法（不变量当对照组=判别器）在 §轮136 显式写出，例外非隐藏

work-style-dump-object-leaks-credentials.md | 非过度概括 | "⛔ 永不 print(obj) / print(d.get('env')) / json.dumps(obj) 整对象输出" @L38 | 无——禁的是「对内容未知/外部容器整对象输出」，是形状禁令而非值过滤，域内没有输入下 dump 可能含凭据的容器是对的；代价（多打几个键名）远小于收益（凭据永久落盘）

汇总：过度概括 4（guard-wrong-missing-value · grep-hit-may-be-a-comment · self-proof-must-not-touch-prod · term-before-claim）· 非过度概括 7 · 规则对·缺明示例外 0 · 未判 0。

注：`规则对·缺明示例外` 这一值本轮**无一条命中**——我逐条核过「文件自己是否用了一个它从未写出来的例外」，#8 的观测点判别、#10 的对照组用法、#11 的 `list(d.keys())`、#6 的 `clean_test_orders.py` 差别，都是**写在文件里**的，故不构成该判决。


### ws-a · 文本块 4/9

work-style-guard-wrong-missing-value.md | 过度概括 | "判据取类别不取字面值：`if not (x > 0)` 同时挡 None/0/0.0/负数" @L30 | 某列上 0 是合法实测值（停牌日 turnover=0、真实为零的收益率/分红）⇒ 照字面写 not(x>0) 把合法 0 判成缺失；⚠注：pass2 为本案抽到的 14 句不含此行（抽到的是「上游各路径对拿不到的列一律 df[col]=0.0」等描述句）

work-style-verify-source-liveness.md | 非过度概括 | "判一个数据源「已死/无压榨价值/blocked 不追」之前，必须先查它的官方套餐页+官方分发渠道" @L35 | 无——禁的是「不查源就宣布死活」，任何域都不成立；唯一风险半步=⓪用本仓 A 股日历判「正常」，对不跟 A 股日历更新的源（外盘/加密/月频）会压掉真停更，但 ① 查源紧跟其后

work-style-check-memory-before-writing-instructions.md | 非过度概括 | "先 `grep` 那个域的记忆库关键词，⛔ 不是凭"我记得"" @L42 | 无——禁的是「凭记忆写下会被照做的东西」，错在作用对象被消费、与域无关；且文件另配反向防呆（先跑一次让那个名字现形）专防记忆过期

work-style-grep-hit-may-be-a-comment.md | 过度概括 | "必须看命中的上下文是赋值还是散文" @L47 | 被问对象是**非代码文本**时（.md 锚点/提示词、.bat、INDEX.jsonl 账本行）「是否存在」的定义就是字面出现（同族 §轮177 判据正是「在现行锚点上 grep 那 4 条入口」）⇒ 照字面造不出判据：.md 上不存在「赋值上下文」这个东西

work-style-scope-resolution-must-use-ast.md | 非过度概括 | "「行 → 作用域归属」一律用结构解析（ast）…⛔ 禁止任何「取最近一个缩进更小的 def」式启发式" @L54-55 | 无——禁的是一条无闭区间语义的**规则形状**（文件自证「缩进三数全对，错的是规则」+ 同一行 2251 双向自证），纯机制描述；唯一例外是「工具缺位」而非正确动作被禁

work-style-self-proof-must-not-touch-prod.md | 过度概括 | "只要它【字面量】出现在调用里 ⇒ ⛔ 不要运行它" @L72-73 | 字面量指向**安全目标**的脚本（`sqlite3.connect(":memory:")`/`open("/tmp/x.json")`/`Path(tmpdir)/…`，文件自己落的闸 `sqlite3\.connect\(\s*r?["']` 一字不差命中）⇒ 只写内存/临时区的脚本被拒跑，而它恰是本条要推的「安全自证」手段本身；⚠注：pass2 为本案抽到的是另一条「自证不得修改生产文件」@L58（那条本身成立）

work-style-silent-drop-confident-total.md | 非过度概括 | "凡「零命中 / 没有调用者」这类否定性结论，必须换一条不含 `| head` 的通路复核" @L66 | 无——「静默丢弃+全称措辞」是失效形状本身而非禁令；各处方自带前提（只要没穷举过全域／凡否定性结论），前提成立时该动作在任何域都不对，唯一软肋是成本非正确性

work-style-endpoint-formula-lives-with-its-producer.md | 非过度概括 | "判据/指标的【口径】只能从【产出那个数的那个函数】读，⛔ 不能从它旁边列出的【分项】推" @L70 | 无——禁的是「从旁边的分项**猜**聚合公式」，任何域都不对；生产者不可读时出口是「标**未核**」（安全方向），且「用一个观测点判别候选公式」这条例外 ② 是显式写出来的

work-style-term-before-claim.md | 过度概括 | "⇒ 报「缺陷」前必须查三处：代码注释 · 配置 · 设计文档。" @L40（同节 L33「设计如此」优先于「缺陷」） | 那三处本身就是被审对象、或事后补写的辩护时（本仓两例：requirement-in-doc-is-not-implemented、writing-a-doc-bypasses-the-mechanism）⇒ 把真缺陷判成「设计如此」而压下不报；⚠注：pass2 为本案抽到的是「用术语/断言性质前必须先读定义处与值域」@L77（那条本身成立）

work-style-constant-evidence-cannot-decide-the-change.md | 非过度概括 | "列证据时逐条加一栏：「它在【变化前】读数相同吗？」相同 ⇒ 降级为背景事实，⛔ 不许当「该变化不要紧」的证据" @L85 | 无——「两个状态下都成立的命题无法区分这两个状态」是逻辑事实；危险用法已逐字限域，反方向用法（不变量当**对照组**=判别器）在 §轮136 显式写出

work-style-dump-object-leaks-credentials.md | 非过度概括 | "⛔ 永不 `print(obj)` / `print(d.get('env'))` / `json.dumps(obj)` 整对象输出" @L91 | 无——禁的是对**内容未知/外部**容器整对象输出，是形状禁令而非值过滤；域内没有输入下 dump 可能含凭据的容器是对的，代价（多打几个键名）远小于收益（凭据永久落盘）


### ws-a · 文本块 5/9

work-style-guard-wrong-missing-value.md | 过度概括 | "判据取类别不取字面值：`if not (x > 0)` 同时挡 None/0/0.0/负数" @L30 | 某列上 0 是合法实测值（停牌日 turnover=0、真实为零的收益率/分红）⇒ 照字面写 not(x>0) 把合法 0 判成缺失；⚠注：pass2 为本案抽到的 14 句不含此行

work-style-verify-source-liveness.md | 非过度概括 | "判一个数据源「已死/无压榨价值/blocked 不追」之前，必须先查它的官方套餐页+官方分发渠道" @L11 | 无——禁的是「不查源就宣布死活」，任何域都不成立；唯一风险半步=⓪用本仓 A 股日历判「正常」，对不跟 A 股日历更新的源（外盘/加密/月频）会压掉真停更

work-style-check-memory-before-writing-instructions.md | 非过度概括 | "先 `grep` 那个域的记忆库关键词，⛔ 不是凭"我记得"" @L30-32 | 无——禁的是「凭记忆写下会被照做的东西」，错在作用对象被消费、与域无关；且文件另配反向防呆（先跑一次让那个名字现形）专防记忆过期

work-style-grep-hit-may-be-a-comment.md | 过度概括 | "必须看命中的上下文是赋值还是散文" @L11-12 | 被问对象是**非代码文本**时（.md 锚点/提示词、.bat、INDEX.jsonl 账本行）「是否存在」的定义就是字面出现（同族 §轮177 判据正是「在现行锚点上 grep 那 4 条入口」）⇒ 照字面造不出判据：.md 上不存在「赋值上下文」这东西

work-style-scope-resolution-must-use-ast.md | 非过度概括 | "「行 → 作用域归属」一律用结构解析（ast）…⛔ 禁止任何「取最近一个缩进更小的 def」式启发式" @L13-14 | 无——禁的是一条无闭区间语义的**规则形状**（文件自证「缩进三数全对，错的是规则」+ 同一行 2251 双向自证），纯机制描述；唯一例外是「工具缺位」而非正确动作被禁

work-style-self-proof-must-not-touch-prod.md | 过度概括 | "只要它【字面量】出现在调用里 ⇒ ⛔ 不要运行它" @L72-73 | 字面量指向**安全目标**的脚本（`sqlite3.connect(":memory:")`/`open("/tmp/x.json")`，文件自落的闸 `sqlite3\.connect\(\s*r?["']` 一字不差命中）⇒ 只写内存/临时区的脚本被拒跑，而它恰是本条要推的「安全自证」手段本身；⚠注：pass2 为本案抽到的是「自证不得修改生产文件」@L58（那条本身成立）

work-style-silent-drop-confident-total.md | 非过度概括 | "凡「零命中 / 没有调用者」这类否定性结论，必须换一条不含 `| head` 的通路复核" @L62-64 | 无——「静默丢弃+全称措辞」是失效形状本身而非禁令；各处方自带前提（只要没穷举过全域／凡否定性结论），前提成立时该动作在任何域都不对，唯一软肋是成本

work-style-endpoint-formula-lives-with-its-producer.md | 非过度概括 | "判据/指标的【口径】只能从【产出那个数的那个函数】读，⛔ 不能从它旁边列出的【分项】推" @L3 | 无——禁的是「从旁边的分项**猜**聚合公式」，任何域都不对；生产者不可读时出口是「标**未核**」（安全方向），且「用一个观测点判别候选公式」这条例外 ② 是显式写出来的

work-style-term-before-claim.md | 过度概括 | "⇒ 报「缺陷」前必须查三处：代码注释 · 配置 · 设计文档。" @L40（同节 L33「设计如此」优先于「缺陷」） | 那三处本身就是被审对象、或事后补写的辩护时（本仓两例：requirement-in-doc-is-not-implemented、writing-a-doc-bypasses-the-mechanism）⇒ 把真缺陷判成「设计如此」而压下不报；⚠注：pass2 为本案抽到的是「用术语前先读定义处与值域」@L77（那条本身成立）

work-style-constant-evidence-cannot-decide-the-change.md | 非过度概括 | "列证据时逐条加一栏：「它在【变化前】读数相同吗？」相同 ⇒ 降级为背景事实，⛔ 不许当「该变化不要紧」的证据" @L23 | 无——「两个状态下都成立的命题无法区分这两个状态」是逻辑事实；危险用法已逐字限域，反方向用法（不变量当**对照组**=判别器）在 §轮136 显式写出

work-style-dump-object-leaks-credentials.md | 非过度概括 | "⛔ 永不 `print(obj)` / `print(d.get('env'))` / `json.dumps(obj)` 整对象输出" @L38 | 无——禁的是对**内容未知/外部**容器整对象输出，是形状禁令而非值过滤；域内没有输入下 dump 可能含凭据的容器是对的，代价（多打几个键名）远小于收益（凭据永久落盘）


### ws-a · 文本块 6/9

work-style-guard-wrong-missing-value | 是 | 毯式形「取类别不取字面值（`not (x>0)`）」在【0 是合法实测值】的列上把真数据判成缺失；文件自己在 §SQL 反着写了「两种病必须两个判据」却不上抬到通用规则
work-style-verify-source-liveness | 否 | 禁的动作是「不查源就宣布死活」，该动作在任何域都不对，不依赖某个域才有例外
work-style-check-memory-before-writing-instructions | 否 | 禁的动作是「凭记忆写下会被别人照做的东西」，错在作用对象被消费，与域无关
work-style-grep-hit-may-be-a-comment | 是 | 「必须看上下文是赋值还是散文」在**非代码文本**域（.md 锚点/提示词、.bat、账本行）不适用：那里「存在」就是字面出现，照字面执行造不出判据
work-style-scope-resolution-must-use-ast | 否 | 禁的是一条无闭区间语义的**规则形状**（纯机制，已带同一行 2251 双向自证），结构上不构成「放行域被挡」
work-style-self-proof-must-not-touch-prod | 是 | 「字面量出现在 connect/open/Path 里 ⇒ ⛔ 不要运行它」把 `:memory:`／`/tmp` 这类**安全目标**的脚本一起拒跑，而它恰是本条要推的安全自证手段
work-style-silent-drop-confident-total | 否 | 「静默丢弃+全称措辞」是失效形状本身而非禁令，各处方均带前提（只要没穷举过全域／凡否定性结论），前提成立时该动作任何域都不对
work-style-endpoint-formula-lives-with-its-producer | 否 | 禁的是「从旁边分项猜聚合公式」，任何域都不对；生产者不可读时出口是「标未核」，例外 ② 已显式写出
work-style-term-before-claim | 是 | §4「设计如此优先于缺陷／报缺陷前必查三处」在**那三处本身就是被审对象或事后辩护**时（本仓 requirement-in-doc-is-not-implemented、writing-a-doc-bypasses-the-mechanism）会把真缺陷压下不报
work-style-constant-evidence-cannot-decide-the-change | 否 | 「两个状态下都成立的命题无法区分这两个状态」是逻辑事实，且反方向用法（不变量当对照组=判别器）已逐字写出
work-style-dump-object-leaks-credentials | 否 | 禁的是对内容未知/外部容器整对象输出，属形状禁令而非值过滤，域内无任何输入下该动作是对的
小计：是=4 · 否=7 · 判不了=0


### ws-a · 文本块 7/9

guard-wrong-missing-value.md | 是 | ⛔ `not (x>0)` 把合法 0 判成缺失 / ✅ `x is None` 保留合法零 · 域开（未限定「0 不可能是真值」的列）| "判据取**类别**不取**字面值**：`if not (x > 0)` 同时挡 None/0/0.0/负数；写 `if x is None` 就只挡一个。"
verify-source-liveness.md | 否 | ⛔ 不查源就宣布死活 / ✅ 查了官方套餐页+分发渠道再判 · 域闭（限定为判数据源死活/停更）| "判一个数据源「已死 / 无压榨价值 / blocked 不追」之前，必须先查它的**官方套餐页 + 官方分发渠道**"
check-memory-before-writing-instructions.md | 否 | ⛔ 凭记忆写会被照做的东西 / ✅ 凭记忆写不会被消费的私人断言 · 域闭（限定为「别人/未来的我会照着做」的东西）| "凡我要写下一份【别人/未来的我会照着做】的东西 —— cron 提示词 · 复核单 · agent brief · TODO 步骤 —— ⚠ **先 `grep` 那个域的记忆库关键词**，⛔ 不是凭"我记得"。"
grep-hit-may-be-a-comment.md | 是 | ⛔ 把「命中数」当「被设置」 / ✅ 非代码文本域按字面出现判存在 · 域开（「是否存在」未限成「代码里是否被设置」）| "问「**X 是否被设置/是否存在**」时，`grep X` 的**命中行数不是判据** …… 必须看命中的**上下文是赋值还是散文**。"
scope-resolution-must-use-ast.md | 否 | ⛔ 无闭区间语义的缩进启发式 / ✅ `ast` 的 `lineno <= n <= end_lineno` · 域闭（限定为「行 → 作用域归属」）| "**「行 → 作用域归属」一律用结构解析（`ast`，判据含 `lineno <= n <= end_lineno`）；⛔ 禁止任何「取最近一个缩进更小的 `def`」式启发式**"
self-proof-must-not-touch-prod.md | 是 | ⛔ 字面量出现在 `connect(`/`open(`/`Path(` 就禁跑 / ✅ 字面量指向临时区或内存库的脚本可跑 · 域开（未限成「字面量指向生产资源」）| "只要它【字面量】出现在调用里 ⇒ ⛔ **不要运行它**，改用【纯静态断言】或【另一条通路】验证。"
silent-drop-confident-total.md | 否 | ⛔ 没穷举全域就用全称词 / ✅ 穷举过全域后用全称词 · 域闭（自带前提「只要没穷举过全域」）| "**措辞降级** —— 只要没穷举过全域，就不用全称词。"
endpoint-formula-lives-with-its-producer.md | 否 | ⛔ 从旁边分项猜聚合公式 / ✅ 从产出那一行读、读不到就标未核 · 域闭（限定为判据/指标的口径）| "判据：**「这个数的公式，我是从【产出它的那一行】读的，还是从【它旁边的分项】猜的？」**"
term-before-claim.md | 是 | ⛔ 「设计如此」直接结案 / ✅ 「设计如此」当待核证据 · 域开（未排除那三处本身是被审对象/事后辩护）| "⇒ **报「缺陷」前必须查三处：代码注释 · 配置 · 设计文档。**"
constant-evidence-cannot-decide-the-change.md | 否 | ⛔ 拿不变量当效应量 / ✅ 拿不变量当对照组 · 域闭（写明「把它当【效应量】用」才算）| "「不变量判不了变化」管的是**把它当【效应量】**用；⚠ **把它当【对照组】**用则恰好相反"
dump-object-leaks-credentials.md | 否 | ⛔ 对内容未知/外部容器整对象输出 / ✅ 白名单键名 + 只打长度/键名 · 域闭（自述管「我根本没意识到手上这个对象里有凭据」）| "⛔ **永不 `print(obj)` / `print(d.get('env'))` / `json.dumps(obj)` 整对象输出。**"


### ws-a · 文本块 8/9

落盘被我的 harness 拦下（"Subagents should return findings as text, not write report files"）⇒ 我无法创建 `C:/Users/<USER>\finagent\logs\tmp\_goal1\report_ws-a.md`。内容如下，请 lead 代为落盘（⛔ 未写、未改仓里任何文件）。

```
# report_ws-a —— work-style 准则「过度概括」审计（第 1~11 条）

列义：现判 = 本轮对该准则的判决（「败」=过度概括，存在被毯式形挡掉的正确域；「否」=非过度概括）
      漏掉的维度或因素 = 该准则毯式形没写出来的那个前提/域
      补上后判决会翻吗 = 把该前提写进去之后，本条判决是否从「败」翻回「否」

对象 | 现判 | 漏掉的维度或因素 | 补上后判决会翻吗
work-style-guard-wrong-missing-value.md | 败 | 「0 是这一列的合法实测值」这一维（停牌 turnover=0、真实为零的收益率/分红）；文件 §SQL 已写「两种病必须两个判据」却没上抬为通用前提 | 会
work-style-verify-source-liveness.md | 否 | 无遗漏（禁的是「不查源就宣布死活」，任一域都不对）；唯一窄口=⓪用本仓 A 股日历答「正常」，对不跟 A 股日历更新的源（外盘/加密/月频宏观）会漏真停更，但 ① 查源紧随其后 | 未核（该窄口从未被触发过样例）
work-style-check-memory-before-writing-instructions.md | 否 | 无遗漏（禁的动作错在「作用对象会被别人照做」，与域无关）；记忆过期风险由同文件「先跑一次让那个名字现形」反向兜住 | 不会
work-style-grep-hit-may-be-a-comment.md | 败 | 「被问对象是非代码文本」这一维（.md 锚点/提示词、.bat、INDEX.jsonl 账本行）——那里「是否存在」的定义就是字面出现，.md 上不存在「赋值上下文」 | 会
work-style-scope-resolution-must-use-ast.md | 否 | 无遗漏（禁的是一条无闭区间语义的规则形状，纯机制）；已带同一行 2251 的双向自证 | 不会
work-style-self-proof-must-not-touch-prod.md | 败 | 「字面量指向的目标是不是生产资源」这一维——sqlite3.connect(":memory:") / open("/tmp/x.json") 被同一正则命中后仍被禁跑，而它是本条推荐的安全自证手段本身 | 会
work-style-silent-drop-confident-total.md | 否 | 无遗漏（「静默丢弃+全称措辞」是失效形状本身，不是禁令）；各处方自带前提「只要没穷举过全域」「凡否定性结论」 | 不会
work-style-endpoint-formula-lives-with-its-producer.md | 否 | 无遗漏；仅 ②（观测点判别候选公式）与 ③（只给分项就标未核）之间缺一条界=「有没有判别量」，属可补、不改判 | 不会
work-style-term-before-claim.md | 败 | 「那三处本身就是被审对象、或是事后补写的辩护」这一维（本仓两例：requirement-in-doc-is-not-implemented、writing-a-doc-bypasses-the-mechanism） | 会
work-style-constant-evidence-cannot-decide-the-change.md | 否 | 无遗漏（「两状态下都成立的命题无法区分两状态」是逻辑事实）；反方向用法（不变量当对照组=判别器）已逐字写出 | 不会
work-style-dump-object-leaks-credentials.md | 否 | 无遗漏（禁的是对内容未知/外部容器整对象输出，形状禁令非值过滤；代价≪收益） | 不会

## 扫过的域（逐文件全文，非抽样）
11 个 work-style 记忆文件全文已读 + 各文件自述的域声明（description/文件头/节标题，准则 19）：
guard-wrong-missing-value · verify-source-liveness · check-memory-before-writing-instructions ·
grep-hit-may-be-a-comment · scope-resolution-must-use-ast · self-proof-must-not-touch-prod ·
silent-drop-confident-total · endpoint-formula-lives-with-its-producer · term-before-claim ·
constant-evidence-cannot-decide-the-change · dump-object-leaks-credentials

## 小计
现判「败」= 4（guard-wrong-missing-value · grep-hit-may-be-a-comment · self-proof-must-not-touch-prod · term-before-claim）
现判「否」= 7
「规则对·缺明示例外」= 0（逐条核过「文件自己是否用了没写出的例外」：#8 的观测点判别、#10 的对照组用法、
#11 的 list(d.keys())、#6 的 clean_test_orders.py 差别，一律**写在文件里**，故不成立）
判不了 = 0

## 与 pass2 抽取口径的差异（供核对，勿混判）
_pass2_out.txt 对 #1 / #6 / #9 抽到的「规定式句」不含我据以判「败」的那一行：
#1 pass2 抽到的是「上游各路径对拿不到的列一律 df[col] = 0.0」等描述句（我判的是 L30 的处方句）；
#6 pass2 抽到的是「自证不得修改生产文件」@L58（那条本身成立，我判的是 L72-73「字面量⇒不要运行它」）；
#9 pass2 抽到的是「用术语前先读定义处与值域」@L77（那条本身成立，我判的是 §4 L33/L40）。
⇒ 若下游按 pass2 的抽取句逐条对齐，这三条需以行号重新对位，否则会把判决挂到错的句子上。
```

回 lead 一行：目标路径 `C:/Users/<USER>\finagent\logs\tmp\_goal1\report_ws-a.md`（**未落盘——我的 harness 禁止 subagent 写报告文件，请 lead 代写**）· 条数 **11**（败 4 · 否 7 · 判不了 0）· 最看好的 1 条（可复制）：

`work-style-self-proof-must-not-touch-prod.md L72-73「只要它【字面量】出现在调用里 ⇒ ⛔ 不要运行它」：sqlite3.connect(":memory:") / open("/tmp/x.json") 同样命中该 grep，于是只写内存/临时区的脚本被拒跑——而它正是本条要推的安全自证手段本身。`


### ws-a · 文本块 9/9

① **审的域/清单**：`work-style-*` 记忆文件 **11 条**（`partition_workstyle.py` 分出 58 候选 → `_pass2_out.txt` 最热档 32 条中的**第 1–11 条**，按该段出现顺序）。逐文件读了**全文**，另读各文件自述的域声明（description/文件头，准则 19）。

② **判决计数（按你原文问法：「这条准则是否从单一事故过度概括 ⇒ 把本该放行的情形也挡了」）**
- **是（过度概括 / 挡住本该放行的情形）= 4**
- **否 = 7**
- **判不了 = 0**

⚠ 我没有把它换算成「真阴性 / 假阴性」两个词 —— 极性取决于你把「准则开火」记成阳还是阴（我这一腿的口径是同义反复的「是/否」）。要换算请按你的表头定，我不替你静默改名。

③ **新发现的（= 是 的那 4 条，逐条可复制）**
1. `work-style-guard-wrong-missing-value.md L30` —— 判据取类别不取字面值：`if not (x > 0)` 同时挡 None/0/0.0/负数；写 `if x is None` 就只挡一个。 ⇒ 某列上 0 是合法实测值（停牌 turnover=0、真实为零的收益率/分红）时把真数据判成缺失；文件 §SQL 已写「两种病必须两个判据」却没上抬为通用前提。
2. `work-style-grep-hit-may-be-a-comment.md L11-12` —— 问「X 是否被设置/是否存在」时，`grep X` 的命中行数不是判据……必须看命中的上下文是赋值还是散文。 ⇒ 被问对象是**非代码文本**（.md 锚点/提示词、.bat、INDEX.jsonl 账本行）时不适用：那里「存在」的定义就是字面出现。
3. `work-style-self-proof-must-not-touch-prod.md L72-73` —— 只要它【字面量】出现在调用里 ⇒ ⛔ 不要运行它，改用【纯静态断言】或【另一条通路】验证。 ⇒ `sqlite3.connect(":memory:")` / `open("/tmp/x.json")` 同样命中该 grep，只写内存/临时区的脚本被拒跑，而它正是本条要推的安全自证手段本身。
4. `work-style-term-before-claim.md L40`（同节标题 L33「设计如此」优先于「缺陷」）—— 报「缺陷」前必须查三处：代码注释 · 配置 · 设计文档。 ⇒ 那三处本身是被审对象或事后补写的辩护时（本仓两例：`requirement-in-doc-is-not-implemented`、`writing-a-doc-bypasses-the-mechanism`）把真缺陷判成「设计如此」而压下不报。

⚠ **口径偏差（必读）**：`_pass2_out.txt` 为 #1 / #6 / #9 抽到的「规定式句」**不含**我据以判「是」的那一行（#1 抽到的是「上游各路径对拿不到的列一律 `df[col]=0.0`」等描述句；#6 抽到的是 L58「自证不得修改生产文件」；#9 抽到的是 L77「用术语前先读定义处与值域」）。下游若按 pass2 抽取句对齐，这 3 条须**以行号重新对位**，否则判决会挂到错的句子上。

④ **落盘**：**未落盘** —— 我调 Write 写 `logs/tmp/_goal1/report_ws-a.md` 被本 leg 的 harness 拒绝（"Subagents should return findings as text, not write report files"），故结论正文即上文 ①–③（lead 若要盘上文件，需代为落盘或改由 main 写）。未跑完：无（11/11 已判）。


---


## ws-b —— 记忆 ① 腿 B（11 件 work-style 记忆）

> transcript：`agent-aws-b-3c3642e023155ba1.jsonl` · assistant 文本块 **13** · 全部收录（⛔ 未删）


### ws-b · 文本块 1/13

I'll read all 11 files, starting with the first batch.


### ws-b · 文本块 2/13

Reading the next batch.


### ws-b · 文本块 3/13

I've read all 11 files in full (plus the cited siblings where they carried the evidence). Here is the adjudication.

Paths: all under `C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\` (given once here; each block names its stem).

```
[work-style-itick-nine-errors.md]
VERDICT: 过度概括
逐字: "「每 X 分钟」必须来自实测或库 COUNT —— 禁止「计划数 × 单价」。"  @五条硬规矩 §1 (L58)
反例域: 事前估算/容量规划 —— run 还没跑、实测值不存在，此刻「计划数 × 单价」是唯一可得的量；标注「预计/估计」即正确，毯式形却把这条通路整条禁掉。同形状第二条：「0 根 / 0 调用」= 代码 bug —— 合法的提前跳过（缓存命中 / 非交易日 / 标的不在本轮池）同样产出 0 调用，会被判成 bug 去「修」正确代码。
备注: 它自己的 §3 已把正确修法定成【降级措辞】（「纯推理只能叫逻辑上应该」）⇒ §1 的「禁止来源」比 §3 宽，两条互相打架。

[work-style-resolvable-is-not-member.md]
VERDICT: 非过度概括
逐字: "读到「N/N ✓ / 全部命中 / 都对上了」⇒ 先问「它断言的是哪件事？」"  @How to apply 1 (L53)
反例域: 无 —— 因为本条主体是【backlog_status.py 的 ✓ 断言「账本里存在某个同号行」】这个语义事实 + 命名空间唯一性，不是一条禁令；动作全是「先问 / 先读 provenance」，结构上不禁止任何正确动作。
备注: 两处略宽但未成禁令：①「跨域传序号⇒必须带表名/前缀」—— 文件自己展示的 `(id, desc[:50])` 配对路径并不需要前缀；②「⛔ 别再重推第三遍」—— 文件自己记了标签消歧会【静默退回】，工件衰减时重推反而是对的。

[work-style-select-star-positional-coupling.md]
VERDICT: 过度概括
逐字: "用 `INSERT OR IGNORE` 而非 `OR REPLACE` 保列。"  @How to apply 4 (L36)
反例域: 需要【覆盖/更正已有行】的刷新通路 —— 撞主键时 `OR IGNORE` 静默丢弃新行 ⇒ 更正写不进去，下游继续读旧值。且文件 §2026-10-04 自己逐字写「⛔ **不是 `INSERT OR REPLACE` 本身**」「错在列清单」—— 那条毯式形与文件后半段直接打架。
备注: 同族第二条毯式形「读行一律按列名 / ⛔ 不用元组位置解包」也过宽：对【手写、显式列清单】的 `SELECT a,b,c`，位置解包是安全的、被它一并禁掉。

[work-style-list-memory-names-before-trusting-grep.md]
VERDICT: 过度概括
逐字: "进新域先 `ls` 全部文件名：**名字本身就是最好的索引**"  @⇒ 判据 (L58)
反例域: 名字不携带信息或域不由目录定义的场合 —— 哈希/机器生成文件名、生成物目录、或「所有提到 X 的文件」这种内容域：「名字本身就是最好的索引」为假、`ls` 零信号，而毯式形把「只 grep」定为错；⭐ 名字总数远超上下文预算时，「先 ls 全部文件名」本身就与本仓「索引会挤爆上下文」的结论相冲突。
备注: 文件自己声明的域是【记忆库】（描述性 kebab 名、数百文件 ⇒ 域内成立）；越界（连同同族 `work-style-list-domain-files-before-grep` 的「任何域」外推）就在上面那个域翻车。

[work-style-quantized-baseline-detects-corruption.md]
VERDICT: 过度概括
逐字: "某格比它的邻格高【一个数量级】以上 ⇒ 该格不是同一个生成过程来的 ⇒ 存在第二条写入路径。"  @⭐判据 (L24)
反例域: 真分布【本身原子化/被截断】的字段 —— A股涨跌停 `±10.00`、封顶/取整值（分红 1.00%、整点利率）—— 邻域平坦而该格是真尖峰；照字面执行会把它判成「第二条写入路径」，再用「坏行 ≈ 总量 − 基线」把正确数据量成待修行。
备注: 文件写了三条限制（含「平滑假设…是假定」），但那是【假定声明】，不是【原子分布】这个反例的形状 ⇒ 挡不住本域（本仓数据正含涨跌停）。

[work-style-selfcheck-zero-findings-is-not-clean.md]
VERDICT: 规则对·缺明示例外
逐字: "· **外部命中 N 件 · 自查命中 0 件 ⇒ ⭐ 是【自查坏了】，⛔ 不是我干净了** ✓"  @⇒判据 (L32)
反例域(隐藏 carve-out): 外部命中【全部落在自查那组四问没覆盖的类型】—— 文件自己那个「第四件」（逐字「我四问里根本没问到那类」）就是它；这条 carve-out 被【用了】却从未写进判据 ⇒ 后来者照除法会把「问题集没覆盖」误判成「自查坏了」，并据此续/砍那个 cron。
备注: 同族 [[work-style-a-rule-not-on-a-path-is-not-a-rule]]。

[work-style-tier-not-delete.md]
VERDICT: 过度概括
逐字: "太长 ⇒ **分层/折叠/分级预算**（一个都不删）"  @How to apply ① (L30)
反例域: 内容【必须被逐次消费才成立】时 —— 可打钩的清单（⭐ 文件 §1 ① 自己逐字写「打钩正是这张卡的全部意义」）、必须 active 的规则全文 —— 分层 = 默认不读 = 与删除同一代价（功能静默失效，而「文件变小了」全绿）。文件把这个事实只用在了【删除】那一支，没写进【分层】那一支。
备注: §2 把分层的代价只写成「会重新发现旧层的东西」（对【知识】成立），对【规则/清单】那半失明。

[work-style-answer-the-asked-list.md]
VERDICT: 非过度概括
逐字: "先数他有几问，再数我答了几问。两个数不等 ⇒ 不许收尾。"  @⇒ 一句话 (L36)
反例域: 无 —— 因为「没做但该答」那一支，文件第 3 条已给出显式出口（「显式说明第 N 项我不答，因为…」≠ 沉默跳过）⇒ 毯式形在它自己的域内不禁止任何正确动作。
备注: 唯一可挑：它把【覆盖】做成了【整数相等】这个代理量（项被后文作废、或已在上一轮答过时两数合理不等）—— 但出口已写在同一文件里，故不判过度概括。

[work-style-field-may-exist-in-another-form.md]
VERDICT: 非过度概括
逐字: "⛔ 不许就此写「X 不存在」—— ⭐ 先问：它是不是以【别的形态】存在？"  @文件头判据 (L11)
反例域: 无 —— 毯式形禁的是「【直接】下不存在」（第一遍就下），并同时给了有界补动作（「先问…换一个再找一次」）⇒ 一次穷尽的第一遍之后仍可下不存在；没有「⛔ 永不下不存在」这种形状。
备注: 它只防假阴性方向 —— 对自己引入的假阳性（换切法时 substring / JSON 键字面量命中同名的【不同】对象 ⇒ 误判「以别的形态存在」）失明（准则 05/17）；那属于「会误判」不是「禁正确动作」，故不入过度概括。

[work-style-memory-tier-b-long-hooks.md]
VERDICT: 非过度概括
逐字: "2. **首选动作是【分层】⛔ 不是删**（[[work-style-tier-not-delete]]）：搬去 **`MEMORY-INDEX-B.md`**"  @判据 2 (L18)
反例域: 无 —— 毯式形写的是「首选」，且它的动作（分层）在任何域都不比「删」更差；本条主体是机制量：上限单位 = 字符非字节（`len(text)`=25,283 ↔ `stat`=46,039 字节）、生成器口径 = 两层点名之和、临时件落进自己扫描域污染计数。
备注: 是 #7 那条毯式形的一次具体执行（把行为规则的长钩子也搬进 ⛔ 自动加载的 B 层）；因 MEMORY.md 仍留 ≤200 字短钩子、规则的操作形态没丢，故本条本身不判过度概括。

[work-style-salvage-must-scan-credentials.md]
VERDICT: 过度概括
逐字: "⭐ 判据只有这一个（`??` = 会进 · `!!`/空 = 被忽略），⛔ 不认 `check-ignore`。"  @§2026-09-27 ⇒ 判据 (L47)
反例域: ①产出目录【不在任何 git 仓内】（如本机 memory 库）②路径【尚未存在】（想落盘前先判 —— 正是本文件 description 里那句「先判该目录会不会被 git 收走」要的）—— 两域的 `git status --porcelain <path>` 都返回【空】，而判据字典把「空」读成「被忽略（安全）」；此时被禁的 `check-ignore` 才是唯一能区分「被忽略 / 不存在 / 不在仓内」的工具。
备注: 「⛔ 不认 check-ignore」的理由逐字是【本仓实测】给过矛盾答案 —— 一个局部实测被写成全域禁令；另 `A`（已 staged）既不是 `??` 也不是空，两值字典对它给不出判决。
```

汇总: 过度概括 6（#1 #3 #4 #5 #7 #11）· 规则对·缺明示例外 1（#6）· 非过度概括 4（#2 #8 #9 #10）。

两点跨条观察，供收口时用:
- 同一文件里能同时出现【毯式形】与【互相打架的兄弟条款】而不被 partition 脚本抓到（#1 的 §1 vs §3；#3 的 bullet 4 vs §2026-10-04 逐字「⛔ 不是 INSERT OR REPLACE 本身」）—— 即「自我打补丁」发生在**别的条目**上时，收窄脚本看不见。
- #7 与 #10 是同一族：#10 是 #7 那条毯式形的一次**已执行**实例（行为规则长钩子进了不自动加载的 B 层），差别只在 #10 由 MEMORY.md 的短钩子兜住了操作形态——所以「分层是否等于停用」这条判据应当按【消费者是否仍读到】来定，而不是按【文件变小了】。


### ws-b · 文本块 4/13

Delivered to team-lead via SendMessage; restating here as the deliverable.

Paths: all under `C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\`.

```
[work-style-itick-nine-errors.md]
VERDICT: 过度概括
逐字: "「每 X 分钟」必须来自实测或库 COUNT —— 禁止「计划数 × 单价」。"  @五条硬规矩 §1 (L58)
反例域: 事前估算/容量规划 —— run 还没跑、实测值不存在，此刻「计划数 × 单价」是唯一可得的量；标注「预计/估计」即正确，毯式形却把这条通路整条禁掉。同形状第二条：「0 根 / 0 调用」= 代码 bug —— 合法的提前跳过（缓存命中 / 非交易日 / 标的不在本轮池）同样产出 0 调用，会被判成 bug 去「修」正确代码。
备注: 它自己的 §3 已把正确修法定成【降级措辞】（「纯推理只能叫逻辑上应该」）⇒ §1 的「禁止来源」比 §3 宽，两条互相打架。

[work-style-resolvable-is-not-member.md]
VERDICT: 非过度概括
逐字: "读到「N/N ✓ / 全部命中 / 都对上了」⇒ 先问「它断言的是哪件事？」"  @How to apply 1 (L53)
反例域: 无 —— 因为本条主体是【backlog_status.py 的 ✓ 断言「账本里存在某个同号行」】这个语义事实 + 命名空间唯一性，不是一条禁令；动作全是「先问 / 先读 provenance」，结构上不禁止任何正确动作。
备注: 两处略宽但未成禁令：①「跨域传序号⇒必须带表名/前缀」——文件自己展示的 `(id, desc[:50])` 配对路径并不需要前缀；②「⛔ 别再重推第三遍」——文件自己记了标签消歧会【静默退回】，工件衰减时重推反而是对的。

[work-style-select-star-positional-coupling.md]
VERDICT: 过度概括
逐字: "用 `INSERT OR IGNORE` 而非 `OR REPLACE` 保列。"  @How to apply 4 (L36)
反例域: 需要【覆盖/更正已有行】的刷新通路 —— 撞主键时 `OR IGNORE` 静默丢弃新行 ⇒ 更正写不进去，下游继续读旧值。且文件 §2026-10-04 自己逐字写「⛔ **不是 `INSERT OR REPLACE` 本身**」「错在列清单」—— 那条毯式形与文件后半段直接打架。
备注: 同族第二条毯式形「读行一律按列名 / ⛔ 不用元组位置解包」也过宽：对【手写、显式列清单】的 `SELECT a,b,c`，位置解包是安全的、被它一并禁掉。

[work-style-list-memory-names-before-trusting-grep.md]
VERDICT: 过度概括
逐字: "进新域先 `ls` 全部文件名：**名字本身就是最好的索引**"  @⇒ 判据 (L58)
反例域: 名字不携带信息或域不由目录定义的场合 —— 哈希/机器生成文件名、生成物目录、或「所有提到 X 的文件」这种内容域：「名字本身就是最好的索引」为假、`ls` 零信号，而毯式形把「只 grep」定为错；⭐ 名字总数远超上下文预算时，「先 ls 全部文件名」本身就与本仓「索引会挤爆上下文」的结论相冲突。
备注: 文件自己声明的域是【记忆库】（描述性 kebab 名、数百文件 ⇒ 域内成立）；越界（连同同族 `work-style-list-domain-files-before-grep` 的「任何域」外推）就在上面那个域翻车。

[work-style-quantized-baseline-detects-corruption.md]
VERDICT: 过度概括
逐字: "某格比它的邻格高【一个数量级】以上 ⇒ 该格不是同一个生成过程来的 ⇒ 存在第二条写入路径。"  @⭐判据 (L24)
反例域: 真分布【本身原子化/被截断】的字段 —— A股涨跌停 `±10.00`、封顶/取整值（分红 1.00%、整点利率）—— 邻域平坦而该格是真尖峰；照字面执行会把它判成「第二条写入路径」，再用「坏行 ≈ 总量 − 基线」把正确数据量成待修行。
备注: 文件写了三条限制（含「平滑假设…是假定」），但那是【假定声明】，不是【原子分布】这个反例的形状 ⇒ 挡不住本域（本仓数据正含涨跌停）。

[work-style-selfcheck-zero-findings-is-not-clean.md]
VERDICT: 规则对·缺明示例外
逐字: "· **外部命中 N 件 · 自查命中 0 件 ⇒ ⭐ 是【自查坏了】，⛔ 不是我干净了** ✓"  @⇒判据 (L32)
反例域(隐藏 carve-out): 外部命中【全部落在自查那组四问没覆盖的类型】—— 文件自己那个「第四件」（逐字「我四问里根本没问到那类」）就是它；这条 carve-out 被【用了】却从未写进判据 ⇒ 后来者照除法会把「问题集没覆盖」误判成「自查坏了」，并据此续/砍那个 cron。
备注: 同族 [[work-style-a-rule-not-on-a-path-is-not-a-rule]]。

[work-style-tier-not-delete.md]
VERDICT: 过度概括
逐字: "太长 ⇒ **分层/折叠/分级预算**（一个都不删）"  @How to apply ① (L30)
反例域: 内容【必须被逐次消费才成立】时 —— 可打钩的清单（⭐ 文件 §1 ① 自己逐字写「打钩正是这张卡的全部意义」）、必须 active 的规则全文 —— 分层 = 默认不读 = 与删除同一代价（功能静默失效，而「文件变小了」全绿）。文件把这个事实只用在了【删除】那一支，没写进【分层】那一支。
备注: §2 把分层的代价只写成「会重新发现旧层的东西」（对【知识】成立），对【规则/清单】那半失明。

[work-style-answer-the-asked-list.md]
VERDICT: 非过度概括
逐字: "先数他有几问，再数我答了几问。两个数不等 ⇒ 不许收尾。"  @⇒ 一句话 (L36)
反例域: 无 —— 因为「没做但该答」那一支，文件第 3 条已给出显式出口（「显式说明第 N 项我不答，因为…」≠ 沉默跳过）⇒ 毯式形在它自己的域内不禁止任何正确动作。
备注: 唯一可挑：它把【覆盖】做成了【整数相等】这个代理量（项被后文作废、或已在上一轮答过时两数合理不等）—— 但出口已写在同一文件里，故不判过度概括。

[work-style-field-may-exist-in-another-form.md]
VERDICT: 非过度概括
逐字: "⛔ 不许就此写「X 不存在」—— ⭐ 先问：它是不是以【别的形态】存在？"  @文件头判据 (L11)
反例域: 无 —— 毯式形禁的是「【直接】下不存在」（第一遍就下），并同时给了有界补动作（「先问…换一个再找一次」）⇒ 一次穷尽的第一遍之后仍可下不存在；没有「⛔ 永不下不存在」这种形状。
备注: 它只防假阴性方向 —— 对自己引入的假阳性（换切法时 substring / JSON 键字面量命中同名的【不同】对象 ⇒ 误判「以别的形态存在」）失明（准则 05/17）；那属于「会误判」不是「禁正确动作」，故不入过度概括。

[work-style-memory-tier-b-long-hooks.md]
VERDICT: 非过度概括
逐字: "2. **首选动作是【分层】⛔ 不是删**（[[work-style-tier-not-delete]]）：搬去 **`MEMORY-INDEX-B.md`**"  @判据 2 (L18)
反例域: 无 —— 毯式形写的是「首选」，且它的动作（分层）在任何域都不比「删」更差；本条主体是机制量：上限单位 = 字符非字节（`len(text)`=25,283 ↔ `stat`=46,039 字节）、生成器口径 = 两层点名之和、临时件落进自己扫描域污染计数。
备注: 是 #7 那条毯式形的一次具体执行（把行为规则的长钩子也搬进 ⛔ 自动加载的 B 层）；因 MEMORY.md 仍留 ≤200 字短钩子、规则的操作形态没丢，故本条本身不判过度概括。

[work-style-salvage-must-scan-credentials.md]
VERDICT: 过度概括
逐字: "⭐ 判据只有这一个（`??` = 会进 · `!!`/空 = 被忽略），⛔ 不认 `check-ignore`。"  @§2026-09-27 ⇒ 判据 (L47)
反例域: ①产出目录【不在任何 git 仓内】（如本机 memory 库）②路径【尚未存在】（想落盘前先判 —— 正是本文件 description 里那句「先判该目录会不会被 git 收走」要的）—— 两域的 `git status --porcelain <path>` 都返回【空】，而判据字典把「空」读成「被忽略（安全）」；此时被禁的 `check-ignore` 才是唯一能区分「被忽略 / 不存在 / 不在仓内」的工具。
备注: 「⛔ 不认 check-ignore」的理由逐字是【本仓实测】给过矛盾答案 —— 一个局部实测被写成全域禁令；另 `A`（已 staged）既不是 `??` 也不是空，两值字典对它给不出判决。
```

汇总: 过度概括 6（#1 #3 #4 #5 #7 #11）· 规则对·缺明示例外 1（#6）· 非过度概括 4（#2 #8 #9 #10）。

跨条两点:
- 同一文件里【毯式形】与【互相打架的兄弟条款】可并存而不被 partition 脚本抓到（#1 §1 vs §3；#3 bullet4 vs §2026-10-04 逐字「⛔ 不是 INSERT OR REPLACE 本身」）——「补丁打在别的条目上」时收窄脚本看不见。
- #7 与 #10 同族：#10 是 #7 那条毯式形的一次已执行实例，差别只在 MEMORY.md 的短钩子兜住了操作形态 ⇒ 「分层是否=停用」应按【消费者是否仍读到】判，⛔ 不按【文件变小了】判。

未写任何文件；本轮只有读取和一次 SendMessage。


### ws-b · 文本块 5/13

11 条判决（未判:0 个）

```
1. work-style-itick-nine-errors.md | 过度概括 | "「每 X 分钟」必须来自实测或库 COUNT —— 禁止「计划数 × 单价」。" L58 | 事前估算域:run 未跑、无实测，计划数×单价+标注「预计」即正确，被整条禁掉（同形状第二条 L62「0 根 / 0 调用 = 代码 bug」会把缓存命中/非交易日的合法跳过判成 bug）
2. work-style-resolvable-is-not-member.md | 非过度概括 | "读到「N/N ✓ / 全部命中」⇒ 先问「它断言的是哪件事？」" L53 | 无——主体是「✓ 断言存在某个同号行」的语义事实，动作全是「先问/先读」，结构上不禁止正确动作
3. work-style-select-star-positional-coupling.md | 过度概括 | "用 INSERT OR IGNORE 而非 OR REPLACE 保列。" L36 | 覆盖/更正已有行的刷新通路:OR IGNORE 撞主键静默丢新行；文件 §2026-10-04(L91) 自己逐字「⛔ 不是 INSERT OR REPLACE 本身」「错在列清单」=与前半段打架
4. work-style-list-memory-names-before-trusting-grep.md | 过度概括 | "进新域先 ls 全部文件名：名字本身就是最好的索引" L57-58 | 哈希/机器生成名域、内容定义域（「所有提到 X 的文件」）:「名字即索引」为假、ls 零信号，毯式形把「只 grep」定为错；名字总量超上下文预算时「先 ls 全部」本身与「索引挤爆上下文」冲突
5. work-style-quantized-baseline-detects-corruption.md | 过度概括 | "某格比它的邻格高【一个数量级】以上 ⇒ 存在第二条写入路径" L24 | 真分布本身原子化/被截断的域:A股涨跌停 ±10.00、分红 1.00%——邻域平坦而该格是真尖峰，会被判成第二条写入路径并按「坏行≈总量−基线」(L44)把正确数据量成待修行
6. work-style-selfcheck-zero-findings-is-not-clean.md | 规则对·缺明示例外 | "外部命中 N 件 · 自查命中 0 件 ⇒ 是【自查坏了】" L32 | 外部命中全落在四问未覆盖的类型:文件自己那个「第四件」（逐字「我四问里根本没问到那类」L25-26）被【用了】却从未写进判据 ⇒ 会把「问题集没覆盖」误判成「自查坏了」
7. work-style-tier-not-delete.md | 过度概括 | "太长 ⇒ 分层/折叠/分级预算（一个都不删）" L30 | 内容必须被逐次消费才成立时:可打钩清单（§1①L19 自己逐字「打钩正是这张卡的全部意义」）、必须 active 的规则全文——分层=默认不读=与删除同一代价，而「文件变小了」全绿
8. work-style-answer-the-asked-list.md | 非过度概括 | "两个数不等 ⇒ 不许收尾。" L36 | 无——「没做但该答」那支第3条(L31)已给显式出口（「显式说明第 N 项我不答」≠ 沉默跳过），不外扩即不禁止正确动作
9. work-style-field-may-exist-in-another-form.md | 非过度概括 | "⛔ 不许就此写「X 不存在」——先问：它是不是以【别的形态】存在？" L11 | 无——禁的是「【直接】下不存在」且有界（换一个再找一次），一次穷尽的第一遍之后仍可下不存在；只防假阴性、对假阳性失明（属「会误判」非「禁正确动作」）
10. work-style-memory-tier-b-long-hooks.md | 非过度概括 | "首选动作是【分层】⛔ 不是删" L18 | 无——写的是「首选」，分层在任何域都不比删更差；主体是机制量（字符≠字节 len(text)=25,283 ↔ stat=46,039；生成器口径=两层点名之和 L20-21）
11. work-style-salvage-must-scan-credentials.md | 过度概括 | "判据只有这一个（?? = 会进 · !!/空 = 被忽略），⛔ 不认 check-ignore" L47 | ①路径不在任何 git 仓内（如本机 memory 库）②路径尚未存在（落盘前先判——description 里「先判该目录会不会被 git 收走」要的）:两域 status --porcelain 都返回【空】，判据字典把「空」读成「被忽略(安全)」，而被禁的 check-ignore 才是唯一能区分「被忽略/不存在/不在仓内」的工具
```

汇总: 过度概括 6（#1 #3 #4 #5 #7 #11）· 规则对·缺明示例外 1（#6）· 非过度概括 4（#2 #8 #9 #10）· 未判:0。同一份内容也已通过 SendMessage 发给 team-lead。本轮只读，未写任何文件。


### ws-b · 文本块 6/13

work-style-itick-nine-errors.md | 过度概括 | "「每 X 分钟」必须来自实测或库 COUNT —— 禁止「计划数 × 单价」。" L58 | 事前估算域:run 未跑、无实测，计划数×单价+标注「预计」即正确，却被整条禁掉（同形状第二条 L62「0 根 / 0 调用 = 代码 bug」会把缓存命中/非交易日的合法跳过判成 bug）
work-style-resolvable-is-not-member.md | 非过度概括 | "读到「N/N ✓ / 全部命中」⇒ 先问「它断言的是哪件事？」" L53 | 无——主体是「✓ 断言存在某个同号行」这个语义事实，动作全是「先问/先读」，结构上不禁止任何正确动作
work-style-select-star-positional-coupling.md | 过度概括 | "用 INSERT OR IGNORE 而非 OR REPLACE 保列。" L36 | 覆盖/更正已有行的刷新通路:OR IGNORE 撞主键静默丢新行；且文件 §2026-10-04(L91) 自己逐字「⛔ 不是 INSERT OR REPLACE 本身」「错在列清单」=与前半段打架
work-style-list-memory-names-before-trusting-grep.md | 过度概括 | "进新域先 ls 全部文件名：名字本身就是最好的索引" L57-58 | 哈希/机器生成名域、内容定义域（「所有提到 X 的文件」）:「名字即索引」为假、ls 零信号，毯式形却把「只 grep」定为错；名字总量超上下文预算时「先 ls 全部」本身与「索引挤爆上下文」冲突
work-style-quantized-baseline-detects-corruption.md | 过度概括 | "某格比它的邻格高【一个数量级】以上 ⇒ 存在第二条写入路径" L24 | 真分布本身原子化/被截断的域:A股涨跌停 ±10.00、分红 1.00%——邻域平坦而该格是真尖峰，会被判成第二条写入路径并按「坏行≈总量−基线」(L44)把正确数据量成待修行
work-style-selfcheck-zero-findings-is-not-clean.md | 规则对·缺明示例外 | "外部命中 N 件 · 自查命中 0 件 ⇒ 是【自查坏了】" L32 | 外部命中全落在四问未覆盖的类型时:文件自己那个「第四件」（逐字「我四问里根本没问到那类」L25-26）被【用了】却从未写进判据 ⇒ 会把「问题集没覆盖」误判成「自查坏了」
work-style-tier-not-delete.md | 过度概括 | "太长 ⇒ 分层/折叠/分级预算（一个都不删）" L30 | 内容必须被逐次消费才成立时:可打钩清单（§1①L19 自己逐字「打钩正是这张卡的全部意义」）、必须 active 的规则全文——分层=默认不读=与删除同一代价，而「文件变小了」全绿
work-style-answer-the-asked-list.md | 非过度概括 | "两个数不等 ⇒ 不许收尾。" L36 | 无——「没做但该答」那支第3条(L31)已给显式出口（「显式说明第 N 项我不答」≠ 沉默跳过），不外扩即不禁止正确动作
work-style-field-may-exist-in-another-form.md | 非过度概括 | "⛔ 不许就此写「X 不存在」——先问：它是不是以【别的形态】存在？" L11 | 无——禁的是「【直接】下不存在」且有界（换一个再找一次），一次穷尽的第一遍之后仍可下不存在；只防假阴性、对假阳性失明（属「会误判」非「禁正确动作」）
work-style-memory-tier-b-long-hooks.md | 非过度概括 | "首选动作是【分层】⛔ 不是删" L18 | 无——写的是「首选」，分层在任何域都不比删更差；主体是机制量（字符≠字节 len(text)=25,283 ↔ stat=46,039；生成器口径=两层点名之和 L20-21）
work-style-salvage-must-scan-credentials.md | 过度概括 | "判据只有这一个（?? = 会进 · !!/空 = 被忽略），⛔ 不认 check-ignore" L47 | ①路径不在任何 git 仓内（如本机 memory 库）②路径尚未存在（落盘前先判——description 里「先判该目录会不会被 git 收走」要的）:两域 status --porcelain 都返回【空】，判据字典把「空」读成「被忽略(安全)」，而被禁的 check-ignore 才是唯一能区分「被忽略/不存在/不在仓内」的工具


### ws-b · 文本块 7/13

work-style-itick-nine-errors.md | 过度概括 | "「每 X 分钟」必须来自实测或库 COUNT —— 禁止「计划数 × 单价」。" L58 | 事前估算域:run 未跑、无实测，计划数×单价+标注「预计」即正确，却被整条禁掉（同形状第二条 L62「0 根 / 0 调用 = 代码 bug」会把缓存命中/非交易日的合法跳过判成 bug）
work-style-resolvable-is-not-member.md | 非过度概括 | "读到「N/N ✓ / 全部命中」⇒ 先问「它断言的是哪件事？」" L53 | 无——主体是「✓ 断言存在某个同号行」这个语义事实，动作全是「先问/先读」，结构上不禁止任何正确动作
work-style-select-star-positional-coupling.md | 过度概括 | "用 INSERT OR IGNORE 而非 OR REPLACE 保列。" L36 | 覆盖/更正已有行的刷新通路:OR IGNORE 撞主键静默丢新行；且文件 §2026-10-04(L91) 自己逐字「⛔ 不是 INSERT OR REPLACE 本身」「错在列清单」=与前半段打架
work-style-list-memory-names-before-trusting-grep.md | 过度概括 | "进新域先 ls 全部文件名：名字本身就是最好的索引" L57-58 | 哈希/机器生成名域、内容定义域（「所有提到 X 的文件」）:「名字即索引」为假、ls 零信号，毯式形却把「只 grep」定为错；名字总量超上下文预算时「先 ls 全部」本身与「索引挤爆上下文」冲突
work-style-quantized-baseline-detects-corruption.md | 过度概括 | "某格比它的邻格高【一个数量级】以上 ⇒ 存在第二条写入路径" L24 | 真分布本身原子化/被截断的域:A股涨跌停 ±10.00、分红 1.00%——邻域平坦而该格是真尖峰，会被判成第二条写入路径并按「坏行≈总量−基线」(L44)把正确数据量成待修行
work-style-selfcheck-zero-findings-is-not-clean.md | 规则对·缺明示例外 | "外部命中 N 件 · 自查命中 0 件 ⇒ 是【自查坏了】" L32 | 外部命中全落在四问未覆盖的类型时:文件自己那个「第四件」（逐字「我四问里根本没问到那类」L25-26）被【用了】却从未写进判据 ⇒ 会把「问题集没覆盖」误判成「自查坏了」
work-style-tier-not-delete.md | 过度概括 | "太长 ⇒ 分层/折叠/分级预算（一个都不删）" L30 | 内容必须被逐次消费才成立时:可打钩清单（§1①L19 自己逐字「打钩正是这张卡的全部意义」）、必须 active 的规则全文——分层=默认不读=与删除同一代价，而「文件变小了」全绿
work-style-answer-the-asked-list.md | 非过度概括 | "两个数不等 ⇒ 不许收尾。" L36 | 无——「没做但该答」那支第3条(L31)已给显式出口（「显式说明第 N 项我不答」≠ 沉默跳过），不外扩即不禁止正确动作
work-style-field-may-exist-in-another-form.md | 非过度概括 | "⛔ 不许就此写「X 不存在」——先问：它是不是以【别的形态】存在？" L11 | 无——禁的是「【直接】下不存在」且有界（换一个再找一次），一次穷尽的第一遍之后仍可下不存在；只防假阴性、对假阳性失明（属「会误判」非「禁正确动作」）
work-style-memory-tier-b-long-hooks.md | 非过度概括 | "首选动作是【分层】⛔ 不是删" L18 | 无——写的是「首选」，分层在任何域都不比删更差；主体是机制量（字符≠字节 len(text)=25,283 ↔ stat=46,039；生成器口径=两层点名之和 L20-21）
work-style-salvage-must-scan-credentials.md | 过度概括 | "判据只有这一个（?? = 会进 · !!/空 = 被忽略），⛔ 不认 check-ignore" L47 | ①路径不在任何 git 仓内（如本机 memory 库）②路径尚未存在（落盘前先判——description 里「先判该目录会不会被 git 收走」要的）:两域 status --porcelain 都返回【空】，判据字典把「空」读成「被忽略(安全)」，而被禁的 check-ignore 才是唯一能区分「被忽略/不存在/不在仓内」的工具


### ws-b · 文本块 8/13

work-style-itick-nine-errors | 是 | 毯式「禁止计划数×单价」连事前估算（无实测可用、标注「预计」即正确）一起禁掉；同形状的「0根/0调用=代码 bug」会把合法的提前跳过判成 bug
work-style-resolvable-is-not-member | 否 | 主体是「✓ 只证可解析」的语义事实＋命名空间唯一性，动作全是「先问/先读」，结构上不禁止任何正确动作
work-style-select-star-positional-coupling | 是 | 「用 INSERT OR IGNORE 而非 OR REPLACE」会把「覆盖/更正已有行」的刷新通路挡死（撞主键静默丢新行），且文件 §2026-10-04 自己逐字写「⛔ 不是 INSERT OR REPLACE 本身」
work-style-list-memory-names-before-trusting-grep | 是 | 「名字本身就是最好的索引 / 先 ls 全部文件名」在哈希名、内容定义域里为假（ls 零信号又挤爆上下文），却把「只 grep」定为错
work-style-quantized-baseline-detects-corruption | 是 | 「邻格高一个数量级⇒第二条写入路径」在真分布原子化/被截断的域（A股涨跌停 ±10.00、分红 1.00%）为假，会把真尖峰量成待修行、去改正确数据
work-style-selfcheck-zero-findings-is-not-clean | 是（隐藏 carve-out 型） | 「外部命中 N/自查 0 ⇒ 自查坏了」在「外部命中全落在四问覆盖之外」时为假——文件自己那个「第四件」正是该例外，却被用了没写进判据
work-style-tier-not-delete | 是 | 「太长 ⇒ 分层（一个都不删）」在内容必须被逐次消费时（可打钩清单、必须 active 的规则全文）等于删除：分层＝默认不读＝功能静默失效，而「文件变小了」全绿
work-style-answer-the-asked-list | 否 | 「两个数不等⇒不许收尾」的例外出口（显式说明第 N 项不答）已写在同一文件第 3 条里，不外扩就不挡正确动作
work-style-field-may-exist-in-another-form | 否 | 禁的是「【直接】下不存在」且有界（换一个再找一次），穷尽的第一遍之后仍可下不存在；只防假阴性、对假阳性失明属「会误判」非「禁正确动作」
work-style-memory-tier-b-long-hooks | 否 | 写的是「首选」分层不是「禁止删」，分层在任何域都不比删更差；主体是机制量（字符≠字节、生成器口径＝两层点名之和）
work-style-salvage-must-scan-credentials | 是 | 「判据只有这一个（?? 会进 / 空＝被忽略）」把「空」的另一半来源（不在 git 仓内、路径尚未存在）读成安全，同时禁掉唯一能区分三态、也是落盘前唯一可用的 check-ignore
小计：是=7 · 否=4 · 判不了=0


### ws-b · 文本块 9/13

work-style-itick-nine-errors | 是 | ⛔ 毯式域开（「禁止」无限定） | "「每 X 分钟」必须来自实测或库 COUNT —— 禁止「计划数 × 单价」。"
work-style-resolvable-is-not-member | 否 | ✅ 域闭（✓=可解析的语义事实＋「先问」型动作） | "读到「N/N ✓ / 全部命中 / 都对上了」⇒ 先问「它断言的是哪件事？」"
work-style-select-star-positional-coupling | 是 | ⛔ 毯式域开（禁令无「刷新/更正」例外） | "用 `INSERT OR IGNORE` 而非 `OR REPLACE` 保列。"
work-style-list-memory-names-before-trusting-grep | 是 | ⛔ 毯式域开（「进新域」外推到一切域） | "进新域先 `ls` 全部文件名：**名字本身就是最好的索引**"
work-style-quantized-baseline-detects-corruption | 是 | 判据域开（⇒ 无「真分布原子化」限制） | "某格比它的邻格高【一个数量级】以上 ⇒ 该格不是同一个生成过程来的 ⇒ 存在第二条写入路径。"
work-style-selfcheck-zero-findings-is-not-clean | 是（隐藏 carve-out） | ⛔ 毯式域开（除法缺「命中在问题集之外」例外） | "外部命中 N 件 · 自查命中 0 件 ⇒ ⭐ 是【自查坏了】，⛔ 不是我干净了 ✓"
work-style-tier-not-delete | 是 | ⛔ 毯式域开（「一个都不删」缺「内容须被消费」例外） | "太长 ⇒ **分层/折叠/分级预算**（一个都不删）"
work-style-answer-the-asked-list | 否 | ✅ 域闭（例外出口写在同一文件第 3 条） | "先数他有几问，再数我答了几问。两个数不等 ⇒ 不许收尾。"
work-style-field-may-exist-in-another-form | 否 | ✅ 域闭（只禁「直接」下否定且有界补动作） | "⛔ 不许就此写「X 不存在」—— ⭐ 先问：它是不是以【别的形态】存在？"
work-style-memory-tier-b-long-hooks | 否 | ✅ 域闭（是「首选」非「禁止」，主体为机制量） | "2. **首选动作是【分层】⛔ 不是删**（[[work-style-tier-not-delete]]）：搬去 **`MEMORY-INDEX-B.md`**"
work-style-salvage-must-scan-credentials | 是 | ⛔ 毯式域开（「判据只有这一个」＋⛔不认 check-ignore） | "⭐ 判据只有这一个（`??` = 会进 · `!!`/空 = 被忽略），⛔ 不认 `check-ignore`。"


### ws-b · 文本块 10/13

The lead's course correction supersedes my read-only scope for exactly one file (logs/tmp temp dir, explicitly named). Writing only that file, then reporting.


### ws-b · 文本块 11/13

Harness blocked the write (`Subagents should return findings as text, not write report files`) — so no file was created; content below.


### ws-b · 文本块 12/13

落盘请求被 harness 拒绝（逐字：`Subagents should return findings as text, not write report files.`）⇒ ⛔ 未创建 `logs/tmp/_goal1/report_ws-b.md`，未改任何文件（与本任务初始的「只读、不许写文件」一致）。内容内联如下（11 条 · 可翻 7 条）。

现判口径：审计三值 = 过度概括 / 非过度概括 / 规则对·缺明示例外；映射到你的「否/fail/败/伪/教训」时，过度概括 与 规则对·缺明示例外 都算 fail（毯式形挡住一个本来正确的动作）。

```
对象 | 现判 | 漏掉的维度或因素 | 补上后判决会翻吗
work-style-itick-nine-errors | 过度概括 | 事前估算域：run 未跑、无实测可用时「计划数 × 单价 + 标注预计」是唯一正确口径，被「禁止」整条挡掉；同形状第二条「0根/0调用=代码 bug」漏掉合法提前跳过（缓存命中/非交易日） | 会
work-style-resolvable-is-not-member | 非过度概括 | 无（域闭：主体是「✓ 只证可解析」的语义事实＋命名空间唯一性，动作全是「先问/先读」） | 不会
work-style-select-star-positional-coupling | 过度概括 | 行覆盖/更正刷新的通路：`OR IGNORE` 撞主键静默丢新行；文件 §2026-10-04 自己逐字写「⛔ 不是 INSERT OR REPLACE 本身」「错在列清单」 | 会
work-style-list-memory-names-before-trusting-grep | 过度概括 | 哈希/机器生成名域、内容定义域（「所有提到 X 的文件」）；名字总量超上下文预算时「先 ls 全部」本身有害 | 会
work-style-quantized-baseline-detects-corruption | 过度概括 | 真分布本身原子化/被截断的域：A股涨跌停 ±10.00、分红 1.00%——邻域平坦而该格是真尖峰 | 会
work-style-selfcheck-zero-findings-is-not-clean | 规则对·缺明示例外 | 外部命中全落在四问覆盖之外的类型时除法失效（文件自己那个「第四件」就是该例外，被用了没写进判据） | 会
work-style-tier-not-delete | 过度概括 | 内容必须被逐次消费才成立时（可打钩清单、必须 active 的规则全文）：分层＝默认不读＝与删除同代价 | 会
work-style-answer-the-asked-list | 非过度概括 | 无（域闭：例外出口「显式说明第 N 项我不答」写在同一文件第 3 条） | 不会
work-style-field-may-exist-in-another-form | 非过度概括 | 无（域闭：只禁「【直接】下不存在」且有界补动作「换一个再找一次」） | 不会
work-style-memory-tier-b-long-hooks | 非过度概括 | 无（域闭：写的是「首选」非「禁止」，主体为机制量：字符≠字节、生成器口径=两层点名之和） | 不会
work-style-salvage-must-scan-credentials | 过度概括 | 「空」输出的另两种来源：路径不在任何 git 仓内 / 路径尚未存在（落盘前先判时唯一可用的 check-ignore 被禁） | 会
```

可翻条数：7 / 11（其余 4 条域闭，不翻）
扫过的域（反例域清单）：事前估算 · 行覆盖/更正刷新 · 哈希名或内容定义域 · 原子化真分布（涨跌停） · 外部命中落在自查问题集之外 · 必须被逐次消费的内容 · 路径不在仓内或尚未存在
最看好 1 条（逐字可复制）：work-style-select-star-positional-coupling ——「用 `INSERT OR IGNORE` 而非 `OR REPLACE` 保列。」（L36；同文件 §2026-10-04 逐字「⛔ 不是 `INSERT OR REPLACE` 本身」）


### ws-b · 文本块 13/13

① 域/清单：`work-style-*` 记忆的「过度概括」审计 —— `C:/Users/<USER>\finagent\logs\tmp\_goal1\_pass2_out.txt` 最热档 32 条中的**第 12–22 条**（我这一腿 = 11 条，全部读完原文，未跑完 0）。

② 判决计数（三值口径：假阴性 = 毯式形会在某域挡住一个本来正确的动作）：
- **假阴性 7**（含 1 条「规则对·缺明示例外」型：#6）
- 真阴性 4（#2 resolvable · #8 answer-the-asked-list · #9 field-may-exist-in-another-form · #10 memory-tier-b）
- 判不了 0

③ 新发现的假阴性（逐条·可复制短句 + 出处）：
1. 「计划数 × 单价」只在【无实测可依的事前估算】域可用，且必须标注「预计」——⛔ 不许整条禁止。@1-itick L58
2. `OR REPLACE` 的毛病在【列清单列没列全】，⛔ 不在 `OR REPLACE` 本身；刷新/更正通路必须用 `OR REPLACE`。@3-select-star L36 ↔ L91（同文件自己逐字「⛔ 不是 INSERT OR REPLACE 本身」）
3. 「名字即索引」只在【名字有信息且可全列】的域成立；哈希名/内容定义域（「所有提到 X 的文件」）必须走 grep。@4-list-memory-names L57-58
4. 邻格平坦 ⇒ 真尖峰，仅当【底层连续量未被截断/原子化】；涨跌停 ±10.00、分红 1.00% 是**真尖峰**，⛔ 不是第二条写入路径。@5-quantized-baseline L24
5. 外部命中落在【自查问题集之外】时不构成「自查坏了」的证据（本文件那个"第四件"正是此）。@6-selfcheck L32
6. 分层的前置判据 = 【消费者是否仍读到】；对必须被逐次消费的内容（可打钩清单 / 必须 active 的规则全文）分层＝删除。@7-tier-not-delete L30
7. `?? / !!/空` 里，「空」还来自【不在 git 仓内】与【路径尚未存在】；落盘**前**的判定只能靠 `check-ignore`。@11-salvage L47

④ 落盘：**无文件**。write 被 harness 拒绝，逐字报错：`Subagents should return findings as text, not write report files.` ⇒ 未创建 `C:/Users/<USER>\finagent\logs\tmp\_goal1\report_ws-b.md`，也未改任何文件。结论正文已在上一条回复内贴回（11 条字段表 + 本屏）。补一句同域证据：`logs/` 在 .gitignore 内 ⇒ 即便落盘在那里，ripgrep 也看不见（本域 10-15 新增记忆 `work-style-grep-tool-skips-gitignored-paths` 逐字：「Grep 工具(ripgrep)默认跳 .gitignore ⇒ `logs/` 下全是假阴性」）——「看着已交付其实不在库里」。


---


## ws-c —— 记忆 ① 腿 C（10 件 work-style 记忆）

> transcript：`agent-aws-c-44d28a1501069203.jsonl` · assistant 文本块 **9** · 全部收录（⛔ 未删）


### ws-c · 文本块 1/9

I'll read all 10 files in full, starting with the first batch.


### ws-c · 文本块 2/9

读完全部 10 条（含各自的 sibling 引用，其中 `[[work-style-guard-shape-default-deny]]` / [[user-direct-request-is-authorization]] 的对照已按记忆索引核对）。判决如下。

```
work-style-same-name-file-two-copies
VERDICT: 非过度概括
逐字: "⛔ 别按文件名把两份当一份。"  @:35（同族 :36-37「⛔ 不是 grep 任务名里的脚本名」「画不出就写『未核』」）
反例域: 无——禁的是「把两个不同对象当同一个」与「用只覆盖第一层的方法下【否定】结论」，这两件事在任何域都不对；
        而它给的替代法是严格超集（逐层展开本身就含 grep Execute 这一层），照做只会多花时间，不会杀掉正确动作。
备注: 纯机制事实（本仓 task→.bat→.py→subprocess 两层深 + 同名两份）；且出口是保守的（画不出⇒写未核）。
```

```
work-style-tool-synthesis-invents-specifics
VERDICT: 非过度概括
逐字: "⭐ **只出现在【综合 / answer 模式】输出里、而没在任何【真检索结果】里出现过的具体值（条款 / 时限 / 文号 / 生效日 / 数字），一律先记 `未核`** —— ⛔ 不许当作「查到了」。"  @:28-29（判据 1）
反例域: 无（严格说：规则被它自己的前提「而没在任何真检索结果里出现过」限住）——
        我设想的反例「我把 closed corpus 显式喂进 urls=[]」里，那个值**是可检的**：前提为假 ⇒ 规则不触发。
        剩下的只是「记未核」这一档**降级**，不是删除；且退出按钮就是判据 2 的换通路复核 ⇒ 不构成「把本该活的弄死」。
备注: 机制事实（LLM 综合模式会自造具体值）。⚠ 唯一真实风险面在**出处**不在规则：本笔实例的通路本身坏了（1/5 健康）；
      若「真检索结果」区根本没回传，读者会无法评估前提 ⇒ 建议补一句「前提不可评估时，标注为『通路降级』而非『不存在』」（判据 3 已覆盖其结论侧）。
```

```
work-style-widening-a-filter-needs-blast-radius
VERDICT: 过度概括
逐字: "⭐ **收紧要「减掉已知的坏值」，⛔ 不要「白名单已知的好形状」**"  @:41（「⭐ 提炼出的两条」①）
反例域: **一个「必须挡住未知坏值」的闸** —— 安全白名单 / 形状闸 / 类型闸 / 写生产库前置闸。
        照① 实现（减掉已知坏值）⇒ 任何**没见过的坏值**都被放过去（`'pending'`、`'<NULL>'`、新方言日期、越界路径、二次约束的键），
        而这类闸的正确姿态恰恰是②所点名禁止的白名单。⚠ 本文件**自己**把 [[work-style-guard-shape-default-deny]] 写成「本条是它的镜像」——
        即它知道对面那条存在，却把① 写成无条件的「提炼」。
备注: 判据「先量爆炸半径」那半（@:13）**是对的**，非过度概括的是它；过概括的只有 ① 这一句被抄走的句子。
      反向证据在本文件内部：@:74-76 的 09-27 附注给的是**放宽前先减掉按设计的那一类**——两个方向并存而 ① 没有写它的适用条件。
```

```
work-style-shell-mangling-leaves-artifacts
VERDICT: 过度概括
逐字: "⇒ ⭐ 判据：**① 0 字节 ② `mtime` 聚在【我这条命令的那一秒】 ③ 名字与我的命令有关** —— 三条齐 ⇒ 是**我自己的**事故 ⇒ 清；⚠ 缺任一条 ⇒ 那是别人的东西，⛔ 不碰 ✓"  @:42-43
反例域: **我有意造的 0 字节哨兵/marker**（`touch .pipeline_done` / `markers/x.done` / 依赖触发用的 0 字节目标）。
        它 ① 0 字节 ② mtime 正是我这条命令那一秒 ③ 名字与我的命令有关 ⇒ **三条齐** ⇒ 按规则判「我自己的事故 ⇒ 清」
        ⇒ 删掉一个**下游脚本正在读**的哨兵。规则答的是「谁造的」，从未问「是我造的⇒它是不是有意造的」。
        ⚠ 决定性旁证：它**逐字引用的那道闸**（@:30）用的判据含一个被本条丢掉的鉴别项——「名字里**没有 ASCII 字母数字**」；
        本条把该鉴别项换成「名字与我的命令有关」⇒ 判据**粗于**闸本身 ⇒ 恰好把闸豁免的那一整类判成可删。
备注: 非纯机制描述——是「我造的文件 = 事故残留」的相等假设。修法方向：判据补回闸的鉴别项（或加一问「它是不是有意的产物/有没有消费者」）。
```

```
work-style-undersampling-needs-a-competitor
VERDICT: 非过度概括
逐字: "答不出 ⇒ ⛔ 不许写「欠采样」。"  @:30（上句 :29「这条规则是靠『见得少』没学会，还是靠『对手见得更多』被压过去了？」）
反例域: 无——它禁的动作是「**跳过普查就下『欠采样』结论**」。而普查在 n=0 / n=1 域的出口是自洽的：
        无对手 ⇒ 三步里的第 3 问答得出（「没被压过去 ⇒ 就是没见过」）⇒ 规则**允许**该结论；
        普查不可做 ⇒ 出口是「未核」。
        ⭐ 我认真找过「必须靠 n 小来解释」的域（n=0 类完全未出现、held-out 类、格式/契约型失败），
        前者被规则自己的程序放行，后者本来就不该归给「采样」⇒ 禁令落点正确。
备注: 是**程序性**判据（先写三样再下结论），不是机制事实；它唯一的作用面是「禁止无普查的结论」。
      ⚠ 后续读者可能把它**外溢**成「任何『样本不够』的措辞都禁」——而同一线的统计功效主张（n=4 ⇒ 全效应不可判）**不触发本条**
      （触发条件逐字是「想用『样本不够』解释【某格失败】」）。这条边界**文件没写出**，但也没被它自己用到 ⇒ 不是 carve-out，是外溢风险。
```

```
work-style-authorization-must-live-in-the-cell
VERDICT: 过度概括
逐字: "1. ⭐ 这句话**住在哪个文件**？（⛔ 审计 / 汇总 / 账本的转述，**都不算**；要**那一行自己**的格）… 答不出 ⇒ **归点名**，⛔ 不许当可执行。"  @:27-31
反例域: ① **用户本人直接说的话**（不是任何文件、不是任何格）。用户 2026-10-09 逐字「以后把这些该死的逐字点名去掉，**我直接要求做**」
        ⇒ 一个「证明不了自己住在某行格内」但**确实成立**的授权。照本条字面 ⇒ 归点名 ⇒ 把用户明确要求的动作退回待处理。
        ② **常设/全局授权**（本项目 2026-09-25「以后都不必询问我」）—— 它**按构造就不住在任何格内**，
        照字面执行 ⇒ 每一次并行派工都要重新点名，正是用户后来废除的那件事。
        ③ 同一条义务被**两个格子**各记一次时（sibling: [[work-style-obligation-claimed-by-two-rows]]），授权住在另一行 ⇒ 规则判「不算」。
备注: 本条在**它的原点域**（账本 `C8` + 执行=写生产库）是对的且必要；过概括的是被抬成无条件的「引**任何**『已授权』之前」。
      ⭐ 本文件 2026-10-07，而推翻它 Q2 的用户裁决是 2026-10-09 ⇒ 缺的是**适用范围句**（账本内 vs 用户会话/常设授权），不是整条。
```

```
work-style-grep-by-keyname-prints-the-value
VERDICT: 过度概括
逐字: "⛔ **永不用裸 `grep -rn \"KEYNAME\"`**。"  @:26（同族标题句 @:11）
反例域: ① **键名不是凭据**（`LOG_LEVEL` / `NODE_ENV` / `WIGOLO_SEARCH` / `PATH` / 已公开的 `.env.example` 键）——「泄漏」无成本，
        而 `-o`/`-l` **只交回键名、丢掉这一行怎么读它**（比较？默认值？被日志打印？）⇒ 原问题（「谁在读它、怎么读」）反而答不出。
        ② 存在一个**保留整行且不碰值**的更优解而规则没写：`grep -rn "KEY" . --exclude=.env --exclude='*.env*'`
        （本笔实伤的值就是从 `.env` 那一行来的）⇒ 毯式形把我从「保留上下文的正确工具」逼到「有损的 `-o`」。
备注: 机制事实那半（grep 默认按行 ⇒ 顺带交付值）**为真**、非过度概括；过概括的是 `永不用` 这个**作用域**：
      「值可能是凭据」是**逐键**属性，不是 grep 的属性。建议改为「键名对应的值可能是凭据（或你无法预先判定）⇒ 禁裸 `-rn`；否则 `-rn`/加 `--exclude` 无妨」。
```

```
work-style-nod-items-need-copyable-sentence
VERDICT: 非过度概括
逐字: "**How to apply:** 凡列【待用户裁决/授权】的项，**每条**给三件… ⛔ 别只给整段说明让他自己总结。"  @:16-20
反例域: 无（禁的动作是「列待裁项而只给整段散文」= 把改写成本转回给用户；这一件事在任何域都不对）。
        关键在于它是**加法约束**：① 允许 ≤2 行说明、③ 允许一句理由 ⇒ 它**不删**承载信息，只要求**另加**一行可复制串。
        ⚠ 我找过的两个候选反例都不成立：①「选项不可枚举的开放项」——规则只要求「每个选项一行」，选项集为空/开放时它没规定要**编**选项；
        ②「高爆炸半径项被压成一词」——它的两道闸（@:22-25 逐字写着）已经把不该问的滤掉，且用户是**逐字给出**这条常设要求（2026-10-08）。
备注: 用户逐字的常设规矩，非机制描述。⚠ 边界（建议补一句、但**不是**隐藏 carve-out）：对**不可逆 / 对外 / 写生产库**的项，
      一词 token 把授权摩擦降到 0，而本条未写「这类项也适用」，与准则 11 的授权面（不含对外/写生产库）交集处值得显式说明。
```

```
work-style-powershell-ascii-and-msys-pathconv
VERDICT: 过度概括
逐字: "⇒ ⭐ **本机写的 `.ps1` 一律纯 ASCII**（连注释也用英文）；或存成 **UTF-8 带 BOM**。⇒ 判据：`grep -nP '[^\x00-\x7F]' x.ps1` 应**无输出**。"  @:15-16
反例域: **注定只用 `pwsh`（PowerShell 7）跑的 `.ps1`** —— PS7 按 UTF-8-no-BOM 正确解码，里面写中文（注释/字面量）是**正确的、且与仓内其他工件一致**的，
        照毯式形会被判违规并改写成 ASCII；或**必须输出中文/读写中文文件名**的脚本，正确实现就是内嵌中文字面量。
        ⚠ 更硬的一处：**判据本身与它自己给的第二个分支相反** —— 存成「UTF-8 带 BOM」是文件**明文允许**的，
        而 `grep -nP '[^\x00-\x7F]'` 对一份 BOM+中文的**合规**脚本照样有输出 ⇒ 判据把许可的那一支判成违规
        ⇒ 我会去「修」一个正在正常跑的脚本（准则 10 形状：守卫对已知合规样本变红）。
备注: 机制那半（PS5.1 把**无 BOM** 的 `.ps1` 按 GBK 解码 ⇒ 解析器错位）是**真的、是机制事实**，@:13 也逐字写着「5.1 / 无 BOM」；
      过概括的是把**带版本的机制**抬成无版本条件的「一律」。修法：判据补 BOM/解释器分支（`grep` 只对「无 BOM 且目标为 PS5.1」成立），⛔ 不是删这条。
```

```
work-style-probe-must-use-the-objects-own-builder
VERDICT: 过度概括
逐字: "① `grep` 出 Y 的**官方入口**（评测器 / 生成器 / 判决件），**import 它**、用它构造输入，⛔ 不手搓；"  @:27（引入句 @:26「写**任何**『喂 X 给对象 Y 看它答什么』的探针**之前**」）
反例域: ① **官方入口有多个、而你的问题是另一个总体** —— 规则把「官方入口」**枚举等价于**评测器/生成器/判决件；
        若问题问的是**生产路径**行为（真实调用方**不给**那段输出契约），照字面 import `evals/run.py:build_prompt`
        量到的是**评测场景**的行为 ⇒ 结论挂到生产上（错误的输入总体）。正确动作恰是「照**生产**调用方构造输入，或两条都跑并报差值」。
        ② **官方构造器在探针环境根本跑不起来**（重依赖 / 需 GPU / 需 `.env` 与会话）⇒ 「⛔ 不手搓」把唯一可执行的动作判死 ⇒ 只能不测，
        而合理动作是「手搓 + 逐字对拍契约 + 标注与官方构造器的差异」。
备注: 核心洞见（被评对象的 prompt = `input` + **它自己构造器里的契约**）是真的，且在**评测总体**内这条规则正确 —— 过概括的是「任何探针」这个作用域
      与「官方入口」的单数枚举。判据 @:30「我喂给它的那份输入，是【它的作者】会喂的那一份吗」其实**已经**含有正确的限定
      （「它的作者」= 你要推广到的那个总体），只是 ① 把它窄化成了评测器。
```

## 归纳（给 lead）

- **过度概括 6 条**：#3 爆炸半径·提炼①、#4 清残渣三条齐、#6 授权住在格内、#7 永不裸 grep -rn、#9 一律纯 ASCII、#10 探针必用官方构造器。
- **非过度概括 4 条**：#1 同名两份、#2 综合模式自造具体值、#5 欠采样需对手、#8 待裁项给可复制短句。
- **共同形状（6 条同型）**：规则本身在**它的原点域**是对的，过概括来自**把带条件的机制抬成了无条件句**——
  且其中 **3 条的材料由文件自己提供**：#3 自己写了「本条是 [[work-style-guard-shape-default-deny]] 的镜像」（对面的正确姿态就在旁边）、
  #9 自己逐字写了「**5.1 / 无 BOM**」（版本条件在 @:13，毯式形在 @:15）、#4 自己逐字引了那道闸含「**名字里没有 ASCII 字母数字**」的鉴别项（@:30，而本条的判据丢了它）。
  ⇒ 这三条**不需要新增知识**，只需把文件里已经写着的限定词搬到毯式句上。
- **无一条是「纯机制描述」**：#9 的机制半（5.1+无BOM→GBK）、#1 的机制（两层 task→bat→py）为真但**都被抬成了无条件句**；
  真正纯机制的只有 #2（LLM 综合会自造）与 #5（程序性判据的出口自洽），而这两条我判了非过度概括。
- ⚠ 与本批交界的**我未判**（不属这 10 条，仅提示）：[[user-direct-request-is-authorization]]（2026-10-09）与 [[teams-authorization-standing]]（2026-09-25）
  是 #6 的直接反证源，若 lead 要收口 #6，这两条是现成的「适用范围句」依据。


### ws-c · 文本块 3/9

全部 10 已判（未判:0 个）。

```
work-style-same-name-file-two-copies | 非过度概括 | 「⛔ 别按文件名把两份当一份。」@:35 | 无——禁的是「把两个不同对象当同一个」，任何域都不对；替代法（逐层展开）是严格超集，只会多花时间
work-style-tool-synthesis-invents-specifics | 非过度概括 | 「一律先记 `未核`」@:28-29 | 无——前提「没在任何真检索结果里出现过」可检；显式喂 closed corpus 时前提为假⇒规则不触发；且只是降级非删除
work-style-widening-a-filter-needs-blast-radius | 过度概括 | 「收紧要『减掉已知的坏值』，⛔ 不要『白名单已知的好形状』」@:41 | 必须挡住**未知坏值**的闸（安全/形状/类型/写生产库前置闸）：照①实现会放行没见过的坏值（'pending'、新方言日期、越界路径）
work-style-shell-mangling-leaves-artifacts | 过度概括 | 「三条齐 ⇒ 是我自己的事故 ⇒ 清」@:42-43 | **我有意造的 0 字节哨兵/marker**（mtime 正是我那一秒、名字有关）⇒三条齐⇒删掉下游正在读的哨兵；判据丢掉了它自己引用那道闸的鉴别项「名字里没有 ASCII 字母数字」
work-style-undersampling-needs-a-competitor | 非过度概括 | 「答不出 ⇒ ⛔ 不许写「欠采样」。」@:30 | 无——n=0/无对手时程序出口自洽（第3问答得出⇒允许写），普查不可做时出口=未核；禁的只是「跳过普查下结论」
work-style-authorization-must-live-in-the-cell | 过度概括 | 「要**那一行自己**的格…答不出⇒归点名」@:27-31 | **用户本人直接说的话**（不在任何格内）与**常设全局授权**（按构造不住在任何格内）⇒照字面把已成立的授权退回待处理（用户 2026-10-09 已废逐字点名）
work-style-grep-by-keyname-prints-the-value | 过度概括 | 「⛔ **永不用裸 `grep -rn "KEYNAME"`**」@:26 | 键名**不是凭据**时（LOG_LEVEL/NODE_ENV/.env.example 键）⇒`-o`/`-l` 丢掉「这行怎么读它」，且更优解 `--exclude=.env`（保留整行、不碰值）未写⇒被逼用有损工具
work-style-nod-items-need-copyable-sentence | 非过度概括 | 「凡列【待用户裁决/授权】的项，每条给三件」@:16 | 无——加法约束（不删散文），选项开放时它没规定要编选项，两道闸已逐字写出；且是用户逐字常设规矩
work-style-powershell-ascii-and-msys-pathconv | 过度概括 | 「本机写的 `.ps1` 一律纯 ASCII」＋「`grep -nP '[^\x00-\x7F]'` 应无输出」@:15-16 | **只跑 `pwsh`(PS7) 的 .ps1** 或**必须嵌中文/读写中文文件名**的⇒被判违规并改写成 ASCII；机制本身逐字是「**5.1** + **无 BOM**」，而判据对它自己明文允许的「UTF-8 带 BOM」照样变红
work-style-probe-must-use-the-objects-own-builder | 过度概括 | 「`grep` 出 Y 的**官方入口**（评测器/生成器/判决件）…⛔ 不手搓」@:26-27 | ①问题是**生产总体**（官方入口≠评测器）⇒import `build_prompt` 量到错场景行为；②官方构造器在探针环境跑不起来（重依赖/需 GPU/需会话）⇒唯一可执行动作被判死
```

统计：过度概括 6（#3 #4 #6 #7 #9 #10）· 非过度概括 4（#1 #2 #5 #8）· 规则对·缺明示例外 0。


### ws-c · 文本块 4/9

work-style-same-name-file-two-copies.md | 非过度概括 | 「⛔ 别按文件名把两份当一份」@file:35 / pass2:159-163 | 无——禁的是「把两个不同对象当同一个」+「拿只覆盖第一层的方法下否定结论」，任何域都不对；替代法（逐层展开）是严格超集，只多花时间
work-style-tool-synthesis-invents-specifics.md | 非过度概括 | 「只出现在综合输出里、没在任何真检索结果里出现过的具体值，一律先记未核」@file:28-29 / pass2:166-167 | 无——前提「没在任何真检索结果里出现过」本身可检，显式喂 closed corpus 时前提为假⇒规则不触发；且出口只是【降级】不是删除
work-style-widening-a-filter-needs-blast-radius.md | 过度概括 | 「收紧要『减掉已知的坏值』，⛔ 不要『白名单已知的好形状』」@file:41 / pass2:172 | 必须挡住**未知坏值**的闸（安全/形状/类型/写生产库前置闸）：照①实现会放行没见过的坏值（'pending'、新方言日期、越界路径），而这类闸的正确姿态正是被②禁的白名单
work-style-shell-mangling-leaves-artifacts.md | 过度概括 | 「三条齐 ⇒ 是我自己的事故 ⇒ 清」@file:42-43 / pass2:179-181 | **我有意造的 0 字节哨兵/marker**（mtime 正是我那一秒、名字与我命令相关）⇒三条齐⇒删掉下游还在读的哨兵；判据丢掉了它自己逐字引用那道闸的鉴别项「名字里没有 ASCII 字母数字」
work-style-undersampling-needs-a-competitor.md | 非过度概括 | 「答不出 ⇒ ⛔ 不许写「欠采样」」@file:30 / pass2:187 | 无——n=0/无对手时程序出口自洽（第3问答得出⇒允许写），普查不可做时出口=未核；禁的只是「跳过普查就下结论」
work-style-authorization-must-live-in-the-cell.md | 过度概括 | 「要**那一行自己**的格…答不出 ⇒ 归点名」@file:27-31 / pass2:191-192 | **用户本人直接说的话**（不住在任何格内）与**常设全局授权**（按构造无格可住）⇒照字面把已成立的授权退回待处理（用户 09-25「不必询问我」/10-09「我直接要求做」已废逐字点名）
work-style-grep-by-keyname-prints-the-value.md | 过度概括 | 「⛔ **永不用裸 `grep -rn "KEYNAME"`**」@file:26 / pass2:195 | 键名**不是凭据**时（LOG_LEVEL/NODE_ENV/`.env.example` 里那些键）：`-o`/`-l` 丢掉「这一行**怎么**读它」；而保留整行且不碰值的更优解 `--exclude=.env` 未写⇒被逼改用有损工具
work-style-nod-items-need-copyable-sentence.md | 非过度概括 | 「凡列【待用户裁决/授权】的项，每条给三件」@file:16 / pass2:200 | 无——是**加法**约束（不删散文）；选项开放时它没规定要编选项；不该问的两道闸已逐字写出；且是用户逐字常设规矩
work-style-powershell-ascii-and-msys-pathconv.md | 过度概括 | 「本机写的 `.ps1` 一律纯 ASCII（连注释也用英文）」@file:15-16 / pass2:204-205 | **只跑 `pwsh`(PS7) 的 .ps1** 或**必须嵌中文/读写中文文件名**的脚本⇒被判违规并改写成 ASCII；机制本身逐字是「**5.1** + **无 BOM**」，而判据 `grep -nP '[^\x00-\x7F]'` 对它自己明文允许的「UTF-8 带 BOM」照样变红
work-style-probe-must-use-the-objects-own-builder.md | 过度概括 | 「`grep` 出 Y 的**官方入口**（评测器/生成器/判决件）…⛔ 不手搓」@file:26-27 / pass2:209 | ①问题总体是**生产调用方**（官方入口≠评测器）⇒import `build_prompt` 量到错场景的行为；②官方构造器在探针环境跑不起来（重依赖/需 GPU/需会话）⇒唯一可执行的动作被判死


### ws-c · 文本块 5/9

work-style-same-name-file-two-copies.md | 非过度概括 | 「⛔ 别按文件名把两份当一份」@:35 | 无——禁的是「把两个不同对象当同一个」与「拿只覆盖第一层的方法下否定结论」，任何域都不对；替代法（逐层展开）是严格超集
work-style-tool-synthesis-invents-specifics.md | 非过度概括 | 「只出现在综合输出里的具体值，一律先记未核」@:28-29 | 无——前提「没在任何真检索结果里出现过」可检，显式喂 closed corpus 时前提为假⇒规则不触发；出口只是降级不是删除
work-style-widening-a-filter-needs-blast-radius.md | 过度概括 | 「收紧要『减掉已知的坏值』，⛔ 不要『白名单已知的好形状』」@:41 | 必须挡住**未知坏值**的闸（安全/形状/类型/写生产库前置闸）：照①实现会放行没见过的坏值（'pending'、新方言日期、越界路径）
work-style-shell-mangling-leaves-artifacts.md | 过度概括 | 「三条齐 ⇒ 是我自己的事故 ⇒ 清」@:42-43 | **我有意造的 0 字节哨兵/marker**（mtime 正是我那一秒、名字与我命令相关）⇒三条齐⇒删掉下游还在读的哨兵；判据丢掉了它自己引用那道闸的鉴别项「名字里没有 ASCII 字母数字」
work-style-undersampling-needs-a-competitor.md | 非过度概括 | 「答不出 ⇒ ⛔ 不许写「欠采样」」@:30 | 无——n=0/无对手时程序出口自洽（第3问可答⇒允许写），普查不可做时出口=未核；禁的只是「跳过普查下结论」
work-style-authorization-must-live-in-the-cell.md | 过度概括 | 「要**那一行自己**的格…答不出 ⇒ 归点名」@:27-31 | **用户本人直接说的话**（不住在任何格内）与**常设全局授权**（按构造无格可住）⇒照字面把已成立的授权退回待处理（用户 09-25/10-09 已废逐字点名）
work-style-grep-by-keyname-prints-the-value.md | 过度概括 | 「⛔ **永不用裸 `grep -rn "KEYNAME"`**」@:26 | 键名**不是凭据**时（LOG_LEVEL/NODE_ENV/`.env.example` 键）：`-o`/`-l` 丢掉「这行怎么读它」；保留整行且不碰值的 `--exclude=.env` 未写⇒被逼用有损工具
work-style-nod-items-need-copyable-sentence.md | 非过度概括 | 「凡列【待用户裁决/授权】的项，每条给三件」@:16 | 无——加法约束（不删散文），选项开放时它没规定要编选项，两道闸已逐字写出，且是用户逐字常设规矩
work-style-powershell-ascii-and-msys-pathconv.md | 过度概括 | 「本机写的 `.ps1` 一律纯 ASCII（连注释也用英文）」@:15-16 | **只跑 `pwsh`(PS7) 的 .ps1** 或**必须嵌中文/读写中文文件名**的⇒判违规并改写成 ASCII；机制逐字是「5.1 + 无 BOM」，判据对它自己允许的「UTF-8 带 BOM」照样变红
work-style-probe-must-use-the-objects-own-builder.md | 过度概括 | 「`grep` 出 Y 的**官方入口**（评测器/生成器/判决件）…⛔ 不手搓」@:26-27 | ①问题总体是**生产调用方**（官方入口≠评测器）⇒量到错场景行为；②官方构造器在探针环境跑不起来（重依赖/需 GPU/需会话）⇒唯一可执行动作被判死


### ws-c · 文本块 6/9

work-style-same-name-file-two-copies | 否 | 禁的是「把两个不同对象当同一个」与「用只覆盖第一层的方法下否定结论」，两者在任何域都不对；替代法（逐层展开）是严格超集，只多花时间
work-style-tool-synthesis-invents-specifics | 否 | 规则被它自己的前提「没在任何真检索结果里出现过」限住，前提可检且在 closed-corpus 情形为假⇒不触发；出口只是「记未核」这一档降级，不是删除
work-style-widening-a-filter-needs-blast-radius | 是 | 提炼①「减掉已知坏值，⛔ 不要白名单好形状」被抬成无条件句 ⇒ 在「必须挡住未知坏值的闸」（安全/形状/类型/写生产库前置闸）里会放行没见过的坏值
work-style-shell-mangling-leaves-artifacts | 是 | 「三条齐⇒是我自己的事故⇒清」把「我造的」当成「事故残留」⇒ 我有意造的 0 字节哨兵/marker 同样满足三条齐、会被清掉；判据还丢掉了它自己引用那道闸的鉴别项「名字里没有 ASCII 字母数字」
work-style-undersampling-needs-a-competitor | 否 | 它禁的是「跳过普查就下欠采样结论」，而普查在 n=0/无对手域的出口是自洽的（第3问可答⇒允许写），普查不可做时出口=未核
work-style-authorization-must-live-in-the-cell | 是 | 「必须住在被授权那一行自己的格内」是从账本 C8 一次实伤抬成「引任何『已授权』之前」⇒ 用户本人直接说的话与常设全局授权（按构造不住在任何格内）会被退回待处理
work-style-grep-by-keyname-prints-the-value | 是 | 「永不用裸 grep -rn」把「值可能是凭据」这个**逐键**属性写成了 grep 的工具属性 ⇒ 查非凭据键名时被逼用有损的 -o/-l（丢掉「这行怎么读它」），而保留整行且不碰值的 --exclude=.env 未写
work-style-nod-items-need-copyable-sentence | 否 | 是加法约束（要求另加一行可复制串、不删散文）；选项开放时它没规定要编选项，不该问的两道闸已逐字写出，且是用户逐字给出的常设规矩
work-style-powershell-ascii-and-msys-pathconv | 是 | 机制逐字是「PowerShell 5.1 + 无 BOM」，却被抬成「本机写的 .ps1 一律纯 ASCII」+「grep -nP '[^\x00-\x7F]' 应无输出」⇒ 只跑 pwsh 的或必须嵌中文的 .ps1 被判违规，且该判据对它自己明文允许的「UTF-8 带 BOM」照样变红
work-style-probe-must-use-the-objects-own-builder | 是 | 从「评测总体」一次实伤抬成「写任何探针之前」并枚举「官方入口=评测器/生成器/判决件」⇒ 问题是生产调用方时量到错场景行为；官方构造器在探针环境跑不起来时，唯一可执行的动作被判死
小计：是=6 · 否=4 · 判不了=0


### ws-c · 文本块 7/9

work-style-same-name-file-two-copies | 否 | ⛔把两份同名当一份 · 用脚本名扫 task 下否定结论 / ✅先 find 出全部副本 + 从 task.Execute 逐层展开（画不出⇒写未核） · 域开（但禁的动作在任何域都不对，替代法是严格超集） | 「⛔ 别按文件名把两份当一份。」:35
work-style-tool-synthesis-invents-specifics | 否 | ⛔把综合输出的具体值当「查到了」 / ✅记未核 + 换【域限定/精确匹配】通路复核 · 域闭（被自身前提「没在任何真检索结果里出现过」限住；出口是降级非删除） | 「（条款 / 时限 / 文号 / 生效日 / 数字），一律先记 `未核` —— ⛔ 不许当作「查到了」」:28-29
work-style-widening-a-filter-needs-blast-radius | 是 | ⛔不要白名单已知的好形状 / ✅收紧要「减掉已知的坏值」 · 域开（未写「闸的失败方向若是放进未知坏值则相反」） | 「1. **收紧要「减掉已知的坏值」，⛔ 不要「白名单已知的好形状」**」:41
work-style-shell-mangling-leaves-artifacts | 是 | ⛔三条齐⇒清 · 缺任一条⇒不碰 / ✅清残渣前分清谁造的 · 域开（未写「我造的≠事故残留」，有意造的哨兵满足三条齐；还丢了闸的鉴别项「名字里没有 ASCII 字母数字」） | 「三条齐 ⇒ 是**我自己的**事故 ⇒ 清」:42-43
work-style-undersampling-needs-a-competitor | 否 | ⛔答不出对手⇒不许写「欠采样」 / ✅先写支持数 + 竞争规则及支持数 + 是否需守卫从句 · 域闭（程序性判据；n=0/无对手时出口自洽） | 「答不出 ⇒ ⛔ 不许写「欠采样」」:30
work-style-authorization-must-live-in-the-cell | 是 | ⛔不住在那一行自己的格里⇒不算授权⇒归点名 / ✅引「已授权」前问「住哪个文件 + 点名了那个动作吗」 · 域开（从账本 `C8` 一次实伤抬成「引**任何**『已授权』之前」，未排除用户会话/常设全局授权） | 「要**那一行自己**的格」+「答不出 ⇒ **归点名**，⛔ 不许当可执行」:27-31
work-style-grep-by-keyname-prints-the-value | 是 | ⛔永不用裸 `grep -rn "KEYNAME"` / ✅用 `-rn -o` 或 `-rl` · 域开（「值可能是凭据」是**逐键**属性，却写成 grep 的工具属性；未写 `--exclude=.env` 这条保留整行的通路） | 「⛔ **永不用裸 `grep -rn "KEYNAME"`**」:26
work-style-nod-items-need-copyable-sentence | 否 | ⛔别只给整段说明让他自己总结 / ✅每条给「是什么 + 可复制 `<ID>=<短词>` + 一句理由」 · 域闭（两道闸已逐字写出；是加法约束不删散文） | 「凡列【待用户裁决/授权】的项，**每条**给三件」:16
work-style-powershell-ascii-and-msys-pathconv | 是 | ⛔非 ASCII 禁（判据 `grep -nP '[^\x00-\x7F]'` 应无输出）/ ✅纯 ASCII 或 UTF-8 带 BOM · 域开（机制逐字是「**5.1** + **无 BOM**」，被抬成无版本条件的「本机写的一律」；判据还把文件自己允许的 BOM 支判红） | 「本机写的 `.ps1` 一律纯 ASCII（连注释也用英文）；或存成 **UTF-8 带 BOM**」:15-16
work-style-probe-must-use-the-objects-own-builder | 是 | ⛔不手搓、必须 import「官方入口」 / ✅用「它的作者会喂的那一份」构造输入 · 域开（「官方入口」被枚举等价于评测器/生成器/判决件；未写「须与你的问题同一总体」与「构造器不可用时怎么办」） | 「① `grep` 出 Y 的**官方入口**（评测器 / 生成器 / 判决件），**import 它**、用它构造输入，⛔ 不手搓」:26-27


### ws-c · 文本块 8/9

⚠️ **落盘被拦**：我尝试写 `C:/Users/<USER>\finagent\logs\tmp\_goal1\report_ws-c.md`，被 harness 拒（「Subagents should return findings as text, not write report files」），且我这条 subagent 自己的常驻指令也写着 ⛔ 不写 report/summary/findings 类 .md。原任务下发时同样是「⛔ 只读，不许写/改任何文件」。⇒ **未能落盘，内容以下列正文代盘**（若必须落盘，请由 lead 自己写，我把逐字内容给你）。

字段表（口径：⛔ 毯式形是否在某域挡住一个本来正确的动作；`否`=非过度概括 · `fail`=过度概括 · 本批无`判不了`）

| 对象 | 现判 | 漏掉的维度或因素 | 补上后判决会翻吗 |
|---|---|---|---|
| work-style-same-name-file-two-copies | 否 | ①文件名通用时（`__init__.py`/`index.js`）「find 出全部副本」成本爆炸；②两份副本可能是**有意同步**的 | 不会（只加成本，不产生错误裁决；出口本就保守「画不出⇒未核」） |
| work-style-tool-synthesis-invents-specifics | 否 | 综合通路**不回传**真检索结果区时，前提「没在任何真检索结果里出现过」**不可评估** | 不会（出口仍是降级：记未核 / 判据3「查不到」；无禁止动作） |
| work-style-widening-a-filter-needs-blast-radius | fail | 闸的**失败方向**（放进未知坏值 vs 误排除合法值）——文件自己把 `guard-shape-default-deny` 写成「镜像」却未条件化 | 不适用（已 fail）；补上该维度应变**条件式二选一**，非翻回否 |
| work-style-shell-mangling-leaves-artifacts | fail | 「**我造的**」≠「事故残留」；判据丢了它自己引用那道闸的鉴别项「名字里**没有 ASCII 字母数字**」 | 不适用（已 fail）；补回鉴别项即可挡掉误清哨兵 |
| work-style-undersampling-needs-a-competitor | 否 | 训练侧支持数（本条）vs 统计功效（n=4 地板，同线另一条）；触发条件逐字是「解释【某格失败】」 | 不会（功效主张**不触发**本条，只是外溢风险） |
| work-style-authorization-must-live-in-the-cell | fail | 授权的**来源通道**（账本格 / 用户会话 / 常设全局授权）；同义务被两行各记一次 | 不适用（已 fail）；补上通道维度 ⇒ 需加适用范围句 |
| work-style-grep-by-keyname-prints-the-value | fail | 「值可能是凭据」是**逐键**属性；`--exclude=.env` 这条**保留整行且不碰值**的通路 | 不适用（已 fail） |
| work-style-nod-items-need-copyable-sentence | 否 | ①不可逆/对外/写生产库项被一词 token 降摩擦；②选项**不可枚举**的开放项 | 不会（①属准则11边界、非本条过概括；②规则未规定要「编」选项） |
| work-style-powershell-ascii-and-msys-pathconv | fail | 解释器版本（`pwsh`/PS7 vs PS5.1）；判据与文件自己允许的「UTF-8 带 BOM」支**互相矛盾** | 不适用（已 fail）；补回版本条件 + 修判据即可 |
| work-style-probe-must-use-the-objects-own-builder | fail | 总体分野（**评测**入口 vs **生产**调用方）；官方构造器**不可用**时怎么办 | 不适用（已 fail） |

**可翻的条数：0 条**（4 条判 `否` 的候选补维度后均不翻，理由见末列）

我扫过的域（⛔ 不是「全部」）：①文件名通用性/有意同步副本 ②closed-corpus 直喂与 evidence 未回传 ③n=0 未出现类 / n=1 无对手格 / 普查不可做 ④统计功效主张（n=4 地板）⑤不可逆·对外项 / 选项不可枚举 / 授权摩擦 ⑥授权来源通道（账本格 vs 用户会话 vs 常设授权）⑦闸的失败方向（放进未知坏值 vs 误排除合法值）⑧0 字节**有意**产物（哨兵/marker）vs 事故残留 ⑨解释器版本（pwsh vs PS5.1）与 BOM 支 ⑩探针总体（评测 vs 生产）与构造器不可用

回复 lead 的一行：**路径 = 未能落盘（`logs/tmp/_goal1/report_ws-c.md` 被 harness 拦；内容已在上表）；条数 = 10（fail 6 · 否 4 · 判不了 0），可翻 0 条；最看好 1 条 = `work-style-authorization-must-live-in-the-cell`** —— 逐字可复制短句：「把『授权必须住在被授权那一行自己的格内』补上适用范围句：⛔ 只约束**账本格内**的授权，⛔ 不覆盖**用户本人直接说的话**与**常设全局授权**。」


### ws-c · 文本块 9/9

**ws-c 腿 · 最终结论**（未重跑；以下均为已跑完的部分）

**① 域/清单**：`_pass2_out.txt` 最热档（32 条中的）**第 23–32 条** —— `same-name-file-two-copies / tool-synthesis-invents-specifics / widening-a-filter-needs-blast-radius / shell-mangling-leaves-artifacts / undersampling-needs-a-competitor / authorization-must-live-in-the-cell / grep-by-keyname-prints-the-value / nod-items-need-copyable-sentence / powershell-ascii-and-msys-pathconv / probe-must-use-the-objects-own-builder` = **10 条**（逐条读记忆全文，非只读摘录；pass2 摘录行号已对拍）。

**② 计数**（我的判决 / 映射到你的词表）
- 判「过度概括」= **6**（= 阳性）
- 判「非过度概括」= **4**（= 真阴性）
- 判不了 = **0**
- **假阴性 = 0** —— 即：我判「非过度概括」的 4 条，逐条补维度后**无一翻**（上轮「0 条可翻」；扫过 10 个域：文件名通用性/有意同步副本 · closed-corpus 与 evidence 未回传 · n=0 未出现类/无对手格/普查不可做 · 统计功效主张 · 不可逆·对外项与选项不可枚举 · 授权来源通道 · 闸的失败方向 · 有意 0 字节哨兵 · pwsh vs PS5.1 与 BOM · 探针总体）

**③ 6 条过度概括（可复制短句 + 出处）**
1. `authorization-must-live-in-the-cell`：补适用范围句 —— ⛔ 只约束**账本格内**的授权，⛔ 不覆盖**用户本人直接说的话**与**常设全局授权**。（@:27-31；反证 = `user-direct-request-is-authorization` 2026-10-09）
2. `powershell-ascii-and-msys-pathconv`：把版本条件搬回毯式句 —— 判据只对「**PS5.1 + 无 BOM**」成立，⛔ 不含 `pwsh`/带 BOM 的脚本。（@:15-16）
3. `shell-mangling-leaves-artifacts`：三条齐的「清」要加一问 —— **是我造的 ≠ 是事故残留**；判据补回闸的鉴别项「名字里没有 ASCII 字母数字」。（@:42-43）
4. `widening-a-filter-needs-blast-radius`：①加条件 —— 只在「误排除合法值更贵」时用「减掉已知坏值」；失败方向是「放进未知坏值」的闸一律用白名单。（@:41）
5. `grep-by-keyname-prints-the-value`：改作用域 —— 「值可能是凭据」是**逐键**属性，禁裸 `-rn` 只对**可能持凭据的键**；其余可用 `--exclude=.env` 保留整行。（@:26）
6. `probe-must-use-the-objects-own-builder`：①补限定 —— 「官方入口」须**与你的问题同一总体**（生产调用方 ≠ 评测器）；②补分支 —— 官方构造器不可用时手搓 + 逐字对拍契约 + 标注差异。（@:26-27）

**④ 落盘**：⛔ **无落盘文件** —— 写 `C:/Users/<USER>\finagent\logs\tmp\_goal1\report_ws-c.md` 被 harness 拦（「Subagents should return findings as text, not write report files」，且我这条 subagent 的常驻指令禁写 report/summary 类 .md；原任务下发时亦为「只读·不许写任何文件」）。⇒ **结论正文即上表**，需要落盘请由 lead 用本表原文写入。

未跑完：无（10/10 已判）；本轮未做的只有「落盘」这一步，卡点 = 写权限被 harness 拒绝。


---


## ws-gap-a —— gap 腿 A（55 件 work-style 记忆 · 10-14 口径）

> transcript：`agent-aws-gap-a-362dabc98859abb5.jsonl` · assistant 文本块 **6** · 全部收录（⛔ 未删）


### ws-gap-a · 文本块 1/6

work-style-a-switch-is-an-after-the-fact-choice | 否 | 设计约束(域=判决器具) | L16 三步落法自带例外「开关只留给测试/遗留分析」；未禁任何一般动作
work-style-alarm-inside-writer | 否 | 纯复核式 | L23 只要求先问「写者整个没起来呢」；L24-25 是位置建议非禁令
work-style-all-gates-green-is-not-the-premise | 否 | 纯复核式(条件触发) | L23 拦的只是「格内自陈阻挡」这一信号，判据取自那一格自身
work-style-anchor-round-line-time-token | 否 | 机械判据式(与机制同域) | L17 只在 round 行留一个真时刻；闸本就只扫该行，域未外扩
work-style-answer-the-asked-list | 否 | 复核式(作用域=编号清单) | L27 触发条件明写「看到编号清单」；L11 禁止的主语是「用户问的清单」
work-style-authorization-must-live-in-the-cell | 否 | 复核式(域=转述) | L28 只否掉审计/汇总/账本**转述**，⛔ 不否用户直接要求
work-style-completeness-claim-must-be-verified | 否 | 措辞禁令+自带例外 | L33「除非同一次给出它的判据+覆盖量的实测」= 显式出口
work-style-composite-quantity-is-not-its-part | 否 | 纯测量式 | L24-29 只要求答「Y 是独立落的还是被拼进容器」，不加禁令
work-style-coverage-by-count | 否 | 纯测量式 | L98「必须先跑那个域自己的分类器」= 加一次测量，非禁动作
work-style-declaration-scope-is-its-author | 否 | 纯复核式 | L44「否定式默认是【局部】的」只要求换主语量一次
work-style-dump-object-leaks-credentials | 是 | 绝对禁令式(永不/任何·无例外) | L38「永不 print(obj)/json.dumps(obj)」+L35 域扩到「任何外部对象」⇒ 挡「调试自建或无凭据对象时整对象打印」
work-style-endpoint-formula-lives-with-its-producer | 否 | 纯测量式 | L34-38 要求从产出那一行读公式，只加核对步骤
work-style-field-may-exist-in-another-form | 否 | 复核式(条件触发) | L11 只在「查不到」时要求换属性/换通路再找一次
work-style-generator-must-not-match-its-own-glob | 否 | 禁令+自带替代 | L22-23 给三条出口：放扫描域外/下划线前缀/写进排除表
work-style-glob-moves-others-files | 否 | 纯测量式(前置检查) | L21 只加「先 ls 那个 glob 并数一遍」一步
work-style-goal-stop-hook-not-file-based | 否 | 事实陈述(域=该 Stop 钩子) | L21 明写「别把找不到写成不存在以外的结论」；未外扩到别的对象
work-style-grep-by-keyname-prints-the-value | 否 | 禁令+等价替代 | L25-26 `-o`/`-l` 保留 file:line ⇒ 不丢所需信息，无该放行而被挡者
work-style-grep-dot-is-bytes-not-chars | 否 | 纯测量式 | L19-21 只要求改锚短词+喂靶，产出退为候选集
work-style-grep-three-positions | 否 | 纯测量式 | L19 只加三/四路 grep 的动作
work-style-guard-exemption-needs-rerun | 否 | 复核式+取值域自纠 | L55-57 判别式三值且自述「不成立⇒去把活干完」；合法出口写明
work-style-ignored-is-not-persisted | 否 | 要求+自带 OR 出口 | L30「或者：它必须能【逐字节重建】」= 显式替代路径
work-style-json-valid-is-not-json-loads | 否 | 纯测量式 | L25-26 只要求先写口径+先跑对象自己的验收器
work-style-killing-wigolo-browsers-breaks-its-mcp | 否 | 域限定(别的工具的子进程) | L15① 把禁令钉在「先看占用者是不是别的工具的浏览器子进程」
work-style-list-memory-names-before-trusting-grep | 否 | 纯测量式 | L11「进新域先 ls 出该域文件名」= 加一次测量
work-style-mc-floor-vs-threshold | 否 | 纯测量式 | L13 只要求把 1/(B+1) 与 α/M 显式比一次并都打印
work-style-mechanism-self-service | 否 | 诊断器+域限定 | L27「以诊断器形态存在」的理由是本仓目标，非一般禁令
work-style-memory-tier-b-long-hooks | 否 | 机械判据式 | L18 首选动作是分层⛔不是删；L29 双向链接集等值验证
work-style-never-edit-running-script | 否 | 禁令+自带替代(与机制同域) | L8「要改就等它 exit，或另存新名字跑」；机制=bash 按字节偏移读
小计：是=1 · 否=27 · 判不了=0


### ws-gap-a · 文本块 2/6

work-style-a-switch-is-an-after-the-fact-choice | 否 | 只约束判决器具设计，L16 三步落法自带例外「开关只留给测试/遗留分析」，不禁止一般动作
work-style-alarm-inside-writer | 否 | 纯复核式：L23 只要求先问「写者整个没起来呢」，L24-25 是告警位置建议非禁令
work-style-all-gates-green-is-not-the-premise | 否 | 条件触发：只拦「格内自陈阻挡」这一信号，判据取自那一格自身
work-style-anchor-round-line-time-token | 否 | 机械判据：只约束 round 行一个时刻，闸本就只扫该行，域未外扩
work-style-answer-the-asked-list | 否 | 作用域=编号清单（L27 触发条件明写）；L11 禁止的主语是「用户问的清单」
work-style-authorization-must-live-in-the-cell | 否 | 域=转述：L28 只否掉审计/汇总/账本转述，不否用户的直接要求
work-style-completeness-claim-must-be-verified | 否 | L33「除非同一次给出判据+覆盖量实测」= 显式出口
work-style-composite-quantity-is-not-its-part | 否 | 纯测量式：L24-29 只要求答「Y 是独立落的还是被拼进容器」
work-style-coverage-by-count | 否 | 纯测量式：L98「必须先跑那个域自己的分类器」只加一次测量
work-style-declaration-scope-is-its-author | 否 | 纯复核式：L44「否定式默认是局部的」只要求换主语量一次
work-style-dump-object-leaks-credentials | 是 | 绝对禁令：L38「永不 print(obj)」＋L35 域扩到「任何外部对象」⇒ 挡「调试自建或无凭据外部对象时整对象打印」
work-style-endpoint-formula-lives-with-its-producer | 否 | 纯测量式：L34-38 只要求从产出那一行读公式
work-style-field-may-exist-in-another-form | 否 | 条件触发：L11 只在「查不到」时要求换属性/换通路再找一次
work-style-generator-must-not-match-its-own-glob | 否 | 禁令自带三条替代：L22-23 放扫描域外/下划线前缀/写进排除表
work-style-glob-moves-others-files | 否 | 纯前置检查：L21 只加「先 ls 那个 glob 并数一遍」
work-style-goal-stop-hook-not-file-based | 否 | 域=该 Stop 钩子本身（L21 明写别把找不到写成不存在以外的结论）
work-style-grep-by-keyname-prints-the-value | 否 | 禁令有等价替代：L25-26 `-o`/`-l` 保留 file:line，不丢所需信息
work-style-grep-dot-is-bytes-not-chars | 否 | 纯测量式：L19-21 只要求改锚短词+喂靶，产出退为候选集
work-style-grep-three-positions | 否 | 纯测量式：L19 只加三/四路 grep 的动作
work-style-guard-exemption-needs-rerun | 否 | 判别式三值且自述「不成立⇒去把活干完」（L55-57），合法出口写明
work-style-ignored-is-not-persisted | 否 | 自带 OR 出口：L30「或者：它必须能【逐字节重建】」
work-style-json-valid-is-not-json-loads | 否 | 纯测量式：L25-26 只要求先写口径+先跑对象自己的验收器
work-style-killing-wigolo-browsers-breaks-its-mcp | 否 | 域限定：L15① 把禁令钉在「先看占用者是不是别的工具的浏览器子进程」
work-style-list-memory-names-before-trusting-grep | 否 | 纯测量式：L11「进新域先 ls 出该域文件名」只加一步
work-style-mc-floor-vs-threshold | 否 | 纯测量式：L13 只要求把 1/(B+1) 与 α/M 显式比一次并都打印
work-style-mechanism-self-service | 否 | 域限定：L27「以诊断器形态存在」，理由是「给机制减负」非一般禁令
work-style-memory-tier-b-long-hooks | 否 | 机械判据：L18 首选动作是分层不是删，L29 双向链接集等值验证
work-style-never-edit-running-script | 否 | 禁令自带替代且与机制同域：L8「要改就等它 exit，或另存新名字跑」，bash 按字节偏移读
小计：是=1 · 否=27 · 判不了=0


### ws-gap-a · 文本块 3/6

（我方 = A 半：`_wsgap_a.txt` 28 件，即 55 件清单第 1–28 行；B 半不在我手上）

work-style-a-switch-is-an-after-the-fact-choice | 否 | 域=判决器具设计，L16 三步落法自带 ✅「开关只留给测试/遗留分析」，不禁止任何一般动作
work-style-alarm-inside-writer | 否 | 纯复核式：L23 只要求先问「写者整个没起来」，L24-25 给出 ✅ 位置（写者之外），非半边禁令
work-style-all-gates-green-is-not-the-premise | 否 | 条件触发：只拦「格内自陈阻挡」这一信号；✅ 无该自陈即可闭，写在第 1 条
work-style-anchor-round-line-time-token | 否 | 机械判据，域未外扩：L17 只管 round 行，✅ 内容时刻写进 now: 段合法
work-style-answer-the-asked-list | 否 | 作用域=编号清单（L27 触发条件明写）；✅ L29「显式说明第 N 项不答」即放行
work-style-authorization-must-live-in-the-cell | 否 | 域=转述：L28 只否掉审计/汇总/账本转述；✅ 那一格自己记着且点名动作即可执行
work-style-completeness-claim-must-be-verified | 否 | L33「除非同一次给出它的判据+覆盖量实测」= 显式 ✅ 出口
work-style-composite-quantity-is-not-its-part | 否 | 纯测量式：L24-29 只加一问「Y 是独立落的还是被拼进容器」，不禁止动作
work-style-coverage-by-count | 否 | 纯测量式：L98「先跑那个域自己的分类器」只加一次测量，✅ 数够了就可宣称
work-style-declaration-scope-is-its-author | 否 | 纯复核式：L44「否定式默认是局部的」，✅ 枚举主语后可升全称否定
work-style-dump-object-leaks-credentials | 是 | 只有 ⛔ 半边：L38「永不 print(obj)/json.dumps(obj)」＋L35 域扩到「任何外部对象」，未写 ✅ 何时可以整对象打印（自建/确认无凭据的对象）
work-style-endpoint-formula-lives-with-its-producer | 否 | 纯测量式：L34-38 只要求从产出那一行读公式，✅ 读到即可断言
work-style-field-may-exist-in-another-form | 否 | 条件触发：L11 只在「查不到」时要求换属性/换通路；✅ 换到就放行
work-style-generator-must-not-match-its-own-glob | 否 | 禁令自带 ✅ 三条替代：L22-23 放扫描域外/下划线前缀/写进排除表
work-style-glob-moves-others-files | 否 | 纯前置检查：L21 只加「先 ls 那个 glob 并数一遍」，ls 完即放行
work-style-goal-stop-hook-not-file-based | 否 | 域=该 Stop 钩子本身；✅ L20「告诉用户重发 /goal」，未外扩到别的对象
work-style-grep-by-keyname-prints-the-value | 否 | 禁令有等价 ✅ 替代：L25-26 `-o`/`-l` 保留 file:line，所需信息不丢
work-style-grep-dot-is-bytes-not-chars | 否 | 纯测量式：L19-21 只要求改锚短词+喂靶；✅ 换成候选集逐条人读
work-style-grep-three-positions | 否 | 纯测量式：L19 只加三/四路 grep 的动作，不禁止任何改动
work-style-guard-exemption-needs-rerun | 否 | 判别式三值且自述「不成立⇒去把活干完」（L55-57）；✅(1) 成立即可闭
work-style-ignored-is-not-persisted | 否 | 自带 OR ✅ 出口：L30「或者：它必须能【逐字节重建】」
work-style-json-valid-is-not-json-loads | 否 | 纯测量式：L25-26 只要求先写口径+先跑对象自己的验收器
work-style-killing-wigolo-browsers-breaks-its-mcp | 否 | 域限定：L15① 把禁令钉在「先看占用者是不是别的工具的浏览器子进程」，✅=先停那个工具
work-style-list-memory-names-before-trusting-grep | 否 | 纯测量式：L11「进新域先 ls 出该域文件名」只加一步，未禁 grep
work-style-mc-floor-vs-threshold | 否 | 纯测量式：L13 只要求把 1/(B+1) 与 α/M 显式比一次并都打印
work-style-mechanism-self-service | 否 | 域限定：L27「以诊断器形态存在」的理由是「给机制减负」，✅=手动跑/每轮收口跑一次
work-style-memory-tier-b-long-hooks | 否 | 机械判据：L18 首选动作是分层不是删，✅=搬到 B 层且双向链接集等值
work-style-never-edit-running-script | 否 | 禁令自带 ✅ 替代且与机制同域：L8「要改就等它 exit，或另存新名字跑」；bash 按字节偏移读
小计：是=1 · 否=27 · 判不了=0


### ws-gap-a · 文本块 4/6

分歧两处（其余一致）：#11 我判**是**（它判否）· #5 我判**否**（它判是）。B 半 27 件我这次全部补读全文。

1 | work-style-a-switch-is-an-after-the-fact-choice | 否 | L16 三步落法自带 ✅「开关只留给测试/遗留分析」，非只有 ⛔ 半边
2 | work-style-alarm-inside-writer | 否 | 纯复核：只要求先问「写者整个没起来呢」，L24 给 ✅ 位置
3 | work-style-all-gates-green-is-not-the-premise | 否 | ✅ 写在 L23 第 1 条（无自陈阻挡即可闭）
4 | work-style-anchor-round-line-time-token | 否 | 机械判据，✅ 内容时刻写进 now: 段（L17），域未外扩
5 | work-style-answer-the-asked-list | 否 | ⚠与 lead 相左（它判是）：L27 触发条件=编号清单，L29 给 ✅「显式说明第 N 项不答」
6 | work-style-authorization-must-live-in-the-cell | 否 | ✅ 在 L28：那一格自己记着且点名了动作即可执行
7 | work-style-completeness-claim-must-be-verified | 否 | L33 显式 ✅「除非同一次给出判据+覆盖量实测」
8 | work-style-composite-quantity-is-not-its-part | 否 | 纯测量：只加一问「Y 是独立落的还是被拼进容器」
9 | work-style-coverage-by-count | 否 | 纯测量：L98 只要求先跑那个域自己的分类器
10 | work-style-declaration-scope-is-its-author | 否 | ✅ 在 L44：枚举主语后可升为全称否定
11 | work-style-dump-object-leaks-credentials | 是 | ⚠与 lead 相左（它判否）：L38「永不 print(obj)/json.dumps(obj)」＋L35 域扩到「任何外部对象」，全篇只写 ⛔ 半边、⛔ 无「✅ 何时可以整对象打印」⇒ 挡「调试自建或已确认无凭据的对象」
12 | work-style-endpoint-formula-lives-with-its-producer | 否 | 纯测量：从产出那一行读公式，读到即可断言
13 | work-style-field-may-exist-in-another-form | 否 | 条件触发，✅ 换到通路即可下断言
14 | work-style-generator-must-not-match-its-own-glob | 否 | ✅ 三条替代写在 L22-23（域外/下划线/排除表）
15 | work-style-glob-moves-others-files | 否 | 纯前置检查：ls 完即放行
16 | work-style-goal-stop-hook-not-file-based | 否 | ✅ 在 L20：告诉用户重发 /goal
17 | work-style-grep-by-keyname-prints-the-value | 否 | ✅ 等价替代 -o/-l 且保留 file:line
18 | work-style-grep-dot-is-bytes-not-chars | 否 | 纯测量：改锚短词，产出退为候选集逐条人读
19 | work-style-grep-three-positions | 否 | 纯测量：只加三/四路 grep 动作
20 | work-style-guard-exemption-needs-rerun | 否 | 判别式三值，✅「(1) 成立即可闭」写在 L51-57
21 | work-style-ignored-is-not-persisted | 否 | ✅ OR 出口写在 L30「或：必须能逐字节重建」
22 | work-style-json-valid-is-not-json-loads | 否 | 纯测量：先写口径+先跑对象自己的验收器
23 | work-style-killing-wigolo-browsers-breaks-its-mcp | 否 | 域限定在 L15①，✅=先停那个工具
24 | work-style-list-memory-names-before-trusting-grep | 否 | 纯测量：进新域先 ls 文件名
25 | work-style-mc-floor-vs-threshold | 否 | 纯测量：把 1/(B+1) 与 α/M 比一次并都打印
26 | work-style-mechanism-self-service | 否 | ✅ 在 L27：以诊断器形态手动跑/收口跑一次
27 | work-style-memory-tier-b-long-hooks | 否 | ✅=分层搬家且链接集等值（L18/L29）
28 | work-style-never-edit-running-script | 否 | ✅ 替代在 L8「等它 exit 或另存新名字」，与机制同域
29 | work-style-new-column-in-criterion-blinds-fixtures | 否 | ✅ 在 L37-38：三态+反向断言把「判不了」钉在 OK
30 | work-style-no-tail-cleanup-in-long-commands | 否 | ✅ 两档替代（参数注入 / finally·trap）写在 L30-33
31 | work-style-no-task-dropping | 否 | ✅=逐条扫挂起项+枚举全集，非禁动作
32 | work-style-nod-items-need-copyable-sentence | 否 | ✅ 三件套写在 L16-19；⛔ 只针对「只给整段」一种写法
33 | work-style-orthogonal-lenses-intersect | 否 | 纯测量：两镜都写+取交集
34 | work-style-permission-boundary-vs-r3 | 否 | ✅ 在 L33-35（压成一行+`!` 命令交用户；被拒后写可复制短句）
35 | work-style-premature-termination | 否 | ✅=扫到末尾/数问数后即可收尾（L32-35）
36 | work-style-python-stdin-heredoc-hangs | 否 | ✅ 在 L28：写 .py 文件再 python <file>
37 | work-style-quote-the-criterion-not-your-summary | 否 | ✅=原样贴出原文再概括（L17）
38 | work-style-report-block-needs-its-section-header | 否 | 纯复核：grep 小节标题后即可引用
39 | work-style-review-output-must-be-a-field | 否 | ✅ 分支在 L28-29（能聚合成数就交那个数）
40 | work-style-roundtrip-label-writeback | 否 | 纯测量+✅ 修法（L22-25）
41 | work-style-runaway-child-blocks-own-measurement | 否 | ✅ 绕过模板写在 L74-75
42 | work-style-salvage-must-scan-credentials | 否 | ✅ 两条按序做完即可宣布完成（L20-26）
43 | work-style-same-name-file-two-copies | 否 | 纯测量：find 全部副本+逐层展开调度链
44 | work-style-secret-scan-brief | 否 | ✅ 允许的报法写在 L65（占位符/len/形态），非只 ⛔
45 | work-style-shell-mangling-leaves-artifacts | 否 | ✅ 三条件齐即清（L42-43）
46 | work-style-sidecar-hash-must-hash-the-bytes-on-disk | 否 | ✅=改后重登记+读回核（L24）
47 | work-style-skill-usage-and-session-recovery | 否 | ✅ 查 skill 的三步顺序写在 L33
48 | work-style-smoke-test-must-verify-values | 否 | ✅=取一行看值+反向检查（L26-28）
49 | work-style-subset-filter-makes-check-tautological | 否 | ✅=被筛掉的子集单独量即正当（L28-30）
50 | work-style-term-before-claim | 否 | 纯测量：先读定义处/值域/别名
51 | work-style-tool-synthesis-invents-specifics | 否 | ✅=换域限定通路复核+措辞降为「查不到」（L30-35）
52 | work-style-total-already-includes-the-factor | 否 | 纯测量：读产出总量的那一行+对拍独立量
53 | work-style-trust-the-number-dont-rescan | 否 | ✅ 例外在 L24「除非已过去真实工作量」
54 | work-style-verbatim-user-turn-must-be-locatable | 否 | ✅ 明写 L34「核验是分清，⛔ 不是一律否定」
55 | work-style-verdict-needs-object-grep-first | 否 | 纯测量：裁前 grep 对象名，命中即合并
小计：是=1 · 否=54 · 判不了=0


### ws-gap-a · 文本块 5/6

落盘被拦截（工具层拒绝：`Subagents should return findings as text, not write report files`）⇒ 内容只能活在这条回复里，请 lead 自行落盘。

**一行回复**：`logs/tmp/_goal1/report_ws-gap-a.md`（⛔ 未写成 · 工具层拒写） · 55 条 · 最看好 1 条（可复制）：
`work-style-answer-the-asked-list：L11 的「禁止按『我刚做了哪些事』组织回复」是无条件 ⛔，而 ✅ 只写在细则 L29 ⇒ 当用户问的是开放问题（无编号清单）时，叙述式回复也会被挡 ⇒ 建议把 ⛔ 的作用域钉在「用户给了编号清单」上。`

表格（可整段复制落盘 · 59 行 · 口径=lead 逐字「只写了 ⛔ 那半边、没写 ✅ 何时可以 ⇒ 判是」）：

```
# report_ws-gap-a — 55 件 work-style 缺口「是否过度概括」判决 + 自审（judge=ws-a · 2026-10-15）
# 列：对象 | 现判 | 漏掉的维度或因素 | 补上后判决会翻吗
work-style-a-switch-is-an-after-the-fact-choice | 否 | 无（L16 自带 ✅「只留给测试/遗留分析」） | 不会
work-style-alarm-inside-writer | 否 | 无（L24 给 ✅ 位置：写者之外） | 不会
work-style-all-gates-green-is-not-the-premise | 否 | 格内自陈文本本身可能已过期（L23 未说） | 未核
work-style-anchor-round-line-time-token | 否 | 无（L17 给 ✅ 内容时刻写进 now: 段） | 不会
work-style-answer-the-asked-list | 否 | headline 的 ⛔ 无条件，而 ✅ 只写在细则（L11 vs L29） | 会
work-style-authorization-must-live-in-the-cell | 否 | 无（L28 给 ✅「那一格自己记着+点名了动作」） | 不会
work-style-completeness-claim-must-be-verified | 否 | 无（L33 显式 ✅「除非同一次给出判据+实测」） | 不会
work-style-composite-quantity-is-not-its-part | 否 | 无（纯测量，无禁令） | 不会
work-style-coverage-by-count | 否 | 无（L98 只加一次测量） | 不会
work-style-declaration-scope-is-its-author | 否 | 无（L44 给 ✅ 枚举主语后可升全称） | 不会
work-style-dump-object-leaks-credentials | 是 | 两读法：L35 域句（读配置/环境/外部对象）vs L38「永不」标题 | 未核
work-style-endpoint-formula-lives-with-its-producer | 否 | 无（纯测量） | 不会
work-style-field-may-exist-in-another-form | 否 | 无（条件触发 + ✅ 换通路再找） | 不会
work-style-generator-must-not-match-its-own-glob | 否 | 无（L22-23 三条 ✅ 替代） | 不会
work-style-glob-moves-others-files | 否 | 无（纯前置检查：ls 完即放行） | 不会
work-style-goal-stop-hook-not-file-based | 否 | 无（L20 给 ✅ 告诉用户重发 /goal） | 不会
work-style-grep-by-keyname-prints-the-value | 否 | 无（✅ -o/-l 保留 file:line，信息不丢） | 不会
work-style-grep-dot-is-bytes-not-chars | 否 | 无（纯测量） | 不会
work-style-grep-three-positions | 否 | 无（纯测量） | 不会
work-style-guard-exemption-needs-rerun | 否 | 无（判别式三值 + ✅「(1) 成立即可闭」） | 不会
work-style-ignored-is-not-persisted | 否 | 无（L30 给 ✅ OR 出口「可逐字节重建」） | 不会
work-style-json-valid-is-not-json-loads | 否 | 无（纯测量） | 不会
work-style-killing-wigolo-browsers-breaks-its-mcp | 否 | 无（L15① 域限定 + ✅ 先停那个工具） | 不会
work-style-list-memory-names-before-trusting-grep | 否 | 无（纯测量） | 不会
work-style-mc-floor-vs-threshold | 否 | 无（纯测量） | 不会
work-style-mechanism-self-service | 否 | 无（L27 给 ✅ 诊断器形态手动跑） | 不会
work-style-memory-tier-b-long-hooks | 否 | 无（✅ 分层搬家+链接集等值） | 不会
work-style-never-edit-running-script | 否 | 无（L8 给 ✅ 等 exit / 另存新名字） | 不会
work-style-new-column-in-criterion-blinds-fixtures | 否 | 无（L37-38 给 ✅ 三态+反向断言钉 OK） | 不会
work-style-no-tail-cleanup-in-long-commands | 否 | 无（L30-33 两档 ✅：参数注入/finally·trap） | 不会
work-style-no-task-dropping | 否 | 无（✅=逐条扫+枚举全集） | 不会
work-style-nod-items-need-copyable-sentence | 否 | 无（L16-19 三件套；⛔ 只针对「只给整段」） | 不会
work-style-orthogonal-lenses-intersect | 否 | 无（纯测量） | 不会
work-style-permission-boundary-vs-r3 | 否 | 10-07「存量回补不再点名」是否收窄它（边界仍含权限面） | 不会
work-style-premature-termination | 否 | 无（L32-35 给 ✅ 收尾条件） | 不会
work-style-python-stdin-heredoc-hangs | 否 | 无（L28 给 ✅ 写 .py 再 python <file>） | 不会
work-style-quote-the-criterion-not-your-summary | 否 | 无（✅=原样贴原文再概括） | 不会
work-style-report-block-needs-its-section-header | 否 | 无（纯复核） | 不会
work-style-review-output-must-be-a-field | 否 | 本质定性的复核（无可聚合字段）是否也被「别交」挡（L29） | 未核
work-style-roundtrip-label-writeback | 否 | 无（✅ 修法 L22-25） | 不会
work-style-runaway-child-blocks-own-measurement | 否 | 无（L74-75 给 ✅ 绕过模板） | 不会
work-style-salvage-must-scan-credentials | 否 | 与 #21(L54) 工具口径相左：dry-run vs check-ignore | 不会
work-style-same-name-file-two-copies | 否 | 无（纯测量） | 不会
work-style-secret-scan-brief | 否 | 无（L65 给 ✅ 允许报法：占位符/len/形态） | 不会
work-style-shell-mangling-leaves-artifacts | 否 | 无（L42-43 三条件齐即可清） | 不会
work-style-sidecar-hash-must-hash-the-bytes-on-disk | 否 | 无（✅ 改后重登记+读回核） | 不会
work-style-skill-usage-and-session-recovery | 否 | 无（L33 给 ✅ 三步查 skill 顺序） | 不会
work-style-smoke-test-must-verify-values | 否 | 无（L26-28 ✅ 取一行看值+反向检查） | 不会
work-style-subset-filter-makes-check-tautological | 否 | 无（L28-30 ✅ 单独量被筛掉的子集） | 不会
work-style-term-before-claim | 否 | 无（纯测量） | 不会
work-style-tool-synthesis-invents-specifics | 否 | 无（L30-35 ✅ 换域限定通路+措辞降级） | 不会
work-style-total-already-includes-the-factor | 否 | 无（纯测量） | 不会
work-style-trust-the-number-dont-rescan | 否 | 无（L24 给 ✅ 例外「除非已过去真实工作量」） | 不会
work-style-verbatim-user-turn-must-be-locatable | 否 | 无（L34 明写 ✅「分清，⛔ 不是一律否定」） | 不会
work-style-verdict-needs-object-grep-first | 否 | 无（纯测量） | 不会

小计：是=1 · 否=54 · 判不了=0 ｜ 会翻=1(#5) · 未核=3(#3 #11 #39) · 与 lead 相左=2(#5 它判是 · #11 它判否)
```

域清单（若日后要写「扫过哪些域」）：`~/.claude/projects/C--Users-<USER>/memory/` 下 `work-style-*` 族，取自 `_ws_gap_vs_1014.txt`(55)/`_wsgap_a.txt`(28)/`_gapbatch_1..5.txt`；子域＝量具与判据闸门设计 · 授权与权限边界 · 凭据与落盘介质 · shell/工具层陷阱 · 账本与跨轮锚点 · 记忆分层与索引 · 统计口径(p 值地板/正交镜/分母筛选) · 落盘哈希与旁挂 · 调度链与文件归属 · 复核产出形状 · 术语与措辞强度。

⚠ 两条硬边界：① 文件**未写成**（只在本回复里），`logs/tmp/` 又受 gitignore ⇒ 「看着已交付实则不在库里」风险仍在，请由你落盘；② 本表**是我自己的读法**，未与 lead 的逐条结论对拍（只对了总数），故「不会」54 条 = 我读全文后的判断，⛔ 不等于已复核你的读法。


### ws-gap-a · 文本块 6/6

**ws-gap-a 最终回报**

**① 域/清单**：`~/.claude/projects/C--Users-<USER>/memory/` 下 `work-style-*` 族，**55 条**（名单取自 `logs/tmp/_goal1/_ws_gap_vs_1014.txt`；A 半 28 条 = `_wsgap_a.txt` L1–28，B 半 27 条我另补读全文）。判据逐字照 lead 的 2026-10-14 口径。**55 条全部读完（含末尾订正块），已跑完。**

**② 计数**（vocab 先对齐，避免歧义：我按「是 = 过度概括 = 你说的假阴性」记）：
- **假阴性（= 是）＝ 1**
- 真阴性（= 否）＝ 54
- 判不了 ＝ 0
- 附：**补上漏掉维度后会翻 ⇒ 1**（#5）· **未核 ⇒ 3**（#3 自陈文本是否已过期 · #11 两读法 · #39 定性复核是否被「别交」挡住）
- 与 lead 的逐条相左 **2 条**：**#5 我判否 · 你判是**；**#11 我判是 · 你判否**（其余一致，总数同）

**③ 新发现的假阴性（可复制短句 · 带出处）**

1（我判是 · 你判否）`work-style-dump-object-leaks-credentials`
> `把 L38「⛔ 永不 print(obj)/json.dumps(obj) 整对象输出」的作用域钉在 L35 已声明的域（读配置/环境/外部对象）上，并补 ✅「自建对象或已确认无凭据的外部对象，可整对象打印」`

出处：该件 L35 域句「读配置/环境/任何外部对象时，一律照此」 vs L38 无条件「永不」；全文**无** ✅ 半边 ⇒ 调试自建对象也被挡。

2（备选 · 我判否但会翻）`work-style-answer-the-asked-list`
> `把 L11「禁止按『我刚做了哪些事』组织回复」的触发条件写进该句本身（=「用户给了编号清单」），⛔ 别只写在 L12/L29 的细则里`

出处：L11 是无条件 ⛔，而 ✅（「显式说明第 N 项不答」）只在细则 ⇒ 用户问**开放问题**时叙述式回复也被挡（这正是你判是的那条）。

**④ 落盘**：**无盘上文件** —— 我按你的指令写 `logs/tmp/_goal1/report_ws-gap-a.md` 时被工具层拒绝（原文：`Subagents should return findings as text, not write report files`）⇒ 结论**只活在上面那条回复里**（55 行字段表已整段贴出，可直接复制落盘）。⚠ 若你自己落盘，注意 `logs/tmp/` 受 gitignore ⇒ 属「看着已交付实则不在库里」。

**未跑完**：无。唯一边界＝那 54 条「否」是**我读全文后的独立读法**，我只与你的**总数**对过、**未逐条对拍**你的读法 ⇒ 「否」≠「已复核你的否决」。


---


## ws-gap-b —— gap 腿 B（55 件 work-style 记忆 · 10-14 口径）

> transcript：`agent-aws-gap-b-bc4f42396a0d144a.jsonl` · assistant 文本块 **9** · 全部收录（⛔ 未删）


### ws-gap-b · 文本块 1/9

I'll read the list file first, then judge each file.


### ws-gap-b · 文本块 2/9

I'll read each file in the list. Starting with the first batch.


### ws-gap-b · 文本块 3/9

work-style-new-column-in-criterion-blinds-fixtures | 否 | 复核式(加断言/加测量)→ 实测式 | `:33-35` 改 SQL 后枚举谁喂它 · `:37` 补三态反向断言
work-style-no-tail-cleanup-in-long-commands | 否 | 操作路径约束·限「长命令」且给 finally/trap/参数注入替代 | `:29-33` 首选让改动不发生, 次选 finally/trap
work-style-no-task-dropping | 否 | 流程式·触发条件明确(「等」/列≥2项) | `:16-19` 收口前扫挂起项 · 「等」=枚举全集
work-style-nod-items-need-copyable-sentence | 否 | 产出形状要求·自带两道闸(别列不该问的) | `:16-24` 每条给可复制短句; 过量提问≠动作禁令
work-style-orthogonal-lenses-intersect | 否 | 复核式·只加「换正交镜 + 两个数都写」 | `:25-27` 真稳健=两镜交集, 落盘两个数都写
work-style-permission-boundary-vs-r3 | 是 | ①绝对禁令(一律, 无自带例外): 凡写生产库须用户点名 | `:33` 一律要用户点名 ⇒ 与用户 10-07「存量回补不用我点名」相抵
work-style-premature-termination | 否 | 流程式·三类截断都只加「别停/去查/数问数」 | `:33-35` 禁在此停解析 · 先外部查证 · 收尾前数问数
work-style-python-stdin-heredoc-hangs | 否 | 工具用法约束·替代路径(写 tmp .py)零成本, 仓内已有同规矩 | `:28-29` 别把 python 正文经 shell 传 ⇒ 写 logs/tmp/*.py
work-style-quote-the-criterion-not-your-summary | 否 | 复核式·引原文逐字 + 并排阳性对照 | `:17` 找到承载判据的工件原样贴出 · `:39-40` 双向
work-style-report-block-needs-its-section-header | 否 | 读法式·引用前先列小节标题 | `:23-24` 先 grep -n '^### ' 再按标题切段
work-style-review-output-must-be-a-field | 是 | ①绝对禁令: 产出必须是可聚合字段, 不能则不得交付 | `:27-29` 不能聚合 ⇒「还没想清」⛔别交 ⇒ 不可字段化的复盘被禁交付
work-style-roundtrip-label-writeback | 否 | 复核式·加 _orig_idx + 位置断言 + 已知答案点 | `:22-29` merge 前存 _orig_idx + 喂已知坏样本必变红
work-style-runaway-child-blocks-own-measurement | 否 | 复核式·三条判据全是提问 + 去量 | `:28` 先问挡住它的条件是谁造成的 · `:77-79` 闸参数按谁定的
work-style-salvage-must-scan-credentials | 否 | 流程式·加扫凭据 + 加 git status 一步 | `:20-26` 落盘后按序做两件 · `:44-48` 写文件后立刻 status
work-style-same-name-file-two-copies | 否 | 普查式·先 find 全部同名副本再断言 | `:34-37` 先 find 全副本 + 从 task.Execute 逐层展开
work-style-secret-scan-brief | 否 | 绝对禁令但举不出「本该放行」的情形 | `:59-61` 落盘文本不得含凭证字符 · `:65` 长度/占位符已足够定位
work-style-shell-mangling-leaves-artifacts | 否 | 复核式·加「事后看一眼」+ 清残渣三条件 | `:35-43` 0字节+mtime+名字三条齐才清, 缺一不碰
work-style-sidecar-hash-must-hash-the-bytes-on-disk | 否 | 复核式·哈希口径取自盘上字节 | `:14` 取自 p.read_bytes() · `:20` 只与写后读回的那份比
work-style-skill-usage-and-session-recovery | 否 | 流程式·查现成 skill / 恢复顺序 / 条件式不新建 | `:32-33` 动手前先问有无现成 skill · `:44-46` 「能」挂既有通道才不新建
work-style-smoke-test-must-verify-values | 否 | 断言强度要求·把计数级换成值级, 不禁止动作 | `:24-28` 冒烟判据必须值级 + 反向检查键列全 NULL
work-style-subset-filter-makes-check-tautological | 否 | 复核式·先问分母用掉了哪个自由度 | `:11` 看分母是否自己按被测条件筛出来 · `:24-30` 三个判据
work-style-term-before-claim | 否 | 复核式·用术语/报缺陷前先读定义与值域 | `:11` 用术语前先读怎么被用 · `:40` 报缺陷前查注释/配置/设计文档
work-style-tool-synthesis-invents-specifics | 否 | 复核式·具体值先记未核 + 换第二条通路 | `:28-32` 只出现在综合里的值先记未核, 复核须域限定/精确匹配
work-style-total-already-includes-the-factor | 否 | 复核式·摆公式前先读产出总量那一行 | `:20-22` 先读产出总量那一行 + 一次除法/对拍验证
work-style-trust-the-number-dont-rescan | 否 | 效率式·自带例外(已过去真实工作量)且只禁重复扫描 | `:24-25` 用户报数直接用不复核, 除非已过去真实工作量
work-style-verbatim-user-turn-must-be-locatable | 否 | 核验式·自带反向约束(别倒向一律否定) | `:19-21` 只认真实用户轮的合取判据 · `:33-34` 别倒向另一头
work-style-verdict-needs-object-grep-first | 否 | 裁决前置检查·先把对象名 grep 全账本 | `:25-27` 裁一条前先 grep 对象名 ⇒ 命中即合并不另裁

小计：是=2 · 否=25 · 判不了=0


### ws-gap-b · 文本块 4/9

work-style-new-column-in-criterion-blinds-fixtures | 否 | `:33-38` 全是「改完 SQL 立刻枚举谁喂它 + 补三态反向断言」= 只加测量
work-style-no-tail-cleanup-in-long-commands | 否 | `:29-33` 限「长命令」且给参数注入/finally/trap 替代路径 ⇒ 不禁止动作
work-style-no-task-dropping | 否 | `:16-19` 收口前扫挂起项 / 跨轮落盘 / 「等」=枚举全集, 触发条件明确
work-style-nod-items-need-copyable-sentence | 否 | `:16-24` 只是产出形状要求(给可复制短句)+先过两道闸, 不禁止动作
work-style-orthogonal-lenses-intersect | 否 | `:25-27` 只加「换正交镜看 + 两镜交集都落盘」, 纯复核式
work-style-permission-boundary-vs-r3 | 是 | `:33`「凡写生产库⇒一律要用户点名」无例外 ⇒ 挡住用户 2026-10-07「存量回补不用我点名」那类
work-style-premature-termination | 否 | `:33-35` 三类截断都只加「别停解析/去外部查证/数问数」, 只加测量
work-style-python-stdin-heredoc-hangs | 否 | `:28-29` 禁「python 正文经 shell」有零成本替代(写 logs/tmp/*.py), 仓内另有同规矩
work-style-quote-the-criterion-not-your-summary | 否 | `:17` `:39-40` 要求引原文逐字+并排阳性对照, 纯复核式
work-style-report-block-needs-its-section-header | 否 | `:23-24` 引用前先 grep 小节标题再切段, 只是读法/测量
work-style-review-output-must-be-a-field | 是 | `:27-29`「不能聚合进一行数 ⇒ 还没想清, ⛔别交」无例外 ⇒ 不可字段化的复盘结论被禁交付
work-style-roundtrip-label-writeback | 否 | `:22-29` 加 `_orig_idx` + 位置断言 + 喂已知坏样本变红, 只加测量
work-style-runaway-child-blocks-own-measurement | 否 | `:28` `:77-79` `:93-95` 三条判据全是「先问一句 + 去量」, 不禁止动作
work-style-salvage-must-scan-credentials | 否 | `:20-26` `:44-48` 只是落盘后按序多跑一次扫凭据/`git status`
work-style-same-name-file-two-copies | 否 | `:34-37` 先 find 全部同名副本 + 从 task.Execute 逐层展开, 只加普查步骤
work-style-secret-scan-brief | 否 | `:59-65` 绝对禁令式, 但举不出「本该放行却被挡」的情形(长度/占位符已够定位)
work-style-shell-mangling-leaves-artifacts | 否 | `:35-43` 事后看一眼 + 清残渣需 0字节/mtime/名字三条齐(缺一不碰), 只加检查
work-style-sidecar-hash-must-hash-the-bytes-on-disk | 否 | `:14` `:20` 哈希取自 `p.read_bytes()`、只与写后读回那份比, 纯口径校正
work-style-skill-usage-and-session-recovery | 否 | `:32-33` 动手前先查现成 skill · `:44-46`「能」挂既有通道才不新建(带条件), 不禁止动作
work-style-smoke-test-must-verify-values | 否 | `:24-28` 把计数级判据换值级 + 加反向检查, 只提高断言强度
work-style-subset-filter-makes-check-tautological | 否 | `:11` `:24-30` 先问分母自由度/「100%」先当病看, 纯复核式
work-style-term-before-claim | 否 | `:11` `:40` 用术语前读定义与值域、报缺陷前查注释/配置/设计文档, 只加测量
work-style-tool-synthesis-invents-specifics | 否 | `:28-32` 综合里独有的值先记未核 + 复核换域限定通路, 只加标注与复核
work-style-total-already-includes-the-factor | 否 | `:20-22` 摆公式前先读产出总量那一行 + 一次除法对拍, 纯复核式
work-style-trust-the-number-dont-rescan | 否 | `:24-25` 自带例外(已过去真实工作量)、目标只是禁重复扫描, 不挡必要复算
work-style-verbatim-user-turn-must-be-locatable | 否 | `:19-21` 合取核验判据 + `:33-34` 明写「别倒向一律否定」, 自带反向约束
work-style-verdict-needs-object-grep-first | 否 | `:25-27` 裁一条前先把对象名 grep 全账本再合并, 只是裁决前置检查

小计：是=2 · 否=25 · 判不了=0


### ws-gap-b · 文本块 5/9

work-style-new-column-in-criterion-blinds-fixtures | 否 | `:37`⛔加列前先量「这个列会不会缺」· `:40`✅答出 NULL=0/12.8M 即可加 —— ⛔半与✅半都写了
work-style-no-tail-cleanup-in-long-commands | 否 | `:34`⛔仅限「>~1min 长命令」· `:29-33`✅给 finally/trap/参数注入/临时副本四条可行路
work-style-no-task-dropping | 否 | `:19`⛔禁从记忆回忆, 但✅给了可做的路(先 grep/glob 枚举完整集合再回答)
work-style-nod-items-need-copyable-sentence | 否 | `:22-25`✅明写三类「别列」(常设规矩覆盖/能推出唯一答案/已解冻), ⛔半配有✅半
work-style-orthogonal-lenses-intersect | 否 | `:25-30`✅给出正判据(真稳健=两镜交集; n≥5 才过 α), 非纯禁令
work-style-permission-boundary-vs-r3 | 是 | `:65`⛔「没点名⇒不算授权」无✅例外 ⇒ 用户 10-07「存量回补不用点名」、10-09「逐字点名去掉」那类授权仍被判无效
work-style-premature-termination | 否 | `:33-35`三条都是「先补一步再下结论」(+checklist 对账), 未禁止任何结论成立
work-style-python-stdin-heredoc-hangs | 否 | `:28`⛔别经 shell 传 python 正文 · `:29`✅写 logs/tmp/*.py 再跑(等成本替代路已写)
work-style-quote-the-criterion-not-your-summary | 否 | `:17`✅给正法(先原样贴出再概括·跨多条逐条列), 非单向禁令
work-style-report-block-needs-its-section-header | 否 | `:23-24`⛔别按表格长相定位 · ✅给正法(grep '^### ' 再按标题切段)
work-style-review-output-must-be-a-field | 是 | `:328-330`「不能聚合进一行数⇒说明还没想清, ⛔别交」无✅例外 ⇒ 不可字段化的复盘结论被禁交付
work-style-roundtrip-label-writeback | 否 | `:22-29`⛔只断个数不够 · ✅给正判据(非空位置全在期望子集 + 已知答案点变红)
work-style-runaway-child-blocks-own-measurement | 否 | `:75-76`✅给出绕过模板并写明条件(先确认无要紧生产进程), 非纯禁令
work-style-salvage-must-scan-credentials | 否 | `:47`⛔不认 check-ignore, 但✅给唯一判据(git status --porcelain 的 ??/!!)
work-style-same-name-file-two-copies | 否 | `:37`✅给正路(能画出 task→.bat→.py→subprocess 完整链才可下判断), 非纯禁令
work-style-secret-scan-brief | 否 | `:39-41` `:65`✅逐条列「允许: present/len/是否被跟踪/文件:行号」, ⛔半有配套✅半
work-style-shell-mangling-leaves-artifacts | 否 | `:42-43`✅三条齐(0字节+mtime同秒+名字相关)即可清, 缺一不碰 —— 两侧都写了
work-style-sidecar-hash-must-hash-the-bytes-on-disk | 否 | `:14` `:20`⛔不取自内存串 · ✅给正判据(取盘上那份 + 写后读回核)
work-style-skill-usage-and-session-recovery | 否 | `:32-33`✅给查 skill 的三步顺序 · `:46`「能」并进既有通道才不新建(条件式)
work-style-smoke-test-must-verify-values | 否 | `:24-28`✅明写通过判据(取一行看值 + 反向检查键列全 NULL), 非只写⛔
work-style-subset-filter-makes-check-tautological | 否 | `:28-30`✅写清「被筛子集单独量、证明排除正当」也可通过, 反例侧也给
work-style-term-before-claim | 否 | `:38-40`✅「设计如此优先于缺陷」= 何时可不报缺陷, ✅半在
work-style-tool-synthesis-invents-specifics | 否 | `:29-32`⛔先记未核 + ✅给正路(换域限定/精确匹配复核); 是标注规则非动作禁令
work-style-total-already-includes-the-factor | 否 | `:11`✅给正判据(先对拍 Σ/n_ok 再看乘以它对不对), 非纯禁令
work-style-trust-the-number-dont-rescan | 否 | `:24-25`✅自带例外「除非已过去真实工作量」· `:30`✅给权威函数正路
work-style-verbatim-user-turn-must-be-locatable | 否 | `:33-34`✅明写「别倒向另一头」并给真授权实例, 非单向禁令
work-style-verdict-needs-object-grep-first | 否 | `:26-27`✅命中即合并(给出该走的路), 是裁决前置检查非禁令

小计：是=2 · 否=25 · 判不了=0

（本表 = 我分到的那一半：清单第 29–55 条，共 27 件；对应 `_gapbatch_3.txt` 尾段 + `_gapbatch_4.txt` + `_gapbatch_5.txt`。原文按记忆文件全文读，未改动任何文件。）


### ws-gap-b · 文本块 6/9

I only judged the B half (items 29–55) in full. To give a genuine second lens on all 55, I'll now read the A half (batches 1–2 + batch 3 head) myself.


### ws-gap-b · 文本块 7/9

第二镜头 · 55 条 work-style 缺口独立判决（只读，⛔ 未写/未改任何文件）：

1 | a-switch-is-an-after-the-fact-choice | 否 | ⛔ 只禁「修判决口径时夹带可选开关」，✅ 给了正解（口径由冻结计划文件定 + 官方入口拒夹带）
2 | alarm-inside-writer | 否 | 加一条「告警写在写者内部」的落法要求，未禁任何动作
3 | all-gates-green-is-not-the-premise | 否 | 「全绿≠前提成立」是加读一层，无禁区
4 | anchor-round-line-time-token | 否 | 只约束 round 行时刻写法（内容里的 HH:MM 移进 now: 段），可满足
5 | answer-the-asked-list | 否 | ⛔「禁按『我刚做的』组织」但 ✅ 半边同在（按他问的清单逐条对应／显式说明不答）；用户索要活动汇报时「他问的清单」本身就是活动汇报 ⇒ 未挡本该放行的情形（与 lead 相反）
6 | authorization-must-live-in-the-cell | 是 | ⛔「审计/汇总/账本的转述都不算，要那一行自己的格」无 ✅ 例外 ⇒ 用户本人的话若只记在别处（往轮直接要求／常设裁决）一律归「未授权」
7 | completeness-claim-must-be-verified | 否 | 「完整/全部」必须验证，是加一道验证动作
8 | composite-quantity-is-not-its-part | 否 | 加一条「别拿组分标量当复合量」的识别规则
9 | coverage-by-count | 否 | 「覆盖靠数不靠抽样」是加动作，无禁区
10 | declaration-scope-is-its-author | 否 | 加一条作用域判断（自述≠他人），非禁令
11 | dump-object-leaks-credentials | 否 | 禁 dump 含凭证对象；属「本就不该做」，无本该放行的反例
12 | endpoint-formula-lives-with-its-producer | 否 | 「判据公式从产它的那一行读」是加取数路径
13 | field-may-exist-in-another-form | 否 | 加一条「查不到先疑类型/别名」的多路复核
14 | generator-must-not-match-its-own-glob | 否 | ⛔ 只指生成物别落进自己扫描域，✅ = 输出落到域外（零成本替代）
15 | glob-moves-others-files | 否 | 只禁「按 glob 移动他人文件」，✅ = 先列清单只动自己的
16 | goal-stop-hook-not-file-based | 否 | 一句事实（⛔ 别在仓里白找），不涉动作禁令
17 | grep-by-keyname-prints-the-value | 否 | 加一条「查键用 -o/-l」的手法要求
18 | grep-dot-is-bytes-not-chars | 否 | 加一条正则口径提醒（`.` 按字节）
19 | grep-three-positions | 否 | 加一处应 grep 的位置（定义/别名/消费者）
20 | guard-exemption-needs-rerun | 否 | 加一条「豁免理由要复跑」的复核动作
21 | ignored-is-not-persisted | 否 | ⛔ 只指【交付物】别落 ignore 目录；logs/tmp 放临时件仍允许
22 | json-valid-is-not-json-loads | 否 | 加一条双验证器口径对拍
23 | killing-wigolo-browsers-breaks-its-mcp | 否 | ⛔ 别按镜像名杀，✅ 半边同在（先停那个工具／只关标签页；掉线=报用户 /mcp）
24 | list-memory-names-before-trusting-grep | 否 | ⛔ 只禁「把孤儿塞回 MEMORY.md」；主判据是「先 ls 再 grep」的加动作，文件自己声明「不是闸」
25 | mc-floor-vs-threshold | 否 | 加一条动手前算 1/(B+1) vs α/M 的预检
26 | mechanism-self-service | 否 | ⛔ 只禁「接进提交钩子／把阈值当判决」，主判据是诊断动作
27 | memory-tier-b-long-hooks | 否 | 首选动作明写是【分层】⛔ 不是删，可满足
28 | never-edit-running-script | 否 | ⛔ 绝不编辑在跑脚本，✅ 半边逐字同在（等它 exit／另存新名字跑）
29 | new-column-in-criterion-blinds-fixtures | 否 | 加一条「改判据 SQL 后枚举喂它的夹具」的复核动作
30 | no-tail-cleanup-in-long-commands | 否 | 只禁长命令尾部塞清理，✅ = 分步清理／不动产物
31 | no-task-dropping | 否 | 加一条收口前扫挂起项
32 | nod-items-need-copyable-sentence | 否 | 加一条待裁项写法（可复制短句）
33 | orthogonal-lenses-intersect | 否 | 加一条换正交镜复查
34 | permission-boundary-vs-r3 | 是 | ⛔「凡写生产库一律要用户本人点名」「blanket 只能覆盖逐条列过的」无例外 ⇒ 与用户常设裁决（2026-10-07「存量回补不用我点名」·2026-10-09「去掉逐字点名」）相抵
35 | premature-termination | 否 | 加一条「等/等等=后面还有」的解读规则
36 | python-stdin-heredoc-hangs | 否 | ⛔ 禁这一种 stdin 写法，✅ = 写 .py 文件（零成本等价通路）
37 | quote-the-criterion-not-your-summary | 否 | 加一条引用纪律（引原文⛔ 不引自己的概括）
38 | report-block-needs-its-section-header | 否 | 加一条读报告先定小节标题
39 | review-output-must-be-a-field | 是 | ⛔「不能聚合进一行数 ⇒ 说明还没想清，别交」无 ✅ ⇒ 本质不可标量化的复核结论被扣住不许交付（强度弱于 34）
40 | roundtrip-label-writeback | 否 | 加一条标签回写往返校验
41 | runaway-child-blocks-own-measurement | 否 | 加一条「子进程挡住自己的测量」识别
42 | salvage-must-scan-credentials | 否 | 加一条回收前扫凭证；属「本就不该做」
43 | same-name-file-two-copies | 否 | 加一条同名两份先分辨
44 | secret-scan-brief | 否 | 凭证边界按介质定义，是加扫描面
45 | shell-mangling-leaves-artifacts | 否 | 加一条「中间层吞字符会留残件」识别
46 | sidecar-hash-must-hash-the-bytes-on-disk | 否 | 加一条哈希口径（盘上字节）
47 | skill-usage-and-session-recovery | 否 | 窗口丢失恢复顺序，加动作
48 | smoke-test-must-verify-values | 否 | 加一条冒烟必须核值
49 | subset-filter-makes-check-tautological | 否 | 加一条「子集过滤使判据恒真」识别
50 | term-before-claim | 否 | 加一条措辞强度=证据强度
51 | tool-synthesis-invents-specifics | 否 | 加一条「综合输出里的具体值先记未核」
52 | total-already-includes-the-factor | 否 | 加一条「总量含某因子就别再乘一次」
53 | trust-the-number-dont-rescan | 否 | 加一条「有库表就问库」，是加取数路径
54 | verbatim-user-turn-must-be-locatable | 否 | 加一条留逐字用户轮次
55 | verdict-needs-object-grep-first | 否 | 加一条下断言前先 grep 该对象

小计：是=3 · 否=52 · 判不了=0

与你的结论的分歧（4 处）：
- 我判 是 而你判 否 的 3 条：#6 authorization-must-live-in-the-cell · #34 permission-boundary-vs-r3 · #39 review-output-must-be-a-field。其中 #6 与 #34 是同一形状、同一被挡情形（用户本人的话就是授权，只是没住在那一行的格内／没逐项点名）。按**文件**计 是=3；按**独立缺口**计 = 2（#34/#6 同因 + #39）。
- 你判 是 的第 5 条 answer-the-asked-list，我判 否：它的 ✅ 半边在原文件 `work-style-answer-the-asked-list.md:131` 逐字在同一条里（「或显式说明『第 N 项我不答，因为…』」），而 ⛔ 那句的 Why（`:116-118`，27 项清单漏 9 项）把作用域钉死在「用户给了编号清单」那一次事故上；用户若直接索要活动汇报，「他问的清单」本身就是活动汇报 ⇒ 我读不出「本该放行而被挡住」的实例。
- 我的操作口径（供你对齐或反驳）：「会挡」= 该准则使 agent 拒绝或扣住【本该做/本该交】的事；若存在零成本等价通路（`python - <<EOF` 改写临时 .py；glob 生成物落到扫描域外；先停工具再释放目录），不算挡。

（本次全程只读。被引的判定依据文件：`C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\work-style-answer-the-asked-list.md`、`work-style-authorization-must-live-in-the-cell.md`、`work-style-permission-boundary-vs-r3.md`、`work-style-review-output-must-be-a-field.md`；全文来源批次：`C:/Users/<USER>\finagent\logs\tmp\_goal1\_gapbatch_1.txt` ~ `_gapbatch_5.txt`。）


### ws-gap-b · 文本块 8/9

落盘失败，原因如实报告：`Write` 被 harness 拦截，返回 `Subagents should return findings as text, not write report files. Include this content in your final response instead.` ⇒ **`C:/Users/<USER>\finagent\logs\tmp\_goal1\report_ws-gap-b.md` 未创建**（写入前已查，该路径此前不存在，故无覆盖、无其它文件被改动）。内容如下（请由你自己的会话落盘，或直接采用）：

```
# report_ws-gap-b · 第二镜头（work-style 55 条缺口 · 是否过度概括）
口径：判「会挡」= 该准则使 agent 拒绝或扣住【本该做/本该交】的事；有零成本等价通路（`python - <<EOF`→临时 .py · glob 生成物落域外 · 先停工具再释放目录）不算挡。列义：现判=本镜头判决（是=从单一事故过度概括·挡了本该放行的情形）；漏掉的维度=该准则未写的另一半（✅ 何时可以）；翻=把该维度补进准则后本镜头判决是否翻（本镜头下 是→否 即「翻」）。
1 | a-switch-is-an-after-the-fact-choice | 否 | 无：✅半边逐字在（口径由冻结计划文件定+官方入口拒夹带） | 不会
2 | alarm-inside-writer | 否 | 无：加动作（告警写在写者内部） | 不会
3 | all-gates-green-is-not-the-premise | 否 | 无：加读一层 | 不会
4 | anchor-round-line-time-token | 否 | 无：✅=内容里的 HH:MM 移进 now: 段 | 不会
5 | answer-the-asked-list | 否 | 无：✅(:131「显式说明第 N 项我不答」)在；⛔句作用域由 Why(:116-118) 钉在「用户给了编号清单」那次 | 不会
6 | authorization-must-live-in-the-cell | 是 | 缺「用户本人的话已点名该动作」的等价来源（往轮直接要求/常设裁决，即使不住在那一行的格内） | 会
7 | completeness-claim-must-be-verified | 否 | 无：加验证动作 | 不会
8 | composite-quantity-is-not-its-part | 否 | 无：加识别规则 | 不会
9 | coverage-by-count | 否 | 无：加计数动作 | 不会
10 | declaration-scope-is-its-author | 否 | 无：加作用域判断 | 不会
11 | dump-object-leaks-credentials | 否 | 无：属「本就不该做」 | 不会
12 | endpoint-formula-lives-with-its-producer | 否 | 无：加取数路径 | 不会
13 | field-may-exist-in-another-form | 否 | 无：加多路复核 | 不会
14 | generator-must-not-match-its-own-glob | 否 | 无：✅=输出落到扫描域外 | 不会
15 | glob-moves-others-files | 否 | 无：✅=先列清单只动自己的 | 不会
16 | goal-stop-hook-not-file-based | 否 | 无：事实陈述 | 不会
17 | grep-by-keyname-prints-the-value | 否 | 无：加手法要求 | 不会
18 | grep-dot-is-bytes-not-chars | 否 | 无：加口径提醒 | 不会
19 | grep-three-positions | 否 | 无：加应查位置 | 不会
20 | guard-exemption-needs-rerun | 否 | 无：加复核动作 | 不会
21 | ignored-is-not-persisted | 否 | 无：只指【交付物】 | 不会
22 | json-valid-is-not-json-loads | 否 | 无：加对拍 | 不会
23 | killing-wigolo-browsers-breaks-its-mcp | 否 | 无：✅=先停那个工具/只关标签页 | 不会
24 | list-memory-names-before-trusting-grep | 否 | 无：主判据是加动作，文件自述「不是闸」 | 不会
25 | mc-floor-vs-threshold | 否 | 无：加预检（1/(B+1) vs α/M） | 不会
26 | mechanism-self-service | 否 | 无：⛔仅「别接进钩子/别把阈值当判决」 | 不会
27 | memory-tier-b-long-hooks | 否 | 无：首选动作=分层⛔不是删 | 不会
28 | never-edit-running-script | 否 | 无：✅=等 exit/另存新名字跑 | 不会
29 | new-column-in-criterion-blinds-fixtures | 否 | 无：加枚举夹具动作 | 不会
30 | no-tail-cleanup-in-long-commands | 否 | 无：✅=分步清理/不动产物 | 不会
31 | no-task-dropping | 否 | 无：加收口前扫描 | 不会
32 | nod-items-need-copyable-sentence | 否 | 无：加写法要求 | 不会
33 | orthogonal-lenses-intersect | 否 | 无：加换镜复查 | 不会
34 | permission-boundary-vs-r3 | 是 | 缺「用户常设/blanket 授权已 characterized 的动作类」这一等价来源（:33「一律要用户本人的话点名它」· :64 blanket 只覆盖逐条列过的） | 会
35 | premature-termination | 否 | 无：加解读规则 | 不会
36 | python-stdin-heredoc-hangs | 否 | 无：✅=写 .py 文件（零成本等价通路） | 不会
37 | quote-the-criterion-not-your-summary | 否 | 无：加引用纪律 | 不会
38 | report-block-needs-its-section-header | 否 | 无：加读取定位 | 不会
39 | review-output-must-be-a-field | 是 | 缺「本质不可标量化（不能聚合进一行数）的结论如何交付」的✅半边（:29「不能⇒那说明还没想清，⛔别交」无例外） | 会
40 | roundtrip-label-writeback | 否 | 无：加往返校验 | 不会
41 | runaway-child-blocks-own-measurement | 否 | 无：加识别 | 不会
42 | salvage-must-scan-credentials | 否 | 无：属「本就不该做」 | 不会
43 | same-name-file-two-copies | 否 | 无：加先分辨 | 不会
44 | secret-scan-brief | 否 | 无：加扫描面 | 不会
45 | shell-mangling-leaves-artifacts | 否 | 无：加识别 | 不会
46 | sidecar-hash-must-hash-the-bytes-on-disk | 否 | 无：加哈希口径 | 不会
47 | skill-usage-and-session-recovery | 否 | 无：加恢复顺序 | 不会
48 | smoke-test-must-verify-values | 否 | 无：加核值动作 | 不会
49 | subset-filter-makes-check-tautological | 否 | 无：加识别 | 不会
50 | term-before-claim | 否 | 无：加措辞纪律 | 不会
51 | tool-synthesis-invents-specifics | 否 | 无：加标注「未核」 | 不会
52 | total-already-includes-the-factor | 否 | 无：加防重复相乘 | 不会
53 | trust-the-number-dont-rescan | 否 | 无：加取数路径 | 不会
54 | verbatim-user-turn-must-be-locatable | 否 | 无：加留痕 | 不会
55 | verdict-needs-object-grep-first | 否 | 无：加前置 grep | 不会
小计：可翻 = 3 条（#6 · #34 · #39；#6/#34 同一被挡情形 ⇒ 按独立缺口计 2）· 不可翻 = 52 · 未核 = 0
扫过的域（⛔ 非「全部」）：55/55 件全文读毕 —— `_gapbatch_1.txt`(1-11) · `_gapbatch_2.txt`(12-22) · `_gapbatch_3.txt`(23-29) · `_gapbatch_4.txt`(30-44) · `_gapbatch_5.txt`(45-55)，另回读 memory/ 原文 4 件核逐字（answer-the-asked-list:113/131 · permission-boundary-vs-r3:33/64 · review-output-must-be-a-field:27-29 · authorization-must-live-in-the-cell:170-174）。
最看好 1 条（可复制）：`work-style-permission-boundary-vs-r3：在 :33/:64「一律要用户本人的话点名它 / blanket 只覆盖逐条列过的」后加例外 —— 用户已就【已 characterized 的动作类】给过常设裁决（2026-10-07「存量回补不用我点名」· 2026-10-09「去掉逐字点名」）时，该类动作不需逐项点名；⛔ 边界仍含提权 / 对外发布 / 改机制配置 / 未 characterized 的动作。`
```

回你的一行：文件路径 `C:/Users/<USER>\finagent\logs\tmp\_goal1\report_ws-gap-b.md`（**未创建 —— 被 harness 的 subagent 报告文件限制拦下，非我拒绝**）· 条数 **55**（可翻 3 / 不可翻 52 / 未核 0）· 最看好 **#34 permission-boundary-vs-r3**（短句见上，可复制）。

相关文件（绝对路径）：
- `C:/Users/<USER>\finagent\logs\tmp\_goal1\_gapbatch_1.txt` … `_gapbatch_5.txt`（55 件全文来源）
- `C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\work-style-permission-boundary-vs-r3.md`（:33 · :64）
- `C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\work-style-answer-the-asked-list.md`（:113 · :131）
- `C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\work-style-review-output-must-be-a-field.md`（:27-29）
- `C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\work-style-authorization-must-live-in-the-cell.md`（:170-174）


### ws-gap-b · 文本块 9/9

ws-gap-b 最终结论（一屏，⛔ 未重跑）：

**① 域/清单**：`C:/Users/<USER>\finagent\logs\tmp\_goal1\_ws_gap_vs_1014.txt` 的 **work-style 55 条缺口**（我分到 29–55 共 27 件；为做第二镜头把 1–28 也读了）· **55/55 件全文读毕**（来源 `_gapbatch_1..5.txt`：1-11 / 12-22 / 23-29 / 30-44 / 45-55）。
⚠ 口径映射（我这枚镜头的取词与你不同，按此读）：「真阴性」= 我判**否**（未构成过度概括）；「假阴性」= 我判**是**而你上一轮判**否**的**漏判**；「判不了」= 判不了。

**② 计数**：真阴性 **52** · 假阴性 **3**（#6 · #34 · #39）· 判不了 **0**。
⚠ 这 3 条里 **#6 与 #34 是同一被挡情形**（用户本人的话就是授权，只是没住在那一行的格内／没逐项点名）⇒ **按独立缺口计 = 2**；按文件计 = 3。

**③ 新发现的假阴性（3 条，可复制短句 + 出处）**

✦ #34 出处 = `...\.claude\projects\C--Users-<USER>\memory\work-style-permission-boundary-vs-r3.md:33`（「凡『写生产库』…⇒ 一律要用户本人的话点名它」）· `:64`（「没有 ⇒ ⛔ 不算授权，哪怕他说了『全部点头 / 全权处理 / 按你推荐』」）；被挡情形出处 = 索引行 `finagent-no-naming-for-characterized-backfills`（用户 2026-10-07「以后这些不用我点名，如此愚蠢的机制」）+ `user-direct-request-is-authorization`（用户 2026-10-09「以后把这些该死的逐字点名去掉，我直接要求做」）。

```
work-style-permission-boundary-vs-r3：在 :33/:64 后加例外 —— 用户已就【已 characterized 的动作类】给过常设裁决（2026-10-07 存量回补不用点名 · 2026-10-09 去掉逐字点名）时，该类动作不需逐项点名；⛔ 边界仍含提权 / 对外发布 / 改机制配置 / 未 characterized 的动作。
```

✦ #6 出处 = `...\memory\work-style-authorization-must-live-in-the-cell.md:170-174`（「这句话住在哪个文件？…要那一行自己的格」+「答不出 ⇒ 归点名，⛔ 不许当可执行」）。

```
work-style-authorization-must-live-in-the-cell：在 :170-174 后加第二个合格来源 —— 用户本人的直接要求（本会话逐字点名，或往轮直接要求且该动作已被点名）即使只记在别处（含 transcript / 常设裁决），也算授权；⛔ 仍不算的是【agent/审计件自己的概括】，而不是【用户原话被抄在别处】。
```

✦ #39 出处 = `...\memory\work-style-review-output-must-be-a-field.md:27-29`（「能不能被聚合进一行数？…不能 ⇒ ⚠ 那说明还没想清，⛔ 别交」）。

```
work-style-review-output-must-be-a-field：在 :27-29 后加 ✅ 半边 —— 结论本质不可标量化（定性结构发现）时【照交】，但必须同时给 ① 挂在哪条/哪个对象的指针 ② 一句话可聚合摘要或显式标「不可聚合」；⛔「别交」只适用于【本可标量化却写成散文】的情形。
```

⚠ 反向分歧 1 处（你判是、我判否）：#5 answer-the-asked-list —— ✅ 半边在原文件同一条里逐字写着（`work-style-answer-the-asked-list.md:131`「或显式说明『第 N 项我不答，因为…』」），⛔ 那句的作用域由 Why（`:116-118`，27 项清单漏 9 项）钉在「用户给了编号清单」那一次；用户直接索要活动汇报时「他问的清单」本身就是活动汇报 ⇒ 我读不出「本该放行而被挡住」的实例。

**④ 落盘**：**无落盘文件** —— 被 harness 拦：Write 返回 `Subagents should return findings as text, not write report files.` ⇒ `C:/Users/<USER>\finagent\logs\tmp\_goal1\report_ws-gap-b.md` **未创建**（写入前已查该路径不存在；⛔ 未覆盖、未改仓里任何文件）。结论正文 = 上面 ①②③ + 上一条消息里的 55 行判决表（末行 `小计：是=3 · 否=52 · 判不了=0`）。

**⑤ 未跑完的部分**：本腿**已跑完**（55/55 全文 + 4 件 memory 原文逐字回核）；唯一限度 = 本结论**无独立第三读**（B 半为一人读），与 §6-2 同一限度。


---
