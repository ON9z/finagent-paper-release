# 分片报告：sentiment-coverage

> 队：session-bdd4595b
> 描述：情绪指标缺口影响分析
> 分身文件：`agent-asentiment-coverage-4c1d327b3e32a983.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

情绪域覆盖审计完成，已提交 `23d110d`（单文件，未用 `git add -A`，无 amend/reset/rebase）。

**报告**：`C:/Users/<USER>\finagent\docs\evidence-20260920-sentiment-coverage.md`

## 先核现状的结果
`limitup_pool_ths.py` 的缺口根因定案**已由 `cf35e50`（limitup-gap-fill）提交**、工作区干净 ⇒ 我不重做根因/台账，只做消费端审计。

## ① 消费者枚举
写者 6 / 分析层 9 / 交易路径 5 / 研究观察层 4 / 回测脚本 11，全部带 `路径:行号`。

关键结构性事实：`src/analysis/short_term_sentiment.py` 的涨停数、连板梯队、赚钱效应、晋级率、情绪周期**全部由 `stock_daily` 纯计算**（文件头 docstring 第 3-5 行明说）⇒ **交易路径根本不接触这 219 天缺口**。仅 `seal_quality`(:292) 与 `daban_opportunity`(:437) 依赖 THS。

## ② 缺口不是随机的（本次核心量化）
失败时代（2023-07..2024-05）内按热度三档的缺失率：**24.6% / 45.5% / 70.4%** —— 单调剂量反应（限频型）。>150 家的日子缺 **8/28**；**全样本第 3 热的一天 2024-02-08（505 家）完全不存在**。全样本天真对照会掩盖（t=+0.15），**必须同代内对照**才看得见。

## ③ 对既有结论的影响 —— 分口径，且是实测
- **封板时序类：未被抬高，反而保守**。日度 IC 面板 n=1370，全样本与"剔除缺口日"**完全相同** —— 缺失日在面板中结构性不存在，"剔除"是恒等操作。且被删的热日 IC **更强**（−0.1282 vs 冷 −0.0625）⇒ 保留样本 |IC| 偏低 ⇒ **t=−20.22 是保守估计，缺口造不出这个信号**。
- **水平/阈值/极值类：受影响**（上尾无支撑），按死结论对称要求同时写明。

## ④ 真正的每日活跃缺陷不在那 100 天
- `seal_quality`/`daban_opportunity` 的日期取自 `MAX(limitup_pool_ths)` 而非今天 ⇒ 09-15 的 THS **22:38 才落库**，18:30 作业于是重写 09-14、`return True` 打 **"ok"** ⇒ **09-15 观察永久丢失**。（我曾假设"写错日期"，用 `MAX@写入时刻` 复核后**被自己的证据证伪** —— 行内容始终正确，错的是**哪一天被写**。）
- 三个 `record_*` **全部静默吞异常**：`web_server.stdout.2026-09-16.log` 逐字有 `database is locked` 三连 + `skip, skip, skip`，**调度器仍记 `status=ok`、notifier 永不发送**；同小时 `factor_pnl` 同样报错却上抛记 `failed` ⇒ **同一现象两套失败策略**。观察层两张表**自建成起只有 4 天数据**。
- 锁竞争根因：18:30-18:32 四件重活（factor_pnl / qfq baostock / tushare 兜底 / 观察层）抢一个 11.6 GB SQLite。

## ⑤ 附带发现
交易路径 **fail-open**：`trading_daemon.py:3132` 在 `cycle_info is None` 时默认 `"启动期"`（四态中最宽松），**静默关闭冰点期 BUY 硬过滤**。不被本缺口触发，但同类锁竞争可达。

## 对另一成员的硬约束
若 `limitup-gap-fill` 用 mairui 填充：两源**仅 32.9% 的日子完全相等**，2020-2022 段 mairui **系统性低 −7.1%**（96/100 缺口日落在偏置仅 +1.3% 的区段 ⇒ 填 96 天可接受、**2022 那 4 天必须标定或标 NaN**）；`limit_up_reason`/`is_st`/`is_new` **无等价物**（`hy` 在那 100 天填充率 **0%**）⇒ **禁止插值**；`fbt` 存在 `HH:MM:SS`(≤2024) / `HHMMSS`(2025+) **双格式**。

## ⇒ 下一步
12 条，落在报告 §7（P0 观察层守卫+notify+错峰+补回；P1 填充范围/NaN/有效上界 716；P2 fail-loud；P3 并集哨兵）。其中 **3 条显式标「未核」**：`sentiment.py:compute_sentiment_from_db` 内部源未逐行读完、5003 是否永久采信 `cf35e50` 未独立复跑、`observation_plate_boom` 的「缺 1168 天」经校准实为**事件驱动表的稀疏设计而非缺口**（避免误报）。
