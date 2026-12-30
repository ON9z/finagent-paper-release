# AUDIT-S8（人读） — 未收口审计 · 第 S8 片（含 §8 D6–D13 追加分类）

> 账本读数基线 = commit `9db6ebb`（`docs/backlog-master-20260917.md`）
> 分配 20 条 = 已读 20 = 已判 20。全部判定均带 probe（命令 / `文件:符号名` / 库查询）。
> ⛔ 本片**未改**账本 / `src/**` / 生产库，未跑任何 git 写操作，未重启任何进程。

## 汇总（D1–D5 与 D6–D13 并列）

| 项 | 数 |
|---|---|
| 已审 / 分配 | **20 / 20** |
| stale · ok · unverifiable | **8 · 11 · 1** |
| 建议 close | **0** |
| 建议 update_cell · split · keep | **13 · 1 · 6** |

**类别分布（一条可多类，故合计 > 20）**

| 类 | 条数 | id |
|---|---|---|
| D1 虚高 | 3 | `D1` · `55` · `56` |
| D3 判据腐烂 | **11** | `D1` `53` `55` `56` `57` `58` `118` `119` `120` `123` · `51` |
| D6 落后（时滞） | **8** | `D1` `E2` `51` `56` `57` `118` `120` `121` |
| **D7 条目间矛盾** | **3** | `D1`(↔`#72`) · `T4`(↔`#142`) · `T9`(↔`audit-2026-09-13-findings.md:188`) |
| D8 与设计冲突 | **2** | `D3` · `52` |
| D9 逻辑矛盾（判据自败） | **2** | `T7` · `53` |
| D10 外部世界漂移 | **1** | `51`（⚠ `T9` 外部查证**失败**，未计入） |
| D11 与代码现状矛盾 | **2** | `55` · `57` |
| **D12 无判据 ⇒ 永不可闭** | **6** | `51` `53` `55` `56` `57` `123` |
| **D13 对象已消失** | **2** | `118` `121` |
| none（probe 过、未发现脱节） | 2 | `117` `122` |
| D2 / D4 / D5 | 0 | — |

## §8 新增三类：本片最值钱的四条

### ⭐ 1) `D7` 实测坐实：`T4`(=`#87`) 与 `#142` 对**同一对象**断言不相容 —— 两边都有硬证据

- `T4`/`#87`（账本:2061/:2313）：「`trading_daemon.py:1743 pf._session.commit()` 在 sqlite 路径抛 AttributeError ⇒ `_redeploy_cash` 是**不可达死代码**」。
- `#142`（账本:2703，**已标 `✅ 已修` @`d33c18e`**）：「08-13 `000063`（14:30:09 + 14:45:43，各 1700 股，**`radar_redeploy` 经 `_auto_prune_positions` 每 15min 触发两次**）」。
- **我的实测（决定性）**：只读 SQL `sim_trades LEFT JOIN sim_orders` ⇒ **id 176 / 177 是两笔 `notes='radar_redeploy'` 的 BUY，各 1700 股 @34.03** ⇒ `#142` 的描述逐字兑现 ⇒ **`_redeploy_cash` 在 08-13 确实执行过并重复下单**。
- 代码态今天确实不可达：`paper_broker.py:16` 的 `PaperPortfolio` 就是 `portfolio.py:56` 那个类，`use_sqlite3=True` 在 `:129` `return` 早于 `self._session`（`:133`），且 `portfolio.py` **无 `__getattr__`/`_session` property**（已 grep）⇒ `pf._session.commit()` 必抛，被 `_auto_prune_positions` 的 `except Exception: logger.debug` 吞掉，`:2001` 的 `_redeploy_cash` 到不了。
- ⇒ **两条断言的相容解释只有一个**：`pf._session.commit()` 这行是 08-13 **之后**引进的（或该路径当时走 ORM）。**⛔ 我无法判定是哪一种（仓史只到 09-15）⇒ 这一层标未核。**
- **⭐ 连带结论**：`#142` 的 `radar_redeploy` 半是**修在一个今天不可达的函数里**（`self._session_bought(...)` 在 `_redeploy_cash` 体内）⇒ 该半的「已修」需要重判（08-05 `300290` 那半是信号路径，不受此影响）。
- ⇒ 按 D7 要求**两条 id 都报**：`T4` 与 `#142`。（另注：新增的 `pf._session` 不可达，与 `_auto_prune_positions` 的作用域无关，`_auto_prune_positions` 本身在 `trading_daemon.py:643` 有活调用点。）

### ⭐ 2) `D13` 实测：两条待办的**对象已经消失**

| id | 条目要修的东西 | 实测 |
|---|---|---|
| `118` | `migrate_cache.py` 迁移 **11K 个 FileCache JSON** 后删源 | `<EXCLUDED_DATA_ROOT>\cache` 现仅有 **5 个 `*.json`**（含 `ant_knowledge.json`）+ `cache.db` ⇒ 迁移早已完成、源已删净 ⇒ **条目指向空处**。⚠ 加重：今日重跑会把现存 5 个 json 一并 `unlink`（删除集合 ⊋ 导入集合，含非 FileCache 的 json）。 |
| `121` | `launch_backfills.py` 的 `WAIT_PIDS = [27416, 2516]` 硬编码 PID 等待 | `tasklist /FI "PID eq 27416"` 与 `"PID eq 2516"` **均「没有运行的任务匹配指定标准」** ⇒ 要等的两个进程已消失；且该脚本全仓**无消费者**（只被账本/文档提到）⇒ 一次性编排早已跑完。 |

### ⭐ 3) `D12`（无判据 ⇒ 永不可闭）单独统计：**6 条**

| id | 为什么没有任何可判定的完成条件 |
|---|---|
| `51` | 「OS 层 Modern Standby / 合盖未禁用」**未指明哪一项设置/哪个 GUID**；且「Modern Standby」这半在本机**永不可达成**（固件不支持 S0）⇒ 永不可能被判定为「做完」。 |
| `53` | 判据现在**永不可红**（`sim_positions` 空表 ⇒ 零对象也「通过」）⇒ 谁也关不掉。 |
| `55` | 「无实体映射」这个二值口径**已被证伪**（实测 2.4% 覆盖），而真正的意图（覆盖率够不够）**没有任何阈值**。 |
| `56` | 「鳄鱼盘后 5 笔 BUY 被回测」**没有判定口径**，且该集合本身**定位不到**（portfolio_2 无 hour≥15 的 BUY、决策 context 无账户键）。 |
| `57` | 「需 replay 回测」**没写测什么/测几天/什么算过**。 |
| `123` | 「6 个 readiness checker、5 个 money-flow 写入方、7 个 backfill 变体」——**一个名字都没点** ⇒ 无法判定「删干净了没有」（也正因此 D13 无法判）。 |

⇒ 这一类正是用户说的「**遗留过久**」的**结构性根因**：不是没人干，是**干完了也无法证明**。

### ⭐ 4) `D6`（落后）两条实测最硬的

- **`51`**：条目写的路线是「OS 层禁用睡眠」，而项目**真正在用的做法**是进程内 `_prevent_sleep()`（`src/agent/scheduler.py:339`；调用点 `scheduler.py:581` · `web_server.py:2256/2724/2821`）⇒ 路线已被取代，条目没更新。**且 `D10` 命中**：Microsoft Learn「新式待机」官方页逐字「**无法通过更改 BIOS 中的设置来完成 S3 和新式待机之间的切换。在没有重新安装完整 OS 的情况下，Windows 不支持切换电源模型**」+ 本机 `powercfg -a`「待机(S0 低电量待机) 系统固件不支持此待机状态」⇒ 条目的外部前提对本机不适用。
- **`57`**（与技术替代耦合的落后，本片最贵的一条）：条目要求「replay 回测猎豹全宇宙扫描」，而 replay 的宇宙模型 `src/replay/universe.py:1-16` 记的是 **`_acct_tick` 之前**的行为（「猎豹稳态只跑核心扫描、非 750 轮转」）；实盘 `trading_daemon.py:_execute_trading_cycle`（`:859-868`）用 `_acct_tick`+`_full_phase=5` 让猎豹**每 10 个自己的 tick 轮转 750 只**，`__init__`（`:311-315`）自己的注释逐字写着旧写法的害处 ⇒ **尺子量错了对象**（同时命中 `D11`：断言与现码行为相反）。

## 建议 close 的

**无（0 条）。** 20 条逐条过 K1–K14 后全部至少命中一条：`D1`(K1·K2·K5) · `D3`(K12·K2) · `52`(K12·K2) · `51`(K3·K2) · `53`(K11) · `55`/`58`/`120`/`123`/`118`/`121`(K9) · `56`(K3·K6) · `119`(K5) · `57`/`E2`/`T4`/`T7`/`T9`/`117`/`122`(`-`，但各自被 `D6/D7/D9/D12` 的实质问题挡着)。

## 建议 update_cell 的（**13 条**；格与事实不符但**不许闭**）

| id | 该改成 | 拦它的 K |
|---|---|---|
| `D1` | `🚧 工具已建、接线未做（= #72）`；证据改为「190 行系 2026-08-30 07:58 单次爆发（已重归因 OS 关机窗口）；2026-09-25 实测节拍≈60s」 | K1·K2·K5 |
| `D3` | 加一句「⚠ 修法**不是**给窗口加上界 —— 硬窗口正是 09-04 database-is-locked 的成因；应让显式标志自愈」 | K12·K2 |
| `51` | `⚠ 前提不适用于本机：固件不支持 S0（powercfg -a 逐字）；睡眠路径已封（STANDBYIDLE/HIBERNATEIDLE=0x0 从不）；合盖动作 LIDACTION 本方案未暴露 ⇒ 未核；且本项无判定口径（D12）` | K3·K2 |
| `52` | 加一句「正确修法是**有年龄上限的保留策略**，⛔ 不是一刀切过期 —— 跨日 pending 是 `place_t3_order`/分批入场/次日验证的**设计**」 | K12·K2 |
| `53` | `实测 2026-09-25：83 组数量净额【全 0】；sim_positions/exec_positions 各 0 行 ⇒ 不可复现；⚠ 判据现空满足（零对象）且永不可红` | K11 |
| `55` | `实体抽取【存在但极稀疏】：含 stock_code 实体的文章 64/2711=2.4%；⚠ 列名 *_json 实为 Python repr（json.loads 抛错）；⚠ 无阈值 ⇒ 永不闭` | K9 |
| `56` | `「每日落盘 + T+N 对账」已落地（memory.py:backfill_tn_outcomes, horizon=3；23 条决策中 15 条已回填）；⚠ 「盘后 5 笔」定位不到、决策 context 无账户键 ⇒ 无判定口径` | K3·K6 |
| `57` | 加一句「⚠ 前置是**先修 `src/replay/universe.py` 的宇宙模型**（它记的是 `_acct_tick` 之前的猎豹），否则回测量错对象」 | - |
| `58` | `机制仍在（:1149 硬编码 0.45）；「330」是 08-27 单日快照（当日实测 331），现总量 667 ⇒ 改用派生命令` | K9 |
| `118` | `⚠ 对象已消失：源 11K JSON 已迁完删净（现仅 5 个 json + cache.db）；今日重跑会把这 5 个也 unlink ⇒ 条目应改为「脚本退役」而非「修锁」` | K9 |
| `119` | 拆成两半（见下） | K5 |
| `120` | `⚠ 「每日跑」不成立：schtasks 全量 372 行无 backfill_task、无代码消费者；真正残留 = 文档/文件头声称了一个不存在的调度` | K9 |
| `121` | `⚠ 对象已消失：两个硬编码 PID 均不存在、脚本无消费者 ⇒ 待办指向空处；处置（删脚本 / 改写判据）需点名` | K9·K2 |
| `123` | `方向成立但三个数低估，且**没有任何名字** ⇒ 判据须改成派生命令（readiness 46/38 无消费者 · money\|flow 10/7 · backfill 42/12）` | K9 |

## 建议 split / 立项的

- **`119` 拆半**：`scripts/optimize_db.py:optimize_database` 的 VACUUM **无 try/except**（只有 `finally: conn.close()`）⇒ `main()` 的循环无保护 ⇒ **整脚本中止**（本半句成立，且它有活计划任务 `\FinAgent-DB-Optimize` 每周日 02:00）；`vacuum_db.py:vacuum` **逐库 except 后继续** + `busy_timeout=30000`（#130）⇒ **本半句不成立**。
- **⭐ 立项（新，`D7` 连带）**：`src/replay/universe.py` 的宇宙模型已作废（记的是 `_acct_tick` 之前的猎豹）⇒ 在它被修正前，任何「猎豹扫描宇宙」的 replay 结论都不可用；建议单列一条并**在标题写明它挡着 `#57`**。
- **⭐ 转出（跨片，非我片条目）**：`#142` 的 `radar_redeploy` 半建议重判（其修复落在今天不可达的函数里）—— 我**只**核了 `_redeploy_cash` 的可达性，**没有**审计 `#142` 全文。

## ⛔ 反向样本：格写闭而事实没闭的（D2）

**本片 20 条首标记全部是未闭形态**（`未修`×6 / `开`×14）⇒ **D2 = 0 条**。
反向的那一头有一条：`D1` 写「未修」而 `scripts/watchdog_ctl.py`(9469 B)+`tests/test_watchdog_budget.py` **已就绪** ⇒ 格**比事实悲观**（与 `#72` 的 `🚧` 口径不一致，已按 `D7` 报双 id）。
⚠ 且 D2 的**镜像**在本片新出现一条：`#142` 标 `✅ 已修`，而它修的 `radar_redeploy` 半落在**不可达**函数里（见 `D7`）。

## 外部查证记录

| 查了什么 | 源（类别） | 结论 |
|---|---|---|
| Modern Standby / S0 低功耗空闲是否可由 OS/BIOS 切换 | **官方页**（Microsoft Learn「新式待机」，`http_status=200`，真 fetch） | 逐字「**无法通过更改 BIOS 中的设置来完成 S3 和新式待机之间的切换。在没有重新安装完整 OS 的情况下，Windows 不支持切换电源模型**」+「新式待机的进入触发之一 = **合上盖子**」⇒ 支撑 `51` 的 D10/D3（本机固件不支持 S0 ⇒ 该半不适用；合盖半因方案未暴露 LIDACTion 仍**未核**） |
| 哪些 ETF 支持当日回转（T+0）/ 股票型 ETF 是否仍 T+1（`T9` 的外部制度前提） | 尝试：上交所/深交所/csrc 域限 search + `research` + 直取 SSE 页 | ⛔ **查证失败**：SSE 页 `stage_timeout`、域限 `research`「No sources could be found」、搜索引擎池 degraded（5 引擎中 duckduckgo/wikipedia/marginalia/mojeek 全 breaker-open，仅 bing 可用且返回大量不相关结果）⇒ **D10 这一项【未核】，⛔ 未计入命中**。⚠ 唯一的旁证是**本仓内**的实盘记录 `docs/evidence-20260919-defect-trading.md:29`（513310 08-25 同日一卖走**直写 SQL**）⇒ 制度被当作存在用过，但**不是官方源**。 |
| `timeout.exe` 无 stdin 即秒退 | 未上网 —— 本机 `watchdog.bat` 实测节拍≈60s（直接测量优先于文档，准则 16） | 见 `D1`：机制真、前提未满足 |

## 覆盖自查

| 数 | 值 |
|---|---|
| 分配条数 | **20** |
| 已读（回到代码/库/OS/官方页逐条 probe） | **20** |
| 已判（JSON 内 20 条 `class`+`verdict`+`action` 齐备） | **20** |

**逐条 probe 一栏**（每条都点名「我跑的命令 / 我读的 `文件:符号名`」）：
`D1` `grep -n timeout watchdog.bat`(4 处) · `grep -c watchdog_ctl`=0 · python 聚合 `watchdog.log` 294 行 · `.watchdog.lock` mtime 双采样(46.9→51.9s) · `Win32_Process`；`D3` `web_server.py:_post_market_active` / `:_health_monitor`；`E2` `trading_daemon.py:_tick`(:439/:564) · `_run`(:413) · `_stop_evt`；`T4` `portfolio.py:__init__`(早退 :129) · `PaperPortfolio` 类身份(`portfolio.py:56`) · `__getattr__` grep · 只读 SQL `sim_trades`(000063 id176/177) · `trading_daemon.py:_auto_prune_positions`/`_redeploy_cash`；`T7` 只读 SQL 两格式(7069 vs 0) · `risk_manager.py:check_market_breadth` · `grep -rn panic_mode`；`T9` `trading_daemon.py:_execute_trading_cycle`(:1630-1645) · `portfolio.py:sell`(:638-644) · `evidence-20260919-defect-trading.md:29/:71`；`51` `powercfg -a`/`-q SUB_SLEEP`/`SUB_BUTTONS` · `Win32_SystemEnclosure` · `_prevent_sleep`(scheduler.py:339) · MS Learn 官方页；`52` `PRAGMA table_info(pending_orders)` · `async_orders.py` 全文 · `place_t3_order` docstring · 只读 SQL 状态分布；`53` 只读 SQL 双口径 + 两表 COUNT；`55` 只读 SQL `entities_json` 统计 · `json.loads` 严格解析 · `src/data/news/nlp_pipeline.py:extract_entities`；`56` `memory.py:backfill_tn_outcomes` · agent_memory.db 决策统计 · portfolio_2 成交小时分布；`57` `replay/universe.py:1-16` · `trading_daemon.py:_execute_trading_cycle`(:859-868) · `__init__`(:311-315)；`58` `trading_daemon.py:_scan_signals`(:1149) · 只读 SQL confidence 分布；`117` `grep -c timeout`=0 · `is_trading_day` · 三步骤脚本存在性 · `weekend_task.bat`；`118` `migrate_cache.py` 全文 · `<EXCLUDED_DATA_ROOT>\cache` 现况；`119` `scripts/optimize_db.py:optimize_database/main` · `vacuum_db.py:vacuum` · schtasks；`120` `backfill_task.bat` · 全仓 grep · schtasks 372 行 · 只读 SQL `money_flow_daily`；`121` `launch_backfills.py:WAIT_PIDS/_running` · `tasklist /FI PID eq`；`122` `check_fetch_status.py`(:18/:107) · 全仓 grep；`123` 三类文件名现算 + 四面消费面检索。

## 异常 / 给队长的备注

- ⚠ `logs/tmp_handoff/*.json` 被 `.gitignore` 覆盖 ⇒ **落盘但不入库**（我只写文件，未做 git 操作）。
- ⚠ 只读连接 `file:...?mode=ro`；**未**执行任何写库语句/PRAGMA 写。
- ⚠ 有一条判不了（`56` 的「盘后 5 笔」集合）已按铁律写 `unverifiable`；另有一项外部查证**失败**（`T9` 的 ETF 制度）已如实标「未核、不计入命中」。
- ⚠ `D1`↔`#72`、`D3`↔`#77`、`E2`↔`#82`、`T4`↔`#87`、`T7`↔`#89`、`T9`↔`#91` 是同一条缺陷的多 ID ⇒ 回写必须成对（本片 6 条 × 2 = 12 行描述 6 个缺陷）。
- ⚠ 本片新增的**跨片转出**只有一条：`#142`（见上）。

---

# §8 第二遍（补记 · 有界复过 D6–D13 · 2026-09-25 14:14）

> 起因：队长合账量到「8 片里只有 S4/S6/S7 的 `class` 出现 D6–D13，S8 为 0」。
> **实测归因：队长读的是我 **14:07 的 round-1 版**（那一版 `class` 只有 D1/D3/none，D6–D13 确为 0）。
> 我在 **14:14** 已按 §8 复过一遍并落盘；`docs/audit-staleness-20260925/AUDIT-S8.json` 这份副本**已同步到 14:14 版**
> （两份 `class` 计数逐类相同，见下），MD 副本同。⇒ **本条不是漏做，是读数时点早于落盘。**

## 第二遍做了什么（有界，⛔ 未重做 probe）

只对**已有 probe 支撑**的条目补 `class`（只动 `class` 与 `why` 两字段）；**只跑了 5 条便宜的新证据**，均在原 probe 之上做一次增量：

| 新增便宜 probe | 用途 | 输出 |
|---|---|---|
| `grep -rn "def prevent_sleep\|prevent_sleep()" src/` | `51` 的 D6 | `_prevent_sleep` 定义在 `src/agent/scheduler.py:339`，调用点 `scheduler.py:581` · `web_server.py:2256/2724/2821` |
| `ls`/`pathlib.glob` on `<EXCLUDED_DATA_ROOT>\cache` | `118` 的 D13 | **5 个 `*.json`**（含 `ant_knowledge.json`）+ `cache.db` ⇒ docstring 的「11K JSON」已迁完删净 |
| `tasklist /FI "PID eq 27416"` / `"eq 2516"` | `121` 的 D13 | 两条均「**没有运行的任务匹配指定标准**」 |
| `grep -rn "_auto_prune_positions\|_redeploy_cash" src/` + `PaperPortfolio` 类身份 + `__getattr__` grep | `T4` 的 D7 | `_auto_prune_positions` 活调用点 `trading_daemon.py:643`；`PaperPortfolio` = `portfolio.py:56` 同一个类、sqlite 路径 `:129` 早退于 `self._session`(`:133`)、**无 `__getattr__`** |
| 只读 SQL `sim_trades LEFT JOIN sim_orders` (000063) + `money_flow_daily` | `T4` 的 D7 坐实 / `120` 的 D6 | 000063 **id176/177 = 两笔 `radar_redeploy` BUY 各 1700 股 @34.03**；`money_flow_daily` 11,356,139 行 / MAX(date)=`2026-09-24`（钱流新鲜但非该 bat 所采） |

## 第二遍结果（与我 14:14 落盘版逐字一致）

| 类 | 条数 | id |
|---|---|---|
| D1 | 3 | `D1` `55` `56` |
| D3 | 11 | `D1` `51` `53` `55` `56` `57` `58` `118` `119` `120` `123` |
| **D6** | **8** | `D1` `E2` `51` `56` `57` `118` `120` `121` |
| **D7** | **3** | `D1`(↔`#72`) `T4`(↔`#142`) `T9`(↔`audit-2026-09-13-findings.md:188`) |
| D8 | 2 | `D3` `52` |
| D9 | 2 | `T7` `53` |
| D10 | 1 | `51` |
| D11 | 2 | `55` `57` |
| **D12** | **6** | `51` `53` `55` `56` `57` `123` |
| **D13** | **2** | `118` `121` |
| none | 2 | `117` `122` |

## 判据复核（队长授权项 —— 我按「不适用就说不适用」办，⛔ 未硬填）

1. **`D2` = 0（不适用，非「没查」）**：本片 20 条首标记**全部是未闭形态**（`未修`×6 / `开`×14）⇒ 「格说闭而事实没闭」这个方向在本片**没有对象**。⚠ 但本片有它的**镜像**两条，已就地记录：`D1` 写 `未修` 而工具+测试已就绪（格更悲观）；`#142` 标 `✅ 已修` 而它修的 `radar_redeploy` 半落在**不可达**函数里。
2. **`D4`/`D5` = 0**：`D5` 需条目自带**到期日/复核窗口** —— 本片 20 条**一条都没有**（无 `2027-03-31` 型日期、无「最近 N 天」、无核对日）⇒ 判据不适用，⛔ 不是「没看出过期」。`D4` 需条目显式「等 X / 依赖 Y」——本片只有 `56`（依赖 `#71` 账户标签）与 `119`（vacuum 半依赖 `#130`），两者依赖项**都仍未闭**⇒ 方向未反转，故 0 命中（`119` 的 `#130` 那半我记在 `why` 里，未计入 D4）。
3. **`D10` 的判据我做了收窄（并说明理由）**：§5 要求外部查证，但本项目自己的规矩是「**能直接量就别用代理**」。对 `51` 我**两者都做了**：官方页（Microsoft Learn，真 fetch `http_status=200`）+ 本机 `powercfg -a`；对 `T9` 的 ETF 制度**外部查证失败**（SSE `stage_timeout`、域限 research 0 源、5 引擎 4 个 breaker-open）⇒ 我**没有**把 D10 计入 `T9`，只写「未核」。⇒ 建议合账时把 D10 与「外部查证是否成功」绑一起统计，否则会把「查不到」记成「世界里变了」。
4. **`D12` 与 `D9①` 在「空满足」上有重叠，我做了区分口径**：`D9①` = 判据**逻辑上**可被空满足（`53`、`T7` 的 `up/max(total,1)`）；`D12` = **连一个可判定口径都没写**（`51` `53` `55` `56` `57` `123`）。两者可同条出现（`53` 两者都命中）⇒ 合账时 D12 会略高于「纯无判据」的直觉值，这是**故意的**（空满足的判据 = 永不可红 = 事实上永不可闭，与 D12 同效）。
5. **`D13` 与 `K11` 的边界我按定义办**：`K11`=尚未出现（`53` 的零对象）；`D13`=曾经存在已消失（`118` 的 11K JSON、`121` 的两个 PID）⇒ 本片 `53` 归 K11、`118`/`121` 归 D13，⛔ 未混用。

## 第二遍覆盖自查

| 数 | 值 |
|---|---|
| 分配条数 | **20** |
| 逐条过 D6–D13（20 条 × 8 类） | **20** |
| 新跑 probe（便宜） | **5 条命令**（见上表），⛔ 未重做全量 probe |
| 只改动的字段 | `class` · `why`（`verdict`/`action`/`probe` 未因第二遍改动） |

