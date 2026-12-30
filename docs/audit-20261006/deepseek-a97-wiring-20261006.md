# DeepSeek 咨询（2026-10-06）：账本 `A97` 乙 —— 哨兵补「历史污染」维度 + 给两支量具接线

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含绝对路径/真实标识符）。
> ⚠ 触发：本仓明规「我自己定的实现形状，动手前先问」。
> ⚠ 由来：账本 `A97` 状态格末句逐字「真正要动的仍是 ③（哨兵是否补「历史污染」维度 = `D10′`）」；
>   用户 2026-10-06 点名选 **乙 = 连「接线」一起做**（= 机制冻结的解冻触发①「人类明确指令」）。
> ⚠ 喂给它的事实**逐条自核过**（见脚本 docstring 的「先量后问」）。

## 我的提问（全文）

> 你是资深 Python 数据工程 + 测试基础设施工程师。请给**实现形状**的裁决与理由。
> 先复述你从我给的事实里读到的约束，再回答。允许说「不该做 / 只做一半」。
> 
> ## 背景（Windows 单机量化系统；一个每日流水线 + 一个提交钩子；多人共用同一棵工作树）
> 
> ### 本项目的硬纪律（请把答案落在这个框架里）
> 
> 1.「**一条存在但不在任何自动通路上的断言 = 不存在**」。
> 2.「守卫必须拿**已知坏样本**喂一遍，证明它**会红**」；且要区分「它跑了」与「它真的出现在被消费的输出里」。
> 3.「**昂贵检查用分层抽样 + 轮转**」（外部请求昂贵 ⇒ 不宜全量）。
> 4.「**代理量当锚点会双向错**」—— 用某个量 X 判「另一件事 Y 发生了没有」之前，必须问 X 在 Y 的**两个方向**上是否都对。
> 5.「**照你看见过的那一次失败造的守卫，只在那个方向上有效**」—— 必须回答「X 是我【见过】的那一种，还是我【定义】的那一类？」
> 6. 有**机制冻结**纪律：改机制需要触发条件，且**修完自动回冻**；⛔ 不新增闸。
> 
> ### 已实测的事实（都是我亲手读源码/跑命令得到，不是推测）
> 
> **A. 一个「单位哨兵」**
> - 它是一个流水线方法 `_check_zzshare_crosscheck(target_date)`：对**当天**的若干只 canary，
>   **逐只向外部行情源发一次请求**，比对本地表的 `close`（偏差 >2% 报警）与 `volume`
>   （比值 >2x 或 <0.5x 报警）。**log-only**：只写 critical 日志，**不修数据、不抛异常**。
> - 全仓**只有一个调用点**，传的就是 `target_date` ⇒ **每次运行只看一个日期**。
> - canary 选取 = 5 个**固定锚点** + 4 个板块前缀各轮换 8 只（池子运行时从本地表按成交额现取）
>   ⇒ 最多约 37 只/天；**取不到池子就退化成只有锚点**（有意为之：⛔ 哨兵不许把流水线带崩）。
> - 它有一支**测试**（专测「分层轮换 + 同一日期可复现」），⚠ 但它**不测**「历史是否被看见」。
> - ⚠ 仓库里有一条审计残留逐字记着它的形状缺陷：「哨兵自身**只覆盖 5 只 canary × 单日**」。
> 
> **B. 两支「量具」（都是已存在的测试文件，当前都跑绿）**
> - 量具甲：**纯函数**的回归锁（不连库），22 个用例通过。
> - 量具乙：连生产库（**只读**）报一个「口径分布」，2 个用例通过；
>   ⚠ **库读不到时它 `skip`**（⚠ `skip` 不算通过）。
> - 它们量的是一个纯函数：**生产源码里对它的调用点 = 0**（只有定义与注释）。
> 
> **C. 自动通路现状**
> - 仓库**只有一条**自动化通路：`pre-commit` 钩子。它**逐字点名 10 个测试文件 + 3 个单文件**
>   —— ⚠ 其中**零**与 A/B 相关。**无 CI、无 pre-push、编辑器/设置里零 pytest**。
> - ⇒ **这两支测试今天在任何一次提交时都不会跑。**
> - ⚠ 该钩子是 **FATAL**（失败即阻止提交），且它**会读仓库之外的文件**。
> - ⚠ 仓库**多人/多会话共用同一棵工作树**，这道钩子**对每个人都生效**。
> 
> **D. 数据面**
> - 被哨兵比对的那张表有 `close` / `volume` / `amount` 三列（⚠ 「`amount` 与 `volume` 是否
>   同量纲/同缩放」我**没有核**）。
> - 历史污染的实际案例是「**volume 被整体 ×100**」（一个 fallback 源的单位 bug），
>   而现有哨兵因为只看当天，**看不到它发生过的那些历史日期**。
> 
> ### ⚠ 我已知的、与本次决定相关的风险陈述（请据此评判）
> 
> - 这两支量具所量的是**另一张表**（口径混存），与 A 的哨兵（单位错值）**不是同一件事**；
>   用户把两者一起批了（「连『接线』一起做」），但**我在问的是它们各自该不该做、怎么做**。
> - 新增的门会**在历史上立刻变红**（因为存量污染已经存在），而**不是**等下一次新事故。
> - 本项目有纪律：「**修一个长期存在的故障，会移除一条依赖这个故障的隐性路径**」。
> - 本项目有纪律：「**半个修复比没有修复更误导**」。
> 
> ## 请你回答（逐条，给理由，允许说「不该做 / 只做一半」）
> 
> **Q1（A 的落点）**：给哨兵补「历史污染」这个维度，有两条**形状完全不同**的路——
>   （i）**本地结构判据**：不连外部源、只用表内几列做**自洽**检查（例如用「成交额 ÷ 成交量 =
>      隐含均价」横向比邻域/自身历史），**便宜 ⇒ 可对全历史穷举**；
>   （ii）**外部源抽样重放**：对**历史**日期也抽 canary 向外部源核对，**昂贵 ⇒ 只能抽样**。
>   在纪律 3、4、5 下，选哪条？若两条都要，**各自负责哪一半**、**谁在什么频率上跑**？
>   ⚠ 特别注意：路线 (i) 用的就是纪律 4 说的**代理量** —— 请给出它的**双向**证伪条件
>   （它在什么输入下会**漏报**、在什么输入下会**误报**）。
> 
> **Q2（A 的失败语义）**：现有哨兵是 log-only、且**永不抛**。加上历史维度后，一次扫描会面对
>   **已经存在**的存量污染（即：它一上线就会立刻报警，而不是等新事故）。请说清：
>   它应该**报几次**（每行一次？每次运行一次？汇总一行？）、**报给谁看**、
>   以及**如何避免「永远亮着的红灯」**（即告警疲劳 / 变成没人看的常数）。
> 
> **Q3（B 的落点）**：两支量具该接哪条通路？请**分别**给出结论并说明理由：
>   · 量具甲（纯函数、毫秒级、不连库）——
>   · 量具乙（连生产库只读、库不可用时 `skip`）——
>   候选：(a) 提交钩子 (b) 夜间流水线 (c) 一个**只写字段的「测量」job**（把数写下来，让断言变成可聚合的字段）
>   (d) 别的。⚠ 请**显式**回答：把乙放进提交钩子，在「共用工作树 + 多会话 + 库可能没挂载」的环境里，
>   它的 `skip` 会不会把「**没跑**」伪装成「**通过**」（纪律 2）？如果是，怎么补？
> 
> **Q4（判据）**：这两件各自完成后，**「做完」长什么样**？请给**可复跑**的判据，且每条都要能
>   拿一个**已知坏样本**喂进去而**必须变红**（纪律 2）。特别地：给 (A) 的本地结构判据设计一个
>   **已知坏样本**（在什么输入下它必须红）。
> 
> **Q5（反对意见）**：如果你认为**其中一件（或两件）现在不该做**——例如 (B) 的「接线」在当前
>   环境里只会增加噪音或制造假绿——请**直接说**，并给出**可证伪的**判断依据。
> 
> **Q6（边界）**：请指出我在上面的「已实测的事实」里，**哪一条最可能是我自测错了**的。

### 结论（`content`）

先复述我从你给的事实里读到的约束：

- 环境是 Windows 单机量化系统：一条每日流水线 + 一个 `pre-commit` 钩子；多人/多会话共用同一棵工作树。
- 硬纪律：
  1. 断言不在自动通路上 = 不存在。
  2. 守卫必须用已知坏样本证明会红；还要区分“跑了”与“真的出现在被消费输出里”。
  3. 昂贵检查分层抽样 + 轮转。
  4. 代理量判另一件事前，必须检查代理量在正反两个方向是否都对。
  5. 只照见过的一次失败造守卫，只覆盖那个方向；必须说明是“见过的那一种”还是“定义的那一类”。
  6. 机制冻结：改机制要触发条件，修完回冻；不新增闸。
- A 哨兵：`_check_zzshare_crosscheck(target_date)`，只看当天，外部源逐 canary 请求，比 `close`/`volume`，log-only，不抛，不修数；唯一调用点传 `target_date`；每天最多约 37 只，池子取不到退化为锚点；有轮换测试，但不测历史可见性；审计残留已指出“只覆盖 5 只 canary × 单日”。
- B 量具：甲是纯函数回归锁，22 绿；乙连生产库只读报口径分布，2 绿，但库读不到 `skip`，`skip` 不算通过；二者量的纯函数在生产源码调用点 = 0，只有定义和注释。
- C 自动通路：当前只有 `pre-commit` 钩子逐字点名一组测试，且零与 A/B 相关；无 CI、无 pre-push、编辑器零 pytest。钩子是 FATAL，且读仓库外文件；共用工作树上对所有人生效。
- D 数据面：哨兵比对的表有 `close`/`volume`/`amount`；`amount` 与 `volume` 是否同量纲/同缩放未核；历史真实污染是 `volume` 被整体 ×100；现有哨兵只看当天，看不到历史污染。
- 关键风险：新增历史闸会一上线就因存量污染变红；修长期故障可能移除依赖它的隐性路径；“半个修复比没有修复更误导”。

---

## Q1：A 的历史维度，选哪条？

**结论：两条都要，但不能同层。**  
只做 (i) 会因代理量双向错而漏掉绝对单位错误；只做 (ii) 会因昂贵而看不见大部分历史。正确形状是：

- **(i) 本地结构判据：做全历史穷举扫描，负责“分诊/候选异常”。**
  - 用 `amount / volume` 得到隐含均价，与 `close`、同 symbol 历史、邻域 symbol 比。
  - 便宜，所以应穷举全历史。跑在**每日流水线**里，不跑 `pre-commit`。
  - 输出不是“确认单位 bug”，而是“内部比例制度断裂候选”。
  - 初次上线先做一次全历史 baseline，之后每日跑全历史；若实测表太大，再退化为按年份/月份分片轮转，但不能假装全历史已覆盖。

- **(ii) 外部源抽样重放：做抽样锚点，负责“绝对真值/校准”。**
  - 对历史日期抽 canary，向外部源核对 `close`/`volume`。
  - 昂贵，所以按纪律 3：分层抽样 + 轮转。
  - 跑在**每日流水线里的低频 job**，例如每周 1 次或每月多次；按年份、板块、源分层，canary 轮换。不是每次提交，不是每天全量。
  - 它专门补 (i) 的漏报：例如 `amount` 和 `volume` 同倍缩放时，(i) 可能完全看不出。

### (i) 的双向证伪条件

令 X = “本地结构异常”，Y = “单位/缩放 bug”。

**Y 真但 X 可能漏报：**
- `volume ×100`，同时 `amount ×100`，`close` 不变：`amount/volume` 不变。
- `amount ×100`，同时 `close ×100`，`volume` 不变：本地自洽，但绝对价格单位错了。
- `amount` 或 `volume` 缺失、为 0，比例未定义。
- 污染只影响一个未参与判据的列，或把污染历史也算进 baseline，导致“污染变成正常”。
- 污染是平滑的、全历史一致的缩放，邻域/历史比较也会一起错。

**X 真但 Y 可能误报：**
- `amount/volume` 是 VWAP 或区间均价，`close` 是收盘价；高波动日二者天然可差几个百分点。
- `volume` 是手/股，`amount` 是元/千元，不同交易所/品种口径不同。
- 复权价、未复权成交额、拆股/分红、停牌、涨跌停、零成交、ETF/跨境品种。
- 真实价格跳变被误当成缩放断裂。

所以 (i) 的阈值不能是全局固定 2%，至少要做 per-symbol/per-source 的基线缩放，比较“制度是否断裂”，而不是直接断言“单位错”。最终定性必须靠 (ii) 的抽样外部重放。

---

## Q2：A 的失败语义

**结论：历史维度不能沿用“逐行 critical log”的形状，否则一定变成没人看的常亮红灯。**

建议：

- **每次运行只报一条汇总行。**
  - 例如：`scope=history, existing=1234, new=0, oldest=20190412, newest=20200103, sample_hash=...`
  - 明细写入结构化表/artifact：date、symbol、metric、direction、expected、actual、fingerprint。
- **首次上线报一次 baseline 结果。**
  - 存量污染登记为 backlog，不逐日重复 critical。
- **之后只对“新指纹”告警。**
  - 指纹 = `date + symbol + metric + direction + source`。
  - 已存在 backlog 只作为 dashboard/日报里的 backlog 计数、owner、deadline 存在。
- **报给谁：**
  - 报给每日流水线的数据 owner / 量化基础设施 on-call / dashboard。
  - 不报给所有提交者，不放进 `pre-commit`。
- **避免永远亮红：**
  - 区分 `existing_backlog` 与 `new_violation`。
  - 存量保持可见，但不每次 critical 刷屏。
  - 不隐藏存量；隐藏就是半个修复，比没有更误导。
  - 因为机制冻结且不新增闸，不要把它做成新的 FATAL pipeline gate。它应写入被消费的 run summary / 表；若没人消费，那就不要做。

---

## Q3：B 的两支量具该接哪条通路？

### 量具甲：纯函数、毫秒级、不连库

**接 `pre-commit` / 现有自动测试通路，可以。**  
理由：快、纯、无外部依赖、共用工作树上不会因 DB 状态误伤。

但要说清：它只是**纯函数回归锁**。因为该纯函数生产调用点 = 0，即使甲在 `pre-commit` 里绿，也不能声称“生产口径被守卫了”。要满足纪律 1/2，必须二选一：

- 要么把该纯函数真正接进生产/测量 job，并消费其输出；
- 要么明确标注：甲只是防止死代码腐烂，不是生产守卫。

如果机制冻结严格解释为“不新增闸”，把甲加进现有 FATAL 钩子也算机制变更，需要触发条件：已知坏样本/mutation 必须能证明它会红；加完回冻。

### 量具乙：连生产库只读，库不可用会 `skip`

**不要接 `pre-commit`。应接夜间流水线里的“测量 job”（c）。**

显式回答：**会。**  
在共用工作树 + 多会话 + 库可能没挂载的环境里，`pytest.skip` 通常退出码为 0，`pre-commit` 只看失败即阻止、成功即放行，于是“没跑”会被伪装成“通过”。这直接违反纪律 2。

补法：

- 删掉 `skip` 语义，改成显式状态字段：`db_available=false`、`status=unavailable`。
- 夜间 job 写字段：`run_date`, `db_available`, `n_rows`, `unexpected_count`, `distribution_buckets`, `skip_reason`。
- 消费端把 `unavailable` 当作红/未知，不当作绿。
- 如果库不可用时直接 fail job，也可以；但不要让它阻塞所有人提交。
- 已知坏样本用 fixture/test DB 喂进去，要求 `unexpected_count > 0` 且日报/聚合变红。

---

## Q4：各自“做完”长什么样？可复跑判据

### A 历史维度

“做完”必须满足：

1. 每日流水线里存在一个被调用的历史扫描，并把结果写进被消费的 summary / 表 / artifact。
2. 可复跑命令，例如：
   - `python -m ... --scan-zzshare-history --since ... --out qa_zzshare_history.csv --summary ...`
3. **本地结构判据已知坏样本：**
   - 干净行：`close=10`, `volume=1000`, `amount=10000`，隐含均价 = 10。
   - 注入坏样本：`volume=100000`，即 ×100，`amount=10000`，`close=10`。
   - 预期：本地扫描必须红，输出 `date/symbol/metric=volume_scale_vs_amount_close/direction=implied_price_low`，汇总 `new` 或 `existing` 计数增加。
   - 干净行必须不红。
4. **外部重放已知坏样本：**
   - 同一行，外部源返回 `close=10`, `volume=1000`。
   - 预期：外部重放必须红，报告本地 `volume` 与外部 ratio ≈100x。
5. **双向控制：**
   - `amount` 和 `volume` 同时 ×100，`close` 不变：本地结构可以绿，但必须明确这是其漏报边界；外部重放抽样必须能红。
   - VWAP 与 close 合理偏离 3% 的样本：本地结构不应误红，除非超过校准阈值。
   - 外部源不可用：写 `unavailable`，不得算通过。

### B 量具甲

“做完”：

- 已在现有自动测试通路中被点名执行。
- 可复跑：`pytest <file> -q`。
- 用 mutation/负控证明会红：把纯函数改回旧 bug，或交换 `amount/volume` 等，测试必须失败。
- 若只测干净输入并通过，不算满足纪律 2。

### B 量具乙

“做完”：

- 不在 `pre-commit`。
- 在夜间流水线中作为测量 job 运行。
- 输出结构化字段，且被日报/聚合消费。
- 已知坏样本 fixture/test DB：job 输出 `unexpected_count > 0`，消费端变红。
- 库不可用：输出 `db_available=false`，消费端红/未知，绝不 `skip` 成绿。

---

## Q5：反对意见

我会直接说：

- **A 的历史维度应该做，但“只做告警/日志”不该做。**  
  它必须写入被消费的 backlog/new 字段。若没有 owner、没有 dashboard、没有人看，那就只是制造常亮红灯。
- **B 的“接线”要分开看。**
  - 甲可以接现有测试通路，但它现在只是保护一个生产调用点为 0 的纯函数。若没人把函数接进生产/测量 job，它只是“死代码回归锁”，不能算生产覆盖。
  - 乙不应接 `pre-commit`。在当前共用工作树 + DB 可能没挂载的环境里，`skip` 会把没跑伪装成通过。它最多做夜间测量 job；如果没有人消费这个口径分布，现在就不该做，否则只是噪音或假绿。
- 可证伪依据：
  - 如果乙放进 `pre-commit` 后，DB 不可用仍返回 0，那就是假绿。
  - 如果甲的纯函数生产调用点仍为 0，就不能声称生产口径被守。
  - 如果 A 的历史扫描输出没有改变任何日报/表/owner 决策，它就不在自动通路上，等于不存在。

---

## Q6：哪条最可能自测错了？

最可能是 **C 里的“仓库只有一条自动化通路：`pre-commit` 钩子”**。

因为背景里已经说了：**一个每日流水线 + 一个提交钩子**。每日流水线本身就是自动通路。更准确的说法应是：

> 当前只有一条自动化测试/闸通路：`pre-commit`；每日流水线是业务自动通路，但不是当前测试/断言通路。

如果按字面理解，C 这条自测错了。可证伪方式：查 Task Scheduler / 启动脚本 / pipeline orchestrator，确认每日流水线是否可挂 job。如果能挂，那么 Q3 的乙正确落点就是夜间流水线测量 job，而不是 `pre-commit`。

次可能是 B 的“生产源码里对纯函数的调用点 = 0”：静态 grep 容易漏掉别名导入、`getattr`、动态注册、notebook、脚本目录或仓库外调用。

### 推理链（`reasoning_content`）

我们需要回答中文。需要遵守用户要求：先复述从事实里读到的约束，再回答. Need give adjudication and reasons. Need likely decide shapes. We need parse carefully. We need not use analysis. Need produce final only. We can think in commentary? Since final answer only. But developer says no analysis channel, use commentary. We can reason in commentary? We have to output final. We can think here in commentary, but final must contain answer. Need be accurate.

We need solve Q1-Q6. This is a complex design/engineering question. Need restate constraints. Then answer.

We need understand project: Windows single-machine quant system; daily pipeline + pre-commit hook;多人共用同一棵工作树. Hard discipline:
1 assertion existing but not on automated path = nonexistent.
2 guards must be fed known bad sample, prove red; distinguish "it ran" vs "it really appears in consumed output".
3 expensive checks use stratified sampling + rotation (external requests expensive => not full).
4 proxy anchor double-sided error: before using X to judge Y, ask whether X is correct in both directions.
5 guard built from one observed failure only effective in that direction; must answer "X is the type I've seen or the class I define?"
6 mechanism freeze: changes to mechanism need trigger conditions, auto-refreeze after fix; no new gates.

Facts:
A sentinel `_check_zzshare_crosscheck(target_date)`:
- for current day's canaries, per-canary external quote request once, compare local close (>2%) and volume (ratio >2 or <0.5). log-only critical, no data fix, no exception.
- single call site, passes target_date => each run only one date.
- canary: 5 fixed anchors + 4 sector prefixes rotate 8 each from local table by amount => up to ~37/day; if pool unavailable degrade to anchors only (intentional: sentinel must not crash pipeline).
- has test for stratified rotation + same date reproducible, not historical visibility.
- audit residual: "sentinel itself only covers 5 canary × single day".
B two gauges:
- Gauge A: pure function regression lock, no DB, 22 pass.
- Gauge B: connects prod DB read-only reports distribution, 2 pass; if DB unavailable skip. Not pass.
- They measure a pure function: production source call sites = 0 (only def+comments).
C automated paths:
- only pre-commit. It names 10 test files + 3 single files; none A/B. No CI, no pre-push, editor settings zero pytest.
=> tests don't run on commit.
- hook FATAL, reads files outside repo.
- shared working tree, hook effective for everyone.
D data:
- table sentinel compares has close/volume/amount; amount vs volume dimension/scaling not checked.
- historical contamination actual case volume ×100 fallback source unit bug. Existing sentinel only current date, cannot see historical dates.
Known risks:
- gauges measure another table (mixed caliber), not same as A sentinel (unit wrong values); user批 together "wire it up too", but asking each should do/how.
- New gate will immediately red in history due existing contamination, not wait next new incident.
- discipline: fixing long-standing fault removes hidden path depending on fault.
- half fix more misleading.

Questions.

Need answer Q1: A historical dimension: two shapes:
(i) local structural criterion: no external source, only table columns self-consistency e.g. amount/volume = implied price compared to neighborhood/self history; cheap => exhaustive full history.
(ii) external source sampled replay: for historical dates sample canaries external check, expensive => sampled.
Under discipline 3,4,5 choose which? If both, each half, frequency. Special: (i) uses proxy amount/volume; give bidirectional falsification conditions (when misses, when false alarms).

We need decide. Likely: Do both but split by roles. Local structural criterion for full-history, cheap, catches gross unit/scaling discontinuities and cross-column inconsistency; external replay for ground truth sampling, calibration/rotation, checks local criterion itself. Not use local proxy alone as proof that unit bug occurred; it's anomaly triage. Need design double-sided: X = implied price amount/volume vs e.g. local close. Y = unit wrong. Need ask X in both directions: If volume ×100, amount/volume = price/100 => implied price becomes 1/100 of close => can detect if amount not also scaled. But if amount also scaled ×100 (both volume and amount ×100), implied price unchanged; miss. If close also scaled? Hmm. If volume ×100 but amount also ×100, close unchanged => amount/volume same => miss. If volume ×100 but close also ×100? Then implied price? amount same, volume ×100 => implied price /100, close ×100 => huge. But possible. If amount has different unit/scaling unrelated, local criterion false alarms. Also if price legitimately changes? Need compare to close: amount/volume should approximate close (maybe VWAP). If amount=close*volume. If amount is in thousands or volume in lots/shares, implied price may differ by constant scale factor. So local criterion must learn per-symbol/per-date scaling? Need avoid false positives from legitimate unit conventions. If amount/volume = close times factor k; k can vary by exchange/stock? Actually amount in yuan, volume shares => amount/volume = average price. If volume in lots (100 shares), amount/volume = price*100. But column conventions. Need calibrate baseline scaling per symbol and detect regime shift. However if contamination affects entire history for some dates, baseline can absorb? Need use cross-sectional/neighborhood. Let's think.

Route (i) self-consistency: amount ÷ volume = implied price. Compare with close (or with neighborhood/history) to detect relative scaling. But if `volume` ×100 globally for some historical dates and amount unchanged, implied price /100 vs close. That catches. If both amount and volume ×100, implied price unchanged vs close, miss. If only amount ×100, implied price ×100 vs close, catches (different direction). If volume ×100 and close ×100? close inconsistent with implied, catches maybe. If volume ×100 but amount/close both adjusted? Hmm.

Need double-sided under discipline 4: X = local structural anomaly (e.g. implied price deviates from close beyond threshold or regime break). Y = "unit/scaling bug". X false negatives: both amount and volume scaled by same factor (ratio invariant); volume scaled by 100 but close also scaled by 100? Actually implied price = amount/(100 volume) = price/100; close=100 price => ratio off by 10000, so detects. If amount and volume both scaled ×100, X no change, miss; if amount not present or null/zero, miss; if volume=0, amount=0, ratio undefined, miss; if only close is wrong but amount/volume consistent, local criterion may flag close vs VWAP but not unit bug. If scaling factor varies smoothly? If contamination affects amount and volume same factor but close remains correct, then amount/volume = close? Wait if amount and volume both ×100: amount_new=100 amount, volume_new=100 volume, amount_new/volume_new=amount/volume = price. So consistent with close. Miss. If only volume ×100, amount/volume = price/100. If only amount ×100, ratio=100 price. Catches. If both volume and close ×100, amount unchanged: implied price=price/100, close_new=100price, ratio off. Catches. If both amount and close ×100, volume unchanged: implied=100price, close=100price, consistent, miss? Actual Y maybe amount/close scaled but volume not; is that a unit bug? If amount and close both ×100 and volume unchanged, amount/volume=100 price, close=100 price, consistent, so local check sees no anomaly. But close is unit wrong? Maybe close ×100 with amount ×100, volume unchanged is inconsistent with volume? Wait amount=price*volume. If price ×100 and amount ×100, then amount_new/volume = 100 price = close_new. So table is self-consistent under new price units. External source needed to detect absolute unit. Thus local structural criterion only detects internal inconsistencies, not all unit bugs. Good false negative.

False positives: legitimate corporate actions/splits? Volume unit changes due share split? Amount/volume vs close can differ due to VWAP vs close (intraday average vs close); for volatile days can deviate >2%; suspended? zero volume; amount missing; different currencies; ETFs; amount includes turnover not close*volume; volume units lots vs shares; close adjusted/unadjusted while amount raw; tick size; decimals. So threshold must be distribution-based, per symbol/exchange, compare to baseline scaling, not raw.

Need choose: Likely answer: (i) primary for A history: local structural, exhaustive/backfill, cheap, runs daily? It must be in automated path. (ii) external replay as stratified sampled calibration/validation, not as the primary detector. Frequency: (i) every pipeline run over full history? That could be expensive if full table large. But local is cheap, still full history every day may be okay? Need maybe "incremental full history daily? rolling? Since historical contamination static, run once after deployment to establish snapshot; thereafter run on new rows daily + weekly full-history rotation? Discipline 3 says expensive checks use stratified sampling + rotation; local is cheap, can exhaustive. But production daily pipeline maybe full history millions rows; SQL full scan maybe okay? Need decide. Could run local structural across all history on daily pipeline? If table size huge, maybe partition by date; but cheap. Need "local structural" run every day over full history until clean, then daily on recent N + monthly full? But if contamination historical, full history every day may produce same known-bad list. To avoid alert fatigue, need digest/state. For detection, full history daily maybe not necessary; but if data correction occurs, need see. The question asks "选哪条？若两条都要，各自负责哪一半、谁在什么频率上跑？" We can say both, but not symmetric:
- (i) local structural: primary historical coverage and triage. Runs in nightly pipeline (not pre-commit) every day, exhaustive over full table or at least all dates not in verified-baseline; then rotates? Since cheap, full. But to avoid repeated alerts, compute into measurement job/table, not log spam. It can flag rows/dates.
- (ii) external source sampled replay: secondary, expensive, validates absolute truth and calibrates local criterion. Runs on stratified sample of historical dates (e.g. per week/month one date per sector, rotate canaries) at low frequency (weekly/monthly) in nightly job, not pre-commit. It checks whether local anomalies correspond to external unit errors, and also catches cases where local invariant holds but external absolute unit wrong (both amount/volume scaled same). This uses rotation to cover history over time, not full.

Need mention under discipline 5: external replay history guard is type? Existing known failure volume ×100 one source; external replay can catch that class if it samples affected dates/symbols. Local catches "amount/volume/close internal inconsistency", which may not be exactly "unit bug". Need define class: "table-internal scale inconsistency involving close/amount/volume"; not "any unit error". The known bad sample should be volume ×100 on a date where amount and close unchanged -> local red. But if amount also ×100, local green; external red. So double coverage.

Q2: A failure semantics. Existing log-only, never throws. Adding history: scan faces existing contamination -> immediately alarms. Need say should report? Avoid "always red". Need distinguish new vs known/backlog. It should not throw? Existing intentional: sentinel must not crash pipeline. But hard discipline 2 says assertion must be consumed. Log-only critical is maybe not consumed. Need maybe change shape: write structured findings to a ledger/table/artifact, and the pipeline's post-run summary consumes it; critical log is not enough. But mechanism freeze says no new gate. Hmm. "有机制冻结纪律：改机制需要触发条件，且修完自动回冻；⛔ 不新增闸." So we must not add new gate. But Q asks A failure semantics. Existing sentinel log-only never throws. Adding history will face existing pollution. We need avoid always-on red. Options:
- On first run: baseline/backfill mode: record all existing historical violations as backlog, not paging. Produce one summary per run with counts and a bounded sample (e.g. top N dates/symbols), not one log per row. The "red" should be a state change in a consumed measurement field: new violations since last accepted/baselined run, or backlog count. Existing known pollution is "known debt" with owner/date; not repeated every run. But discipline: known bad must still be visible? Need "once per run summary + persistent ledger; only new/changed violations increment actionable alert." Maybe "报几次": each run writes one machine-readable summary row (run_id, scan scope, counts by category, oldest/newest date, sample hashes). Per-row findings go to detail table, but only if row-set hash changes; not log per row. Alert to data owner? Who? Daily pipeline operator/data engineer, not each committer; not pre-commit. It should be consumed by pipeline's run summary / dashboard. If critical and no one reads, it's nonexistent. Need define "consumed output": pipeline writes `data_quality_scan` table and daily summary includes `new_historical_anomaly_count`; if >0 for newly ingested date, pipeline can log critical and maybe fail? But existing sentinel never throws, and no new gates. We can keep no throw, but the measurement field must be consumed by a human/dashboard. The question asks "报给谁看": data owner/on-call quant infra, not every committer. For shared worktree pre-commit no.

Avoid always red:
- Separate backlog (存量) from regression (增量). Initial run computes baseline of known bad rows, stores fingerprint (date,symbol,metric, direction). Subsequent runs only alert on new fingerprints or changes. But if never fix backlog, it remains visible as backlog count, not red alert. "永远亮着的红灯" becomes a yellow/backlog metric. Need re-alert on rotation until fixed? Maybe not page daily. Could have monthly budget. But discipline "half fix misleading" -> if you hide backlog, misleading. So keep backlog count in summary and dashboard. Maybe critical only for new.
- If pipeline is log-only, write a single summary line per run: `ZZSHARE_HIST_SCAN scope=... existing=... new=... sample=...` plus detail file. No per-row critical spam.
- If no fix path, mark as known issue with owner and deadline; if deadline passed, escalate? But no new gate? Could be existing mechanism.

Need mention "决不应该在 pre-commit 里跑历史扫描" because shared worktree and existing pollution would block commits. It should run in daily pipeline, not commit hook. Existing sentinel only log-only; history scan should not throw? Maybe if new incident in fresh data, could fail pipeline? But existing design says sentinel must not crash. Discipline 6 no new gate. So no new fatal. But if it never throws and only logs, is it on automatic path? It runs in pipeline, writes summary; consumed by pipeline. That's okay.

Q3: B gauges: should they be wired? Gauge A pure function, ms, no DB. Gauge B connects prod DB read-only, skip if unavailable. Candidate: (a) pre-commit (b) nightly pipeline (c) measurement job writing fields (d) other. Need explicit: Putting B in pre-commit in shared worktree + multi-session + DB may not mounted: skip disguises not-run as pass? Yes. `skip`不算通过; pre-commit likely treats skip as success (pytest skip exit 0), so it will be a green hole. Also pre-commit FATAL for everyone, reads outside repo, shared tree; B depends on external DB, not hermetic. So do not put B in pre-commit. Gauge A: pure, fast, hermetic, can go pre-commit. But wait: pre-commit names specific files, not auto-discover. Need add A to pre-commit? It is pure function but production call sites = 0. Hmm B measures pure function with prod call sites = 0. Gauge A is regression lock for pure function. If function unused in production, wiring test to pre-commit doesn't make function used. But question: these gauges measure another table (mixed caliber), not A sentinel. Should connect? Need decide. Gauge A: can go pre-commit because cheap/hermetic; but if it measures a pure function with zero prod call sites, it only protects a dead function. Does that matter? Maybe not valuable until function wired into production. Discipline 1: assertion not on automatic path = nonexistent; but even on pre-commit, it tests a function that no production path calls. It "runs" but doesn't affect production. Need distinguish "it ran" vs "it really appears in consumed output". For gauge A, if pure function is not called in production, test passing doesn't mean production uses its logic. So maybe "只做一半": put A in pre-commit to prevent bit rot, but do not count as production guard until the function is actually called by a pipeline/job. Or if the pure function is meant to be used, wire it into nightly measurement job and assert its output. But B? Gauge B connects prod DB read-only and reports a distribution. It should be in a measurement job, not assertion gate. It should write fields to a table/artifact; no skip-as-pass. In nightly pipeline, if DB unavailable, job should fail or write `status=unavailable` and the consuming aggregation treats unavailable as red/unknown, not pass. But if nightly pipeline runs on same Windows machine and DB may not be mounted? If it's production DB, if unavailable then nightly pipeline already maybe fails? Need handle: B as measurement job writes status. For pre-commit absolutely no. Candidate (c) for B. For A: (a) pre-commit plus maybe (c) if measuring production. But Q asks "两支量具该接哪条通路？请分别给出结论". We can say:
- 甲: put in pre-commit (or existing automated path) because ms, pure, no external deps, deterministic. But caveat: it only locks the pure function; because prod call sites = 0, this is a unit-level regression lock, not a production guard. If goal is "make production use this caliber", then also do a small wiring job in nightly pipeline that calls it and writes result; otherwise 甲 is only half done.
- 乙: do not put in pre-commit. Put in nightly pipeline as measurement job (c) writing status/distribution fields to table/log; the consumer must treat `skip/unavailable` as failure/unknown, not green. Possibly run after DB mount; if DB unavailable, write `status=db_unavailable` and the daily summary shows red/unknown. Since it's read-only and reports distribution, it should not be a fatal commit gate. If DB not guaranteed, pre-commit skip = fake green. To补: make it not use pytest skip; use xfail? Actually xfail also not pass. Better: job writes `measured=false`; aggregator consumes `measured` field; alert if false. Or fail the job when DB unavailable. But if DB unavailable is expected? Then use marker status unknown and dashboard red; not skip. Also rotate? B connects prod DB and reports distribution; not expensive? Maybe one query. Could run nightly. If full scan expensive, use sampling/rotation. But B's 2 tests pass. Need maybe B is test file; in pre-commit skip exit 0. Yes.

Q4: Criteria "done" for both. Need give reusable judgments, each with known bad sample must red. Need design known bad sample for A local structural. Need be concrete.

For A:
Deliverable: history dimension exists in automated path. "Done" means:
1. There is a producer in daily pipeline that calls history scan and writes structured findings to consumed output (table/artifact/run summary). The output is referenced by run summary or dashboard/alert. Re-runnable command e.g. `python -m ... --scan-history --since 2010-01-01 --out qa_zzshare_history.csv --summary`.
2. Known bad sample: Create a temp copy/fixture table with rows for one date/symbol where `close=10`, `amount=1000`, `volume=10` (consistent, implied=100? Wait amount/volume = 100; close=10. Hmm need choose consistent convention. Let's define consistent: if volume in shares, amount=close*volume. For close=10, volume=1000, amount=10000, implied=10. Known bad volume ×100: volume=100000, amount=10000, close=10 => implied=0.1, ratio to close=0.01. Must red. Need ensure amount/volume/close. So fixture:
   - baseline consistent: close=10, volume=1000, amount=10000.
   - inject known bad: volume=100000 (×100), amount/close unchanged. Local structural must output anomaly for that symbol/date, category `volume_scale_vs_amount_close`, direction `implied_price_too_low`, and the summary count increments. Test asserts red on fixture. Also assert a clean row green.
3. Include double-sided tests:
   - False negative known: both amount and volume ×100, close unchanged -> local must NOT red? Actually for local criterion, it should be green because invariant holds; test documents limitation and external replay must catch. Wait Q4 asks each done criteria known bad sample must red. For local structural, known bad sample is volume ×100 only. But if we want double-sided, we also need test that it does not false positive? Hmm.
   - False positive guard: legitimate VWAP deviation? Need maybe use tolerance and per-symbol scaling. Known "not bad" sample: amount/volume differs from close by 3% due to VWAP; should not red if threshold calibrated. But discipline 2 primarily known bad must red.
4. External replay (if done): command samples historical canaries; known bad sample is a date/symbol with volume ×100 in local table and external source returns true close/volume; it must red in output. Also test that if external source unavailable, it writes `unavailable`, not pass; and rotation deterministic.

Need for B:
Gauge甲:
- Done: file is in pre-commit (or another automated path) and actually invoked; known bad sample: mutate pure function expected output? Need "feed known bad sample and must red". Since it's regression lock, create a known bad input where function should return X; assert test fails if function returns Y. But to prove guard red, we can intentionally monkeypatch/wrong fixture. Need provide reproducible: run `pytest path -q`; then temporarily alter fixture/expected? Better: "拿一个已知坏样本喂进去" maybe add a test case with input that currently produces bad output? Hmm. For a regression lock, known bad sample means if production code regresses to old bug, test must fail. Need specify: the test file already has known bad cases? We don't know. We can say require test contains at least one case where an incorrect implementation (e.g. swapped columns) produces a different result; verify by mutation: comment out fix or swap args, test red. For final judgment, "可复跑判据": run mutation test? Or run test with a fixture known to be bad and assert it raises/returns violation. Since it's a pure function, maybe function computes violation. We can feed known bad sample and assert it returns violation. But if test asserts violation, it's not red; it's green on bad sample. Discipline 2 says guard must be fed known bad sample and prove it will red. That means the guard is an assertion that input is clean? For data-quality guard, known bad sample should make guard red (i.e., report violation). But for unit test of function, the test expects correct behavior on bad sample (e.g., function detects bad). The "red" is if function fails to detect. Need phrase: The automated check should have a meta-test or a negative-control fixture that, when the pure function is intentionally mutated to the old bug, makes pytest fail. Alternatively, the production job consuming pure function should red on known bad sample. Hmm.

For B gauge甲, if it's a regression lock, it doesn't itself alert on production bad data; it locks logic. To satisfy discipline 2, need at least one test where the function is given the known bad input and expected output is the violation; and a mutation test (or a "canary" test) proving the test fails if the function returns clean. We can state done criteria: In the same test run, a `known_bad_input` case asserts `result.is_bad=True`; and an intentional mutation of the function to return `is_bad=False` makes the test red. But you can't have mutation in normal run. Maybe use `pytester`? Overkill. The user likely expects design answer, not exact code.

Gauge乙:
- Done: not a pytest skip. It runs nightly as measurement job; writes rows/fields: `run_date`, `db_available`, `scope`, `n_rows`, `distribution_buckets`, `unexpected_count`, `skip_reason` null. If DB unavailable, `db_available=false` and the daily summary treats as red/unknown. Known bad sample: insert/point to a read-only fixture? But it connects production DB read-only; cannot insert. Known bad sample could be a view or temp table? Or use a config to point to a test DB with a known bad row; then job must report nonzero for that bucket. Or use a SQL query against a CTE/fixture? Since read-only prod, for testing use a local SQLite/duckdb fixture replicating schema with known bad rows. Done criteria: with fixture containing known bad sample, measurement job output `unexpected_count>0` and summary red. Also with DB unavailable, output `db_available=false` and summary red/unknown, not green. The existing test `skip` must be removed/replaced by explicit status. Re-runnable command e.g. `python -m jobs.measure_caliber --db ... --out artifacts/caliber_YYYYMMDD.json`.

Q5: Opposition. Do we think one or both shouldn't do now? Need evaluate. There is risk: B's wiring currently only adds noise or fake green. The question says "用户把两者一起批了（『连接线一起做』），但我在问的是它们各自该不该做、怎么做". We can say: A's historical dimension should be done, but not by adding new fatal gate. B: Gauge甲 can be wired to pre-commit, but value limited until pure function has production call site. Gauge乙 should not be wired to pre-commit at all; it may be worth doing as measurement job only if there is an owner/consumer. If no consumer, don't do it now. Also if the pure function has 0 production call sites, wiring B tests to any path doesn't make it a production guard; it's a test of dead code. So "不做接线" for B until function is actually used in pipeline? Or "只做一半": 甲 wire to pre-commit; 乙 do not wire to pre-commit, put measurement job only if there is consumption. Need answer directly.

Need consider mechanism freeze: "⛔ 不新增闸". Pre-commit is a gate. Adding tests to pre-commit is adding gate? It's existing gate, but adding checks. Mechanism freeze says no new gates. But Q3 candidate includes pre-commit. The project has mechanism freeze: changes to mechanism need trigger conditions, auto-refreeze; no new gates. Does adding gauge甲 to pre-commit count as new gate? It adds assertions to existing fatal hook. Could be considered new gate. Need be careful. The question likely expects respecting "不新增闸". But they ask "该接哪条通路". Existing pre-commit is a gate. Adding pure ms test to pre-commit might be acceptable? It expands gate. But "⛔ 不新增闸" maybe means don't add new gate mechanisms (CI/pre-push). Adding to existing pre-commit is changing mechanism; needs trigger? Hmm. We need mention: Under freeze, do not add new fatal gates. For 甲, if it must be in automated path, use existing pre-commit? But that changes FATAL hook for everyone. Is that a new gate? It's adding checks to an existing gate. The discipline says "改机制需要触发条件，且修完自动回冻；⛔ 不新增闸." So we need say: If freeze is active, you cannot simply append to pre-commit as a new gate without a trigger. The trigger is the known bad sample? Hmm.

Maybe better: For gauge甲, since pure/ms, it can be added to pre-commit only if it doesn't depend on outside repo and is deterministic. But because shared worktree and hook reads outside repo, adding more can affect everyone. But gauge甲 no DB. It is safe. Still, if freeze prohibits new gates, use existing pre-commit? It is not a new gate, it's an added test to existing gate. But it does make commit fail if regression. Could be considered gate expansion. The question asks "该接哪条通路" so likely answer: 甲 -> pre-commit; 乙 -> nightly measurement job, not pre-commit. We can note freeze: this is not adding a new gate but adding a hermetic unit test to the existing gate; if freeze forbids even that, then attach to the existing "测试清单" as a trigger-conditioned change and freeze after. Hmm.

Need also address "一条存在但不在任何自动通路上的断言 = 不存在". Thus if we don't wire 甲, it's nonexistent. But if pure function not used, even wired it's a dead-code lock. So distinction.

Q6: Which fact most likely self-test wrong? Need identify. Facts: A call site only one, target_date. B gauge乙 skip if DB unavailable. C pre-commit names 10 test files + 3 single files, zero A/B. D amount vs volume dimension not checked. Which most likely self-tested wrong? We need choose. Candidate: "全仓只有一个调用点" could be wrong due dynamic dispatch/string reflection/CLI/manual, or aliases, monkeypatch, config. Or "生产源码里对纯函数的调用点=0" could be wrong due decorators/imports/aliases/string calls. Or "pre-commit names 10 test files + 3 single files" could be wrong due generated? Or "量具乙库读不到时 skip" maybe if pytest treats skip? Actually skip exit 0. The most likely self-test error is "全仓只有一个调用点" if using grep, because dynamic calls, `getattr`, config, or pytest. But they said亲手读源码/跑命令. "生产源码里对它的调用点 = 0" is also grep-based. Need answer Q6: "最可能是我自测错了" with reason. We can say: "生产源码里对纯函数的调用点 = 0" or "全仓只有一个调用点" are grep-static claims; dynamic import/CLI/config could hide. Which is most likely? The fact "全仓只有一个调用点" for A sentinel maybe if method is called via string? But likely less. "生产源码里对纯函数的调用点 = 0" because it's a pure function, maybe called from notebooks, notebooks not in repo, or dynamic via function registry? Hmm.

The question asks "哪一条最可能是我自测错了". We can pick one and explain falsifiable. I'd choose "生产源码里对它的调用点 = 0" because static grep for call sites is notoriously false: aliases, `from module import func as f`, `getattr`, `eval`, CLI plugin, dynamic registry, notebooks, tests not counted, or a path outside `src` (scripts). But wait, they said "生产源码里对它的调用点 = 0（只有定义与注释）" — if they searched all repo, maybe robust. But dynamic call possible. Another candidate: "amount 与 volume 是否同量纲/缩放我没有核" is not an assertion, it's a gap. Q6 asks which fact most likely self-tested wrong. Could be "钩子会读仓库之外的文件" maybe they saw? Not likely.

Maybe "量具乙连生产库只读报口径分布，2个用例通过；库读不到时它 skip" — if DB not available, pytest skip exit code? Actually pytest returns exit code 0 if all skipped, unless `--strict`? So yes. Not self-test error.

"仓库只有一条自动化通路" could be wrong: Windows Task Scheduler / cron / daily pipeline may have its own automated path not in repo. But they said "自动通路现状" only pre-commit. However background says "一个每日流水线 + 一个提交钩子". Daily pipeline is an automated path! Wait fact C says "仓库只有一条自动化通路：pre-commit 钩子." But background says "一个每日流水线 + 一个提交钩子". Ah! This is important. They say "Windows 单机量化系统；一个每日流水线 + 一个提交钩子". Then C says "仓库只有一条自动化通路：pre-commit 钩子. 无 CI..." But the daily pipeline is an automated path? Maybe they mean "自动化测试通路" not pipeline. The daily pipeline runs code but maybe no tests. The question Q3 candidate (b) 夜间流水线. So daily pipeline is a path. C wording "仓库只有一条自动化通路" maybe means automated test/gate path? They explicitly say "它逐字点名 10 个测试文件..." So only pre-commit as test path. But daily pipeline is also automated. Need in restatement: "自动化测试/断言通路只有 pre-commit；每日流水线是业务通路但不是测试通路." That distinction matters.

Q6 maybe "仓库只有一条自动化通路" is most likely self-tested wrong because daily pipeline exists and can run code; but they mean test path. Hmm. User says "一个每日流水线 + 一个提交钩子" and later "仓库只有一条自动化通路：pre-commit 钩子". This is a contradiction. They likely mean "自动化测试通路" but wrote "自动化通路". Q6 asks which fact most likely self-tested wrong. The most likely is "仓库只有一条自动化通路" because daily pipeline is an automated path. But they may have intentionally said "自动通路" as pre-commit? Let's parse: C. 自动通路现状 - 仓库只有一条自动化通路：pre-commit 钩子。它逐字点名 10 个测试文件... 无 CI、无 pre-push、编辑器/设置里零 pytest. ⇒ 这两支测试今天在任何一次提交时都不会跑. They emphasize tests. So "automated path" here means test/gate path. But daily pipeline is automated and can run tests? It might not run tests. The fact "这两支测试不会跑" is still true if daily pipeline doesn't invoke tests. But "只有一条自动化通路" is imprecise. Q6 could identify that.

Another contradiction: Background says "一个每日流水线 + 一个提交钩子；多人共用同一棵工作树". Fact C says "仓库只有一条自动化通路：pre-commit". But daily pipeline is automated. So yes, most likely self-test error is C's "只有一条自动化通路" unless they mean "自动化测试通路". We can answer: This one; daily pipeline is also an automated path, so the statement should be "只有一条自动化测试/断言通路". If daily pipeline can be modified to call jobs/tests, then it is the correct place for B. This is a self-test error because you conflated "automated business pipeline" with "automated test gate". Need mention.

But the question asks "哪一条最可能是我自测错了" — we can choose C. Or "生产源码调用点=0" due dynamic. Which is more likely? Let's see. The background explicitly says daily pipeline exists; fact C says only pre-commit. That's a glaring inconsistency. Likely they want us to catch it. The phrase "自动通路现状" maybe they mean "自动化测试通路", but they wrote "仓库只有一条自动化通路". Q6 asks to identify likely self-test wrong. I'd pick C: "仓库只有一条自动化通路" is likely wrong/imprecise; daily pipeline is an automated path. But if they meant "automated test path", then it's not wrong. We can say "最可能是 C 的措辞/口径：你把『自动测试/闸通路』说成了『自动通路』；每日流水线本身是自动通路。若按字面，这条错了；若你的意思是测试通路，则其中『零与 A/B 相关』仍可能是对的." This is nuanced.

Need also maybe mention "全仓只有一个调用点" could be wrong due dynamic; but the most likely from facts is C. We'll answer Q6: C, with caveat; second candidate is "生产源码调用点=0" due dynamic/aliases/notebooks. But asked singular. We can say "最可能：C 的『只有一条自动化通路』；次可能：B 的『生产调用点=0』." Need maybe not overdo.

Now we need construct final answer with restatement first. Need include all constraints. The final should be substantial but not huge. Desired oververbosity 5. We need answer逐条 Q1-Q6. Need be clear, direct.

Let's plan final structure:

1. 先复述约束:
- System: Windows single-machine quant, daily pipeline + pre-commit, shared worktree.
- Hard disciplines 1-6 summarized.
- Facts A/B/C/D and risks.
- Key distinction: daily pipeline is business automated path; pre-commit is fatal test gate; only pre-commit currently runs named tests; A/B not in it. A sentinel log-only, single date, external requests; B gauges dead function/mixed table; new history gate will immediately red due existing pollution; mechanism freeze no new gates; half fix misleading.

2. Q1:
- 结论: 两条都要，但主次分明，不能二选一。 (i) local structural as primary for exhaustive history; (ii) external replay as sampled ground-truth/calibration, not primary.
- Why: Discipline 3: local cheap => exhaustive; external expensive => stratified rotation. Discipline 4: local is proxy; must not be sole proof. Discipline 5: local defines class "internal scale inconsistency"; external validates class "absolute source unit bug"; known volume×100 only one direction.
- Frequencies:
  - (i) in daily pipeline after data loaded, full history scan (or full history initially + daily full scan if cheap; if not, partition by date and rotate, but since cheap, full). Writes structured findings. Not pre-commit.
  - (ii) weekly/monthly rotation in daily pipeline or separate job: sample historical dates by strata (year/month, sector, source), canaries rotated; compare external source. It validates absolute scale and local criterion false negatives. Not every day.
- Bidirectional conditions for (i):
  Let X = amount/volume vs close/neighborhood/history anomaly. Y = unit/scaling bug.
  - 漏报 when X normal but Y occurred:
      * volume ×100 and amount ×100 (ratio invariant) with close unchanged.
      * amount and close both scaled same factor, volume unchanged (ratio vs close invariant? Wait amount/volume = 100 price, close = 100 price, so X normal; absolute price unit wrong).
      * amount/volume both null/zero, so ratio undefined; missing amount.
      * contamination only in columns not in invariant (e.g. close ×100 but amount/volume not? Actually if close ×100 only, X = amount/volume=price, close=100price => X anomaly, so caught. If amount/volume both scaled, miss).
      * per-symbol legitimate scaling factor changes smoothly and baseline learns it? If contamination becomes new baseline, miss.
  - 误报 when X anomaly but Y not:
      * VWAP vs close legitimately differs (amount/volume is average price, close is closing price), especially volatile days, auctions, halts.
      * amount includes fees/turnover? volume in lots vs shares, currency, adjusted close vs raw amount, splits/dividends, source conventions.
      * zero volume/amount, suspended, limit days, cross-listed, ETFs.
      * corporate action changes share count/price but not unit bug.
  Need mention mitigation: per-symbol/exchange/source baseline scaling, compare regime breaks not absolute raw ratio, require both close-vs-implied and cross-date ratio break, tolerance based on distribution, not 2% fixed. But local cannot be sole red for absolute unit; external replay needed.

3. Q2:
- Failure semantics: history scan must not log per row; must write one summary per run and detail ledger. Reports:
  - One machine-readable summary row per run: scope, counts existing/new, oldest/newest, sample hashes.
  - Detail rows only for new/changed fingerprints or on demand.
- Who: data owner/on-call quant infra in daily pipeline summary/dashboard, not committers; never pre-commit.
- Avoid always red: baseline existing contamination on first run as backlog, fingerprint violations (date,symbol,metric,direction,source). Subsequent critical only for new fingerprints or backlog delta. Backlog remains visible as metric/owner/deadline, not daily red. If no fix path, mark known debt; if deadline passes, maybe escalate. Do not hide backlog. Since existing sentinel never throws and mechanism freeze no new gate, do not add fatal pipeline gate now; consume summary field. If new incident in recent date, maybe critical log/issue, but not throw unless trigger changes freeze.

4. Q3:
- 甲: put in pre-commit/existing test path. Reasons: pure, ms, no DB, deterministic, hermetic, shared worktree safe. But caveat: it only locks pure function; prod call sites=0 means it's not yet a production guard. To satisfy discipline 1/2, either (a) also wire the function into a production/measurement job and consume its output, or (b) label it unit-only and don't claim production coverage. If freeze forbids adding to fatal hook, add to existing named list with trigger and auto-refreeze.
- 乙: do not put in pre-commit. Put in nightly pipeline as measurement job (c). Reasons: DB dependency, shared worktree, multi-session, DB may not be mounted; pytest skip exits 0 -> fake green. Explicit answer: Yes, skip in pre-commit will disguise "没跑" as "通过" because hook usually treats exit 0 as pass and skip is exit 0. 补法: remove `skip`; write `db_available=false`/`status=unavailable`; daily summary consumes that field and treats unavailable as red/unknown, not pass. Job should run after DB mount; if unavailable, fail job or write unknown. Known bad sample via fixture/test DB. Since B measures another table/mixed caliber, it should be measurement not gate unless owner/consumer exists.

5. Q4:
- For A done criteria:
  A1. History scan is called by daily pipeline and writes to consumed output. Re-runnable command and expected columns.
  A2. Known bad sample: fixture/table with consistent row close=10, volume=1000, amount=10000; inject volume=100000 (×100), amount/close unchanged. Local structural scan must output anomaly for that date/symbol, direction implied_price_low, summary count increments. Clean row must not. External replay (if enabled) with same fixture and fake external close=10, volume=1000 must red for local volume mismatch.
  A3. Double-sided controls: both amount and volume ×100 must be green for local (documented false negative) and external replay must catch; VWAP 3% deviation must not red if within calibrated tolerance. DB unavailable for external must write unavailable, not pass.
- For B done criteria:
  B甲: in pre-commit/existing automated path; re-run `pytest path -q` returns 0. Known bad sample: input that old buggy implementation would classify clean; current function must classify bad; mutation (swap amount/volume or return clean) makes test red. Or simply test contains known bad fixture and expected violation; a negative-control test proves mutation red.
  B乙: not in pre-commit. In nightly measurement job writing fields. Re-run job; output has `db_available`, `n`, `unexpected_count`, `distribution`. Known bad sample: fixture/test DB with known bad row must produce `unexpected_count>0` and summary red. DB unavailable must produce `db_available=false` and summary red/unknown, not green. If no such fixture/consumer, not done.

6. Q5:
- Direct opinion: A historical dimension should be done, but only as consumed measurement/backlog, not a new fatal gate. If no owner/consumer, don't add alerts.
- B: 甲 worth wiring to pre-commit only as dead-code regression lock; not production guard until function called. 乙 should not be wired to pre-commit; at most a measurement job. If no consumer/owner for the caliber distribution, don't do it now—it will be noise. This is falsifiable: if job cannot produce a consumed field that changes a decision, or if DB unavailable path remains skip/exit 0, then it's fake green/noise. If pure function remains zero prod call sites, 甲 cannot be claimed as production coverage.
- Maybe "连接线一起做" is too broad; do separately.

7. Q6:
- Most likely self-tested wrong: C's "仓库只有一条自动化通路" because background already says daily pipeline is an automated path. It should be "只有一条自动化测试/闸通路（pre-commit）". If literal, wrong. Second candidate: "生产源码里对纯函数调用点=0" due dynamic/alias/notebooks/scripts outside grep. But pick C. Mention falsifiable check: grep for scheduler/task/pipeline entry, inspect Task Scheduler/CRON, look at daily pipeline orchestration. If daily pipeline can run jobs, then B's correct home is there.

Need also maybe answer Q1 "选哪条" explicitly: 选 (i) 做全历史 exhaust; (ii) 做抽样重放. If only one, choose (i)? Under discipline 3,4,5, maybe both needed because (i) proxy can miss absolute unit; (ii) expensive so sampled. The question "选哪条？若两条都要..." We can say "只选一条不够：只做 (i) 会因代理双向错，只做 (ii) 会因昂贵漏掉大部分历史。故两条都要，但把 (i) 当扫描/分诊，(ii) 当锚点/校准抽样。" Good.

Need address "谁在什么频率上跑": 
- (i) daily pipeline, every run, full history initially; after baseline, every run over all history? Maybe "全历史穷举" is required by cheap. But if table huge, full history daily may still be okay. We can say "每日跑全历史；若实测超过预算，退化为按年/月分片轮转，而不是放弃全历史覆盖." But discipline 3 says expensive checks use sampling; local cheap so exhaustive. 
- (ii) weekly or monthly rotation; strata by year/quarter/source/sector; 5 anchors + rotated sectors; historical date sample. Not every day. Maybe "每日只跑当天；每周抽 1 个历史日期/板块轮换；每月覆盖各年段". Need be concrete. Let's propose:
  - external replay: daily? Existing sentinel already daily current date. For history: weekly job samples e.g. 7 historical dates (one per weekday or year/month strata) across rotating canaries; monthly ensure each year in retention gets at least one date. This is stratified + rotation. 
- (i) local: daily full history scan; or if too large, daily recent 90 days + weekly full history rotation. But "cheap => can exhaustive" so full.

Need Q2 "报几次": We can say:
- "一次运行一条汇总；明细进表，不逐行 critical log；新指纹才 critical；存量进 backlog 计数。首次上线：报一次 baseline 建立结果（存量 N 条，样本），此后只在 new>0 或 backlog 被处理/变化时报警。"
- "报给谁": daily pipeline owner/data quality dashboard, not committers.
- "避免永远亮红": fingerprint + baseline + separate new vs existing; backlog visible but not paging. Do not suppress entirely. If backlog remains, monthly escalation? Hmm.

Need mention "纪律 1": If only log critical and nobody reads, it's nonexistent. So history scan must write consumed output. Existing sentinel log-only is already suspect. But mechanism freeze no new gates. We can say "不新增闸" means don't make it fatal; but must be consumed by summary/dashboard. If no consumer, don't build.

Need maybe discuss "代理量当锚点会双向错" specifically for amount/volume. We must give bidirectional证伪条件. We'll include table:
- 漏报:
  1. same-factor scaling on amount and volume.
  2. amount and close scaled together, volume unchanged.
  3. missing/zero columns, ratio undefined.
  4. contamination only in close? Wait if close wrong but amount/volume right, local sees implied vs close mismatch -> catches. If contamination only in volume but amount also missing, miss.
  5. source-level unit bug that changes both amount and volume equally.
  6. if baseline is computed from contaminated history, contamination becomes normal.
- 误报:
  1. amount/volume = VWAP, close = close; legitimately differs.
  2. volume in lots vs shares, amount in千元/元, per-market conventions.
  3. adjusted close vs raw amount, splits/dividends.
  4. zero volume/suspension, IPO/no trade.
  5. outlier but real price move.
Need maybe "双向证伪条件" means if X is proxy for Y, ask X in both directions: If Y true, does X always true? No, list. If X true, does Y always true? No, list. Good.

Need maybe Q4 known bad sample for local structural: We need design "在什么输入下它必须红". Let's define exact fixture:
```
symbol='000001', date='2020-01-02', close=10.0, amount=10000.0, volume=1000.0  # implied=10, ok
inject: volume=100000.0  # ×100
```
If local criterion compares `amount/volume` to `close` with tolerance, implied=0.1, ratio 0.01, red. Also if comparing to historical per-symbol implied/close ratio baseline 1.0, regime break ×0.01, red. Good.
But note if amount in yuan, volume in shares, amount/volume=10. Yes.

Need maybe "known bad sample for external replay": same row plus external source returns close=10, volume=1000. It must red because local volume=100000 ratio 100x. Existing sentinel threshold >2x, red.

Need Q3 explicit: "把乙放进提交钩子，在共用工作树+多会话+库可能没挂载的环境里，它的 skip 会不会把没跑伪装成通过？" Answer: Yes. Because pytest skip exit 0, pre-commit FATAL only fails on nonzero. Even if hook parses output? It likely doesn't. So skip = pass. To补: no skip; use fail or write status. But if you make it fail when DB unavailable, it blocks everyone's commits due environment. Therefore don't put in pre-commit. For nightly, DB expected; if unavailable, mark measurement unknown/red and consume. Good.

Need Q3 "量具甲" maybe also has risk: if added to pre-commit, it runs for everyone. Pure, ms, no outside repo, safe. But pre-commit reads outside repo files; shared worktree; but 甲 no DB. It may still be okay. However if pure function is dead, it doesn't matter. Need mention "它只证明函数本身没回归，不证明生产输出使用了该口径". This addresses discipline 2 "区分它跑了与它出现在被消费输出里".

Need Q6 maybe mention "amount 与 volume 是否同量纲/缩放我没核" is a gap, not a fact; but if you ask self-test wrong, maybe this unverified assumption is most likely wrong? Actually they said ⚠ "amount 与 volume 是否同量纲/同缩放我没有核" — that's explicitly not checked. But Q6 asks "哪一条最可能是我自测错了" in the "已实测的事实" — the fact says "我没有核" which cannot be self-tested wrong. So not that.

Need maybe answer "机制冻结" in Q1/Q3: do not add new gate. For A history, don't make it fatal. For B乙, don't put in pre-commit. For甲, adding to pre-commit may be gate extension. We need explicitly say: If freeze active, treat adding 甲 to pre-commit as mechanism change requiring trigger: trigger is known bad sample/mutation red; after adding, freeze again. No new CI/pre-push. For B, measurement job is not a gate, so allowed if it writes fields.

Need maybe mention "半个修复比没有修复更误导": For B乙, skip in pre-commit is half fix. For A local only without external, half fix because misses same-factor scaling. So do both or clearly label limitation. For B甲 without production call site, half fix. We'll state.

Now final answer. Need ensure not too long but covers. Desired oververbosity 5. We can use bullets and tables. Need answer in Chinese. Let's draft.

Potential final:

```
先复述我读到的约束
...
```

Then Q1-Q6.

Let's write carefully.

Q1 detailed:

"结论：两条都做，但不是同一层。"
- (i) 本地结构判据 = 全历史扫描/分诊。它便宜，应该穷举。负责：发现 close/amount/volume 三列之间的比例制度变化、单边缩放、跨日期同 symbol 的隐含均价断裂。输出候选异常，不直接定性为外部源单位 bug。
- (ii) 外部源抽样重放 = 锚点/校准。昂贵，按分层轮转抽样。负责：绝对单位真值；检测 (i) 的漏报，尤其 amount 和 volume 同倍缩放；校准 (i) 阈值；验证抽中的历史日期。
- 频率： (i) 每日流水线运行，初次全历史，之后仍全历史或按年分片轮转（若成本实测不可接受）。 (ii) 每周/每月历史抽样，按年份/板块/源分层，canary 轮换；不是每次提交、不是每天全量。 Existing current-day external sentinel remains daily.
- 双向证伪:
  X = amount/volume vs close/history anomaly. Y = unit/scaling bug.
  Y=>X? 否: same-factor amount+volume; amount+close scaled; missing/zero; etc.
  X=>Y? 否: VWAP vs close, lots/shares, adjusted close, splits, suspension, etc.
  Therefore local alone not sufficient; external replay needed.

Q2:
- Report one summary per run; detail table. Initial baseline: one report. Subsequent: critical only new fingerprints. Existing backlog visible as backlog metric with owner/deadline, not repeated red.
- Who: data owner/daily pipeline dashboard/on-call; not committers.
- Avoid always red: fingerprint, baseline, new vs existing, bounded samples. Do not suppress backlog. No new fatal gate due freeze; if new recent incident maybe issue.

Q3:
- 甲: yes to existing pre-commit/test path if hermetic; but only unit lock. To be production guard, wire function into production/measurement job and consume output. If no call site, mark dead-code lock.
- 乙: no pre-commit. Nightly measurement job (c). Yes skip disguises not-run as pass. Fix: status field db_available, unavailable => red/unknown, not skip; remove pytest skip. If DB not guaranteed, fail job or write unknown; don't block commits. Known bad via fixture/test DB.

Q4:
- A done: command and output consumed; known bad sample volume×100; external replay known bad; controls for false negative/positive.
- B甲 done: pytest red on mutation; B乙 done: measurement job with unexpected_count; DB unavailable red/unknown.

Q5:
- A: do history but as measurement/backlog, not new gate. If no consumer, don't.
- B: 甲 only half; 乙 don't wire to pre-commit; only measurement job if owner/consumer. Otherwise noise/fake green. Falsifiable criteria.

Q6:
- C wording "only one automated path" most likely wrong; daily pipeline is automated. Should say only one automated test/gate path. Second candidate B call sites zero due dynamic.

Need ensure Q1 "选哪条" maybe answer "两条都要". Good.

Let's also mention "守卫必须拿已知坏样本喂一遍" in Q4. We'll include exact sample.

Potential issue: In Q4 for gauge甲, "known bad sample must red" — if unit test expects function detects bad, it will be green. Need phrase carefully: "已知坏样本喂给被保护的生产路径/测量 job，必须使该 guard 变红；对于纯函数回归锁，红来自于把函数实现回退到旧 bug 的 mutation test。若只喂给函数并断言 detects=True，那只是函数行为测试，不是 guard 红." This is important. The user discipline 2 says distinguish "it ran" vs "it really appears in consumed output". We should explicitly say: For 甲, the guard is the pytest assertion. To prove it can go red, do a mutation: swap columns or return clean; pytest must fail. The known bad sample is the input to the mutated implementation. For production measurement, known bad row must make consumer summary red. Hmm.

Let's formulate:
- 甲 done: The test file contains a negative-control case that fails if the pure function's known bug is reintroduced. Reproducible: run `pytest ...`; then apply a one-line mutation reverting the bug; run again, must fail. This satisfies "会红". If you only run clean cases and they pass, not enough.
- 乙 done: The job output on fixture with known bad row must have `unexpected_count>0`; the consuming summary must render red. If DB unavailable, output `status=unavailable`; consumer red/unknown. If it still skips, not done.

Need maybe mention "已知坏样本" for A local: exact row. Good.

Let's also mention "代理量双向" table maybe concise.

Now final. Ensure not too verbose but complete. We have 6 questions. We'll use headings.

Let's write final in Chinese.
