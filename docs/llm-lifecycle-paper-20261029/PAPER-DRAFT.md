# Training Science as a Criterion: Auditing Fifteen Faces of an LLM Lifecycle

**Draft — 2026-10-30.** Not for circulation until the claims ledger is closed.
Evidence base: `CLAIMS-EVIDENCE.csv` is the authoritative ledger — **153 rows, ids C01–C153**, each
row carrying the claim's full sentence. It is a **superset** of `EVIDENCE.csv` (85 rows, C01–C85):
the 85 shared ids are identical in both files, **C86–C96 are the 11 rows added by the first
id-namespace repair** (C86–C91 are cited in the text below; C92 is a ledger row with no inline
citation and is listed in Appendix B; C93–C96 were cited in the 2026-10-30 citation-closure round), and **C97–C106 are the 10 rows added when the §2.2 readings were pinned** — the seven face
readings that had been carried by the umbrella `[C01]`, the census instrument itself (`C104`), the
retention reading, which turned out to be a direction rather than a monotone decrease (`C105`), and
the absence class — the four faces whose reading is that they have no reading at all (`C106`), and
**`C107`–`C111` are the 5 rows added by the validity review** — the trigger-list identification check
(`C107`), the multi-incident recount (`C108`), the unversioned codebook (`C109`), the orthogonal
Dice lens (`C110`), and the rule that fixes the §2 hash (`C111`), and **`C112`–`C114` are the 3 rows
added by the two reproduction rounds** — the distillation mechanism scan (`C112`), and the format
face re-scored under both calibres (`C113`) with its seed spread and threshold arithmetic (`C114`),
and **`C115`–`C116` are the 2 three-valued-tally and gap-arithmetic rows** (`C115`, `C116`), and
**`C117`–`C128` are the 12 rows behind §5.7's pre-registered run**, while **`C129`–`C137` are the 9
rows behind §3.7's (B) check** — those two sections were the last written up without per-number rows,
and **`C138` is the one row added on 2026-10-31** when §9's CasCoD reference was confirmed by direct
fetch (venue from the ACL Anthology page and the OpenAlex DOI record; full text still not read),
and **`C139`–`C143` are the 5 rows added on 2026-11-01** — `C139` for §3.3's fifth rule: the
regression gate's threshold is absolute while the null grows as `√d`, so its strength was
measured as a recall-versus-false-alarm frontier rather than asserted; `C140` and `C141` for
§5.3's K-set decomposition of a later arm and the seed-noise floor that bounds it; `C142` for
the `contract_collq` slice, where the first-generation student's 58/60 is strictly above every
later arm; and `C143` for the training apparatus's reproducibility, which was established by
comparing a rerun's wall-clock column rather than its weights, and **`C144` is the one row
added later on 2026-11-01** — §7.7's power ceiling: the number of items the teacher gets wrong
is the whole of a paired design's attainable significance, no operative face in this repository
reaches `c ≥ 6`, and the candidate ruler that did look usable rested on the one teacher file
with systematic truncation, and **`C145` is the second row added on 2026-11-01**: four gap faces
got their first judgment instrument that day and none of the eleven gaps closed, because an
instrument that is not on a path is not coverage, and **`C146` is the third**: the one face §7.7
had called decidable fails its own frozen admissibility gate and is VOID, which withdraws that
paragraph on the same day it was written, and **`C147` is the fourth**: how many constructs a
replacement face could make admissible, and how large an effect its pre-registered test would
need, are both arithmetic — and the per-construct form reproduces the 2-of-8 measurement
exactly where the pooled form misses it by three and a half, and **`C148`–`C153` are the six
added when the 2026-11-01 research notes were rotated in**: where the student's net advantage
over the teacher actually lives and how little of the repository can see capability (`C148`,
`C149`), the two calibres one ruler carries and the clause-deleted control it contains (`C150`,
`C151`), the separation of failures into never-taught and taught-but-not-learned (`C152`), and
the proof that making a ruler self-consistent moves no score at all (`C153`).
Attribution convention: a reported measurement carries a `[C##]` tag or a `file:line` **in its
paragraph**. ⚠ This is a convention, not a machine-checked property. No count is given here on
purpose: a paragraph-level scan does find paragraphs carrying digits with no tag, no path and no
`§`, and they are a mixture of headings, illustrative numbers (a "120 km" weekly load) and possibly
real gaps — I have not adjudicated them, so any number I wrote would be a snapshot that the next
edit invalidates. ⛔ A line-by-line reading of this rule is plainly false, and the earlier absolute
version of this sentence ("every number … a number with neither does not appear here") was an
overclaim that no check backed.

---

## Abstract

We take the vocabulary of endurance-training science — periodization, load, recovery, peaking,
taper, overtraining monitoring, failure modes — and use it as a *formal* framework for auditing a
fifteen-face large-model lifecycle. The framework is not a metaphor: each training-science term is
bound to one measurable quantity in the pipeline, and a face is admitted only if that quantity has a
producer, a judge, and a way to come out negative. The audit finds that most faces cannot be opened
at all, and that the ones which can be opened are opened by instruments whose calibre decides the
answer. We report three kinds of result. **First**, a reachability census on the *control-count*
axis (the census script's own `[控制量]` line): of fifteen lifecycle faces, **eight have no
attributable reading — five with no entry point at all and three whose single knob cannot be moved
without moving another**; of the remaining seven, three produce a reading for only a sub-part of the
face and four read fully — except that for one of the four the design is instantiated while the
verdict is not computable (`[C100]`: the four-arm verdict tool exits `rc=2`, reporting 13 of its 24
artifacts missing as of 2026-10-30; the count falls as arms land, so the stable claim is the
non-zero missing set, not the number). The script's *structural* axis (`NONE=7 · PARTIAL=1 · 7 pass` over the fifteen
faces, `[结构计数] = 7/16` with the meta-face in the denominator; the script's own `[计数]` line
counts **seventeen** rows — those fifteen plus a baseline face *training* and the meta-face
*design* — and so prints `PARTIAL=2`) does not agree with the control-count axis face by face, and mixing
the two double-counts — an earlier draft of this very sentence did exactly that (`[C01]`–`[C07]`,
`[C85]`; counts recomputed 2026-10-30 with `python -X utf8 scripts/_lifecycle_face_census_20261018.py`).
**Second**, a negative-results chapter in which six of the
programme's own findings are retracted or narrowed by its own instruments, including a defect
detector that fails validation (`[C62]`, `[C70]`). **Third**, a calibre chapter: two
same-shape tables of the same 240 items, both arithmetically correct, differ by 40 items in sign
(`+22` versus `−18`) because they declare different scoring rules at different lines
(`[C86]`); one total cell mixed the two (`[C87]`); and `json_valid()` does not mean what
`json.loads()` means (`[C88]`). **Fourth**, the one face where a student does beat its
teacher by a wide and reproducible margin: four legs lead by 226 to 255 items at exact McNemar
`p` below 10⁻⁶¹, but 96% to 106% of every one of those margins lies in a single `args_any`
block on which the teacher scores 59.2%, none of the four is distinguishable from the teacher
off that block, and under the faces' own rules **0 of the repository's 10,636 non-`tool_call`
items can enter a capability verdict at all** (`[C148]`, `[C149]`). The contribution is not a
better model. It is a demonstrated
way to make "the conclusion is stronger than the instrument" a checkable property, and the
record of what happened when we applied it to ourselves.

## 中文摘要

本文把耐力训练学的一套词（周期化、负荷、恢复、峰值、减量、过度训练监测、失败模式）当作**形式化框架**，用来审计一个大模型全生命周期的十五个面（另有元面 设计 与基面 训练不计入这 15；两套名单的差异见 §4.1）。每个训练学术语都被绑定到一个可测量的管线量；一个面只有在同时具备生产者、判据件、以及「能判出红」的路径时才被承认。审计结果分三类：①可达性普查（控制量轴）——十五面中**八面无可归因读数**（五面无入口，三面的唯一旋钮不能单独拨动），其余七面里有三面只产出了该面的一个子部分读数、四面有完整读数（其中一面的设计已落地而判决器仍算不出：四臂判决工具 `rc=2`；截至 2026-10-30 缺 13/24 件，该数随臂陆续落地而下降，稳定的判据是「缺失集非空」而不是这个数）（`[C01]`–`[C07]`, `[C85]`, `[C100]`）；②负面结果章——六项自家结论被自家仪器撤回或收窄；③口径章——两张同形表、同一批 240 题、各自加总都对，符号却相反（`+22` 对 `−18`），因为它们在两行上各自声明了不同判分口径（`[C86]`）。我们不主张模型更好；我们主张「结论强度超过仪器强度」可以被做成一条**可执行**检查，并记录把它用在自己身上时发生了什么。

---

## 1. Introduction

An athlete's training log has a property that a model's evaluation log usually lacks: every entry
can be wrong in a way the athlete will feel. A weekly load of 120 km either happened or did not; a
taper either produced a faster time trial or did not; an overtraining marker either crossed its
threshold or did not, and if it crossed, the next block is changed. The log is not a record of
intentions. It is a record of interventions that have consequences, and the vocabulary of the sport
— periodization, load, recovery, peaking, taper, overtraining — exists because each word names a
quantity that can be moved, measured, and got wrong.

Machine-learning "training" uses the same word for something with no such property. A run produces a
number; the number can be quoted; nothing in the pipeline forces the number to be able to come out
the other way. We spent fourteen days (2026-10-16 to the date of this draft, `[C50]`) applying the training
vocabulary to a real pipeline — a 7B model trained in 4-bit on a single 8 GB laptop GPU (`[C49]`)
— and asking, for each term, *what is the measurable quantity, who produces it, who judges it, and
what would a negative reading look like?* This paper reports what that question found.

Three things follow, and they organise the paper.

**The framework is load-bearing only where a number exists.** We define seven training-science
concepts operationally in §2.1 and bind each to one pipeline quantity. Where the binding fails we
say so and close the face; we do not substitute a metaphor. This is why the coverage table (§2.2)
contains as many "no producer" cells as measured ones: the framework's value is that it makes the
absence countable rather than rhetorical.

**A criterion is an object, and objects need validation.** §3 sets out the protocol: a transfer
template T, four defect classes stated as executable predicates, a reachability taxonomy in which
`COLINEAR` means "an entry point exists but moves only together with other variables", and an
evidence discipline that distinguishes measured from quoted from inferred. §3.3 adds the part most
audits omit: every criterion must be fed a known-bad sample before it is granted authority, and its
verdict must be three-valued, because a check that cannot return "cannot judge" will return "pass".

**The instrument decides the answer, and the instrument is usually undeclared.** §7 is the chapter
we would have preferred not to need. Two tables of the same 240 items, both internally consistent,
give `+22` and `−18` for the same pair of arms; both are right, under different scoring rules that
neither table names at its own header. A single total cell in a third table mixed the two rules and
was off by one for a night. An interval quoted as `±11.17` items turns out to be exactly
`1.96 × sd × √2`, the normal-approximation half-width, while the same four seeds support
`18.1` at the t multiplier their degrees of freedom require (`[C74]`). None of these is a lie.
Each is a number whose calibre travelled with it unstated, and the calibre is what decides the
sentence the number is used to support.

### Contributions

- **K1.** A sixteen-row reachability census — the fifteen lifecycle faces plus the meta-face
  `设计` — with an executable, re-runnable instrument (`recompute_caller_census_20261030.py`),
  reporting two counts that must not be merged: a criterion file exists for 5 of the 16 rows; a
  criterion file exists *and* is on an automatic path for **0** (`[C85]`).
- **K2.** The `COLINEAR` reachability state, with one measured instance: a `seq` entry point that
  co-varies with five other fields, so no effect is attributable (`[C07]`).
- **K3.** A training-science mapping (§2) in which each of the fifteen faces carries
  *concept ↔ quantity ↔ reading*, including the faces where the reading is "0" because nothing
  produces it.
- **K4.** A negative-results chapter (§6) in which six of the programme's own claims are
  narrowed or withdrawn by its own instruments.
- **K5.** A calibre chapter (§7) with three reproducible instrument failures: twin tables,
  a mixed total cell, and two JSON validators that disagree.
- **K6.** A three-valued verdict discipline with negative controls that are shown to fire
  (`[C14]`, `[C20]`).
- **K7.** A worked retraction (§4.5 of the outline; `[C21]`–`[C24]`): four headline claims
  withdrawn within one evening under the protocol's own rule.
- **K8.** A measured *operating characteristic* of the programme's own regression gate, and the
  redesign that follows from it (§3.3, rule 5; `[C139]`). A rule that fires when `c-b` reaches a
  fixed absolute `k` is not a constant-evidence rule: its implicit per-bucket `z` is
  `k/sqrt(b+c)`, which runs 0.95→2.83 across the 33 evaluable buckets, so the same rule is about
  three times looser on large buckets than on small ones and carries no multiplicity correction.
  Under the paired-swap null it fires at a family-wise 0.7555, against 0.1430 for a per-bucket
  `p<0.05` rule and 0.0025 under `p<alpha/m` — 5.3× looser than an uncorrected significance rule
  and 302× looser than a corrected one. (Stated against measured alternatives rather than a nominal
  level: `0.7555` and `0.1430` are both family-wise rates under the same null and so are directly
  comparable, whereas a per-test `0.05` is a different quantity and is not used here.) Sweeping `k=1..12` shows the two desiderata are not jointly reachable inside this family
  (6/6 agreement with the incumbent costs 0.7555; a family-wise rate ≤0.05 buys 0/6), so the
  repair is a split rather than a re-tuned `k`: a blocking layer at `p<alpha/m` (measured
  family-wise 0.0025) and a non-blocking review layer that must print `d`, `b`, `c` and `p`. The
  split is pre-registered and not yet wired, because landing it would rewrite a recorded verdict.

---

## 2. The framework

§2.1 defines seven training-science concepts operationally, binds each to one pipeline quantity, and states a negative reading, so a concept without an instrument is closed rather than assumed. §2.2 records, face by face, whether a reading exists, and keeps apart two counts that earlier drafts merged: a criterion file that exists, and a criterion file on an automatic path. §2.3 states what the mapping buys and what it does not.

### 2.1 Seven concepts, defined so they can fail

| concept | operational definition in this programme | the quantity it binds to | what a negative reading looks like |
|---|---|---|---|
| **periodization** | a planned sequence of training doses, each a separate run, each judged against the previous | the four-arm ladder `L0 / L16 / L31 / L48`; three adjacent pairs (`[C89]`) | the sequence is flat: no arm differs from its predecessor |
| **load** | the amount of new-task material presented per block | new-task tokens appended per arm: `0 / 256 / 496 / 768` (`[C90]`) | score is invariant to load |
| **recovery** | the interval between blocks during which adaptation is consolidated | **no variable exists** — blocks are run back-to-back with no rest parameter | cannot be measured; the face is closed rather than assumed |
| **peaking** | the block at which performance is maximal, identified in advance | `argmax_L Σ c·score` over the four arms; the design predicts `L31` (`[C90]`) | the maximum is at an endpoint, or the curve is flat |
| **overtraining monitoring** | a rolling ratio of acute to chronic load, with a threshold fixed before the data | ACWR: 4 algorithms × 8 cells = 32 cells, computed in the instantiation (`[C89]`) | all 32 cells are below threshold, or the algorithms disagree in sign |
| **taper** | a reduced-load block after the peak; performance must not fall | the `L48` arm against `L31` (`[C90]`) | performance falls after the peak — a failed taper, not noise |
| **failure modes** | the ways a training conclusion can be stronger than the evidence for it | the four defect classes D1–D4, stated as predicates (`[C18]`) | the predicates fail their own blind validation (§6.5) |

Recovery is the concept with no instrument, and it is worth stating plainly rather than papering
over: this apparatus can vary load and can measure the response, but it has no rest interval, so
"the athlete was overtrained" and "the athlete had not recovered" are the same unmeasured statement.
The overtraining face is therefore instrumented as a *monitor* (ACWR) and not as a *diagnosis*.

Two properties of the analogy are stated by the programme about itself, and both bound how far the
mapping should be read. First, it lists what transfers beside what would mislead, in one table:
periodisation, the 80/20 split, supercompensation, injury grading, race rehearsal, pacing and
fuelling transfer; "one race decides it", "rest means doing nothing", "stop when it hurts" and "a
personal best must fall" mislead, because this evaluation is continuous with no finish line, a rest
day costs GPU time rather than nothing, pain must be measured before stopping, and the gate is a
statistical one (`[C39]`). Second, it classifies itself as still in its **base period**, on the
ground that one run's completion estimate was wrong by fifteen hours — pacing is not yet measured,
so talk of rank is self-deception (`[C40]`). Neither sentence is a finding of this paper; both are
the programme's own reading of its position, recorded so that a reviewer can check whether the
fifteen-face map is being used at the altitude it claims.

### 2.2 The fifteen faces

The programme's own table (`A5-llm-instantiation.md:449-466`) enumerates sixteen rows: fifteen
lifecycle faces plus one meta-face (`设计`) whose object is the table itself (`[C01]`). The
reachability script adds a seventeenth, baseline row *training*, which has no row of its own in that
table — so the script's `[计数]` line counts seventeen while the analysis set stays sixteen. This
paper maps the fifteen. The "reading"
column is the paper's central object: where a face has been opened, it carries a number; where it
has not, it carries the reason and a count of producers.

| # | face | training-science concept | LLM quantity | reading (as of 2026-10-29) | ev. |
|---|---|---|---|---|---|
| 1 | 蒸馏 distillation | coach's demonstration → athlete's imitation | share of the objective that is teacher-derived (soft labels, KL, capacity gap) | **0 hits** across all **15** files that call `.backward()` (and 1,559 files in the enclosing domain): no trainer computes a `kl_div`/soft-target/teacher-logit term; every trainer's loss is `ModelForCausalLM(..., labels=<hard labels>).loss`, and `teacher_reference` is read by no trainer. The face runs as hard-label SFT, so what is transferred is labels, not a policy. Scanner self-test 4/4, including a real trainer copy with one KD line appended → RED | `[C97]`, `[C112]` |
| 2 | 结构 architecture | athlete's capacity (VO₂max) | is the capacity axis identifiable? | two config tiers differ on **six fields at once** (rank, alpha, dropout, seq, lr, epochs) ⇒ no difference is attributable to capacity; **0 readings** | `[C98]` |
| 3 | 部署 deployment | race-day equipment | serving latency / throughput / memory | **no serving apparatus**; the quantization half yields only accuracy cost — `bf16 28` vs `nf4 25` at N=32 | `[C99]` |
| 4 | 语料/数据构建 corpus | training volume | repetition rate at fixed step count | **corpus and training length are the same knob**; arithmetic headroom **3 rows in 1212 = 0.25%** (`[C11]`, `[C12]`) | `[C11]` |
| 5 | 对齐/RLHF alignment | coach feedback loop | is there a preference MDP? | **none**; face closed | `[C106]` |
| 6 | 推理/解码 inference | pacing / energy distribution | accuracy as a function of decode budget, `acc(k)` | **9.38% → 89.73%** (k 16→48, 224 items); 76% of the gain in one step; 19 skeletons, 17 up, 0 down, p = 1.5×10⁻⁵ (`[C35]`–`[C38]`, `[C82]`) | `[C35]` |
| 7 | 评测/课程 evaluation | the time trial | `Σ c·score` over four arms | design predicts a single peak at `L31`; the live run returns **rc=2, 13 of 24 artifacts missing** (re-run 2026-10-30; `A5:1515` recorded 23 when fewer arms had landed) ⇒ the design is instantiated, the measurement is not | `[C100]` |
| 8 | 上下文/记忆 context | working memory / interval length | `acc(ctx)` | **COLINEAR**: a `seq` entry exists but co-varies with five fields; **0 readings** (`[C07]`) | `[C07]` |
| 9 | 量化/压缩 quantization | weight class | accuracy at fixed precision, same run | 7-arm ladder; same-artifact `M_bf16 167` vs `M_nf4 145` at N=203; ⚠ across-artifact pairs are **not** same-run evidence | `[C101]` |
| 10 | 持续学习/抗遗忘 retention | detraining | score against sequence length `L` | **#4a** `↓↓↑` (0.9375 · 0.8958 · 0.7500 · 0.8125) — opposite to the single-peak prediction on the first two steps, and the fourth step reverses; **one of six seeds ⇒ a direction, not a verdict**; **#4b** replay dose has no producer | `[C105]` |
| 11 | 多模态 multimodality | cross-training | `acc(image+text) − acc(text)` | **no multimodal path**; corpus and model are text-only; **0 readings** | `[C106]` |
| 12 | 安全/护栏 safety | injury prevention | refusal / safety rate | **no apparatus for the threshold variable** (`NOENTRY`), but the face is not empty: the refusal axis has an object and was measured (`V11_scope`, 12 items (12 questions), 12/12 in both arms), and the injection axis is closed for want of any guard ⇒ *half-measured* | `[C106]`, §复核㉚ |
| 13 | 服务化/观测 serving | race telemetry | throughput / latency | **no serving measurement**; an HTTP client exists (`evals/run_p3.py:491`), a timer does not; **0 readings** | `[C106]` |
| 14 | 版本管理 versioning | race-day equipment configuration | paired discordance, adapter vs merge+requant | within one artifact: `bf16 0:0`; across two artifacts: `nf4 28:11`, exact **p = 0.009475** | `[C102]` |
| 15 | 硬件/拓扑 hardware | track surface / altitude / equipment precision | accuracy at fixed hardware | precision half has a same-run reading (`M_bf16 167` vs `M_nf4 145`); topology half is **`NO_ENTRY`** — the candidate clusters are statistical, not compute clusters | `[C103]` |

Rows 5, 11 and 13 carry one id, `[C106]`, because they are one claim of a different kind: the
absence class, where the reading *is* that the face has no reading. Row 12 carries the same id for
its `NOENTRY` half only — the threshold has no apparatus, while refusal itself does have a reading —
so it belongs to the absence class **only in part**, and its verdict is half-measured. The umbrella `[C01]` — "the
programme enumerates sixteen faces" — does not support them: it says the table exists, and nothing
about any row being empty. (For serving the absence is narrower than the first draft had it: an HTTP
client exists and a timer does not, so what is missing is the measurement, not the path.)

Two counts over the census — this table plus the `设计` meta-face — are often confused and must not
be merged:

1. **A criterion file exists for the face — 5 of 16.** Four cells name a path that resolves on disk;
   the fifth names the check label `G10`, which lives in `a5_llm_instantiation.py` (`[C04]`).
2. **A criterion file exists and the criterion is on an automatic path — 0 of 16** (`[C85]`).

The checker's `present` state asserts only that the cell names a file and the file exists
(`judge_files_named = 4`, `judge_files_missing = 0`). It never asks who runs the file. None of the
five is on a path, and the only callers any of them has are hand-started: `推理/解码` and `版本管理`
are started by this paper's own `run_lifecycle_faces.py` (`:156`) and by nothing else; `评测/课程` and
`持续学习/抗遗忘` are invoked from `logs/tmp/_mc4/_chain_four_arms.sh:175` and, again, by that runner,
and the chain itself has zero executors; `设计` is reached from `four_arm_verdict.py:337` and from two
one-off resynchronisation helpers that nothing executes. Six hook entries, **293 scheduled tasks**
(`schtasks /query /fo csv /nh`; the raw `csv` line count of 393 is 293 tasks plus 100 repeated header
rows — census `§63-octies.2`) and 217 PowerShell/batch/cmd files contain no occurrence of any of the
four file names (`[C85]`).

That the runner counts as a caller is easy to miss, and worth one line of method: it names the artifact
at `:51`–`:55` and starts it at `:156` as `run([rel])`, so no single line carries both a file name and a
spawn token. The same shape hides the census's own call to the decode judge — the path is bound to `jp`
at `_lifecycle_face_census_20261018.py:337` and spawned at `:340` as `str(jp)`. A line-level caller scan
of the kind behind `[C85]` therefore reads both files as uncalled: the count is "no execution site
found", not "no caller".

The axis is not vacuous. The same census finds that `_r2_window_student_20261027.py`,
`_r2_paired_20261028.py` and `mc4_field_regression.py` *are* invoked by the D2 verdict chain
(`_chain_d2_eval_20261029.py:384/410/432`), so the instrument does find callers when the caller names
the file on the same line it spawns it. Its zero is measured, not blind — but the indirection case
above is the exact shape it cannot see, so the zero is "no execution site", never "no caller".

The same discipline applies to the corpus face's absent-entry verdict. That verdict rests on an
exhaustive flag scan of the Python tree rather than on recall: the only flags named `--repeat` in
the tree control sampling, not corpus multiplicity (`[C08]`). The scan's coverage assertion is
itself live rather than documentary — adding one more closed row to the ledger turns its self-test
red (`[C09]`). A zero that was searched for exhaustively is a different object from a zero that was
assumed, and only the first is reported here.

**The seventeenth row.** The census instrument is itself a row in this census.
`recompute_caller_census_20261030.py` carries `auto_path = false`: a repository-wide search over
Python, shell, PowerShell, batch, cmd, JSON and Markdown files returns no executable caller. Every
occurrence of its name is a mention — the contribution list, this paragraph, the reproduction
command, post-hoc notes in the session anchor and in the main ledger (with their working copies
under `logs/tmp/`), and the probe `probe_census_autopath.py`, which holds the name as a string and
never imports or executes it. The local hook configuration and the scheduled-task file mention it
zero times (`[C104]`). It runs when a person runs it, and not otherwise.

So "on an automatic path" is not a status this paper reserves for other people's instruments. Of the
sixteen rows, zero qualify, and the instrument that counts them is the seventeenth — in the same
cell.

The consequence bounds what the numbers are. Every count in this paper was produced by a person
running a command. They are reproducible — the commands are in the appendix — but none of them will
turn red on its own. If an instrument drifts from the ledger, nothing raises an alarm: no hook, no
scheduled job, no monitor compares the two. The record is reproducible; it is not continuously
trusted.

### 2.3 What the mapping buys

It buys three things. First, it makes an absence **countable**: "seven of the fifteen faces have no
producer or reading, and one is partial" — on the *structural* axis, which is a different partition
from the control-count axis of §1 — is a number a reviewer can re-derive by running the census
script named in §1, not an impression. Second, it prevents the most common upgrade, in
which "we have a criterion file" becomes "we are measuring this face" — the two counts above are
kept apart precisely because that upgrade happened in earlier drafts. Third, it supplies the failure
vocabulary of §6: a failed taper (performance falls after the peak) and a confounded capacity axis
are both *training* mistakes before they are *evaluation* mistakes, and naming them that way makes
them easier to see.

It does not buy external validity. The fifteen faces are stipulated, not derived from a theory of
LLM lifecycles (`[C05]`, and §10).

---

## 3. Method

This section states the protocol: a transfer template whose calibre is frozen before the run; four executable defect classes; a self-proof discipline that feeds each criterion a known-bad sample on its own axis and requires three-valued verdicts; five reachability states, including COLINEAR; a three-way evidence distinction; the gates and their expiry; and the (B) check, which asks whether a judge's numeric gates have a pre-run object to compare against.

### 3.1 The transfer template T

A claim about a model may cross from one setting to another only if four components travel with it:
the cluster unit, the covered clusters, the held-out answers, and the criterion (`[C26]`). The
template's two rules are:

- **T-a. Calibre is frozen before the run.** Choosing the scoring rule after seeing the result
  voids the verdict (`[C27]`). ⚠ "Frozen" here means pinned by an in-file hash and changed only by
  appending — **not** backed by version control; §3.6 states exactly what this apparatus can and
  cannot prove about it.
- **T-b. The ruler must itself pass T.** If the held-out answers come from the same source as the
  training data, a high student score can be the ruler remembering (`[C28]`).

§7.1 is what happens when T-a is obeyed locally and violated globally: each table froze its own
calibre, and no one froze the choice *between* them.

### 3.2 Four defect classes

Every defect in this programme's record is an instance of one failure: the strength of a conclusion
exceeds the strength of the instrument that would produce it (`[C18]`). The four classes are the
shapes that failure takes:

- **D1 — resolution.** A null is reported as a zero effect when the design cannot resolve anything
  small (`[C24]`).
- **D2 — circular projection.** The projection uses as a known input the very quantity the pending
  result will determine (`[C23]`).
- **D3 — segment as total.** A statistic computed on a slice is reported as if it described the
  whole (`[C21]`).
- **D4 — incommensurable comparison.** Two quantities measured on different footings are compared
  as if they shared one (`[C22]`).

The four definitions are frozen in a single file, in Chinese, before the blind round, and the
English text above is a translation of it (`[C55]`); this matters because the blind round tests the
definitions as written, not as paraphrased afterwards. D4's `clear` is deliberately the strict form
— state both bases and then either show they match or declare them incomparable and draw no
conclusion — because a weaker "the bases are stated" rule would mark as clear exactly the case the
class exists to catch (`[C61]`).

### 3.3 Criterion self-proof

Five rules. The first four are enforced by code; the fifth was measured on 2026-11-01 and is
**pre-registered rather than wired**, because landing it would rewrite a verdict already on record
(§3.3 rule 5, `docs/prereg-regression-gate-v2-20261101.md`) — a rule whose criterion has been
shown to be weak must be replaced at a gate change, not retroactively:

1. **A criterion must be fed a known-bad sample before it is granted authority** — and the sample
   must live on the axis the criterion reads (`[C20]`, `[C10]`).
2. **Verdicts are three-valued.** `pass`, `fail`, `cannot judge`. A checker that classified an
   unreadable cell as partial was silently upgrading cannot-judge to a pass and was fixed (`[C13]`).
3. **The negative control must be non-trivial.** A guard whose first control silently tested an
   unmodified copy was itself caught by a control (`[C34]`).
4. **A rule that is not on an automatic path is not a rule** — hence the second count in §2.2.
5. **A threshold must sit on a scale that matches the null's growth rate.** A gate that fires at a
   fixed absolute `c − b ≥ k` is a constant-effect rule, not a constant-evidence one: the implicit
   per-bucket z is `k/√(b+c)`, which across the 33 evaluable K-layer buckets runs from 0.95
   (`type/tool_call`, 40 discordant) to 2.83 (`id_family/hr5`, 8 discordant). One rule, three times
   looser on the large buckets, and under a paired-swap null it fires at a family-wise rate of
   **0.7555**. Sweeping the threshold does not rescue it: six-of-six agreement with the incumbent
   costs 0.7555, and a family-wise rate at or below 0.05 buys zero-of-six, so the two properties
   cannot come from a single threshold — the rule has to be split into a blocking layer at
   `p < α/m` (measured 0.0025) and a non-blocking review layer (`[C139]`). The six-of-six is
   agreement with the incumbent, not recall against a ground truth, and the incumbent's own hits are
   75.6% consistent with noise, so copying them would mean copying noise; that is why the criterion
   a replacement has to meet is *coverage* (every previously flagged bucket still appears, labelled),
   not *retention*.

The conformance checker goes red in three distinct ways with three distinct exit codes, and the
`rc=3` fixture is asserted to be classified `unparsed` **by name**, not only to carry that code:
the exit code alone cannot tell which state produced it, and a re-mapping of 3 to another state
would leave a code-only check green (`[C14]`).

These rules were not designed in the abstract; each has a failure behind it. The first version of
the conformance checker reported three false positives because bare filenames were resolved against
the repository root (`[C15]`). A downstream snapshot was once edited to match an aspiration and had
to be rolled back, because editing the snapshot does not edit the source table (`[C16]`). Two gates
were found satisfied by the very claim they were meant to check — a zero-dose test read the
producer's self-report, and a drift test was vacuously true on an empty table (`[C17]`); the second
was changed to an explicit not-applicable state whose report prints that this is *not* a pass
(`[C47]`). The extra-faces gate refuses the words "no producer" as a declaration — an absent item
must carry a case id that resolves in the closure ledger — because a new table that reused an
existing case id once silently rerouted another gate's feed target, so a failing case was reported
against the wrong gate (`[C31]`, `[C32]`). And the checklist that would enforce these rules is
deliberately non-blocking: it prints questions and never returns a non-zero code, because a visible
threshold is optimised against (`[C19]`).

A self-test can also pass while exercising only the label mapping and not the number. Of the four
judges whose self-tests we ran, three bite the quantity: the decode judge's fixture is 7/7 — **2
green, 3 red, 2 cannot-judge**
— the corpus judge's is 7/7, and the four-arm judge reports 4 that must be green plus 2 that must be
cannot-judge (`[C46]`). `version_face_reading.py` reports 4/4 as well, but every case supplies the p-value as a
literal (`0.0095`, `0.69`, `0.01`) and the loop calls `judge(ao, bo, p)`: the statistic that would
produce `p` is never handed a known-bad sample. Its fixture sits on the label axis, not on the axis
the criterion reads — which is exactly the failure rule 1 exists to catch.

### 3.4 Reachability taxonomy

Five states, applied to every face (`[C06]`):

| state | meaning |
|---|---|
| `LIVE` | producer, judge, and a reading that can come out negative |
| `NO_ENTRY` | no variable moves the quantity |
| `COLINEAR` | an entry point exists, but it moves only together with other variables, so no effect is attributable |
| `UNEXECUTED` | an entry point exists and is not run |
| `CLOSED` | the face has been withdrawn with a stated revival condition |

`COLINEAR` is the contribution we have not found prior art for in the retrieved set (see
`RELATED-WORK.md` §C). Its one measured instance is the context/memory face: the trainer has a
`seq` entry, but it changes together with five other fields, so "longer context helps" and "a
different learning rate helps" are the same observation.

### 3.5 Evidence discipline

Every claim is one of three kinds: **measured** (I ran the command and the output matched),
**cited** (an artifact states it; not recomputed here), **inferred** (follows from measured facts by
an argument). The paper's sentence, the artifact line, and the recompute command travel together in
`EVIDENCE.csv` / `CLAIMS-EVIDENCE.csv`. **One id namespace:** an id names one sentence and no id is
reused — C01–C85 are the same sentence in both files and the new rows continue at C86–C96.
`check_claim_ids.py` asserts this (whitespace-normalised equality across the 85 shared ids) and
exits non-zero if any shared claim has been shortened to a stub; a 200-character cut that drops the
qualifier is the failure this gate exists to catch. A `file:line` is a location, not a reproduction:
line numbers drift as append-only documents grow, and two artifacts with similar names were confused
once (`[C03]`, `[C29]`).

An unverified report is recorded as such and barred from use. Nine further defects reported by a
sub-agent were never independently verified; they stand in the record marked unverified and
explicitly not usable as conclusions (`[C25]`). The alternative — quietly promoting them to findings
because they sound plausible — is the defect class this section exists to prevent.

### 3.6 Gates

- **Frozen corpora.** The evaluation corpora are frozen by hash; a post-hoc change to a corpus is a
  new experiment, not a repair (`[C28]`).
- **Pre-registration.** The sampling frame, the support rule and the verdict table are written
  before the run (`PREREG-D1D4-sampling-frame-20261029.md`). Where the rule turns out to be
  ambiguous, §5.4 reports the ambiguity rather than resolving it after the fact.
- **Expiry conditions.** A gate that never expires will be quoted after it stops being true; the
  decode-comparability invariant of §6.2 carries the date on which it held (`[C33]`, `[C44]`).
- **Exact tests, two-sided.** Every McNemar value in this paper is the exact two-sided statistic on
  the discordant pairs, `p = min(1, 2·P(X ≤ min(b,c) | n = b+c, p = ½))`, taken from the integer
  binomial tail rather than a normal approximation, and `b` and `c` are printed beside every value
  so that the reader recomputes rather than trusts. Some scripts in the repository implement the
  one-sided tail instead and say so in the function name (`…_one_sided`, `…_p_one_side`); against
  those, the same `b` and `c` give half the values quoted here.
- **What "frozen" means here — and what it does not.** In this paper an artefact is *frozen* only in
  the sense its own header claims: it was written before the run, the paper side may execute it but
  not modify it, and a defect found afterwards starts a new round rather than an edit. Some
  artefacts additionally record content hashes, which pin the named file and nothing else. None of
  this is version control. At the time of writing, the pre-registration, the face census and this
  draft are all **untracked in the working tree** (`git status` reports `??` for each) and the
  repository has **no remote**. There is no immutable history to point at: a reader asking whether a
  rule was fixed before the run has only the wording, hashes and timestamps inside the artefacts,
  and those are themselves editable. We state this plainly because presenting "frozen" as if it were
  established would be an instance of the defect class this paper is about — the stated property
  being stronger than the apparatus can support.
- **What the apparatus *can* support: a rerun returns the same weights.** A separate arm,
  `arms_aa_20261026/s20261019`, retrains the frozen recipe on the same corpus with the same
  hyper-parameters and seed 20261019. Its adapter is byte-identical to the earlier run's
  (`md5 4c58037e...`, 161,533,192 bytes on both), and the 228 logged loss and learning-rate
  values match line for line. The two runs are not one file copied: their wall-clock columns
  agree on **0 of 228** steps, and the rerun is slower on every step (+21 s to +1,852 s, mean
  +1,264 s) — what a second execution on a busier machine gives, and what a copy cannot. Run
  the same comparison against the four runs of other seeds instead and it matches 21, 15, 29
  and 25 of 228, all at the small losses where the four-decimal log rounds to `0.0000`-
  `0.0095`; the log carries 153 distinct loss values, so those coincidences are the log's
  resolution, not agreement. The evaluation side is deterministic too: the two arms'
  `details_raw.jsonl` files share one sha256 and all 1,095 raw outputs are identical. `[C143]`
  The reproducible unit is the *recipe*, not the prose: the same seed returns the same weights
  and the same greedy outputs. That is what makes the cross-seed score spread measured in §5.3
  (1 item for `v5`, 29 for `v6`) readable as seed variance rather than run-to-run noise, with the
  bound that the demonstration is single-arm: one recipe, one seed, two executions.

The gates are themselves fed known-bad samples, and each is reported with the samples it refused.
The launcher gate refuses in both directions: a 999-hour budget passes, a 0.01-hour budget fails,
and a borrowed rate table fails (`[C43]`). The lifecycle gate itself runs green on the current tree,
`RESULT: INSTANTIATED (rc=0)` (`[C45]`) — which is the weaker half of the claim: it says the gate
executes, not that its thresholds are right.

### 3.7 The (B) check: eight rows have an object, six do not

T-a asks *when* a calibre was fixed. A second requirement follows from it and is easy to skip:
every numeric gate inside a judge — its direction, its equality sign, its denominator — was compared
item by item against the criterion as written before the run, and a difference is admissible only if
it traces to a source that predates the judge. Call this (B). It has an object on **eight of the
sixteen rows** (`[C129]`). Six further rows have no judge artifact at all, so (A) already fails there
and (B) has nothing to compare: *not applicable*, which is not the same as failed. The last two are
*unchecked* — no one has yet looked for an independent judge. Of the eight, **two** pass, **three** are
incomplete and three fail — the version row moved from pass to incomplete after a stricter re-read
(2026-10-30, `§复核63-undecies`), below.

| face | judge(s) the census admits on | gates, as the judge declares them | (B) |
|---|---|---|---|
| 设计 (design) | `_f4_margin_20261017.py` · `_h2sam_verdict_20261020.py`, with 27 more | 29 judges | ✓ — recorded, not re-run |
| 量化/压缩 (quantization) | `_l3_quant_gate.py` | 4 | ✓ — recorded |
| 版本管理 (version management) | `version_face_reading.py` | 7 (our enumeration, `㊻§一`) | ⚠ **not** ✓ — 3 gates (floor / equivalence null / four-way split) are neither sourced nor self-declared as the judge's own choice (census `§复核63-undecies`, 2026-10-30); the earlier ✓ rested on reading "the docstring gives a reason" as a self-declaration |
| 评测/课程 (evaluation/course) | `_norm_arm_readout_20261020.py` · `four_arm_verdict.py` · `_exam_band_judge_20261023.py` · `_lifecycle_judge_artifact_label_20261026.py` | 4 · 14 · 9 · 9 | ⚠ two gates without a source: `n_used < 6` (at `_exam_band_judge_20261023.py:336` — **not** in `_norm_arm_readout`; corrected 2026-10-30 after a cross-file check) (`[C131]`) and `C ≥ 5` (in `four_arm_verdict`, its "usable cluster" gate — the prereg fixes an 8-cluster device, the judge derives a floor from α instead; `four_arm_verdict.py:432` with `ALPHA = 0.05`) (`[C132]`) |
| 持续学习/抗遗忘 (retention) | as above | — | ⚠ incomplete (same `C ≥ 5` gate in `four_arm_verdict`) |
| 推理/解码 (decode) | `_lifecycle_judge_decode_20261022.py` | 4 (A1–A4; its header reads `## 四条断言`) (`[C133]`) | ✗ — one sourced, one half, two unsourced |
| 语料/数据构建 (corpus) | `_corpus_face_judge_20261026.py` | 6 (`[C134]`) | ✗ — 0 of 6 |
| 上下文/记忆 (context/memory) | `_lifecycle_faces_probe_20261020.py` | 2 | ✗ — the gate is right, its denominator is not (below) |

Every gate count in the third column is the census's own enumeration, re-read on 2026-10-31
(`[C130]`); only the two `n_used` / `C ≥ 5` citations and the decode and corpus counts were checked
against the code itself.

The two ✓ rows are records rather than re-measurements: they were closed in earlier rounds, and we
cite them as records. The decode and corpus paragraphs below rest on sources we read ourselves; the
denominator result was re-run for this section.

**What every unsourced gate in this table shares.** None of them can manufacture a pass. Each one
resolves only toward *cannot judge* (the `floor_p > α` and `2^-C ≥ α` gates force `rc=2`) or toward
making the prohibited claim harder to support (the equivalence null requires exactly zero discordant
pairs). The one exception is a label split — `lo < hi/2 ⇒ ONE_SIDED` — which refines a verdict but
never turns "not equivalent" into "equivalent". So a failed (B) here bounds the vocabulary the judges
may use, not the direction of any verdict reported in this paper.

**Decode: one sourced, one half, two unsourced.** A2 asks that the top rung carry no truncation
signature; `002066` records
「k=48 的 23 条失败**全是语义错**…**0 条截断签名**」 and so does supply a pre-run source — but in the
form of an observation, not a promise. A3 asks that every product entering a verdict carry
`max_new_tokens ≥ k_sat`; the same block records 「128 份评测产物里 **102 份声明 cap=256 · 0 份 <48**；
**26 份无该字段**…⇒ 记为【未核】」 — a source that also carries a hole (26 artefacts unverified) which
the gate inherits. But the *form* of A3 — a threshold named `k_sat` — is in no file that predates
the judge: the value and the denominator have a pre-run record, the form does not, and the gate is
half-sourced. A1 (accuracy non-decreasing in the budget) has no pre-run statement: the block
records accuracies 9.38 → 70.54 → 83.04 → 89.73, which happen to be monotone, but a record is not a
commitment. A4 (all rungs draw on the same item set) has a neighbouring source that asks about a
different object (`[C136]`).

**Corpus, 0 of 6 — and the failure mode differs.** Every provenance here is a document *reporting the
judge*: a conformance table that lists it, and a pre-registration section that names it and repeats
its self-test result (`7/7`, `[C137]`). A source that quotes the judge cannot predate it. So decode fails for
want of sources and corpus fails because its sources are the judge's own account; the repair for the
two is not the same repair.

**The denominator is part of the gate.** The version-management face of the probe — a different
object from the seven-gate `version_face_reading.py` in the table above — asks that every adapter's
corpus hash match the corpora on disk; its own statement of scope is "every adapter". It globs
`_arms_7b/*/s*/TRAIN_MANIFEST.json`, which finds 19 manifests. The tree held 128 such manifests, 126
of them for `seq = 1024`, at the 2026-10-30 reading; re-measured on 2026-10-31 it holds 129 and 127,
the extra one being this project's own newest training run, whose manifest was written at
00:42 on the 31st (`[C135]`). Either way the probe prints its result over the 19 as if they were
all. We ran the probe's own two algorithms — including the producer's own hashing function — over
the 110 manifests it never reaches (109 at the 30th's count): **109 consistent, 1 mismatching, 0
missing**, the mismatch being `sweep_v2/s20261011`, a corpus trained before a frozen revision and
already adjudicated in an earlier round as "identifiable but not reproducible". The dropped-row
count is 2 across all 129, and both sit under `_feed_faces/…/arms_FAKE` — fixtures, not training
runs — so the number the context/memory gate asserts (0 dropped rows) is 0. Both readings hold; but
they hold by *our* measurement over the wider population, not by the probe's, whose reach is 19.
This is why the context/memory row is marked ✗: its gate is right and its denominator is not, and
nothing in its output distinguishes the two.

The tree is live: it is this project's own experiment directory, so every manifest in it is a run we
launched. Re-read on 2026-11-01 the same command gives 133 manifests, 131 of them for `seq = 1024`,
and 114 unreached — 113 consistent, the same 1 mismatching, 0 missing (`[C135]`). The figures in the
paragraph above are a dated reading, not a constant: four manifests appeared between the two
readings, and none of them moved the verdict.

Three cautions we had to learn rather than assume.

1. **"N gates" must be the artefact's own declared list.** Our first count was 18, obtained by
   counting numeric literals; it was withdrawn — the file declares four (`[C130]`). On the corpus
   face the *count* agrees at six while the *lists* do not: the docstring declares `J1–J6`, the code
   keys are `J2–J7`, and the single gate outside the docstring (`J7`) is exactly the one whose
   denominator moves with the data (`[C134]`). A count can match while identity does not.
2. **A timestamp is not evidence of precedence.** These artefacts are untracked (§3.6), so every
   mtime is editable. The anchor block number is an independent second channel — monotonically
   increasing, and `002066` precedes both the judge's own block and the later ones — but it is still
   not an immutable record.
3. **A gate's population is part of the gate.** A criterion that is right about the numbers it sees
   can still be wrong about the population its sentence claims, and its output looks identical
   either way: 19 manifests read as "all" until someone counts the tree — 128 at the 2026-10-30
   reading, 129 on 2026-10-31 (`[C135]`).

What follows is not that the criteria are wrong. It is that on this apparatus (B) cannot be closed
for most faces, and where it fails the reason is usually the missing carrier rather than the missing
rule: with no version control, "written before the run" is not a fact an artefact can prove about
itself. We therefore report (B) as **two passing, three incomplete, three failing on the eight rows
that have an object; two unchecked; six not applicable** (`[C129]`) — never as "absent on sixteen",
and never as "established on sixteen".

---

## 4. Results

§4 reports what the framework found on one repository: a face-by-face tally of which printed numbers can be recomputed, under two dated readings (§4.1); the same-run arm pairs behind two questions (§4.2); apparatus bounds and apparatus counts (§4.3); the absences and the shapes they take (§4.4); the faces whose number was on paper only (§4.5); and the remaining gap, decomposed first by what is missing and then by who must act (§4.6).

### 4.1 The gap is the result

We applied the framework to a single repository and counted, face by face, whether the
number the paper prints for that face can be **recomputed** from an artifact. Readings are dated,
and the date is part of the reading: at the 2026-10-30 draft the tally over the fifteen lifecycle
faces **of §2.2** was

```
recomputed 10 · reprinted 5 · no 0 ⇒ 15 / 15
```

and as of 2026-10-31, the same procedure over the same fifteen faces, it is

```
recomputed 12 · reprinted 3 · no 0 ⇒ 15 / 15
```

**The difference between the two readings is an instrument, not the system.** Two rows moved, and
neither moved because an artifact changed. In the 2026-10-30 tally **distillation** was
`reprinted`: its "0 hits" sentence was on paper and no command recomputed it. We then wrote that
command (`check_distill_mechanism_20261031.py`) — self-tested against a deliberately corrupted copy
of a real trainer, which it must flag — and the face became `recomputed`. And **versioning** was
`reprinted` because the evidence row's command only re-read the two sentences that state the
number; a judge for it (`docs/marathon/version_face_reading.py`) had been on disk since 2026-10-20
and had never been re-run. It was re-run here (`[C102]`, rc=0) and prints the same `28:11,
p = 0.009475`. Exactly two of the fifteen rows moved, no face's artifact was re-run or edited
between the two readings, and the 2026-10-30 matrix still prints `10 · 5` when its gate is re-run
today. A reader who takes `10 · 5` for the current state is reading a date, not a contradiction; a
reader who takes `12 · 3` without its date is reading a count whose instruments are one day old.
`[C115]`

The two moved faces are not the same kind of correction. Distillation needed an **new** command;
versioning needed **no new artefact at all** — only the act of running one that already existed.
The second is the more uncomfortable of the two, because it means the 2026-10-30 count was not
measuring what it claimed to measure: it was reading the evidence *row*, not the instrument.

The three values are not a refinement of a boolean; collapsing them would let the three faces that
would **not** turn red if their artifact changed look as hard as the twelve that would.

The headline is not the 15/15. It is that **thirteen of the fifteen faces carried a gap at the
draft reading, and eleven carry one today** — for those faces there is a named object that does
not exist, and until it exists the face's reading cannot turn red. Both faces that left the gap
are the two that moved from `reprinted` to `recomputed`: for one the missing object was the rerun
command, and writing it closed the gap; for the other the command already existed and the gap was
that nobody had looked for it. §4.6 states the gap under both readings; §4.2–4.5 give the readings
that do exist.

> ⚠ **Which fifteen, and which date — a 2 × 2, because both axes move the gap count.** The
> denominator this section uses is §2.2's own table: it includes `部署` and excludes the meta-face
> `设计`, so that §4 and §2.2 count the same rows. The task list's fifteen are the other set —
> `设计` in, `部署` out. The **three-valued tally is the same for both sets at any one date**
> (`10 · 5 · 0` for both on 2026-10-30, `12 · 3 · 0` for both on 2026-10-31), because `部署`
> and `设计` are both `recomputed`; only the gap count moves:
>
> | face set | 2026-10-30 draft | 2026-10-31 |
> |---|---:|---:|
> | §2.2 (used in this section) | 13 | **11** |
> | task list | 12 | 10 |
>
> Each cell is correct for its own set and its own date, and ⛔ no two cells are ever subtracted or
> converted into one another: a number that moves along both axes at once is not a difference. In
> particular the 2026-10-30 snapshot in FACES-COVERAGE-MATRIX-20261030.md §7.6 records the
> bottom-left cell — `12 of 15` — which is why it does not match this section's 13.

**What kind of reading the twelve `recomputed` faces actually have.** This table is the 2026-10-31
reading; at the 2026-10-30 reading it summed to ten and carried no `measured absence` row, because
the distillation face was still in the `reprinted` column, and no version row, because versioning
had not been re-run. Sorting by what the number measures, not by face name:

| kind of reading | faces | faces | arm pairs |
|---|---|---|---|
| a **treatment** reading — one variable is moved | inference/decoding · quantization/compression · hardware/topology · deployment · versioning | 5 | **4** |
| an **apparatus bound** — a computed reachable limit | corpus construction | 1 | 1 |
| a **file or apparatus count** — not measuring the model | evaluation/curriculum | 1 | 1 |
| an **absence registration** — the reading *is* "there is nothing here" | alignment/RLHF · multimodality · safety/guardrails · serving/observability | 4 | 1 run, 4 lines |
| a **measured absence** — a declared term list returns zero against a named domain | distillation | 1 | 1 run |

**Fifteen faces, twelve `recomputed` (2026-10-31; ten at the draft), four same-run arm pairs.** The number to carry out is the
last column, not the face count. The four pairs answer **two questions, each asked twice**: does
`nf4` cost accuracy (`M`, n=203; `B`, n=32), and is the runtime adapter equivalent to
merge+requant (`bf16`, 0:0; `nf4`, 28:11). That pairing is the point — the *same* question gets
opposite answers at the two precisions, which is why the second one cannot be used to certify the
first. The precision question is the only number standing on three faces
(quantization, hardware, deployment), and on deployment it is a precision reading, not a
deployment one — which is why deployment still carries a gap in §4.6.

⚠ **This table changed with the denominator.** Under the task-list set it read
`treatment 3 faces / 2 pairs`, `file-or-count 2 faces`, and no deployment row. The swap is
`design → deployment`: `design` is not in §2.2, `deployment` is, and both are `recomputed`.
Recomputing is the point — carrying the old row over would have left `treatment 3 faces` and a
`design` row on a set that no longer contains `design`.

### 4.2 The three arm pairs behind two questions

**Reading 1 — decode budget.** Accuracy as a function of the number of decode steps, same
adapter, same ruler, 224 items per arm (`[C35]`):

| k | correct | accuracy |
|---|---|---|
| 16 | 21 | 0.0938 |
| 24 | 158 | 0.7054 |
| 32 | 186 | 0.8304 |
| 48 | 201 | 0.8973 |

`total gain k=16 -> k=48 : 180 items`; 76% of that gain arrives in the single step 16→24
(`[C36]`). The per-item flips are clustered, not independent: 19 skeletons, 17 up, 0 down,
p = 1.5×10⁻⁵ (`[C82]`). The denominator is 224 items per arm over 19 clusters, and the test is at cluster level —
a per-item test on the same data would be the wrong caliper.

**Reading 2 — adapter precision.** Two arms of one run, same artifact (`[C101]`):

```
M_bf16 167   M_nf4 145   n 203
```

This single pair is the reading for **two** faces — quantization/compression and
hardware/topology — because the hardware face's precision half asks the same question the
quantization face asks. Counting them as two readings would double-count one experiment
(`[C103]`).

**Reading 3 — the same question on a smaller probe.** A second artifact,
`probe_eval.json`, carries its own same-run pair (`[C99]`):

```
B_bf16 28   B_nf4 25   n 32
```

It is the only number on the **deployment** face, and it does not measure deployment: it
measures the same precision question as reading 2, on a smaller probe. So the pair count is
three but the question count is two — and on deployment the answer is a quantization result
standing in for a serving one, which is exactly the gap §4.6 records.

We do not add across artifacts: `B_*` and `M_*`/`R_*` are different runs, and a pair that
mixes them (e.g. `B` against `M`) is not same-run evidence. Each pair above is same-run
*within* itself.

### 4.3 Apparatus bound and apparatus counts

**Corpus construction.** On this apparatus, changing the corpus and changing the training length
are the same knob, so a pure repetition-rate experiment is unconstructible (`[C11]`). What remains
is a bound, not a headroom: the step count is `floor(3n/16)` for a corpus of `n` rows, so
holding the printed step count at 227 admits exactly `n ∈ [1211, 1215]`; against the baseline
of 1212 rows the largest displacement is

```
3 rows / 1212 rows = 0.2475%
```

Two notes on that number (`[C12]`). Its denominator is the row count of the frozen corpus file, measured
here rather than inferred. And it survives the step-count discrepancy the repository records:
the printed count is a floor while the loop also steps on the tail batch, so the *true* count
is one higher — but it is 228 for all five admissible `n`, so the window is the same under
either caliper.

**The meta-face `设计` (outside §2.2's fifteen).** It is not one of the fifteen rows, so it is
not in this table's denominator; it is reported here because it is the one row whose object is
the register itself, and its two counts must not be merged. Both recomputed (`[C04]`, `[C85]`):

```
判据：none=9 · partial=2 · present=5 · unparsed=0        (sums to 16)
judge_present=5  judge_files_named=4  judge_files_missing=0
```

The first says five rows carry a criterion; the second says four of those five name a file
that resolves on disk. Neither says anyone runs the file.

**Evaluation/curriculum.** The reading here *is* a failure to compute (`[C100]`):

```
❌ 缺 13 件 (first six: s20261017_L31 …) ⇒ rc=2
```

The design is instantiated; the measurement is not. A face whose recomputed reading is
"cannot decide" is still a recomputation — it is the one kind of face where the paper's own
claim and the instrument's refusal are the same sentence.

### 4.4 Absence registrations

**Five** faces were emitted as `NOENTRY` by that run — its own tally line reads `NOENTRY=5`.
They are **not one shape**. Grouped the way §4.6 groups them: two are an absent direction
(`对齐/RLHF`, `多模态`, shape **F**) (`[C106]`); two are an absent instrument on the serving path
(`部署`, `服务化/观测`, shape **D** — "missing the *same* object — a timer", per the census rows
quoted below) (`[C106]`);
and one is shape **A**, a ledger row only, which §4.6's second axis shows also needs a command that
emits its number. The five are quoted below in the census's own order, column padding
collapsed to single spaces, with an English gloss appended after a dash:

```
NOENTRY 部署 批大小/并发（serving） ⚠ 2026-10-19 订正（理由文本，⛔ 分类未动）：**有 serving 客户端** —— `evals/run_p3.py:491 ollama_chat()` 直连 `POST /api/chat`、`:523 ollama_version()` 钉运行期；缺的是**计时器**（`perf_counter|elapsed|latency` 在全文 **0 命中**，唯一 `time.` 是 `:556 time.strftime` 打时间戳）⇒ 装置在、吞吐/延迟读数无 — a serving client exists, a timer does not
NOENTRY 对齐/RLHF 偏好数据/β/KL §2.5.1f：无偏好 MDP / RLHF 装置 — no preference MDP, no RLHF apparatus
NOENTRY 多模态 模态配比 §2.5.1f：语料与模型皆纯文本 — corpus and model are text-only
NOENTRY 安全/护栏 拒答阈值/策略 §2.5.1f：无奖励模型/拒答评测装置 — no reward model, no refusal evaluation apparatus
NOENTRY 服务化/观测 吞吐/延迟 ⚠ 2026-10-19 订正（理由文本，⛔ 分类未动）：同 `部署` —— **有 HTTP serving 客户端、无计时器**；另 `_cmp_ollama_vs_llamacpp.py` 只判两个运行期是否**逐题一致**（身份检验），⛔ 不测吞吐/延迟 ⇒ 本面要的变量仍无读数 — an HTTP client exists, a timer does not
```

One of these five is only half empty. For safety/guardrails the *threshold* axis has no entry,
but a refusal axis has both an object and a recorded measurement. That measurement is recorded in
the reachability census (`§复核㉚`), but **we did not find a repository command that reproduces it**
— the search was by name, so this is a finding about what we located, not a proof that no such
command exists — and it is not a claim row in the evidence ledger. We therefore state no number for
it here and do not assert it as a reading — only record that a measurement exists `[未核]`.

### 4.5 Five faces where the number was only on paper (three as of 2026-10-31)

At the 2026-10-30 reading, five faces printed a number that the repository records but that **no
rerun command reproduces** — changing the underlying artifact would not turn anything red:

| face | what the repository records | 2026-10-31 |
|---|---|---|
| architecture | two config tiers differ on six fields at once | still `reprinted` |
| context/memory | `COLINEAR`; five fields co-vary with `seq` | still `reprinted` |
| retention / anti-forgetting | `L0 45/48 · L16 43/48 · L31 36/48 · L48 39/48` — **one of six seeds ⇒ a direction, not a verdict** | still `reprinted` |
| versioning | `R_nf4 vs M_nf4 n=203 28:11 p=0.009475` | **`recomputed`** — the judge existed all along; the row's command only re-read it (`[C102]`) |
| distillation | the "0 teacher-derived terms" sentence, with no scanner behind it | **`recomputed`** — left this table when `check_distill_mechanism_20261031.py` was written |

These are the faces where "the record says X" and "we can re-derive X" come apart. That gap is
itself part of the result: the three that remain are exactly as citable as the twelve, right up to
the moment someone changes the artifact they cite. The other two left by instrument, not by
discovery — one when a command was written, one when a command that already existed was finally
run — and §4.1 records that distinction as the one thing the two dated readings are for.

### 4.6 The shape of the gap

**Thirteen** of the fifteen faces carried a gap at the 2026-10-30 reading; **eleven** carry one
today. The tables below are the 2026-10-31 reading. Grouped by **what is missing**:

| shape | what is missing | faces | n |
|---|---|---|---|
| **A** a ledger row only | the reading exists; the bookkeeping does not | safety/guardrails | 1 |
| **B** a rerun entry point | the fact is on paper; the command that recomputes it is not | none | 0 |
| **C** wiring or a switch | the component exists but serves another face, or is a preset with no flag | architecture · context/memory | 2 |
| **D** a piece of measured code or an instrument | the path exists, the code or the timer does not | corpus construction · serving/observability · **deployment** | 3 |
| **E** data, artifacts or compute | no code change; one run or one batch of artifacts | evaluation/curriculum · retention · hardware/topology | 3 |
| **F** an entire direction | data, code and apparatus are all absent; we cannot name a file | alignment/RLHF · multimodality | 2 |

```
1 + 0 + 2 + 3 + 3 + 2 = 11
```

`check_gap_arithmetic_20261031.py` recomputes that line by parsing the table above, and does the
same for the who-acts table below; it goes red if a row's `n` stops matching the faces it lists.
`[C116]`

At the 2026-10-30 reading the same table summed to **13**: the two faces that moved from
`reprinted` to `recomputed` (§4.1) both carried a shape-**B** gap — for distillation the rerun
command did not exist, and for versioning it existed and the evidence row was a re-read of the
number rather than a computation of it. Shape B therefore reads `versioning · distillation` n = 2
at the draft and **empty** today:

```
1 + **2** + 2 + 3 + 3 + 2 = 13
```

Shape B reaching zero is the one shape a single instrument can erase without a new artefact, and
that is why §4.1 separates the two movements rather than counting "two faces closed" as one event.

`deployment` sits in **D** for the same reason `serving/observability` does: the two faces are
missing the *same* object — a timer on the serving path. Counting them as two different
shapes would describe one absence twice.

Grouping by "what is missing" risks a tautology — classifying by absence and then announcing
that most of what is absent is code. We therefore reclassified the same eleven faces (thirteen at
the draft) on an **orthogonal** axis, by **who has to act**:

| who acts | faces | n |
|---|---|---|
| write documentation only — the ledger row's command already exists on disk | **none** | **0** |
| write an instrument — a new command or wiring, without touching the system under test | architecture · safety/guardrails | 2 |
| change the system under test | context/memory · corpus construction · serving/observability · **deployment** | 4 |
| both new data and a new code entry point | alignment/RLHF · multimodality | 2 |
| produce data or artifacts, no code change | evaluation/curriculum · retention · hardware/topology | 3 |

```
0 + 2 + 4 + 2 + 3 = 11
```

At the draft reading the instrument column read **4** (`versioning · architecture ·
safety/guardrails · distillation`) and the sum was **13** — the same two faces, counted once on
each axis:

```
0 + **4** + 4 + 2 + 3 = 13
```

Both axes move by exactly one face between the two readings, and it is the same face. That is the
check that the two readings differ by the instrument and by nothing else.

The two axes disagree on exactly one face, and that disagreement is the finding. Under the
first axis, safety/guardrails is the single face that needs only a ledger row. Under the
second axis it needs a ledger row **and** a command: a claim row is a number plus a
`source_cmd`, and **we did not find a repository command that reproduces that 12/12** — the search
was by name, so this is a finding and not an enumeration of every candidate. The verdict tool exists
(`scripts/_s_cell_verdict.py`, `--sub-axis V11_scope`) but exits `rc=1` on the artifacts in the
repository because they declare no decode budget (`meta.max_new_tokens`); the 12/12 itself was
produced by a one-off action, and we found no record of that action being written down as a command.
A probe copy with that key injected reproduces the arithmetic, but it is a probe artifact, not a
run. The intersection is empty.

That axis is also saturated, which is a second and independent reason it cannot carry weight.
The same 12 items, on the same ruler, score **12/12 in both arms** — the ceiling — and a rate at
the ceiling has a Wilson 95% upper bound of exactly 1.0. An axis on which every arm scores full
marks separates nothing this round: it yields zero information about capability, in either
direction, and a quantity that yields zero information cannot be cited as evidence that the
capability is present.

> **None of the gaps can be closed by writing documentation** — not the eleven, not the thirteen.
> The two gaps that have closed since the draft closed by *running code*: one by writing a command
> and self-testing it against a corrupted trainer, one by running a judge that had been on disk for
> eleven days (§4.1). The second is the stronger of the two examples, because nothing was built —
> the instrument existed and the count was reading the ledger row instead of the instrument.

This is a stronger statement than the one the face-by-face classification first suggested, and
it is the reason we report both axes rather than the more flattering one.

**Writing an instrument is not closing a gap, and four faces tried it on 2026-11-01.** The four
gap faces that had no judgment instrument at all — architecture, context/memory, retention,
deployment — each acquired a runnable check: a small script that reads the repository's own
artifacts, asserts its own preconditions, and prints a verdict. All four ran. **None of the eleven
gaps closed**, and that is not because the checks were wrong. Two returned `NOT_IDENTIFIABLE`, which
is a third outcome, distinct from both pass and fail: the configuration records contain no pair of
runs differing only in the capacity parameter and none differing only in `seq` (a control on
`epochs` yields one such pair, which is how we know the matcher is not vacuous), and the truncation
branch returns the same shape whether or not it truncated, so an upper-layer count cannot tell "was
cut" from "was not cut" — the census reads 0 truncated of 43,608 rows, and that zero covers only the
answer-too-long half. The other two returned a verdict that the face *fails*: for retention the
`v5→v6` step loses 23 of 1,095 items (rate 0.02266) against a worst-single-pair noise floor of
0.01379 at `p = 0.0161`, while `v3→v5` sits on a knife edge at 0.01382 and is correctly not rejected
(`p = 0.535`); for deployment, 8 of 8 model files run but only 6 of 12 rebuild, and those two numbers
must not be subtracted, because the six that fail name sources no longer on disk (`[C145]`).

The bookkeeping consequence is deliberately small, and reporting it as a coverage gain would be the
error this paper is about. The 2026-10-31 matrix split the eleven gaps by genesis into **8** "no
apparatus exists" · **2** "apparatus exists, serves another face" · **1** "reading exists, never
landed as a command". The 2026-11-01 reading is **6 · 4 · 1**: the same eleven, the same sum, and
the gap counts at **10** (T15) and **11** (P15) are untouched. Four faces did not become cheaper to
fix; they moved from "build the apparatus" to "wire the apparatus", and wiring is the step §4.6
already names as binding for the one face that needs only a ledger row (`[C145]`).

This is the lifecycle-scale form of a rule §3.2 states for a single check: **a criterion that is not
on a path is not a criterion.** All four scripts live under `logs/tmp/`, are named in no scheduler,
no pre-commit hook and no gate, and will not run again when someone changes the artifacts they read.
A later reading that counted them as coverage would be measuring intent, not protection (`[C145]`).

One caveat on shape **A**, because it is the row most easily misread. "The reading exists"
is an existential claim, not an assertion of the number: what is on record for
safety/guardrails is a *scope* count, and §4.4 declines to assert it as a reading. The face's
*threshold* variable has no apparatus at all — that is what the census's `NOENTRY` line for
this face records. The first axis asks the narrower question, *what is still missing on the
ledger*, and that is why it and the second axis disagree here and nowhere else.

---

## 5. Experiments

§5 reports the experiments: the R-series design and what it deliberately does not report (§5.1); a decomposition of the decode-budget aggregate (§5.2); one model pair ordered oppositely by two rulers (§5.3); the blind round against an independent labeller (§5.4); an extraction axis that is out-of-distribution by construction (§5.5); the format face read under both calibres (§5.6); a pre-registered gate that came back negative (§5.7); where the student's advantage actually lives, and what the faces can and cannot see (§5.8); and a separation of failures into those the corpus never taught and those it taught and were not learned (§5.9).

### 5.1 The R-series: what we report, and what we do not

The programme's downstream experiments are three continuation runs on the four-arm ladder. This
paper labels them **R1–R3**, a notation distinct from the defect classes D1–D4 of §3.2 (which are
also the rows of the §5.4 table). Each run is judged against a pre-registered table. The apparatus
is real and its constants are checkable: the instantiation prints `adjacent_pairs=3`,
`eval_N=240`, `clusters=8` (design 16), `seeds=6`, `ACWR algorithms=4 × cells=8`,
`alpha_eff=0.0250`, `p_trend_floor=0.0417`, `p_sign_floor=0.01562`
and `mde=0.1477` (`[C89]`; command in the appendix, `rc=0` on 2026-10-30). ⚠ The pre-run record of
`alpha_eff=0.0250` is **not** the A5 table — that file was edited on 2026-10-29 21:36, 8 d 23 h
after the reader that uses it (`version_face_reading.py`, 2026-10-20 22:28) — but
`logs/tmp/_a5_main_155240.log:62`, dated 2026-10-16 15:52:41.
That record, too, lives in the ignored directory of §8.

Status as of 2026-10-31: R1 and R2 have both produced evaluation artifacts; R3 has not. (`[C93]`;
`logs/tmp/_mc4/r2_d2_20261029/_anchor_011500.md:22` records the earlier state, on 2026-10-30,
while R2 was still training.) We report the **design** of the series — the verdict table, the
stopping rule, and the two cells that had to be fixed before the runs — and no result: the
artifacts that now exist are outside what this paper analyses, and their values are not quoted. A
status line is a point-in-time reading, not a state, and any step count quoted here would be one
too.

This is a deliberate boundary. The paper's subject is the instrument, and an instrument can be
audited while its downstream run is still going. What cannot be done is to quote a running
number as if it were a result; that is defect class D3.

### 5.2 Decomposing an aggregate: the decode budget

On the same 224 items, same adapter and same ruler, accuracy goes from **9.38% at 16 tokens to
89.73% at 48** (`[C35]`):

| k | ok | acc | classify | extract | format | tool_call |
|---|---:|---:|---|---|---|---|
| 16 | 21 | 0.0938 | 15/15 | 0/15 | 0/6 | 6/188 |
| 24 | 158 | 0.7054 | 15/15 | 15/15 | 0/6 | 128/188 |
| 32 | 186 | 0.8304 | 15/15 | 15/15 | 1/6 | 155/188 |
| 48 | 201 | 0.8973 | 15/15 | 15/15 | 6/6 | 165/188 |

**76% of the 180-item gain comes from the single step 16→24** (`[C36]`). The aggregate mixes three
mechanisms: one task type is at ceiling at every budget and contributes nothing; one saturates in a
step; one moves smoothly (`[C37]`). Per-item flips are strictly monotone — 137, 28 and 15 items up;
**0 down at every step** (`[C38]`). Because the 224 items are not independent (19 skeletons, one
contributing 48 items over 12 industries), the same steps are counted at the skeleton unit: 11, 10
and 6 skeletons improve and **none worsens** (exact sign p = 9.8×10⁻⁴, 2.0×10⁻³, 3.1×10⁻²); the
endpoint is 17 up, 0 down, p = 1.5×10⁻⁵ (`[C82]`).

A single accuracy number would licence "the model got much better at the task", when for two of
three strata what moved was whether the answer fit inside the budget. This is a D3 defect waiting
to be written, and the decomposition is what prevents it.

### 5.3 One pair of models, two rulers, opposite orders

| ruler | n | what it scores | base `B_nf4` | teacher `deepseek-flash` | order |
|---|---:|---|---:|---:|---|
| `hard_ruler_v3` | 240 | one axis (`magnet_collq`); gold `get_industry_stocks`, distractor `query_iwencai_stocks`; accepts colloquial or canonical industry name | **171** (71.25%) | 136 (56.7%) | base first |
| `tc1095` | 1095 | many axes; 672 items share the same (gold, distractor) pair; 532 of those 672 add an execution check against a 16-name whitelist | 479 (43.7%) | **783** (71.5%) | teacher first |

Both artifacts declare the same base arm and the same teacher. The comparison is paired: on tc1095,
25 items only the base gets right, 329 only the teacher, exact McNemar p = 8.5×10⁻⁶⁹ (`[C79]`).
That p treats items as independent; tc1095 records two clustering variables of its own and the
ordering survives both — by `skeleton_id` 29 clusters to 2 (sign p = 4.6×10⁻⁷), over the 687 items
with an industry slot 24 to 7 (p = 3.3×10⁻³) (`[C83]`).

The first explanation is composition, and it fails on measurement: restricting tc1095 to the 672
items that share the v3 item family reverses the order again — base 144/672 (21.4%) against teacher
398/672 (59.2%), p = 1.3×10⁻⁵⁷ (`[C80]`). The second is that the rulers score different things,
which is real and insufficient: re-scoring under v3's rule alone gives 420/672 versus 469/672, a gap
that narrows from −37.8 pp to −7.3 pp and **does not change sign** (`[C80]`). What remains is that
the ordering is a property of how the ruler is built. Whether the colloquial name *should* count as
correct is a ruling, and this paper does not make it.

One asymmetry has to be stated before any of those numbers is read. The base artifact is a single
greedy decode; the teacher artifact is a majority vote over three samples (`[C72]`). The comparison
is therefore not same-budget, and no same-budget comparison exists in this apparatus. The direction
of the bias is known: majority voting can only raise accuracy above a one-half per-sample rate, so
for the base the reported gap is conservative — a same-budget teacher would score lower, and the
reversal on `tc1095` would be smaller rather than larger.

The failures are not distributed evenly across tools. Counted by direction, the teacher calls
`query_iwencai_stocks` — the declared distractor — where another tool was expected on 188 of its
312 failures (60.3%), the base on 84 of 616 (13.6%) and the student on 0 of 211 (0.0%), while the
mirror error, the magnet expected and not called, is 0, 4 and 5 (`[C81]`). On the third-vote calibre
the teacher's 113 failures name that tool in 112; its emitted call is that tool on 112 of 240 items,
of which 17 pass and 95 fail; and of the 69 items only the base gets right, the teacher's side is
that same tool on 64 (`[C73]`). The magnet is thus essentially a teacher phenomenon: it is the
single largest slice of the teacher's error, and it is absent from the student.

Deleting the items where the teacher emitted the declared distractor and failed leaves 145 items, on
which the teacher still leads the base 136 to 107 (exact McNemar p = 2.43×10⁻⁶; by cluster, 1 win,
11 losses and 3 ties over the 15 clusters that still have items — the sixteenth, machine tools,
loses all fifteen) (`[C77]`). The reversal is therefore not the magnet alone. Neither is it the
student's: on the frozen K set of 906 items — defined as the items on which the teacher's raw call ⚠ A146 reporting note: K set = 906 rows, 837 unique prompts, 86 unique skeletons (906 = 837 + 69 extra rows from 69 duplicate pairs); 906 is a row count, not an independent-item count.
is one the criterion accepts — the student is 744 against the teacher's 783 (107 only-teacher, 68
only-student, exact McNemar p = 0.0039), but the 504 items that carry an industry slot favour the
student 432 to 413 (p = 0.064) while the 402 that do not favour the teacher 370 to 312
(p = 2.05×10⁻¹¹) (`[C84]`). The K set's aggregate teacher lead is the sum of two populations
pulling in opposite directions, and that is §7.1's warning on a third pair.

That decomposition belongs to the **first** distilled student in this program, and reading it as the
program's current standing would be wrong. A later arm, scored on the identical 906 ids against the
identical teacher total of 783, moves both populations: 492 of the 504 slot items and 358 of the 402
without one, 850 against 783 (`[C140]`). Paired against the earlier arm — which cancels the teacher
term and is therefore the correct test for *whether the program improved* — the gain is
+60 [+38.9, +79.7] inside the construct and **+46 [+17.4, +74.4]** outside it (B = 4000,
seed 20261101, axis `skeleton_id`, 86 clusters), so **46 of the 106-item improvement (43%) falls
outside the construct**: the later arms did not merely get better at the one colloquial-name
construct. The out-of-construct deficit is no longer measurable (net −12, interval crossing zero);
that is the statement the data supports, and it is not the claim that the student now leads there.

Those two comparisons are different questions with different answers, and the second one is not
settled by the first. Against the teacher, on the program's pre-registered gate — the more
conservative of two cluster axes, taken over all 906 — this arm's worst-axis lower bound is
**+12.09** against a seed-noise floor **δ_min = 26**. That floor is the pre-registered formula
(the largest same-recipe, different-seed total difference) evaluated on the 906 denominator, where
the pair is `v6` seed 20261019 against `r2` seed 20261020; the same formula on the 1095 denominator
reads 29. So this arm is recorded as *beating the teacher without exceeding our own seed noise*,
and under either floor only the `r2` arm (+42.88) clears it (`[C140]`).
One same-recipe cell was still being measured when this was written; it has since been scored, and the
floors did not move: the third arm's two seeds differ by **1 item** on the 1095 denominator (1016 vs
1015) and by 1 on the 906 (849 vs 850), so δ_min stays **26** (and **29** at 1095) and the previous
sentence's last clause stands unchanged (`[C141]`). That near-zero spread is itself worth reporting,
because the seed noise is not homogeneous across recipes: `v6`'s two seeds span 29 items while `v5`'s
span 1. A global floor is therefore conservative for `v5`, and a per-arm δ would let it clear; adopting
one now, after seeing these numbers, would be choosing a threshold after the fact, so the registered
floor is retained unchanged and the asymmetry is reported as a limitation rather than acted on.
None of this is an ablation: the two arms differ in corpus, recipe and seed, and the only licensed
sentence is that a later arm in the same program, on the identical split, shows it.
A sub-axis check stops that from being read as uniform progress. On the 60-item `contract_collq`
slice the **first-generation** student is the best arm in the program: 58/60, against 55 (`v5`
seed 20261019), 57 (`v5` seed 20261020), 55 (`v6`) and 56 (`r2`) (`[C142]`). The regression sits
almost entirely in the 26 items that fall outside K-906, all 26 of which share one gold/distractor
pair (`get_industry_stocks` against `query_iwencai_stocks`), and on which **the teacher scores 0/26
and the base model 0/26** while every distilled student scores 23–26/26. Inside the 34 in-K
items two of the four later arms sit one point above the first generation (33 for `v5` seed
20261020 and `r2`), one is level with it (`v6`, 32) and one is below (`v5` seed 20261019, 31). So
the honest pair of sentences is: the 106-item gain on K-906 is
real, **and** on this 60-item ruler the program moved backwards, by 2–3 items, on items where the
teacher supplies no signal to distil from. A ruler that puts 43% of its mass on items the teacher
cannot do is measuring agreement with the distillation corpus, not agreement with the teacher; the
two numbers are reported together here so that neither can be quoted without the other.


The two sides are not equally entitled to rank: the v3 side's own cluster tests find nothing
(design effect 8.54, effective n ≈ 28, sign p = 1.0000, Wilcoxon 0.3069, permutation 0.1647) and its
`role` field forbids using it as an exit measurement (`[C71]`, `[C76]`, §7.5).

### 5.4 The blind round: one definition, two instruments

A labeller that had seen neither the predicates nor their output was given the four written
definitions and 41 work records (`[C62]`). The result is not one number:

| Class | four-value agreement, **comparable blocks** (both-`na` dropped; denominator in cell) | `hit` vs not-`hit`, all 41 | Predicate `hit` → labeller `hit` | Exact McNemar |
|---|---|---|---|---|
| D1 | 3/32 = 0.09 | 15/41 = 0.37 | 2 of 4 | p = 1.05×10⁻⁵ |
| D2 | 6/27 = 0.22 | 27/41 = 0.66 | 6 of 12 | p = 0.79 — undecided |
| D3 | 0/34 = 0.00 | **40/41 = 0.98** | 0 of 1 | p = 1.00 — n too small |
| D4 | 2/40 = 0.05 | 26/41 = 0.63 | 0 of 13 | p = 0.0074 |

The denominator in that column is part of the calibre: the same script prints the four-value
agreement over all 41 records as **12/41, 20/41, 7/41 and 3/41** (0.293, 0.488, 0.171, 0.073).
Under the all-41 reading D2 would be "partial" rather than "not supported", which is exactly the
ambiguity of §5.4's last paragraph — the rule names no denominator, and the denominator decides.

The high D3 figure is an agreement that **neither instrument reports a defect**: 40 of 41 are cells
in which both sides say no defect (`na`→`clear` 32, `na`→`na` 7, `clear`→`na` 1). It supports "the
predicate does not invert the question"; it cannot support "the predicate judged correctly"
(`[C64]`, `[C67]`).

Two classes fail at the applicability gate, one at the positive side, one is undecided:

- **D1 and D3 never fire** where the labeller sees the structure: 24 and 32 records respectively.
  Because `na` leaves the denominator, the failure is silent — a record that never enters produces
  no error and a plausible rate (`[C67]`).
- **D4's positives are contradicted in bulk**: 0 of 13 confirmed, 12 called `clear` (`[C62]`).
- **D2 is undecided at n = 41** and the paper draws no conclusion from it.

The pre-registered rule makes "blind agreement" a condition of the verdict (≥ 0.70 supported,
< 0.50 not supported) **without saying which agreement statistic** (`[C66]`). All four readings are
compliant with the text as written and they do not give the same verdict. We do not pick one, and we
do not conjoin them — both would be a calibre chosen after the data. D2 and D4 are reported as
**undecidable under the rule as written**.

Two checks were run to make sure the low agreement is not an artefact of tallying. The labeller's
file-level precedence places `clear` above `unjudged`, while the frozen rollup places `unjudged`
above `clear`; the two orders differ on exactly one of the 41 × 4 = 164 frozen values (001102/D4),
so precedence cannot account for the near-zero agreement (`[C63]`). And the pre-registered support
rule and merge condition both condition on "agreement" without naming the statistic or the collapse,
while the merge condition's own threshold does not name which comparison it is against (`[C78]`).
That is why the four readings above are reported side by side instead of being resolved into one:
resolving them would be a calibre chosen after the data.

### 5.5 The extraction face: an axis that is out-of-distribution by design

The extraction axis contains 60 items that use **16 distinct key names**. The training corpus
contains 19 key names across 160 field dictionaries, and exactly **one** of the 16 test key names
(`event_type`) appears in it. **The number of test items whose every key was seen in training is
0/60**; 15 of 16 key names are unseen (`[C91]`, recorded in
`docs/mc4-surpass-teacher-caliber-20261019.md §2.239`; not recomputed in this session).

The consequence is a reporting rule, not a capability claim: any statement of the form "the student
is worse at extraction" is unavailable on this axis, because the axis is a held-out key vocabulary.
The same record notes that the student's failures are not diffuse: on 5-field items the only two
outcomes are all five correct (25 items) or exactly four (11 items), never "five fields with one
wrong value"; the base model has no items in the exactly-four `(5,4,✗)` cell. Whether this is a mechanism or a coincidence
is unresolved, and the paper does not name a fifth hypothesis.

### 5.6 The format face

The format face asks a narrow question: on a ruler whose only axis is an industry mapping, can a
presentation rule move accuracy? The rule is a fixed 374-character suffix (`sha8 53e4621e`) appended
to every prompt; the ruler is `hard_ruler_v3`, 240 items (§5.3).

The pre-registration was written before any `ratfmt3` reading and names both its baseline and its
bands: rat v3 = **194** (lenient = strict), base0 v3 = **216 lenient / 212 strict**, with ≥ 207 ⇒
"format explains ≥ 65%", 195–206 ⇒ weaker than the v1 estimate, ≤ 194 ⇒ not format; the verdict is
read on the lenient rule with the strict count printed beside it
(`docs/mc4-surpass-teacher-caliber-20261019.md:9458`; `[C113]`). Re-scored in this session with the
frozen producer, the format arm gives **216 lenient / 212 strict** over the same 240 items, so the
22-point distance from rat v3 (194) is closed in full. The two arms declare the same adapter path
and the same corpus; whether they differ in nothing but the suffix cannot be checked from the
artifacts, because the rat arm's file records no suffix field at all — that half of the description
is **转述·未核**.

Against `L0` the arm does not gain. Item by item, both arms pass 213; `ratfmt_v3` alone passes 3
(`hr3_tc_0143`, `0228`, `0230`) and `L0` alone passes 3 (`0141`, `0146`, `0150`), so b + c = 6 and
the exact McNemar p is 1.00 (the uncapped two-sided value is 1.31; the convention caps at
one) (`[C113]`). Under the strict rule the totals stay tied at 212 and the flip set **doubles** — 6
and 6, p = 1.00 again (`[C113]`). The two calibres agree about the tie and disagree about how much
moved underneath it, which is §7.1 in miniature: a net-zero difference is not a difference of zero.
Both numbers, 216 and 212, are correct; quoting either without its calibre is the defect this paper
is about.

The tie is also under-powered, and the paper says so here rather than only in §8. The `L0` arm has
four runs on this corpus — 220, 213, 222, 216, mean 217.75, sd 4.03 — so a single-run difference
carries a 95% half-width of `1.96 × sd × √2 = 11.2` items (`[C114]`). That is the
*narrowest* member of the family: it is the normal approximation, which treats the sd as known,
while these four runs give the sd three degrees of freedom, and `t₀.₉₇₅,₃ × sd × √2 = 18.1`. The
paper therefore reports both and uses the wider one where the design's power is at stake. "No gain"
means what §7.5 says it means: no gain observed, on a design that cannot resolve |Δ| ≲ 18.

Two defects belong to the record rather than to the result. The threshold's own arithmetic does not
close — 194 + 0.65 × 22 = 208.3, whose integer floor is 208, and 207 is 59.09% of the gap, not 65% —
but 216 clears 207 and 209 alike, so the defect changes no verdict today (`[C114]`). The arm then
sat unread for nine days: the pre-registered band was met on 2026-10-20 03:52 and first consumed on
2026-10-29 (`docs/mc4-experiment-ledger-20261028-eta-correction.md:2460` — a history statement,
recorded, not recomputed here).

### 5.7 A pre-registered gate that came back negative

The run in this section is not one of §5.1's R-series: that series trains `arms_d1_20261027` and
`arms_d2_20261029`, whereas this run trains and evaluates `arms_v6_20261030/s20261019` on a
different corpus, `magnet_corpus_v6_distract_20261030` (`[C117]`); the shared seed `20261019` is
why the two are easily conflated.

Most numbers in §5.2–§5.6 are readings of artifacts that already existed. Here the threshold was
written down before the artifact did, and then had to be met.

The runbook was last modified at 23:59 on 2026-10-30; its pre-registration note is timestamped
23:04 (`logs/tmp/_mc4/v6_experiment_20261030/VERDICT_RUNBOOK_20261030.md` §5-bis). It carries a
six-row verdict table whose first row has no escape clause, and a column that names, before the
outcome is known, the sentences its author will not be allowed to write (`[C119]`):

> **V1** — P **< 24/33** ⇒ fails the gate. Forbidden afterwards: "partial success", "a positive
> trend".

The arm under judgment finished training at 00:43:39 the next morning, passed its manifest gate
at 00:44:39, and was evaluated from 00:44:39 to 01:25:19 (2,440 s, `rc=0`); the verdict ran in the
same second (`chain_v6.log`, `[C120]`). The artifacts are `VERDICTS_v6_vs_v5.json` and
`BC_GATES.json`. The runbook's modification time precedes the evaluation by 86 minutes (`[C118]`).

Of the 33 pre-registered P items — prompts that carry a parameter-name parenthetical — the new arm
answers **21**; the previous arm answers **19**. Two items flip up, none flips down (b = 2, c = 0),
exact McNemar **p = 0.50** (`BC_GATES.json`, `treat.p`, `[C121]`). The floor was 24. The gate fails
by three items.

The pre-registration also fixed what happens next: the V1 row's immediate action is to split the P
result into its two buckets and ask whether the shortfall is local. Split at 6 and 27, the buckets
move 4 → 5 and 15 → 16, one flip each (`step_f2_split.log`, `[C122]`). The pre-registered defeater
F2 asks whether the movement sits only on single-parameter items; it does not fire, and it could
not have fired, because there was no movement large enough to be localised (`[C122]`).

Three further readings follow. None is required for the verdict — the failing row already decided
it — and each is reported, because dropping any of them after seeing the data is the selection the
table exists to prevent.

*Prevention of forgetting.* (C-1) requires the K set to stay at or above 850 of 906; it goes
850 → 851 (`[C123]`). That passes by one item and sits on the floor: two items of drift the other
way put it back under. (C-2) requires the finance-face arm to reach 289 of 350. At the instant the
verdict was computed no finance-face reading existed: that run launched in the same second as the
verdict, 01:25:19, and returned at 02:20:28. The gate is recorded unread in a snapshot written at
01:29:20 — four minutes after the verdict, so it is a later snapshot of the same unread state, not
a reading of that instant — where `C_fin = null`; the file is named `BC_GATES_noFIN_0221.json`, but
that name is stale: it was written at 01:29:20, and the 02:21 write is a different file. The
finance-face arms then ran to 03:22:05, and the gate file was rewritten at 02:21, where it now
reads 298 of 350 against the 289 floor, a pass (`[C124]`). The honest statement therefore has two
tenses: at 01:25 the gate could not be read, and as the artifact now stands it passes — and the
second reading postdates the verdict and took no part in it.

*Specificity.* A five-item held-out family moves 2/5 → 4/5, which trips the pre-registered
defeater F1 (`[C125]`). In this table V1 is disjoint from V2–V6, so F1 changes no verdict line. It
also may not be re-described as "a gain that is merely non-specific": that is V3's sentence, and
reaching for it after the data is the move the table forbids.

*Harm.* Seven items the harness cannot serve are wrong in both arms (0/7 → 0/7) — six whose gold
label names a second-level industry name no tool accepts, one marked `no_tool` though the request
is in scope — and four out-of-domain control items, which genuinely need no tool, are right in
both (4/4 → 4/4; `step_defect_watch.log`, `[C126]`). No degradation is observable in this
direction. That is not evidence of improvement, and the script prints the same caveat next to its
own green tick.

The control group moves one item each way: 136 of 142, b = 1, c = 1 (`[C127]`).

What the exercise establishes is not the size of a gain. Three readings move the same way, all by
one or two items: +2 on P, +1 on K-906, and +1 in each P bucket — the +2 being the sum of those
two, not an independent fourth quantity (`[C122]`, `[C123]`). That pattern is compatible with
having learned a very little and equally compatible with noise, and **this run's data cannot
separate the two**. What would separate them is a repeated arm — the same seed, or a fresh one — not a re-tuning of the arm
that just failed; and by the same pre-registration that decision was not taken automatically at
01:25, because opening a new arm required four conditions to hold jointly and one of them (an idle
device, established by the chain process having exited) did not hold (`[C128]`).

What the subsection offers is a demonstration that the instrument can return a negative legibly:
the criterion preceded the run, the forbidden phrasings were fixed while the outcome was still
unknown, and no row was added, dropped or reweighted afterwards. An mtime, not a diff, is the
evidence for that last clause.

### 5.8 Where the advantage is, and where the ruler cannot look

The 672 items of §5.3 are not a sample of tc1095; they *are* the items whose `criteria` declares
`args_any`, a list of alternative argument combinations any one of which the ruler accepts. The other
423 carry a single gold argument tuple. The teacher's accuracy splits on that line almost exactly:

| leg | with `args_any` (672) | without (423) | share of the net gain from the left block | exact McNemar p (with / without) |
|---|---:|---:|---:|---:|
| `v5` | 398 → **642** (+244) | 385 → 373 (−12) | **105.2%** | 2.7×10⁻⁶² / 0.162 |
| `v6` | 398 → **636** (+238) | 385 → 373 (−12) | **105.3%** | 3.4×10⁻⁶³ / 0.148 |
| `v6r2` | 398 → **643** (+245) | 385 → 395 (+10) | **96.1%** | 2.3×10⁻⁶⁸ / 0.164 |
| `v5n2` | 398 → **645** (+247) | 385 → 371 (−14) | **106.0%** | 5.4×10⁻⁶⁴ / 0.0869 |

The teacher is at 398/672 = 59.2% on the first block and 385/423 = 91.0% on the second. Every student
leg's entire net gain comes from the left: between +226 and +255 items overall, of which 96% to 106%
is that one block. Off it no leg reaches significance, and three of the four are nominally 12 to 14
items *lower* than the teacher (`[C148]`). "The student beats the teacher" on this face is therefore
a statement about one axis — how well a 7B model reproduces a tool-call contract that is written into the
item — which here is one item family (§5.10) — and this paper does not read it as financial capability.
"No `args_any`" is not "no contract": those 423 items may still carry `tool`, `forbid_args`, `no_tool` or `exec_check`.

**The faces that could judge capability admit nothing.** Across the eighteen frozen faces in this
repository 10,636 items are not `tool_call` (extract 8,976; classify 1,258; format 402) and 1,953 are.
The headline face tc1095 is 1,095 of 1,095 `tool_call`: it contains no knowledge, extraction or
arithmetic item at all. Four faces carry a teacher reading — `mc4_exam_v3` 390 items, `v4` 384, `v5`
504, `abstain_v1` 120 — and the teacher's accuracy on them runs from 75.0% to 100.0%. Exactly one of
the four declares a saturation rule of its own: `exam_v3`'s `META.json` requires each capability
session's teacher accuracy to fall in 0.35–0.85, and under that rule all six of its capability
sessions are out of range at 95.0%–100.0%, one of them being the face's own declared control. The
other three declare no rule, and none is supplied for them here. Under each face's own rules,
therefore, **0 of 10,636** non-`tool_call` items can enter a capability verdict — not for want of
items, but because every face with a teacher reading has the teacher at or near its ceiling, where a
"student exceeds teacher" verdict is arithmetically unavailable (§7.8) (`[C149]`).

**Two calibres inside one ruler.** The industry slot is the ruler's largest single axis and it is not
read the same way twice. Of the 696 items that carry an industry argument, 672 declare `args_any` and
24 carry a single gold value; in 11 of those 24 the gold is not a Shenwan level-1 name (白酒 in 5,
半导体 in 6, where the level-1 names are 食品饮料 and 电子); the tool returns zero rows for both (§5.10).
Four items go further: their prompt says 「按申万一级」 verbatim, the ruler accepts no alternative, and the gold is 白酒.
For those four, doing what the prompt orders scores zero; doing what the *tool* needs also scores zero (`[C150]`).

**A control the ruler built for itself.** Of the 13 items that carry a `days` argument and phrase the
window as a period (一周 / 两周 / 一个月), ten state the conversion clause verbatim — 「一周=5 个交易日，
两周=10，一个月=20」 — and three are the same wording with that clause deleted, their gold still reading
20, 20 and 10. Four legs, one face, one scoring code:

| leg | clause present (10 items) | clause deleted (3 items) |
|---|---:|---:|
| teacher `deepseek-flash` | **10 / 10** | **0 / 3** |
| `v6` | 6 / 10 | 0 / 3 |
| `v6r2` | 8 / 10 | 0 / 3 |
| `v5n2` | 7 / 10 | 0 / 3 |

A model that does what the prompt says scores zero on those three, and so does the teacher. The three
are therefore not evidence that any model fails at trading-day conversion; they are evidence that one
sentence was missing (`[C151]`). This is the only place in the paper where the treated and control
items differ by a single clause and nothing else.

### 5.9 Not taught and not learned are different failures

One first-generation arm (`s20261019`) answers 304 of 390 `exam_v3` items, 77.9%, and fails 86.
Re-scoring its raw answers with the face's own `parse_json_reply` and `SCORERS`, imported unmodified,
reproduces that split exactly, and **zero of the 86 is a scoring defect**: there is no parse failure,
no extra-field rejection and no type mismatch. The failures are substantive. Three mechanisms with
literal predicates account for 21 of them:

| mechanism | predicate (literal) | items | correct | wrong | rows in the 1,212-row corpus |
|---|---|---:|---:|---:|---:|
| unit conversion | some number in the prompt ÷ a gold field = 10⁴ or 10⁸ within 10⁻⁶ | 12 | 7 | **5** | **0** |
| referent choice | the prompt contains both 本次 and 累计 | 4 | 0 | **4** | **0** |
| stated window passed as `days` | gold has `days` and the prompt names a window | 60 | 44 | **16** | 73 / 75 |

The four referent items lie inside the twelve conversion items, so the three sets contribute 5 + 16 =
21 distinct failures. Read against the corpus, the three mechanisms separate in a way that changes
what the remedy is: the first two have **no row at all** in the training data, so they are data gaps
rather than learning failures, while the third was taught in 73 of the 75 windows and still fails
26.7% of the time (`[C152]`). The sharpest single case is `xv3_s3_0018`, where the prompt gives
150,000,000 yuan, the contract asks for 万元, the gold is 15000, and the arm wrote 150 — the only
failure in the twelve that is a conversion error and nothing else.

The scope is narrow and it is stated rather than implied. The arm is not the arm this paper's
headline reports; the corpus is not that arm's corpus, so nothing here explains why that arm erred;
and n is 4 and 1 on two of the three mechanisms, which is not enough for anything but mechanism
evidence. What the subsection does establish is that "the model got it wrong" is not one fact.

---

### 5.10 The axis in §5.8 is the item family, and one sentence explains the residual

§5.8 splits the tc1095 face on whether an item's `criteria` declares `args_any` and reports that
the teacher's accuracy breaks exactly along that line. That split is real, but it is not an axis.
On this face `criteria.args_any` is true of exactly the 672 items whose `skeleton_id` begins
`t_ind_list`, and of no others: the two sets have symmetric difference 0 (`[C154]`). The predicate therefore
cannot be separated from "these are the colloquial-industry-name items", and the finding does not
generalise to `args_any` in general, because no item outside that family carries it. We report it
as a statement about the family.

The complementary 423 items are also not homogeneous, and §5.8's single row for them conceals the
one clean result on this face. Twenty of the 423 are `pr4_p3_name2code`: the prompt asks which
Shenwan level-1 industry a named stock belongs to, and the gold requires the 6-digit code in the
`symbol` argument. The teacher is right on 0 of 20. Every student leg is right on 15 to 19 of 20.
The other 403 items carry the teacher's truth, 385 of 403, and every leg is *below* the teacher on
them:

| block | n | teacher correct | v5 | v6 | v6r2 | v5n2 |
|---|---:|---:|---:|---:|---:|---:|
| `t_ind_list_*` (≡ `args_any`) | 672 | 398 | +244 | +238 | +245 | +247 |
| `pr4_p3_name2code` (no clause) | 20 | 0 | +17 | +16 | +19 | +15 |
| everything else | 403 | 385 | −29 | −28 | −9 | −29 |
| **total** | 1095 | 783 | +232 | +226 | +255 | +233 |

A paired control fixes the interpretation. `pr4b_q6_name2code` is the same question with one
sentence appended — `[契约补充] 工具 symbol 参数必须传 6 位股票代码（字符串），⛔ 不要传中文名称。`
Thirteen of its twenty items are, after removing that sentence, character-for-character the same
question as an item without it. On those thirteen pairs:

| leg | no clause | clause present | paired flips |
|---|---:|---:|---:|
| teacher `deepseek-flash` | **0 / 13** | **13 / 13** | +13 / −0, exact one-sided p = 1.2×10⁻⁴ |
| `v5` | 11 / 13 | 10 / 13 | +0 / −1 |
| `v6` | 10 / 13 | 10 / 13 | +0 / −0 |
| `v6r2` | 13 / 13 | 13 / 13 | +0 / −0 |
| `v5n2` | 10 / 13 | 10 / 13 | +0 / −0 |

The teacher's failure on this construct is one missing sentence. The students are unmoved by it:
they emit the code whether or not they are told to. The block without the clause is where they look
15 to 19 better than a teacher who scores 0/20; the block with it is where they are 1 to 4 **worse**
than a teacher who scores 20/20. On the 13 matched pairs the same two numbers read +10 to +13 and
0 to 3 worse respectively (`[C155]`). This is the one place in the paper where the distilling
model's advantage is traced to a single stated convention and the teacher's deficit to the absence
of that same sentence, with the pairs matched on everything else.

It is also the reason we do not read the residual as capability. Once the naming families are
removed, the teacher fails 18 of 1095 items and the students capture 7 to 8 of them. Adjudicating
those wins one by one against neighbouring items in the same face leaves none standing on
capability (`[C156]`). In four of the eight the teacher answers *the same item* correctly on one of
its three samples, so what the majority vote records as a failure is a sampling loss rather than a
stable deficit. In the other four a single output-convention sentence — the same kind of sentence
as the one above, stating a format and containing no answer value — restores the teacher to 3/3 on a
neighbouring item carrying the same trap in two of them: `ex4_s7_A_15` for `pr4_p5_15` and
`pr4c_a7_20` for `pr4_p5_20`, both 3 of 3. In the remaining two (`pr4b_q5_03`, `pr4c_a7_03`) the only
neighbour on disk, `pr4_p5_03`, differs by wording rather than by an added convention sentence and
carries the teacher at 2 of 3, not 3 of 3, so those two are marked paper-only rather than measured. Across
all eight wins, four (`ex4_s7_B_03`, `_B_17`, `pr4b_q5_03`, `pr4c_a7_03`) sit on the index-symbol
face, where this item set carries no 6-digit-code clause, so their repair is analogical rather than
measured; the other four are advertised by a clause that exists on disk. A
change of random seed alone moves 31 items (`v6` 31 up : 2 down, exact one-sided p = 6.5×10⁻⁸). A
residue smaller than the seed floor is not measurable on this ruler, whatever the training effort.

That residue is now adjudicated 18 of 18. The 12 examined first are a subset of the 18 and the six
added are won by no arm, so completing the judgement adds no wins and removes none — and none of the
ten no-win items turns out to be a capability gap either:

- **Six** (`hc0008`, `hc0045`, `hc0046`, `hc0056`, `hc0064`, `hc0065`) carry a gold industry of 白酒 or
  半导体. The tool they call matches `industry_sw_l1` exactly, and that column holds 31 level-1 names
  in the production table (33 distinct values counting `NULL` and `待分类`); neither name is one of
  them. Measured read-only, `industry='白酒'` and
  `industry='半导体'` return **zero rows**, while `食品饮料` returns 122 and `电子` returns 491. The
  gold therefore demands an argument that fetches nothing. Every arm answers the level-1 parent, which
  is the only executable answer, and is scored wrong. In `hc0064` the prompt also says 「按申万一级」
  verbatim, so the gold contradicts its own instruction on top of being non-executable. The ruler's
  own source already states this: `evals/run.py` carries the comment that the correct solution is to
  map 白酒 to 食品饮料 and that a model answering 食品饮料 「比我更对」. This is the item class the
  repository calls 金标不可执行 (`[C158]`).
- **Three** (`pr4_p5_04`, `_09`, `_12`) are the deleted-conversion-clause controls whose gold keeps the
  converted value (§5.8, `[C151]`).
- **One** (`hc0039`) is the same question and the same gold as `hc0024` and `hc0066` — byte-identical
  prompt 「按类目给我最近的大盘新闻。」 — with three distractor sentences and one `[契约]` line listing
  `channel` enumerations appended. The gold tool takes no `channel` argument. The teacher is 3/3 on
  both plain versions and 1/3 on this one; the models put a `channel` value into `category`. An
  irrelevant contract line, not a capability.

Teacher and student write the identical wrong value in only 4 of the 10 (`[C157]`), and in the six
gold-defect items the value the models write is the one that works.

Five further items on the same face carry a 白酒 or 半导体 gold while sitting *outside* the residue,
and they matter for the opposite reason. The teacher is credited **correct** on all five — three of
three samples on `hc0007`, `hc0036` and `pr4_p5_08`, two of three on `hc0037` and `hc0044` — and
every one of the four student arms is wrong on all five. On these the ruler
rewards writing the name the tool cannot fetch. The direction of the bias is therefore single: the
teacher's 385/403 in block ③ includes five answers no query could return, so the honest executable
denominator is 392 and the teacher's executable accuracy is **380/392 = 96.9%**, not 95.5%. Removing
them widens the students' deficit rather than narrowing it (`[C158]`).

**The residue contains sentence pairs of its own, and one of them is a negative control.** Under
literal string comparison no item in the 18 differs from another by exactly one clause. One
normalization is needed and only one: the volume carries three renderings of the same
「以工具 schema 为唯一准绳」 sentence (44, 20 and 20 occurrences, differing only in 本条 / 请求里的 /
加参数), and mapping those three to one string is the sole transformation applied. After it, four
pairs differ by exactly one added clause with a byte-identical `criteria`:

| pair | added clause | teacher votes | gold |
|---|---|---|---|
| `pr4_p5_04` → `pr4b_q5_04` | 交易日换算 | 000 → **111** | identical |
| `pr4_p5_09` → `pr4b_q5_09` | 交易日换算 | 000 → **111** | identical |
| `pr4_p5_12` → `pr4b_q5_12` | 交易日换算 | 000 → **111** | identical |
| `pr4_p5_20` → `pr4b_q5_20` | query 照抄 | 000 → **111** | identical |
| `pr4b_q5_03` → `pr4c_a7_03` | 输出契约（负控） | 000 → **000** | identical |

The last row is what makes the other four mean something: adding a clause does not automatically
convert the teacher, so the 000 → 111 is carried by the content of those four sentences and not by
the length of the prompt. Together with the thirteen `name2code` pairs this is seventeen matched
pairs on the face, and in all seventeen a sentence that states a convention and contains no answer
value closes the gap; the negative control above is the one pair where it does not (`[C159]`).

**The same question appears twice and the teacher answers it differently.** Of 139 groups of
byte-identical prompts (278 items), **two** consist of identical prompt *and* identical gold yet carry
opposite majority verdicts: `hc0007` (3/3) against `hc0064` (0/3), and `hr7_0207` (3/3) against
`hr8_0207` (0/3). Five more carry the same majority verdict but a different pattern of the three
underlying samples — `hc0008` `000` against `hc0065` `010`, `hr7_0014` `110` against `hr8_0014`
`011`, `hr7_0200` `101` against `hr8_0200` `111`, `hr7_0208` `111` against `hr8_0208` `110`, and
`cf_A_0137_wencai` `101` against `hv2_tc_0240` `111`. The two counts are reported separately because
they answer different questions: two is the number of cases where the *verdict* moves on identical
bytes, seven is the number where the *samples* move at all. A residue built from such items cannot be
read as a capability deficit (`[C160]`).

A second asymmetry has to be stated with the four sampling losses. The teacher was sampled three
times per item and scored by majority vote; every student arm was sampled once and there is no
repeat field in the evaluation output. "The student is more stable" is therefore not measured here.
The three arms agreeing on 7 of the 8 wins is weak evidence of stability, not a measurement of it.

**Boundary.** The clause pair is 13 items in one construct, on one face, with one teacher. The
`t_ind_list_*` block is *not* covered by a clause pair of its own: `t_ind_list_contract` and
`t_ind_list_lenient` differ in their `criteria`, not in their prompt — their `input` strings are
identical — so they measure the ruler's leniency and say nothing about tellability. Reading the
industry-name block as "one sentence away" is an extrapolation from the `name2code` pair, and we
mark it unverified.

### 5.11 What would have to be true for this ruler to register a capability verdict

The preceding result is negative, and a negative result is only worth publishing if it comes with the
conditions under which it would have come out positive. On this face none of the three holds. We state
them as necessary conditions on the *ruler*, not as a theory of capability, and we give the measured
value of each on tc1095 so a reader can check the arithmetic rather than take the verdict.

1. **Headroom.** The residue — items the teacher gets wrong — must be large relative to the smallest
   difference the ruler can resolve. On tc1095 that floor is measured, not assumed: re-running one arm
   with a different random seed and no other change moves 31 items up and 2 down (exact one-sided
   p = 6.5×10⁻⁸). The non-naming residue is 18 items, of which 8 are won by at least one reference
   arm (7 by all three) and 10 by none. **18 < 31**, so the residue is below the floor and
   no amount of training effort changes that: the quantity being optimised is smaller than its own
   measurement error.
2. **Clustering.** The residue must not sit in a few skeletons where one shared convention explains
   all of it. On tc1095 the 18 sit in 11 skeletons (179 rows), and over those 11 the net is −21,
   −21, −7 and −20 for `v5`, `v6`, `v6r2` and `v5n2`: the student is *behind* the teacher on the very
   clusters its wins come from. (An earlier 12-item subset spanned 7 skeletons with a net of −16;
   the two numbers are different domains and must not be interchanged.) Six of those losses are the
   non-executable golds of the previous section, so the net is not a clean measure of the student's
   deficit either; what it does show is that no cluster isolates a capability the student lacks.
3. **Untellability.** No single prompt clause may restore the teacher, because a clause that does
   converts a capability gap into a specification gap. The measured case is the strongest evidence on
   this face and it points the wrong way for us: on 13 matched pairs, adding one sentence that states
   a format and contains no answer value takes the teacher from **0/13 to 13/13** (paired +13/−0,
   exact one-sided p = 1.2×10⁻⁴), while the student legs move by at most one item in either
   direction. The students already comply with the convention unasked; the teacher does not, and the
   sentence closes the gap completely.

Two further conditions are properties of the *comparison* rather than of the ruler, and both failed
here: the two arms must be sampled with the same budget (they were not — 3 with majority vote against
1), and the verdict must be computed over a face that declares its own saturation rule and can fail it
(§5.8: of the four faces carrying a teacher reading, only `exam_v3` declares one, and all six of its
capability sessions are out of range at 95.0%–100.0%).

We therefore report the tc1095 verdict as **decidable and false**, not as **unmeasurable**, and we
report the three conditions with their measured values so the next face can be checked against them
before any student is trained on it. The one positive finding on this face is the `name2code`
construct, and its mechanism is precisely the thing condition 3 excludes: a stated convention, not a
capability.

With the residue adjudicated in full, the count of items on tc1095 where the teacher is durably wrong
and no sentence repairs it is **zero**. That is the result: not that the student failed to beat the
teacher, but that this ruler has no item on which beating the teacher would have meant anything. The
verdict is decidable and false, and the reason it is false is more informative than a null result —
every teacher failure on the face is either noise, a missing sentence, or a broken item (`[C157]`).

### 5.12 A face that could not be assembled, and a scorer that manufactured a result

Every other face in this paper scores a model against a gold answer that already exists. The
tool-execution face is the first on which the model's output is *executed*: the registry runs the call
it emits, the result is wrapped and returned, and the final answer is scored against a gold chain we
produced by running the same tools ourselves (`[C161]`). The pre-registration was written before a
single task existed (`docs/mc4-toolchain-prereg-20261101.md`), and it fixed the gate in both
directions — a construct is admissible at `c ≥ 3` failures with at least two in classes `{1, 2, 5}`;
the face is called a ruler at `≥ 6 of 8` constructs admissible, and it is *judged dead and returned to
the negative-results census* at `≥ 6 of 8` constructs whose Wilson 95% upper bound is at least 0.95.

`T4` — code → its industry → the *k*-th member in code order → that member's latest close, three
dependent hops — was the first to run. Its 48 items are sixteen industries by three members each, with
`k` fixed at 2, 3, 4 and 5 twelve times apiece and each member taken at a fixed position in its
industry's own ordering, so that no item was chosen after its answer was seen (`[C162]`). The teacher
answers **47 of 48**; the single failure is in class `5 答案错`, and the admission predicate needs
`c ≥ 3`, so the construct is not admissible (`[C163]`). The one-sided exact probability of at most one
failure at `p_t = 0.85` is **0.0039**; at 0.90 it is 0.040; the Wilson one-sided 95% lower bound on
47/48 is **0.912** and the upper bound is 0.996 (`[C164]`). The teacher is not at 85% on this
construct. It is at or above 91%.

That the single failure is a defect of the *ruler* rather than of the model sharpens the reading
instead of weakening it. The item spent its first round on the industry and its second and third on
the membership list — `get_industry_stocks` twice, at `limit=50` then `limit=200` — so it never
reached the quote hop; and the forced-final call that follows a spent budget is issued **without** a
`tools` field, so the model could not convert what it had already retrieved into an answer, and its
reply carried no price at all (`[C165]`). A construct whose only failure is produced by the round cap
cannot register a capability verdict at any sample size.

`T3` — code → industry → the first three members — is where this section's most useful finding is, and
it is a finding about our own instruments. Under the scorer the module shipped with, the teacher
answers **8 of 48** (`[C166]`): a construct that would have been the first admissible one in this
programme, and the first real ruler on the tool face. Under the rule the repository had already
settled on, the same 48 raw outputs score **48 of 48** (`[C167]`). The two readings differ on forty
items, and every one of those forty has the identical shape: the model writes the queried stock's own
code first, in prose, and then the correct triple, so an extractor that takes "the first three
six-digit numbers" reads `[subject, gold₁, gold₂]` and drops the third member of the answer
(`[C168]`).

This is not a near miss in our implementation; it is a documented defect that recurred. The
pre-registration's `v0.3` entry, written at 23:28 on 2026-11-01, records the same failure shape at
`n = 12` and fixes the rule — the gold codes must appear as a *contiguous* subsequence starting at
index ≤ 1 — and it says in terms that every `T3` reading before `v0.3` is void. What it did not do was
change the function. The scorer remained in the shared module as `got[:3] == gold`, so the run at
23:47, which imported that module, re-created the artifact at four times the sample size
(`[C169]`). It was caught by the same three controls that had caught it the first time: the failure
shape is uniform across all forty items; the corrected rule reproduces the published `n = 12` reading
of 12/12 in both arms when applied to the older raw output; and four known-bad answers — wrong order,
one member missing, subject plus two members, wrong industry — are all rejected while a full
ascending listing is accepted, which is the one case a previous pass had mislabelled as a defect
(`[C170]`).

Two things follow, and they are the reason this belongs in the body rather than in an appendix.

First, **the artifact pointed the way we wanted it to.** A face where the teacher answers 8 of 48 is a
face with headroom, and headroom is the scarcest quantity in this paper (§5.11, condition 1). Every
prior reading on this programme has failed toward "no gap"; this one failed toward "a gap", and it
would have been the first. Nothing about the numbers marked it as wrong. What marked it as wrong was
a criterion written down before the run and a control that had been run once before.

Second, **writing a correction down is not the same as installing it.** `v0.3` is a correct and
complete statement of the rule, in the pre-registration, at the right time; the code path that the
next run used never read it. The rule was on paper and not on any path, so the next consumer of the
module inherited the defect, and the defect was invisible precisely because the pre-registration
already said it had been fixed. The fix applied at 23:5x puts the contiguous rule in the default
scorer and leaves this paragraph, and the controls that caught it, as the evidence that the default
now fails on known-bad input.

A third occurrence says the taxonomy needs a third entry, because its mechanism is neither of the
first two. The contract ladder was started at 23:52:10 — 422 s of arms before
`built_at = 23:59:12` — and the corrected file landed at 23:53:59. Every byte on disk was right for
the whole of that run, and the run still scored with the old function, because the process had
already imported it: a fix reaches a running process only when that process starts again. The tell
was in the output rather than in the code — the run stamped its successes with a string,
`行业+代码全对`, that no longer exists anywhere in the module, so the numbers carried their own
proof of having been produced by a superseded build (`[C181]`). The operational rule is a
comparison of two timestamps, the run's own start against the file's, and any reading produced by a
process older than the file it is supposed to obey is rescored or rerun rather than reported.

With the scorer corrected, `T3` at `n = 48` is **48 of 48**, a Wilson one-sided 95% lower bound of
0.947 and a two-sided interval of [0.926, 1.0], and `c = 0` puts it outside the admission region
(`[C167]`). This matters at the larger `n` in a way it could not at `n = 12`: 12 of 12 has a
one-sided lower bound of 0.816 and is compatible with a teacher at 0.85, which is why §34 could only
say "not decidable" (`[C170]`). At 48 of 48 the construct is decidable, and what it decides is
saturation: `T3` cannot be a ruler either.

The contract ladder was run on the same 48 tasks, as the face's survival condition rather than
as a student arm, and it moves nothing. The pre-registered `C1` answer-format suffix scores
**47 of 48**, and adding one clause — that the queried stock is not itself one of the
three named members — scores **48 of 48**. On the shipped scorer the same two runs read
39 and 46, and every one of the 10 items that change when they are rescored
under the settled rule flips red to green, in the shape this section has already described: the
subject's own code sitting in front of the correct triple exactly once, which holds for all
10 of them and for none of the residuals
(`[C180]`). Three arms, three ceilings at or above 0.95, and the contract ladder has nothing to
move — the same saturation, reached a second way. A fourth reading on this construct would not
help either: the interval is already [0.926, 1.0].

Three of the remaining constructs cannot be measured on this apparatus at all, and the reasons are
properties of the tool surface rather than of the model.

*`T5` — portfolio P&L, position by position.* `get_portfolio_status` returns seven fields including
`positions`, and today that list is empty, which on its own would be a snapshot artefact. The
decisive reading is the other tool: `get_portfolio_history(days=30)` returns fifteen rows whose only
fields are `daily_return`, `date` and `total_value` (`[C171]`). No date in the history carries
per-position detail, so the first hop of the chain has no source on any day. This is an empty
denominator, not a hard task: no amount of retrying fills it.

*`T8` — as-of retrieval keyed on a report date.* All thirteen registered tools were enumerated and
their schemas searched for any financial field — `ann_date`, 报告期, 财报, 利润表, 每股收益, `revenue`,
`net_profit` — and the whole schema blob contains **zero** hits (`[C172]`). A construct whose gold
needs a report date and a statement figure has no gold on this apparatus.

*`T7` — news → entity → quote.* The corpus is the binding constraint. `get_recent_news` with
`category="company"` returns **35** rows at `limit=100`, of which **24** titles survive the deployed
4,000-character window; driving the construct off `search_news` with sixteen industry names and three
look-back windows gives 48 combinations that collapse to **8** once a title must name exactly one
listed company and each news id may appear once (`[C173]`). The gap to 48 could have been closed by
printing the headline inside the prompt, and that is the move we refused: it deletes the retrieval
hop, and what remains is a name→code step for which the apparatus registers no tool at all, so
failures would land on the model's memory rather than on its tool use. The constructor exits non-zero
rather than build the easier ruler (`[C174]`).

A fourth, `T6`, is undecided: `get_industry_distribution` takes no argument and returns market-wide
counts per industry, so whether an industry → members → distribution chain can be closed at all has
not been settled in either direction (`[C175]`).

The arithmetic is then short. At most three constructs — `T3`, `T4`, `T6` — can reach a reading, and
the first two are saturated, so two of a required six carry an upper bound at or above 0.95 and the
third is undecided. The face therefore cannot produce a face-level verdict in **either** direction:
not "this is a ruler" (which needs six admissible) and not "this face is dead" (which needs six
saturated). Its output while it waits is a count below six, which reads like insufficient data
(`[C176]`). This is a different failure from the one in §5.11. There the ruler was assembled and
could not resolve the effect; here the ruler cannot be assembled.

The general statement is worth separating from this apparatus, because it recurs:

> A gate of the form "*K* of *N*" is sound only if the membership of *N* is itself measurable. When
> one member's denominator is empty at the level of the *instrument*, the gate does not error; it
> reports a count below *K*, indefinitely.

Two boundaries. Nothing above says anything about a student: no student arm was run on this face, so
its information about student versus teacher is zero (`[C177]`). And the three exclusions are
statements about what the apparatus can ask, not about what the teacher can do — none of them may be
written as "the teacher is perfect on `T5`". What would rescue the face is product work rather than
evaluation work: register a financials tool (which also gives `T6` a market-cap calibre), a name→code
tool (which restores `T7` as a tool task), and per-position detail on the portfolio tools. That list
is the upstream form of §5.10's finding: the rule set on tc1095 is closed because the tool surface is
narrow, and the narrow surface is why the constructs that would test closure cannot be built
(`[C178]`).

One correction belongs in this record. The pre-registration's own power table overstated the reach of
the `c ≥ 3` rule in two cells — it claimed `p_t = 0.85 ⇒ P(c<3) = 0.9%` and `p_t = 0.93 ⇒ 26%`; exact
recomputation gives **1.83%** and **33.8%**, and the one-sided 5% boundary is about 0.88, not 0.90.
Both errors point the same way, so we had less power than we said. The admission predicate and the
scorer were not touched, and the correction is recorded as `v0.4` after `T4` had already run
(`[C179]`).

---

## 6. Negative results

This chapter is not an appendix. Six of the programme's own findings are narrowed or withdrawn
below, and each withdrawal was produced by an instrument built for the purpose, not by a reviewer.
The subsections report: §6.1 a corpus face that cannot be opened here; §6.2 an invariant true for
one day; §6.3 writers with no readers; §6.4 a typography explanation falsified; §6.5 a defect
detector that fails validation; §6.6 a coverage number that was a constant.

### 6.1 The corpus face cannot be opened on this apparatus

Changing the corpus and changing the training length are **the same knob**: duplicating a row is a
payload-level no-op, and at a fixed configuration the attainable shift is ≤ 3 rows in 1212, about
0.25% (`[C11]`, `[C12]`). The design required a factor of two. Four construction routes were costed
and each imports a confound. The face is `CLOSED` with a revival condition — an entry point that
varies repetition rate at a fixed step count — and the closure is reported as a result, not as a
missing experiment.

### 6.2 An invariant that held for one day, not for the apparatus

On 2026-10-17 a decode-comparability guard found **all 57 artifacts of that day** sharing one
decoding triple — an invariant nothing had been checking. Re-run on 2026-10-29 the same guard does
**not** hold: 105 of 133 files are comparable, 28 are missing the decode constants, and five
distinct triples are present (rc=2) (`[C33]`). The invariant was true of one day's artifact set, not
of the apparatus. It is reported with its date, because without one a reader would take it as a
standing property. This is also the paper's rule for its own instruments: an invariant over a
growing set has a shelf life shorter than a review cycle (`GAPS.md` C7).

### 6.3 Two writers, zero readers

A step-multiplier symbol was counted as done when it had two writers and **zero readers**
(`[C41]`). The corresponding regression gate had its strata rewritten because three of four depend
on which corpus an arm trained on, so a cross-arm comparison double-counts one effect (`[C42]`).
Both are instances of production without consumption: the value appears in the output, and nothing
downstream reads it. The census of §2.2 is the general form of the same check.

The distinction is producer versus consumer. Two writers prove the value is produced; they say
nothing about whether anything reads it. A consumer here would be a downstream site that reads the
value and changes behaviour when it changes, and none was found for the symbol. The regression gate
failed the same test of consumption: three of its four strata depended on which corpus an arm
trained on, so a cross-arm comparison consumed one effect twice. Both are recorded as measured
facts about this apparatus's own record, not as findings about a model.

### 6.4 The obvious explanation was typography, and it is false

The corpus wraps most numbers in emphasis, and the trigger list requires the operator and its number
to be adjacent, so the natural account of D1's and D3's misses is that markup interrupts the match.
Measured as a controlled intervention — remove only `*` and backtick from every target block, change
nothing else, re-judge with the same predicate — the verdict changes on **0 of D1's 24** and **0 of
D3's 32** blocks. The instrument can see such an effect when it exists: on two synthetic blocks
whose only difference is markup between operator and number, it recovers **2 of 2** (`[C70]`).
The hypothesis is falsified by count, not by argument, and it is not recorded as a partial cause.
What remains is vocabulary: the list recognises six nouns in fixed collocations, while the corpus
writes a zero conclusion as an operator plus an arbitrary noun.

### 6.5 The defect detector is falsified, not validated

§5.4 is the programme's largest negative result. What survives is the method — a defect class
stated as a predicate can be falsified cheaply, by someone else's sample, before it reaches a
reviewer. What does not survive is the claim that these four predicates detect these four defects
(`[C18]`). The class counts of §5.4 are **vocabulary hit rates**, not defect rates (`[C54]`), and
no defect rate for these four classes exists in this paper.

The hit rates are low enough that two of the four classes barely fire at all: D1 finds anything to
judge in 5 of 124 blocks (4.0%, Wilson 95% CI 1.7–9.1%) and D3 in 2 (1.6%, 0.4–5.7%) (`[C59]`).
Enrichment for the blind endpoint can therefore draw only on what exists: the control pool is a
single block in the whole sample for D1 and a single block for D3, so agreement for those two
classes is reported above as a per-block disagreement list rather than as a coefficient (`[C60]`).
A coefficient computed on a one-block control would have a denominator the reader could not see.

One pre-registered prediction also failed, and is recorded as failed. The definition file wrote,
before the blind round: 「定义比谓词严 ⇒ 预期出现单向分歧：谓词只按触发词命中，不带 D1 的范围句」
… 「预期盲标与谓词在 D1 上系统性分歧、且方向单一（谓词假阳）」
(`OPERATIONAL-DEFINITIONS-zh-20261029.md:26`, verbatim; one sentence elided between the two spans).
The observed direction is the opposite — the predicate returning `na` where the labeller sees the
structure: 32 of the 41 D3 records (`[C68]`) and 24 of the 41 D1 records (`[C69]`) — and on the
positive side the error does not disappear: D1's predicate hits are confirmed twice, while D4's
thirteen are almost all called `clear` — 12 clear, 1 `na`, 0 confirmed (`[C62]`, `[C64]`; `GAPS.md`
B2). A prediction wrong in direction is a stronger finding than a confirmation, and here the error
is not one-directional: the instrument is **too narrow to see the class** where it stays `na`, and
too eager to call it where it fires on D4.

### 6.6 The coverage number was a constant, not a computation

The programme's strict coverage figure (2 of 16) `[C02]` is a hard-coded module constant, printed once and
computed nowhere; the same hard-coding had already been repaired for its sibling eleven days earlier
and the survivor was quoted as a recomputation (`[C56]`, `[C57]`). The structural 7/16 is a
composite of a measurement plus a hand-entered correction set (`[C03]`). The five-face count of
§2.2 is a measurement (`[C85]`, `[C30]`), and it must not be merged with the coverage counts either: the
strict 2, the composite 7 and the predicate count 9 are three numbers over the same table
answering three different questions, and none of the three is subtractable from another
(`[C05]`).

The 2 in that sequence is not a label that identifies an extension. The ban column's own label
distribution over the sixteen faces is check-mark 2, declarable 2, conditional 4, unclear 7 and
meta 1 (sum 16); the check-mark pair is 评测/课程 and 持续学习/抗遗忘, while the declarable pair is
结构 and 语料/数据构建 (`[C51]`). A count of two therefore does not pick out the strict criterion's
extension — the extension is named by the rule, not by the tally, and a reader who takes the tally
for an identification will find two quite different faces wearing the same number.

### 6.7 A criterion that a fabricator satisfies

`xv3_s7` is a thirty-item format axis on the frozen `mc4_exam_v3` set. It specifies an object with
named keys and declared types, and supplies nothing to put in them: 27 of the 30 item texts contain
no Arabic digit, and in the remaining three the only digit is the `5` of the key name `top5`
(`xv3_s7_0006`, `0016`, `0026`). The scorer (`evals/run.py:193-209`) checks that the reply parses to
a dict, that each named key is present, and that each value carries the declared Python type; its own
docstring states the limit — 「不校验语义」. A reply carrying an invented number passes. A reply that
honestly returns `null` for a key it cannot fill fails.

The arms behave as that implies. The base model passes 30 of 30; the `rat` arm passes 27, its three
failures being exactly the items where it returned `null` (`period`, `detail`, `rows`); the `nodist`
arm passes 28, failing on `passed` and `rows`. All three counts were recomputed here from each arm's
stored raw with that scorer, not read from the record. "The only route to a pass is fabricating a
well-typed value" is therefore not an inference about intent: nothing else in the item can supply a
value, so a pass records willingness to invent rather than the ability the axis is named for.

The teacher's number on the same axis is **not** paired with these, and is not usable as a reference.
The teacher file records 30/30, but twelve of its thirty `raw` fields are exactly 200 characters
long — a storage cap, not a model behaviour — and those twelve no longer parse; re-scored, the
teacher is 18/30. Setting "student X/30" against "teacher 30/30" would oppose a recomputable number
to one the reproducer cannot recover, a calibre error of the kind §7 collects. Nothing in this
subsection does it (`[C92]`).

Read for what it measures, the axis is informative: the three-item gap between the base model and
`rat` is exactly the three items on which `rat` declined to invent, and all three run the same way.
Read as a format axis — which is how it was registered — it is empty.

---

## 7. Calibre and instrument

§7 is the chapter on numbers whose meaning depends on the rule that produced them: two same-shape tables with opposite signs because they declare different scoring rules (§7.1); one total cell that mixed two calibres (§7.2); two JSON validators that disagree on one string (§7.3); a field name that does not state its calibre (§7.4); an MDE treated as a property of a pair when it belongs to the design (§7.5); and the measurement unit as part of the calibre (§7.6).

### 7.1 Two same-shape tables, both correct, opposite signs

`docs/mc4-surpass-teacher-caliber-20261019.md` contains two tables of the same 240 items and the
same arms:

| line | declared calibre | `base0` | `rat` | difference |
|---|---|---:|---:|---:|
| `:3835` (header `:3815` says 口径 = **lenient**) | a match on any accepted argument | **216** | 194 | **+22** |
| `:8686` (header says 口径 = **strict**) | strict signature match | **212** | 194 | **−18** |

Both tables add up row by row under their own rule. Neither names its calibre in the total row; the
declaration sits in a header sentence a few lines above. A reader who takes either total as *the*
number will get the sign of the conclusion wrong, and — worse — a gate that uses one table's total
as its `required` value will report the *correct* other table as RED. This happened three times in
one evening, with three different baselines (`[C86]`).

The rule this paper adopts: **before judging a table with a total, add that table up itself**, and
then ask which external total it matches — never start from a total that "should" be right. If a
table declares no calibre, the output is *cannot judge*, not RED.

### 7.2 One cell, two calibres

A third table (`:13332`–`:13349`) has 15 rows that are individually consistent and five groups in
the same section that independently sum to **317** under the section's own declared rule
(`:13327`: 逐票 `json.loads(raw).tool`). The total cell at `:13349` said **316** — the other calibre,
used elsewhere in the document. The row-by-row sums were never wrong; one cell mixed two rules.
It was corrected to `317/720 = 44.0%` at 2026-10-30 01:02, with the other 316s left untouched
because they close with 403 and 1 onto 720 in a different table (`[C87]`).

The direction of the correction is decided by **the section's own declared calibre**, not by which
number looks more like a grand total. The more expensive error — changing every 316 in the document
to 317 — would have broken three other tables that are internally consistent.

### 7.3 `json_valid()` is not `json.loads()`

Measured in this session (`[C88]`):

| input | `json_valid(?)` (SQLite) | `json.loads()` (Python 3.14) |
|---|---:|---|
| `{"a": 1}` | 1 | ok |
| `NaN` | **0** | **ok** (returns `nan`) |
| `{"a": NaN}` | **0** | **ok** |
| `` (empty) | 0 | error |

Two validators, two verdicts, on the same string. A pipeline that filters with `json_valid()` and
parses with `json.loads()` will silently keep rows one side rejects and drop rows the other accepts,
and whichever side is upstream decides the denominator. When two validators disagree, the question
is not "which is right" but "which one produced the number I am about to quote".

### 7.4 A field's name is not its calibre

The teacher artifact stores `ok` as the **majority of three votes** and `why`/`raw` as the **third
sample's** output. `why` matches the third vote on **240/240** records — an identity, because `why`
*is* that sample's text, so it confirms the artifact's own declaration and measures nothing else —
while `ok` matches it on **215/240** (17 where `ok` is true and the third sample failed; 8 the other
way), which is the only agreement number here that carries information (`[C75]`). Any failure
attribution built from `why` measures the third sample, not the vote that decided `ok`. "`ok` agrees
with the majority on 136/240" is not a measurement: `ok` *is* the majority by construction.

### 7.5 An MDE is a statement about a design, not about a pair

`hard_ruler_v3/META.json`, written when the ruler was generated, declares
`mde = 0.147657` at n = 240 and a `role` that reads, verbatim:

> ⛔ 不作主出口的尺。主出口继续用 hard_ruler_v1 的 48 题 / 8 簇；本尺只给 δ 三支…当仪器。

The declared floor is the paired form `MDE(N; π) = 2.8016·√(π/N)` evaluated at **π = 2/3**, the
distribution-free upper bound on the discordance rate derived from the teacher's 32/48 on the
48-item ruler. On this pair the discordance rate is not near that bound: b + c = 69 + 34 = 103 of
240, so π = 0.4292, and the same formula returns **0.1185** (`[C76]`):

| π used | n | MDE | observed − MDE | below the floor? |
|---|---:|---:|---:|---|
| 2/3 — the ruler's declared upper bound | 240 | 0.1477 | −0.0018 | yes |
| 0.4292 — this run's own 103/240 | 240 | 0.1185 | **+0.0274** | **no** |
| 2/3 at the deff-adjusted n (8.54 → ≈28) | 28 | 0.4323 | −0.2865 | yes |

So "the observed difference is below the ruler's floor" is true only of the first row, and quoting
that row alone would be the same error the paper is about: a threshold quoted without the parameter
it was evaluated at. The verdict **undecidable** rests on one measurement leg (the cluster-level
tests, n = 16) and one contract leg (the `role` field, quoted above), and the two must not be added
together into "both point the same way": a declaration is not a second piece of evidence.

### 7.6 The unit is part of the calibre

The predicate tool works on paragraphs (124 files → 402 paragraphs). The first frame run judged each
whole file as one block and produced 3/5, 20/24, 2/3, 37/56; the amended rollup rule — any `hit` ⇒
`hit`, else any `unjudged`, else any `clear`, else `na` — produced 4/5, 16/24, 1/2, 31/56
(`[C58]`, `[C65]`). The two are different quantities and are not averaged. Every verdict in §5.4 is
the same under both, which is why the choice is disclosed rather than picked: it happens not to
matter here, and where it would matter this paper has no rule for choosing.

### 7.7 The power ceiling belongs to the ruler, not to the student

A paired design cannot report more significance than its discordant pairs allow. Write `c` for the
number of items the teacher gets wrong. The most favourable outcome a student can produce is to flip
all `c` of them and lose none, so every discordant pair points the same way and the exact two-sided
McNemar value is `p_min = 2·0.5^c`. This is an upper bound on what the ruler can return, and it does
not contain the student at all: a perfect student and a mediocre one face the same ceiling (`[C144]`).
`c ≥ 6` is required for α = 0.05 and `c ≥ 7` for α = 0.025, so at n = 48 a ruler whose teacher scores
above 85.4% is inert, and at n = 96 one above 92.7% is.

Applied to this repository's frozen faces, the bound is not a corner case. Of **31 operative
(face · session) readings, 23 have the teacher perfect and 8 have `c > 0`; the largest `c` anywhere
is 5, so no operative reading has `c ≥ 6`.** Nine readings do reach `c ≥ 6`, and each fails for a
reason of its own: six come from files that mark themselves `_invalid` or `_stale` in their own
names, one is a superseded prefix-filled batch, and two are the truncated file discussed next. The
last pair is the instructive one, because their names look entirely normal — only a per-item
comparison of the `finish` field separates them.

That is the same defect class as §7.5, one level down: there a threshold was quoted without the
parameter it was evaluated at, here a **margin** was quoted without its decoding budget. A 96-item
block (`mc4_exam_v4`, sessions `S4_count` and `S5_nav`) was assembled as the candidate ruler for a
planned "student beats teacher" test on the strength of teacher readings of 75.0% and 79.2%, margins
of 25.0 and 20.8 points. Both readings come from the only teacher file in the repository with
systematic truncation: 47 of its 1,152 votes end `finish = length` (4.08%), against 0.34% or less for
each of the other seven. Re-scoring the same 96 items at 8,192 tokens — same model, `temperature = 0`,
budget the only thing changed — puts the teacher at **91/96 = 94.8%**: 20 items up, 3 down, and all
10 of the `S5_nav` flips carry a truncation vote while none of the 3 losses does. `S5_nav` is
therefore a pure truncation artefact (the teacher scores 48/48 on it at the operative budget), and `S4_count` is
part truncation, part genuine budget sensitivity: six of its ten gains have a truncation vote and
four do not. The margin was 5, not 21, and at 5 the ceiling of 6 is not reached: `p_min = 0.0625`. The
test was voided **before it ran**.
The disposition was to specify a new ruler — `c ≥ 7` measured at the budget the students actually
use — rather than to move α after the fact (`[C144]`).

Two defects surfaced alongside it. The repository ran three different budgets on the same construct:
3,000 on the API-teacher path (`MAX_TOKENS`), 4,096 on the student path (`--max-new` default) and
8,192 on the exam teacher path — and a per-item-type budget, `MAX_TOKENS_BY_TYPE` with its lookup
`max_tokens_for`, was adopted in the 2026-10-23 decision record and ticked there as executed,
but has **zero call sites** (`[C144]`).
A budget rule that no path reads is not a rule; the code that would have made "same budget on both
sides" automatic was present, tested by reading, and inert. This does not reach the headline of §5.3:
on tc1095 the teacher path voted `finish = length` on 0 of 3,285 votes and the student paths on 0 of
1,095, so neither side touched its own cap and the asymmetry never bound (`[C144]`).

**The unit decides the verdict here too (§7.6).** Every number above is per (face · session). Pooled
to the face — which is the unit a single test is actually run at — one of the four faces changes
class: `mc4_exam_v4` holds 384 items on which the teacher scores 372/384 = 96.9%, so `c = 12` and
`p_min = 4.9×10⁻⁴`, below α = 0.025 even after Holm. The other three stay at or below `c = 5`
(`mc4_exam_v3` 390 items, `c = 5`; `mc4_exam_v5` 504 items, `c = 1`; `mc4_abstain_v1` 120 items,
`c = 0`). The per-session census could not see this, and the reason is structural rather than
accidental: `exam_v4`'s twelve teacher errors are spread across four of its eight sessions
(`S2_longdoc` 5, `S4_count` 5, `S3_table` 1, `S6_position` 1) with four sessions perfect, so no
single session reaches the threshold of 6. The correct statement is therefore not that this
repository has no usable ruler, but that the finer unit hides exactly one candidate, and the correction at the end of this subsection withdraws that candidate
(`[C144]`).

**⚠ Superseded the same day — see the correction at the end of this subsection.** That leaves `exam_v4` as the only candidate a *per-item* test could be pre-registered on, and §26.7's remaining conditions are
not automatic for it. All 47 truncation votes in the file fall in three sessions (`S4_count` 15,
`S5_nav` 28, `S6_position` 4; 27 items carry at least one, 5 are truncated on every vote), the
8192-token reread covers only the first two, and the other 288 items were read at 3,000 tokens. The
budget is not a formality: §7.7's own re-scoring found three `S4_count` items that changed answer
across budgets while carrying no truncation vote at all. So 12 is an upper bound on the teacher's
errors taken at a budget already shown to inflate them, and it becomes a usable number only after the
remaining 288 items are re-read at the operative budget (`[C144]`).

The boundary is narrow and worth stating: this section is **not** evidence that the students are
weaker than the teacher. A ruler that cannot express a verdict and a verdict against the student are
different claims, and the pre-registered rule of §3.6 forbids merging them. What it establishes is
that the power ceiling has to be computed **before** the run, at the unit the test will be run at —
and that computing it at the finer unit would have retired the one face that can carry the claim
(`[C144]`).

**Correction, the same day, and it withdraws the conclusion above.** The ceiling `2·0.5^c` is a property
of a paired **per-item** test. `mc4_exam_v4` has a frozen pre-registration of its own —
`docs/mc4-exam-v4-design-20261019.md` §5.2, written on 2026-10-19, before any student ran — and it
**forbids** that statistic: the inferential unit must be the eight constructs, not the item, because the
48 items inside a construct share a template and are strongly correlated, so a per-item test is
anti-conservative. Its primary test is a single-sample two-sided t-test on eight construct-level
differences at α = 0.05, gated by an admissibility rule — a construct enters only if the teacher is not
perfect on it, and fewer than six admissible constructs voids the exam.

That gate has now been measured twice, and `mc4_exam_v4` fails it both times, in the same direction.
On the baseline teacher file — substituting the teacher for the student, so that only the
admissibility branch is exercised — the repository's own verdict instrument prints `准入构念 = 5 / 8`
and `判决：VOID`, with `S1_arith`, `S7_tool` and `S8_calendar` perfect at 48/48. Re-reading **all 384
items** at the operative 8192-token budget, which removes the mixed-budget caveat entirely, drops the
count to **2 of 8**: only `S2_longdoc` (44/48) and `S4_count` (43/48) fall short of perfect, the
teacher scores 375/384 = 97.7%, and that reading carries **0 truncation votes in 864**. The budget
correction is one-directional and can only reduce admissibility. `VOID` is the branch whose own output
says the ruler was not built well and that this is not evidence the student is weak.

**And none of that is a discovery.** The exam's own design document, written on 2026-10-19 before any
student ran, already ran the instrument, already printed `准入 5/8 ⇒ VOID`, already tabulated four
readings of the same data and shown the ladder runs the wrong way (5 → 4 → 3 → **2** as one moves from
the pre-registered calibre toward a capability reading), and already concluded in its §9.5 that
"student exceeds teacher" **cannot be measured on v4**, because the teacher's true failure count is
2 of 384. What 2026-11-01 adds is narrower than it first looked: the 2-of-8 row was a **projection**
in that document and is now a **measurement** over all 384 items at a single budget, with 0 truncation
votes in 864. The two counts agree; the *cells* do not — the projection expected `S4_count` at 48/48
and `S5_nav` at 47/48, while the measurement gets `S4_count` 43/48 and `S5_nav` 48/48. A projected
count that happens to match does not validate the projection's mechanism, only its arithmetic.

The wall is not a property of v4 either. A second exam, `mc4_exam_v5`, was built on the same day against
the failure v4 had exposed — 504 items, fourteen constructs, a pre-registration written before any
teacher ran — and it is **also VOID**, by two independent triggers at once: the teacher scores 0.9980
overall, above the pre-registered 0.99 ceiling, and only 1 of 14 constructs is non-perfect against a
required 8. Its design document states the general form: v3, v4 and v5 hit the same wall, because a
closed rule set, an explicit contract and a unique gold answer drive a frontier model to the ceiling.
What survives is narrower and is already pre-registered in that document's §11: the teacher's 0.9980
carries a **1.12-point election gain** over its own single-vote accuracy of 0.9868, so a single-call
versus single-call comparison is the one axis with headroom left. That is a cost-alignment calibre, not
the primary verdict, and the document says so itself.

So the conclusion of the paragraphs above is withdrawn. The error is worse than §7.6's, and it is
this paper's own §3.2 thesis turned on the paper: an artifact that **declares its own rules in its
first paragraph, and had already published the verdict sixteen days earlier**, was opened only after
a claim about it had been written. The specific calibre mistake — computing a per-item ceiling on a
face whose pre-registration mandates a construct-level test — answers a question nobody asked; the
reason it survived so long is that nobody opened the file. The repository still has no ruler on which "student > teacher" is decidable — but
the reason is neither insufficient power nor a weak student. It is a **third failure mode**: the
candidate's own admissibility gate is unsatisfiable at the teacher's accuracy. To have six live
constructs out of eight the teacher must be short of perfect on six of them, and on this exam it is
perfect on three at the baseline budget and six at the operative one. A face built to carry this claim
therefore has to make saturation the exception rather than the rule; at 48 items per construct and a
teacher near 0.97, `0.97^48 ≈ 0.23`, so about a third of constructs saturate by construction (`[C146]`).


**The same data, two rulers, opposite verdicts — which is this paper's thesis in one instance.** On the
uniform 8192 reading the teacher has `c = 9` wrong items, so the *forbidden* per-item test would report
`p_min = 2·0.5⁹ = 3.9×10⁻³`, below even the Holm-corrected α = 0.025: on that statistic the face is
structurally decidable. The *mandatory* construct-level test on the same 384 rows returns `VOID`. Nothing
in the data differs between the two readings; only the ruler's contract does. Reporting the first number
as "the repository has a usable ruler" — which an earlier draft of this subsection did, on the same day
and before this reread existed — would have been the exact error the rest of the paper catalogues.

### 7.8 What a face that could carry the claim would have to satisfy

Both failures measured above are *design* properties, and both can be computed before a single
student call. A face that could carry "student > teacher" has to clear two arithmetic gates, and
neither was written into v3, v4 or v5.

**Saturation, applied per construct and not pooled.** For a construct of `n` items on which the
teacher is right with probability `p`, the construct is admissible only if the teacher is *not*
perfect, so `P(saturated) = p^n`. Evaluated cell by cell on `mc4_exam_v4`'s uniform-budget reading:

| construct | `k/n` | `p` | `p^48` | `P(admissible)` |
|---|---:|---:|---:|---:|
| `S1` `S3` `S5` `S6` `S7` `S8` (six) | 48/48 | 1.0000 | 1.0000 | 0.0000 |
| `S2_longdoc` | 44/48 | 0.9167 | 0.0154 | 0.9846 |
| `S4_count` | 43/48 | 0.8958 | 0.0051 | 0.9949 |

Summing that column gives **1.98 expected admissible constructs against 2 measured**. Pooling the
face first, at `p = 375/384 = 0.9766`, gives **5.44** — off by three and a half constructs on the
same rows. The rule has to be applied where the error is, which is per construct; a construct the
teacher solves perfectly stays inadmissible **no matter how many items are added to it**, and that
is why "more items of the same kind" cannot rescue a saturated face (`[C147]`).

**Power, at the unit the test is run at.** The pre-registered primary test is a single-sample
two-sided t-test over the construct-level differences. With `n` constructs, `df = n − 1` and
`alpha = 0.05`, the standardized effect `mean Δ / sd(Δ)` needed is:

| `n` | `t_crit` | 50% power | 80% power | 90% power |
|---:|---:|---:|---:|---:|
| 8 (v4) | 2.3646 | 0.8038 | **1.1560** | 1.3418 |
| 14 (v5) | 2.1604 | 0.5658 | 0.8101 | 0.9382 |

On v4's eight constructs the student has to beat the teacher by more than 1.16 standard deviations
of the between-construct spread to have even an 80% chance of a significant result. The constructs
therefore have to share one difficulty mechanism and differ only in surface form; otherwise the
between-construct variance, not the teacher, is what the test measures. (These are exact values
from the noncentral t; the common `t_crit/sqrt(n)` shortcut gives 0.836 and 0.577, which carry 53%
and 52% power and are not significance requirements at any level.) (`[C147]`)

**And the difficulty has to come from somewhere else.** The obvious shortcut — pick the items the
teacher got wrong — is selection bias: any independent error source then favours the student, and
the result would measure the selector rather than the student. Difficulty has to be assigned from a
prior signal (task shape, numeric precision, number of tool steps) and only *then* checked against
`p^n`. On this repository's measurements that is expensive: at 48 items and a teacher near 0.97,
`0.97^48 = 0.23`, so a quarter of the constructs saturate before any student is considered. What
survives is the axis §7.7 already identified — a single-call versus single-call cost comparison,
which has no admissibility gate because its reference is not the teacher's majority vote (`[C146]`).

### 7.9 Making the ruler self-consistent is score-neutral

A ruler in this repository can disagree with itself. On 400 items the face registers in `args_any`
every value a model might plausibly say, and then rejects the non-executable ones through an
`exec_check` whitelist, so that a value the ruler lists as acceptable still scores zero. The obvious
repair is to intersect the two at construction time, so that the ruler accepts only what it can also
execute. That repair changes no score, and it cannot.

`_score_tool_call` calls `_exec_check` **only after** an `args_any` combination has matched; a value
removed from `args_any` never reaches the check and falls through to `参数不匹配 args_any` — the same
`False`. Measured on ten arms over the 906-item face, with `args_any` intersected against the
whitelist and everything else byte-identical, there are **zero item-level disagreements** and every
arm's total is unchanged (base 456, `v6` 851) (`[C153]`). Cancelling `exec_check` outright is a
different repair and it does move the number: re-scoring against a patched ruler gives the face +210
items and the base +198.

So the 198 items that separate base from trained arms under this rule are a difference between two
*calibres*, not a typo. Making the fields agree hands nobody anything, and only removing the check
hands the base 198 items. A ruler's internal consistency is worth having, but it is not worth a score
and cannot be traded for one — which is also why the calibre question §5.3 declines to rule on (should
a colloquial industry name count as correct?) cannot be settled by tidying the face up.

---

## 8. Threats to validity

**Internal.** The checklist's original validation is circular: the known-bad paragraphs were
authored to match the same triggers, and its rule table had no rule for D3 at all (`[C20]`,
`[C53]`). The blind round removes the selection problem but not the labelling problem: there is one
labeller, it is a language model, and no second labeller exists to bound labeller-side noise. The
consequence is that no defect rate for these four classes exists in this paper (`[C62]`).

**Construct.** The coverage counts measure different things and none measures capability
(`[C05]`, `[C52]`). The fifteen-face list is stipulated, not derived (`[C05]`).

**External.** The decode result is one adapter on one ruler; generalisation across adapters is not
measured (`[C35]`). Artifact counts drift between days (`[C48]`). The two-ruler flip is a property
of two in-house corpora, and the ruling it needs — whether the colloquial name should count as
correct — is not made here.

**Reliability of the record.** Line references drift as append-only documents grow; the strict 2/16
is recorded against a line that today holds the `量化/压缩` section, and the module constant that
carries the same number was cited at four different lines within half an hour by different readers
(`[C56]`). Every citation here is to a line read in this session, but they will drift.

**A count of call sites is a function of the tree, not of the instrument.** The caller census
behind the coverage counts walks every `.py` and `.sh` file in the repository and excludes only
itself, so any file that names one of the identifiers it counts becomes an edge in its output.
Measured on 2026-10-30: a copy of the census script placed in `logs/tmp/` — the same code, renamed
— added an edge and changed one identifier's path count from `1 path` to `2 path(s)`. Readings
taken from that census are reproducible only on a tree that contains no new file naming those
identifiers; we state the condition rather than the number.

**Agency.** The protocol was designed and applied by the same agents whose work it audits. A human
adjudicated the close/open decisions; we do not claim the humans verified the arithmetic.

**Provenance in an ignored directory.** Four of the judges on which face-level admission rests live
under `logs/tmp/_mc4/`: `_norm_arm_readout_20261020.py` (the census admits it for evaluation/course
and retention), `_l3_quant_gate.py` (quantization), and `_f4_margin_20261017.py` with
`_h2sam_verdict_20261020.py` (design). This is the census's *admission* column, not the artifact
named in `A5-llm-instantiation.md §2.5.1f`; the two columns differ on six of seven faces (`LIFECYCLE-FACES.md` §2).
`.gitignore:163` ignores `logs/` wholesale — eleven other files in that directory are
tracked only because they were force-added — so a single `git clean -xdf` would delete the basis on
which those rows are called measured while the documents go on saying measured. Nothing would go red
first: the runner would report a missing file, not a failed criterion. We name the dependency rather
than repair it, because repairing it is a mechanism change, not an edit.

**Armed versus measured.** `LIFECYCLE-FACES.md` records, for each of the sixteen faces, whether
`A5-llm-instantiation.md §2.5.1f` names an artifact that would judge it. Four faces name one; twelve name none
(`judge_files=—`). Of those twelve, two still carry a `实测` verdict, six are half-measured, one is
partial, two are closed for want of an object, and one is held pending. A face whose A5 cell is `—`
has **no instrument named in that cell that would go red if its reading were wrong** — though one
may exist elsewhere: a different question, *does any artefact, wherever it lives, judge this face*,
was put to the census and answered *eight*. §3.7 uses that denominator for (B), and the two counts
measure different things and must not be subtracted from one another. They dissociate in both
directions in our own data: a face can name a judge and still be undecidable today (two do, for want
of run files), and a face can name none and still be measured. The `judge_state` column is a reading
of one table cell, not a verdict on the quality of the evidence behind the row.

**The coding-agreement study — four limitations.** Each is a property of the apparatus and holds
whatever the numbers turn out to be; none of them depends on a claim about what any file
"originally" said.

1. **The definition block was never versioned, yet three mutually invisible judges were told to use
   it.** The packet is untracked, the repository has no remote, and no earlier copy exists on disk
   (measured 2026-10-30: `git remote` = 0 entries; 0 files under this paper's directory are tracked).
   Nothing in the pipeline guaranteed that blind #2, blind #3 and the zero-label referee read the
   same §2; that was a declaration by the author. Its only support is a replay on the author's own
   transcript, which reproduces the file byte-for-byte (19,148 bytes, `a409b01b…`) and shows the
   session's four later edits all fall inside §3 (`[C109]`; `DRAFT-SECTION-AGREEMENT.md` §D.6).
   ⚠ The replay fixes what the file **is**, not what any judge **read** — no judge returned a hash.
   "The same definitions" is therefore **asserted, not guaranteed**, and the guarantee would not
   survive the next edit.

2. **Where no snapshot exists, "the file originally said X" cannot be evidence at all — only an
   event.** The documents on which this study's validity rests have no earlier copy anywhere: not a
   lost one, an absent one. A sentence of the form "the file changed from X to Y" may therefore be
   reported **only as an event** ("the author corrected the calibre label on 2026-10-30"), ⛔ never
   as evidence that an inconsistency was detected, because the comparison object does not exist.
   ⚠ This is not a hedge about confidence: softened to "we could not verify it", the sentence would
   read as a missing check, and the next reader would treat the event as a near-miss finding. We
   make no claim that any rewritten file contained an error.

3. **The slicing rule was ambiguous, and an ambiguous rule is not a rule.** One §2 block yields
   three hashes under three defensible conventions: 1-based lines 34–118 **without** the trailing
   newline gives `c21310b6…` (85 lines / 3,548 chars / 8,796 bytes); the same lines **with** it give
   `1dbee9f8…` (8,797 bytes); starting at line 35 gives `eee43419…` (84 lines / 3,530 chars /
   8,766 bytes). The full file is 19,148 bytes, `a409b01b…` (`[C111]`). Two records that agree on
   one of these agree on a **convention**, not on a number, and neither stored the convention that
   produced it. ⛔ We therefore do not report that we "reproduced" a value another party had
   recorded; we report that the rule was under-specified, and we now state the recipe with every
   hash.

4. **The Dice lens measures wording, not reasoning.** Ranking a coder's stated reason against all
   thirteen families' trigger texts separates "shares wording with its own family" from "shares
   none". It cannot decide whether the coder *reasoned from* that clause; the absolute scores are
   small because the strings are short (a median of 0.086 is not "close"), so a coder may simply be
   paraphrasing the family's wording. ⚠ The lens is also **not an independent judge**: it was built
   by parties already involved in this study, over the same records, so it is a second lens on one
   data set — not a third blind coder. What carries weight is the **gap between groups** (92.1% /
   median 0.0860 for trigger-read reasons against 46.2% / median 0.0000 for symptom-only ones),
   ⛔ not the 38/56 point estimate (`[C107]`); and the p sometimes quoted for this row (6.87×10⁻³⁶) is
   **nominal only** — the 38 strings are 28 records × 2 blind coders, not 38 independent
   observations (`[C110]`).

5. **The multi-incident recount is one reader's second reading, not a third coder.** An independent
   zero-label referee found a second incident in 5 of the 10 disputed records; expanding by incident
   moves the author from 0/10 to 2/10 and each blind coder from 7/10 to 8/10, and only #07 and #31
   are matched by nobody (`[C108]`). The five records are #18, #29, #33, #34 and #37, and the
   referee read 10 records chosen on the withdrawn all-40 calibre, so no distribution over all 40
   follows. The recount is a second label on one data set, not an independent third coder.

⚠ **Scope of the citation check — it runs in one direction only.** The check establishes that the
body points at nothing: all **153** distinct `[C##]` tags in this file resolve to rows of
`CLAIMS-EVIDENCE.csv`, 0 dangling and 0 rows uncited (re-measured 2026-11-01 by
`check_citations_20261030.py`, which prints `cited=153  uncited=0  dangling=0`; the same
check read 138 on 2026-10-31). It does **not**
establish that the ledger has no redundancy — the ledger is an evidence base, not an index, and no
reverse-completeness requirement was ever adopted, so two rows may still assert the same fact.

⚠ **This paragraph has now been overtaken twice, and the direction of the move is recorded so the
earlier readings stay legible.** At the 2026-10-30 reading it said 110 tags, 26 uncited and 1 row
cited nowhere (`C92`); `C92` was recomputed and landed in §6.7 on 2026-10-31, and the remaining 26
were landed on the same day at the sections named in Appendix B's last column, which is what takes
the uncited count to zero. The row count did not change *in that move*: 137 before, 137 after. (One
row, `C138`, was added later the same day for the CasCoD reference and is cited in §9; the ledger
therefore held 138 as of that day.) Nothing was deleted, and the only `claim_text` edited on 2026-10-31 is
`C74`, whose sentence was retracted in place — the band it called formula-less is `1.96 × sd × √2`
at §5.6 — because it asserted that a number had no formula when it did. The citation move was from
"asserted nowhere" to "asserted at a named
sentence", not from "in the ledger" to "gone".
⚠ **Overtaken again on 2026-11-01.** The ledger now holds **153** rows. The fifteen added after
the 2026-10-31 reading are `C139`-`C153`, each cited at the section where it landed (`C146`
records that the one face §7.7 had just called decidable is VOID under its own pre-registration,
and it retracts that sentence the same day; `C147` states the two design-time constraints a
replacement face would have to clear; `C148`-`C153` are the 2026-11-01 rotation, landed in
§5.8, §5.9 and §7.9).
⚠ Read this sentence as the bound on what was checked, not as a quality list — the same discipline
applied in limitation 1 (the replay fixes what the file *is*, not what a judge *read*). A ledger with
zero uncited rows is a **complete** ledger; it is not a ledger in which every row has been shown to
be load-bearing.

---

## 9. Related work

See `RELATED-WORK.md` for the full table and reading depths. In brief, the work sits at the
intersection of (i) construct-validity and contamination critiques of LLM benchmarks, (ii)
preregistration and negative-results arguments in ML, and (iii) distillation-specific findings.

Two external results bear directly on §7:

- **Wadhwa, Amir & Wallace, EMNLP 2024 (arXiv:2406.14511)** find that CoT-augmented distillation
  works even when the rationale is placed *after* the label, need not be coherent, and can be
  reduced to a few key tokens (`[C94]`). That is the external form of our `ratfmt_v3` reading: 216/240, equal
  to the label-only arm, exact p = 1.00 (`§5.6`). Our number does not refute theirs; it is what
  "the gain is surface form" looks like when the format is held fixed and the rationale is added —
  nothing moves. It also explains why our format face cannot be used as evidence of reasoning
  transfer.
- **CasCoD (Dai et al., EMNLP 2024, arXiv:2405.19842)** decomposes CoT distillation into rationale
  learning (q → r) and answer learning (q, r → a) (`[C138]`). The venue is stated from the ACL
  Anthology landing page and the OpenAlex DOI record, both fetched on 2026-10-31; the full text was
  not read, and the row says so. Our distillation face has no such decomposition:
  the trainer reads no soft labels and no KL, and `teacher_reference` is read by no trainer
  (`§2.2`, face 1). Their result is therefore a design we did **not** instantiate, and it is cited
  as the missing object, not as support.

A third reference supplied to us — "Reasoning Scaffolding", ICLR 2026, with the claim that a
skeleton of *erroneous* chains still yields +30.1% — could not be verified (`[C95]`). The arXiv identifier
given to us, 2502.00330, resolves to a different paper ("From Few to Many", BRIDGE). The ICLR 2026
paper of that title exists under OpenReview `FcuJY1dK7s`, but no full text was retrievable in this
session and the +30.1% figure was **not located**. It is therefore not cited in this draft; see
`RELATED-WORK.md` §E for the correction record.

---

## 10. What this paper does not claim

- Not that the protocol improves model quality. No arm has been shown to beat a baseline on a
  pre-registered criterion.
- Not that any arm has surpassed its teacher in financial capability. Four student legs do beat
  the teacher on tc1095 by 226 to 255 items at an exact two-sided McNemar `p` below 10⁻⁶¹, but
  96% to 106% of each margin is one `args_any` block on which the teacher scores 59.2%; off that
  block none of the four is distinguishable from the teacher, and the face is 1,095 of 1,095
  `tool_call` items (§5.8, `[C148]`). Nor that any capability face is usable: of the repository's
  10,636 non-`tool_call` items, 0 can enter a capability verdict under the faces' own rules
  (`[C149]`).
- Not that the four classes are exhaustive, or that the classifier has useful precision (`[C62]`).
- Not that the tool-execution face registers anything about a student. No student arm was run on it,
  and on this apparatus its own gate — six of eight constructs admissible — cannot be reached, because
  three of the six decidable constructs have no measurable denominator (§5.12, `[C172]`, `[C173]`).
- Not that fifteen is the right number of lifecycle faces, or that the list is derived rather than
  stipulated.
- Not that any number here replicates outside one machine.
- Not that criterion-precedes-run fails across the sixteen rows. It has an object on **eight**: two
  pass, three are incomplete, three fail; two are unchecked and six have no judge artifact at all
  (§3.7). Nor that it is established on sixteen.
- Not that "frozen" here means protected. Nothing in this repository is under version control
  (§3.6); the word is used only in the sense of an ordering claim.
- Not that the training-science mapping is a theory. It is a device for making absences countable,
  and it is judged by whether the counts check out.

**[GAP]** The other items above carry claims that no row in `CLAIMS-EVIDENCE.csv` asserts, so none
is tagged:

- [GAP: "Not that the protocol improves model quality" — the pre-registered gate of §5.7 has no
  ledger row, and §5.7 has zero rows in the CSV.]
- [GAP: "fifteen is the right number ... derived rather than stipulated" — the nearest row, C05,
  is `verified=false` (inferred) and on its own text addresses a different claim (that three counts
  must not be subtracted).]
- [GAP: "Not that any number here replicates outside one machine" — C49 records the single 8 GB
  device; no row asserts non-replication.]
- [GAP: "criterion-precedes-run ... two pass, three incomplete, three fail; two unchecked, six with
  no judge artifact" — §3.7 has zero rows in the CSV, so its counts have no ledger anchor here.]
- [GAP: "'frozen' here means protected; nothing in this repository is under version control" — no
  row records the untracked, no-remote state.]
- [GAP: "the training-science mapping is not a theory" — no row asserts this; it is a statement
  about the programme's own framing.]

## 11. Discussion

**What the contribution is.** Not a result about a model, and not a better training recipe. It is
an audit that can be run against a lifecycle report: a list of faces, a predicate per face for
what counts as measured, and a rule that a face is admitted only if the paper can name a producer,
a judge, and a path that could come back red. Run against this programme it returned a majority
absence — thirteen of the fifteen faces at the 2026-10-30 reading, eleven as of 2026-10-31
(§4; `[C116]`) — and it returned it about the programme that built
the instrument.

**The taxonomy is offered as a checklist, not as a finding.** The six shapes of §4.6 are the forms
the absence took here, sorted by what is missing and then re-sorted by who has to act; the second
sort exists because the first is easy to make tautological, and it overturned the first on exactly
one face (`[C116]`). Whether the same six shapes recur elsewhere is an open question, and the instrument that
would answer it is this one, applied by someone else. This paper does not supply that.

**The methodological claim is the one we are most confident in.** A criterion is worth what it can
survive. Three devices here are of that kind: the (B) check, which asks whether a row has an
object at all rather than whether it is measured (§3.7); the calibre discipline of §7, which
refuses to quote a number without the rule that produced it; and the pre-registered gate of §5.7,
which fixed a threshold and, beside it, the sentences its author would not be allowed to write
afterwards. The last of them returned a negative, and the negative is legible precisely because
nothing about it was decided after the fact.

**Why the failures are in the body.** Six of the programme's own findings are narrowed or
withdrawn in §6, and the four defect predicates fail their own blind validation in §6.5 (`[C62]`). A
framework that only ever produced confirmations would not be an instrument; it would be a
vocabulary. Keeping them costs the paper claims it could otherwise have made, and buys the
property that what it does claim has been through the same check.

**What would change our mind.** Three things, in increasing order of difficulty: a face this audit
calls absent that someone demonstrates is measured — the audit's own definition of measurement
would then be wrong; a lifecycle claim of the programme's that survives a fresh build of the
artifact it cites, which would show the gap class is narrower than reported; and an audit of this
paper by an instrument this paper did not write. The third is the one that would count.

**[GAP]** Three counts in this section are enumerations or cross-section counts, not
measurements, and no row in `CLAIMS-EVIDENCE.csv` asserts them:

- [GAP: "Six of the programme's own findings" — this counts the six subsections of §6; no ledger
  row carries the count.]
- [GAP: "Three devices here are of that kind" — an enumeration of the (B) check, the calibre
  discipline and the pre-registered gate; no ledger row carries it.]
- [GAP: "Three things, in increasing order of difficulty" — a forward-looking list of what would
  change the authors' mind, not a reading, and with no ledger row.]

The pre-registered gate of §5.7 is described here but has zero rows in the CSV; its result is
reported in §5.7 and is not re-counted in this section.

---

## 12. Limitations

§8 states the threats to the validity of the claims made here. This section states what the
instrument cannot reach even when it works.

**Scope.** All of it is one machine with a single 8 GB device (`[C49]`), a single 7B model
family — a figure inferred from the configuration `[C49]` records, not measured here — one
corpus, and one harness. Nothing in the protocol depends on those choices; nothing here shows the
results survive changing them.

**Granularity.** The reachability census finds call sites by name: it walks every `.py` and `.sh`
file and counts the files that name an identifier. A path that serves a face under a name nobody
listed is invisible to it, and its silence then reads as absence. Every "no entry" in §4.4 is a
statement about the names searched, not a proof about the repository, and the same caveat applies
to the negative side of the (B) check.

**Resolution of the decisive cells.** The gate of §5.7 turns on a 33-item cell against a floor of
24, its defeater on a five-item family, its harm check on seven items. Sizes like these can see a
large effect or a systematic break and little else. §7.5 makes the general point: an MDE is a
property of the design. A difference that fails at this size has not been shown to be absent; it
has been shown not to be large enough to see.

**Undecidable is a third state, and it does not close itself.** One gate of the last run remains
undecidable because its arm was still being written when the verdict was computed (§5.7). The
record says neither pass nor failure, and it will say the same thing in six months unless someone
re-runs it. Reporting three states is more honest than reporting two, and it is also more work to
keep current.

**Time.** Several readings here are point-in-time: a step count, a file's existence, a hashed arm.
They were true when read, and they are not properties of the apparatus. §8's "reliability of the
record" says what happens to line references; this paragraph says the same about measurements.

---

## Appendix: reproduction

All sixteen commands were run on 2026-10-30 from the repository root with
`python -X utf8` (Python 3.14.6). **All returned rc = 0.** `[C96]` The machine was zero-GPU for every one
of them.

```
python -X utf8 docs/llm-lifecycle-paper-20261029/repro_negcontrols.py
python -X utf8 docs/llm-lifecycle-paper-20261029/repro_decode_table.py
python -X utf8 scripts/_lifecycle_formalism_conformance_20261026.py
python -X utf8 scripts/_ledger_checklist_20261029.py --selftest
python -X utf8 docs/marathon/four_arm_verdict.py --selftest
python -X utf8 docs/marathon/a5_llm_instantiation.py
python -X utf8 docs/llm-lifecycle-paper-20261029/score_blind_20261029.py logs/tmp/_mc4/r2_d2_20261029/CODER_OUT_FLAT.jsonl
python -X utf8 docs/llm-lifecycle-paper-20261029/decompose_blind_20261029.py
python -X utf8 docs/llm-lifecycle-paper-20261029/check_rollup_precedence_20261029.py
python -X utf8 docs/llm-lifecycle-paper-20261029/verify_d3_quotes_20261029.py
python -X utf8 docs/llm-lifecycle-paper-20261029/verify_d3_quotes_20261029.py --class D1
python -X utf8 docs/llm-lifecycle-paper-20261029/falsify_markdown_hypothesis_20261029.py
python -X utf8 docs/llm-lifecycle-paper-20261029/recompute_c1_3_20261029.py
python -X utf8 docs/llm-lifecycle-paper-20261029/verify_two_ruler_rank_flip_20261029.py
python -X utf8 docs/llm-lifecycle-paper-20261029/recompute_cluster_checks_20261029.py
python -X utf8 docs/llm-lifecycle-paper-20261029/recompute_caller_census_20261030.py
```

The sixteen commands above are re-run in one step by
`python -X utf8 docs/llm-lifecycle-paper-20261029/run_all_claims.py`, which prints the interpreter
and the date before anything else, then one `rc` per command, then
`SUMMARY executed N of 16 | skipped M | non-zero K`. A skipped command is reported
separately from a passing one, and the runner exits non-zero on either. It also refuses to run
under any interpreter other than 3.14, and refuses unless its list and the commands in this appendix
are the **same set** — it compares them in both directions, so a command added here but not there fails
just as loudly as one added there but not here, and the list cannot drift either way. Every refusal path
was exercised on 2026-10-30: 3.11.9 ⇒ `REFUSING` rc=3; one command added to the list, and separately one
command swapped at equal count so that only the set comparison could catch it ⇒ `REFUSING` rc=3 in both
cases; a second fenced command block ⇒ `REFUSING` rc=3; a command not of the form
`python -X utf8 <script>` ⇒ `REFUSING` rc=3 before anything runs; every command unlocatable ⇒
`SUMMARY executed 0 of 16 | skipped 16`, rc=2.

The sixteen rows — the fifteen faces plus the meta-face — are covered by a separate, same-shaped table in
`docs/llm-lifecycle-paper-20261029/LIFECYCLE-FACES.md`: one row per face, with the face's recorded
verdict, the artifact that judges it, and the `rc` and key output line of a command that re-runs it
today. Its entry point is `python -X utf8 docs/llm-lifecycle-paper-20261029/run_lifecycle_faces.py`,
which prints one block per face and then `SUMMARY faces 16 | rows 16 | with-artifact 4 | artifact
runs 5 | OK 2 | RED 1 | UNDECIDABLE 2 | SKIPPED 0 | key-miss 0`. The runner's own exit code reports
only whether all sixteen rows were produced — not whether any face passed — because collapsing those
two into one signal would make a red judge indistinguishable from an incomplete table. Faces whose
judge artifact cannot run for want of data are marked `RUNTIME-BLOCKED` with the artifact's own
sentence as the reason, and faces awaiting the D2 arm are left blank as `PENDING-D2` rather than
pre-filled. Four faces name a judge artifact at all; the other twelve have no artifact that would go
red — two carry a `实测` verdict, six are half-measured, two are closed for want of an object, one is
partial, and one is held pending — and the table says so in a column rather than in prose.

Re-run on **2026-11-01** from the repository root, the same command prints its own transcript:
`INTERPRETER 3.14.6 at C:/Users/<USER>\AppData\Local\Python\pythoncore-3.14-64\python.exe`,
`WHEN 2026-11-01T14:05:48`, and the last line `SUMMARY executed 16 of 16 | skipped 0 | non-zero 0`,
with exit status 0. The fenced block above is the recipe; the numbers a reader gets are their own
run's, and these are the ones this copy of the text was read at. No `[C##]` tag is attached
because the evidence is the command itself, two paragraphs up.

---

## Appendix B: ledger rows not asserted in the body

`CLAIMS-EVIDENCE.csv` holds **153** rows, and **all 153** are now cited by a bracketed tag
somewhere in this file. The check that produces that count (`check_citations_20261030.py`)
prints, on 2026-11-01, `rows=153  cited=153  uncited=0  dangling=0`; it read 138 on
2026-10-31. It is the same checker, on the same denominator, that printed `uncited=26` before
the 2026-10-31 landing pass. The table below is retained because it is the
accounting of the 2026-10-30 citation round, not because any row in it is still unasserted; the last
column now names the paragraph in which each row is asserted.

The round's history, so that the numbers can be read against each other. At its 2026-10-30 close the
figures read 114 / 82 / 32 — and the 114 was already stale, because the ledger held 116 rows then
(`C115`–`C116` had been added without updating the header). The 21 rows added for §5.7 and §3.7 on
2026-10-31 are all cited; `C92` was recomputed and landed in §6.7; and the remaining **26** received
tags in the body on 2026-10-31, which is what takes the uncited count to zero. Of the 40 rows
uncited at the start of the round, 8 received a tag at a named sentence (`C02`, `C30`, `C46`, `C71`,
`C93`, `C94`, `C95`, `C96`) and the other 32 are the rows below. **Nothing was deleted and the ledger
was not edited.**

⚠ **Row count of the table below: 31** — the 26 landed on 2026-10-31, plus **5 — `C54`, `C68`,
`C69`, `C107`, `C108` — that had already received tags** (at `:1100`, `:1108` ×2, `:1323`, `:1330`)
and are kept here so the round's 40-row accounting still closes. ⛔ Read the last column as *where the
row is now asserted*, not as a suggestion: the whole table is historical.

⚠ **Fourteen of the 26 landed in a section other than the one their ledger `section` field names.**
The ledger field was **left unchanged**, so a count computed against the old fields is still
reproducible; the landing section is the last column. The fourteen: `C25` (§3.1 → §3.5), `C47`
(§3.6 → §3.3), `C51` (§5.6 → §6.6), `C55` and `C61` (§4.4 → §3.2), `C59` and `C60` (§4.4 → §6.5),
`C63` and `C78` (§4.4 → §5.4), and `C72`, `C73`, `C77`, `C81`, `C84` (§4.3 → §5.3). Each move is a
content judgement, not a bookkeeping one: a §4.3 or §4.4 label cannot host a model comparison, §5.6
cannot host a ban-column tally, and `C47`'s drift test is the same incident as `C17`, which is
asserted in §3.3.

⚠ **The ids below are plain text, not `[C##]`, on purpose.** The reverse count is a count of
bracketed tags. A bracketed id here would be counted as a citation and would drive the measured
count to zero while the body had gained no assertion — the gauge would be closed by the sentence
that closes it. The check (`check_citations_20261030.py`) is fed a known-bad body in both
directions for the same reason.

| id | ledger § | what the row records | reason | nearest body paragraph |
|---|---|---|---|---|
| C08 | §2.2 | the corpus face's absent-entry verdict rests on an exhaustive flag scan of the Python tree; the only `--repeat` flags control sampling, not corpus multiplicity | statistic | §2.2 (caller census) |
| C09 | §2.2 | a coverage assertion is live rather than documentary: adding one more closed row turns the self-test red | history | §2.2 |
| C15 | §3.3 | the first version of the conformance checker reported three false positives because bare filenames were resolved against the repository root | history | §3.3 |
| C16 | §3.3 | a downstream snapshot was once edited to match an aspiration and rolled back; editing the snapshot does not edit the source table | history | §3.3 |
| C17 | §3.3 | two gates were satisfied by the claim they checked (a zero-dose test read the producer's self-report; a drift test was vacuously true on an empty table) | history | §3.3 |
| C19 | §3.3 | the checklist is deliberately non-blocking — it prints questions and never returns non-zero, because a visible threshold is optimised against | history | §3.3 |
| C25 | §3.1 | nine further defects were reported by a sub-agent, none independently verified, and are barred from use as conclusions | history | §3.5 |
| C31 | §3.3 | the extra-faces gate refuses "no producer" as a declaration: an absent item must carry a case id that resolves in the closure ledger | history | §3.3 |
| C32 | §3.3 | a new table that reused an existing case id silently rerouted another gate's feed target | history | §3.3 |
| C39 | §2.1 | the programme states, in its own table, which parts of the athletics analogy transfer and which would mislead | doc | §2.1 |
| C40 | §2.1 | the programme classifies itself as still in its base period because one run's completion estimate was wrong by 15 hours | history | §2.1 |
| C43 | §3.6 | the launcher gate refuses in both directions: 999 h passes, 0.01 h fails, a borrowed rate table fails | history | §3.6 |
| C45 | §3.6 | the lifecycle gate itself runs green on the current tree | history | §3.6 |
| C47 | §3.6 | a drift test vacuous on an empty table became an explicit not-applicable state, and the report prints that this is not a pass | history | §3.3 |
| C51 | §5.6 | the ban column's label distribution over the 16 faces is 2 / 2 / 4 / 7 / 1 (sum 16) | statistic | §6.6 |
| C54 | §4.4 | the four classes as executable predicates fire on 4 / 16 / 1 / 31 blocks of a 124-block sample (applicable denominators 5 / 24 / 2 / 56) | statistic | §6.5 |
| C55 | §4.4 | the D1–D4 definitions sent to the blind labeller are frozen in one file (Chinese original); §3.2 is a translation of it | doc | §3.2 |
| C59 | §4.4 | D1 fires on 5 of 124 blocks (4.0%, Wilson 1.7–9.1%) and D3 on 2 (1.6%, 0.4–5.7%) | statistic | §6.5 |
| C60 | §4.4 | the control pool is one block for D1 and one for D3, so agreement there is a per-block disagreement list, not a coefficient | statistic | §6.5 |
| C61 | §4.4 | D4's `clear` is deliberately the strict form — state both bases, then show they match or declare them incomparable | doc | §3.2 |
| C63 | §4.4 | the labeller's file-level precedence and the frozen rollup's differ on exactly one of 41×4 = 164 values (001102/D4) | statistic | §5.4 |
| C68 | §4.4 | all 32 D3 `na`→`clear` records carry a quotation that exists in the source block (30 byte-identical, 2 markup only, 0 absent) | statistic | §6.5 |
| C69 | §4.4 | the 24 D1 `na`→`hit` records; 56 checkable quotations across D1 and D3, 0 fabricated | statistic | §6.5 |
| C72 | §4.3 | the base artifact is a single greedy decode and the teacher a majority vote over three samples ⇒ the comparison is not same-budget | statistic | §5.3 |
| C73 | §4.3 | on the third-vote calibre the base names `query_iwencai_stocks` in 49 failures and the teacher in 112 of its 113 | statistic | §5.3 |
| C77 | §4.3 | deleting each arm's declared-distractor failures gives two opposite significant conclusions (145 items, p = 2.43e-6; 191 items, p = 2.05e-11) | statistic | §5.3 |
| C78 | §4.4 | the pre-registered support rule and merge condition condition on "agreement" without naming the statistic, and the 0.15 threshold names no comparison | statistic | §5.4 |
| C81 | §4.3 | by direction, the teacher calls `query_iwencai_stocks` where another tool was expected on 188 of 312 failures (base 84/616, student 0/211) | statistic | §5.3 |
| C84 | §4.3 | the K set is defined on the teacher's raw call; student 744 vs teacher 783, and the industry-slot split (504 vs 402 items) | statistic | §5.3 |
| C107 | §5 (Threats) | on 28 clean-frame records, 38 of 56 stated reasons (67.9%) name a listed trigger of their own family verbatim | statistic | §8 limitation 4 |
| C108 | §5 (Threats) | a zero-label referee found a second incident in 5 of 10 disputed records; expanding by incident moves the author 0/10 → 2/10 | statistic | §8 limitation 4 |

**Reason codes.** `history` — an incident in the apparatus's own record, which this paper reports
only where it is load-bearing; the body does not narrate it. `statistic` — a number that bears on a
body claim but is not quoted there; the nearest such paragraph is named. `doc` — a statement about a
source document's content that is not reproduced here.

⚠ This table is **not** a defect list and **not** a claim that none of these rows belongs in the
body. It records where each row stands after the 2026-10-30 round. Whether the paper's argument
should absorb any of them is a judgement that round did not make.

Re-derive the counts with
`python -X utf8 docs/llm-lifecycle-paper-20261029/check_citations_20261030.py`
(prints ledger rows, bracketed tags, dangling, uncited with its denominator, and the sibling-document
split; `--selftest` runs the two-direction known-bad cases).

**[GAP]** No bracketed `[Cnn]` tag is added in this section, and that is deliberate rather than an
oversight. The opening paragraph states that a bracketed id here would be counted as a citation and
would close the reverse-count gauge without the body having made an assertion. A section whose job
is to list rows rather than assert them therefore cannot carry a tag without corrupting the count it
exists to report; the status tool will keep reporting it as in progress, and that reading is correct
for this section's design.

- [GAP: "holds **153** rows ... all **153** cited ... **0** uncited" — these are meta-counts of
  `CLAIMS-EVIDENCE.csv` itself and have no ledger row: a row asserting the ledger's own arity would
  have to change the number it asserts. They are not stale — they were re-measured with
  `check_citations_20261030.py` on 2026-11-01 (the tool prints `rows=153`, `tags_distinct=153`,
  `cited=153`, `uncited=0`, `dangling=0`); the same reading was 138 on 2026-10-31. The 137 in the
  two readings below is the count before `C138` was appended on 2026-10-31. ⚠ This note has been superseded twice and both earlier
  readings are kept so that the direction of travel is legible: at the 07:30–07:39 reading, before `C92`
  landed in §6.7, the tool printed 110 tags / 27 uncited; at the 08:50–08:59 reading, after `C92` landed,
  111 / 26; after the 2026-10-31 landing of the remaining 26 it prints 137 / 0. ⚠ An earlier version
  of this note cited `PAPER-STATUS-20261031.md` for 116 rows / 84 cited / 32 uncited; those figures
  described the 2026-10-30 ledger and are superseded, not contradicted — the 84 was never recomputed
  by this session and must not be quoted as a measurement. ⚠ Superseded once more on
  2026-11-01: with `C139`-`C153` added and each cited, the tool prints 153 tags / 0 uncited.]

