# 分片报告：gh-3

> 队：session-36378bd5
> 描述：Ghost census: audit sections
> 分身文件：`agent-agh-3-97f5ee368b880ee3.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Both parts sent. The lead now has the full report in two messages:

- **Part 1/2** (`msg 8d3908e6`) — §1 enumeration counts, §2 all three tables (30 rows), §3 the ghost list
- **Part 2/2** (`msg 9301b991`) — §4 key commands, §5 uncertified list, §6 premises/method errors

Headline results, in case the lead reads this summary first:

- **Enumeration matches your numbers exactly**: 12 / 11 / 7 = 30 open, and all 30 got a verdict — none left as "no conclusion."
- **10 of 30 are ghosts or half-ghosts.** Data layer is the worst offender (5): `96`, `97`, `98`, `104`, `105` were all fixed in commits `a2a3fe8` / `46cb7c9` / `f1ea685` (verified in HEAD via `merge-base --is-ancestor`, not via the status cells). Guardian: `78` (`86ee1b2`), `80`, `81` (`3f1a328`). Trading: `85` (fixed 09-18).
- **The three you'd most likely redo**: data-layer `97`, data-layer `96`, guardian `81`.
- **One trap that isn't a ghost**: `#83` says "T1 修复" in the working tree, but `git show HEAD` still has `conn.execute("BEGIN")` at `:290`/`:311`. Same for trading `99`'s `SELECT *` at `async_orders.py:208`. That's why I proposed a fifth class, **(c2) 已修但未提交**, which the four-way scheme collapses into "done" and would let you close a row that HEAD still has broken.

Three corrections to your framing, all evidence-backed in §6:

1. **The ID collision is not "multiple numbering spaces"** — for these three sections it's a *single* global 1..123 space (`backlog-master:2375` says 合计 123 项), and it runs contiguously 守护 72–82 → 交易 83–95 → 数据层 96–106. Your 09-25 additions to 交易/执行 (`96,97,98,100,99`) re-used numbers 数据层 already owned. Evidence: `backlog-dupe-map:50` wrote that section as "83–95" on 09-24, the `.bak-cells*` files show 数据层 96–106 already present with no 96–100 in 交易/执行, and the appended rows sit out of numeric order. Any tracker keyed by number now merges 5 unrelated defect pairs.
2. **Your T0–T6 premise is correct** (`audit-2026-09-13-findings.md:5`) — but there are *three* T-spaces, and the ledger body itself uses space ② while you flagged space ①. `T5` means both "ML 分析" and "`_liquidated_today`".
3. **`#87` has a fourth meaning**: `evidence-20260918.md:184` and `panic_extreme.py:8` use `#87` for 恐慌 20 日收益, not `_redeploy_cash`.

One methodological near-miss I'm flagging on myself: my duplicate-ID counter returned `350 rows / 256 distinct`, which looks alarming but mostly reflects legitimate per-section local numbering. Reading that as "94 duplicate IDs" would have been a vacuous metric dressed up as a finding — it's in §6.6 so the next person doesn't repeat it.

No files were written or modified.
