# DeepSeek 咨询（2026-10-01）：一条账本行该不该收口 + 闸门豁免表的正当用法

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。
> ⚠ 触发条件：用户长期授权「遇裁决/方向/设计 ⇒ 先分析 → 问顾问 → 深度思考 → 执行到底」；
>    而本条正是一次裁决，且一个**自动闸门当场投了反对票**。

## 我的提问（全文）

> 你是资深工程审计 / 配置管理专家。请**只给判断与可执行形状**，⛔ 不要复述背景、⛔ 不要泛泛而谈。
> 
> 【场景】单人维护、长期自动运行的研究系统。有一份「待办账本」（Markdown 表格，状态格的**首字符**是语义标记：
> 在办 / 待裁 / 已完成 …）。另有若干**自动闸门**跑在提交前。其中一道闸门专治一类病：
> **「被更早的审计否决过、却仍被标成完成」** —— 它的判据是
> `{审计投保留的条目} ∩ {账本首标记为完成类的条目}` 必须 **⊆ 一张人工维护的豁免表**（每条要写明理由）。
> ⚠ 该闸门文件自己注明：它**设计上就是允许有豁免项的**，因为实测「审计判保留」的条目里，
> 绝大多数**是审计当时的判据，后来被修好了** ⇒ 那叫「审计判据过期」，⛔ 不是「误闭」。
> ⚠ 该闸门还配了两条反向锁：豁免表里的条目若**已不在交集里**也要红（不让豁免累积）；
> 以及一条「拿已知坏样本喂进去必须变红」的自证测试。
> 
> 【具体情形】
> - 账本里有一行（下称**记 A**）。它列着 **4 件待裁事项**：
>   ① 一个阈值要「改成有意义的量级」**或**「明确标注：它在当前资金量级下不约束」；
>   ② 一个参数要「用上界」+ 标注它的名字只能表示一个**不可点识别**的乘积；
>   ③ 「产出改**三值** + 标明拒的是哪个口径」；
>   ④ 某个常数与设计文档里的模型**差 100 倍**。
> - 更早一次审计对**记 A** 投「保留」，理由逐字只有一句：「**四条待裁项全部仍然开**」。
> - 那次审计之后，一次**已被人类点头**的「改格即可」订正把 ③ 记为「**已在设计文档里逐字落地**」、
>   把 ④ 记为「不对齐，改为记『待防的未来路径』」，并把该行的**残余登记为 ① + ②**。
> - 其后我实测发现：④ 牵涉的那条代码路径**在真实链路上是会跑的**（此前一行人以为它被某个
>   「短路参数」挡住了；实测那个短路只覆盖了另一条链路，这条链路上该参数取默认值 ⇒ 它跑）。
>   于是同一行当天追加一条：「**本条不闭 —— 四个数的处置要按『活路径』重判**」。
> - 今天（更晚）我逐条重判：
>   · ① 在实现代码里**确实已标注**（我读了那个模块全文，有专门的定位判据函数 + 文档串逐字写着「它当前不触发」）；
>   · ② 在实现代码里**确实已标注**（文档串逐字写着「在没有真实成交的世界里它不可点识别」，且该参数**没有默认值**、缺了就抛）；
>   · ③ 的**实现**返回的是「**一个布尔 + 一个判据名列表**」（判据名标明是三条判据中的哪一条触发的），
>     而设计文档那一句要求逐字是「**产出必须是【三值】+ 标明拒的是哪个口径**」；
>   · ④ 我判**不改那个常数**，依据是设计文档**自己**已经把它定性为「无来源的休眠常数」，
>     且文档给出的替代模型**尚未标定**，并逐字写着「没有标定值就必须跑不了，这是有意的」
>     ⇒ 换一个新数 = 又造一个无来源常数。
>   · ⚠ 并且该模块经**两条独立通路**实测：**没有任何生产消费者**（未接线；唯一引用它的是它自己的测试）。
> 
> 【请判】
> **Q1.** 记 A 的这 4 条，现在**够不够收口**（把首标记翻成"已完成"）？
> ⭐ 特别是 ③：一个「布尔 + 判据名列表」的返回，**算不算**满足「产出必须是三值 + 标明拒的是哪个口径」？
> ⚠ 请批判我：我是不是有**把「要求写在文档里」当成「要求已实现」**的风险？
> ⚠ 另外请判：① 和 ② 我核的是**实现代码里有没有那行标注**，这够不够当证据？
> （⚠ 一个可能性我不能排除：那条要求原本要的是**改行为**，而我核到的只是**改了注释/文档串**。）
> 
> **Q2.** 若不够：**最小补足**是什么？请给一条**可复跑**的判据（一句话能跑、能变红的那种）。
> 
> **Q3.** ⚠⚠ **元问题（我认为最难的一条）**：
> 一个自动闸门拦住了我的收口，而**闸门自己设计好的出口**是「把这条登记进豁免表并写明依据」。
> ⭐ 请给我一条**可操作**的判别准则，区分：
> 　(a) **正当使用设计出口**（闸门设计者本来就预期这种情况要登记），与
> 　(b) **改豁免表让自己的改动通过**（把闸门的出口用「它要拦的那句话」满足掉）。
> ⚠ 别只给「要诚实」这类话 —— 给**能拿去检查的**判别式。⚠ 并说明：在这个具体情形里，是 (a) 还是 (b)？
> 
> ## 输出要求
> 每问一段：先给**结论**（我该做什么），再给**一句话理由**，最后给**可复跑的判据**。
> ⛔ 不要写"建议咨询专业人士"；⛔ 不要重复我的背景。⚠ 全文 **1200 字以内**。

### 结论（`content`）

**Q1｜结论：不够收口，别翻首标记。③ 不满足；① 勉强、② 不足；且"无生产消费者 vs ④ 活路径"是未解事实矛盾，单独就封杀收口。**
理由：文档里写着要求 ≠ 要求已实现，而「布尔 + 判据名列表」是**二值裁决 + 理由向量**，缺第三态。
- ③：三值必须有一个独立于 accept/reject 的第三态（未知/不可判）。bool 只有两值；list 只完成「标明拒的是哪个口径」这后半句。前半句「三值」未满足 ⇒ 该条仍开。
- ①：要求本身含「标注」分支，故注释可算——但须是**准确且被函数验证**的标注（定位判据函数实跑出「不触发」），"存在那行字"不算证据。
- ②：「用上界」是行为需求，docstring 不覆盖；"无默认值/缺就抛"也不等于上界。仅核注释不足。
- 你的自问：是，存在「文档＝已实现」风险；"本意改行为、我只核了注释"正是 ② 的现状。
判据：`python -c "from m import decide,Outcome as O; assert decide(PROBE_UNJUDGEABLE) is O.UNKNOWN"` —— 返回 False/REJECT 即红。

**Q2｜结论：最小补足＝③ 换成真三值类型并证第三态可达；①/② 用"跑检查"替代"读注释"；先消解死代码/活路径矛盾。**
理由：把「字面写了」换成「运行后为真」。
判据（各一条、可红）：
- ③：`python -c "from m import decide,Outcome as O; assert {decide(x) for x in PROBES} >= {O.ACCEPT,O.REJECT,O.UNKNOWN} and O.UNKNOWN is not O.REJECT"`
- ①：`python -c "from m import localize; assert localize(CURRENT_FUNDING)['constrains'] is False"`
- ②：`python -c "from m import cfg; assert 'p' not in cfg.defaults and cfg.bound('p').is_upper"`
- 活路径：`git grep -n 'import <module>' | grep -v tests/` 须非空；为空则"活路径"前提为假，该行不得据此收口。

**Q3｜结论：本情形是 (b)。你现在把行 A 登记豁免，就是拿出口覆盖闸门要拦的那句话。**
理由：审计当时判据逐字是「四条全开」，此刻重跑该判据仍得「全开」（③未闭、①②待证）⇒「判据过期」为假。
判别式（两条同时成立才是 (a)）：
1. **可重跑翻转**：重跑审计**当时的原判据**、在当前树上必须得「不再保留」。仍「保留」→ (b)。
2. **不动闸门逻辑**：豁免只改数据表；交集应缩小；「坏样本必红」自证仍通过。若须改判据、加通配、删反向锁或关自证 → (b)。
辅助：豁免理由须指向一个**独立于本次收口、且先落地**的修复产物（commit/diff/测试）；理由与收口同提交、且措辞是"闸门判错了" → (b)。
应用：翻完成 → 进入交集 → 你要写「判据过期」；但重跑原判据＝仍保留 ⇒ 条件 1 假 ⇒ (b)。反之若四条**真**闭上，行 A 整条**离开**交集，根本无需豁免（残留豁免反会被反向锁判红）。

### 推理链（`reasoning_content`）

Let me carefully parse the problem. The user is an engineering audit / config management expert scenario. They want judgments and executable shapes, no background repetition, no generalities.

Let me think carefully about what's actually being asked.

**The setup:**
- A research system, single maintainer, long-running automated.
- A "todo ledger" (Markdown table) where the state cell's **first character** is the semantic marker: 在办 (in progress) / 待裁 (to be adjudicated) / 已完成 (completed) etc.
- There are automated gates running pre-commit. One gate targets the disease: "items that were denied by an earlier audit but still marked complete." Its criterion:
  `{audit-retained items} ∩ {ledger items whose first marker is complete-class}` must be ⊆ a manually maintained exemption table (each entry must have a reason).
- ⚠ The gate file itself notes: it's *designed* to allow exemptions, because in practice most "audit-retained" items are "audit's criterion at the time, later fixed" ⇒ that's "audit criterion expiration," NOT "false closure."
- The gate also has two reverse locks: exemption table entries no longer in the intersection must also go red (to prevent exemption accumulation); and a self-test "feed a known bad sample, must go red."

**The specific situation:**
- Ledger has a row (Row A). It lists 4 pending adjudication items:
  ① A threshold to be "changed to a meaningful magnitude" OR "explicitly annotate: it does not constrain at current funding magnitude";
  ② A parameter to "use an upper bound" + annotate that its name can only represent an "unidentifiable product" (不可点识别);
  ③ "Output changed to three-valued + indicate which criterion is rejected" (产出改三值 + 标明拒的是哪个口径);
  ④ A constant differs from the design doc's model by 100x.
- An earlier audit put "retain" (保留) on Row A, reason verbatim one sentence: "四条待裁项全部仍然开" (all four pending items still open).
- After that audit, a human-approved "change the cell only" (改格即可) correction marked ③ as "已在设计文档里逐字落地" (verbatim landed in design doc), ④ as "不对齐，改为记『待防的未来路径』" (not aligned, changed to record "future path to prevent"), and registered the row's residue as ① + ②.
- Then the user empirically found: the code path in ④ **does run on the real chain** (previously people thought it was blocked by a "short-circuit parameter"; empirically that short-circuit only covers another chain, on this chain the parameter takes default ⇒ it runs). So same day, appended a row: "本条不闭 —— 四个数的处置要按『活路径』重判" (this row does not close — the disposition of the four numbers must be re-judged per 'live path').
- Today (later), the user re-judges each:
  · ① in the implementation code **is indeed annotated** (read the whole module, has a dedicated localization criterion function + docstring verbatim saying "it currently does not trigger");
  · ② in the implementation code **is indeed annotated** (docstring verbatim "it is unidentifiable in a world without real fills," and the parameter **has no default**, throws if missing);
  · ③ the **implementation** returns "a boolean + a list of criterion names" (criterion names indicate which of the three criteria triggered), while the design doc's一句 requires verbatim "产出必须是【三值】+ 标明拒的是哪个口径" (output must be [three-valued] + indicate which criterion is rejected);
  · ④ user decides **not to change the constant**, based on the design doc **itself** already characterizing it as "sourceless dormant constant," and the alternative model the doc gives is **not yet calibrated**, and verbatim says "without a calibrated value it must not run, this is intentional" ⇒ swapping a new number = creating another sourceless constant.
  · ⚠ And the module, tested via **two independent paths**, has **no production consumer** (unwired; the only referencer is its own test).

**Questions:**

**Q1.** Are Row A's 4 items now enough to close (flip first marker to "已完成")?
⭐ Especially ③: does a "boolean + criterion name list" return count as satisfying "output must be three-valued + indicate which criterion is rejected"?
⚠ Challenge me: is there a risk I'm treating "requirement written in doc" as "requirement implemented"?
⚠ Also judge: for ① and ②, I verified whether the implementation code has that annotation line — is that enough evidence?
(⚠ A possibility I can't rule out: that requirement originally wanted a **behavior change**, and what I verified is only **comment/docstring changes**.)

**Q2.** If not enough: what is the **minimal supplement**? Give a **re-runnable** criterion (one sentence that runs, can turn red).

**Q3.** ⚠⚠ **Meta-question (the hardest)**:
An automated gate blocked my closure, and the gate's own designed exit is "register this into the exemption table with written justification."
⭐ Give me an **operational** discriminative criterion to distinguish:
　(a) **Legitimate use of the designed exit** (the gate designer expected this case to be registered), vs
　(b) **Editing the exemption table to let my own change through** (satisfying the gate's exit with "the very sentence it was meant to catch").
⚠ Don't just say "be honest" — give a **checkable** criterion. ⚠ And say: in this specific case, is it (a) or (b)?

**Output requirements:** Each question one paragraph: first conclusion (what I should do), then one-sentence reason, then re-runnable criterion.
⛔ No "consult a professional"; ⛔ don't repeat my background. ⚠ Under 1200 words total.

OK. Let me think hard about this.

This is a deep question. Let me think about what's really going on.

**The core issue with ③:**

The requirement: "产出改三值 + 标明拒的是哪个口径" (output changed to three-valued + indicate which criterion is rejected).

The implementation returns "a boolean + a list of criterion names."

Key question: Is "boolean + list of criterion names" three-valued? 

Three-valued logic usually means: TRUE / FALSE / UNKNOWN (or ACCEPT / REJECT / ABSTAIN, or PASS / FAIL / UNDETERMINED). The point of three-valued is that there's a third state beyond binary accept/reject — typically "can't decide / unidentifiable / unknown."

A boolean + a list of criterion names is **still binary at the decision level**: the boolean is the verdict (true/false). The list of criterion names tells you *why* it's false (which criterion rejected), but there's no third state. So it does NOT satisfy "three-valued."

Wait — but maybe the list can be empty, or maybe the "three-valued" could be encoded by (boolean=true, list=empty) vs (boolean=false, list nonempty) vs...? Hmm. Let me think. If the module has three criteria, and the boolean is "did it pass," then a false with one criterion name is "rejected." But where's the abstain/unknown? 

Actually, the design intent of "three-valued" is likely: the output should be able to say "cannot determine" (e.g., because it's unidentifiable) as a distinct state from "rejected." The user's own note for ② says the parameter is "unidentifiable" — that's exactly the kind of third state that should be surfaced. If the implementation collapses "unidentifiable" into "reject" (boolean=false), it's losing the third value.

So ③ is NOT satisfied. The "boolean + list" is a two-valued verdict with a reason vector — it's "reject-with-which-criterion," still binary.

Hmm, but wait. Let me reconsider. Maybe the requirement's "三值" refers to the *rejection* having three flavors? "产出改三值 + 标明拒的是哪个口径" — output changed to three-valued AND indicate which "口径" (caliber/criterion) is rejected. If the three criteria correspond to three values... Actually "标明拒的是哪个口径" suggests there are multiple criteria and you indicate which one rejected. So "三值" might mean three possible rejection reasons? Or three-valued logic (true/false/unknown)?

Given the pairing with "标明拒的是哪个口径," I think "三值" = three-valued (true/false/unknown) and separately "indicate which criterion rejected." The boolean+list gives the second but not the first. So it's a partial match: it does "标明拒的是哪个口径" (list of criterion names) but the boolean is two-valued, not three-valued.

So the answer: **No, not satisfied.** The boolean collapses to two values; there's no abstain/unknown state.

Actually, hold on. Let me reconsider whether a boolean + list could be three-valued in effect. Suppose: (T, []) = pass; (F, [c1]) = reject by c1; (F, [c2]) = reject by c2; (F, [c1,c2]) = reject by both. That's four combos, still all under boolean. No "unknown." So no.

Alternatively, if the list distinguishes among three criteria, maybe the "三值" is the three criterion identities. But the requirement says "三值" not "三因". And separately "标明拒的是哪个口径." So "三值" is likely the logic value, and "口径" is the criterion. So it's two separate requirements; implementation satisfies the second, not the first.

Hmm, but I should be careful. Actually I realize the phrase "产出改三值 + 标明拒的是哪个口径" could parse as: change the output to be three-valued, plus label which criterion rejected. So "三值" = output has three values. The implementation output has 2 values (bool) + a list. So not three-valued. NOT satisfied.

Also the user asks: is there a risk of "treating 'requirement written in doc' as 'requirement implemented'"? Yes — the user verified ① and ② by reading implementation code and finding *annotations/docstrings*. The ③ verification is about the implementation's return value (an actual behavioral thing). For ① and ②, the question is whether "改变了注释/文档串" (changed comment/docstring) satisfies a requirement that might have wanted "改行为" (behavior change).

Let me look at ① and ②:
① "改成有意义的量级" OR "明确标注：它在当前资金量级下不约束" — the second arm is explicitly "明确标注" (explicitly annotate). So the requirement has an alternative that IS just annotation! So if the annotation is present (dedicated localization function + docstring verbatim "它当前不触发"), then ① is satisfied by the annotation arm. BUT: the criterion is whether "it currently does not trigger" is *true* — i.e., the annotation must be backed by the behavior. If the annotation is a lie (the threshold DOES constrain), then it's not satisfied. The user says "它当前不触发" is documented. Hmm, need the annotation to be *accurate*, not just present. So the evidence needed: not just that the line exists, but that the claim (current funding ⇒ does not constrain) is actually verified by the localization function returning "not triggered."

Actually ① has a dedicated "定位判据函数" (localization criterion function) + docstring. So the module provides a function that asserts/checks "it currently does not trigger." That's behavior + doc. So ① might be OK — provided the function is actually run and returns the documented value. So the evidence is stronger than mere comment.

② "用上界" + 标注其名字只能表示不可点识别的乘积. The "用上界" (use upper bound) is a behavior change? Hmm — "用上界" might be behavior. And the annotation "不可点识别" is a doc/comment. The user verified the docstring. But "用上界" — is that implemented? The user says "该参数没有默认值、缺了就抛" (no default, throws if missing). Does that satisfy "用上界"? Not obviously. Hmm. Actually "用上界" might mean the parameter is used with an upper bound somewhere. The user's evidence is the docstring + the no-default behavior. That may not cover "用上界."

So Q1: the user's evidence for ① and ② is: implementation code contains the annotation. Is that enough? Partially — for ①, the docstring + localization function could be enough IF the function's output is asserted (behavior-backed). For ②, "用上界" is a separate behavioral requirement not covered by docstring. And crucially, the general risk: annotation ≠ behavior. The test should be "run the code, observe the behavior matches the annotation," not "read the code, see the annotation."

Since the module has **no production consumer** (unwired; only its own test), this is a big deal: the whole module is dead code. So even if all four are "implemented," nothing consumes it. Wait, but the row is about "四个数的处置" (disposition of the four numbers) — it's about the constants/parameters, not necessarily about the module being wired. Hmm. But the dead-code finding is relevant: it means the "three-valued output" etc. may not matter until wired, OR it means the row's "live path" reasoning (for ④) is questionable.

Actually wait — for ④, the user found the code path runs on the real chain. But then says the module has no production consumer. Contradiction? Let me re-read. "该模块经两条独立通路实测：没有任何生产消费者（未接线；唯一引用它的是它自己的测试）。" And for ④: "④牵涉的那条代码路径在真实链路上是会跑的." Hmm. Maybe ④'s code path is in a *different* module (the one that "runs on the real chain"), while "该模块" (this module) refers to the one implementing ①②③. Or maybe the user is now discovering the module IS unwired, which contradicts the earlier "live path" finding. This is ambiguous.

Actually, I think there might be a subtlety: The user says "并且该模块" — "this module." Which module? Probably the module containing ①②③④. If that module has no production consumer, then either:
- The whole row's items are moot (dead code) → but no, the requirements are about correctness of the design, not wiring.
- Or the "live path" claim for ④ is undermined.

Hmm, but the two statements can coexist if ④'s "live path" is in a *consumer* path, and the module is separately unwired... no, if it's unwired it can't be on a live path.

This is a contradiction the user might be presenting as a trap. Let me treat it as: the module is unwired (dead), which means:
1. The four items being "correct" doesn't matter operationally right now, but that's not a reason to close them as "done" — if anything it means the row's premise ("live path") needs re-checking.
2. Actually it *contradicts* the earlier "live path" finding. So there's an inconsistency that must be resolved before closing. This itself is a reason NOT to close.

Hmm, but careful: maybe "该模块" is the module for ② (the unidentifiable parameter), and "live path" for ④ is elsewhere. Let me not over-index. But the safest audit answer: the dead-code fact means (i) any "behavior" requirement can't be validated end-to-end, and (ii) the "live path" premise for ④ is in tension. Either way, not ready to close.

Actually, I realize the dead-code fact is a **strong reason** the row can't close: if nothing consumes the module, then "is the requirement satisfied" can't be answered by "the code does X" (because no one calls it). And it directly contradicts the earlier "它会跑" finding. So there's an unresolved factual contradiction → must resolve.

Hmm, let me reconsider. Actually maybe the dead code is exactly the point: the user found the module unwired, which means ④'s "live path" claim (made earlier today in the same row) is now falsified — the path that "runs" must be a *different* code path than this module's. Or the earlier finding was wrong. So the row contains a self-contradiction that must be resolved before closure.

Let me reframe: The row was re-opened with "本条不闭 —— 四个数的处置要按『活路径』重判" (don't close — re-judge all four per live path). If the module is unwired, then there IS no live path through it, so the premise of reopening is itself questionable, OR the live path is through a *different* (duplicated) implementation. Either way, unresolved.

OK, I'll incorporate: the dead-code finding means (a) behavior requirements cannot be validated as operative, and (b) it conflicts with the "live path" premise, so a factual contradiction remains.

**So Q1 conclusion: NOT ready to close.** Reasons:
- ③ fails: boolean+list is two-valued verdict with reason; no third (unknown/abstain) value → doesn't satisfy "三值."
- ① satisfied only if the annotation is behavior-backed and accurate (localization function actually returns "not triggered"); the presence of a docstring alone is not evidence.
- ② "用上界" is a behavioral requirement not evidenced by docstring; annotation≠behavior.
- General risk: yes, "requirement written in doc" ≠ "implemented." For ① the requirement itself has an "annotate" arm, so doc might suffice — but must be *accurate* annotation, backed by a runnable check.
- The dead-code/unwired finding contradicts the "live path" premise → unresolved → no close.

**Q2 minimal supplement + re-runnable criterion.**

Minimal: 
- For ③: change the return to a genuine three-valued type (e.g., enum {PASS, REJECT, UNKNOWN/ABSTAIN}) and add a test asserting the UNKNOWN state is reachable and distinct from REJECT.
- For ①/②: replace "read the annotation" with "run the check and assert its output."
- Resolve the live-path vs unwired contradiction.

Re-runnable criterion (one sentence, can go red):
- ③: `python -c "from module import evaluate; assert evaluate(<unidentifiable case>) == THREE_VALued.UNKNOWN and evaluate(<reject case>) == REJECT"` — red if the function can't return a distinct third value.
- Or a grep-based gate: the return type must be a 3-member enum, not bool.

The user wants "一句话能跑、能变红的那种" — one sentence that runs and can turn red.

Let me craft: for ③, a test that constructs an "unidentifiable" input and asserts the output is a distinct third value (not merely false). E.g.:

`pytest -k test_three_valued_distinct` where the test asserts `set(module.evaluate(x) for x in probes) ⊇ {ACCEPT, REJECT, UNKNOWN}` and `UNKNOWN != REJECT`.

Or even simpler grep-free: a one-liner that fails if the verdict is bool:
`python -c "import inspect,M; assert not isinstance(M.verdict, bool)"` — but better to test behavior.

Actually the cleanest one-sentence re-runnable: run the module's own decision function on a probe that should be "unidentifiable" and assert the result is a third, non-boolean value:

`python -c "from m import decide, OUTCOME as O; assert decide(unidentifiable_probe) is O.UNIDENTIFIABLE"` — red if it returns False/REJECT.

For ①: `python -c "from m import threshold_localization as f; assert f(funding=current)['constrains'] is False"` — red if the annotation is a lie.

For ②: a test that the parameter has no default and that the "upper bound" is actually applied: `python -c "from m import cfg; assert 'price' not in cfg.defaults and cfg.bound('price').is_upper"`.

For the dead-code/live-path: `grep -rn "<module>" --exclude-dir=tests` must return a non-test caller OR the "live path" row must be re-worded. Actually a re-runnable criterion: `grep -rL` ... hmm. Better: a "no production caller" check that flips the row's premise: `git grep -n "from <module> import\|import <module>" | grep -v tests/` must be non-empty; if empty, the "live path" premise is false and the row can't be closed on it.

Let me phrase Q2 as one minimal supplement + one runnable criterion.

**Q3: the meta-question.**

Distinguish (a) legitimate use of the designed exit vs (b) editing the exemption table to pass your own change.

The gate's designed exit: register an item into the exemption table with written reason. The gate design explicitly anticipates exemptions, because most "audit-retained" items are "criterion expired" (later fixed).

Operational, checkable criterion to distinguish (a) vs (b):

The key: an exemption is legitimate iff the **exemption's justification is independent of the change that triggered the gate**, and the item's status changed for a reason *other than* "I want to close it." More precisely:

**Discriminator: Does the exemption's written reason assert a fact that is checkable *without reference to the closure* you're trying to achieve — and would have been written the same way before you tried to close?**

Or better, a "counterfactual / independence" test:

(a) Legitimate iff: the intersection `{audit-retained} ∩ {complete-class}` is non-empty **because the item's status advanced** (fix landed), AND the exemption reason names the *fix* (with a commit/locator), AND a *fresh* run of the audit's original criterion would now return "not retained." The exemption is documenting "the audit's criterion expired."

(b) Illegitimate iff: the item is still retained *by the audit's original criterion*, and the exemption reason paraphrases or dismisses the criterion ("it's fine because...") rather than pointing to a landed fix. I.e., you're using the exit to overrule the gate's own judgment.

Checkable form:

> Write the exemption reason. It must contain a **pointer to a landed change** (commit hash / diff / test) whose effect is that the audit's original retention criterion no longer holds. Then **re-run the audit's original criterion** (or its test) on the current tree: it must now return "not retained." If re-running the original criterion still returns "retained," the exemption is (b).

So the discriminator: **re-run the audit's own judgment on the current artifact.** If it now clears → (a) (criterion expiry, expected). If it still retains → (b) (you're overriding the gate).

Even more operational, using the gate's own reverse lock: the exemption must *reduce the intersection*, and the gate's self-test ("known bad sample must go red") must still pass. If adding your exemption also required *loosening* the gate (changing the criterion, adding a wildcard, disabling the self-test, or removing the reverse lock) → that's (b). The designed exit never requires touching the gate's logic; only the data table. So:

**Criterion: (a) touches only the exemption table's data and the intersection shrinks and the gate's known-bad self-test still passes; (b) requires editing the gate's logic, its criterion, its self-test, or adding a keyword/wildcard to make the intersection not match.**

Also another angle: **who authored the justification and does it name the specific item with an independent artifact.** If the justification is written in the same commit as the closure, and it "explains why the gate is wrong," → (b). If it cites the fix that predates the closure attempt → (a).

Combine: (a) iff exemption reason cites a *landed, independent artifact* AND re-running the audit criterion on current tree yields "no longer retained" AND gate logic/selftest unchanged. (b) otherwise.

Also there's a "self-serving" test: the exemption reason would be *falsifiable by re-running the audit*. If you can't produce a re-run that flips retention, it's (b).

Now, in this specific case: is it (a) or (b)?

The audit's retention reason was: "四条待裁项全部仍然开" (all four pending items still open). The audit's criterion was *the four items being open*. So the audit's judgment is "expired" iff all four are no longer open. But we just argued ③ is NOT satisfied (still open) and ①/② need behavior-backed evidence, and there's an unresolved contradiction. So the four are NOT all closed → **the audit's original criterion STILL returns "retained"** → re-running the audit gives "retained" → it's **(b)**, or at minimum cannot be shown to be (a).

Wait, but the exemption table is for "audit-retained ∩ complete-class." If you flip row A to complete, it enters the intersection, and you'd need to exempt it. The exemption reason would have to be "audit criterion expired." But it hasn't expired (③ still open). So you'd be writing "criterion expired" when it hasn't → (b).

So: In this case, if you register row A into the exemption table now, it's **(b)** — you'd be using the exit to let your closure through, because the audit's criterion ("all four open") still holds (③ at least). The legitimate path is to *actually close* ③ (and shore up ①/②/live-path), so the audit's criterion flips, and *then* if it's still in the intersection you exempt — but then it wouldn't be. Actually if ③ closes, all four closed, audit criterion flips to "not retained," so row A exits the intersection *entirely* — you wouldn't even need an exemption. The gate's reverse lock ("exemption no longer in intersection must be red") would then fire on a stale exemption.

Hmm interesting. So actually: the correct outcome for row A is that after truly closing all four, row A leaves the intersection, and NO exemption is needed (and any exemption for row A should be *removed* / would be flagged by the reverse lock). Using an exemption to close row A is precisely (b) because the premise "criterion expired" is false.

Unless — the audit's criterion is judged "expired" because the audit's *method* was wrong (e.g., the audit conflated the items). But the audit's reason is verbatim "all four open," which is trivially re-checkable. So it's not a "method expired" case.

So answer Q3: In this case it's **(b)** — the exemption's justification would be "audit criterion expired," but re-running that criterion (are all four open?) returns "still open" (③ + unresolved ①/②), so the exemption would be overriding the gate's judgment. Legitimate exemption requires re-running the audit's criterion and getting "not retained."

Hold on, let me reconsider. The gate's intersection is "{audit-retained} ∩ {ledger complete-class}." For the gate to fire on row A, row A must be BOTH audit-retained AND marked complete-class. It's currently NOT complete-class (still 待裁), so the gate isn't firing on it now... unless the user flips it to complete. So the scenario is: the user wants to flip to complete, gate fires, gate offers exemption. Q3 asks whether using the exemption is (a) or (b).

Given ③ isn't satisfied and the live-path/unwired contradiction is unresolved, flipping to complete is premature → the gate is correctly firing → registering an exemption is (b).

But wait — could it be (a)? The gate designer anticipated "criterion expired." Is the audit's criterion expired? The audit retained because "four open." If we argue the audit's *recorded reason* is a snapshot and things have moved... but ③ hasn't moved. So no. It's (b).

Actually, let me consider the possibility that the user is *conflating two things*: the exemption table is meant for cases where the audit criterion is *stale* (later fixed). Here it's not stale. So (b).

But I should give the *general* criterion too, since Q3 asks for "a criterion to distinguish (a) and (b)," and then apply it.

Let me now also handle the user's self-challenges:
- "Is there a risk I'm treating 'requirement written in doc' as 'requirement implemented'?" → Yes, specifically for ② ("用上界" is behavior) and the general principle. ① has an annotate-arm so doc could suffice, but must be accurate/backed.
- "①/②: verifying the annotation line exists — enough?" → No; need behavior backing (the check runs and returns the documented state; the bound is actually applied).
- "Possibility the requirement wanted behavior change but I verified only comments?" → Exactly the risk; must test behavior.

Now let me write this within 1200 words (Chinese characters, I think "字" = characters). Need to be concise. Let me aim for ~1000-1150 Chinese characters. Actually "1200字以内" — let me keep it tight.

Let me draft.

---

**Q1 结论：不够收口；③ 不满足；① 半个、② 不够；且存在未解的事实矛盾（无生产消费者 vs 活路径）。**
一句话理由：文档里写着要求≠要求已实现，而"布尔+判据名列表"是二值裁决+理由向量，没有第三态（未知/不可判），故不满足"三值"。

Then details:
- ③：三值需有独立于 accept/reject 的第三态（UNKNOWN/ABSTAIN）。bool 只有两值，list 只是"哪个口径拒"，正好只满足后半句"标明拒的是哪个口径"，前半句"三值"未满足 → 该条仍开。
- ①：要求本身给了"标注"分支，所以注释可算——但前提是标注**准确且可被函数验证**（那个定位判据函数要实际跑出"不触发"），仅"存在那行字"不算证据。
- ②："用上界"是行为需求，docstring 不覆盖它；"无默认值/缺就抛"也不等于"用上界"。仅核到注释行不够。
- 你的自问：是，有把"文档写了"当"已实现"的风险；且"要求本意是改行为、我只核了注释"这个可能性正是当前 ② 的状态。
- 死代码矛盾：模块无生产消费者（唯一引用是自测），与"④在真实链路上会跑"直接冲突 → 矛盾未解，不能收口。

**Q2 最小补足 + 可复跑判据。**
结论：不必四条一起补，最小动作是——③ 把返回值改成真正的三值类型并证明第三态可达；①/② 用"跑检查"替代"读注释"；并消解死代码/活路径矛盾。
一句话理由：把"字面上写了"换成"运行后为真"。
判据（能变红）：
- ③：`python -c "from m import decide,Outcome as O; assert decide(<不可判探针>) is O.UNKNOWN"` —— 若返回 False/REJECT 即红。
- ①：`python -c "from m import localize; assert localize(<当前资金>)['constrains'] is False"` —— 注释撒谎即红。
- ②：`python -c "from m import cfg; assert 'p' not in cfg.defaults and cfg.bound('p').is_upper"`。
- 活路径：`git grep -n "import <module>" | grep -v tests/` 必须非空；空则"活路径"前提为假，该行不得据此收口。

**Q3 判别式。**
结论：本情形是 (b)。
一句话理由：审计当时的判据逐字是"四条全开"，此刻重跑该判据仍得"全开"（③未闭、①②待证），豁免理由"判据过期"为假，等于用出口覆盖闸门要拦的那句话。

判别式（两条件同时为真才是 (a)）：
1. **可重跑翻转**：重跑审计**当时的原判据**在当前树上必须得"不再保留"。得"仍保留"→(b)。
2. **不动闸门逻辑**：豁免只改数据表；交集应缩小；闸门的"坏样本必红"自证仍通过。若需改判据/加通配/删反向锁/关自证 → (b)。
辅助：豁免理由须指向一个**独立于本次收口**、且先于收口落地的修复产物（commit/diff/测试）；理由若在收口同一提交里写、且措辞是"为什么闸门判错了"→(b)。
应用：把行 A 翻完成 → 进入交集 → 你要写"审计判据过期"。但重跑审计原判据=仍保留（③至少未闭）→ 条件1假 → (b)。反过来说：若你**真**把四条都闭上，行 A 会整条**离开**交集，根本不需要豁免（此时任何针对行 A 的残留豁免反而会被反向锁判红）。

Good. Let me also make sure I say the user's specific asks.

Let me now also double check the "①" requirement: "一个阈值要『改成有意义的量级』或『明确标注：它在当前资金量级下不约束』". So the requirement is a disjunction: either change the magnitude OR annotate that it doesn't constrain at current funding. The user chose... well the audit item. The user says "①在实现代码里确实已标注... 有专门的定位判据函数+文档串逐字写着『它当前不触发』". So the annotate-branch. The localization function is code (behavior), not just a comment. So ① may be OK if the function runs and returns "not triggered." So ① is the *closest* to satisfied. But we need to confirm the annotation is accurate (that the threshold really doesn't constrain). So the re-runnable check is `assert localize(current_funding).constrains is False`. Good.

②： "一个参数要『用上界』+ 标注它的名字只能表示一个不可点识别的乘积". So two parts: behavior ("用上界") + annotation. The user verified the annotation (docstring) and a separate fact (no default, throws). "用上界" is unexplained/unevidenced. So ② is short on the behavior part. Need: show the upper bound is actually applied. Re-runnable: check the bound is upper-bounded.

Hmm, "用上界" — maybe means "use an upper bound" i.e., replace a point value with an upper bound. Hard to check generically. I'll phrase: assert the code path uses the upper bound (e.g., `bound(...).is_upper`).

Now, word count. Let me write concisely in Chinese. Target ~1100 characters or fewer. Let me count roughly as I write. Actually "1200字" for Chinese usually counts characters. I'll aim for ~1000-1150 characters.

Let me write the final answer with clear structure.

I need to include: each question one paragraph: conclusion first, then one-sentence reason, then re-runnable criterion. And keep under 1200 words.

Let me be careful: the output says "每问一段：先给结论，再给一句话理由，最后给可复跑的判据。" So structure per Q. I'll use Q1/Q2/Q3 headers.

Let me write it.

Draft:

**Q1｜结论：不够。③ 不满足；①勉强、②不足；且"无生产消费者 vs ④活路径"是未解事实矛盾，直接封杀收口。**
理由：文档里写着要求≠要求已实现，而"布尔+判据名列表"是**二值裁决+理由**，缺第三态。
- ③：三值要有一个独立于 accept/reject 的第三态（未知/不可判）。bool 只有两值；list 只完成"标明拒的是哪个口径"这后半句。前半句"三值"未满足 ⇒ 该条仍开。
- ①：要求本身含"标注"分支，故注释可算——但必须是**准确且被函数验证**的标注（定位判据函数实跑出"不触发"），"存在那行字"不算证据。
- ②："用上界"是行为需求，docstring 不覆盖；"无默认值/缺就抛"也不等于上界。仅核注释不足。
- 你的自问：是，存在"文档=已实现"的风险；"本意改行为、我只核了注释"正是 ② 的现状。
判据：`python -c "from m import decide,Outcome as O; assert decide(PROBE_UNJUDGEABLE) is O.UNKNOWN"`；若返回 False/REJECT 即红（③未闭）。

**Q2｜结论：最小补足=③ 换成真三值类型并证第三态可达；①/② 用"跑检查"替代"读注释"；并消解死代码/活路径矛盾。**
理由：把"字面写了"换成"运行后为真"。
判据（各一条、可红）：
- ③：`python -c "from m import decide,Outcome as O; assert {decide(x) for x in PROBES} >= {O.ACCEPT,O.REJECT,O.UNKNOWN} and O.UNKNOWN is not O.REJECT"`
- ①：`python -c "from m import localize; assert localize(CURRENT_FUNDING)['constrains'] is False"`
- ②：`python -c "from m import cfg; assert 'p' not in cfg.defaults and cfg.bound('p').is_upper"`
- 活路径：`git grep -n 'import <module>' | grep -v tests/` 须非空；为空则"活路径"前提为假，该行不得据此收口。

**Q3｜结论：本情形是 (b)；若你现在把行 A 登记豁免，就是拿出口覆盖闸门要拦的那句话。**
理由：审计当时判据逐字是"四条全开"，此刻重跑该判据仍得"全开"（③未闭、①②待证）⇒ "判据过期"为假。
判别式（两条同时成立才是 (a)）：
1. **可重跑翻转**：重跑审计**当时的原判据**，在当前树上必须得"不再保留"。仍"保留"→(b)。
2. **不动闸门逻辑**：豁免只改数据表；交集应缩小；"坏样本必红"自证仍通过。若需改判据、加通配、删反向锁或关自证 →(b)。
辅助：豁免理由须指向一个**独立于本次收口、且先落地**的修复产物（commit/diff/测试）；理由与收口同提交、且措辞是"闸门判错了"→(b)。
应用：翻完成→进行交集→你要写"判据过期"；但重跑原判据=仍保留 → 条件 1 假 →(b)。反之若四条**真**闭上，行 A 整条**离开**交集，根本无需豁免（残留豁免还会被反向锁判红）。

Let me count characters. This is roughly... let me estimate. Each section maybe 300-350 characters. Total ~1000-1100. Should be under 1200. Good.

Let me refine wording and make sure it's tight and "只给判断与可执行形状." Also make sure not to repeat background. I shouldn't restate the scenario.

One concern: I used placeholders like PROBE_UNJUDGEABLE, CURRENT_FUNDING, <module>, m, cfg. That's fine as "executable shape."

Let me also double check: the user wants "先给结论（我该做什么）". So conclusion should be actionable: "不够收口，别翻" etc.

Let me finalize. I'll keep it in Chinese, concise.

Also the user said "每问一段" — one paragraph per question. I'll keep each Q as one block (with internal bullets, which is acceptable as "shape"). Hmm, "每问一段" might mean literally one paragraph. But they also want conclusion+reason+criterion. I'll use one block per Q with clear labels; bullets inside are fine for "可执行形状." I'll risk it since they want executable shapes.

Let me tighten.

Final check on word count. I'll trim. Let me write the final version.
