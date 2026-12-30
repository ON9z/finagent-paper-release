# §3 Results — draft 2026-10-30

> ⚠ **草稿。⛔ 不是 `PAPER-DRAFT.md`**（本轮边界：⛔ 不动那份）。粘进去之前必须再过一遍引用。
> **锚**：`FACES-COVERAGE-MATRIX-20261030.md` §1（三值合计由 `check_matrix_tally_20261030.py` 数出，rc=0）。
> **写这条正文遵守的两条硬规矩**：
> ① 只有 `recomputed` 的数可以写成断言；`reprinted` 的一律写成 **"the repository records … (no rerun command)"**。
> ② ⛔ 不出现 "we measured" 修饰任何 `reprinted` 的数。
> **收尾位置**：本稿写到 §3.6「缺口」结束就停，⛔ 没有 Discussion / Limitations。
> **分母**：本稿用 **P15**（论文 §2.2 的表）⇒ 缺口 **13/15**（team-lead 2026-10-30 裁决）。
> 另一套 T15 的 12/15 在 §3.1 同一段里点名，⛔ 不作脚注埋掉。

---

## 3. Results

### 3.1 The gap is the result

We applied the framework to a single repository and counted, face by face, whether the
number the paper prints for that face can be **recomputed** from an artifact. Of the fifteen
lifecycle faces **of §2.2**, ten have a reading that a command recomputes today (`recomputed`),
five have a number that exists only as prose (`reprinted`), and none has no reading at all. The
three values are not a refinement of a boolean; collapsing them would let five faces that would
**not** turn red if the artifact changed look as hard as the ten that would.

```
recomputed 10 · reprinted 5 · no 0 ⇒ 15 / 15
```

The headline is not the 15/15. It is that **thirteen of the fifteen faces carry a gap**: for
thirteen faces there is a named object that does not exist, and until it exists the face's
reading cannot turn red. §3.6 states the gap; §3.2–3.5 give the readings that do exist.

> ⚠ **Which fifteen, and why this one.** The denominator is §2.2's own table: it includes
> `部署` and excludes the meta-face `设计`, so that §3 and §2.6 count the same rows. The task
> list's fifteen are the other set — they include `设计` and exclude `部署` — and under that set
> the same procedure gives **12 of 15** (recorded as the T15 caliber in the coverage matrix,
> §7.6). Both numbers are correct for their own set; ⛔ they are never subtracted or converted
> into one another. The **three-valued tally is the same under either set**, because `部署` and
> `设计` are both `recomputed`, so only the gap count moves: **12 ↔ 13**. This section reports
> the §2.2 set throughout: 13 of 15.

**What kind of reading the ten `recomputed` faces actually have.** Sorting them by what the
number measures, not by face name:

| kind of reading | faces | faces | arm pairs |
|---|---|---|---|
| a **treatment** reading — one variable is moved | inference/decoding · quantization/compression · hardware/topology · deployment | 4 | **3** |
| an **apparatus bound** — a computed reachable limit | corpus construction | 1 | 1 |
| a **file or apparatus count** — not measuring the model | evaluation/curriculum | 1 | 1 |
| an **absence registration** — the reading *is* "there is nothing here" | alignment/RLHF · multimodality · safety/guardrails · serving/observability | 4 | 1 run, 4 lines |

**Fifteen faces, ten `recomputed`, three same-run arm pairs.** The number to carry out is the
last column, not the face count. Two of the three pairs answer the **same question** — does
`nf4` cost accuracy — on two different artifacts (`M`, n=203; `B`, n=32), so the evidence
supports **two independent treatment questions**, not three: the decode-budget ladder and the
precision question. The precision question is the only number standing on three faces
(quantization, hardware, deployment), and on deployment it is a precision reading, not a
deployment one — which is why deployment still carries a gap in §3.6.

⚠ **This table changed with the denominator.** Under the task-list set it read
`treatment 3 faces / 2 pairs`, `file-or-count 2 faces`, and no deployment row. The swap is
`design → deployment`: `design` is not in §2.2, `deployment` is, and both are `recomputed`.
Recomputing is the point — carrying the old row over would have left `treatment 3 faces` and a
`design` row on a set that no longer contains `design`.

### 3.2 The three arm pairs behind two questions

**Reading 1 — decode budget.** Accuracy as a function of the number of decode steps, same
adapter, same ruler, 224 items per arm:

| k | correct | accuracy |
|---|---|---|
| 16 | 21 | 0.0938 |
| 24 | 158 | 0.7054 |
| 32 | 186 | 0.8304 |
| 48 | 201 | 0.8973 |

`total gain k=16 -> k=48 : 180 items`; 76% of that gain arrives in the single step 16→24.
The per-item flips are clustered, not independent: 19 skeletons, 17 up, 0 down, p = 1.5×10⁻⁵.
The denominator is 224 items per arm over 19 clusters, and the test is at cluster level —
a per-item test on the same data would be the wrong caliper.

**Reading 2 — adapter precision.** Two arms of one run, same artifact:

```
M_bf16 167   M_nf4 145   n 203
```

This single pair is the reading for **two** faces — quantization/compression and
hardware/topology — because the hardware face's precision half asks the same question the
quantization face asks. Counting them as two readings would double-count one experiment.

**Reading 3 — the same question on a smaller probe.** A second artifact,
`probe_eval.json`, carries its own same-run pair:

```
B_bf16 28   B_nf4 25   n 32
```

It is the only number on the **deployment** face, and it does not measure deployment: it
measures the same precision question as reading 2, on a smaller probe. So the pair count is
three but the question count is two — and on deployment the answer is a quantization result
standing in for a serving one, which is exactly the gap §3.6 records.

We do not add across artifacts: `B_*` and `M_*`/`R_*` are different runs, and a pair that
mixes them (e.g. `B` against `M`) is not same-run evidence. Each pair above is same-run
*within* itself.

### 3.3 Apparatus bound and apparatus counts

**Corpus construction.** On this apparatus "change the repetition rate at a fixed step count"
has a measurable headroom. The step count is `floor(3n/16)` for a corpus of `n` rows, so
holding the printed step count at 227 admits exactly `n ∈ [1211, 1215]`; against the baseline
of 1212 rows the largest displacement is

```
3 rows / 1212 rows = 0.2475%
```

Two notes on that number. Its denominator is the row count of the frozen corpus file, measured
here rather than inferred. And it survives the step-count discrepancy the repository records:
the printed count is a floor while the loop also steps on the tail batch, so the *true* count
is one higher — but it is 228 for all five admissible `n`, so the window is the same under
either caliper.

**The meta-face `设计` (outside §2.2's fifteen).** It is not one of the fifteen rows, so it is
not in this table's denominator; it is reported here because it is the one row whose object is
the register itself, and its two counts must not be merged. Both recomputed:

```
判据：none=9 · partial=2 · present=5 · unparsed=0        (sums to 16)
judge_present=5  judge_files_named=4  judge_files_missing=0
```

The first says five rows carry a criterion; the second says four of those five name a file
that resolves on disk. Neither says anyone runs the file.

**Evaluation/curriculum.** The reading here *is* a failure to compute:

```
❌ 缺 13 件 (first six: s20261017_L31 …) ⇒ rc=2
```

The design is instantiated; the measurement is not. A face whose recomputed reading is
"cannot decide" is still a recomputation — it is the one kind of face where the paper's own
claim and the instrument's refusal are the same sentence.

### 3.4 Absence registrations

Four faces have, as their content, a `NOENTRY` line — one run, four lines, not four
independent measurements:

```
对齐/RLHF    偏好数据/β/KL          — no preference MDP, no RLHF apparatus
多模态        模态配比              — corpus and model are text-only
安全/护栏     拒答阈值/策略          — no reward model, no refusal evaluation apparatus
服务化/观测   吞吐/延迟              — an HTTP client exists, a timer does not
```

⚠ **the four lines above are paraphrases** — the literal `NOENTRY` strings are in the matrix
§1 and §1-bis, and must be substituted verbatim before this is pasted. A paraphrase in a
results section is a claim about a string we did not quote.

One of these four is only half empty. For safety/guardrails the *threshold* axis has no entry,
but a refusal axis has both an object and a recorded measurement. The repository records it as
12 items, 12/12 in both arms (`§复核㉚` in the reachability census); **there is no rerun
command that produces that number**, and it is not a claim row in the evidence ledger. We
therefore do not assert it here as a reading — only record that it exists.

### 3.5 Five faces where the number is only on paper

For five faces the paper prints a number and the repository records it, but **no rerun command
reproduces it** — changing the underlying artifact would not turn anything red:

| face | what the repository records |
|---|---|
| distillation | 0 hits for `logits` / `kl_div` / soft labels across both trainers |
| architecture | two config tiers differ on six fields at once |
| context/memory | `COLINEAR`; five fields co-vary with `seq` |
| retention / anti-forgetting | `L0 45/48 · L16 43/48 · L31 36/48 · L48 39/48` — **one of six seeds ⇒ a direction, not a verdict** |
| versioning | `R_nf4 vs M_nf4 n=203 28:11 p=0.009475` |

These are the faces where "the record says X" and "we can re-derive X" come apart. That gap is
itself part of the result: the five are exactly as citable as the ten, right up to the moment
someone changes the artifact they cite.

### 3.6 The shape of the gap

Thirteen of the fifteen faces carry a gap. Grouped by **what is missing**:

| shape | what is missing | faces | n |
|---|---|---|---|
| **A** a ledger row only | the reading exists; the bookkeeping does not | safety/guardrails | 1 |
| **B** a rerun entry point | the fact is on paper; the command that recomputes it is not | distillation · versioning | 2 |
| **C** wiring or a switch | the component exists but serves another face, or is a preset with no flag | architecture · context/memory | 2 |
| **D** a piece of measured code or an instrument | the path exists, the code or the timer does not | corpus construction · serving/observability · **deployment** | 3 |
| **E** data, artifacts or compute | no code change; one run or one batch of artifacts | evaluation/curriculum · retention · hardware/topology | 3 |
| **F** an entire direction | data, code and apparatus are all absent; we cannot name a file | alignment/RLHF · multimodality | 2 |

```
1 + 2 + 2 + 3 + 3 + 2 = 13
```

`deployment` sits in **D** for the same reason `serving/observability` does: the two faces are
missing the *same* object — a timer on the serving path. Counting them as two different
shapes would describe one absence twice.

Grouping by "what is missing" risks a tautology — classifying by absence and then announcing
that most of what is absent is code. We therefore reclassified the same thirteen faces on an
**orthogonal** axis, by **who has to act**:

| who acts | faces | n |
|---|---|---|
| write documentation only — the ledger row's command already exists on disk | **none** | **0** |
| write an instrument — a new command or wiring, without touching the system under test | distillation · versioning · architecture · safety/guardrails | 4 |
| change the system under test | context/memory · corpus construction · serving/observability · **deployment** | 4 |
| both new data and a new code entry point | alignment/RLHF · multimodality | 2 |
| produce data or artifacts, no code change | evaluation/curriculum · retention · hardware/topology | 3 |

```
0 + 4 + 4 + 2 + 3 = 13
```

The two axes disagree on exactly one face, and that disagreement is the finding. Under the
first axis, safety/guardrails is the single face that needs only a ledger row. Under the
second axis it needs a ledger row **and** a command: a claim row is a number plus a
`source_cmd`, and no command on disk emits that 12/12. The intersection is empty.

> **None of the thirteen gaps can be closed by writing documentation.**

This is a stronger statement than the one the face-by-face classification first suggested, and
it is the reason we report both axes rather than the more flattering one.
