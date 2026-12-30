# 分片报告：n10-review

> 队：session-36378bd5
> 描述：Independent review of the N10 trading-path fix
> 分身文件：`agent-an10-review-e297745ba51c83ad.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

两条已发出（1/2 = Q2+Q3+Q4，2/2 = Q5+Q6+未核+错处+可证伪预测）。

**补发内容摘要（供你对照前面被截断的部分）：**

- **Q2**：阈值推演表（0.72/0.35→A 立即下单；0.68/0.75→B；0.52/0.35→C 丢弃，净偏激进）+ 实测暴露面 **517/3615 = 14.3%** 的 A 级信号处于「被 -0.10 就会掉到 B」区间；另测得资金流暖窗仅 **120/3600 = 3.3%**（真 `PrefetchPool` 跑出来的，非推理）。
- **Q3**：`43932cf` 的因果链**不成立** —— `trading_daemon.py:1378-1396` 就是那个去重，位于唯一下单循环 `signals[:3]`@1462 之前（`place_order` 全量 grep 在 (802,1378) 区间零命中）。真正的问题在 `_merge_pending` 抹掉 `_pend_ticks`（附实测输出），使 8-tick 封顶失效，并把价格陈旧度从 ≤1 tick 放大到 ≤8 tick（执行路径无实时价复核）。
- **Q4**：并发写干净；`_recent` 由代码宇宙封顶（`max_recent=20000` 的回收是死代码）；**真问题是 worker 无监管 + `stats()` 零调用者**，且这是本项目已修过一次的同型（`:527-535`/`:574-582`）。
- **Q5**：注入**成立**（窗口逐条核过），反例只在时序上：`driver.py:212` 的 `restore()` 之后 worker 可能仍排空队列 → 真网络（改造前 replay 零网络）。
- **Q6**：`_FakeDaemon` 这条**不用担心**（只用 `_pending_b_signals`）；但守卫只覆盖 2/4 网络通道（Sina 走 `_NO_PROXY_OPENER.open`），且 `test_pool_reclaims_recent_dict_over_cap` 的断言**恒真**（坏版本同样得 6，附实测）。

我这边没有再需要改的代码或待办；如需我把 P1–P4 里任意一条落成明早可跑的命令，说一声。
