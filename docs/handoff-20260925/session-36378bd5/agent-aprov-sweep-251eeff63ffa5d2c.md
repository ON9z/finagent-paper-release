# 分片报告：prov-sweep

> 队：session-36378bd5
> 描述：Sweep provenance for #5/#6
> 分身文件：`agent-aprov-sweep-251eeff63ffa5d2c.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

全文报告已通过 SendMessage 发回给 team-lead。

## 结论摘要

**第 5 项（清仓按交易日复位 / E1 / T5）= (c) 已记录且已修**
- `src/agent/trading_daemon.py:2096-2111` 的 `_should_force_liquidate` docstring 逐字写着「存在理由（修 E1, 2026-09-17）」
- git 取证：commit `d33c18e`（2026-09-18 13:45）引入该方法**和** `tests/test_liquidated_today_reset.py`（同一提交）
- 总账 `docs/backlog-master-20260917.md:2028`（E1）与 `:2052`（T5）均已「✅ 关闭（幽灵，2026-09-25 00:0x）」
- ⚠ 但第三处 `:2298` 的 `#73` 行**仍是「开」**
- 更强的一条：`docs/evidence-20260919-defect-census.md:249` **09-19 就判过「✅已修」**，比 09-25 的关闭早 6 天

**第 6 项（成交价校验涨跌停 / T10）= (c) 已记录且已修，但修复未提交、在跑进程里不生效**
- 总账 `:2057` 已标「✅ 已修（2026-09-25 00:0x，用户拍板）」，`:2322` 的 `#92` 同步
- 代码 `:1618-1619` + `:1806` 已改对 —— 但 `git diff` 显示这两个 hunk **未提交**，`tests/test_t10_limit_price_band.py` **完全 untracked**
- 常驻进程 PID 18584（`python -m src.web_server`，起于 2026-09-24 08:00:52）**早于修复**⇒ 加载的是旧代码

**最关键的返工警告**：`docs/decision-sheet-20260924.md:315-316`（09-24 23:41）把这两项列为「下一轮推荐做」第 5/6 位 —— 而 E1 那时已修好 6 天。第 5 项上返工**已经发生过**，源头是同一缺陷三处记录中唯一没同步的 `#73` 那格，正好是自动汇总读的那一处。

**你点错了文档**：`docs/audit-2026-09-13-findings.md` 里的 `T5` 是**优先级分层标签**（`:5` 逐字「T5 ML 分析」），`T10`/`E1` 零命中。这三个缺陷编号出身于 09-17 六路审计，落在总账 §九。

**我自己的一个错误**（已复核并纠正）：`git log -S"_limit_o"` 返回 09-15 基线 commit 是**子串假阳性** —— `place_limit_order` 含 `_limit_o`。

未核项已列明，主要是两个测试我没有实跑（pytest 会写缓存文件，与只读约束冲突）。
