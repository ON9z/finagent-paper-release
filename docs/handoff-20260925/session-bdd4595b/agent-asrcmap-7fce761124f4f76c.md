# 分片报告：srcmap

> 队：session-bdd4595b
> 描述：Build data source map from memory
> 分身文件：`agent-asrcmap-7fce761124f4f76c.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Deliverable complete: `C:/Users/<USER>\finagent\docs\data-source-map.md` (460 lines), untracked new file — no production code, DB, or git state touched.

## What I did

Read all 323 memory files' listing, pulled the ~30 data-source-relevant ones, then **verified every load-bearing claim against code and the live DB** (read-only, `mode=ro`), plus official-site forensics where memory asserted expiry/death.

## Headline findings

**Source total = 17** at 2026-09-19 11:56 CST (11 wired / 2 partial / 4 unwired-blocked-dead).

**★ ETF: your "only baostock" claim is refuted in the opposite direction from what you expected.** The chain has 5 links (`sina_client.py:1018-1025`; `source_chain.py` is just the generic executor), of which **3 work** — `etf_sina` (akshare), `baostock`, `tencent`, all 14 rows on both a Shanghai and a Shenzhen ETF. Two are dead ends (`zzshare`, `stock_zh_a_daily`) — proven source-side, since both return 14 rows for `600519`. Plus a **4th working source excluded by a wrong code comment**: Sina's native `CN_MarketData.getKLineData` serves ETFs fine (500/3481 rows), contradicting `sina_client.py:930`'s "sina K线不支持 ETF" — a memory had already debunked that comment, but the code never followed.

**★ itick's "09-19 expiry" is uncorroborated** — and today is 09-19. Official pricing page still lists Free as "$0/月限时免费" with no date; the code registry says `expiry: None`; `pull_itick_all.py:12` says it doesn't expire; and `itick_daily` max date is **2026-09-19 (still writing)**. The claim traces to a single "user-told-me, I failed to verify externally" line in the backlog, then hardened into a P0 across 4 docs. Real deadline unknown — flagged, not guessed.

**Quota tracking: none exists.** The grep for quota counters returns only IPO-allotment and dividend-sector quotas. The registry covers 7 sources and **omits baostock's 50k/day blacklist cap** — the hardest limit in the system.

**More urgent than expiries:** three wired sources have gone stale — `limitup_pool_mairui` (3 days, its session cron died), `valuation_daily` (2 days), `northbound_flow` (18 days).

Also found: a latent date-format bug at `sina_client.py:451`/`:969` (ISO dates return 0 rows; production passes `%Y%m%d` so it's latent, not live), and three memory undercounts (`futures_minute` is 25 symbols / 19.98M rows, not 10 / 6.99M).

Two caveats on my own confidence: I did not re-test baostock's 09:00–16:00 availability window (my probe at 11:56 was inside it), and the tqsdk 09-28-vs-09-29 discrepancy remains unresolved. Both are in the doc's 10-item "could not verify" list rather than asserted.
