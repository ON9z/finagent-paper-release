# 分片报告：mechanism-oss-audit

> 队：session-bdd4595b
> 描述：Audit yesterday's mechanisms and OSS readiness
> 分身文件：`agent-amechanism-oss-audit-e15b921441c9212c.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

The parallel OSS subagent finally delivered (its handback had been failing), and it caught two things I had missed. I verified each of its new claims myself before accepting them, then corrected the evidence file rather than leaving my first report standing.

## What changed

**My first report said "repo hygiene: passing, very clean." That was wrong.** I had audited only the working tree — largest tracked file 1.36 MB, zero `__pycache__`/`.pyc`/`.log`/`.db` tracked. All true, but it was the wrong axis:

- **`.git` is 1.45 GiB against 13.88 MiB of tracked content** — 99.1% of history is dead weight. Single largest blob: 882 MB `generated_factors/df.parquet`; Parquet in history totals ~1.78 GB. HEAD no longer contains any `.parquet` (the 11 hits are `*.parquet.runner.py` generator scripts), and `.gitignore:110` covers it going forward — but `.gitignore` cannot shrink `.git`. First push ships 1.45 GiB.
- **The GitHub username `<GITHUB_USER>` and repo name `factor-falsification` are still in HEAD** at `docs/task-board.md:608-609`. They sit in a `filter-repo` mapping table whose right-hand side is the redaction placeholder — so the plan was right, but the sensitive strings themselves live in a tracked file. The same document warns at line 436 not to write that username down. `.gitignore` protected `filter-repo-expressions.txt` and missed the copy.

Also corrected: the third-party skills are **claudekit, not gstack** (gstack isn't in this repo at all — it's a separate repo) — 130 of 146 vendored files have no license text; `.env.example` is missing **14** keys, not the 8 my narrower regex found; `.pytest_cache/` is not in `.gitignore`; and `minute_bars.db` is two files — a real 5.7 GB one and a 0-byte stale stub, which resolves my earlier "can't reproduce the 0-byte claim."

## On my own errors

I logged five in the file's appendix, including this one. The pattern is worth naming: I checked thoroughness along the dimension I happened to think of (working tree) and presented the result as a whole-repo verdict. The same shape appears in the mechanism findings — `backlog_status.py` parses only the rows it can match and silently drops the rest, then reports a confident total.

## Mechanism findings unchanged

The first part stands untouched: 5 broken/idle of 10 audited, 5 passing, all from my own runs. The worst remains `backlog_status.py:100`, where `~~?` requires a tilde — so the pending-items block resolves to its four *completed* rows and contributes zero open items to the SessionStart injection, while `check_pending.py` sees all 13.

Everything remains proposal-only: no code changed, no git writes, no LICENSE added. Corrected evidence file at `C:/Users/<USER>\finagent\docs\evidence-20260919-mechanism-audit.md` (49 KB, passes `fence_check`).
