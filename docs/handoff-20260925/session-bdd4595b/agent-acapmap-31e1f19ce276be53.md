# 分片报告：capmap

> 队：session-bdd4595b
> 描述：Build capability map what exists and what does not
> 分身文件：`agent-acapmap-31e1f19ce276be53.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Both subagents did deliver after all (their handbacks landed late), and one of them found something that **changes my original conclusion**, so I updated the document and re-reported.

## What changed

**New §B0 — the heaviest B-item, which I had missed:** the entire CLI 8-stage pipeline (`src/cli/app.py:68 schedule_run_daily()`) is **dormant**. Its only caller is `auto_run.bat:23`, and all three scheduled tasks that invoke `auto_run.bat` are Disabled (`FinAgent_PreMarket` / `_PostMarket` / `_NightLearn`); `FinAgent_Evening` was deleted by `setup_scheduler.ps1:8` and never recreated. So `auto_run.bat` has **zero enabled callers**.

That reframes the whole picture: there are **two scheduling systems**, and only one is alive — the in-process `TradingScheduler` (10 events). My first version listed the disabled tasks but failed to draw the conclusion that the whole chain is therefore dead.

## Other additions
- `src/replay/asof.py` — zero external references (unique hit is a string literal at `replay_daily.py:50`); ARCHITECTURE's "预留未接线" confirmed still unwired
- `MultiArmedBandit` + `MoneyFlowMonitor` are dead sub-components while `CrowdingMonitor` in the same file is live; a second `TradingScheduler` at `orchestrator.py:299-303` is never read; `_check_stop_loss` (`trading_daemon.py:2799`) has no caller
- §D1b: the full **20-gate BUY chain, all blocking** — the only gate disabled by a value is `:1568` (`BUY_MOMENTUM_CAUSAL_MIN = 0.0`)
- §D1c — **latent bypass**: `portfolio.py execute_buy:398 / execute_sell:618` carry no READ_ONLY check themselves. No live leak today, but any future direct caller of a fast-track `PaperPortfolio` would skip the hard gate
- Switch table completed: `strategist.py:32 DISABLED_STRATEGIES`, `data_lifecycle.py:3 PERMANENTLY DISABLED`, 171 total switch hits repo-wide

## On the subagent reports
I folded them in but did not accept them wholesale. One number was wrong: the subagent reported `FinAgent_0800_restart`'s LastTaskResult as `0x800710AB`; `2147943467` is **`0x8007042B`** (verified by repeated division back to `8,0,0,7,0,4,2,B`). Mine is correct, and I logged the discrepancy in a new "附一 交叉核对记录" section rather than quietly fixing it. Their claim about place_order call-site coverage (daemon ×9 / orchestrator ×3 / async_orders ×2) I did **not** spot-check — it's explicitly marked as unverified in the file, not presented as established.

Document is now 553 lines: `C:/Users/<USER>\finagent\docs\capability-map.md`. Unverified items are up to 13, all listed in §E.
