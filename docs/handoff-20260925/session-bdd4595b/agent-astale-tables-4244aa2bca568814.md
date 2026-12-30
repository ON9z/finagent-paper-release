# 分片报告：stale-tables

> 队：session-bdd4595b
> 描述：Fix the three stale tables
> 分身文件：`agent-astale-tables-4244aa2bca568814.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Task complete. Summary of what I found and did:

## Three tables, three different causes

**`limitup_pool_mairui` = scheduling lost.** The source is alive — I probed it live at 12:14 and 09-17/09-18 return 47/78 rows with `zj` (seal money) populated 100%. The collector is correct. But there is **zero scheduling**: no bat, no `scheduler.py`, no `web_server.py` reference, no Windows task, and `CronList` is empty — exactly the session-cron death the memory predicted. The table has a single writer, so the #136 dual-writer argument against schtasks doesn't apply.

**`valuation_daily` = upstream bat died.** `FinAgent_Backup` returned **255 at 09-18 15:30:30**; the `关键备份` marker in `backup_log.txt` stops at 09-16, and 09-17/09-18 produce only a cmd parse error. The bat died at parse time, so `collect_valuation.py` (line 27) never ran. The bat was rewritten ASCII-clean today at 00:59, but 09-18 **will not self-heal** — Tencent is a realtime source and the script stamps `date.today()`, so those PE/PB values are gone from the origin. Also found a timing race: the 15:50 run picks its 50 stocks from a half-written `stock_daily`, landing on ranks 7–199 instead of the top 50.

**`northbound_flow` = the "18-day gap" was a false premise.** All 2,743 rows share a single `created_at` of **2026-09-02** — the whole table is one backfill run, and no daily job has ever existed. The 2025/2026 rows are **NULL in every field, date only**. I confirmed live that the values are permanently gone (policy), and separately that the daily path is broken by a wrong symbol string (`"北上"` → `KeyError` in akshare 1.18.79, swallowed by a bare except).

## Notable

I verified rather than assumed at each step: the `created_at` single-value check is what overturned the team-lead's alternative-metric hypothesis, and the `akshare` source-map read is what proved the "source is gone" explanation was actually a spelling bug. I flagged rather than applied the semantic fixes (repairing the northbound symbol would just manufacture more empty rows), and applied only one comment fix where a stale inline note was propagating a disproven quota ceiling.

`pytest tests/ -q` → **446 passed**. No DB writes, no git writes, licence never printed.

One thing to watch: I rewrote `MEMORY.md` (161 → 114 lines) to satisfy the index length limit. No memory file was deleted and I verified all 164 pre-existing entries survived, but I flagged the concurrent-write hazard to the team-lead in case another agent appended during that window.
