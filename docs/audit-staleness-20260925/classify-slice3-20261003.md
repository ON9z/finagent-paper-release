# 未收口分类 · 分片 3（2026-10-03）

> 口径 = `classify-criteria-20261003.md`（派片前冻结）。
> 判据规则：REBUILD = 点名一个**已存在的具体工件**（脚本/表/列/通路）**停止或从不工作**；OPEN = 有未完成的活但**没有已坏的现有工件**；CLOSEABLE = 活已干完 / 前提消失 / 被更强条目取代。
> 置信：`一手` = 我自己读过被指源码（仅 T4、57）；其余 `转述` = 只读账本格内的话，我未跑库/未逐条复核。

| id | class | 判据一句话 | 置信 |
|---|---|---|---|
| H2 | OPEN | `web_server.py:1449` 的 `守护未扫描` 判据仍在（开盘必误扣15），要补的 `status_since` 全仓0命中 ⇒ 是「还没做」不是「做坏了」 | 转述 |
| O2 | OPEN | `collect_concept_boards_ths.py:177` 的 `_acquire_lock` 裸 PID 锁 + TOCTOU 未修，但脚本本身近期跑成功（`concept_member_snapshot` max=09-25）⇒ 现有对象没坏 | 转述 |
| O4 | OPEN | `FinAgent_ConceptBoard` 的「按返回码判完成」守卫/消费者全仓实测0读取点 ⇒ 无已坏的现有对象，待建的是双向判据 | 转述 |
| T4 | REBUILD | `_redeploy_cash` 通路永不可达：`trading_daemon.py:2085` `pf._session.commit()` 在 `use_sqlite3` 路径上因 `portfolio.py:131` 已 `return` ⇒ `_session`(`portfolio.py:133`) 从未赋值（一手读码） | 一手 |
| 1 | REBUILD | `observation_factor_pnl` 表 09-24 整场0行、09-23 缺4因子（与09-16同签名）；治本补丁 `src/utils/job_lock.py` 跨进程锁不存在 | 转述 |
| 2 | OPEN | #352 第0层输入未扩充（`factor_generator` 假设队列 mtime 陈旧4天），卡点=PandaData 采购（归用户） | 转述 |
| 4 | OPEN | `factor_registry.seed()` 仍零程序化调用点（唯一调用方 CLI），剩的是加 cron 自动化（归用户） | 转述 |
| 10 | OPEN | `daily-check` 未接任何调度入口（进程内 `TradingScheduler` 14 事件无它）⇒ 待建入口（归用户） | 转述 |
| 12 | OPEN | PandaData 模块未购买=采购决定（`pandaai-cli --help` 无 `panda_data`），归用户 | 转述 |
| 14 | OPEN | `futures_minute`（56,632,579 行）已终态拉完，但期货日内时序因子仍未立项（K1） | 转述 |
| 16 | OPEN | 观察表逐表定 cadence：3 张已随 `stock_daily` 同沿 + `observation_plate_boom` 属 EVENT_GATED，自声明继续跟踪 | 转述 |
| 17 | OPEN | `pre_gate_signals` 冻结哨兵（自定闸「当日≥40」）：09-30=447 通过，自声明「不因一次恢复而闭」 | 转述 |
| 24 | OPEN | 成本口径 B/C 未重跑(#362)，致 `W59` 闸恒 False；重跑是数据动作（归用户） | 转述 |
| 27 | OPEN | 全仓无一长跑脚本写代码版本签名（`git rev-parse` 仅命中取证脚本），卡点=「长跑作业」对象集未定义 | 转述 |
| 35 | OPEN | 同 H2 的同一对象（35 是编号行，判词在 H2），`status_since` 未新增 | 转述 |
| 38 | OPEN | 同 O2 的同一对象（编号行，判词在 O2），三件失效（PID复用/TOCTOU/`_release_lock` 属主盲）仍在 | 转述 |
| 40 | OPEN | 同 O4 的同一对象（编号行，判词在 O4） | 转述 |
| 42 | OPEN | valuation 回补已落在 `stock_daily_qfq`；残项=判据仍指 `stock_daily` 的 pe_ttm/pb/total_mv/circ_mv（全NULL，属 D11 设计） | 转述 |
| 45 | OPEN | PEAD 的 `pub_date` 信息已就位（`factor_backtester` 已接线），残项=PEAD 重测本身未做（K1） | 转述 |
| 52 | OPEN | `pending_orders` 无 `expires_at`、`async_orders.py` 六词 0 命中 ⇒ 作废/保留策略未建（归用户）；当前 0 pending 空满足 | 转述 |
| 53 | OPEN | `sim_positions` 0 行 ⇒ 判据处「零对象」态（K11，⛔不许闭）；「26只净额≠0」原判据复现不出 | 转述 |
| 55 | OPEN | `nlp_pipeline.py:143 extract_entities` 覆盖率仅 2.28%(69/2971) 且只认括号码、无阈值(D12 永不可闭) | 转述 |
| 56 | CLOSEABLE | 两半前提均消失：T+N 回填机制已落地(15条)＋实测 `portfolio_id=2` 无 hour≥15 的 BUY ⇒「鳄鱼盘后5笔」集合不存在 | 转述 |
| 57 | REBUILD | `src/replay/universe.py:9-11` 断言「猎豹稳态只跑核心扫描」与现码相反（`trading_daemon.py:912-913` 两账户都全扫）⇒ 重放宇宙模型作废待重做（一手读码） | 一手 |
| 58 | OPEN | `trading_daemon.py:1196` anomaly 硬编码 `confidence=0.45` 逐字成立（667笔BUY全0.45），是否缺陷/有意兜底待裁 | 转述 |
| 60 | OPEN | `gh auth status` 逐字「not logged into any GitHub hosts」；是否登录是决定(归用户)，且全仓无脚本/钩子调用 gh | 转述 |

⚠ 两处与格内自述冲突（我按性质判、非按格内判决）：
- **56** 格内贴着审计的「⛔不许 close」，但两个前提（机制已落地 / 具体集合不存在）都已消失 ⇒ 判 CLOSEABLE，请复核（本片唯一 CLOSEABLE）。
- **42** 格自称「对象层面已无剩余工程」，但仍带订正标记且判据未改对 ⇒ 按 OPEN（残项=改判据）。

## 疑似新立项

**无。** 这些格内顺带提到的旁生缺陷（O2 的 TOCTOU+`_release_lock` 属主盲、55 的 `company` 分支实测 0 条、56 的 3 笔 `executed_at=00:05`、42 的 pe_ttm 覆盖率 78.4% vs pb 96.1%）**都已写在账本格内**，不是「账本里没有的新缺陷」，且多项自标「未核」。

`本片 26 条：REBUILD 3 / OPEN 22 / CLOSEABLE 1`（⚠ 派单写「27 条」，实列 26 — 4 字母 + 22 数字）
