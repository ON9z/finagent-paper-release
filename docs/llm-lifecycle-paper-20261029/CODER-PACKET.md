# CODER-PACKET — 独立第二编码者盲包

> 目的：对一组行为准则条目做**独立**的族归类，用来检验作者的单人归类是否可复现。
> ⚠ 你拿到的是一份**盲包**。包里只有三样：族定义、40 个文件名、答案模板。
> ⛔ 包里**没有**作者的任何归类结果，也**没有**每族有多少条。

---

## 0. 盲法声明（先读，再动手）

1. ⛔ **不要打开**同目录下的 `FAILURE-MODES.md`、`CROSS-D1D4-F1F13.md`，也不要打开 `FAILURE-MODES.md` 的「附录 A」。它们含作者的逐条归类，打开即失盲。
2. ⛔ 不要向作者询问某条属于哪一族；不要看 git 历史、聊天记录或任何汇总表。
3. 只读：**本文件** + 下面列出的 **40 个记忆文件**。
4. 如果你不小心看到了作者归类：在答案表顶部写 `BLINDING BROKEN: <what you saw>`，本轮作废。
5. 你的产出只用于一致性统计，不用于改作者的原表；⛔ 不要修改任何记忆文件。

---

## 1. 任务

对下面 40 个文件，逐个读完，给每条选**一个主族**。

- 族号取自 F1–F13 的定义（§2）。
- 若一条同时明显属于两族：写 `M:Fx+Fy`，并指定哪个是主族。
- 若一条无法归入任何一族：写 `U`。⚠ `U` 是**有效答案**，不是失败——它正是我们要找的「族不全」信号。
- 每条都要写一句**判别理由**（≤30 字），说明你依据的是哪个触发条件。
- 每条标置信度：`高` / `中` / `低`。
- 「拿不准」栏：`Y` 或 `N`。

⛔ 不要为了用完 13 个族而硬分。允许某些族一条都没有。

---

## 2. 族定义（F1–F13）

> 每族三栏：**症状 / 触发条件 / 判别要点**。
> ⛔ 本节不含任何已归族条目的示例，也不含族内计数。

### F1 量具自欺

- **症状**：判据、探针、基线或解释器本身失效或测错了对象，但输出的读数格式完全正常。
- **触发条件**：探针不是被评对象的原装构造器；探针与被测对象跑在不同环境/解释器；负控建在了不是判据读取的那个坐标上；用代理量（长度、日志、内存字符串、设计值）代表目标量；工具的综合/answer 模式替人补全了具体细节。
- **判别要点**：与 F4 的分界——F1 **有一个值**，只是这个值测错了对象或尺子坏了；F4 是**没有值**，空被当成结论。与 F9 的分界——F1 的坏尺不是修出来的。

### F2 口径漂移

- **症状**：同一个词在两套分母、单位、聚合或定义下被当成一个东西；两个数都算对了。
- **触发条件**：换聚合单位（题/簇/文件）；同名分数来自不同聚合（单次/多 seed 多数票）；阈值按一个 n 标定后套到另一个 n；列的身份由位置而非表头决定；符号约定逐列不同；事后加一个可选开关来换口径。
- **判别要点**：与 F8 的分界——F2 的每个数都覆盖了它该覆盖的对象，只是两把尺不同；F8 是对象本身漏了。与 F12 的分界——F2 不需要循环，纯粹是两把尺。

### F3 空满足闸

- **症状**：检查确实跑了、确实返回通过，但它在没有任何真实工作时也通过，或它通过的原因正是它要拦的那句话。
- **触发条件**：闸的出口能被被拦的断言自身满足；负控的扰动没有动过任何别的量；判据是定义出来的恒等式；只断言「假阳性=0」；把「判不了」折进绿灯；数出来的闸没有下界；**恒假题**（可接受取值与工具声明的取值域交集为空）。
- **判别要点**：与 F5 的分界——F3 的机制**在通路上**但没牙；F5 的机制**不在通路上**。与 F12 的分界——F3 是判据被自己满足，F12 是证据被结论筛选。

### F4 缺席伪装

- **症状**：查不到、结果为空、调用失败，被读成「不存在 / 没有 / 不成立」。
- **触发条件**：类型不匹配的键；搜索工具默认跳过被忽略目录；正则按字节而非字符匹配；按文件名枚举对象；工具层降级被兜底默认值伪装；合法空载荷与失败空载荷共用一个码；把日志（被过滤后的观测面）当生产者。
- **判别要点**：与 F1 的分界——F1 有值但错，F4 没值却下了结论。与 F8 的分界——F4 是「空」被误读，F8 是「有，但漏了一部分」。

### F5 接线未生效

- **症状**：机制、脚本、文档、产物都存在甚至跑过，但它不在**被消费**的通路上，或者产物没有被重新生成。
- **触发条件**：规则只写在文档/记忆里；脚本改了但产物没重跑；正在跑的进程用的是旧文件；生成物落在它自己扫描的命名空间里；被忽略的产物被静默删除；一次性回补被日更写者吃掉；订正写在 addendum 而消费者读原值。
- **判别要点**：与 F3 的分界——F5 是**没接上**，F3 是**接上了但松**。与 F7 的分界——F5 是空间上的未被消费，F7 是时间上的已过期。

### F6 中间层改写

- **症状**：管道、编码、路径、shell、编辑器、表格分栏在传递中静默改写或吞掉了信号与文本。
- **触发条件**：反引号被命令替换；无引号的 heredoc；`timeout`/`| head` 杀掉生产者；路径被环境层改写；控制台编码解码错位；内容里的分隔符重新分栏；编辑正在运行的脚本；中间步骤重置了索引。
- **判别要点**：与 F1 的分界——F6 的错发生在**传递过程中**，量具本身可能没坏。与 F4 的分界——F6 也会导致空，但根因在传递层，不在查询层。

### F7 时点当状态

- **症状**：一次测量的瞬时值被写成不变的状态；或者用「变化前后读数相同」的证据去判这次变化。
- **触发条件**：「刚做完」时量的数被写成状态量；基线快照晚于第一次测量；用标签字段判事件时间；引用 append-only 文档的旧节而不读更晚的节；账本写「待裁」但裁决已实现；用不变量论证一次变化。
- **判别要点**：与 F5 的分界——F5 是产物没更新，F7 是产物更新了但被当成永久状态。与 F8 的分界——F7 是时间维，F8 是空间维。

### F8 完整性幻觉

- **症状**：在「我想到的维度」上穷举，丢掉不匹配的，然后报一个自信的全集或总数。
- **触发条件**：「所有/完整/全集」没有被验证；抽样就宣布收口；净额为正掩盖逐项回归；合成判决行折叠了中间桶；最大的那一行被当唯一成因；短样本按速率外推；同一条义务被两个格子各记一次；回复只按「我刚做的」组织。
- **判别要点**：与 F2 的分界——F8 是**漏了对象**，F2 是对象全但**口径不同**。与 F12 的分界——F8 的缺口是无意的，F12 的筛选是循环的。

### F9 修复即新缺陷

- **症状**：修复动作本身制造了下一条缺陷，且新缺陷通常落在修复动作的盲侧。
- **触发条件**：修一类标记只改了第一处；把失败测试改绿而它抓到的是生产缺陷；修了一个当前数据上无任何可观测变化的点；放宽过滤器没量爆炸半径；闸加了能覆盖被拦断言的豁免出口；删守卫/删代码前没量谁在靠它活；判据加一列让喂它的夹具从红变成判不了；只关上游或只关下游。
- **判别要点**：与 F5 的分界——F9 是修复后**新路径**不可达，F5 是**原本**就没接。与 F3 的分界——F9 是修复**引入**的真空，F3 是**原本**就真空。

### F10 归因与授权

- **症状**：「谁做的 / 谁说的 / 哪一轮算数 / 有没有授权」从错误的载体读出。
- **触发条件**：转述「谁做了什么」不查那个主体自己的产出；授权只写在审计/汇总里而不在被授权那一行自己的格内；把 agent 的报告/回调当成人说的；压缩摘要把作者自己的设计写成用户指令；把代码库的偶然沉积当成有意设计；整对象打印配置导致凭据落盘；用轮次号最大的一轮当权威。
- **判别要点**：与 F2 的分界——F10 错在**主体**，F2 错在**口径**。与 F12 的分界——F10 不需要循环，只要求归属错。

### F11 并发与生命周期

- **症状**：判活、加锁、回收在时间维度上错了：把观察当互斥、心跳只在不忙时续、孤儿进程当存活、包装器死了当任务停了。
- **触发条件**：「空闲」是观察量具却被当互斥；单实例锁只存裸 pid 导致重启后误判忙；心跳只在任务之间续；按命令行子串判活数到孤儿/旁观者；停止只杀包装器不杀子进程；哨兵报警后自己退出；完成标记短路用在周期性任务上；按文件域划片当并行隔离。
- **判别要点**：与 F7 的分界——F7 是**读数过期**，F11 是**生命周期状态机错**。与 F5 的分界——F11 的机制可能在通路上，但它对状态的判断错了。

### F12 循环证据

- **症状**：用来证明 X 的理由，部分或全部由 X 定义、产出或筛选。
- **触发条件**：用结果划分子域再用同一批结果检验；按症状分组让预注册判据假成立；同一槽位的多种措辞当多个独立样本；参照臂饱和；判据对全体都成立；同 id 当同题面；「全部落到某行」只证可解析不证属于；提取器读到了题面自己挂着的规则块。
- **判别要点**：与 F3 的分界——F12 是**证据被结论污染**，F3 是**判据被自己满足**。与 F2 的分界——F12 的子域筛选发生在测量之前，F2 的口径差异发生在聚合之时。

### F13 流程与协作

- **症状**：注意力、裁决带宽、接手指针的分配错误：该问的没问、不该报的报了、改完没落到下一句、任务被悄悄丢掉。
- **触发条件**：把显然题当必答题上报；只按「我刚做的」组织回复而不按被问的清单；插话时先看新话而把在跑的活忘了；每轮收口不扫挂起项；接手指针随轮次增长；决策类更新跳过固定流程；只给诊断不给做完判据。
- **判别要点**：与 F8 的分界——F13 影响**哪条结论会被写**，F8 影响**结论覆盖多少对象**。与 F10 的分界——F13 是**分配**问题，F10 是**归属**问题。

---

## 3. 抽样（可复现）

- **抽样框（权威 = 冻结名单）**：`SAMPLING-FRAME-FROZEN.json`（同目录）。抽样时刻的 **260 个文件名**逐条固化在那份文件里。
  - `count = 260` · `sha256 = 0f48a6c50de473aa330e386e026cfc823557e85cea1ede6a3dd1471b7c78a7ed`
  - hash 规则写在文件自己的 `hash_rule` 字段里：对**名单的 260 个名字**按 `\n` 连接后取 sha256，⛔ **不是**对这个 JSON 文件自身的字节取哈希。
- **随机种子**：`20261030`
- **复现判据（唯一）**：`SAMPLING-FRAME-FROZEN.json` 的 `count` 与 `sha256` 逐位不变，且用它按种子抽 40 得到下面这份名单。
- **复现命令（原样跑过 ≥2 次，两次输出相同）**：

```bash
python -X utf8 - <<'PY'
import json, random, hashlib
d = json.load(open('SAMPLING-FRAME-FROZEN.json', encoding='utf-8'))
print("count", d['count'])
print("sha256", hashlib.sha256("\n".join(d['files']).encode('utf-8')).hexdigest())
for i, n in enumerate(sorted(random.Random(20261030).sample(d['files'], 40)), 1):
    print(f"{i:02d}\t{n}")
PY
# 预期：count 260 / sha256 0f48a6c5…（与 d['sha256'] 逐位相同），且 40 个名字与本文件下面那张表逐条相同
```

> ⛔ **不再**用「重跑 glob 再比 sha256」当复现判据。那是一条**活框**：目录每写进一条新的 `work-style-*.md` 就变一次
> （2026-10-30 一晚漂了两次，260 → 261 → 262）。样本的有效性绑定的是**抽样时刻的那份名单**，⛔ 不是今天的目录。

### 3.1 框漂移：指针

框在抽样后漂过（260 → 261 → 262，均为**别的会话**写入的新记忆）。处置：框架已固化为 `SAMPLING-FRAME-FROZEN.json`，
复现判据改为该文件的 `sha256` 与 `count`（命令见 §3）。**⛔ 不重抽**（重抽会作废两份盲编码）；下面的 40 个文件名**不变、仍有效**。
历史读数（仅作记录，⛔ 不是现行判据）：2026-10-30 21:19 现场 glob = **261** / `b626b092…`；21:30 现场 glob = **262** / `e566fd12…`（多出的两个是 `work-style-purpose-authorization-needs-finite-candidates.md` 与 `work-style-intercoder-agreement-is-reliability-not-validity.md`）。

### 40 个文件（只给文件名，内容请自己读）

```
01  work-style-anchor-round-line-time-token.md
02  work-style-attribution-needs-the-owner-file.md
03  work-style-baseline-with-retries-is-not-same-budget.md
04  work-style-caliber-vs-consumer-domain.md
05  work-style-cant-tell-is-a-silent-failure.md
06  work-style-commit-gate-ladder.md
07  work-style-consult-existing-tools-first.md
08  work-style-correction-must-land-in-next-message.md
09  work-style-counting-guard-must-assert-its-floor.md
10  work-style-decided-but-still-flagged-pending.md
11  work-style-empty-group-is-not-a-tie.md
12  work-style-explanation-field-is-not-the-verdict-field.md
13  work-style-extrapolate-by-composition-not-mean.md
14  work-style-facts-fed-to-outsider-need-selfcheck.md
15  work-style-feed-test-syntax-error-masquerades-as-red.md
16  work-style-fix-not-refreshed-the-artifact.md
17  work-style-flip-same-caliber.md
18  work-style-freeze-the-file-shards-read.md
19  work-style-grep-by-keyname-prints-the-value.md
20  work-style-grep-tool-skips-gitignored-paths.md
21  work-style-guard-deletion-needs-reachability.md
22  work-style-guard-wrong-missing-value.md
23  work-style-intermediary-eats-signal.md
24  work-style-json-valid-is-not-json-loads.md
25  work-style-liveness-by-cmdline-substring-counts-bystanders.md
26  work-style-lookup-miss-masquerades-as-false.md
27  work-style-noise-band-must-name-its-factor.md
28  work-style-one-sided-assertion-blind-to-loosening.md
29  work-style-outside-git-index-needs-backup-before-every-write.md
30  work-style-parallel-means-table.md
31  work-style-passed-is-not-answered.md
32  work-style-phrasing-variants-are-not-independent.md
33  work-style-read-artifact-own-rules.md
34  work-style-review-output-must-be-a-field.md
35  work-style-select-star-positional-coupling.md
36  work-style-subagent-citation-format.md
37  work-style-tier-not-delete.md
38  work-style-unit-choice-decides-the-verdict.md
39  work-style-verbatim-user-turn-must-be-locatable.md
40  work-style-zero-four-kinds.md
```

⚠ 这 40 个文件名是按字母序排的，**不是按族排的**；顺序不含任何归类信息。

---

## 4. 答案表模板

把下面复制到新文件 `CODER-ANSWERS.md`，逐行填。**一行一个文件，不多不少 40 行。**

```markdown
# CODER-ANSWERS

BLINDING: clean            # 若失盲，写 BLINDING BROKEN: <你看到了什么>
CODER: <你的名字/ID>
DATE: <YYYY-MM-DD>

| # | file | family | reason (<=30字) | confidence | unsure |
|---:|---|---|---|---|---|
| 01 | work-style-anchor-round-line-time-token.md |  |  |  |  |
| 02 | work-style-attribution-needs-the-owner-file.md |  |  |  |  |
| 03 | work-style-baseline-with-retries-is-not-same-budget.md |  |  |  |  |
| 04 | work-style-caliber-vs-consumer-domain.md |  |  |  |  |
| 05 | work-style-cant-tell-is-a-silent-failure.md |  |  |  |  |
| 06 | work-style-commit-gate-ladder.md |  |  |  |  |
| 07 | work-style-consult-existing-tools-first.md |  |  |  |  |
| 08 | work-style-correction-must-land-in-next-message.md |  |  |  |  |
| 09 | work-style-counting-guard-must-assert-its-floor.md |  |  |  |  |
| 10 | work-style-decided-but-still-flagged-pending.md |  |  |  |  |
| 11 | work-style-empty-group-is-not-a-tie.md |  |  |  |  |
| 12 | work-style-explanation-field-is-not-the-verdict-field.md |  |  |  |  |
| 13 | work-style-extrapolate-by-composition-not-mean.md |  |  |  |  |
| 14 | work-style-facts-fed-to-outsider-need-selfcheck.md |  |  |  |  |
| 15 | work-style-feed-test-syntax-error-masquerades-as-red.md |  |  |  |  |
| 16 | work-style-fix-not-refreshed-the-artifact.md |  |  |  |  |
| 17 | work-style-flip-same-caliber.md |  |  |  |  |
| 18 | work-style-freeze-the-file-shards-read.md |  |  |  |  |
| 19 | work-style-grep-by-keyname-prints-the-value.md |  |  |  |  |
| 20 | work-style-grep-tool-skips-gitignored-paths.md |  |  |  |  |
| 21 | work-style-guard-deletion-needs-reachability.md |  |  |  |  |
| 22 | work-style-guard-wrong-missing-value.md |  |  |  |  |
| 23 | work-style-intermediary-eats-signal.md |  |  |  |  |
| 24 | work-style-json-valid-is-not-json-loads.md |  |  |  |  |
| 25 | work-style-liveness-by-cmdline-substring-counts-bystanders.md |  |  |  |  |
| 26 | work-style-lookup-miss-masquerades-as-false.md |  |  |  |  |
| 27 | work-style-noise-band-must-name-its-factor.md |  |  |  |  |
| 28 | work-style-one-sided-assertion-blind-to-loosening.md |  |  |  |  |
| 29 | work-style-outside-git-index-needs-backup-before-every-write.md |  |  |  |  |
| 30 | work-style-parallel-means-table.md |  |  |  |  |
| 31 | work-style-passed-is-not-answered.md |  |  |  |  |
| 32 | work-style-phrasing-variants-are-not-independent.md |  |  |  |  |
| 33 | work-style-read-artifact-own-rules.md |  |  |  |  |
| 34 | work-style-review-output-must-be-a-field.md |  |  |  |  |
| 35 | work-style-select-star-positional-coupling.md |  |  |  |  |
| 36 | work-style-subagent-citation-format.md |  |  |  |  |
| 37 | work-style-tier-not-delete.md |  |  |  |  |
| 38 | work-style-unit-choice-decides-the-verdict.md |  |  |  |  |
| 39  | work-style-verbatim-user-turn-must-be-locatable.md |  |  |  |  |
| 40 | work-style-zero-four-kinds.md |  |  |  |  |

## 备注（可选）
- 哪些条目你觉得族定义接不住（U）？为什么？
- 哪些两族边界最模糊？
```

### 填写规则

- `family`：`F1`…`F13`，或 `U`，或 `M:Fx+Fy`。
- `reason`：一句话，指出你用了哪条**触发条件**；不要复述条目全文。
- `confidence`：`高` / `中` / `低`。
- `unsure`：`Y` / `N`。`Y` 的条目会在分析时单独列出，不参与主一致性统计。

### 交付

- 只交 `CODER-ANSWERS.md`。
- ⛔ 不要交任何对族定义的修改建议（放在「备注」里即可）。
- ⛔ 不要读作者的其他文件；不要与作者讨论。

---

## 5. 这份包自己怎么被检查（给主控，不给编码者）

1. **盲法完整性**：包内不得出现任何 `work-style-*` 之外的条目内容、任何族内计数、任何作者的族分配。
   ```
   grep -c "F[0-9]\+.*[0-9]\+ *条" CODER-PACKET.md   # 预期 0（无族内计数）
   grep -c "附录 A" CODER-PACKET.md                  # 预期 2：§0 禁用行 + 本检查行自身；多于 2 ⇒ 有分配被抄进包里
   ```
2. **样本可复现**：重跑 §3 的命令，sha256 与 40 个文件名必须逐字相同。
3. **答案表可聚合**：40 行、每行 family ∈ {F1..F13, U, M:Fx+Fy}；不满足 ⇒ 退回重填，⛔ 不替编码者猜。
