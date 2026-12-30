# DRAFT — 盲编码一致性：论文正式小节（两处插入 + 一条族定义修订建议）

> 状态：**待主控并入**。本文件不改 `PAPER-OUTLINE.md`（预存件，未覆盖）。
> 数字来源：`AGREEMENT-20261030.md` §1–§3、`AGREEMENT-20261030.json`。
> 我于 2026-10-30 从 JSON 独立复算（见 §D），κ 与两份原件的三位小数逐位相同。
>
> **插入点（由 `PAPER-OUTLINE.md` 的章节骨架定，`grep -nE '^#{1,3} '` 实测）：**
> - **Block A** → 作为 **§4.6c**，插在 `### 4.6b`（第 179 行）之后、`### 4.7`（第 239 行）之前。
> - **Block B** → 并入 **§5 Threats to validity**，在 `**Internal.**` 段之后新增一段。
> - **Block C** → 必须与 Block A 同节出现（原文为中文，逐字引用）。
>
> **同步改动：** `FAILURE-MODES.md` 的 F1 与 F13 小节各追加一段 v2 边界说明（⛔ 未据此重分配；附录 A 未动，仍是 260 行、逐行可解析）。该文件因此由 46,217 B 增至 47,488 B。

---

## Block A — §4.6c A second blind round, on the thirteen failure-mode families

### A.1 Design

[arg] **A different taxonomy, a different sample, and one fewer degree of freedom than §4.6b.** The blind round of §4.6b tested the four *defect classes* on 41 hit-enriched records. This round tests the thirteen *failure-mode families* on a **uniform random sample** of the 260-record corpus: every record had equal probability of selection, so the family marginals below are estimates of the corpus composition rather than artefacts of enrichment — descriptive only, at n = 40.

- **Population.** The frame is frozen as a manifest — `SAMPLING-FRAME-FROZEN.json`: **260 filenames**, `sha256 = 0f48a6c50de473aa330e386e026cfc823557e85cea1ede6a3dd1471b7c78a7ed`, `count = 260`, taken as of the sampling moment. ⛔ The frame is **not** a live glob: `~/.claude/projects/*/memory/work-style-*.md` is written to several times a day by other sessions, so "the population" is only meaningful as a time-stamped list.
- **Sample.** 40 files drawn with `random.Random(20261030).sample(...)`. **Reproduction criterion:** the manifest's `count` and `sha256` are unchanged, and drawing from it reproduces the 40 names. Checked by running the packet's §3 block twice (outputs identical, rc=0, `equal True` against the packet table).
- **Frame drift — pointer only.** The directory has since grown 260 → 261 → 262 (all additions by other sessions); the frozen manifest is unaffected and ⛔ no re-draw was made. Repairing the criterion this way (frozen list) replaces the earlier exclusion-list form, which had to be edited every time someone else wrote a memory.
- **What the coder received.** The thirteen family definitions (symptom, trigger, discrimination points), the 40 filenames, and a blank table with one row per file. It did **not** receive: any example of an already-assigned record, any per-family count, the author's appendix, or either assignment document. `CODER-PACKET.md` §0 states that opening `FAILURE-MODES.md`, `CROSS-D1D4-F1F13.md` or the appendix breaks blinding; the returned table declares `BLINDING: clean`.
- **Allowed answers.** One primary family F1–F13; `U` if no family fits; `M:Fx+Fy` if two apply; a one-line reason; a confidence rating; and `unsure = Y/N` if the coder judged the definitions underdetermined **for that item**.
- **Caliber.** Agreement is computed on the **primary** label (`M:Fx+Fy` → `Fx`). The pre-registered rule is in the packet the coder was given, §4, verbatim: *"`Y` entries are listed separately at analysis time and **do not enter the main agreement statistic**."* ⇒ **main caliber = the 28 items outside the union of both coders' `unsure=Y`**; all 40 is reported as the secondary caliber. ⚠ The first draft of this section had these two labels swapped (it called all 40 "pre-registered main"); the swap is corrected here and in `AGREEMENT-20261030.md` §1.

### A.2 Result

| Caliber | n | Observed agreement | Expected agreement pe | Cohen κ |
|---|---:|---:|---:|---:|
| **Excluding the 12 items inside the `unsure=Y` union (pre-registered main caliber, packet §4)** | 28 | **24/28 = 85.7%** | 0.147 | **0.833** |
| All 40 (secondary caliber) | 40 | 25/40 = 62.5% | 0.101 | 0.583 |

[arg] **Read both numbers, and neither as a verdict.** pe = 0.10, so this is not the case in which a high base rate reverses κ; the coefficient and the raw rate agree in ordering. The main figure is the restricted one because the packet — handed to the coder **before** any coding — says `unsure=Y` items do not enter the main agreement statistic; that is a pre-registered exclusion, not a post-hoc one. ⚠ The honest limitation survives the relabelling: the exclusion is made on the **coder's own** judgement of the definitions, so the restricted κ measures the author against the coder on the subset the coder felt able to decide — it is not independent information about the definitions, and it must not be reported without the all-40 number next to it.

[arg] **The disagreement is concentrated in the coder's own uncertainty, not in confident divergence.** 15 of 40 items disagree; **11 of those 15** carry the coder's `unsure = Y`; only **4** are "confident but different":

| # | record | author | coder | what the dispute is about |
|---:|---|---|---|---|
| 08 | `correction-must-land-in-next-message` | F5 | F13 | a correction not consumed by the next message: unwired artifact (F5) or misallocated step (F13) |
| 13 | `extrapolate-by-composition-not-mean` | F8 | F2 | mean-extrapolation over a known composition: missing object (F8) or wrong aggregate unit (F2) |
| 15 | `feed-test-syntax-error-masquerades-as-red` | F3 | F1 | a syntax error in the feed test read as a red result: empty gate (F3) or broken instrument (F1) |
| 24 | `json-valid-is-not-json-loads` | F1 | F2 | two validators with different semantics: one broken ruler (F1) or two rulers (F2) |

[arg] **The quantity that carries the most information is not κ.** On **12 of 40** items (30%) the coder — applying the definitions it was given — could not decide which family applied. That is a direct measurement of definitional underdetermination, and it is invisible in any agreement coefficient: the same κ could arise from 12 undecided items plus 28 crisp ones, or from 40 mildly noisy ones. For a taxonomy that is supposed to be run rather than narrated, the 30% is the defect.

### A.3 The shift is systematic, and it is at F13/F1

Marginal distributions (primary label, **all 40 records**; author → coder) — ⚠ descriptive composition of the sample, on the secondary caliber; the main-caliber (n=28) marginals are in `BOUNDARY-F1F13-V3-RESULTS.md` §2.3:

| Family | Author | Coder | Shift |
|---|---:|---:|---|
| F1 instrument self-deception | **1** | **4** | coder over-uses |
| F2 caliber drift | 7 | 9 | slight over-use |
| F3 vacuous gate | 5 | 3 | — |
| F4 absence disguised | 4 | 5 | — |
| F5 wiring not in effect | 4 | 2 | — |
| F6 intermediary rewrite | 2 | 2 | — |
| F7 point-in-time as state | 2 | 2 | — |
| F8 completeness illusion | **1** | **0** | coder never uses |
| F9 fix-is-new-defect | 1 | 2 | — |
| F10 attribution / authorization | 5 | 6 | — |
| F11 concurrency / lifecycle | 2 | 3 | — |
| F12 circular evidence | 2 | 1 | — |
| F13 process / collaboration | **4** | **1** | coder almost never uses |

[arg] **The F13/F1 gap is one boundary, not two biases.** The disputed items are of the form "the question that should have been asked was not asked / the result that should have been reported was not reported". Seen from the execution side, a step that was never taken looks exactly like an instrument that never measured the right thing — the axis along which F1 and F13 were separated. `CODER-PACKET.md` §2 states the intended boundary in prose: **F13 changes *which conclusion gets written*; F1 changes *whether a given value is right*.** That sentence was clear enough to write and not executable enough to apply.

[arg] **On the two families with the widest gap, the overlap is exactly zero.** The author placed 4 records in F13 and 1 in F1; the coder placed 1 in F13 and 4 in F1; **no record is assigned to the same one of these two families by both**. All four author-F13 records were moved out (to F11, F1, F10, F5) and every one of them carries the coder's `unsure = Y`; the single record the author called F1 was called F2 by the coder. So the disagreement is not a drift in proportions — on these two families there is no shared positive at all. That is a stronger statement than the κ, and it is what motivates the discriminator in Block B.

[arg] **That F8 is used zero times is a separate signal.** The author's sample contains one F8 record and the coder placed it in F2. F8 has 20 members in the 260-record corpus, so a single draw cannot establish that the family is inoperative — but a coder that never reaches for a family with twenty members is evidence that its discriminating sentence overlaps F2's. We do not repair it here; it is registered as an open boundary.

[arg] **This is the paper's own thesis applied to the paper's taxonomy.** §3.3 asks whether a criterion can be run; a family whose separation exists only in an explanatory paragraph cannot. The blind round is the test, and the taxonomy fails it at one boundary. The repair is stated in Block B — **after** the data, and therefore as a hypothesis for the next round, not as a validated definition.

### A.4 What this round does not establish

- **One coder.** A language-model agent, not a human. ~~no second coder to bound coder-side noise~~ ✅ **superseded 2026-10-30**: a second blind coder has since coded the same packet; see **Block D** (blind-vs-blind floor 25/28, κ = 0.874 on the main caliber). Nothing here separates a definitional failure from a coder idiosyncrasy — Block D addresses that, and only partly.
- **n = 40.** The 95% Wilson interval on 25/40 is approximately **[0.47, 0.76]** (my computation), and on 24/28 **[0.69, 0.94]** — the two intervals overlap, so the two calibers are not statistically separable at this n.
- **The sample is of *memories*, not of *conclusions*.** Agreement about which family a memory belongs to says nothing directly about the precision of the taxonomy over the conclusion sentences it is meant to diagnose.
- **The author wrote both the definitions and the assignments.** Agreement measures whether the definitions transmit, not whether they are correct.

---

## Block B — §5 addition (after **Internal.**)

**Agreement of the record.** [arg] The thirteen-family taxonomy was applied independently to a uniform random sample of 40 corpus records (seed 20261030; §4.6c). On the pre-registered main caliber — the 28 records outside the coders' `unsure=Y` union (packet §4) — agreement is **κ = 0.833 (24/28; pe = 0.147)**; over all 40 it is κ = 0.583 (25/40; pe = 0.101). Both are reported; the all-40 figure is kept because the exclusion is made on the coder's own judgement and the two numbers must be read together (§A.2). The disagreements are not uniform: the independent coder used F13 once where the author used it four times, and F1 four times where the author used it once; on no record did the two agree that either of those two families applies. The disputed items are those in which a step that was never taken is hard to distinguish from an instrument that measured the wrong thing. We cannot say which side is right: the author wrote the definitions and the assignments, and there is one coder. What can be said is that the boundary between the meta-layer and the instrument layer was written in prose and was not executable, and that on 12 of 40 items (30%) the coder could not decide between families at all. By the standard of §3.3 that is a failed criterion, not a noisy one.

**Proposed F1/F13 discriminator (v2 — written after the data; ⛔ not applied to Appendix A).** The repair is a two-question test, applied in order:

> **Q1. Where does the defect occur — in a reading, or in the choice of an action?**
> - A **reading** (an instrument produced a value, or I read one off): go to Q2.
> - The **choice of an action** (whether to ask, whom to report to, when to do it, whether to do it at all): **F13**.
>
> **Q2. Point the same instrument at the correct object with the correct inputs: would the reading become correct?**
> - **Yes** ⇒ the instrument is not broken ⇒ **not F1** (continue with the other families: F2/F5/F7 …).
> - **No** ⇒ **F1**.

[arg] **Tested, not asserted.** The rule was frozen (`BOUNDARY-F1F13-V2.md`, 21:10) before the sixteen items were read in full, then applied item by item (`BOUNDARY-F1F13-V2-RESULTS.md`). It changes **2 of 16** labels, both F5 → F13; agreement with the independent coder moves from 25/40 to 26/40, and κ from 0.583 to 0.611 (all-40 caliber; on the main caliber 24/28 → 25/28, κ 0.833 → 0.874). It does not touch the F1 over-use at all: v2 still places **one** record in F1 against the coder's four. It also fails on two items — #24 has no unique branch (two readings, each correct under its own caliber), and #29 is pulled into F13 although it is a wiring defect (F5). ⚠ **#29 is itself an `unsure=Y` item**, so v2's second change does not move the main-caliber number at all. The boundary is therefore **not repaired** by v2: the +0.028 is one item, and the round is post hoc. A v3 rule (frozen 21:19, `BOUNDARY-F1F13-V3-RESULTS.md`) repairs both failures but moves in the same direction as the blind coder on both of its two changes, which makes it indistinguishable from overfitting (§3.3 of that file).

[arg] **Why it is not applied now.** Appendix A is frozen and the κ reported above is computed against it. Applying v2 after seeing the disagreements would produce a second, better-looking coefficient that no longer measures what the first one measured — the same move §4.6b refused to make with the D1–D4 merge condition. v2 is a hypothesis to be pre-registered before the next blind round, not a correction to this one.

---

## Block C — §4 the three unsupported conclusions（⛔ 原样保留）

> 以下逐字引自 `AGREEMENT-20261030.md` §4（含其原有的 ⛔ 前缀与加粗；**2026-10-30 该文件第 2 条已随口径订正改写，此处同步**，并与 §1 一起改 —— 旧版把「全 40 条」当主口径，已撤）：
>
> - ⛔ **不能**说「13 族是完备的」：盲者的 `U` = **0 条**，但这只说明**在这 40 条上**都能塞进去，
>   不排除「因为只有 13 个选项，所以硬塞」——⚠ 这正是 `CODER-PACKET` §1 警告过的风险，而 0 条 `U` 本身就是它的弱证据。
> - ⛔ **不能**说「作者归类可复现」只是**单编码者**的读数：主口径 κ=0.833（n=28）看似高，
>   但它是拿**同一个盲者**比的，且**剔掉了 12 条自评不确定** —— 而「自评不确定」本身是**盲者自己的判断**，
>   不能当作独立信息。次要口径 κ=0.583（n=40）是中等。**要谈可复现性，必须用盲者 vs 盲者的地板**（见 `DRAFT-SECTION-AGREEMENT.md` §D.1：干净域 25/28 · κ=0.874）。
> - ⛔ **不能**说「作者离线」：干净域上作者 0.833、盲-盲地板 0.874，**同一量级**（这是当日订正掉的旧读法 —— 旧文在「作者才是离群点」一句上用的是错分母）。
> - ⛔ **不能**把这条结论搬到主线（v6 判决）上——三线规则：支线结论不当主线判决。

[arg] In the paper, the first bullet belongs beside §7's "Not that the four classes are exhaustive": `U = 0` is the **weakest** possible evidence of completeness, because the option set itself supplies thirteen attractors. The third bullet is an internal project rule, not a paper claim; it is preserved here so that the record of the round is not silently narrowed when this section is lifted into the manuscript.

---

## D. 复算与入口条件（我做的，2026-10-30）

| 项 | 读数 | 方式 |
|---|---|---|
| 附录 A 行数 / 格式 | 260 / 260 well-formed | 只读解析 `FAILURE-MODES.md`「## 附录 A」后的 ``` 块 |
| 答案表 | 40 行、40 个不同 slug、缺 0 | 只读解析 `CODER-ANSWERS.md` |
| 全部 40 条 | n=40, po=0.625, pe=0.101250, **κ=0.582753825** | 从 `AGREEMENT-20261030.json` 的 `detail` 重算 |
| 剔 unsure=Y | n=28, po=0.857143, pe=0.146684, **κ=0.832585949** | 同上 |
| 分歧结构 | 15 分歧 / **11** 标 unsure=Y / 4 未标 —— ⚠ 分母 = **那 15 条分歧**；换成全 40 条则是 **12** 条 unsure=Y（多出的 #14 与作者一致） | 同上（两个分母都实测：`dis=15`、`Y=12`、`dis∩Y=11` ⇒ 11+4=15、12−11=1） |
| Wilson 95% | 25/40 → [0.470, 0.758]；24/28 → [0.685, 0.943] | 我算的，非原件 |

⚠ **一处口径须写进论文**：Block A.3 的边缘分布用**主族**（40 条 → 13 个计数相加 = 40）。若改用**原始标签**计数（含 1 条 `M:F11+F2`，共 41 个标签），F2 会从 9 变 10，其余不变。两种都对，但不可混用——κ 是按主族算的，边缘表也必须是主族。

⚠ **未核面**：本文件没有重新读那 40 条记忆的原文；族归属的"对错"不在本轮测量范围内（本轮测的是**一致性**，不是**正确性**）。唯一读了原文的是 `CROSS-D1D4-F1F13.md` §5.1 记的那 4 条。

## Block D — §5 addition: reliability is not validity (blind-vs-blind floor + T2 triage)

> 建议位置：紧接 Block B 之后、仍在 **§5 Threats to validity**。这是对 Block A/B 的必要限定，⛔ 不是新结论。

### D.1 The floor: two blind coders, same packet, κ = 0.87 (on the frame the packet declares)

The packet's §4 declares, verbatim: *"`Y` entries are listed separately at analysis time and **do not enter the main agreement statistic**."* The main statistic therefore excludes the **union** of both blind coders' `unsure=Y` items — **12 records** (01, 06, 07, 14, 18, 22, 29, 30, 31, 33, 34, 37) — leaving **n = 28**. Excluding each pair's own `Y` separately would give n = 28 / 34 / 28 and put the three κ on different item sets; they would not be comparable.

A second coder (`blind-coder-3`) coded the same 40 records from the same packet, with no access to the first coder's answers. On the n = 28 frame the two blind coders agree on **25/28** (po = 0.892857, pe = 0.149235, **κ = 0.874062969**; Wilson 95% on the raw agreement = **[0.7280, 0.9629]**).

| pair (n = 28) | agree | po | κ |
|---|---:|---:|---:|
| **blind #2 vs blind #3** (the floor) | **25/28** | 0.892857 | **0.874062969** |
| author's v3 rule vs blind #2 | 26/28 | 0.928571 | 0.915279879 |
| author's v2 rule vs blind #2 | 25/28 | 0.892857 | 0.874439462 |
| author vs blind #2 | 24/28 | 0.857143 | 0.832585949 |

⚠ **Retraction of the earlier figures.** This block previously reported **33/40, κ = 0.803508772**, and a T2 of **10** — both computed on **all 40** records, i.e. on a denominator the packet explicitly excludes. Those figures are **withdrawn**; the all-40 numbers are retained only as a secondary caliber in `BOUNDARY-F1F13-V3-RESULTS.md` §2.2.

**This number is a reliability floor, not a validity result.** It says the packet's written definitions are reproducible across two readers who never spoke. It says nothing about whether those readers are right.

⚠ **And the v3-vs-floor comparison is not a fair comparison of instruments.** v3 was fitted on these same 16 items *in the direction of blind #2's labels*, so its 0.915 is inflated by construction, while the 0.874 floor comes from an independent pair. **In one phrase: the v3 gain is an improvement on the training set, ⛔ not on a held-out set** — both relabellings were made *after* the blind coders' answers had been read. The floor is the only one of the four rows produced by two parties who never saw each other's labels. The statement "κ(v3, blind2) > κ(blind2, blind3)" must therefore **not** be read as "the rule agrees with humans better than humans agree with each other".

### D.2 Splitting the author's disagreements by whether the two blind coders also disagree (n = 28)

| cell | n | reading |
|---|---:|---|
| T1 all three agree | 23 | undisputed |
| **T2 both blind coders agree, author differs** | **2** | the author departs from the written text (`#15`, `#24`) |
| T3 blind coders differ, author matches one | 3 | the item is ambiguous, and the author is inside the ambiguity (`#08`, `#11`, `#13`) |
| T4 blind coders differ, author is a third answer | 0 | — |
| **total** | **28** | plus the 12 `unsure=Y` records excluded by §4 = 40 |

⚠ **Retraction:** the earlier 23 / 10 / 5 / 2 split was computed on all 40. Of those ten T2 records, **eight** (01, 07, 18, 29, 31, 33, 34, 37) carry `unsure=Y` from at least one blind coder — i.e. they are items at least one coder said they could not decide. Using them to demonstrate "the author departs from the text" is using a disagreement the design deliberately set aside as evidence.

⚠ **T2 does not mean "the author is wrong on two items"** — §D.4 states what it does license. And note why `#29`, the counter-example for "agreement ≠ correctness", sits **outside** this frame: both blind coders marked #29 `unsure=Y`. It remains a valid *conceptual* counter-example, but with a **corrected mechanism**. `#29`'s file contains **two different incidents**: the 09-27 "no backup of a file outside git" (F5) and the 10-02 "`write_text` normalising 93 isolated LFs" (F6). Both coders read a different passage, and **both passages really are in the file**. ⇒ The two readers can agree while choosing different passages, because **the record itself does not designate which passage is the headline**. This is not a common misreading — neither I nor the second reader could find one — and it is a stronger form of "agreement ≠ correctness": the agreement is real and the record is genuinely under-determined. ⭐ An independent zero-label referee reached the same reading without seeing any of this (`VALIDITY-REFEREE-4-RESULTS.md` §2), so `#29` is corroborated by two independent routes; under incident expansion `#29` and `#37` are records on which **all three readers are right**. ⚠ The *cleanest* "agreement ≠ correctness" examples, however, are `#07` and `#31` — see §D.4.

### D.3 What the triage found (n = 2, and why that is a limit, not a result)

Both clean-domain T2 records (`#15`, `#24`) were re-read and their **own sentences** quoted; each family was then tested for a **literal** match to its symptom or to one listed trigger (`VALIDITY-TRIAGE-T2.md`, with the quote and the matched clause in every cell).

⚠ **Evidence hierarchy — the primary evidence here is the referee, not this paper's adjudication.** A zero-label referee (`referee-blind-4`), which was forbidden to open any labelled file and which returned **before** this adjudication was published, independently assigned **`#15` → F1** and **`#24` → F2** (`VALIDITY-REFEREE-4-RESULTS.md` §4). The author's adjudication in `VALIDITY-TRIAGE-T2.md` reaches the same two answers, but it is **no longer independent**: the referee's raw table was opened by the author during a later batch read, and that table contains both answers (index 3 → `#15`→F1, index 5 → `#24`→F2). ⚠ The index confusion is disclosed in `VALIDITY-TRIAGE-T2.md` §0.0. ⇒ quote the referee for validity; the author's adjudication is corroboration only, and **the two answers were deliberately not revised afterwards**.

| record | author | blind ×2 | verdict | why |
|---|---|---|---|---|
| **#15** `feed-test-syntax-error-masquerades-as-red` | F3 | F1 / F1 | **the blind family is licensed** | F3's symptom is **reversed** — the gate never ran (`SyntaxError`, module import failed) and reported **8 failed**, i.e. red, not a vacuous pass. F1's trigger *"the negative control was built at a coordinate the criterion does not read"* holds literally: the control was built at the syntax layer, the criterion reads empty-switch behaviour. |
| **#24** `json-valid-is-not-json-loads` | F1 | F2 / F2 | **the blind family is licensed** | F2's symptom holds literally: one word ("valid JSON") under two definitions, both numbers correct. F1's trigger *"the probe is not the object's own constructor"* also holds literally, **but F1's boundary note excludes it** — `json_valid` is correct under its own definition; the ruler is not broken and the object is not mis-measured. |

| verdict | n |
|---|---:|
| the blind family is literally licensed, the author's is not | **2** |
| the author's family is licensed and the blind's is not | **0** |
| both families literally licensed | 0 |
| neither family is licensed (definition gap) | 0 |

⚠ **n = 2.** Under an even split the probability of a 0/2 outcome is **2⁻² = 0.25**, so this carries **no statistical conclusion**. The earlier 2⁻¹⁰ ≈ 0.001 belonged to the withdrawn 10-item frame. What the two records do provide is **per-item, checkable evidence**: each cell carries a verbatim quote and the clause it matches, so a third adjudicator blind to the labels can overturn either one — and with n = 2, one overturn flips the outcome. That third adjudicator has now run: the zero-label referee reached **F1 / F2**, identical to the table above, and it did so without access to any label (`VALIDITY-REFEREE-4-RESULTS.md` §4). ⚠ Its agreement is the **validity** evidence; this paper's own adjudication is not independent of the author and was additionally exposed to the referee's answers (§D.7).

✅ **One thing that survives independently of n:** the codebook's three columns have **no priority order**. In `#24` a trigger is literally satisfied and then excluded by the boundary note, so a coder who works from triggers and a coder who works from the boundary note will **legitimately** land on different families. That is a defect of the codebook, not of either coder.

### D.4 The claim this licenses, and the four it does not

**Licensed:** *the **reproducibility of the author's implicit labeling relative to the written definitions** is κ = 0.833 (24/28), the same order as two strangers reading only those definitions (κ = 0.874, 25/28) — a statement about reproducibility, ⛔ not about who is right.*

**Two numbers, reported side by side and ⛔ never merged** — each carries its own frame:

| # | number | frame | what it measures |
|---|---|---|---|
| 1 | **main κ on n = 28: author vs blind #2 = 0.833 (24/28); blind-vs-blind floor = 0.874 (25/28)** | the **clean frame** the packet §4 declares | reproducibility |
| 2 | **zero-label referee, clean disputes: `#15` → F1, `#24` → F2 — 2/2 agree with the paper's adjudication** | the **clean frame** | validity, on the only two items that are disputed inside it |
| 3 | **multi-incident structure: the referee found a second incident in 5/10 disputed records; expanding by incident gives author 2/10, blind 8/10, and leaves only `#07` and `#31` matched by nobody** | the **all-40 frame** — ⛔ outside the main statistic (8 of these 10 carry `unsure=Y`) | a property of the **coding format**, not of any reader |

⚠ **Three figures, three frames — ⛔ they are never merged into one number.** Number 2 is the validity evidence and rests on the referee alone (§D.7 explains why the paper's own adjudication cannot be counted as independent). Number 3 is a structural finding about the unit of coding; it is not an error rate and not a distribution over all 40.

⚠ These cannot be combined into one figure. Number 2 is retained because its **per-item evidence is checkable**, not because it is a statistic. Inside the clean frame the disputed set is only **2 records** (`#15`, `#24`), and on both the zero-label referee independently landed where this paper's adjudication did (F1, F2 — `VALIDITY-REFEREE-4-RESULTS.md` §4). That is a confirmation of two items, ⛔ not a frequency estimate.

### D.4.1 ⚠ What the multi-incident reading retracts

**The earlier sentence of this block — "the author's labels were unreliable / the author is the outlier" — is withdrawn.** Under the multi-incident calibre the author's *entire* disagreement with the blind coders reduces to **two records**, `#29` and `#37`, and in **both** the author labelled the **second** incident while both blind coders labelled the **first** — the same direction twice. `#29` is now corroborated by **two independent routes**: this paper (labels seen, text quoted verbatim) and the zero-label referee, which was forbidden to open any of this paper's files.

**The strongest sentence we are entitled to:**
> "A coding format that stores **one primary family per file** will record 'two readers chose different incidents' as 'two readers disagreed', on any record that holds more than one incident. In the disputed set, 5 of 10 records are of this kind; expanding by incident takes the author's disagreement from 10/10 to 8/10, leaving only two records (`#07`, `#31`) that nobody matched."

⚠ **One paired test, never two separate binomials.** The ten records are the **T2 domain** — selected so that both blind coders agree **and** the author differs — ⛔ not a random sample, so both rates are conditional on this domain. ⚠ They are **not** of the same kind: the **7/10** is literally one measurement printed twice (the two blind coders are identical on all ten), while the **0/10** is *not* fixed by construction — the selection pins "author ≠ blind", and this rate is "author vs **referee**", a third party the rule says nothing about. On those same ten records the referee matches **only the blind coders on 7** and **only the author on 0** (3 match neither) ⇒ sign test under "no side preference": p = 0.5⁷ = **0.0078**; under the incident-expanded calibre **8 vs 0**, p = 0.5⁸ = **0.0039**. ⛔ **The earlier figures `P(X ≥ 7) = 1.55e-06` and `P(X = 0) = 0.449` are withdrawn**: their null was "a reader pastes one of thirteen families at random", which nobody claims — the referee and both coders read the same §2 — and a ten-record paired test cannot go below 2⁻¹⁰ ≈ 9.8e-04. The discriminating evidence remains the **juxtaposition on the same items under the same definitions**, never "0/10 proves the author wrong"; and the two blind coders are **identical on all ten by construction**, so `7/10` is one measurement, ⛔ not two independent confirmations.

⭐ **The clean live example of "agreement ≠ correctness" is `#07` and `#31`, not `#29`.** On both, the two blind coders agree with each other (`F1`/`F1`) and the zero-label referee lands on a **third** family: `#07` author F13 / blind F1 / referee **F5**; `#31` author F12 / blind F1 / referee **F3**. That is stronger than `#29` — `#29` is "two readers picked different passages", these are "**two readers who agree with each other are both displaced by a third independent reader**". ⚠ Both sit outside the clean frame (`unsure=Y`), so they illustrate; they do not estimate.

⚠ **Bias direction — must be stated with the finding, not after it.** The referee was required to write a **verbatim quote** in every cell, which mechanically favours families whose **symptom sentence is quotable**. If the author's labels came from a root-cause/trigger axis, the design penalises them by construction. This is simultaneously the source of the multi-incident finding **and** its own confound; ⛔ the paper may not report one half without the other. ⚠ **Its antecedent is not established** — it is a *possible* confound, recorded here so the finding is not read as unbiased, and ⛔ it may not be promoted into an explanation of *why* the author's labels differ (see the retraction immediately below).

⚠ **A claim we must NOT make — now formally retracted, not merely set aside:** "the author sits on the trigger axis while the blind coders and the referee sit on the symptom axis." Two reasons, and the second is the stronger one:

1. **Nothing measured it.** No instrument here codes the **selection** axis of any reader. The referee quotes symptoms because a verbatim quote is what the referee was asked to produce — that is the output format, not the reason a family was chosen.
2. **The one measurement that bears on it points the other way.** Of the 56 blind-coder reasons, **38 (67.9%) cite a listed trigger verbatim** and only **13** state the symptom alone (`TRIGGER-ROLE-CHECK-20261030.md`; Dice lens in §D.5(b): trigger-read reasons score 0.0860 against their own list, symptom-read ones 0.0000). At the citation level the blind coders are **trigger-anchored**, not symptom-anchored.

⇒ The axis story is an **interpretation with no support and one counter-measurement**; it is withdrawn here and ⛔ must not reappear in the paper, including as a "possible explanation" for the referee's agreement with the blind coders.

⛔ **Not licensed:**
1. "the author was wrong on two (or ten) records" — on the contrary: of the author's ten disagreements in the disputed set, **two** (`#29`, `#37`) resolve to the **second incident** of a multi-incident record, and on the only two records nobody matched (`#07`, `#31`) the author is no more wrong than the blind coders — all three answers differ.
2. "the thirteen families are valid" — κ measures reproducibility, and `#07`/`#31` show two coders can reproducibly agree on a family that a third independent reader rejects.
3. "the families are mutually exclusive" — `#24` shows a trigger and its own boundary note pointing at different families. The earlier `#18` "genuine overlap" example is now **outside** the main-statistic frame (`#18` is `unsure=Y`), so overlap survives only as a **hypothesis** supported by the archived triage, not as a clean-domain result.
4. "v3 beats the blind coders" — v3 was fitted toward blind #2 on these items; see §D.1.

### D.5 A structural note for §3.3 — split in two, one half supported and one half **refuted**

Both halves were tested on **all 28 clean-domain records**, not on the disputed subset.

**(a) ✅ Supported, but n = 2: the trigger lists do not *arbitrate* between two candidate families.** On the only two disputed clean records the deciding evidence was, respectively, the **symptom sentence** (#15: F3's symptom is reversed) and the **boundary note overriding a literally satisfied trigger** (#24).

**(b) ⛔ Refuted: "the trigger lists do not carry discrimination" / "coders don't actually work from them."** All 56 `reason` strings written by the two blind coders across the 28 clean records were classified against each coder's **own** family's trigger list: **38/56 (67.9%) name a listed trigger verbatim**, 5 are near-misses that fail literally, 13 state only the symptom (`TRIGGER-ROLE-CHECK-20261030.md`; all 56 rows printed with the matched clause). The trigger lists are therefore **operative for identification**.

**A second, orthogonal lens on the same 56 strings — built without this paper's three-value labels.** Each reason was compared by **character-bigram Dice** against the trigger-condition text of its own family and of the other twelve, and ranked. The null is uniformity: rank 1 under chance = 1/13 ≈ 7.7%. If the thirteen lists merely shared a common vocabulary, a reason would score about equally against all thirteen.

| manual reading | n | own family ranked 1st | median own-family Dice | Dice exactly 0 |
|---|---:|---:|---:|---:|
| **trigger** | 38 | **35/38 = 92.1%** | **0.0860** | 1/38 |
| boundary | 5 | 3/5 = 60.0% | 0.0194 | 2/5 |
| symptom | 13 | 6/13 = 46.2% (median rank 6) | **0.0000** | 7/13 |

Pairwise baseline over the 156 family pairs = **0.0165** ⇒ the trigger group's self-similarity is ≈ **5.2×** that. This rules out one alternative explanation: lists that were only shared boilerplate could not reach 92% own-family rank 1. ⚠ **The p-value sometimes quoted for this row (6.87e-36) is nominal only and is not used here**: the 38 strings are not 38 independent observations — they are 28 records × 2 coders, and the two coders' reasons for the same record are near-duplicates. The gap stands on the counts and the Dice medians, not on that p.

⭐ **The weight is in the gap between groups, ⛔ not in the 38/56 point estimate** — 92.1% / 0.0860 against 46.2% / 0.0000. The gap is what shows the three-value reading carries **discrimination**: the strings read as trigger-citing are independently the ones that resemble their own trigger list; the strings read as symptom-only are almost entirely free of shared bigrams with it.

⚠ **Three limits, stated in the same breath:**
1. Dice over ≤30-character strings is a **coarse instrument** — the absolute scores are small (0.086). It separates "shares wording" from "shares none"; it **cannot** tell whether the coder reasoned *from* that clause.
2. It measures **lexical overlap**. A coder may simply be **paraphrasing the family's own wording** rather than deriving the label from the list.
3. This lens is **not an independent judge**. It was built by parties already involved in this study, over the same data — a **second lens on one data set**, ⛔ not a third blind coder.

⇒ The correct sentence is narrower than the one this block previously carried: the lists **identify** but do not **separate**. The earlier wording generalised from the T2 subset (the arbitration scenario, n = 2) to all records (the identification scenario) — the same "conclusion about one domain drawn from a different domain" error the recorder is cataloguing.

**(c) ✅ Now data-supported (upgraded from hypothesis): the codebook's *granularity* is wrong for multi-incident records.** The format stores **one primary family per file**, and **5 of the 10** disputed records hold more than one incident (independent zero-label referee). ⚠ **Corroboration is uneven across those five.** The five are `#18`, `#29`, `#33`, `#34`, `#37` (the study's rule counts a record when the referee wrote two *family* labels; `#01`'s second entry is `U` and is therefore **not** one of them). For **three** of the five there is a non-referee route to "a second family is instantiated in this file": `#18` — both blind coders named `F11`, which the referee files as the second incident; `#29` and `#37` — the author's pre-referee label is exactly the referee's second family (`F5`). For **`#33` and `#34`** the second incident (`F8` in both) is named by the **referee alone**. On such a record, two readers who each pick a different incident are recorded as disagreeing while both are right. This is a property of the **format**, not of any reader. ⚠ It comes with the confound recorded in §D.4 (verbatim-quote requirement favours symptom-quotable families) — the two must be stated together.

**What still stands structurally:** identification ≠ arbitration, and the codebook has **no precedence rule** between a trigger and the boundary note (`#24`). A novel instance can pass none of the listed triggers — **18/56** stated reasons (13 symptom-only + 5 near-miss) found no literal trigger, which is consistent with the lists being incomplete enumerations, though it does not prove the records lack one. If others are to use these definitions, the trigger lists should be read as examples, the operational test (symptom plus boundary note) needs a stated precedence, and the unit should be **the incident, not the file**.

⚠ **Scope limit.** The 38/56 count classifies the coders' **stated reasons**, not whether each record instantiates a trigger. A coder who writes only the symptom does not establish that the record lacks a trigger. The 6 records with symptom-only reasons on both sides are therefore an **open question**, not a measured coverage gap.

### D.6 The definitions were never versioned — the "same definitions" claim rests on a reconstruction, not on a mechanism

The codebook's §2 (the F1–F13 definitions) has **no version control**: the file is untracked, the repository has no remote, and the 13:32 snapshot predates the packet's creation, so **no earlier copy exists on disk**. Three mutually invisible parties (blind #2, blind #3, `referee-blind-4`) were asked to work from "the same definitions". Nothing in the pipeline **guaranteed** that; it was, at best, **asserted**.

**Declared, in the form the record supports:**
> **作者声明 §2（第 34–118 行）内容未改；无原版可比，故此声明未经独立核验。**

⚠ That is the honest ceiling: **it is the author's word**, not verification.

**What the author can additionally show — self-evidence, not independent verification.** For this session the guarantee is recoverable by replay: the packet was created once at 20:44:47 local, four subsequent edits are recorded verbatim in the session transcript, all four fall inside §3 (sampling frame) and none touches §2. Replaying the creation plus the four replacements reproduces the file on disk **byte-for-byte** (19,148 bytes / 11,457 chars / LF-only; sha256 `a409b01bdc6b7aeb6e53b3e97cd895a77241d27ca77157bf1105b15c31699d84`, byte-level), and the §2 block alone hashes to `c21310b6…` (85 lines / 3,548 chars) — the value a second party had recorded. ⚠ ⛔ **That agreement is not an independent confirmation of a reported number; it is agreement on a slicing convention.** The rule was never written down, and one block of bytes therefore yields three different hashes: 1-based lines **34–118 inclusive, without the trailing newline** ⇒ `c21310b6…` (85 lines / 3,548 chars / 8,796 bytes); the **same** lines *with* the trailing newline ⇒ `1dbee9f8…` (8,797 bytes); and starting at line 35 ⇒ yet a third value (84 lines / 3,530 chars — the same block one line shorter). A reader who picks one convention and compares it against a record made under another concludes that the two records disagree — **the rule is ambiguous, and an ambiguous rule is not a rule**. The re-slice done on 2026-10-30 is the live demonstration: it derived `1dbee9f8…` first and only recovered `c21310b6…` by dropping the trailing newline (`PAPER-LANE-VERIFICATION-20261030.md` §B.3 records both). The two records never disagreed about the bytes; they disagreed about the cut. All three readers read §2 after its creation and before any §3 edit, so **for this run the definitions were in fact identical**. ⚠ This replay is run by the author on the author's own transcript; it is **not** an independent check and must be labelled as such wherever it is cited.

⚠ **But the paper must not present that as methodological care.** It is a **forensic reconstruction from a session transcript**, not a property of the design. The correct Limitations sentence is: *the coding codebook's definition block was not versioned, and the claim that three mutually invisible judges used the same definitions is supported here by reconstruction, not by any mechanism — the same guarantee would not survive the next edit.*

⚠ **And it is unrecoverable in the other direction**: `AGREEMENT-20261030.md`'s earlier statement that all 40 records were the pre-registered main calibre **cannot be verified** — that file was rewritten before any snapshot, has no diff and no history. It may be reported only as an event ("the summary's calibre label was corrected by the author on 2026-10-30"), ⛔ never as evidence that a calibre error was detected.

### D.7 A disclosed procedural breach: the author opened the referee's answer key

During this round the author opened `VALIDITY-REFEREE-4.md` — the zero-label referee's raw table — in a batch read. **That table contains the referee's answers for both clean-domain disputes**: row 3 is `#15` → F1, row 5 is `#24` → F2. The author's first justification — "it covers records 1–10 of the sample, so it does not contain `#15`/`#24`" — **was wrong**: the first column is the **dispatch index** assigned when the referee was sent the records (`1→01, 2→07, 3→15, 4→18, 5→24, 6→29, 7→31, 8→33, 9→34, 10→37`), not a sampling id. Reading a column's identity from its position instead of from the dispatcher's definition of that column is the same error class this paper catalogues.

**What this does and does not affect:**

- The author's two verdicts were **already on disk** before the file was opened, and **were not revised afterwards**: the edits made after that read touched the header and §4, never §2. ⛔ That is a **time ordering**, not independence — the author could have adjusted and the record cannot prove otherwise.
- **Validity evidence for these two items therefore rests on the referee alone.** It was blind, forbidden to open any labelled file, and returned before this adjudication was published.
- ⛔ The two verdicts were **deliberately frozen** once the breach was identified: revising them afterwards would destroy the only remaining inference.

⚠ **Why this goes in Methods and Limitations rather than being quietly dropped.** The asymmetry is total: **disclosed, it is a procedural blemish the reader can price in; undisclosed, the exact agreement between author and referee becomes an unexplainable coincidence** — and an unexplained coincidence between a labeller and an independent judge is precisely the phenomenon this section exists to warn about.

## E. 到期与作废条件

1. 附录 A 任一行的族被改动 ⇒ 本节的 κ 立即作废，须重跑 `code_agreement_20261030.py`。
2. 若 v2 判别句被写进 `FAILURE-MODES.md` 并据此**重分配**任何条目 ⇒ 本节必须改写为「v1 轮 vs v2 轮」两轮对照，⛔ 不许把两轮的 κ 并列成同一件事。
3. ~~出现第二个独立编码者 ⇒ 主读数改为 3 人一致性（或两两 κ + 区间），本节单编码者的限制段须重写。~~
   ✅ **2026-10-30 21:2x 已发生**：第二个盲编码者已落盘（`CODER-ANSWERS-3.md`）。主统计（干净域 n=28）上
   盲-盲 κ = **0.874062969**（25/28）；全 40 条口径 = 0.803508772（33/40，⛔ 次要口径，见 Block D §D.1 的撤回说明）。
   ⇒ 本条已触发：Block A 的「单编码者」限制段由 **Block D** 取代，⛔ 不得再把作者 vs 单一盲者当作唯一读数。
   ⚠ 但**三人一致性未算**（作者不是盲者，三人 κ 无意义）⇒ 已改为「盲-盲地板 + T2 裁定」两条并列，⛔ 不合并成一个数。
4. 若 `CODER-ANSWERS-3.md` 被改判或重跑 ⇒ Block D 全部作废。
