# 分片报告：disk-and-stale-diag

> 队：session-bdd4595b
> 描述：Diagnose disk-full and stale table
> 分身文件：`agent-adisk-and-stale-diag-a37db4efc8337aab.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Deliverable sent. One design caveat I owe you, plus the close-out.

## 交付

**51 张非空有日期列表 → 6 个 cadence 类**（A. DAILY 35 / B. EVENT_GATED 1 / C. PERIODIC 1 / D. DORMANT 9 / E. NON_SENSOR 6 / F. 真空表 10），每行带你要的**判据层级**列。**12 张标 `未验(仅未点名)`**，未写成结论。

**最重要的产出不是表，是表里躺着的一个当前正在发生的静默故障**：

`observation_overseas_macro` —— `SCHEMA` 与 `INSERT` 都点名 **18 列**（含 `au_futures_close`/`ag_futures_close`，`src/data/overseas_macro.py:51-52`），**活表只有 16 列**（PRAGMA 实测）。`CREATE TABLE IF NOT EXISTS`（`:240`）对已存在的表是空操作 ⇒ 后加的两列**从未迁移** ⇒ INSERT 必然抛错，而调用点 `web_server.py:1847-1848` 是 **`except Exception: pass`**。表内只有 **1 行**，date=`2026-09-12`（功能上线当天的手工测试）⇒ **此后每个交易日的 `pre_market` 调用都在失败，5 个交易日，零告警**。项目里 `environment_encoder.py:215-221` 有 ALTER TABLE 补列的先例，说明这个坑**知道**，这张表漏了。

## ⚠ 一个我上一条消息没说清、但会影响机制成败的caveat

我写的「枚举 → 未分类即报出」如果**直接上线**，第一天就会打出 **38 条 UNCLASSIFIED** —— 而 `freshness_sentinel.py` 自己的 docstring ② 已经写明：**第一天就变噪声源的哨兵，会教会所有人忽略它，那比没有哨兵更坏**。

所以正确的上线顺序是：**deny-by-default 的骨架 + 拿我这张表当 day-1 基线预填**（38 张全部显式归类，含 `NON_SENSOR` 的显式理由），**之后**新增的表才是唯一会触发 `UNCLASSIFIED` 的东西。这样"新表逃逸"被堵住，而第一天是安静的。**请把这条转给写守卫的那位** —— 否则它很可能要么造成噪声洪水，要么退回白名单形状。

另：`observation_overseas_macro` 的 `lag` 读不出来（只有 1 行且在 6 天前），这本身就是**「lag 一个指标套所有表」失效的第三个证据**（前两个是 `observation_plate_boom` 的事件门控、`daily_basic_monthly` 的月频）—— 单靠新鲜度判据**抓不到这个缺陷**，得靠 deny-by-default 的枚举把它暴露出来。这恰好是这套机制的立项理由。

## 全程只读

未写任何文件、未碰 `scripts/freshness_sentinel.py`、未改代码/配置/库、未复制生产库。所有库查询 `mode=ro` + `timeout=30`。

**未核（不美化）**：`observation_overseas_macro` 的列错配是**读码+PRAGMA 推导**的确定性结论，**我没有执行那条 INSERT 证伪**；漂移引入时刻不可知（`git log -L` 显示它已在 `4686b76`「09-15 VCS 起点」快照里，早于版本控制）；12 张表的「仅未点名」；`exec_fills`/`exec_nav` 真空成因未判；`goal_ledger` MAX=08-27 早于闸门 09-05 的原因未查明。
