# 分片报告：p0-factorpnl-lock

> 队：session-bdd4595b
> 描述：P0-1 factor_pnl lock root cause
> 分身文件：`agent-ap0-factorpnl-lock-c36fe34411a3fbb8.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

P0-1 取证完毕已回报 team-lead。

## 根因（一句话）

`market_data.db`（WAL，全库单写锁）被**两条互不知情的流水线同时写**：A 线 = web_server 内 scheduler（只用进程内两个全局布尔 `_post_market_running`/`_factor_pnl_running` 互斥），B 线 = schtasks 外部批处理 `backup_task.bat:26` 的 `backfill_qfq_daily.py --days 30` —— 它与 A 线 `qfq_daily` handler 跑**同一个脚本、写同一张 `stock_daily_qfq`**（`src/web_server.py:1557`）。`.bat` 读不到 scheduler 的进程内旗标，双方也没有任何锁。

## 关键证据链

- **判定持锁者的方法**（最硬的一步）：`web_server.stdout.2026-09-16.log` 行 850-852/873/876-878 显示 **5 个不同的 scheduler 侧写者全部自报 `database is locked`**；WAL 同一时刻只有一个写者，持锁者不可能同时是报错者 → **持有者在 scheduler 之外**。876/877/878 间隔恰 6 秒，与 5s `busy_timeout`（`backfill_qfq_daily.py:103`）超时形态一致，说明锁被**连续**持有 >2 分钟。
- **B 线 09-16 确实在场**：`backup_log.txt` 显示 `backfill_qfq_daily.py --days 30` 从 ~16:00 一直活到 **23:01:34**。
- **`_qfq_baostock_run` 的 docstring 明写「qfq_daily 窗口内 stock_daily_qfq 唯一写者是本子进程」——这个假设可证伪**，且还被用作停滞检测的进度信号。

## 三条更正（总账前提有误，均为实测）

1. 「12 项落后」：实测 12 个 factor 键**全部 `max=2026-09-17`，各落后 1 个交易日**，且该滞后是**设计内**的（`scheduler.py` SCHEDULE 注释：factor_pnl 用昨日 qfq）；09-16 那格 12 项**都在、无洞** = 全量重算已自愈。「4 个 dt_inst_net 键只到 09-14」现已不存在。
2. 「下游 deadzone/env 停在 09-14」不成立 —— 实测 `updated_at=2026-09-18T18:42/18:44`、`last_date=2026-09-17`。
3. 任务书说 PID 18988 是生产进程 —— **错**，它是 `golden_test_generated --nperm=20`（09-19 00:47 启动）；真 web_server 是 PID 30040。

## 影响优先级的一条附带发现

`FinAgent_Backup` **当前是坏的**（`LastTaskResult=255`；`backup_log.txt` 全文件 32 条 `关键备份` marker，最后一条是 09-16，09-17/09-18 无）。**含义：18:30 的双写风险当前是被「外部链自己跑挂」掩盖的，没被修掉；链一修好 P0-1 立刻复发。** 建议与 P0-1 同期排期。

产出文件：`C:/Users/<USER>\finagent\docs\evidence-20260919-p01.md`（含每条命令原文、原始输出、置信度、4 个未应用的 patch diff、判据自检表）。红线全程遵守：只读连接、零写库、零代码改、零 git 写、未杀进程，只写了这一个文件。
