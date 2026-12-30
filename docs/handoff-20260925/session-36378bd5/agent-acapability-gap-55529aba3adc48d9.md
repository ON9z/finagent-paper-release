# 分片报告：capability-gap

> 队：session-36378bd5
> 描述：Audit reflection learning improvisation and propose innovations
> 分身文件：`agent-acapability-gap-55529aba3adc48d9.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Both parts re-sent to the lead.

**Part 1** (`缺口5完整量化 + A2 学习 + A3 临场反应`):
- **缺口5**: `orchestrator.py:1211` 的 wisdom→置信度通道，候选池 137 条里只有 **1 条**含 6 位股票代码 → 几乎恒不触发。A1 到此恰好 5 条缺口，**没有缺口 6/7**（已向 lead 澄清）。
- **A2 学习**: 真闭环存在（T+N 回填链 + 置信度调整），但**买入侧通道是空的** — 实测 n_buy=0 / n_sell=15，且 n=15 < `_MIN_N_WEIGHT=20` 导致当天权重完全没动。另发现 `_consecutive_loss_days` 写而不读。
- **A3 临场反应**: 路径齐全且是 LLM-free 快路径，但 **286 次重启中 40 次在盘中，22 次 FROZEN 中 20 次在盘中** → 标称 45s 延迟在冻结期无上界；`_panic_mode` 是**无解锁路径的单向闩锁**，`_daily_pnl_snapshots` 纯内存，两个方向同时失效。

**Part 2** (`任务 B 普查 + 任务 C 建议 + 未核清单 + 我认为 lead 判断有错的地方`):
- 六维度逐条给了「有/没有 + 缺什么」。最关键一条：**`RiskManager.check_trade()` 的唯一非测试引用在它自己的 docstring 里**，`config/risk/default.yaml` 零加载器 → 该文件是死配置，真风控在 daemon 里以硬编码常量重复实现。
- 五条创新建议均附双向判据（含「喂已知坏样本证明会红」与「防恒真」）。
- 六条未核项明确标注，未包装成结论。
- 四条我认为 lead 可能判断有误之处，均已附实测输出。

外部文献结论已全部单独标注「未在本仓验证」，与仓内实测分开陈述。
