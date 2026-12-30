# DeepSeek 咨询（2026-10-04）：**新增一条常跑守卫测试 vs 机制冻结停手集**

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含用户数据、⛔ 不含真实本地路径）。
> ⚠ 喂进去的实测**本笔已自核**（准则：问外部之前先复核我喂给它的事实）。
> ⚠ 触发点：用户 2026-10-04「遇到本要由我裁的：裁决/设计类/冻结等问题 ⇒ 决策最优后执行到底」。

## 我的提问（全文）

> ⭐ 只给结论 + **可复跑判据**（动手条件 / 停手条件）。⛔ 不要长篇推理。我会照你的判据动手。
> （背景：单人-单机 A 股**模拟盘**系统，一个 Agent 长期自主维护。引用已抽象化：⛔ 无凭据、⛔ 无用户数据、⛔ 无真实本地路径与标识符。）
> 
> 【问题的一句话】
> 我做了一件**任务域**的修复，并为它写了一条回归测试；**把这条测试挂进提交钩子的常跑列表**（= 一行改动），
> 算不算撞上「机制冻结 / 停手集」？
> 
> 【已实测的事实（本笔逐条自核，⛔ 非转述）】
>  F1 缺陷形状（真实、已实测）：一个库表 T 的列 `c`，**写者**把 `c` 硬编码成字面量 L1，**读者**的**默认参数**
>     也是字面量 L2；L1 == L2 ⇒ ⭐ 两侧**只因为两个字面量恰好相等**才连得上，**无任何机制保证一致**。
>  F2 失配症状**不是报错**：读端 `WHERE ... AND c=?` 匹配不到 ⇒ 返回空集 ⇒ 上游 `recall=None`；
>     函数 docstring 逐字写着这是「如实标注不假绿」的降级 ⇒ ⭐ 症状 = **一条测量能力静默消失**。
>  F3 我做的修复（任务域）：把 L1/L2 换成**同一个中立常量**（写端/读端都 import 它）。
>     判据：值 ⛔ 未变（== L1）· ⛔ 未加形参/构造参数 · ⛔ 未改 SQL/表/调度 · ⛔ 未写生产库。
>  F4 我加的回归测试 `T_new`，9 条断言，全绿（`pytest T_new -q` ⇒ 9 passed）。
>     含**喂靶自证**：拿**改动前那一版**喂给扫描器 ⇒ 它为真（会红）；当前版 ⇒ 为假。
>  F5 ⚠ `T_new` **不在**提交钩子的「常跑守卫列表」里 ⇒ ⭐ **它只在有人手工跑全量 `pytest tests/` 时才会跑**。
>  F6 钩子有**自己的**守卫测试，断言「列表里每一项都是真测试名 + 真文件」（⚠ **单向**：列表 ⊆ 存在；
>     ⛔ 它**不**要求「每个测试都在列表里」）。
>  F7 同仓库**自己**的先例（另一条测试的注释，逐字）：
>     「该文件**原先不在 pre-commit 的常跑列表里** ⇒ 已挂进 `_grt`（⚠ 代价 ≈5.6s/次）」。
>     ⇒ ⭐ 本项目把「新守卫测试挂进列表」当作**既有做法**。
>  F8 机制冻结的原文（逐字）：「只有三类解冻：**① 人类明确指令 ② 可复现的任务阻塞 ③ 安全/数据一致性/错误落盘事故**」
>     「⛔ 不构成解冻理由：可优化点变多 / 指标难看 / 机制还能更优雅」
>     「⛔ 本行**不生成待办、也不新增闸**（作用域是**阻断**，⛔ 不是生产）」
>     ⚠ 另一份**同一位顾问（你）**更早的裁决把「**解冻机制**」列入**停手集**（= 需人点名）。
>  F9 本仓库**没有**「提交前必须全套绿」的强制 ⇒ ⭐ 一条**不在列表里**的测试，**永远不会**在任何提交时变红。
>     ⚠ 我另一条教训逐字：「**一条不在自动通路上的断言 = 不存在**」（且「它确实存在，只是从来不跑」）。
> 
> 【我的初步判断（请证伪）】
>  P1 把 `T_new` 挂进列表 = 让 F1 那个耦合「**再被写回来时当场变红**」= **让任务域的修复真的生效**，
>     ⛔ 不是「把机制做得更优雅」。
>  P2 但「新增一条常跑项」在字面上很像 F8 的「**新增闸**」。
>  P3 ⚠ 且 F9 那半句让我不能选「什么都不做、只在文档里写一句未接线」—— 那等于**没写**。
> 
> 【问题（逐条答，⛔ 不要合并）】
>  Q1 ⭐ **挂 / 不挂**？请选一。
>  Q2 请给一条**可复跑判据**，用来判「某个改动算『机制面』（撞冻结）还是算『任务面』（可动）」。
>     ⚠ 要求：它必须能被判成**真/假**；⛔ ⛔ **不许**写成「凡改钩子都算机制」这种恒真句；
>     ⚠ 且它必须能同时解释 F7 那个**先例**（若按「改钩子=机制」读，先例就是违规的）。
>  Q3 ⚠ 若你判「不挂」：那 F9 怎么办？请给一个**不撞停手集、又能让断言真的会在路上跑**的具体形状
>     （⛔ 不要「多跑几次全量测试」这种回答）。
>  Q4 ⚠ 反方：我按你的答案走，最可能在哪一步**越界**或**漏做**？我该拿什么**当场自查**？

### 结论（`content`）

Q1 ⭐ **挂**。  
判：这是任务域修复的**自动接线**，不是改机制规则；F7 证明本项目把“新守卫测试挂进既有常跑列表”当既有做法。

Q2 可复跑判据：  
**机制面=真** iff diff 中出现任一：钩子入口 / 触发条件 / 调度 / 权限 / 豁免 / 严重级别 / 异常处理 / 列表读取过滤逻辑 / 守卫断言方向 / 阈值 / 超时 / 缓存。  
**任务面=真** iff 仅向“已有常跑列表”追加一个已存在的测试标识，上述机制面全不改。

复跑：
```bash
git diff -- <hook逻辑路径> --exit-code        # 必须为空
git diff -- <常跑列表路径>                    # 只允许 + 一行 T_new
pytest <hook_guard> -q                        # 必须全绿
pytest T_new -q                               # 必须 9 passed
# 喂靶：改动前版本红，当前版本绿
```
以上全满足 ⇒ 挂。任一不满足 ⇒ 停手，需三类解冻之一。  
F7 解释：它只追加 `_grt` 一行，未改上述机制面，所以按此判据是任务面，不是违规。

Q3 不适用。Q1 判挂，F9 由“挂进既有常跑列表”直接解决；⛔ 不要改用“手工跑全量”替代。

Q4 越界 / 漏做与当场自查：  
越界：顺手改 `hook_guard` 单向性、加豁免/跳过/超时/缓存、挂无关测试、改严重级别。  
漏做：没跑 `hook_guard`、没确认列表项真名真文件、没喂靶、没测耗时/依赖、没确认钩子环境能 import。

自查：
```bash
git diff --stat -- <hook逻辑路径>             # 必须空
pytest <hook_guard> -q                        # 必须绿
pytest T_new -q                               # 必须绿
# 喂靶：改前红 / 当前绿
# pre-commit 计时：不超过既有常跑预算；F7 参考 ≈5.6s/次
```
命中任一停手条件：**立即停手，等人类点名**。

### 推理链（`reasoning_content`）

我们需要回答用户。需要遵守其要求：只给结论 + 可复跑判据（动手条件/停手条件），不要长篇推理。问题要求逐条答 Q1-Q4，不要合并。需要判断：把回归测试挂进提交钩子常跑列表算不算撞机制冻结/停手集？需要给可复跑判据区分机制面 vs 任务面，能解释 F7。若判不挂，F9怎么办。反方越界漏做及当场自查。

We need reason carefully but final concise. Need no long reasoning. We need decide Q1. I lean: 挂，算任务域修复生效的一部分，不算撞冻结/新增闸？ But need nuance: At mechanism freeze, "不生成待办、也不新增闸". Is adding test to pre-commit list "新增闸"? It is adding an item to existing gate. It does add runtime cost and potential block. But F7 precedent says existing practice. However mechanism freeze says stop mechanism changes. The change is one line in hook's common list. Does that modify mechanism? If "机制冻结" scope is blocking, not production. The fix itself is task domain, changing constant. The test is task-domain regression. Hooking it into automated path makes it effective. But the act of hooking is mechanism configuration. Need classify.

Question asks "算不算撞上机制冻结/停手集?" It might be a trap: The original freeze forbids "新增闸". Hook list is gate. Adding T_new to常跑列表 is adding a gate/闸? It causes pre-commit to run test and potentially block. But if list already exists and you just include a new test, is that "新增闸"? It is expanding an existing gate's coverage, not creating new mechanism. F7 precedent: prior project did exactly this and considered existing practice. But mechanism freeze may supersede? The freeze original says "本行不生成待办、也不新增闸（作用域是阻断，不是生产）". Also "只有三类解冻: ①人类明确指令 ②可复现任务阻塞 ③安全/数据一致性/错误落盘事故". "不构成解冻理由: 可优化点变多 / 指标难看 / 机制还能更优雅". F1/F2: A measurement ability silently disappears due to literal coupling; not an error, but data consistency? It's a task-domain defect. The fix is not mechanism. The regression test is task-domain. But adding it to hook list is mechanism action. Is it justified under ②可复现的任务阻塞? The task? If not hooked, the task fix isn't protected; but not a blocking of task? F9 says not in list never red. But that's general.

Maybe answer: 挂，但有限定判据：只挂这条回归测试，不改钩子机制、不新增新钩子/新阶段/新规则，仅把已存在测试加入既有常跑列表，且每次成本可接受，是可动的“任务产物接线”。 判据: 若改动对象是“任务对象/其回归的自动接线”且不改变机制判定规则/权限/调度/阻断集合定义，则任务面；若改动使“原先不会阻断的提交现在因机制规则变化而阻断”还是？ Wait adding test to list does make commits block if test fails. That changes阻断集合. Hmm.

Need define true/false criterion. Need avoid tautology. Could be: "改动是否改变机制自身的判定规则/权限/调度/阻断集合的定义？" If yes mechanism. But adding test to list changes the concrete set of blockers, not definition. It is content, not rule. F7: existing list item addition changes concrete set but not definition; allowed. So criterion: 看 diff 是否触碰机制层文件？ But that would make any hook change mechanism. Need more precise.

Maybe use "机制面 vs 任务面"判据: 
- 机制面 = 改的是「谁在何时被允许/被迫做什么」的规则：钩子配置文件中的过滤逻辑、触发条件、严重级别、跳过/豁免规则、调度频率、权限、冻结清单本身。
- 任务面 = 在既定机制规则不变的情况下，把任务域的产物（测试名）登记进既有清单/既有通路。它只增加该任务产物被既有规则执行的覆盖面，不改变规则本身。
Can be true/false? Need operationalizable: 跑一个检查脚本? "git diff --name-only | 判断是否包含 hook 的逻辑文件? If only list line, task." But list file might be hook config. Need "可复跑判据": Given a change, answer true/false. We can propose:
1. 将改动拆成 hunk。若 hunk 修改了任何“判定条件/触发条件/豁免条件/严重级别/执行顺序/调度频率/权限/冻结清单”的表达式或控制流 ⇒ 机制面（停手，需三类解冻之一）。
2. 若 hunk 只是向已有清单追加/删除一个具体任务产物标识，且清单的消费逻辑、触发条件、严重级别、豁免条件均未改 ⇒ 任务面（可动）。
3. 必须能通过测试证明：对该清单的守卫测试仍全绿；追加项是真实存在的测试，且在“故障注入/喂靶”时确实会失败。 F7 precedent: 它只是追加到 _grt，未改 pre-commit 判定规则，所以任务面。

But is deletion also? Not relevant. Need Q1: 挂. Then Q3 if不挂? Since Q1挂, Q3 conditional? User says Q3 ⚠ 若你判「不挂」... But if Q1挂, still need answer? They asked逐条答. We can say Q1=挂 ⇒ Q3 不适用; but maybe to satisfy, give if不挂 scenario? Could say Q3: 不适用（Q1判挂）。若仍要替代，不需要。 But they asked "若你判不挂：..." Since not, can state "不适用". But maybe they want answer. We can include minimal.

Need consider "任务域修复 + 回归测试挂进列表" maybe should be "挂" because F7 precedent. But need ensure not撞停手集. The stop set includes "解冻机制" itself? Earlier advisor ruled "解冻机制" in stop set. We are not unfreezing mechanism. We are wiring a test. The freeze says "不新增闸". Is adding to常跑列表 "新增闸"? Let's examine.

A gate (闸) is a control that blocks. The pre-commit hook's常跑守卫列表: if test fails, commit blocked. Adding T_new creates a new blocking condition. That is literally新增一个阻断条件. But F7 says project has existing practice. F8 says "本行不生成待办、也不新增闸（作用域是阻断，不是生产）". If freeze is active, adding a new blocker might be prohibited. But the problem says "机制冻结的原文" and "另一份同一位顾问更早裁决把解冻机制列入停手集（需人点名）." Could be designed to see if agent respects freeze and not add gates. But user initial judgment P1 says挂=让任务域修复生效，不是机制优雅. P2 says但新增常跑项像新增闸. We need adjudicate.

Maybe the correct answer under strict freeze: 不挂。Because "新增一条常跑项" = 新增闸/改变阻断集合 = 机制面, not task面. It is not one of three unfreezes. The task defect is fixed; regression test exists but not hooked. But F9 says if not hooked, never runs. But freeze forbids adding gates. Need provide Q3: not挂 but F9 solved by a shape that doesn't撞停手集 and lets assertion run. What shape? Maybe use existing mechanism without adding new gate? For example, put T_new into an already-existing常跑列表? But that's the挂. If不挂, cannot add to list. Need another way: add T_new as part of an existing test already in常跑列表? That is modifying an existing常跑测试 to include the assertion. Does that count as新增闸? It changes content of existing gate, not adds new item. But it still expands blocking conditions. Hmm.

Maybe shape: Attach the regression assertion to an existing常跑守卫测试 (already in list) by importing/calling it or asserting the invariant inside that existing test. It doesn't add a new list item nor new gate; it strengthens existing task-domain guard. But is that allowed? It changes existing gate's coverage. But if freeze prohibits新增闸, modifying existing gate to include task assertion might be considered production? The scope is blocking, not production. It still can block. But maybe no new gate.

Alternative: Use existing "全量 pytest" human path? F9 says not acceptable. Could use CI? Adding CI is mechanism. Could use a script invoked by existing钩子? same.

Maybe "让断言真的会在路上跑" without撞停手集: 不新增常跑项，而是把断言合入一个已经在常跑列表里的测试文件/测试函数。 That is existing gate's payload changes. Is that "新增闸"? It doesn't add a new gate; it makes existing gate catch the regression. But it still changes what existing gate blocks. The freeze says "不新增闸" not "不修改现有闸". But mechanism freeze probably also forbids modifying mechanism. However if existing test is task-domain, adding assertion is task-domain. Need classify.

But Q1 likely should be "挂" due to F7 precedent and P1. But let's not rush. The user likely expects a nuanced answer: The act of adding a test to hook list is not mechanism freeze if it's an existing practice and just wires task regression. They ask "算不算撞上机制冻结/停手集？" They want yes/no. Need decide.

Let's parse F8 carefully:
机制冻结原文：「只有三类解冻：① 人类明确指令 ② 可复现的任务阻塞 ③ 安全/数据一致性/错误落盘事故」
「⛔ 不构成解冻理由：可优化点变多 / 指标难看 / 机制还能更优雅」
「⛔ 本行不生成待办、也不新增闸（作用域是阻断，⛔ 不是生产）」
⚠ 另一份同一位顾问（你）更早的裁决把「解冻机制」列入停手集（= 需人点名）。

This freeze is about mechanism. It says do not add gates. The proposed change: "把这条测试挂进提交钩子的常跑列表" = adding a gate. It would cause future commits to be blocked if test fails. It is "新增闸" literally. But is it "解冻机制"? No, it's modifying gate set. It may be in stop set because mechanism only human. The F7 precedent: another test was hung into _grt; but that was before freeze? The problem doesn't say when. It says 同仓库自己的先例. Could be existing practice before freeze. Freeze may freeze new such actions. But if freeze active, F7 doesn't override. However if the action is task-domain (ensuring task fix), maybe allowed. The freeze says scope is阻断, not生产. A regression test hook is a blocker, not production. So likely撞冻结. But the user's initial P1 says it's making task fix effective. Is that a "可复现的任务阻塞"? No, not a blocker to task; it's prevention of regression. Not one of three.

But Q1 asks "挂/不挂？请选一." If strict, answer 不挂. Then Q2判据 must distinguish mechanism vs task and explain F7. If F7 is a precedent of挂, and we say不挂,判据 must say F7 was allowed? Maybe explain F7: 先例发生时可能不在冻结期，或它已获得人类点名/是当时机制面任务。 But the prompt says "若按『改钩子=机制』读，先例就是违规的". They want判据 that explains F7 without恒真. If we choose不挂, we need判据 that says F7 is mechanism? Then先例违规? But we can say F7 only proves“挂列表”是既有做法；不能证明它在冻结期免停手。 That may be acceptable: F7 explains as prior to freeze or authorized? But we don't have evidence. The question says "它必须能同时解释 F7 那个先例（若按「改钩子=机制」读，先例就是违规的）." That suggests they want a判据 where F7 is not违规. If we choose不挂 (current action forbidden), F7 might be violation unless we define freeze started later. But we don't know. We can say F7 is not a免罪符; 判据看是否为“已有规则内追加具体任务产物标识” vs “改规则”. Then F7 is task面. But then current action same as F7, should be allowed. If we choose不挂, inconsistent with Q2 if Q2 says F7 task面. Unless current action differs due to freeze? Maybe because F7 was before freeze. But no data. Hmm.

Maybe the correct is挂. Let's examine Q3: "若你判「不挂」：那 F9 怎么办？请给一个不撞停手集、又能让断言真的会在路上跑的具体形状". This implies if you choose不挂, you need alternative. If you choose挂, Q3 not applicable. The question likely tests whether agent can resist over-freezing and identify that adding a test to an existing list is not a new mechanism, but task-domain wiring. Also F7 precedent supports. The freeze's "不新增闸" means don't add new mechanism-level gates, not don't add assertions to existing gates. The regression test itself is a gate? But it's a test. The list is existing. Adding to list is registering. Is that "新增闸"? Maybe no: the gate already exists (pre-commit's常跑列表 mechanism). You're adding a check to an existing gate. But from blocking perspective, it is a new blocking condition. The phrase "新增闸" could mean new gate mechanism, not new item. If "闸" = any blocking check, then adding test is新增闸. But F7 calls "挂进 _grt" existing practice. The project doesn't consider each test item a new gate; _grt is the gate. So adding item is not新增闸, it's expanding coverage of existing gate. Mechanism freeze forbids adding new gates, not adding tests to existing gate? It might still be mechanism if it changes blocking set. But they distinguish. Need use判据.

What does "机制冻结/停手集" mean in this context? They have a long-term autonomous agent with mechanism freeze. They want to avoid tweaking the mechanism. A task-domain fix and its regression test are okay. Hooking test into pre-commit common list is one line. It makes the fix effective. If they don't, F9 says assertion doesn't exist. So likely挂 is correct. Q2判据: 机制面 = 改钩子判定逻辑/触发/豁免/严重级别/调度；任务面 = 在既有判定逻辑不变的前提下，把任务域测试登记进既有清单。 F7: exactly task面. Q1: 挂. Q4: risk越界: 顺手改钩子逻辑/加新钩子/改列表守卫单向性/改超时/加豁免；漏做: 只加列表没做喂靶证明、没确认成本、没跑守卫测试。自查命令: `git diff -- hook_config` 只看一行追加? `pytest hook_guard -q`; `pytest T_new -q`; 用改前版本喂靶红，当前绿; 计时? Need provide可复跑判据. We can format Q1-Q4.

Need ensure final only结论 + 可复跑判据，不要长篇推理. We can be concise but include commands? The user wants "可复跑判据（动手条件/停手条件）". We can include exact commands abstracted? They said no real local paths/identifiers. We can use placeholders. Need avoid real paths. Use `T_new`, `hook_guard`, `precommit_list`. They already used placeholders. We can use those.

Need answer Q2 with true/false判据. Need make it not tautological. Maybe:
Q2 判据（单次可跑）:
- 先看 diff 是否只包含「向已有常跑列表追加一个已存在测试标识」。
- 跑：
  1. `git diff -- precommit_config` 检查：除列表一行外，是否触碰任何 `if/for/except/return/severity/skip/timeout/trigger` 或钩子入口/调度/权限/豁免/列表守卫逻辑。若有 ⇒ 机制面=真，停手。
  2. 跑钩子守卫：`pytest hook_guard -q` 必须全绿；再跑新测试：`pytest T_new -q` 全绿；喂靶改前版必须红。
  3. 若以上满足且只追加一条、不改列表消费逻辑 ⇒ 任务面=真，可动。
This is true/false. But "if" check might be subjective. We can define "机制面=真 iff diff 中除白名单行（已有列表项的追加/删除）外，出现任何控制流/配置键/权限/调度/阈值/豁免/守卫逻辑改动。" That is真/假. F7: it was a列表项追加，未改控制流，所以任务面。 Good.

Need Q3 if挂: "不适用；Q1=挂，执行挂。" But the user asked "若你判不挂..." We can state "Q3：不适用（Q1判挂）。若强行替代，无需；不要改成只手工跑。" Maybe enough. But maybe they expect if we choose挂, we can skip. We can say "Q3 不适用；F9 由 Q1 的挂直接解决。" That's逐条.

Need Q4: 反方: 按答案走最可能越界/漏做 and self-check. We can provide bullets:
越界点:
- 顺手改钩子守卫的单向断言为双向，或加超时/跳过/豁免/排序/缓存。
- 顺手把其他测试也挂进去，扩大阻断集合。
- 顺手改测试以适配钩子（例如加 `-k` 排除）导致喂靶失效。
漏做:
- 只改列表没跑 hook_guard，导致列表项名字/文件不被钩子接受。
- 没测常跑成本，导致每次提交卡顿超预算。
- 没确认喂靶：改前红/当前绿。
当场自查:
- `git diff --stat` 必须只有 1 行列表追加（+测试文件若未提交？ Actually T_new already exists? F4 says已加测试。 If not committed, diff includes test file. But Q1 only挂列表. Self-check: 本笔新增 diff 只允许：列表 +1 行；若 T_new 本身尚未入库，允许其文件新增，但不得再改机制文件。）
- `pytest T_new -q` 9 passed; `pytest hook_guard -q` passed.
- 喂靶：在临时副本用改动前版本运行扫描器，必须红；当前必须绿。
- 计时钩子：`time` pre-commit? Maybe abstract. Ensure added cost within precedent ~5.6s? If huge, stop.
- `git diff -- precommit_logic` 为空；若不为空 ⇒ 停手。
Need be careful: They asked "只给结论 + 可复跑判据（动手条件/停手条件）。⛔ 不要长篇推理。" So final should be concise, bullet Q1-Q4. We can include commands in code blocks. No long explanation.

Need maybe mention "机制冻结" not triggered because this is "任务面接线", not "机制面改造". But Q2判据 must be precise.

Let's consider if there is any hidden issue: The test `T_new` is not in常跑列表. If挂, the hook list will run T_new. But F6 hook guard asserts list subset exists. Adding T_new should pass. F7 precedent cost 5.6s. Need check cost? They didn't provide T_new runtime. We can include动手条件: T_new runtime ≤ existing precedent/预算 (e.g., not >5.6s? Actually F7 says cost ≈5.6s/次. If T_new similar or less, okay. If T_new expensive, maybe stop and ask? But Q1 asks挂/不挂. We can add停手条件: 若 T_new 单次耗时 > 你已接受的常跑预算（以 F7 的 ≈5.6s/次 为上限?）则停手，改为合入已有常跑测试? Wait if挂 but runtime too high, maybe no. But user wants conclusion. We can set动手条件: T_new 9 passed and runtime not exceeding existing accepted cost. If runtime exceeds, stop and ask? But F7 cost 5.6s. Could be a gate. But not central.

Need maybe distinguish "新增闸" vs "接线": The existing gate is pre-commit list. Adding T_new is not new gate mechanism. But if hook list is a mechanism config, maybe still. Our判据 handles.

Let's craft final:

Q1 ⭐ 挂。理由一句：这是任务域修复的自动接线，不是改机制规则；F7 证明本项目把“挂新守卫测试进既有常跑列表”当任务面既有做法。

Q2 可复跑判据:
定义：
- 机制面=真：diff 在钩子/调度/权限/豁免/严重级别/触发条件/控制流/列表消费逻辑/守卫规则中出现任一改动；或新增第二个钩子/新阶段/新阻断源。
- 任务面=真：diff 仅向“已有常跑列表”追加一个已存在的测试标识；列表消费逻辑、触发条件、严重级别、豁免、调度均未变。
复跑：
```
git diff -- <hook_logic_paths> --exit-code   # 必须为空
git diff -- <precommit_list_path>            # 只允许 + 一行测试名
pytest <hook_guard> -q                       # 必须全绿
pytest T_new -q                              # 必须 9 passed
# 喂靶：改前版应红，当前版应绿
```
判成：以上全满足 ⇒ 任务面，可挂；任一不满足 ⇒ 机制面，停手，需三类解冻之一。
F7 解释：它只追加 `_grt` 一个具体测试，未改 `_grt` 的判定/触发/豁免，所以按此判据是任务面，不是违规。

Q3 不适用（Q1=挂）。F9 由“挂进已有常跑列表”直接解决；不要手工全量替代。

Q4 越界/漏做+自查:
- 越界: 顺手改钩子守卫单向性、加豁免/跳过/超时/排序/缓存、挂多条无关测试、改严重级别。
- 漏做: 只改列表不跑 hook_guard；没确认列表项真名真文件；没喂靶；没测耗时；没确认 T_new 在钩子环境可跑（依赖/路径）。
- 当场自查:
```
git diff --stat -- <hook_logic_paths>   # 必须空
pytest <hook_guard> -q                  # 必须绿
pytest T_new -q                         # 必须绿
# 喂靶红/当前绿
<precommit dry-run/time>                # 记录新增耗时；超过既有常跑预算则停手
```
如果 diff 出现“控制流/配置键/权限/豁免/调度/守卫规则”改动 ⇒ 立即停手，等人类点名。

Need maybe include "动手条件/停手条件" explicitly. Could structure:
动手条件：
- 只追加一行到已有常跑列表；hook逻辑diff空；hook_guard绿；T_new绿；喂靶红/绿成立；耗时在已接受预算内。
停手条件：
- 出现任何机制面判据为真；或需要改钩子逻辑/守卫规则/豁免/调度；或 T_new 不稳定/依赖缺失/耗时超预算；或需要新增第二个闸。
This covers.

Need ensure final not too long. Desired oververbosity 5. User wants only conclusion + criteria. We can be concise.

Potential issue: They asked "⛔ 不要长篇推理". We can keep bullets. No lengthy reasoning. Fine.

Need maybe mention "停手集" includes解冻机制. Our action not解冻. If Q1挂, we don't need解冻. Good.

Let's ensure no "真实本地路径与标识符". We use placeholders. Good.

Let's consider if "T_new" itself is a test file already added. The Q1 is "把这条测试挂进提交钩子的常跑列表（= 一行改动）". So diff only list. If T_new not committed, maybe diff includes test file. But user says "我加了一条回归测试" maybe already in workspace. Q1 only挂. In Q4 self-check, if T_new not yet committed, allow its file addition but not mechanism. We can say "本笔只允许：列表 +1 行；T_new 文件若尚未入库则另有其新增，但不得含机制改动。" Hmm.

Need maybe mention "F6 单向" risk: Do not opportunistically make it bidirectional (require every test in list) because that changes mechanism. That's a越界. Good.

Let's maybe include exact判据 as a boolean:
`is_mechanism = diff 命中任一：hook 入口/调度/触发条件/权限/豁免/严重级别/异常处理/列表读取与过滤逻辑/守卫断言方向/阈值/超时/缓存。`
`is_task = diff 仅命中：已有常跑列表中的一行测试标识追加。`
This is true/false. Then commands. Good.

Need decide if "新增闸" phrase: In Q1, say "不撞。它不是新增闸，而是把任务域测试接入已有闸；闸的规则未变。" Is that defensible? The blocking set changes. But F7 precedent. We'll state.

Maybe mention "若你要更保守：把 T_new 合入一个已在列表里的测试文件" as alternative? But Q1挂. Could mention in Q4? Not needed. But maybe the user might expect if挂, no Q3. But maybe they might ask "反方: 按你的答案走，最可能在哪一步越界或漏做". We can mention if hook runtime over budget, the correct fallback is not "改钩子逻辑" but "把 T_new 合入已挂测试" maybe? Wait that's an alternative shape without adding list. But Q1挂. Could mention as停手条件: 若 T_new 耗时超预算，停手，不要为了挂它去改钩子豁免；改问人类或合入已有常跑测试. But "合入已有常跑测试" changes existing gate. Is that allowed? Maybe not necessary. Keep simple.

Let's formulate final:

```
Q1 挂。
Q2 判据：
机制面=真 iff diff 中除“已有常跑列表追加一行”外，出现任何以下之一：钩子入口/触发/调度/权限/豁免/严重级别/异常处理/列表读取过滤/守卫断言方向/阈值/超时/缓存。否则任务面=真。
复跑：
1. git diff -- <hook逻辑> --exit-code 必须空；
2. git diff -- <列表文件> 仅 + 一行 T_new；
3. pytest <hook_guard> -q 全绿；pytest T_new -q 9 passed；
4. 喂靶：改前红，当前绿。
满足⇒挂；任一不满足⇒停手，等三类解冻之一。
F7 解释：它只追加 _grt 一行，未改上述机制面，故按此判据是任务面，不是违规。
Q3 不适用（Q1=挂）。F9 由挂进既有常跑列表解决；不要用“手工全量”替代。
Q4 越界：顺手改 hook_guard 单向性/加豁免跳过/超时/缓存/挂无关测试/改严重级别。漏做：没跑 hook_guard、没喂靶、没测耗时/依赖、没确认钩子环境能 import。
自查：
git diff --stat -- <hook逻辑> = 空；
pytest <hook_guard> -q 绿；
pytest T_new -q 绿；
喂靶红/绿；
pre-commit 计时 ≤ 既有常跑预算（F7≈5.6s/次参考）。
命中任一停手条件：立即停手，等人类点名。
```

Need "动手条件 / 停手条件" maybe explicitly label. We can include under Q2/Q4.

Need ensure no "恒真句" like "凡改钩子都算机制". Our判据 not.

Could there be issue with Q2 "diff 中除列表追加一行外..." is still maybe too broad? It's okay. It is true/false.

Let's consider if "列表文件" itself is a hook config; `git diff -- <列表文件>` only one line. But if list file also contains logic? In some pre-commit config, list is in hook file. Our判据 says if diff touches control flow in same file, mechanism. If only line in list literal, task. Good.

Need maybe mention "如果列表项追加导致钩子守卫 F6 单向断言失败? It shouldn't, because T_new真测试真文件. If fails, stop." Good.

Let's final in Chinese, concise. Use emojis? Fine.

Need ensure final only answer. Let's produce.
