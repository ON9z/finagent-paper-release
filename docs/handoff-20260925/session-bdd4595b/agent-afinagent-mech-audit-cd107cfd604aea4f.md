# 分片报告：finagent-mech-audit

> 队：session-bdd4595b
> 描述：Audit FinAgent runtime mechanism layer
> 分身文件：`agent-afinagent-mech-audit-cd107cfd604aea4f.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Sent to team-lead. Summary of what I delivered:

**On the truncation question** — I didn't re-run the audit. My original send contained §1.1–§5 in full, but since I can't see what actually arrived, I supplied a row-by-row index of all 24 mechanisms (each one line, with `文件:行号` anchors) so any missing row is immediately visible, rather than re-arguing the point.

**The tally** (counting basis stated): 24 de-duplicated mechanisms — 15 consistent / 6 inconsistent / 3 unverified. The set was the 26 rows I displayed across §1.1–§1.4, minus 2 carriers that appear in two sections. The 54 and 354 figures came from actual `ls | wc -l` runs, not estimates.

**Top 3 inconsistencies:**
1. `check_pending.py` — N6's "the last section got cut" understates it. The harness's own record shows the *entire* hook killed: `durationMs=20146 / exitCode=None / stdout=0 bytes`. Empty output is indistinguishable from "nothing to report."
2. `gen_memory_index.py`'s auto-fix is unreachable — `--strict` blocks the commit, only `--fix` repairs, and pre-commit never passes `--fix`. A stale memory index would block commits permanently.
3. `check_summary_consistency.py` and `checklist_gate.py` have zero automated callers.

**On your two new OSS mechanisms** — my table does not cover them; I never accessed that directory. But I checked the analogous gap in FinAgent and found it real: `grep -rn "settings.json" scripts/*.py .githooks/*` returns **0 hits** — nothing verifies the installed hook wiring against the repo's canonical scripts, and that wiring is user-level absolute paths. A renamed script produces empty stdout, which is the same failure class as finding #1.

Two notes on the verification, so you can weigh the confidence:

- Three source files I ran but did not open (`fence_check.py`, `audit_write_paths.py`, `check_summary_consistency.py`) are marked "consistent" on the strength of their exit codes, not their code. The unverified list says so explicitly.
- I could not prove pre-commit actually executes per commit — there is no per-run record. What I verified is that it is wired (`core.hooksPath=.githooks`) and that all four of its internal guards currently run clean.
