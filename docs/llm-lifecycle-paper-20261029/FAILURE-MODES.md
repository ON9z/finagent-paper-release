# FAILURE-MODES — 一个长期 LLM 生命周期项目里，260 条行为准则归纳出的有限失效族

> 工作稿（中文）。投稿版需英译；族名保留 `F1…F13` 以便与 `PAPER-OUTLINE.md` 的 `D1–D4` 交叉引用。
> 语料：`~/.claude/projects/C--Users-<USER>/memory/work-style-*.md`，**260 份**（`ls … | wc -l`，2026-10-30 20:4x 实测；其中 `gold-must-intersect-tool-domain.md` 创建于本次归纳期间 20:37，见 §5 的时间口径）。
> 每份记忆 = 一次**真实事故**的教训，不是假想清单。本文件的归纳单位是「机制」，不是「措辞」。

---

## 0. 这份文件与论文 D1–D4 的关系（⛔ 不是一一映射）

`PAPER-OUTLINE.md` §3.2 的 **D1–D4** 是**结论层**的缺陷分类：结论强度 > 证据强度。

| 类 | 症状 |
|---|---|
| D1 | 把「没有差异」写成「零」，而设计分辨不出 ±11 |
| D2 | 用待判的量本身去预测完成时间 |
| D3 | 把一段的数当成全体的数 |
| D4 | 把两套口径的数直接相比 |

本文件处理的是**生产层**：是什么机制让 D1–D4 被写出来、通过所有检查、并且**读起来完全正常**。

三句话定关系：

1. **一个族可以产出多种 D 类症状。** F2（口径漂移）既能产 D3，也能产 D4。
2. **一个 D 类症状可由多个族产出。** 同一个「29% 写成总体加速」既可能是 F8（完整性幻觉），也可能是 F6（中间层把分段数串成了总体数）。
3. **D1–D4 判的是句子；F1–F13 判的是产生句子的机器。** 只做 D 类检查，等于只在下游拦污染；本文件是上游的污染源清单。

⚠ 本文**不主张** 13 个族穷尽。它主张的是：这 260 条**可以**被压到 13 个机制上，且每个机制都能给出一个可失败的检测。

---

## 1. 族总览

| 族 | 名称 | 一句话 | 条数 |
|---|---|---|---:|
| **F1** | 量具自欺 | 探针坏了，而它打印的失败与对象的失败逐字相同 | 29 |
| **F2** | 口径漂移 | 两个数都算对了，错的只是「它们是不是同一个东西」 | 35 |
| **F3** | 空满足闸 | 闸跑了、返回 0，而它通过的原因正是它要拦的那句话 | 22 |
| **F4** | 缺席伪装 | 查不到 / 为空 / 调用失败，被读成「不存在 / 没有 / 不成立」 | 20 |
| **F5** | 接线未生效 | 机制存在、产物存在，但不在被消费的通路上 | 20 |
| **F6** | 中间层改写 | 管道、编码、路径、shell 在传递中静默换掉信号 | 20 |
| **F7** | 时点当状态 | 一个「刚量到」的数被写成不变的状态 | 13 |
| **F8** | 完整性幻觉 | 在自己想到的维度上穷举，报一个自信的全集 | 20 |
| **F9** | 修复即新缺陷 | 修好一处，在修复动作的盲侧制造下一处 | 12 |
| **F10** | 归因与授权错位 | 谁做的 / 谁说的 / 哪一轮算数，从错误的载体读出 | 15 |
| **F11** | 并发与生命周期 | 观察当成互斥，心跳只在不忙时续，孤儿当存活 | 19 |
| **F12** | 循环证据 | 证明 X 的理由，部分或全部由 X 定义、产出或筛选 | 12 |
| **F13** | 流程与协作（元层） | 注意力、裁决带宽、接手指针的分配错误 | 23 |
| | **合计** | | **260** |

⚠ 本表每个数都来自附录 A 的逐条分配，不是估计；复核命令见 §5。

---

## 2. 逐族

每族六栏：**症状 · 触发条件 · 为什么它看起来正常（核心）· 检测手段 · 系统性防御 · 代表实例**。

---

### F1 量具自欺（Instrument self-deception）

**症状。** 判据、探针、基线或解释器本身失效，输出的却是一个格式完全正常的读数；对象没坏，是尺子坏了。

**触发条件。** ① 探针由我手搓，而不是用被评对象**自己的构造器**；② 探针与被测对象跑在不同的解释器 / 环境；③ 判据的「坏样本」建在了不是它读取的那个坐标上；④ 用代理量（行长度、日志、内存字符串、设计值）代表目标量；⑤ 一个工具的综合/answer 模式替我把具体条款「补全」了。

**为什么它看起来正常。** 因为**量具失败与对象失败打印同一个字符串**：`FAILED`、`0`、`不存在`、`mismatch`。探针的退出码、输出格式、失败措辞都与真失败一致。更糟的是：量具越接近生产，越会用生产的那套措辞报告自己的故障。

**检测手段。**
1. **换一条不含本次调用的通路**复核任何否命题（改 `bash grep -r`、改对象自带 builder、改另一个解释器）。
2. **已知坏 + 已知好双向喂靶**：只喂坏样本会得到「全红」，而那可能只是语法级破坏（`feed-test-syntax-error-masquerades-as-red`）。
3. **负控必须落在闸读取的那个坐标上**。2026-10-22 实测：行级逐字重合 `0/1212`，而同一批数据的名字级暴露 `120/240` ⇒ 那把「精确匹配镜」是全盲的，不是数据干净。
4. 数值吻合 ≠ 口径核过。复算 MDE 得 `0.147954` 对上记录值 `0.147657`（差 0.15%）就写「✓」，而真公式是 `Z_SUM_AEFF·sqrt(π/n)`，换 π 后结论相反（`endpoint-formula-lives-with-its-producer`）。

**系统性防御。** 探针必须用被评对象自己的构造器；rc 必须点名解释器；每个否命题强制走第二条通路。**目前这些主要靠记忆，不在自动通路上**——按 [C85] 的口径（判据件存在 5/16、自动通路 0/16），「只有记忆」等于「不存在」。

**代表实例。** `evals/run.py:build_prompt`：我手搓 prompt 喂 teacher，漏了仓自己的契约句与工具清单，差点写下「gold 疑误标」；改用原装 builder 后 teacher 其实答对（2026-10-14）。另一例：解码可比的负控因为 shell 与解释器对 `/tmp` 的理解不同，静默测了一份未修改的副本（论文 [C34]）。

第三例是**本文件写作期间**发生的（2026-10-30 20:5x）：我在 `LIFECYCLE-MAP.md` 里转述了「`perf_counter|elapsed|latency` 0 命中」，落盘前复跑同一命令得 **85** 处命中 ⇒ 转述未复算。已在该文件 §6 标为「未核」并保留原引文与复跑值的冲突。⚠ 记在这里不是自我批评，而是这条族的**活的证据**：写一份关于失败模式的文件，本身也会犯其中的族。

**F1 / F13 硬边界（v2；2026-10-30 盲编码后追加，⛔ 未据此重分配）。** 两问，按序：
① 这条缺陷发生在**一个读数**上，还是**一个动作的选择**上？动作的选择（该不该问 / 报给谁 / 何时做 / 做不做）⇒ **F13**。
② 若在读数上：把**同一量具**指向**正确的对象与正确的输入**，读数会变对吗？会 ⇒ 量具没坏，**不是 F1**；不会 ⇒ **F1**。
提出它的证据：作者记 F13 的 **4 条**，盲编码者**全部**记成别族（F11 / F1 / F10 / F5）；而盲者记 F13 的 1 条，作者记的是 F5 —— 边缘分布与逐条见 `DRAFT-SECTION-AGREEMENT.md` Block A.3（`AGREEMENT-20261030.json` 的 `detail`）。⛔ 附录 A 未按此改判。

**与 D 类的关系。** 主要产 D1（把测不出写成没有）与 D4（代理量当同一量）。

---

### F2 口径漂移（Caliber drift）

**症状。** 同一个词（覆盖率、通过率、命中率、MDE、翻转）在两套分母、单位、聚合或定义下被当成一个东西；两个数都没算错。

**触发条件。** ① 换聚合单位（题级 / 簇级 / 文件级）；② 同名分数来自不同聚合（单次 / 多 seed 多数票）；③ 阈值按 n=k 标定后套到 n≠k；④ 列的身份由位置而不是表头决定；⑤ 符号约定逐列不同；⑥ 事后加一个「可选开关」来换口径。

**为什么它看起来正常。** 因为**两个数都是对的**。错误不在算术，而在「它们是不是同一个东西」这句话——而这句话不会出现在任何一个数里。读者看到两个都带小数点的数，默认它们同尺。

**检测手段。**
1. 写判据前先写死**事实的最小单位**。2026-10-29 实测：同一批数据只换聚合单位，p 从 `0.023` 翻到 `0.81`（`unit-choice-decides-the-verdict`）。
2. 每个阈值必须带三件：**分母、比较对象、被约束量合法移动的方向**。
3. 「N 条判据里 M 条」的 N 必须先定义单位；同一判决件能数出 4 / 7 / 18，且判定随单位翻转（`gate-count-needs-its-unit`）。
4. 两个口径都对时**⛔ 不许相减**；并排打印面集合，让读者看它们不嵌套（`two-denominators-both-correct`）。

**系统性防御。** 口径由**冻结的计划文件**决定，官方入口拒绝夹带；事后加开关 = 制造「事后挑口径」的空间（`a-switch-is-an-after-the-fact-choice`）。论文的 T-a（先冻结 `δ, κ, H`）就是这条的正面形式。

**代表实例。** 同一 240 题的两张表给出 `+22` / `−18`；一个合计格 `316 vs 317`；K 集 906 上 `744 vs 783`（p=0.0039）。这些都不是算错，是尺子不同（`FACES-COVERAGE.csv` 评测/课程行，C74/C79/C80/C86–C90）。　⚠ A146 并报：`K_rows` **906** · `K_unique_content` **837** · `unique_skeleton` **86**（906 行 = 837 去重题面 + 69 组各多 1 行；86 个 skeleton）；**906 是行数，⛔ 不是独立题数**；去重率只作诊断、⛔ 不当新基线。

**与 D 类的关系。** 产 D3、D4，以及 D1 的「零差异」误读。

---

### F3 空满足闸（Vacuous gate）

**症状。** 检查确实跑了、确实返回 0，但它在**没有任何真实工作**时也通过，或它通过的**原因正是它要拦的那句话**。

**触发条件。** ① 闸的出口能被被拦的断言自身满足；② 负控的扰动没有动过任何别的量（「保持绿」恒真）；③ 判据是定义出来的恒等式；④ 只断言「假阳性 == 0」，对**放松**方向失明；⑤ 把判不了（`unparsed` / `none`）折进 `partial` 或绿灯；⑥ 数出来的闸没有下界，塌到 1 也全绿；⑦ 恒假对偶：金标可接受值与工具 schema 的取值域**交集为空**，题恒不可通过。

**为什么它看起来正常。** 因为**「通过」与「没检查」在退出码上同形**。闸每一秒都看起来在工作：它打印 `OK`、返回 0、有日志、有名字。最隐蔽的一类是「闸停机前没有打出它判过的证据」——一次停机就让被否的证据永久不可复核。

**检测手段。**
1. 把你要拦的**最危险的那句话**写出来，看它自己过不过闸（`guard-satisfied-by-the-claim-itself`）。
2. 负控要证明**非平凡**：扰动必须被量到动过别的量（`noop-must-prove-nontrivial`）。
3. 双向夹逼：把闸推到**最宽松**极端还绿吗？再把被约束量朝它**合法方向**推到底，还绿吗？（`one-sided-assertion-blind-to-loosening`）
4. 恒假对偶：建尺前先跑 `∀ 可接受取值 v: v ∈ 工具声明域`；交集为空 ⇒ 记「结构不可通过」，⛔ 不记「模型失败」（`gold-must-intersect-tool-domain`，2026-10-30 实伤：6 道题 0/6，而 `why` 写「参数值错」，与真错逐字相同）。
5. 判据改成三值后，下游必须写 `is True` / `is False`；`not None` 会把「判不了」放回绿灯（`three-valued-needs-is-true`）。

**系统性防御。** 四态判据（`none/partial/present/unparsed`）且 `unparsed` 自带退出码（论文 K2 / [C13][C14]）；计数闸同时断言下界；默认拒绝而非白名单自洽。

**代表实例。** 两个闸被查出「由它要检查的断言满足」；一个空输入上真空为真的漂移测试必须打印 *not applicable*（[C47]）；`MECH_FROZEN` 期间一条恒假闸在真实对象上 0 次成立、却每次「跑成功」。

**与 D 类的关系。** 是所有 D 类的**放行机制**：D 类负责写错句子，F3 负责让检查看不见它。

---

### F4 缺席伪装（Absence masquerade）

**症状。** 查不到、结果为空、调用失败，被读成「不存在 / 没有 / 不成立」。

**触发条件。** ① 类型不匹配的键（`dict.get` 查不到伪装成 `False`）；② grep 工具默认尊重 `.gitignore`，`logs/` 下全是假阴性；③ `grep -E` 的 `.` 在 locale 未设时按**字节**匹配，跨 CJK 静默漏；④ 按**文件名**枚举的普查对「对象存在但名字不含该词」结构性失明；⑤ 工具层降级（MCP 挂死、源改返回形状）被兜底默认值伪装成「没有」；⑥ 合法空载荷与失败空载荷共用一个 `1`；⑦ 日志是**被过滤之后的观测面**，不是生产者。

**为什么它看起来正常。** 因为**空输出是合法值**。grep 的空、SQL 的空、合法的空响应，三者在字节上相同。而且「不存在」是一个**结论**，不是一个**观察**——它没有附带任何「我用哪条通路查的」信息。

**检测手段。**
1. 任何「零命中 / 不存在 / 没有调用者」，**换一条不含 `head` / 不含本次调用的通路**复核。
2. 先列域的名字（`ls` 或章节骨架），再 grep；grep 只在你猜对词时有效。
3. 报「0」必须注明是哪一类：测过没翻 / 数学不可能 / 零对象 / 零触发（`zero-four-kinds`）。
4. 否定断言带的那个数**必须重算**——「否定 + 一个具体的数」是最长寿的错误形态（`quantified-negative-rots`）。

**系统性防御。** 缺席结论必须携带：通路名、时间、替代通路、以及该通路的已知盲区（论文 §3.4：absence verdicts are capped by vocabulary, and the cap is stated rather than hidden）。

**代表实例。** `is_trading_day("2026-09-25")` 对每个日期都返回 `False`（字符串类型不匹配），于是一整天的「无交易」被解释成周末；我 grep 记忆库时 49% 的文件不在 `MEMORY.md` 索引里，只 grep 关键词会系统性漏掉它们（`list-memory-names-before-trusting-grep`）。

**与 D 类的关系。** 主要产 D1：把「未测量」写成「零」。

---

### F5 接线未生效（Wired but never seen）

**症状。** 机制、脚本、文档、产物都存在，甚至跑过；但它不在**被消费**的通路上，或者产物没有被重新生成。

**触发条件。** ① 规则只写在文档 / 记忆里，不在自动通路上；② 脚本改了，产物没重跑；③ 正在跑的进程用的是旧文件；④ 生成物落在它自己扫描的命名空间里；⑤ 被 `.gitignore` 忽略的产物被静默删除；⑥ 一次性回补被日更写者吃掉；⑦ 订正写在 addendum 里，而消费者读的是原值。

**为什么它看起来正常。** 因为**存在性是可见的，消费关系不可见**。`ls` 能看到文件，`grep` 能看到调用，日志能看到「跑过」；没有任何一个量显示「它的输出被谁读了」。所以「接线」永远比「生效」容易证明。

**检测手段。**
1. 量「它真的出现在**被消费的输出**里了吗」，不是「它跑了吗」（`wired-but-never-seen`）。
2. 改脚本后看**产物的 mtime** 是否晚于脚本；2026-10-22 实测：log `01:46:04`、脚本 `01:46:07`，差 3 秒，「240 条没有可用答案」挂了一小时，重跑后 `240/240` 全有答案。
3. 判「产物没变」要分两种因：没生效 vs 生产者还没跑过——二者在观测量上同形。
4. 一次性资产的持久性必须验到**下一个写者周期之后**，并用「自报成功数 vs 库内实际增量」对账（`onetime-asset-vs-daily-writer`）。

**系统性防御。** 规则必须落到「每次都会跑」的载体：测试 / `conftest` / 钩子 / 自动通路（`lesson-must-be-global`）。**反例就是本仓的现状**：判据件存在 5/16，自动通路 0/16（[C85]）。

**代表实例。** `_build_memory_index_b.py --write` 用 A 里的非 `work-style` 行整份重写 B；B 现有 524 条里 317 条是 `work-style` ⇒ 跑一次会抹掉 317 条（`index-b-regenerated-from-a`）。另：C57——同一文件、同一硬编码原因，2026-10-18 只修了 sibling，11 天后幸存的那个被当成「复算值」引用。

**与 D 类的关系。** 不直接产错数；它让**已经写对的规矩**不产生任何效果。

---

### F6 中间层改写（Intermediary rewrite）

**症状。** 管道、编码、路径、shell、编辑器、报告分栏在传递中静默改写或吞掉信号与文本。

**触发条件。** ① `git commit -m "…\`x\`…"` 的反引号被命令替换吞掉；② 未加引号的 heredoc 把代码块当命令跑；③ `timeout` / `| head` 杀掉生产者，rc 来自被杀进程；④ MSYS 把 `/F` 改写成 `F:/`；⑤ PS5.1 按 GBK 解码无 BOM 的 `.ps1`；⑥ 内容里的竖线把表格状态列重新分栏；⑦ `python - <<'PY'` 经 eval 嵌套引号被吃掉；⑧ 编辑正在运行的 bash 脚本 ⇒ 静默死亡 + 报不存在的行号；⑨ 中间步骤重置 index ⇒ 整片写回错段而指标只变 ≈0。

**为什么它看起来正常。** 因为**中间层不报错**。被吞掉的字符不会让 rc 变红；半篇文章 + `rc=0` 是合法输出；反引号消失后提交照样成功。失败与成功的**退出码相同**，区别只在内容里，而内容恰恰是被吞掉的那部分。

**检测手段。**
1. 读信号要**绕开中间层**（`$?` 变成 `tail` 的 ⇒ 用 `PIPESTATUS` / 不接管道）。
2. 写文本前先数目标串命中几处，并逐处判断它是载荷还是元描述。
3. 任何「先改 X 再还原 X」的复合命令都把原子性赌在「命令跑完」上；首选让改动根本不发生（参数注入 / 临时副本）。
4. 验证脚本用 `-X utf8`，避免 GBK 控制台崩在半路 + 缓冲丢 ⇒ 假「零命中」。

**系统性防御。** 尽量不让文本经过中间层：用文件 API / 编辑器写入，而不是 shell heredoc；用参数注入而不是改全局状态。**本文件自身的写作过程就是一次应用**：259 行的赋值表第一次经 bash heredoc 写入时引号被打坏，改用文件 API 后一次通过。

**代表实例。** `intermediary-eats-signal`：管道 / MSYS 参数 / 全局 `str.replace` 都会静默换掉读到或写下的文本；`two-guards-caught-me-module-scope-and-cell-split`：同一晚被本仓守卫抓住两次——新脚本在模块顶层连库、账本格里写竖线（且解释这个坑时又写了一次）。

**与 D 类的关系。** 可产 D3/D4：分段数被串成总体数，或两列被重新分栏后当成同一列。

---

### F7 时点当状态（Point-in-time as state）

**症状。** 一次测量的瞬时值被写成不变的状态；或者用「变化前后读数相同」的证据去判这次变化。

**触发条件。** ① 「刚做完那件事」时量的数被写成状态量；② 基线快照晚了几小时，中间写入全被伪装成输出差异；③ 用标签字段判事件发生时间；④ 引用 append-only 文档的某一节，却没读晚于它的节；⑤ 账本写「待裁」，而裁决早已在代码里实现；⑥ 拿「九个月里一直存在的不变量」论证「这次塌陷不要紧」。

**为什么它看起来正常。** 因为**那个数在写下的那一刻是真的**。它只在时间流逝后变假，而读者在它还是真的时候读它。最贵的一半是：这种假数常被写进**守卫的豁免理由**里，而那块格不复核理由文本 ⇒ 它永不变红。

**检测手段。**
1. 每个数标「时点量 / 状态量」；状态量必须能从当前状态重算。
2. 时间只从 `date` 或 `git log --date=format:%H:%M` 读，⛔ 不按上下文推演——**编时刻比不记更坏**。
3. 引 append-only 判决件前，先读晚于它的节。
4. 判「这次变化」必须用**变化前后不同的**读数；不变量对两个方向都无区分度（`constant-evidence-cannot-decide-the-change`）。

**系统性防御。** 定长 handoff + 指针（`docs/anchor/`），旧内容归档不删；每个状态格必须能被当前命令重算。

**代表实例。** 70 个「未收口」里只有 2 个是真待办，其余 68 个已订正或早已做完（`reconcile-prior-audit-verdicts`，2026-09-26 实测 77 stale → 2）；`fix-not-refreshed-the-artifact` 的 3 秒 mtime 差。

**与 D 类的关系。** 产 D2（用待判的量预测）与 D1（把「还没量」写成「没有」）。

---

### F8 完整性幻觉（Completeness illusion）

**症状。** 在「我想到的维度」上穷举，丢掉不匹配的，然后报一个自信的全集 / 总数。

**触发条件。** ① 「所有 / 完整 / 全集」没被验证；② 只用抽样就宣布收口；③ 净额为正掩盖逐项回归；④ 合成判决行把中间桶折叠；⑤ 最大的那一行被当成唯一成因；⑥ 短样本按速率外推；⑦ 一条义务被两个格子各记一次，闭一个就以为闭了；⑧ 任务清单只按「我刚做的」组织，不按「用户问的」组织。

**为什么它看起来正常。** 因为**枚举出来的那一批确实全对**。缺失的那一批没有名字，所以不在任何一行的分母里，也不会出现在任何一个「失败」列表里。完整性的证据永远是「我查过的都对了」，而这句话对缺失项恒真。

**检测手段。**
1. 宣称覆盖前，用脚本数**输入总量 vs 我处理量**；`wc -l` 附预期与残片标记。
2. 把「完整」换成「除此之外没有」，再问这是枚举还是抽查。
3. 下「纯增益 / 无回归」前做**逐项差**并数两个方向：4-seed WIN 净 Δ=+147 格，而同批有 12 条逐题回归，最大 12/12→0/12（`net-positive-hides-per-item-regressions`）。
4. 合成行必须与表的桶做笛卡尔积，填不出的格 = 没有判决，⛔ 不是「自动归到最保守那档」。

**系统性防御。** 覆盖断言必须是**活计数**：多一个未收口项就变红（论文 §3.3 第 3 条）；分母必须打印。

**代表实例。** `#110` 要「所有任务」，我只抽样就宣布收口（`coverage-by-count`）；一张表里电子 16/40=40%，我写成「唯一主要流向」，而医药生物 8 + 社会服务 7 + 其余 9 被漏掉（`top-row-is-not-the-only-cause`）。

**与 D 类的关系。** 产 D3（分段当总体）与 D1（未覆盖项读成零）。

---

### F9 修复即新缺陷（Repair-induced defect）

**症状。** 修复动作本身制造下一条缺陷，且新缺陷通常落在修复动作的**盲侧**。

**触发条件。** ① 修「一类」标记只改了第一处，第二处在另一个文件；② 把失败测试改绿，而它抓到的是生产缺陷；③ 修了一个当前数据上无任何可观测变化的点；④ 放宽过滤器没有量爆炸半径；⑤ 闸加了「登记进豁免表」的出口，而出口能覆盖闸要拦的话；⑥ 删守卫/删代码前没量谁在靠它活；⑦ 判据 SQL 多引用一列，喂它的夹具从「红」塌成「判不了」；⑧ 只关了上游或只关了下游（半个修复）。

**为什么它看起来正常。** 因为**修复确实修好了它要修的那一处**。新缺陷在另一处，而且常常是因为修复才变得可达；没有任何告警，因为被拆掉的那条路径从来没被写下来。

**检测手段。**
1. 改完「一类」必须全文 grep 复查，且检查文件名/路径覆盖（`--include` 会悄悄漏掉无扩展名文件）。
2. 「无回归」= 拿**改动前那一版**同参实测比状态，⛔ 不是读 diff 推理。
3. 改过滤器 / 跳过判据前，在**真实数据**上量爆炸半径：2026-09-26 实测，给一个跳过查询加 ISO 日期形状限定后，判「已完成」的从 6560 掉到 **0**（真实库那一列三种格式并存）。
4. 删任何东西前做「依赖者普查」：谁在**写**它，不只是谁在**引**它。

**系统性防御。** 修一类 → 全站 grep；阈值改动 → 同时报原始读数与剔掉误判读数；新增列 → 立刻枚举谁喂它。

**代表实例。** C57：同一文件、同一硬编码原因，2026-10-18 只修了 sibling，11 天后幸存者被当成复算值引用。C32：新增一张表复用了已有 case id，静默改写了另一道闸的喂靶目标，失败被报在错误的闸上。

**与 D 类的关系。** 间接：新缺陷通常以 D1/D3 的形态出现。

---

### F10 归因与授权错位（Attribution & authority）

**症状。** 「谁做的 / 谁说的 / 哪一轮算数 / 有没有授权」从错误的载体读出。

**触发条件。** ① 转述「谁做了什么」，不查那个谁自己的产出文件；② 授权只写在审计/汇总/转述里，不在被授权那一行自己的格内；③ 把队员报告 / 后台回调 / 跨会话消息判成「人说的」；④ 压缩摘要把我自己的设计写成「用户逐字指令」；⑤ 把代码库当考古现场，把偶然沉积当成有意设计；⑥ 整对象打印配置，把凭据永久写进对话；⑦ 用轮次号最大的一轮当权威，而它没被喂全事实。

**为什么它看起来正常。** 因为**转述和原文长得一样**；审计、汇总、摘要甚至比原文更像授权。归因错误会通过所有常规检查：评价正确、格式正确、主语错了。而被归错的主语不会自己抗议。

**检测手段。**
1. 转述必须当场查**那个主体自己的**产出文件。
2. 授权核验必须定位到一个真实用户轮：`origin.kind == 'human'`，⛔ 不是「content 是裸字符串」。
3. 多轮咨询并存时，权威 = **被喂全事实的那一轮**，不是轮次号最大的那一轮。
4. 报凭据只报「位置 + 长度 + 是否被跟踪」，绝不打印值的任何部分。

**系统性防御。** 授权住在被授权那一行自己的格里；转述用四种固定格式标注验证状态；凭证扫描放在抢救落盘**之前**。

**代表实例。** 2026-09-23 我为查钩子 env 写了 `print('env =', d.get('env'))`，用户 API key 完整进对话并永久落盘（`dump-object-leaks-credentials`）；2026-10-13 差点采纳 round-67 Q6（号更大），而它没被喂「闭轴」清单，正撞上 round-64 已关的轴。

**与 D 类的关系。** 不产错数；它让**正确的数**挂到错误的对象上。

---

### F11 并发与生命周期（Concurrency & liveness）

**症状。** 判活 / 加锁 / 回收在时间维度上错了：把观察当成互斥、心跳只在不忙时续、孤儿进程当存活、包装器死了当任务停了。

**触发条件。** ① 「GPU 空闲」是观察量具，不是互斥；② 单实例锁只存裸 pid，重启后编号被复用；③ 心跳只在任务之间续，长任务期间不续；④ 按命令行子串判活，数到孤儿 / 旁观者 / 自己；⑤ `TaskStop` 只杀 bash 外壳，不杀 python 子进程；⑥ 哨兵报警后 `return`，一次假警报把唯一的监视器带走；⑦ 完成标记短路只对终态 job 成立，用在周期性 job 上 = 假阴性；⑧ 多个 agent 按文件域划片 = 假隔离。

**为什么它看起来正常。** 因为**「活着」和「在干活」是两列不同的量，而监视器只读前一列**。进程存在、锁存在、表里有行，都是真的；它们与「产出在推进」之间的差，不在任何一个被监控的字段里。

**检测手段。**
1. 判活：探针命中的每个 PID 都要能解释它是谁；匹配式不能匹配到调用自己的 shell。
2. 判任务：看**最新产物的 mtime / 最后 N 条非空行**，不是进程表。
3. 锁：持有者必须在**最长的那一段**里也能续租；锁记录必须带启动标识，不能只带裸 pid。
4. 并发闸：起跑前用真正的互斥（锁文件 + 持有者身份），不是两次「看起来空闲」的观察。

**系统性防御。** 租约在长操作期间续；哨兵报警不自杀；子进程用 job object / 进程组清场。**本仓已知这些机制存在但曾失效**，所以「机制存在」不等于「族已覆盖」。

**代表实例。** 两个队列各自轮询都看到 GPU 空闲 ⇒ 6 秒内同时起跑 ⇒ 两个 7B 都崩在 `Loading weights: 0%`、`rc=139`；而同参单跑 `rc=0` ⇒ 根因是并发，不是模型/数据（`idle-gate-is-not-a-mutex`）。另：`TaskStop` 后逃逸的 python 子进程吃 9.7 GB，我把内存枯竭读成「机器状态，测量做不了」。

**与 D 类的关系。** 产 D1（把「没跑成」写成「没有差异」）与 D2（用错误速率预测完成时间）。

---

### F12 循环证据（Circular evidence）

**症状。** 用来证明 X 的理由，部分或全部由 X 定义、产出或筛选。

**触发条件。** ① 用**结果**划分子域，再用同一批结果检验；② 按**症状**分组，让预注册的「增益集中」判据假成立；③ 同一 slots 的 N 种措辞当 N 个独立样本；④ 参照臂饱和 ⇒ 配对检验单侧，「赢 0」恒真；⑤ 判据对全体都成立 ⇒ 零区分度；⑥ 「同 id」当「同题面」；⑦ 「N/N 条全部落到账本行 ✓」只证可解析，不证属于；⑧ 提取器读到了题面自己挂着的规则块。

**为什么它看起来正常。** 因为**理由和结论在措辞上完全不同**。循环性藏在**筛选规则**里，不在结论句里；一旦子域是按结果切的，后面每一个统计量都算得对、都显著、都可复现——只是它们全部在证明同一件事。

**检测手段。**
1. 子域必须由与结果无关的**事前特征**划，并在 held-out 上报。
2. 解释「为什么 X 特殊」的判据，先在**非 X** 上算一遍；对全体都成立 ⇒ 零区分度。
3. 题级 p 必须同时给**内容簇级** p：同一 slots 的措辞变体把 McNemar 的 p 放大 10²–10³ 倍。
4. 饱和参照下只报「输」；「赢 0」是恒真断言，信息量为 0。

**系统性防御。** 预注册 + held-out 簇（论文 T-a/T-b）；正交镜取交集。

**代表实例。** 按症状分桶让「增益集中」判据假成立（`subgroup-by-symptom-makes-falsifier-fire`）；参照臂在满分/饱和时，配对检验是单侧的，且「赢 0」信息量 0（`saturated-reference-makes-verdict-one-sided`）。

**与 D 类的关系。** 主要产 D2（循环投影）与 D1（恒真判据下的「零差异」）。

---

### F13 流程与协作（元层）

**症状。** 注意力、裁决带宽、接手指针的分配错误：该问的没问、不该报的报了、改完没落到下一句、任务被悄悄丢掉。

**触发条件。** ① 把「显然题」当「必答题」上报；② 只按「我刚做的」组织回复，不按用户问的清单；③ 用户插话时先看新话，把在跑的活忘了；④ 每轮收口不扫挂起项；⑤ 接手指针随轮次增长；⑥ 决策类更新跳过「思考 → 外部 → 二次思考 → 顾问 → 最终」五步；⑦ 只给诊断，不给做完判据。

**为什么它看起来正常。** 因为**每一条单独看都是勤奋**：多报一条、多扫一遍、多确认一次，都像负责。代价不落在任何一次动作上，而落在**裁决带宽**和**跨轮成本**上——这两个量没有守卫在量。

**检测手段。**
1. 上报前问：这是「显然题」还是「必答题」？能否从系统当前阶段 + 已有设计推出唯一答案？
2. 回复按用户问的清单逐条打钩；长清单先抽编号再对账。
3. 每轮收口扫 TaskList；每个子任务记一次时刻（从 `date` 读）。
4. 接手指针固定长度：`NOW.md` + 定长 handoff，而不是追加式大文件。

**系统性防御。** 定长锚点（`docs/anchor/`）；六节 brief 模板；任务板。**这些是元层机制，不直接防 D 类**，但决定前 12 族有没有机会被发现。

**代表实例。** 接手读入从 993,873 字节降到 1,609 字节且不随轮次增长（`CLAUDE.md` 交接节，2026-09-29 实测）；`brief-template-must-be-used`——我建了六节模板却零引用，是「建机制没接线」的又一次实伤。

**与 F1 的边界（v2；2026-10-30 盲编码后追加）。** 本族只承接**动作的选择**（该不该问 / 报给谁 / 何时做 / 做不做）；凡「某个被读出的值本身错了」的条目，走 F1 的判别句，⛔ 不记在本族。证据：作者记 F13 的 **4 条**，盲编码者**全部**记成别族（F11 / F1 / F10 / F5），且这 4 条**全部**被标 `unsure=Y` —— 这是盲者最不确定的一族（`DRAFT-SECTION-AGREEMENT.md` Block A.3）。⛔ 附录 A 未据此改判。

---

## 3. 三个元模式（跨族的共同结构）

把 13 族再压一层，只剩三个结构。这三个结构比任何单族都更接近论文的贡献。

### 元模式 A：失败与成功的**可观测量相同**（silent equivalence）

F1 / F3 / F4 / F5 / F6 / F7 / F11 共享一个形状：**失败不产生一个与成功可区分的观测**。

- 量具坏了与对象坏了打印同一个 `FAILED`（F1）。
- 闸通过与否决都返回 0（F3）。
- 空输出是合法值（F4）。
- 产物存在 ≠ 被消费（F5）。
- 被吞掉的字符不改变 rc（F6）。
- 时点量在写下的那一刻为真（F7）。
- 「活着」与「在干活」是两列（F11）。

**统一判据。** 问：「如果这件事失败了，**哪一个被记录下来的量**会与成功不同？」答不出 ⇒ 该失败不可观测。

### 元模式 B：检查器**不知道自己没在检查**（vacuous self-audit）

F3 / F8 / F12 / F13 共享：检查器把「我没发现问题」当成「没有问题」。

- 恒真闸、恒假题、空输入真空为真（F3）。
- 覆盖只在「我想到的维度」上成立（F8）。
- 子域按结果切，判据零区分度（F12）。
- 自查零发现，而外部通道有命中（F13）。

**统一判据。** 问：「这个检查在**什么输入下会为假**？」答不出 ⇒ 它可能恒真。

### 元模式 C：测量动作**污染测量对象**（reflexivity）

F1 / F2 / F10 / F12 共享：尺子、口径或授权本身进入了被测量的量。

- 探针把目标名写进共享临时文件，或自己的命令行含目标名 ⇒ 它测到自己（F1）。
- 事后加开关换口径（F2）。
- 摘要把自己写成用户指令（F10）。
- 用结果划分子域（F12）。

**统一判据。** 问：「我这次测量，**改变了被测量对象的哪一部分**？」答不出 ⇒ 可能不是独立测量。

---

## 4. 覆盖审计：这 13 族里，哪些真的**有防御**？

按论文 [C85] 的口径：一个判据只有**在被消费的自动通路上**才算存在。逐族诚实标注：

| 族 | 自动通路上的防御 | 证据 |
|---|---|---|
| F1 量具自欺 | ⛔ 无 | 负控是 `docs/…/repro_negcontrols.py` 等一次性脚本，不在每次运行的通路上 |
| F2 口径漂移 | ⚠ 部分 | `CLAIMS-EVIDENCE.csv` 强制带 id；但分母/单位没有自动对拍 |
| F3 空满足闸 | ⚠ 部分 | 有「已知坏必须红」的实践与四态判据；无统一自检入口 |
| F4 缺席伪装 | ⛔ 无 | grep / 通路规则只在记忆里 |
| F5 接线未生效 | ⛔ 无 | 本仓自己的量：判据件存在 5/16、自动通路 0/16（[C85]） |
| F6 中间层改写 | ⚠ 部分 | pre-commit 能抓残渣文件，抓不到字符被吞 |
| F7 时点当状态 | ⛔ 无 | 时点/状态没有字段级区分 |
| F8 完整性幻觉 | ⚠ 部分 | 计数闸有下界；覆盖仍靠人工声明 |
| F9 修复即新缺陷 | ⚠ 部分 | 无回归要求存在；不是每次改动都跑 |
| F10 归因/授权 | ⚠ 部分 | 凭证扫描、commit 闸；「谁说的」无自动判据 |
| F11 并发/生命周期 | ⚠ 部分 | 锁/租约存在，但已知会失效（rc=139、pid 复用） |
| F12 循环证据 | ⛔ 无 | 子域划分无自动检查 |
| F13 流程/协作 | ⚠ 部分 | 定长锚点、brief 模板；裁决带宽无量具 |

**诚实结论：0 族有完整防御，5 族完全没有自动通路防御（F1 / F4 / F5 / F7 / F12），其余 8 族至多只有一处局部机制。**（计数取自本表：⛔ 无 = 5 行，⚠ 部分 = 8 行。） 这不是「我们做得差」，而是本文件最重要的经验发现：**在一个长期项目里，失效模式的存量远大于防御的存量；而每一处局部防御都会让「这一类已经解决了吗」的检查变绿。**

> ⚠ 这张表本身也有 F5 风险：它是一份文档，不在自动通路上。按本文件自己的判据，它**不构成**防御；它只构成一张待接线的清单。

---

## 5. 归纳本身的检查（可失败）

本文件不要求读者相信 13 这个数。它要求读者复跑下面四条；任一条失败，归纳作废。

1. **覆盖。** 附录 A 的行数必须等于记忆文件数，且集合差为空。
   ```
   ls ~/.claude/projects/C--Users-<USER>/memory/work-style-*.md | wc -l     # 260
   grep -cE '^F[0-9]+\t' FAILURE-MODES.md                                 # 260（附录 A）
   ```
   2026-10-30 20:4x 实测：文件 260、附录 260、`comm` 两侧差集为空。
   ⚠ 口径：我在 20:37 提取时是 259；`gold-must-intersect-tool-domain.md` 在归纳期间被创建 ⇒ 现为 260。**这是 F7（时点当状态）的一个现场实例**：任何「共 N 条」都必须带时刻。

2. **区分度。** 任意两族的「检测手段」不能逐字相同；相同 ⇒ 应合并。
3. **非恒真。** 每族的检测必须能说出「什么输入下它会红」。答不出 ⇒ 它是 F3 本身。
4. **失效条件（本文件的到期日）。** 出现以下任一，本归纳必须重写：
   - 有一条记忆**无法**归入任何一族（⇒ 族不全）；
   - 有一族的检测在**健康对象**上也触发（⇒ 零区分度，按 [C16 类] 作废）；
   - 有一族出现了**在被消费的自动通路上**的完整防御（⇒ 它从「失效模式」降级为「已解决问题」，应从本表移出）。

---

## 6. 论文里怎么用（一句话）

> **D1–D4 描述结论如何超出证据；F1–F13 描述机器如何生产这种结论而不被任何检查发现。前者是静态缺陷分类，后者是可失败机制的清单。**

论文最强的单句候选：

> **在一个长期 LLM 生命周期项目里，失败模式比成功更能被形式化——因为成功的判据会被优化，而失败的形态会稳定复现；260 条真实事故可以压到 13 个机制上，其中 5 个机制至今没有任何在自动通路上的防御。**

---

## 附录 A：260 条记忆 → 主族（逐条，可复跑）

格式：`族<TAB>记忆 slug`（`work-style-` 前缀省略）。分配判据是 §2 的族定义；一条记忆只给一个**主族**，跨族关系写在正文。

```
F5	a-rule-not-on-a-path-is-not-a-rule
F2	a-switch-is-an-after-the-fact-choice
F2	agreement-stat-needs-base-rate
F11	alarm-inside-writer
F11	alarm-must-not-take-the-watcher-with-it
F3	all-gates-green-is-not-the-premise
F6	anchor-round-line-time-token
F13	answer-the-asked-list
F13	api-quiet-hours-beijing
F6	append-forked-by-cwd-drift
F7	append-only-doc-check-later-superseder
F8	arg-is-not-the-write-set
F13	ask-deepseek-is-action-triggered
F1	assign-line-is-not-the-fold-line
F10	attribution-needs-the-owner-file
F10	authority-is-the-fed-full-round-not-the-latest
F1	authority-source-bypassed
F10	authorization-must-live-in-the-cell
F7	baseline-snapshot-timing
F2	baseline-with-retries-is-not-same-budget
F5	brief-template-must-be-used
F2	caliber-vs-consumer-domain
F13	candidate-face-needs-three-gates
F3	cant-tell-is-a-silent-failure
F6	cell-split-redefines-status-column
F13	check-memory-before-writing-instructions
F7	citation-needs-symbol-not-line
F3	claim-of-verification-must-be-run
F8	closure-claim-scope-vs-sites
F5	collect-without-consume
F2	column-identity-needs-the-header
F13	commit-gate-ladder
F8	completeness-claim-must-be-verified
F1	composite-quantity-is-not-its-part
F7	constant-evidence-cannot-decide-the-change
F2	constant-needs-its-own-label-line
F13	consult-existing-tools-first
F5	correction-must-land-in-next-message
F5	correction-sibling-in-same-artifact
F8	count-claims
F2	count-gate-vs-test-gate
F3	counting-guard-must-assert-its-floor
F8	coverage-by-count
F12	criterion-must-be-zero-on-controls
F2	criterion-scope-from-modifier
F1	crossfile-defect-claim-needs-string-check
F11	decide-vs-act-must-see-the-same-object
F7	decided-but-still-flagged-pending
F7	decided-verdict-as-discovery
F13	decision-update-process
F8	declaration-scope-is-its-author
F13	deep-divergent-innovative
F2	defect-claim-needs-scope-and-contract
F3	defined-identity-cannot-be-a-guard
F13	diagnosis-needs-a-done-criterion
F1	diff-then-classify
F2	difficulty-is-not-complexity
F11	done-marker-only-for-terminal-jobs
F10	dump-object-leaks-credentials
F5	edited-is-not-loaded
F4	empty-conflates-two-mechanisms
F4	empty-group-is-not-a-tie
F2	endpoint-formula-lives-with-its-producer
F1	env-claims-need-env-crosscheck
F1	equivalence-is-measured-not-diffed
F1	exact-match-lens-can-be-blind
F10	existence-is-not-design
F6	exit-code-needs-a-complete-run
F1	explain-anomaly-mechanism-not-phenomenon
F2	explanation-field-is-not-the-verdict-field
F13	external-research-source-classes
F12	extractor-reads-the-prompts-own-rules
F8	extrapolate-by-composition-not-mean
F10	facts-fed-to-outsider-need-selfcheck
F1	failed-may-be-my-instrument
F8	failure-scope-must-match-the-arm
F3	fed-target-must-isolate-the-assertion
F3	feed-test-syntax-error-masquerades-as-red
F4	field-may-exist-in-another-form
F13	finish-then-read-user
F9	fix-class-then-regrep
F9	fix-must-move-something
F5	fix-not-refreshed-the-artifact
F9	fixing-test-can-hide-defect
F2	flip-count-is-noise-net-diff-is-effect
F2	flip-needs-verdict-impact
F2	flip-same-caliber
F13	forward-looking
F13	free-pairing-by-appending-rows
F7	freeze-the-file-shards-read
F2	gate-count-needs-its-unit
F3	gate-must-dump-its-evidence-before-stopping
F3	gauge-gate-is-not-a-verdict-gate
F5	generator-must-not-match-its-own-glob
F6	git-commit-backtick-mangling
F11	git-write-isolation
F6	glob-moves-others-files
F13	global-switch-first
F5	goal-stop-hook-not-file-based
F10	grep-by-keyname-prints-the-value
F6	grep-dot-is-bytes-not-chars
F4	grep-hit-is-not-verdict-alive
F4	grep-hit-may-be-a-comment
F8	grep-three-positions
F4	grep-tool-skips-gitignored-paths
F9	guard-deletion-needs-reachability
F9	guard-exemption-needs-rerun
F3	guard-face-vs-guarded-class
F3	guard-must-fail-on-known-bad
F3	guard-satisfied-by-the-claim-itself
F3	guard-shape-default-deny
F3	guard-wrong-missing-value
F3	gold-must-intersect-tool-domain
F9	half-closed-gate-has-no-symptom
F9	half-fix-claim-needs-a-possibility-test
F7	handoff-cost-must-stay-flat
F11	harness-bg-reap-use-detached
F2	id-space-collision
F2	identifier-name-is-not-its-scope
F11	idle-gate-is-not-a-mutex
F5	ignored-is-not-persisted
F5	index-b-regenerated-from-a
F1	instrument-calibration-first
F6	intermediary-eats-signal
F2	interval-verdict-is-per-endpoint
F8	itick-nine-errors
F1	json-valid-is-not-json-loads
F11	killing-wigolo-browsers-breaks-its-mcp
F7	label-field-cannot-date-the-event
F8	ledger-fullseries-recon
F5	lesson-must-be-global
F6	lexical-editor-needs-fill
F4	list-domain-files-before-grep
F4	list-memory-names-before-trusting-grep
F11	liveness-by-cmdline-substring-counts-bystanders
F11	lock-lease-must-renew-during-long-op
F4	log-is-not-result
F11	long-txn-across-io-starves-writers
F4	lookup-miss-masquerades-as-false
F1	loss-equal-is-not-grad-equal
F1	matcher-echo-is-not-the-emitted-value
F2	mc-floor-vs-threshold
F1	mechanism-must-be-measured
F8	mechanism-self-service
F5	memory-tier-b-long-hooks
F5	move-file-ask-who-writes-it
F10	my-own-doc-is-also-a-transcript
F4	name-level-census-is-not-object-level
F1	negative-control-must-live-in-the-guards-axis
F8	net-positive-hides-per-item-regressions
F6	never-edit-running-script
F9	new-column-in-criterion-blinds-fixtures
F13	no-overfalsification
F9	no-regression-must-be-measured-old-vs-new
F6	no-tail-cleanup-in-long-commands
F13	no-task-dropping
F13	nod-items-need-copyable-sentence
F2	noise-band-must-name-its-factor
F3	noop-must-prove-nontrivial
F2	normalize-by-work-before-comparing-cost
F8	obligation-claimed-by-two-rows
F13	obvious-vs-must-ask
F3	one-sided-assertion-blind-to-loosening
F5	onetime-asset-vs-daily-writer
F4	ood-slot-fills-from-memory
F2	optional-arg-with-default-is-not-required
F12	orthogonal-lenses-intersect
F12	outcome-defined-subgroups-are-circular
F5	outside-git-index-needs-backup-before-every-write
F11	parallel-agent-file-ownership
F11	parallel-means-table
F11	parallel-sessions-share-worktree
F12	passed-is-not-answered
F1	patch-the-tested-object
F10	permission-boundary-vs-r3
F12	phrasing-variants-are-not-independent
F11	pid-lock-survives-reboot-as-false-busy
F1	plausible-mechanism-must-be-quantified
F7	point-in-time-vs-state
F6	powershell-ascii-and-msys-pathconv
F8	premature-termination
F1	probe-interpreter-is-not-the-wired-interpreter
F1	probe-must-use-the-objects-own-builder
F1	probe-shared-tempfile-and-self-match
F6	python-stdin-heredoc-hangs
F4	quantified-negative-rots
F1	quantized-baseline-detects-corruption
F10	quote-the-criterion-not-your-summary
F1	rc-must-name-the-interpreter
F13	read-artifact-own-rules
F7	reconcile-prior-audit-verdicts
F2	reference-must-carry-its-condition
F9	removal-needs-dependents-census
F6	rename-moves-key-not-value
F6	report-block-needs-its-section-header
F5	requirement-in-doc-is-not-implemented
F12	resolvable-is-not-member
F1	reverify-must-not-trigger-the-ban
F13	review-output-must-be-a-field
F6	roundtrip-label-writeback
F11	runaway-child-blocks-own-measurement
F10	salvage-must-scan-credentials
F2	same-fraction-different-aggregation
F12	same-id-is-not-same-prompt
F4	same-name-file-two-copies
F2	same-shape-two-calibers-both-correct
F12	saturated-reference-makes-verdict-one-sided
F1	scope-resolution-must-use-ast
F12	second-channel-must-change-the-confounder
F10	secret-scan-brief
F2	select-star-positional-coupling
F9	self-proof-must-not-touch-prod
F3	selfcheck-zero-findings-is-not-clean
F11	selfheal-needs-target
F1	set-superset-is-not-file-prefix
F6	shell-mangling-leaves-artifacts
F8	short-sample-rate-extrapolation
F1	sidecar-hash-must-hash-the-bytes-on-disk
F2	sign-convention-is-per-column
F8	silent-drop-confident-total
F13	skill-usage-and-session-recovery
F1	smoke-test-must-verify-values
F6	status-cell-natural-language
F2	status-glyph-one-meaning
F7	status-vs-body-desync
F10	subagent-citation-format
F12	subgroup-by-symptom-makes-falsifier-fire
F3	subset-filter-makes-check-tautological
F4	substring-match-matches-the-container
F4	table-stop-may-be-observation-face
F11	taskstop-leaves-the-python-child-alive
F4	term-before-claim
F3	three-valued-needs-is-true
F2	threshold-calibrated-at-one-n
F2	threshold-needs-its-comparison-basis
F5	tier-not-delete
F7	timestamp-each-subtask
F4	tool-layer-degradation-not-absence
F1	tool-synthesis-invents-specifics
F8	top-row-is-not-the-only-cause
F2	total-already-includes-the-factor
F10	transcript-human-vs-agent-messages
F3	trimming-failures-kills-the-gate
F13	trust-the-number-dont-rescan
F2	twin-table-needs-its-own-caliber
F2	two-denominators-both-correct
F6	two-guards-caught-me-module-scope-and-cell-split
F12	undersampling-needs-a-competitor
F2	unit-choice-decides-the-verdict
F3	vacuous-criterion-census
F11	venv-python-trampoline-two-pids
F10	verbatim-user-turn-must-be-locatable
F8	verdict-line-collapses-buckets
F8	verdict-needs-object-grep-first
F6	verify-script-mechanics
F4	verify-source-liveness
F9	widening-a-filter-needs-blast-radius
F5	wired-but-never-seen
F5	writing-a-doc-bypasses-the-mechanism
F4	zero-four-kinds
```
