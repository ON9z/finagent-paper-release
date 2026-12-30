# ID-NAMESPACE — the two evidence files share one id namespace

**Declared 2026-10-30.**

| file | rows | id range | role |
|---|---:|---|---|
| `CLAIMS-EVIDENCE.csv` | 189 | `C01`–`C189` | **authoritative** ledger; column `claim_text` holds the full sentence |
| `EVIDENCE.csv` | 85 | `C01`–`C85` | upstream source for the same 85 sentences; column `paper_sentence` |

## Rules

1. **One id = one sentence.** `C01`–`C85` denote the same sentence in both files; `C86`–`C96`, `C97`–`C106`,
   `C107`–`C111`, `C112`–`C116`, `C117`–`C137`, `C138`–`C160`, `C161`–`C179`, `C180`–`C181` and
   `C182`–`C189` exist only in
   `CLAIMS-EVIDENCE.csv` (11 rows added by the first repair, 10 by the §2.2 pinning pass, 5 by the
   validity-review pass, 5 by the two reproduction/tally rounds, 12 by §5.7, 9 by §3.7, 23 across
   §3.3/§3.6/§4.6/§5.3/§5.8–§5.10/§7.7–§7.9/§9, 19 by §5.12, 1 by the three-arm rescore, 1 by the
   third-mechanism paragraph, 6 by the 2026-11-02 marathon face audit and 2 by the same day's
   seed-versus-corpus power analysis —
   104 CLAIMS-only ids in total; 85 + 104 = 189 checks against the row count, and both numbers were
   re-read from the CSV on 2026-11-02 (`len(rows)` = 189, `rows[-1]` = `C189`), not carried forward).
   No id is ever reassigned.
2. **`CLAIMS-EVIDENCE.csv` is the superset and the one to cite.** It carries all 85 upstream rows
   plus C86–C137. `EVIDENCE.csv` is *superseded for citation*, not deleted: it remains the
   read-only record of where the 85 sentences came from.
3. **Full text only.** `claim_text` is always the complete sentence. A short form, if one is ever
   needed, goes in a separate `claim_short` column; overwriting `claim_text` with a truncation is
   forbidden. Any new column is appended, never inserted.
4. **New rows continue upward.** Next free id after **C189** is **C190**. ⚠ This is an
   **instruction**, not a description: it is read and executed by the next writer, so it must be refreshed
   whenever rows are added. ⚠⚠ Ids can be **allocated before they are merged** (C186–C187 and
   C188–C189 were, both on 2026-11-02 — see *Reserved ids* below). The writer scripts assert `new ids == max+1` **against
   `CLAIMS-EVIDENCE.csv` only**, so that assertion **cannot** see a collision with an id reserved in a
   staging file: when `CLAIMS-NEW2.csv` (or any successor staging file) is non-empty, check **its** `max`
   too. A reservation this file does not name is exactly the stale instruction described in the next two
   sentences.
   (It last read "after C106 is C107" while C107–C111 already existed — five ids would have collided.)
   ⚠ **That is not a one-off.** On 2026-11-01 this file read "next free id after C137 is C138" while the CSV
   actually ended at **C160**, and the table above read 137 rows against a real 160 — the instruction had been
   stale for 23 ids. Both numbers above were re-read from the CSV on 2026-11-01 (`len(rows)` and `rows[-1]`),
   not carried forward, and the writer script now asserts `new ids == max+1 …` before it appends, so a stale
   instruction here fails loudly at write time instead of silently colliding.
5. **`verified` describes the evidence, not the pointer.** `true` = this row's own `source_cmd` was
   executed and its output carried what the claim asserts. For a row whose claim states numbers, each
   number is either printed or accounted for in `status` — a date, a cross-reference (C62's `64` is
   the text `see C64`), a value derived from the output (C12's 0.25% is 3/1212 from `[1211…1215]`), or
   a line address inside the command itself (C86's `3815`/`3835`/`8686` are `sed` addresses). For a
   prose row, the printed passage is
   the one the claim summarises. No row is `true` on the strength of a quotation: of the **35** rows
   whose `source_cmd` begins with `sed`, and the one further row that runs `sed` after a `python`
   command (C53), none has a quoted span of 20 characters or more — they all paraphrase.
   `false` = no execution of its own backs the row, and
   `status` names why in its prefix — `cited-resolvable:` (text located, result not re-derived),
   `RE-READ ONLY:` (lines printed, the measurement behind them not re-run), `UNRESOLVED-CITATION:`,
   `RUNTIME-BLOCKED:`. A command that merely **exists** is not a verification: until 2026-10-30 two
   rows read `see Appendix` / `see C14` and still carried `true`. (`kind` is orthogonal — `measured` /
   `inferred` / `cited` say what kind of evidence it is, not whether it was run.)

6. **`source_cmd` is a POSIX-shell command line, and it must name an interpreter that can run its target.**
   ⚠ Added 2026-11-02: **17 rows** (C135, C153, C162–C179) read `python -X utf8 <script>` while their target
   imports `structlog` / `sqlalchemy` / `torch` — packages the repo default (`python` = 3.14.6) does not have.
   The rows were true when written: I ran them with `venvs/train-qlora/Scripts/python.exe`. The defect was in
   the **pointer**, and it is invisible in `verified` — the run happened, the command printed did not.
   All 17 now name the venv interpreter verbatim, and each was re-executed **as written** (rc=0, output shown).
   A census over all 181 rows (import closure per row, probed with **that row's own interpreter**) finds 0
   remaining. Two readings of that census are not available: it tests import resolution, not semantics; and
   it found the original defect only after two wrong versions (a top-level-import proxy was wrong in both
   directions). ⭐ Corollary: for a script whose third-party imports sit **inside `main()`** — `_sec512_evidence`
   is one — a successful `import` is **not** evidence that the command runs; only the run is.
   Where it contains `;`, it must be run under
   `bash`. On Windows `;` is not a separator: `subprocess(..., shell=True)` goes to `cmd.exe`, and a
   two-`grep` line silently became a single `grep -v` whose output was per-file line counts
   (94/7/3 — file sizes, not matches) with rc=2. Two independent runs on 2026-10-30 reproduced this.

7. **`section` is the row's home section, NOT the section that cites it.** Its only consumer,
   `section_status_20261031.py`, counts "rows whose `section` equals this section" and separately
   counts in-text tags; cross-section citation is the declared normal case (the tool prints it as
   「本节 section 字段下 0 行（引用的 id 记在别的 section 下）」). A row belongs to the section that
   **owns** the claim, even when the sentence carrying its `[C##]` tag sits elsewhere. Consequently
   "csv `section` ≠ the section where the tag appears" is **not** a defect, and the field must not be
   rewritten to name citing sections: one id can be cited in several sections (a single-valued field
   cannot hold them), and the orphan check (`本节有行，文内一条也不引它们`) depends on the ownership
   reading. Two non-`§N.N` values: `Appendix` = the reproduction appendix; `§5 (Threats)` = the
   threats-to-validity chapter, which the draft now numbers §8.
   The sixteen appendix commands contain no `;`, so `run_all_claims.py` runs them with no shell at
   all — it passes an argument list.

## Reserved ids — the staging file (added 2026-11-02)

Ids may be **allocated before they are merged**. A reserved id is spent: no one else may take it.

| file | rows | id range | status |
|---|---:|---|---|
| `docs/research/marathon-20261102/CLAIMS-NEW2.csv` | 2 | `C186`–`C187` | **merged** into `CLAIMS-EVIDENCE.csv` on 2026-11-02 (file superseded, not deleted) |
| `docs/research/marathon-20261102/CLAIMS-NEW3.csv` | 2 | `C188`–`C189` | **merged** into `CLAIMS-EVIDENCE.csv` on 2026-11-02 (file superseded, not deleted) |

- Allocated by `docs/research/marathon-20261102/scripts/s6_write_claims_new2.py` on 2026-11-02, which asserts
  (a) `CLAIMS-EVIDENCE.csv` has 185 rows with `max == C185`, (b) its own ids are `max+1 …`, (c) the column
  names match, and (d) every number in a `claim_text` is printed by that row's `source_cmd`.
- Merged the same day through `_append_claims_20261101.py --rows … --write`, which asserts id continuity,
  column identity, whole-sentence `claim_text`, and an unchanged byte prefix: `+3353 B · 行数 187（期望 187）
  · max=C187 · 旧 id 序列不变=True`, followed by `check_claim_ids.py` rc=0 (`CLAIMS ids=187`,
  `CLAIMS-only ids = 102: C86..C187`).
- **Merge rule:** appending these rows to `CLAIMS-EVIDENCE.csv` keeps their ids verbatim (one id = one
  sentence); after the merge the staging file is superseded, not deleted. Next free id is **C190**
  (C188–C189 were reserved by `CLAIMS-NEW3.csv` before they were merged — a reservation spends the id
  whether or not the merge ever happens).
- ⚠ The reason this section exists rather than a silent reservation: for the interval between allocation
  and merge, a writer that reads only `CLAIMS-EVIDENCE.csv` saw `max == C185`, its `max+1` assertion passed,
  and it would have written a **second C186**. The assertion was correct and the collision would still have
  happened, because it checks one file while the namespace spanned two. This is no longer hypothetical: the
  same shape had already cost five ids once (rule 4) and 23 ids once more.
- ⚠ Re-running `s6_write_claims_new2.py` **now fails** on its own `max == C185` assertion. That is correct
  fail-closed behaviour, not drift: C186–C187 are spent, so a writer that would re-issue them must stop.

## The audit behind rule 5 (2026-10-30)

⚠ The counts in this section are the 2026-10-30 snapshot; the ledger has grown since (137 rows,
119 `verified=true` / 18 `verified=false` on 2026-10-31).

All **90** `verified=true` rows were executed as written on 2026-10-30:

| how the row's command relates to the appendix | rows | result |
|---|---:|---|
| byte-identical to one of the sixteen appendix commands | 30 | `run_all_claims.py`: 16/16 executed, rc=0 |
| a different Python command | 22 | 21 × rc=0; **C33 rc=2 by design** — its `--expect 57` guard is *supposed* to fail, and the failure is the claim |
| not a `python` invocation at all (35 `sed`, 1 `find`, 1 `grep`, 1 `ls`) | 38 | all rc=0, all with output |

The only row that did not run was **C96**, whose `source_cmd` read `see Appendix; …` — a pointer, not a
command (rc=127). It now names `run_all_claims.py`, and its `status` carries the log's first two lines
and the runner's own `SUMMARY` line (the shell wrapper appends `EXIT=` after that). Where a number in
`claim_text` is absent from the output, the row's own `status` says why:
a cross-reference (C62's `64` is the text `see C64`; C56's `02` is `C02`), a derived value (C12's
0.25% is 3/1212 from `[1211…1215]`; C78's 0.22/0.17/0.158/0.09/0.04 are rounded or averaged from one
table), a date, or a `sed` address (C86).

Two readings of this audit are **not** available. `rc=0` does not mean the claim is true — it means the
command ran and printed what the status records; and the 16 `verified=false` rows were not touched.

## The gate

```
python -X utf8 docs/llm-lifecycle-paper-20261029/check_claim_ids.py
```

It asserts, over the 85 shared ids, `norm(claim_text) == norm(paper_sentence)` with
`norm` = collapse whitespace + strip, and that neither side ends in an ellipsis. Expected output:

```
EVIDENCE ids=85 · CLAIMS ids=189 · overlap = 85 · 其中同号不同句 = 0
EVIDENCE=85 · CLAIMS=189 · 共有=85 · 逐字相同=85 · 截断=0
CLAIMS-only ids = 104: C86..C189
RESULT: PASS
```

⚠ This block is a **dated snapshot**, not a constant: it read `CLAIMS ids=137` / `CLAIMS-only ids = 52: C86..C137`
from 2026-10-30 until the ledger grew. The numbers above are the **2026-11-02** run (rc=0,
immediately after C186–C187 were appended).
A reader who compares today's output against an older copy of this file will see the id count differ —
that is the ledger growing, not the gate failing. The **stable** parts are the three equalities:
`overlap = 85`, `其中同号不同句 = 0`, `截断=0`.

Exit code 1 on any difference, with `DIFF <id>` (lengths + first point of divergence) or
`TRUNCATED <id>` printed. Negative controls run 2026-10-30: plant a 200-character cut on C85
→ `首个分歧点=199`, `len 302 → 200`, `截断=1`, `rc=1`; replace one interior character on C20
→ `首个分歧点=89`, `rc=1`.

## Why this file exists instead of a `#` line inside the CSVs

A `# ID-NAMESPACE: …` line ahead of the header would become the *header row* for every
`csv.DictReader` (including the gate above and any reviewer's one-liner), silently shifting every
field. The declaration therefore lives here, in `PAPER-DRAFT.md` §0 and §3.5, and in the gate's
docstring — all machine-followable without breaking CSV parsing.

## History

On 2026-10-30 the first pass at reconciliation compared the two text columns with exact string
equality, found 34 unequal ids, and was about to renumber them. The difference was not divergence
of content: 34 `claim_text` cells had been cut at 199–200 characters and closed with `…`, dropping
exactly the qualifier or falsification clause that decides the claim. The repair was to restore the
34 cells verbatim from `paper_sentence`, not to renumber anything. The lesson is recorded because it
is the failure the paper itself is about: *two values differing is not two things differing; find the
first point of divergence before naming the defect.*
