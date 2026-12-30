# 分片报告：p6-state

> 队：session-36378bd5
> 描述：Probe #6 limit-band state
> 分身文件：`agent-ap6-state-c2be3a08c0b9f290.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Report sent to team-lead in full via SendMessage.

## Summary of findings

**#6 T10 (成交价校验涨跌停): the fix is already written — but it is uncommitted, and the regression test does not guard it.**

1. **Defect is live at HEAD `848d92f`.** The committed `src/agent/trading_daemon.py:1610` reads `limits = check_price_limit(symbol, price, prev_close, market, is_st_val)` while the order goes out at `round(price*1.005, 2)`. The working tree (dirty, 44+/17-) replaces both with a single `_limit_o` (lines 1618-1619 and 1806). Not clamped — at HEAD it *silently allowed* the out-of-band order; the working-tree version *rejects* (`continue`), matching the "拒绝，不 clamp" ruling.

2. **The fill price really is the limit price.** `PaperBroker.place_order` (`paper_broker.py:228-230`) hands `limit_price` straight through as `price` into `PaperPortfolio.execute_buy` (`portfolio.py:398`/`:418`), and no second limit check exists on that path — so the circuit-breaker check is the only gate, and it was asking about the wrong number.

3. **The test is untracked and tests the premise, not the wiring.** `tests/test_t10_limit_price_band.py` imports only `src.simulation.constraints`; `trading_daemon` appears solely in a docstring. It passes at HEAD too. Three cases, 24 passed total alongside `test_constraints.py`.

4. **Same class, wider sweep:** `orchestrator.py` has three more sites — two at `round(price*1.002, 2)` paired with a *weaker* hand-rolled check (`abs(price - limit_up) < 0.01` instead of `>=`), and one (`:1497`) with no check at all. Plus tolerance variants at `paper_broker.py:395-396` and `backtester.py:187-190`. Reachability of the orchestrator paths is unverified.

5. **No clamp exists anywhere** in the repo — the "或 clamp" branch of the original checklist never had an implementation.

**Least-certain items I flagged as 未核:** the "0 行越界" full-table reconciliation claim (I did not run that query), orchestrator A/B/C reachability, `process_pending_orders`'s `limit_up` provenance, and overall suite health.

I made no writes to the repo — all operations were reads plus `pytest` with `-p no:cacheprovider` and `PYTHONDONTWRITEBYTECODE=1`.
