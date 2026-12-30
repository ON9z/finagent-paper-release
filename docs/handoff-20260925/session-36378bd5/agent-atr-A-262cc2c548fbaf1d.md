# 分片报告：tr-A

> 队：session-36378bd5
> 描述：Triage batch A1
> 分身文件：`agent-atr-A-262cc2c548fbaf1d.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Report sent to team-lead. Summary of what it contains:

**Enumeration (self-run, not taken from your numbers):** 11 + 11 + 10 = 32 open items across the three sections, `TOTAL SECTIONS 59`. Row lines: U2–U17 → `docs/backlog-master-20260917.md:1537-1552`; 48–58 → `:2255-2265`; 107–116 → `:2354-2363`. HEAD = `06a917e`. No writes, no commits, no DB.

**Category tally:** (c) ghost/fixed = 15 (U8, U13-adjacent aside; 48, 49, 50, 53, 54, 107, 108, 109, 110, 111, 113, 115) · (b) intentional = 3 (U6, 58, 113's dead zone) · (d) real todo = 14 · in-flight in working tree = 1 (U13).

**Cheapest to fix** (the three you'd want): U3 (one comment, `factor_graveyard.py:30`), U16 (`collect_etf_premium.py:46,52,55` `return 0` on source failure ⇒ exit code 0; unchanged since baseline), U9 (comment-only, `announcement_parser.py:96-100`). Plus `nlp_pipeline.py:151` docstring claims company-name extraction the code doesn't do, and `memory.py:431/537` silently drop rejected memories.

**Three findings I'd flag as load-bearing beyond the item list:**

1. **Section 2 and Section 3 each have a second, prose copy of the same items in the same file** (`:1980-1994` and `:2082-2097`). `parse()` doesn't count prose as items, so closing rows `:2255-2265` leaves those copies reading "开" forever — anyone re-searching by text will reopen them.
2. **Your (c) criterion (read the diff hunk) is necessary but not sufficient** — item 48 is the counterexample: SinaClient never lacked a timeout (it's in the 09-15 baseline), yet the project's own doc says its `urlopen(timeout=)` is ineffective against the Windows SSL read hang that caused the incident. "Change landed on the named function" ≠ "defect gone".
3. **`docs/backlog-disposition-20260924.md`, `backlog-dupe-map-20260924.md`, `session-findings-20260924.md` are untracked** while `decision-sheet-20260924.md` is committed — the dispositions vanish on a clean/clone.

Two places I disagree with the ledger's own numbers rather than confirming them: U13's "9 registered tasks never queried" I compute as **7** (12 registered − 5 queried), with the caveat that the literal-argument method structurally can't see `orchestrator.py:277`'s variable call; and item 110 is only a half fix — `_keep_bootstrap_ci` got block length 80, `_block_bootstrap_delta` still uses `h` (`constraint_judge.py:227` says so in writing).
