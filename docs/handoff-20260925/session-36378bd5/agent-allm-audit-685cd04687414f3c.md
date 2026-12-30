# 分片报告：llm-audit

> 队：session-36378bd5
> 描述：Audit LLM usage and trading-time capability chain
> 分身文件：`agent-allm-audit-685cd04687414f3c.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

All 3 parts have been sent to team-lead.

**Recap of what was re-sent:**

**Part 1/3** — Table tail (clarified the table had exactly 23 rows; `sentiment.py:199` was the last, so nothing was lost there — added the 5 non-production call sites I'd excluded: `evals/run.py:309`, the two root-level `llm_event_reader*` probes, `scripts/rerun_learning_officer.py`, `src/cli/*`), the two dead-code sites with their distinct judgement criteria, and the weak-feedback analysis.

**Part 2/3** — All four Task B areas: signal grading (A/B/C at 0.50/0.70 plus the measured B→A upgrade path being permanently dead because eastmoney push2 is banned on this host), the universe→candidate chain with the rotation coverage limit, the realtime data table plus the `daily_factor` read-before-write gap, and the full 6-step decision chain with the gate-usage census (only 5 of ~20 gates have ever fired).

**Part 3/3** — The 7-item unverified list, my four disagreements, and three falsifiable predictions with check dates.

Two things worth flagging in the summary:

**I corrected myself in part 2.** My original hypothesis was that `_apply_money_flow_filter`'s blocking `get_flow` call (up to 3 retries × 5s timeout + backoff per signal) was an N10-class hang. Measurement killed it: push2 returns `RemoteDisconnected` in 0.2–0.6s, which trips the ban branch and arms a 120s cooldown, so subsequent calls return in 0.000s. The blocking risk is bounded at ~0.6s/120s, not 30 minutes. What's actually true is worse in a different way — the data is permanently `None`, so the entire money-flow confirmation logic is inert.

**HEAD moved mid-audit** (`52f6d94` → `51e7f91`). I verified the delta is only docs plus one new test file, and that all 8 of my load-bearing source files are byte-identical across both HEADs, so the line numbers hold. The lead should cite them as valid at both.

The load-bearing claim in part 3 is that the daemon's three primary BUY generators are all named in `DEAD_BUY_SOURCES` while `_scan_signals` hardcodes `"momentum"` as the normalisation fallback, so P1's narrow `news_event` escape hatch is the honest caveat — I did not observe a live tick, and the handful of post-09-06 `ST`/`board_lot`/`chase_filter` rejections show some BUYs do reach downstream gates.
