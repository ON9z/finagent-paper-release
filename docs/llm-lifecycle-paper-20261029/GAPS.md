# GAPS — what the paper needs but does not have

Written 2026-10-29. Each gap states: what is missing, why it blocks a specific sentence, the **minimal** experiment or command that closes it, and what may **not** be said until then.

Ordering is by "would a reviewer reject on this alone", not by effort.

---

## A. Contradictions between two artifacts (verbatim from both sides — not resolved here)

### A1. How many of the 16 faces qualify? 2, 7, or 9?

- `docs/marathon/A5-llm-instantiation.md:482` — 「本表要交付的读数：**只有 2/16 面同时说得清禁令、且其差别已有生产者和判决器**」
- `docs/marathon/A5-llm-instantiation.md:1003` — 「**结构计数**（有禁令 + 有生产者 + 有判决器）= **7/16**」

Same file, both current, both labeled as the count of the same face list. They differ because line 482 additionally requires the difference to be *derivable from the formalism*, while line 1003 does not.

- Third figure, `docs/lifecycle-formalism-conformance-20261026.md:17` — 「有生产者的面 | 6 / 16 | 「谁生产输入」格不以 ⛔ 开头」
  versus `A5:1003`'s structural count which credits 7 faces. The conformance checker's `producer_present` is 6 (I re-ran it, C04); the census's 7 counts a different set of cells.

**Update 2026-10-29 (this session, measured).** A producer for `7/16` exists after all: `python -X utf8 scripts/_lifecycle_face_census_20261018.py` prints it, with the per-face list `['持续学习/抗遗忘', '推理/解码', '版本管理', '结构', '蒸馏', '评测/课程', '量化/压缩']`. But the producer shows the number is not a measurement:

- it is `set(table rows marked ✅) ∪ set(CORRECTED)`, where `CORRECTED` is a **hand-entered dict of five faces** (`:48-73`), each entry citing an A5 line;
- a pure conjunction over the table's own cells gives **4/16** (`设计 · 评测/课程 · 持续学习/抗遗忘 · 版本管理`) — I computed this from the conformance checker's JSON export;
- the census then compares its own count against the document's declaration (`:291-297`) and prints 「✅ 机械计数与文档声明一致」. That is a check of a number against the same number's prose source, not an independent check.

⇒ The honest formulation, now used throughout the paper: **`7/16` is a composite of a measurement and a decision log**, not a measurement. Print the composite with its two parts, never alone.

**Status**: I still do not pick one. The paper reports 9 / 4 / 4 / 5 / 2 / 7 with the predicates named, and states they answer different questions.

**Remaining minimal fix**: the census should print the two components separately (`table-only = 4`, `CORRECTED = +5`) rather than only the union, so a reader can see which faces are hand-entered without reading the source. Ten lines. Until then, the paper states the decomposition in prose and cites `:48-73`.

### A2. The formal spec contradicts itself across sections (self-corrected, but both survive)

- `docs/llm-lifecycle-transfer-formal-spec-20261022.md:63` — 「⇒ **结构计数 6/16**；**严格 GOAL §0 口径（差别必须由形式化推出）2/16**。两个数都报（L-2/L-3）。」
- `docs/llm-lifecycle-transfer-formal-spec-20261022.md:239` — 「⇒ **§1 的 `6/16` 是过期快照**，不是今天的读数。差的一面 = `推理/解码`。」

**Status**: resolved in favour of 7/16 by §6, and §1 carries a strikethrough pointer. Acceptable. **But** the file is append-only and the stale number is still in the body: any automated citation extractor will pick up 6/16.

### A3. Did anyone measure quantization loss independently?

- `docs/llm-lifecycle-marathon-20261028.md:93` — 「**没有做过「量化损失」的独立测量** —— 我们的读数里模型精度与量化误差是混在一起的。」
- `docs/llm-lifecycle-marathon-20261028.md:94` — 「⚠ **2026-10-29 订正（台账 §87.1）**：**这句不成立** —— A5「量化/压缩」行记着**已有读数**：`probe_eval.json` N=32（bf16 28 vs nf4 25）…」

**Status**: the correction is inline and dated. The paper should cite the corrected statement. The residual gap is the one the correction itself names: 「单 seed · 单量级 · 是否泛化未核」.

### A4. Two files with near-identical names, one of which is authoritative

- `docs/llm-lifecycle-transfer-formal-spec-20261022.md:224-225` — 「**两个文件都叫 `*lifecycle*census*`，只有一个是 A5**。」

**Status**: not a contradiction but a citation hazard the source itself records. Any external reader following a path citation has a 50% chance of landing on the wrong file. **Minimal fix**: the paper cites by absolute path plus section heading, never by bare filename.

---

## B. Fatal gaps

### B1. The headline coverage number is asserted, and its re-tests do not test it

**Missing**: the strict predicate — *the difference is derivable from the formalism itself* — has no executable form. It is a sentence in a hand-maintained document (`A5:482`).

**Update 2026-10-29** (rewritten after re-reading and re-running the census script; the earlier version of this paragraph — "two independent recounts both print 2" — is **withdrawn**).

`2/16` is **not produced by any computation**. It is a module-level constant:

- `scripts/_lifecycle_face_census_20261018.py`, module constant `DECLARED_GOAL_COUNT = 2`, whose own trailing comment reads 「⛔ 用户裁决的编码，非复算」. **Cite it by symbol, never by line**: within half an hour the same constant was cited at `:77`, `:88`, `:91` and `:93` by different readers, each time because text was inserted above it — two of those four appear in this paper's own earlier drafts.
- Exactly one assignment exists in the file, and it is a literal; no function returns it.
- The script says so in its own output: 「⛔ 本件**从未计算它**（模块级常量 `DECLARED_GOAL_COUNT` · **当场验字面量赋值 = True**）… 真复算需要一个 `derivable(face)` 函数（**此刻不存在**）」.
- That self-check is the strongest form of this evidence available: the run re-parses its own source and confirms the value is a literal, so "it is not computed" is printed by the same run that prints the number. **I verified it goes red**: on a copy of the script, replacing the constant with `len([1, 2])` and with `2 + 0` each flips the printed value to `False`; replacing it with an undefined name `OTHER` aborts the run at rc=1 before the line prints. No variant prints `True`.
- Its provenance, per the same comment, is a **user adjudication** (L-2/L-3, 2026-10-18), not a measurement. ⚠ The cited source `A5:731-738` is itself stale: today those lines are the `量化/压缩` section. The live text is `A5:1012-1013` (「严格按 `GOAL §0` 的口径 —— 差别必须**由形式化推出** —— **仍是 2/16**」) and `A5:485`.

**Why the "two recounts" argument was empty.** Both counts are of the *ban column's label*, and both answer a different question from "derivable from the formalism":

- ✅ = `评测/课程`, `持续学习/抗遗忘`; 可声明 = `结构`, `语料/数据构建`. Different face sets, different questions.
- The label distribution is not concentrated: as the table is written (`A5:470-476`; reproduced by my own recount) it is `✅2 · 可声明2 · 条件式4 · 说不清7 · 元面1 = 16`. The document then reclassifies `蒸馏` to 可声明 (`A5:483-484`), giving `可声明3 · 说不清6` and leaving `✅2` alone. **Both readings are correct for different questions and must not be subtracted.** Under the first, two classes have exactly two members; under the second, one does and `2` is the smallest class bar the singleton. Either way, *a count of 2* carries no information about *which faces the strict criterion selects*.

**What is true, and stronger**: `2/16` **has never been produced by any recomputation**. The only number a predicate in that script returns is 2 — for a different question (is the ban column marked ✅) — and face agreement does not transfer, because the strict criterion is *derivable from the formalism*, which no code embodies. That is a live specimen of D1 — a numeral whose strength exceeds whatever produced it — and here the defect is not merely unverified: **it has no computational producer at all**. It does have an adjudicator, which is a different kind of thing (see next paragraph).

**It has a source, and the source is legitimate — say so.** `2/16` is an **expert adjudication** (L-2/L-3, 2026-10-18), recorded at `docs/decisions-20261018-batch21.md:28` and restated at `docs/lifecycle-face-census-20261018.md:100` and `A5:1012-1013`. The paper therefore cites it as an adjudication and never as a measurement or a reproduced figure. ⛔ Writing "the number has no source" would be false and is an easy thing for a reviewer to knock down; writing "it has a source and no computation" is both true and harder to attack.

**The adjudication has content, not just provenance.** `A5:1012-1013` states the criterion it applied: three bans (`蒸馏`, `量化/压缩`, `版本管理`) are 「该面自身可判」 — judgeable within the face — and ⛔ not predictions derived from the marathon formalism. So the distinction behind `2/16` is *face-local ban* versus *formalism-derived prediction*, which is exactly what a `derivable(face)` predicate would have to mechanise. The right characterisation is therefore "the criterion is stated and not mechanised", ⛔ **not** "the number's origin is unknown" — the first is a limitation on reproducibility, the second would be false.

**A half-fix left this constant in place.** Eleven days earlier the same file had already been repaired for the same disease: `docs/lifecycle-face-census-20261018.md` §订正② (2026-10-18 13:43) records that the census hard-coded the document's declaration as `DECLARED_STRUCT_COUNT = 3`, and the repair made the *structure count* read from the document instead. The neighbouring `DECLARED_GOAL_COUNT = 2` was not touched — same file, same cause, left behind — and eleven days later it was quoted as if it were a recomputation. This is the partial-repair failure the paper's taxonomy exists to catch, in its own apparatus.

⚠ Do **not** use the `7/16` agreement to license `2/16`. In the same run the mechanical structure count and the document's own declaration both read `7/16` (`A5:1003`) — a genuine ✓ — but that predicate is *ban + producer + judge*, which is a different question. The two numbers are answers to different questions; neither supports the other.

**Why it blocks**: the abstract's first number would be a quoted sentence rather than a reproduced measurement — precisely the defect class (D1) the paper is about.

**Minimal experiment**: write the strict predicate as a function of the formalism text — for face `F`, does the formalism entail a testable difference without reading the hand-written ban cell? If it cannot be written, that is itself the finding, and `2/16` is demoted to *the author's reading* permanently rather than pending.

**Until then**: the paper reports `2/16` as 「用户裁决的读数（2026-10-18 L-2/L-3）」 — never as a recomputation, and never as corroborated by the ban column.

### B2. The defect taxonomy is validated circularly — and before this paper one of its four classes had no executable criterion

**Missing**: the class boundaries were drawn by the same author who wrote the known-bad samples (C20). There is no independently labelled corpus, no precision/recall, no measure of how many real defects the rules miss or how many false alarms they raise on ordinary prose.

**Worse, found 2026-10-29 while recomputing C20**: the rule table (`scripts/_ledger_checklist_20261029.py:36-57`) has **four** entries — A, A2, B, D — and the docstring's four classes are A, B, C, D. **Class C (segment reported as total) has no rule and no test sample.** The five bad samples are `A ×2, A2, B, D`; the four good ones are `A, A2, B, D`. The headline 「5/5 · 4/4」 is therefore coverage of **three of four classes**, not four. Class C is real and has a documented retraction [C21], and the checklist cannot detect it.

**This is a statement about the checklist, not about the paper.** `predicates_d1_d4.py` (§4.6) supplies the first executable criterion D3 has had. Having a criterion is not having validated one: on the frozen sample D3 fires once against an applicable denominator of two, with zero hits in the lower half, so under the pre-registered rule it is **unsupported**. Nothing above is withdrawn by the existence of the predicate.

**Why it blocks**: contribution K1 is currently "we have a taxonomy and a regex that fires on our own examples". A reviewer will read that as a demo, not a result — and will notice the missing class before we do if we do not say it first.

**Minimal experiment** (zero GPU, ~1 hour; this is the priority task):
1. Write D1–D4 as **executable predicates over artifacts** (not over prose), including the missing D3.
2. Sample blocks from a frame **not chosen by the author** — the assigning agent offers the ledger's 93 open items plus the ledger itself; the frame must be fixed and recorded before running.
3. Run each predicate; report **per-class hits and per-class false positives**, with the denominator printed.
4. Hand-label a fixed subsample blind, and report raw counts alongside any agreement coefficient (a kappa on a high base rate can move the wrong way; report both).

**The rule that replaced it (written after the round, 2026-10-29)**: agreement numbers may appear, but only as agreement — never converted into precision, recall or a defect rate, because there is one labeller and no truth. The paper may claim only that *each of the four classes has a predicate that fires on known-bad input* — and must say, in the same sentence, that this is a self-test the author wrote, that the independent-sample record is D1 and D3 unsupported and D2/D4 concentrated in the later half (§4.6), and that a blind labeller reproduces none of the four classes' readings (§4.6b).

**Status 2026-10-29: all four steps done; the fourth one falsified the detector.**

- Step 1 — `predicates_d1_d4.py` implements all four classes (D3 included) with four outcomes per pair, `hit / clear / unjudged / na`, and a self-test that requires every class to reach all three of `hit`, `clear`, `unjudged`. `--selftest` → PASS rc=0. Both cannot-judge paths (missing dir, empty dir) return rc=3 with the words "not a pass".
- Step 2 — the frame `PREREG-D1D4-sampling-frame-20261029.md` was written by the assigning agent, not by me, and reproduces exactly against the tree: population 2,236, sample 124, halves 62/62, 0 missing files, 31 reserved.
- Step 3 — the official run uses the staging directory of 124 byte-identical copies and the pre-registered block rule (any `hit` ⇒ `hit`, else any `unjudged`, else any `clear`, else `na`). I verified the copies myself: 124 files, numbers 4…2218 step 18, sha256 identical to the originals, none above 2235. Result at block level: **D1 4/5, D2 16/24, D3 1/2, D4 31/56** (hits over applicable denominators, excluding `na`). Under the pre-registered rules D1 and D3 are **unsupported** (fewer than five hits; D3 also has zero hits in the lower half). D2 and D4 clear the hit threshold, but 15 of their 16 and 22 of their 31 hits fall in the later half.
  - ⚠ **The unit is part of the calibre.** The tool's internal unit is the paragraph (124 files = 402 paragraphs). Judging whole files as one unit instead gives 3/5, 20/24, 2/3 and 37/56 — both sides of every fraction move. The two are different quantities; only the pre-registered one is reported.
  - ⚠ **Applicability is the headline, not the hit rate.** The trigger list finds something to judge in 4.0% of blocks for D1 (5/124, CI 1.7–9.1%) and 1.6% for D3 (2/124, 0.4–5.7%). ⚠ After the blind round this is a fact about the **vocabulary**, not the corpus: the labeller found D3's structure in 32 blocks the list called `na`.
- Step 4 — **done 2026-10-29 22:48, and the result is two kinds of disagreement, not one and not four.** A blind labeller (a language model that saw only the four written definitions, not the predicates or their output) labelled all four classes on 41 blocks. Four-value agreement: **3/32 (D1), 6/27 (D2), 0/34 (D3), 2/40 (D4)**; κ −0.11, −0.03, not computable, −0.10. Restricting to blocks where the predicate sees something gives 3/5, 6/20, 0/2, 2/28 — so the sample frame does not explain it. **But the single figure merges two different events.** Split into `hit` versus everything else, agreement on "is there a defect" is **15/41, 27/41, 40/41, 26/41**, with exact two-sided McNemar p = **1.05e-05, 0.79, 1.00, 0.0074**. **D4 is the only class whose positives are contradicted in bulk** (13 `hit`, 0 confirmed, 12 called `clear`). **D1 and D3 fail earlier, at the applicability gate**: the trigger list returns `na` on 24 and 32 records the labeller sees the structure in, so the disagreement is about trigger form, not the verdict — the same failure in both classes. **D3's 41 blocks fall in exactly four cells (`na`→`clear` 32, `na`→`na` 7, `hit`→`clear` 1, `clear`→`na` 1)**; on the defect question it agrees 40/41, which is agreement that *neither* instrument reports a defect. The gate failure is the dangerous one, because `na` is excluded from the frame's denominator, so the predicate deletes the class from the population before forming a rate (D3 predicate denominator 2 vs labeller 33; D1 predicate 5 vs labeller 30). D2 cannot be decided at n = 41. ⚠ One labeller, no ground truth: the paper asserts one written definition and two instruments, never that the labeller is right; the "labeller collapses `na` into `clear`" reading is weakened but **not** excluded. See §4.6b, [C62] and [C64]. **Update 2026-10-29 23:4x**: all 32 D3 `na`→`clear` records now have their quotations string-checked against the source blocks (30 byte-identical, 2 markup/whitespace, 0 not found, [C68]) and were read in full by the assigning agent; every one states a part and a whole, so `na` is false as written on all 32. This bounds the disagreement but not the label: whether `clear` is the best value is still one labeller's call. **Update 2026-10-30**: the same census on D1's 24 `na`→`hit` records gives 23 byte-identical, 1 truncated, **0 fabricated** — 56 quotations across the two classes, 53 / 3 / 0 [C69]. The typography explanation (numbers wrapped in `**` breaking operator-number adjacency) was tested and **falsified**: stripping only `*` and backtick changed 0 of 24 and 0 of 32 verdicts [C70]. The mechanism is vocabulary — the list recognises fixed noun collocations, the corpus writes zero as operator + arbitrary noun. ⛔ No vocabulary extension and no re-run of this round: the frame forbids it verbatim (`PREREG-…:73`, 「不许因为某类命中太少就换类名/改谓词再跑同一轮」); a new round would need a new pre-registration and a new blind labeller. ⛔ And no claim that an extended list *would* agree: widening the list moves numerator and denominator together, which is a different quantity.
  - ⚠ **Consequence for everything above**: the D-class counts are **vocabulary hit rates**, not defect rates. Three EVIDENCE rows (C54, C58, C59) were relabelled for this on 2026-10-29.
  - ⚠ The pre-registered prediction (bad outcome 2: one-directional predicate false positives on `已排除`) **failed in direction** — the dominant disagreement is the predicate returning `na` where the labeller sees the structure (32 times for D3, 24 for D1).
  - ⚠ **A limit of the enrichment, stated before it runs** [C60]: enrichment can only draw on what exists. The control pool for D1 is **one block** in the whole population and for D3 also one. So even with blind labels, those two classes yield a per-block disagreement list, not a coefficient — and the paper must not grow a D1 or D3 precision figure later. The verdict is unaffected: both already fail the hit-count rule.

**The honest reading, and the one now in the paper (§4.6).** This is a falsification of the detector, not a validation of the taxonomy. On 124 genuine work-round records the predicates find something to judge in 5, 24, 2 and 56 blocks — for D1 and D3 under 5% of the sample. A non-blind read of the five D1/D3 hit blocks found two that turn on `已排除` used as "we ruled out this cause" (out of scope by the definition) and three that are not clear-cut; I do not turn that into a false-positive rate, because that is the endpoint the blind round exists to measure.

**What this does not license**: "the four classes do not exist". `na` means the block does not carry the object; it is not evidence of absence. The classes remain supported by their four documented retractions [C21–C24]; what fails is the claim that these predicates detect them at scale.

### B3. The one clean quantitative result is n = 1 adapter × 1 ruler

**Missing**: C35–C38 rest on `logs/tmp/_mc4/_decode_sweep/dec_summary.json` — one adapter (`s20261019`), one ruler (`hard_ruler_v1`), 224 items. The *mechanism* reading (C37: one stratum at ceiling, one step, one smooth) is my inference from four numbers, not a tested decomposition.

**Why it blocks**: it is the only result in the paper with a large effect and a deterministic reproduction path, so it will attract the most scrutiny, and a single adapter cannot support a claim about *models*.

**Minimal experiment**:
- Run the same four k values on a second adapter (another `s2026101x` seed exists on disk) and on a second ruler (`ruler3`, 240 items) — same command that produced the original sweep, no new code.
- Pre-register, before running: the prediction that `classify` stays at 15/15 for every k, and that the 16→24 step carries the majority of the gain. If either fails on the second adapter, the mechanism reading is wrong.

**Until then**: the paper says "for this adapter on this ruler", in the sentence, not only in the limitations.

---

### B4. The pre-registration's own verdict rule names no agreement statistic — so D2 and D4 have no registered verdict

**Missing**: §5 of the sampling frame makes *blind agreement point estimate* a condition of every verdict (≥ 0.70 for supported, < 0.50 for not supported, `PREREG-D1D4-sampling-frame-20261029.md:60-69`) and never says which statistic: four-value or `hit`-versus-rest, over the comparable blocks or over all 41. All four readings comply with the text, and they do not give the same verdict.

| Class | four-value / comparable | four-value / all 41 | `hit`-vs-rest / comparable | `hit`-vs-rest / all 41 |
|---|---|---|---|---|
| D1 (`hit` = 4) | not supported | not supported | not supported | not supported |
| D2 (`hit` = 16) | not supported | not supported | not supported | **partial** |
| D3 (`hit` = 1) | not supported | not supported | not supported | not supported |
| D4 (`hit` = 31) | not supported | not supported | **partial** | **partial** |

**Why this is a gap and not a choice**: choosing a reading now, with the results in hand, is the error the paper is written against; conjoining them ("supported only if all four agree") is the same error with the sign reversed. So the paper reports the four readings and no verdict for D2 and D4. **The prereg committed the paper's own defect**: three of the four verdict conditions are anchored on the predicate's own output and only the agreement clause is anchored on a relation between two instruments — while §3 defines one instrument and never says what agreement between two would mean. [C66]

**The same gap occurs a second time, in §3.2's merge condition, and there it has a second order.** §3.2 says the two classes should be merged if blind agreement on D3/D4 is materially lower than on D1/D2, and `OPERATIONAL-DEFINITIONS-zh-20261029.md:25` fixes the threshold as 「低 **>0.15**」 — again without naming the statistic, and additionally without naming *which* of D1/D2 the comparison is against. On the pre-registered four-value statistic (D1 0.094, D2 0.222, D3 0.000, D4 0.050), the threshold is cleared against D2 for both classes (0.22, 0.17), against the mean only by D3 (0.158), and against D1 by neither (0.09, 0.04). So the answer to "did the merge condition fire?" is decided by a comparison the clause never names: the joint condition (both classes clear the threshold) is met under exactly one of the three readings, a per-class merge of D3 alone under a second, and neither under the third — and therefore neither "it fired" nor "it never fired" may be asserted alone. What is not ambiguous is the sequence — the agreement table was produced first, the statistic was then replaced with `hit`-versus-rest, and no merge condition was registered for the replacement. Two clauses in two documents with the same gap make this a property of the pre-registration template, not a slip in one section. [C78]

**What it would take to close it**: a second pre-registration, written before the numbers, naming the statistic and the comparison set. Not done here.

## C. Non-fatal but reviewer-visible

### C1. The 16-face list is stipulated, not derived
The programme itself records that the list's denominator was once the wrong list entirely (C29) and that a second denominator of 5 further faces exists and must not be summed (C30). No artifact derives "16" from anything. **Minimal fix**: state the provenance of the list in one sentence and stop calling it complete; or adjudicate the 5 extra faces to the same standard.

### C2. `COLINEAR` has exactly one instance
A five-state taxonomy in which the most interesting state has n=1 (C07). **Minimal fix**: apply the same five-state classifier to the 5 extra faces and report the distribution; if `COLINEAR` does not recur, say it is a one-off.

### C3. Line-number drift
Every `file:line` in `EVIDENCE.csv` was read in this session, but the two largest artifacts are append-only and grow daily. A citation to `A5:1003` will be wrong within weeks — this is already demonstrated: the formal spec cites `A5:968-969` for a fact that today sits at `:1003-1004`. **Minimal fix**: cite section headings as the primary key and line numbers as a hint, and re-derive line numbers from the heading at read time.

### C4. No baseline protocol
The paper has no comparison arm: what would a competent researcher *without* this protocol have produced on the same apparatus? Without it, K1–K6 are design claims, not efficacy claims. **Minimal fix** (cheap, and honest): report the four retractions (C21–C24) as within-subject evidence that the protocol fired on work that would otherwise have shipped — and explicitly decline the between-subject claim.

### C5. Multiple comparisons across 16 faces
Sixteen faces were adjudicated with no correction for multiplicity, and several verdicts cite p-values in isolation. **Minimal fix**: state that face-level verdicts are descriptive and that no family-wise claim is made.

### C6. Two-day artifact counts drift (103 → 105) with identity unestablished
`docs/llm-lifecycle-transfer-formal-spec-20261022.md:249-254` records the drift and marks it unverified. The paper should either identify the two files or drop the count.

### C7. Invariants over a growing artifact set have a shelf life, and the shelf life is shorter than a review cycle

Measured 2026-10-29: `mc4_decode_guard.py --expect 57` was **rc=0** on 2026-10-17 with 57/57 artifacts sharing one decoding triple. Re-run today it is **rc=2**: 105 of 133 comparable, **28 files missing the decode constants**, **5 distinct triples**. Same guard, same command, opposite verdict — because the artifact directory kept growing while the invariant did not.

This is not a bug in the guard; it is a property of any statement of the form "all N artifacts satisfy P" when N is a live count. Two consequences the paper must carry:

1. Every such sentence needs its N and its date **in the sentence**, not in a footnote (this is why C33 was rewritten).
2. A green guard over a growing set is not evidence the apparatus is sound; it is evidence that the set was small when the guard last ran. The 28 newly-missing files are the interesting part — they were never compliant, they simply arrived after the check.

**Minimal fix**: the guard already has `--expect N`; make the paper's citation carry `N=57, dated 2026-10-17` and cite today's rc=2 as the counter-example. Done in the current draft.

### C8. The C1-3 comparison entered the paper late, and three of its numbers were wrong in the source ledger

Added 2026-10-29 to §4.7 as positive material (a comparison whose headline number fails four independent calibre checks), not as a result about model quality. Corrections made in the process, each of which changes a quoted figure:
- the teacher's third-vote failures name `query_iwencai_stocks` **112 of 113** times; separately, the teacher's **emitted** call is the distractor on **112 of 240** items, of which **95 fail** (17 still pass). The 95 and the 112-of-113 are two different quantities on two different fields (emitted-and-failed versus third-vote failure text), and both are legitimate. ⚠ **My earlier claim that the 95 is a "cross-calibre mixture" was wrong and is retracted**: `raw` records the emitted tool structurally, and 95 = (emitted the distractor) ∧ (`ok` false) exactly;
- "`ok` agrees with the majority on 136/240" is an identity restated as a measurement — `ok` is defined as that majority, so agreement is 240/240 and 136 is `n_ok`; the informative disagreement is `ok` versus the third vote, 25 records;
- the 11.19 candidate for the ±11.17 band is t₀.₉₇₅,**4** × sd, not a two-degree-of-freedom multiplier (t₀.₉₇₅,₂ × sd = 17.35);
- ⚠ **RETRACTED 2026-10-31: "the ±11.17 band is unreproducible".** That verdict came from a candidate list that never contained `1.96 × se` where `se = sd × √2` is the standard error of a single-run difference. Measured: `1.96 × 4.0311 × √2 = 11.174`, i.e. the quoted band reproduces at the precision it was quoted to (0.033%). The verdict was a statement about the list, not about the number — the same shape as §C8's emptied-cluster bug and as the "no caller" verdicts this paper exists to catch: **a negative conclusion is only as good as the enumeration behind it**, so the enumeration has to be printed, and the matcher has to be shown to return *nothing* for a value no candidate produces. `recompute_c1_3_20261029.py` now prints all six candidates, asserts that exactly one resolves at a tolerance of half the quote's last digit, and carries a control (`7.00`) that must stay unresolved; deleting the `1.96*se` line makes both its self-test and its body assertion die (`rc=3`). ⚠ The correction does **not** narrow the paper's caution, it widens it: 11.17 is the *normal* half-width, which treats the sd as known, while four seeds give that sd three degrees of freedom and `t₀.₉₇₅,₃ × sd × √2 = 18.14`. §5.6 now prints both and states the power limit with the wider one. Ledger rows `C74` (sentence retracted in place, in `CLAIMS-EVIDENCE.csv` **and** `EVIDENCE.csv`, because the id-namespace gate requires the two to be byte-identical) and `C114` (extended);
- the removal variant in ledger §125 lists clusters as 1 win / 11 losses / **3** ties. My first recomputation reported 1 / 11 / **4** and I wrote that the ledger row was one short; **that was my error and is retracted**. The deletion removes all fifteen items of the machine-tool cluster, so after it the cluster has no difference to count; my loop scored the resulting `d = 0` as a tie, which added one to both the cluster count and the tie count. Counting only clusters that still have items gives 1 / 11 / 3 over 15 clusters and agrees with the ledger. The script now skips empty clusters, names them, and asserts that wins + losses + ties + emptied equals the original cluster count. ⚠ The substance is worse than a tie-count dispute: the deletion removes an entire industry, so the post-deletion cluster counts are not a sample of the original 16;
- the ruler's declared floor `mde = 0.147657` is the paired form 2.8016·√(π/N) at π = 2/3, a declared **upper bound** on the discordance rate, not this run's rate. At the measured π = 103/240 the same formula gives **0.1185**, which the observed 0.14583 **exceeds** — so "below the floor" holds for one of the three readings and reverses on another. The paper prints all three; my earlier note that the declared value matched the textbook *unpaired* formula to 0.15% is retracted (numerical coincidence, not calibre).
⚠ **Root cause, stated as a rule rather than as a correction.** The error was not "4 instead of 3". A per-group statistic has to answer one question before it can be computed: *what is an empty group?* My loop computed `d = Σbase − Σteacher` per cluster and scored `d == 0` as a tie; after a deletion that removes every item of a cluster, the empty cluster produces `d = 0` and is silently promoted to "the arms tied here". That is the same shape as scoring a missing reading as a passing check, and it will recur in **any** aggregation over groups — cluster-level win/loss counts, per-file rates, per-seed summaries, per-face tallies — whenever the grouping key survives the filter but its members do not. The guard this paper adopts: a grouped count must assert that *non-empty groups + emptied groups = the original group count*, name the emptied groups, and never let "no observations" enter the same bin as "equal observations". ⚠ Corollary: deleting a whole cluster is a fact about the deletion worth reporting on its own — here it is the strongest single statement about why the post-deletion rate is unusable.

⚠ **And the guard's first version was itself tautological.** It asserted `(wins + losses + ties) + len(emptied) == len(per)`, where `emptied` is filled by the very branch that skips empty clusters. Reintroduce the bug — score an emptied cluster as a tie — and the cluster moves from the emptied list into the ties list, so the sum closes either way: `16 + 0 == 16`. The assertion was a restatement of the code, not a check on it, which is the failure mode this paper is about. The current version counts the two sides from **different places**: the buckets from the loop, the surviving-group count from the item set itself (`len({industry of each surviving item})`), and `emptied` from the original group key. Then the bug cannot hide. Proof, run 2026-10-29 (the bug is now a switch, `INJECT_EMPTY_TIE=1`, so the negative control is repeatable rather than a story):

```
$ INJECT_EMPTY_TIE=1 python -X utf8 docs/llm-lifecycle-paper-20261029/recompute_c1_3_20261029.py
  remove TEACHER emitted-magnet-and-failed items  dropped= 95 n=145 base=107 teacher=136  McNemar p=2.43e-06  clusters base_wins=1 losses=11 ties=4 (clusters=16, emptied=none)
[cannot measure] remove TEACHER emitted-magnet-and-failed items: buckets say 16 clusters, the surviving item set says 15 (an emptied cluster was scored as a tie)
rc=3

$ python -X utf8 docs/llm-lifecycle-paper-20261029/recompute_c1_3_20261029.py
  remove TEACHER emitted-magnet-and-failed items  dropped= 95 n=145 base=107 teacher=136  McNemar p=2.43e-06  clusters base_wins=1 losses=11 ties=3 (clusters=15, emptied=机床)
rc=0
```

⇒ the guard is green on the correct run and red on the known-bad one, and the two runs differ only in the switch. A check that cannot produce the red line is not evidence that the code is right.

⚠ Scope: these 240 items are the **contract-item** axis (base versus the teacher that generated its data), **not** the A axis (84 items / 37-item conflict subset) that the assigning agent excluded from this paper. The exclusion still holds.

### C9. The two-ruler flip is a property of two in-house corpora, and the ruling it needs is not made

§4.8 shows the same two models ordered oppositely by `hard_ruler_v3` (240 items, one axis) and `tc1095` (1095 items). Three things bound the claim and are recorded here rather than in the body:

- **Neither ruler is external.** Both corpora were built by the programme. The flip establishes that an ordering can be a property of the ruler, not that either ordering is the models' "true" order. A neutral third ruler — built by someone else, with the colloquial/canonical question settled in advance — is what would decide it. Not available here.
- **The decisive rule difference is a ruling, not a measurement.** `hard_ruler_v3` accepts the colloquial industry name (`args_any: [{"industry": "白酒"}, {"industry": "食品饮料"}]`); `tc1095` requires a whitelisted executable value (`exec_check.allowed`) — on 532 of the 672 shared items; the other 140 carry no whitelist criterion and are left as scored. Re-scoring only that rule narrows the base-teacher gap on the shared 672 items from 37.8 pp to 7.3 pp and does not flip it — so the whitelist is necessary to state and insufficient to explain. Which convention *should* count as correct is a product decision, and no artefact in this paper makes it.
- **The two base artifacts still carry stale literals.** `kind` / `scale_warning` in both say "N=32 probe" from an earlier corpus; their own `engine_label_warning` says those fields are unrelated to this denominator. All denominators in §4.8 come from `corpus_n` (1095) and the id lists, never from `kind`.

**Minimal fix**: either run a neutral third ruler, or publish the flip with the ruling left open — which is what §4.8 does. [C79][C80]

### C10. The clustering rule was applied to one ruler and not the other

§4.7 disqualifies the item-level McNemar on `hard_ruler_v3` because its 240 items are 15 phrasings × 16 industry clusters with one item per cell. `tc1095/tasks.jsonl` records the same kind of structure — `skeleton_id` on all 1095 items, `slots.industry` on 687 — and §4.8 quoted item-level p values without asking the question. This is the "half a fix" shape: the visible defect was corrected in one sentence and the same defect survived next door, where it read as ordinary practice.

Three readings change or acquire a bound once the cluster unit is used (all in `recompute_cluster_checks_20261029.py`, rc = 0, with two synthetic controls where the item and cluster tests fire on opposite inputs).

The two controls, verbatim from the run of 2026-10-29 (`python -X utf8 docs/llm-lifecycle-paper-20261029/recompute_cluster_checks_20261029.py`, rc = 0):

```
  control A (one big winning cluster): item p=0.09874 cluster sign p=0.01172 wins=1 losses=10
  control B (many small winning clusters): item p=0.09874 cluster sign p=0.01172 wins=10 losses=1
self-tests: all passed
```

The two controls have the **same item-level p and the same cluster-level p** and differ only in direction: in A, 20 items up versus 10 down is not significant at the item unit while the cluster test finds 1 win against 10 losses (p = 0.012); in B, 10 up versus 20 down is equally non-significant at the item unit while the cluster test finds 10 wins against 1 loss. The script asserts `wins == 1` for A and `wins == 10` for B and exits 3 if either fails, so a cluster test that simply mirrored the item test would be caught. What this proves is narrow and should be stated narrowly: the two units can disagree, and the instrument reports the disagreement rather than smoothing it. It does not prove the real corpus's cluster assignment is correct — that is the corpus's own field, not the test's.

- **Teacher vs base on tc1095 survives both units.** Skeleton: 29 clusters to 2, exact sign p = 4.6 × 10⁻⁷, permutation p < 10⁻⁵. Industry-bearing items: 24 to 7, p = 3.3 × 10⁻³. The word "decisive" in §4.8 is now licensed by a cluster-level test rather than by the item-level p.
- **Teacher vs student on tc1095 has no single answer.** Item p = 1.3 × 10⁻⁸; skeleton splits 18 teacher-wins to 17, p = 1.0000; industry splits 4 to 28 in the student's favour, p = 1.9 × 10⁻⁵. The paper reports all three and refuses to choose the unit that agrees with the item-level number.
- **The K-set "student remains behind" is a total, not a uniform deficit.** The 504 K items that carry an industry slot favour the student 432 to 413 (p = 0.064); the 402 without one carry the whole teacher lead, 370 to 312 (p = 2.1 × 10⁻¹¹). The pre-registered verdict is produced by its own frozen rule and is not changed here; what changes is that the sentence may no longer be read as a statement about both halves.

**A definition that must travel with the K-set number.** `K_SET_906_20261026.json`'s own `_what` says the set is the items on which the teacher's *raw tool* is one the criterion accepts — a grouping defined by the object under test. §4.7 states the rule that such a grouping cannot be used to compare that object; the K-set comparison is therefore a **conditional** one ("on the items where the teacher's tool choice was right, is the student behind?"), not "which model is better on the corpus". The paper now states the definition at the point of use; it does not re-derive the main verdict, which belongs to the frozen rule and to the experiment ledger.

**Not measured**: a two-way cluster-robust variance over the crossed skeleton × industry structure, and a neutral third corpus. Either would replace the "report both units" compromise with a single estimator.

**Minimal fix**: the script and rows C82–C84 are in place; for a journal, a two-way cluster-robust McNemar (or a mixed-effects model with random intercepts for skeleton and industry) is the estimator to run before the ordering language is used in the abstract.

---

## D. Things a reviewer will ask that I could not answer at all

- **Who wrote the artifacts?** The agents are LLM-driven; the prompts and the human adjudication record are not in a form that can be published without sanitising. No artifact records "agent X produced claim Y under adjudication Z" at a granularity a reviewer would accept.
- **Cost.** No wall-clock or GPU-hour accounting is attached to the 16 verdicts. The programme mentions 34–35 h per training arm and a 15-hour ETA miss (C40), but no total.
- **Ethics / data provenance.** The financial data sources are not documented here; this paper does not use them, but a reader will ask whether the corpus can be released.

---

## E. The tool-convention mechanism is quantified on a sibling ruler, and the paper does not carry the number

**Added 2026-11-01 by the audit lane (not the paper lane).** ⚠ Nothing below is a new measurement: every
figure is read from artifacts that already sit on disk and that were adjudicated on 2026-10-19 / 2026-10-23.
The gap is that the paper's §4.7 / §5.6 argument stops one step short of the number that closes it.

### E.1 What the paper already says

`PAPER-OUTLINE.md:290` states the mechanism correctly and conservatively: the teacher calls
`query_iwencai_stocks` where another tool was expected on 188 of its 312 failures (60.3%), the base on
84 of 616 (13.6%), the student on 0 of 211 (0.0%). It concludes "The convention is therefore learned."

### E.2 What closes it, and is on disk

Same ruler (`hard_ruler_v3`, 240 items, **same 240 ids**), same `max_tokens=8192`, same `repeat=3`,
720 calls each, greedy:

| arm | majority | artifact |
|---|---:|---|
| teacher, no rule | **134 / 240** | `logs/tmp/_mc4/hard_ruler_v3/deepseek-flash_teacher_r2_20261023.json` |
| teacher, **+91-character naming rule** | **240 / 240** | `logs/tmp/_mc4/hard_ruler_v3/deepseek-flash_teacher_r2_ruleblock_20261023.json` |
| student `arms_L0_rat` (corpus without the rule) | 194 / 240 | `logs/tmp/_mc4/_ruler_runs/s20261019_rat_r3_arms_L0_rat.json` |
| student `arms_L0_plus_norm_v1` (corpus **with** the rule: 510 supervised rows) | **239 / 240** | `logs/tmp/_mc4/_ruler_runs/s20261019_ruler3_arms_L0_plus_norm_v1.json` |

Paired, recomputed from the artifacts (not from any stdout):

| comparison | student-only | teacher-only |
|---|---:|---:|
| `plus_norm` (239) vs teacher, no rule (136, `_r1`) | **104** | 1 |
| **`plus_norm` (239) vs teacher, +rule (240)** | **0** | **1** |

- The rule block is 91 characters, contains **no industry name**, and is recorded verbatim in the
  artifact's own `meta.rule_block`; the artifact also records `meta.baseline` and `meta.verdict =
  "CONTRACT_FIXES_IT"`.
- Independent third reading: `logs/tmp/_mc4/_teacher_v3_rule.json`, `as_of 2026-10-19T23:56:37`,
  `A = 127`, `T = 237`, `student_lenient = 194`, `verdict = "TEACHER_WINS"`, `delta = −43`.
- Budget control: `_budget_matched_teacher_20261020_sys.json`, `arm = T(RULE_BLOCK)`, same 240 ids —
  teacher 229 / 235 / 239 / 236 at 256 / 512 / 1024 / 2048 tokens.

### E.3 The sentence this licenses, and the sentence it does not

- **Licensed (on this ruler only):** the student's item-level lead over the teacher is bought by
  **510 supervised rows**; **91 characters of instruction** buy the teacher the same and one item more.
  The gap is information, not capability, and the two prices should be printed together because they
  differ by three orders of magnitude.
- **Not licensed:** importing this to `tc1095`. Different ruler, different denominator, different student
  arm (`R-DENOM` / §S of `docs/research/marathon-lifecycle-spec-20261101.md`). The tc1095 statement stays
  as the paper has it — unit-dependent, reported three ways.
- **Not licensed either:** calling the 91 characters "a rule only". It names the field `industry`, so it
  may also route the tool choice; the two effects were never separated on disk
  (`ROUTE_INERT` in `logs/tmp/_mc4/_teacher_v2_sentence_only.py` records that the rule may already
  imply the routing).

### E.4 Minimal fix

One paragraph in §5.6 (or §4.7) citing the four artifacts above plus the paired table, carrying
"91 characters / 510 rows / different ruler" in the same sentence. No new run, no new API call.
⚠ If the paragraph is not added, the paper's "the convention is therefore learned" is stated but not
**priced**, and a reviewer will ask how large a treatment the convention is worth.

### E.5 Status and what must not happen

- ⛔ Do not run the analogous test on `tc1095`'s 189-item complement: that is **pending decision C** in
  `docs/audit-20261023/alt-tool-caliber-decides-the-program-20261023.md` §7.1, which requires the
  user's explicit nod ("同样需要你点头（⛔ 我不自行执行）"), and whose consequence is that the axis closes.
- ⚠ The two teacher arms differ in `workers` (8 vs 4) and `noise_floor` (0.267 vs 0.021); single-variable
  purity is imperfect. Greedy decoding should make `workers` irrelevant, but that was never checked.
- ⚠ The teacher's no-rule arm exists only at `max_tokens=8192`; there is no no-rule reading at 256.

Full working notes and the correction trail: `docs/audit-20261031/eval-gold-nonexecutable-11items-20261101.md`
§18.33.

### E.6 Same-ruler evidence (added 2026-11-01, audit lane): on `tc1095` itself, 100% of the measured advantage sits in one distractor probe, and **0 / 1095** prompts state the convention

⚠ This subsection did not exist when E.1–E.5 were written. E.1–E.5 price the mechanism on a **sibling** ruler
(`hard_ruler_v3`, 240 items). E.6 prices it on **`tc1095` itself**, which is the ruler the paper's headline number comes from.
Read the two together: E.5 says "do not import the sibling number to `tc1095`"; E.6 says **"you no longer need to — the
decomposition now exists on `tc1095`"**, but it is a decomposition, not the intervention.

**Artifacts.** Instrument `logs/tmp/_mc4/_shenwan_2x2_20261101.py` (imports the published engine
`_k906_cluster_robust_20261101.py`; it does **not** re-implement the scorer) and output
`logs/tmp/_mc4/shenwan_2x2_20261101.json`. Full working notes: `docs/audit-20261031/eval-gold-nonexecutable-11items-20261101.md` §18.34.

#### E.6.1 The split is the ruler's own metadata, not a post-hoc cut

`gold_tool == "get_industry_stocks"` AND `distractor_tool == "query_iwencai_stocks"` — both fields are written into
`tasks.jsonl` before any model runs. **672 of 1095 items (61.4%)** are this one probe.

| region | n | share | teacher correct |
|---|---:|---:|---:|
| distractor probe | **672** | **61.4%** | 398 (**59.2%**) |
| outside the probe | 423 | 38.6% | 385 (**91.0%**) |

| arm | probe 672 | outside 423 | total |
|---|---:|---:|---:|
| v5 | **+244 [+206, +289]** | **−12 [−41, +34]** | +232 |
| v6 | **+238 [+200, +284]** | −12 [−41, +33] | +226 |
| r2 | **+245 [+205, +292]** | +10 [−16, +58] | +255 |

Closure (`probe + outside == total`) holds per arm; cluster bootstrap B=4000, seed=20261101, axis `skeleton_id`.
K-906, same cut, **never mixed with the 1095 numbers**: probe∩K 489 → **+79**; outside∩K 417 → **−12**; sum **+67** (matches the published +67).

#### E.6.2 The prompt never states the convention — measured, with a positive control

A predicate ("does the input carry a *convention sentence*, i.e. a sentence containing 申万 **and** one of
一律/必须/请归到/补充说明/契约/规则/附注") was first fed a **known-positive**: the 161 training rows containing 申万 split
100 `rule` / 61 `question`, and the 91-character `RULE_BLOCK` is classified `rule`. The predicate therefore can fire.

Applied to `tc1095`: **0 / 1095** items carry a convention sentence. The 394 items containing 申万 are all the
**question itself** naming the classification ("which 申万一级 industry does 万华化学 belong to") — where no mapping is
needed, and where the teacher scores **98.4%**.

> ⚠ An earlier draft of this measurement used `'申万' in input` as the marker and read the 394 as "convention stated".
> That was wrong and is retracted in §18.34.0: one string plays two roles.

#### E.6.3 What this licenses the paper to say, and what it does not

- **Licensed:** the paper's sentence "The convention is therefore learned" can now be paired with a **same-ruler**
  decomposition: the student's entire measured gain is on the 672-item distractor probe (**+244**), and outside it the
  student nets **−12** with a CI that crosses zero.
- **Licensed, and this is a limitation the paper must state:** **61.4% of `tc1095` is a single construct.** A reader who
  is told only "+232" will over-generalize; a reader told "61.4% of the ruler is one probe, and 105% of the effect is there"
  cannot.
- **Not licensed:** importing E.1–E.5's "91 characters closes it to 1 item" onto `tc1095`. That intervention is
  **pending decision C** (`docs/audit-20261023/alt-tool-caliber-decides-the-program-20261023.md` §7.1: 「同样需要你点头（⛔ 我不自行执行）」).
  E.6 shows the prompt was never matched on information; it does **not** show what happens when it is.
- **Not licensed:** calling the −12 a "capability regression". 18 of the 26 teacher-right/student-wrong items in the
  adjacent cell are `缺必填参数` (`days` 8 / `limit` 7 / `symbol` 3) — the already-registered T1/T2/T3 defect family, i.e.
  **fixable defects**, not an alignment tax. Sample is 26 items and `why` records only the last of three votes, so this is
  a category count, not a root-cause attribution.

#### E.6.4 Minimal fix

Two additions, no new run, no API call:
1. In the §4.7 / §5.6 paragraph from E.4, add the same-ruler split (672 / +244 / −12) beside the sibling-ruler number.
2. In the limitations section, add one sentence: **61.4% of `tc1095` is a single distractor probe, and the effect is concentrated there.**

⚠ If (2) is omitted the paper reports a domain-level-sounding number whose construct share is unstated — exactly the
failure mode R-HEADROOM exists to prevent.

---

## F. §5.3 / `[C84]` states as a live limitation a result that later arms in the same program have already closed

**Added 2026-11-01 by the audit lane.** ⚠ No new runs, no API calls: the arm artifacts sit on disk. The gap is
that the draft's K-set paragraph reports the **first** student arm and its decomposition, and a reader will take
"−39, two populations pulling in opposite directions" as the program's current standing.

### F.1 What the draft says, reproduced exactly

`CLAIMS-EVIDENCE.csv` `C84` / `PAPER-DRAFT.md:981-986`: on the frozen K set (906 items), the student is **744** against ⚠ A146 reporting note: K set = 906 rows, 837 unique prompts, 86 unique skeletons (906 = 837 + 69 extra rows from 69 duplicate pairs); 906 is a row count, not an independent-item count.
the teacher's **783** (net **−39**), and that deficit is the sum of two opposite populations —
**+19** on the 504 items carrying an industry slot, **−58** on the 402 that do not.

I did not take those on trust. The split predicate lives in `logs/tmp/_mc4/_arm_vs_arm_v4_20261026.py:6,67`
("reads only `slots.industry`, never the student's output"). Re-running it:

| predicate | 1095 | K-906 | draft says |
|---|---:|---:|---|
| `slots.industry` present | **687** | **504** | 687 / 504 ✅ |
| old arm `distill_v2_magnet_v2_arm_7b` | 432 / 413 (+19) | 312 / 370 (−58) | ✅ |

⚠ Six other plausible predicates (`criteria.args.industry`, `args_any`, their union, `gold_tool ∈ industry tools`,
the probe pair, …) give 24/19, 672/489, 696/508, 683/500, 672/489 — **none** equals 687/504. The predicate must be read
from the script that produced it; a "close enough" substitute silently changes the population.

### F.2 What the same split gives for the current arm

Same 906 ids, same predicate, same teacher (783), cluster bootstrap B=4000 / seed=20261101 / axis `skeleton_id`:

| region | n | old arm net [95% CI] | **v5 net [95% CI]** | change |
|---|---:|---:|---:|---:|
| industry slot | 504 | +19 [−14, +60] | **+79 [+51, +108]** | **+60** |
| no slot | 402 | **−58 [−91, −23]** | **−12 [−41, +34]** | **+46** |
| total | 906 | −39 | **+67** | **+106** |

Three readings, all defensible:
1. The **−58 teacher lead the draft reports is −12 with a CI crossing zero** — i.e. *no longer measurable*.
   ⚠ The correct wording is "the deficit is no longer measurable", **not** "the student now wins there".
2. The in-construct cell moves from **CI crossing zero** to **clearly positive** — a change in significance, not drift.
3. **46 of the 106-item improvement (43%) lies outside the construct.** So "later arms just got better at the one
   colloquial-name construct" is **false**; they also closed the out-of-construct deficit.

### F.3 What this is not

- ⛔ **Not causal and not an ablation.** The two arms differ in corpus, recipe and seed. The only licensed sentence is
  "a later arm in the same program, measured on the identical split, shows this".
- ⚠ Not seed-controlled; the program's δ_min applies.

### F.4 Minimal fix

Two options, either is defensible; the draft must pick one and say which:

- **(a) Keep `[C84]` as a historical result and add one sentence + a new evidence row** for the current arm
  (+79 / −12 / +67), making explicit that `[C84]` describes the first distilled student.
- **(b) Reframe the paragraph** as "the first student split its deficit across two populations; the current recipe
  closes 46 of the 58 out-of-construct items while growing the in-construct lead from +19 to +79."

⭐ (b) is the stronger paper sentence: it shows progress **and** shows the progress is not confined to one construct —
which is exactly what the R-HEADROOM / R-META-CONSTRUCT constraints in the spec exist to force.

⚠ Either way, **do not leave `[C84]` as the only K-set number**: a reviewer who reads −39 will not discover the +67.

Full working notes and falsifiers: `docs/audit-20261031/eval-gold-nonexecutable-11items-20261101.md` §18.36.

### F.5 ⚠ Two qualifications the fix in F.4 must carry (added 2026-11-01)

> These were found by re-running the published engine (`_k906_cluster_robust_20261101.py`, rc=0) rather than
> transcribing a handoff. Full working notes: audit §18.38.

**(1) "v5 closes the out-of-construct deficit" is true only as a *paired* statement, and it is not a
"v5 beats the teacher" statement.** The two are different tests with different answers:

| comparison | region | point | cluster-robust 95% CI |
|---|---|---:|---|
| **old arm → v5** (paired; teacher cancels) | no-slot 402 | +46 | **[+17.4, +74.4]** ✅ |
| **old arm → v5** (paired) | industry-slot 504 | +60 | [+38.9, +79.7] ✅ |
| **old arm → v5** (paired) | all 906 | +106 | [+71.0, +141.5] ✅ |
| **v5 vs teacher** (prereg D2, min of axes A and C, all 906) | all 906 | +67 | **lower bound +12.09** ❌ (< δ_min 29) |

So the *improvement* is solid; the *standing against the teacher* is not, under the pre-registered rule.
Per v2 §6 stop condition 2, v5 and v6 may be written only as "beats the teacher but does not clear our own
seed noise". **Only r2 clears δ_min** (lower bound +42.88 > 29).

**(2) A subset CI must never stand in for the pre-registered gate.** The `+79 [+51, +108]` in F.2 is a
CI on the 504-item subset. It correctly describes those 504 items and it is **not** the D2 statistic,
which takes the most conservative axis over the full 906. Quoting the subset CI as "significant" without the
arm-level D2 in the same sentence is substituting a looser criterion for a stricter one.

**Consequence for F.4:** option (b) must read "later arms close 46 of the 58 out-of-construct items
(paired, [+17.4, +74.4])" and, in the same paragraph, state the arm-level D2 result. It must **not** read
"the student now beats the teacher outside the construct".

⚠ Also corrected in §18.38: the figures +12.09 / +11.76 / +42.88 are **CI lower bounds**, not point estimates
(point nets are +67 / +68 / +94). Reading them as point estimates understates every arm by roughly a factor of five.

### F.6 F.4's fix has been applied — option (b), 2026-11-01

**Status: done, in the draft.** The paragraph in §5.3 no longer ends on the two-population split as if it
were the program's current standing. It now names `[C84]` as the **first** distilled student, then reports
the later arm on the identical 906 ids and the identical teacher total of 783:

| region | n | first arm | later arm (v5) | paired change [95% CI] |
|---|---:|---:|---:|---|
| industry slot | 504 | 432 / 413 (+19) | 492 / 413 (+79) | +60 [+38.9, +79.7] |
| no slot | 402 | 312 / 370 (−58) | 358 / 370 (−12) | **+46 [+17.4, +74.4]** |
| total | 906 | 744 / 783 (−39) | **850 / 783 (+67)** | +106 [+71.0, +141.5] |

The two qualifications F.5 demanded are both in the text, in the paragraph immediately after: the paired
test is the one that answers "did the program improve", the pre-registered gate is the one that answers
"does it beat the teacher", and **the arm does not clear the gate** (worst-axis lower bound +12.09 against
δ_min = 29). Only `r2` (+42.88) does.

⚠ Two things a reader of F.2 should not over-read:

1. **The CI digits name a sampling stream.** A shared `Random(20261101)` advanced in the order slot →
   no-slot → all gives [+17.4, +74.4] and [+71.0, +141.5]; a fresh stream per region gives [+16.7, +74.6]
   and [+70.8, +141.2]. Point estimates identical. The draft quotes the first stream. Working note: audit §18.39.2.
2. **δ_min = 29 is 1095-denominated** and is applied unchanged to a 906 denominator — conservative, and
   stated as such in the draft. Prereg §7.5 leaves exactly one same-recipe cell to be filled after the freeze;
   it was still being measured when this was written, and the draft says the last clause changes if that
   cell raises the floor above 42.88.

Reproduce: `python -X utf8 logs/tmp/_mc4/_paper_s53_recompute_20261101.py` (asserts the first arm's
744/783, +19 and −58 before emitting anything) and `_paper_s53_rng_probe_20261101.py` (the three streams).
Claim row: `C140`. Working notes: audit §18.39.

### F.7 The last same-recipe cell is now measured — and a corrigendum to F.6 item 2 (added 2026-11-01)

> Working notes: audit §18.42. Instrument: `logs/tmp/_mc4/_delta_min_fill_20261101.py` (rc=0).
> Prereg supplement: `docs/audit-20261031/tc1095-v2-prereg-20261101.md` §「冻结补充 A」.

**(1) The pending cell is closed, and it did not move either floor.** The third arm (v5, seed 20261020)
scores **1016** against **1015** on the 1095 denominator and **849** against **850** on K-906 — a
difference of **1 item** on both. Applying §3.1's formula (largest same-recipe, different-seed total
difference) leaves **δ_min = 29 on 1095** and **δ_min = 26 on K-906**, both unchanged. So the draft's
"only `r2` (+42.88) clears the floor" clause stands, and the dependency the draft already stated —
"if that cell raises the 906 floor above 42.88, the last clause changes" — did not fire.

**(2) Corrigendum to F.6 item 2 — it is superseded, not deleted.** F.6 item 2 reads "δ_min = 29 is
1095-denominated and is applied unchanged to a 906 denominator — conservative". That framing is wrong
and the draft no longer uses it: the prereg's own §3.1 formula is evaluable **on the 906** (the pair is
v6 seed 20261019 at 851 vs r2 at 877 ⇒ **26**), so the draft now applies the **denominator-matched 26**
and quotes 29 only as the 1095 reading. Reading 29 as the 906 floor overstates the criterion; it is not
the "conservative" choice, it is a different denominator's number (R-DENOM). See audit §18.39.6.

**(3) A new limitation, stated rather than exploited.** Seed noise is **not homogeneous across recipes**:
`v6`'s two seeds span **29** items while `v5`'s span **1**. A single global floor is therefore
*conservative for v5*, and a per-arm δ would let v5 (+12.09) clear it. That switch is **deliberately not
made**: choosing the per-arm form after seeing these numbers is choosing a threshold after the fact
(`work-style-a-switch-is-an-after-the-fact-choice`). The draft says this in §5.3 and labels it a
limitation. ⚠ **未核**: whether the 29-vs-1 gap reflects "v6's recipe is more seed-sensitive" or "the
v6 seed-20261019 run has something else wrong with it" — not investigated, and **not** written as a
conclusion either way.

**(4) Bookkeeping.** New prereg sidecar: `87f2a8f02b87cee88e25d204fe96fec4e4596ab7c1e8ebf8b4e8f84e65123296`
(`sha256sum -c` verified, rc=0). New claim row **C141**. The draft's §5.3 paragraph now carries both the
paired test and the arm-level gate in the same place, per F.5's requirement.

**How this could be wrong, and what it would falsify**

| Claim | How to falsify | If false |
|---|---|---|
| v5's two seeds differ by 1 | re-read `arms.R_nf4.n_ok` in both eval files | §F.7(1) withdrawn; floors recomputed |
| v5@20261020 is a legitimate same-recipe seed | `_manifest_gate_20261031.py` passed with `--expect-seed 20261020` on the same corpus | if the gate was not applied, it is not a same-recipe pair |
| the 906 floor is 26, not 29 | re-evaluate §3.1 on the 906 with the v6 pair | F.7(2) reverses; draft reverts to 29 |
