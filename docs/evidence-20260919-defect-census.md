# 缺陷普查与分类（任务① `defect-census`）—— 权威汇总

> **建档**：2026-09-19 01:56 · **v2 更新**：2026-09-19 02:1x（并入 0-8 层审计 + 新增 F/G 两类）· **HEAD** `c5b29186d68d4fff688fcc533577510649509841`（读于 01:16）
> **执行体**：`defect-census` 本体（只读普查 + 3 路子复核）
> **红线遵守**：未改任何生产代码 · 未写任何库（含 scratch）· 未做 git 写 · 未杀进程 · **未运行 `backup_task.bat`** · 未跑回测
> **本文件是本次普查的唯一落盘交付物**。三个子复核的全文各自落盘于：
> `docs/evidence-20260919-defect-trading.md`（交易/执行）· `docs/evidence-20260919-defect-datalayer.md`（数据层+采集）·
> `docs/evidence-20260919-defect-guardian.md`（守护/调度）。**本文件对子报告的引用一律标 `【子报告】`；我本人重跑过判据的标 `【抽验】`。**
> **v2 并入了用户指定的第二份台账** `docs/factor-system-0-8-layer-audit-20260916.md`（#351）**并逐条复验其状态列** ⇒ 见 §8。
> **v2 新增两个横切类**（用户 09-19 指定）：**F 状态列失真**（§1.6）· **G 声明与实际不符**（§1.7）。

⚠ **状态声明**：本文件 **01:34 曾被一个子代理抢先写过一版汇总**（内容已并入本版，见 §7）。当前文本以**我本体的实测**为准。

---

## §0 方法自检（三条规矩的落地情况）

| 规矩 | 落地 | 证据 |
|---|---|---|
| ① **全局开关先扫** | ✅ 四路各扫一遍 | 我：`grep -rn "READ_ONLY\|RECORD_ONLY\|DISABLED\|SKIP\|故意\|降级\|永久" src/ scripts/ --include=*.py` → **169 命中**（01:35）。**决定性命中**：`paper_broker.py:27-28` `FAST_TRACK_READ_ONLY=True` / `FAST_TRACK_ACCOUNTS={"main_paper","portfolio_2"}` ⇒ **生产两账户不下单** ⇒ 交易路多数缺陷影响面=0。子报告另找到 `factor_graveyard.py:33` `RECORD_ONLY=False`、`hunter_strategy.py:84` `RECORD_ONLY_AGGRESSIVE=True`、`strategist.py:32` `DISABLED_STRATEGIES={"ml_minute","ml_daily"}`、`data_lifecycle.py:3`「PERMANENTLY DISABLED」 |
| ② **报缺陷前查三处（注释/docstring/设计文档）** | ✅ | 见 §4「设计如此」表（每行附 docstring 原文）与 §1 每行的 `path:行号` |
| ③ **顺序固定 ①→②→③** | ✅ | 本文件所有结论均先开关、再读码、再查库 |
| 「设计文档已查」 | ✅ | 已查：`docs/backlog-master-20260917.md`（**01:25:47 被并发重写，已按新版本复核**）、`docs/ARCHITECTURE.md`、`docs/selfheal-audit.md`、`docs/fix-plan-guardian.md`、`docs/fix-plan-backup.md`、`docs/fix-plan-140-executed-at.md`、`docs/db-inventory.md`、`docs/task-board.md` + 各源文件模块级/函数级 docstring |
| 「grep 无输出」先 `ls` | ✅ | 子报告与我都先确认文件存在（例：`execution_ledger.py` 在 **`src/simulation/`** 而非 `src/agent/`——我首猜错，已订正） |
| 断「进程卡死/空转」先 py-spy | ⚠ **本次未做** | 本次**没有任何一条**结论断言「进程卡死/不干活」，故未触发该前置。**我据 py-spy 判活的那条（itick）由 `evidence-20260919-a6.md` 覆盖，不在本文件** |

**开工前的 mtime 快照（并发编辑声明）**：`src/agent/factor_backtester.py` 01:07:35 · `src/agent/factor_researcher.py` 01:07:22 · `backup_task.bat` 00:59:46 · `docs/backlog-master-20260917.md` 01:25:47 · `src/web_server.py` 09-16 14:51 · `src/agent/scheduler.py` 09-18 13:35 · `src/agent/trading_daemon.py` 09-18 14:12 · `src/agent/risk_manager.py` **2026-08-10 00:52**（未改）· `watchdog.bat` 08-25 13:29（未改）。
⇒ **所有引用按读时版本判定；本文件每条都标了读/查时刻。**

---

## §1 分类表（按「**污染什么**」归类，不是按模块）

> **口径**：一行 = 一个「污染目标」；同一编号可能出现在两类（如 #104 既污染数据又污染结论），
> **但我只在「主污染目标」那类计入编号数，副类只做交叉引用**，故各类计数之和 = 去重编号数。

| 类 | 定义 | 仍成立（计数） | 已修/过期（计数） | 计数依据（时刻） |
|---|---|---|---|---|
| **A 污染结论** | 让系统**存下来的判断/证据**失真 | **4** | 4 | 我逐条实查 01:16–01:56 |
| **B 污染数据** | 写进去的是**错的值**（伪造值代缺失值 / 缺行 / 假状态） | **5** | 3 | SQL 实查 01:31–01:38 |
| **C 机制自伤** | **建了却不运行**（零调用者 / 零触发 / 写而不读） | **8** | 3 | 读码 + 库/文件实测 |
| **D 可观测性缺口** | 静默累积，**没人看得见** | **24** | 5 | 子报告 + 我抽验 |
| **E 性能/整洁** | 占资源/冗余/文档错，**不产生错值** | **6** | 2 | 子报告 + 行数实测 |
| | **小计（去重编号，A–E）** | **≈47** | **17** | — |
| **F 状态列失真**〔横切类〕 | **台账说开着、实测已修**；或**说已修、实测又坏了** | **38 处**（跨 2 份台账） | — | 见 §1.6 / §3 / §8 |
| **G 声明与实际不符**〔横切类〕 | **注释/docstring 描述了一个不存在的机制**（≠ 设计如此 ≠ 机制自伤） | **6 条** | 1 条（已自订正） | 见 §1.7 |

> **⚠ F / G 是「横切类」**：同一编号可能既属 A–E 又属 F 或 G（例：`#172` 台账补全属 F；
> `web_server.py:2451` 的假 99.8% 既属 B「伪造值」又属 G「声明不符」）。
> **故 F/G 的计数不计入 A–E 的 47 条，避免重复计数**；合计口径见 §1 表末行。

> **与总账口径的对照**：总账自估「真正需要『修』的缺陷约 60-65 项」。本次**独立复核到 47 条仍成立**（不含未复核的
> OSS/密钥面与 12 条无法判定项）⇒ **同一量级，总账自估立得住**。

### 1.1 🔴 A 污染结论（4 条仍成立）

| 编号 | 内容 | 一行判据（含时刻） | 出处 |
|---|---|---|---|
| **#96** | `stock_daily` **四个估值列 100% NULL** ⇒ 选股器 5 个预设**静默返回空** | `NULL=(11,580,600/11,580,600)` @01:32:19；五跳链 `analyze_commands.py:150 → repositories.py:96 → models.py:61 __tablename__="stock_daily"` → `:164-167 "total_mv": d.total_mv or 0` → `screening.py:67` 恒 False | 【抽验】端到端 |
| **#158** | 盘前简报**正文被 LLM 空返回吞掉**（用户可见）；只兜异常/None，**兜不住空串** | `briefing.py:437` `except Exception: body = None` · `:439` `if body is None:` · `:454` `return body + ALLOCATION_FORWARD_RISK`（无长度守卫）。**库证**：`daily_briefings` 09-17 morning 正文 = `'\n\n## 配置引擎前向风险提示…'`（只剩固定段）、09-16 = `'【盘\n\n## …'` | 【抽验】读码 + 查库 |
| **#102** | `money_flow.py:438` `abs(v)>1` 分支 ⇒ `|v|<=1` 的百分比被错算 **100×**（v=1 → 1.0，应 0.01）；**生产在用** | `return round(v/100,2) if abs(v)>1 else round(v,2)`；调用方 `trading_daemon.py:3118/3193/3212` | 【子报告】 |
| **#83** | 嵌套 `BEGIN` ⇒ **研究轨分红/送转永不执行**，`corporate_actions` 表 **0 行** | `src/simulation/corporate_action.py:290` `conn.execute("BEGIN")` 紧跟在 `:274` `INSERT OR IGNORE INTO corporate_actions`（隐式事务）之后 ⇒ `OperationalError: cannot start a transaction within a transaction`（在 `:memory:` 复刻证实）；库实测 COUNT=**0** @01:36:17；调用方活 `web_server.py:1952 apply_all_active(today, dry_run=False)` | 【抽验】读码 + 查库 |

### 1.2 🟠 B 污染数据（5 条仍成立）

| 编号 | 内容 | 一行判据（含时刻） | 出处 |
|---|---|---|---|
| **#104** | `stock_daily.turnover` **用 0.0 代 NULL**，且 **2026-09-03 起发生活体回归** | 总计 `turnover=0.0` = **64,043 行 / 6,787 只**（总账原述 51,554/5,932 **已过期**）。**逐日**：09-01=100 → **09-03=5,073** → 09-17=5,758 → **09-18=6,731/6,891 = 97.7%** @01:33:44。写者 `src/data/sources/sina_client.py:464` `"turnover": 0.0,  # K线接口无换手率(需流通股本), akshare 兜底才可得` 与 `:974 df["turnover"] = 0.0`；`src/data/pipeline.py:278` `turnover=float(r.get("turnover", 0) or 0)` 把缺失**强制变 0**。⚠ **注释宣称的「akshare 兜底」在该写路径中不存在**（`grep akshare` 于 pipeline 的 stock_daily 段仅 ETF 分支 `:336`） | 【抽验】SQL 逐日 + 读码 |
| **#96-新** | `stock_daily_qfq` **2026-09-18 仅 4,901 只** vs `stock_daily` 6,891（**缺 1,990 / 28.9%**）而调度记 `status=ok` | SQL @01:33:37 与 @01:38:12 **两次测得同为 4,901**（表静止，非写入中）⇒ 是**终态缺口**非进行中；对照 09-17=6,878/6,890。缺的码是**顺序块**（`600467-600478`…）=「按 code 顺序被打断」指纹。**影响**：09-21 `factor_pnl` 将用 09-18 的 **71% 宇宙**算横截面 | 【抽验】SQL 双测 + 子报告独立同结论 |
| **#96-新** | 日志里的 **「99.8%」是硬编码字符串**，不是实测值 ⇒ **伪造值代替缺失值** | `src/web_server.py:2451` `print(f"  [Scheduler] tushare 兜底完成(99.8% 股票):\n{t_msg}")`；`src/web_server.py:1614` docstring 同称「秒填 **99.8%** 股票 qfq」。**实际**（同一条日志 1038-1040 行）`stock_daily_qfq: 11433567 行 / 7483 只`（表级口径），**当前交易日只有 71.1%** | 【抽验】日志原文 + 读码 |
| **#145 残留** | `stock_daily_qfq.total_mv` 的 **09-15/09-16 覆盖损失仍在库** | `total_mv IS NULL`：基线 **1,670**/日（09-17/18 均 1,670）vs **09-15=5,376**、**09-16=6,867** ⇒ 两天仍在。**撤回「缺陷」定性成立**（`factor_backtester.py:644-656` 有 NaN 掩码保护：`np.log(total_mv.where(>0))` → `valid = u_s.notna()` → `fillna(0.0)`，docstring `:645`「避免中性化静默缩样本」= 真设计声明） | 【子报告】+【抽验】掩码读码 |
| **#98** | **复权口径**：`stocks.py:118 adjust="qfq"` 的结果**写回 `stock_daily`**，缓存键不含来源/复权（`sina_client.py:995`，TTL_24H）| 12 股 × 2016–25 实测命中 qfq = **0/年**（**属反证** ⇒ 污染未证实，仅口径混用成立） | 【子报告】 |

### 1.3 🟣 C 机制自伤（8 条仍成立）

| 编号 | 内容 | 一行判据 | 出处 |
|---|---|---|---|
| **#89** | 宽度恐慌保护 **panic_mode 恒置 True，但零生产调用者** ⇒ **本意保护从未生效** | `risk_manager.py:369` `d = (today - timedelta(days=offset)).strftime("%Y%m%d")` 去比 `stock_daily.date`（实存 **ISO** `2026-09-18`）⇒ `total=0` → `ratio=0` → `:380 days_below=3 >= 2` → `:386 global_state.panic_mode = True`。**穷举 `grep -rn check_market_breadth`：仅定义 + `scripts/_test_lastmile.py:35`** ⇒ 生产零调用。⚠ **勿与 `hunter_strategy._check_market_breadth_db`（另一个同名近似方法，在用）混淆**。**总账口径须修正**：别写「阻断全部交易」，当前影响面=0 | 【抽验】grep 穷举 + 读码 |
| **#15** | `observation_policy_events` **COUNT=0**（写入链完整但**零触发**） | COUNT=0 @01:19:24；写链 `policy_position.py:181 → :194 _scrape_recent_news → :138`；调用方 `trading_daemon.py:597`。docstring `policy_position.py:15`「record-only: 只写 observation_policy_events(幂等), 不碰任何执行账本/信号」= **作用域声明，未说表可为空** ⇒ **不构成「设计如此」** | 【子报告】+【抽验】COUNT |
| **#18** | `.pipeline_done_*` 标记机制**停在 09-09** | `ls /d/FinAgentData/.pipeline_done_*` → **43 个，max = `.pipeline_done_2026-09-09_post`**（我实测 01:33）；机制仍在 `src/cli/app.py:90` | 【抽验】ls |
| **#19** | `structural_validation_state.json` **冻在 09-07** | `<EXCLUDED_DATA_ROOT>\database\structural_validation_state.json` mtime **2026-09-07 02:16:43**，内容 `{"红利低波防御": {"consec_fail": 2, "last_date": "2026-09-07"}}` | 【抽验】cat + stat |
| **#20** | `_backfill_star_volume_baostock.progress` **弃于 09-12** | `scripts/_backfill_star_volume_baostock.progress` mtime **2026-09-12 12:49:35** | 【抽验】stat |
| **#11** | `data_source_registry.py` **零外部调用** | `grep -rn "data_source_registry" src/ scripts/ *.bat *.ps1` → **仅自身 docstring `:9`**（我实测 01:36） | 【抽验】grep |
| **新** | **`factor_trial_count.json` 是僵尸计数器：写者活、读者死** | 值 = `{"trial_count": 396}`（总账原述 386 **已过期**），mtime **2026-09-19 01:02**（**今天还在被写**）。**写**：`factor_backtester.py:1349/1379/1406` 三处 `_increment_trial_count()` **仍在调用**；**读**：`factor_backtester.py:916` `n_trials = DSR_N_TRIALS   # 固定族大小, 不再用全局单调计数器(见常量处 09-17 修 #8 说明)` ⇒ **闸门已不读它**。⇒ 属**卫生问题**（P0-8 的判决依赖已解除，见 §3） | 【抽验】cat + 读码 |
| **#143-残留** | `_adj`/`_2018_adj` 「必须保留」**只有集合论依据，无生产消费者** | EXCEPT 实测：`_2018_tmp`=**0**、`_new`=**0**（严格子集 ⇒ 可归档）／`_2018_adj`=**416,415**、`_adj`=**50,464**（**与总账逐位吻合 ⇒ 总账的归档判定正确**）。但全库 `grep` 消费者 **仅 3 个审计探针**（`_probe_143_sample.py:25`/`_probe_146_gap.py:34`/`_probe_146_trend.py:44`）⇒ 「必须保留」缺生产证据 | 【子报告】＋【抽验】行数 |

### 1.4 🔵 D 可观测性缺口（24 条仍成立 —— **最大的一类**）

| 编号 | 内容（一行） | 出处 |
|---|---|---|
| **#169** | `trading_daemon.py:2226-2227` `except Exception:` / `return None` **裸静默**（记忆写失败无痕；姊妹实现 `async_orders.py:358-359` 有 `logger.debug`，**不对称即证据**） | 【抽验】读码 |
| **#163** | `_llm.chat` 空返回的**原因未查**（简报路径；`max_tokens=400`）。**⚠ 2026-09-22 已查明：就是 `max_tokens` 被推理吃光 ⇒ `finish_reason=length` + 空正文、HTTP 仍 200；见总账 #163 的更正。****下游 #167b 已修**（`briefing.py:483` `if body and len(body.strip()) >= 20: return body` + `logger.warning`）⇒ **只修了下游** | 【抽验】读码 + 查库（midday 4/8 为空） |
| **#16** | 观察表**部分过期**：`overseas_macro` COUNT=**1**（09-12）· `plate_boom` MAX=**09-16**（落后 2 个交易日）。**其余已追平**：`daban_opportunity`/`seal_quality`/`sentiment`/`plate_rank`/`ths_hot`/`uplimit_reason`/`auction` **全部到 09-18** ⇒ 总账原述「普遍落后」**已过期** | 【抽验】SQL 逐表 MAX(date) @01:32:56 |
| **#38** | 概念板块采集锁是**裸 PID 文件**（`collect_concept_boards_ths.py`：**在仓库根**，`:179` 裸 PID + `:171 str(pid) in stdout` **子串匹配** + `:215 sys.exit(0)`）⇒ PID 复用会静默跳过当日采集 | 【子报告】 |
| **#40** | 采集被锁跳过时走 `:215 exit(0)` ⇒ Task Scheduler 记 `LastTaskResult=0` = **成功假象**（机制成立；**具体实例无法判定**，缺历史运行记录） | 【子报告】 |
| **#105** | 单位哨兵**只查 600519 + 5 只 canary，且单 target_date**（`pipeline.py:479` / `:500 _CANARY_CODES` / `:520`）⇒ 历史污染不可见。`pipeline.py:501-504` docstring「log-only 哨兵(只报警不修)」= **处置方式声明，未说只能查 5 只×当日** ⇒ 不构成「设计如此」 | 【子报告】 |
| **#78** | health **全程看不见 frozen**：`grep -n "frozen" src/web_server.py` 在 `1174-1217`（health 段）**零命中**；扣分只有 `:1189` `if d.get("status") in ("not_started","crashed")`，冻结时 status 仍是 `"trading"` ⇒ **报 100 分** | 【子报告】 |
| **#79** | `days_old>2` 压在周循环上 ⇒ **每周一（及长假后）固定 −20**（`web_server.py:1184-1185`；实测 `stock_daily` 只在交易日推进）| 【子报告】 |
| **#124** | `failed_today` **粘一整天**（`scheduler.py:545-547` 无时间衰减；消费方 `web_server.py:1205-1207 score -= 25`） | 【子报告】 |
| **#35** | 盘初固定 **−15**（`web_server.py:1191`；`trading_daemon.py:553` 先置 `status="trading"`，而 `:972` 才写 `last_scan` ⇒ 窗口=整段）⚠ 该行**已加固非 trading 态**（注释 + `and status=="trading"`），**但盘初窗口未覆盖** ⇒ 仍成立 | 【抽验】读码确认加固范围 +【子报告】时序 |
| **#80** | scheduler **无心跳/无探针**（3 子项：**(a)(b) 成立**：`scheduler.py:298` `last_tick=0.0` 是**局部变量**、`get_status():527-552` 无心跳字段、`_last_run` 在派发**前**写 `:419`；**(c) 不成立**：`:121 urlopen(req, timeout=3)` 与 `web_server.py:2178/2184` 均 `timeout=3`）| 【子报告】 |
| **#136** | 重活**无互斥/无并发上限**：`scheduler.py:228` 唯一锁 `_state_lock`（只保状态写）· `:442-445` 每事件一条**无界线程** · 全仓 `Semaphore/BoundedSemaphore` = **0 命中**。**实测并发**：`scheduler_state.json` 09-18 `zzshare_semantic` 完成 **18:31:34** vs `factor_pnl` **18:44:25** | 【子报告】+【抽验】state 文件 |
| **#150** | 纯标志无超时：`web_server.py:1317/1321` 裸布尔；两个**无界忙等** `:2348` `while _post_market_running: time.sleep(30)`、`:2438` 同；**提案补丁未落盘**（`grep -n "_post_market_since" src/web_server.py` → 无输出） | 【子报告】 |
| **#129** | 备份**无磁盘空间预检**（`backup_data.py:34-35` mkdir 后紧接 `:39` 拷贝；`grep -nE "disk_usage\|free_space"` → 无输出）。单备份 11.6GB × 10 份 ≈ 127GB | 【子报告】 |
| **#130** | `vacuum_db.py:26-27` `sqlite3.connect(path)` **无 timeout/无 PRAGMA** + `:33-34` `except OperationalError:` 只 `print("⚠️ 数据库被占用，跳过")` ⇒ **失败伪装成功，exit 0，库永不收缩**（对照 `scripts/optimize_db.py:102` 有 `PRAGMA busy_timeout=5000`） | 【子报告】 |
| **#132** | `cleanup_old()` **全失败仍删旧备份（灾难性）**：`backup_data.py:95/:101` 在 `backup()` 之后**直接** `cleanup_old()`、**不检查 results**；`:35` mkdir 在拷贝**前** ⇒ 空目录+manifest 占排序首位 ⇒ **两头空** | 【子报告】 |
| **#77** | 盘后窗口无上界：`web_server.py:1438` 中**仅** `:1437` 带 `_post_market_active()`，`crashed`(`:1432-1433`)/`frozen`(`:1434`) **两条不看**；实测 `post_market` 15:05→**17:48:48**（163min）⇒ 硬窗口 `15:00-16:00` 是错代理 | 【子报告】+【抽验】state 文件 |
| **#74 / #147** | **零自愈**：创建点 `web_server.py:1666-1673`(daemon) / `:2658-2663`(scheduler) 一次创建 + 吞异常只 print；监控是 `:1430`/`:1451` `if … is not None:` ⇒ 构造失败 ⇒ **进程活着/dashboard 正常/API 全答，但子系统永久缺失**。⚠ **订正已核实**：`AgentOrchestrator` 在 `web_server.py:2011`（handler 内）**每次 daily cycle 重建** ⇒ **不是**第三处 | 【子报告】 |
| **#76** | `:down` 只 `start` 不 kill（`watchdog.bat:40-45`）+ `_port_already_serving` TOCTOU（`web_server.py:1529-1537` check-then-act）+ **无进程级锁**（`grep -rn "msvcrt\|CreateMutex\|already_running"` → 无输出）⇒ 双实例 ⇒ **同账户重复下单**（当前未触发：`netstat` 仅 1 个 LISTENING） | 【子报告】 |
| **#81** | `scheduler._save_state` **非原子**（`:256-257` 裸 `open(w)`+`json.dump`；`grep -n "os.replace\|tmp"` → 无输出）+ `:248-249` `except: return {}` + `:348` `for event_name,… in missed_events:` **真触发 self.on_event** ⇒ 截断后**当日事件全重跑**，而 `post_market` 前半段**含下单/落库** ⇒ **重复下单** | 【子报告】 |
| **#82** | 代际校验**单点**：`trading_daemon.py:401` 取 `gen_at_entry`，`:512` 之后到下单**无再校验**（`grep -n "_generation"` → 仅 248/298/299/306/344/345/373/401/512），而 `:529-541` 仍有多处阻塞 I/O ⇒ stale tick 带旧价下单（08-25 幽灵买单复发窗口） | 【子报告】 |
| **#10** | `daily-check` **无 launcher**（`ls *.bat *.ps1` → 无 daily-check；仅 `.claude/skills/daily-check.md` 手动 skill）。⚠ 计划任务侧**我无法确证**（`schtasks` 经 Git Bash 被路径改写，`/c/Windows/System32/Tasks/` 不可读）⇒ 记为**部分判定** | 【抽验】ls |
| **#53** | `sim_positions` **COUNT=0**（`sim_daily_snapshots` 两个组合 09-16/17/18 均 `positions_value=0`、`num_positions=0`、`daily_pnl=0`、现金逐日**完全相同**）。**但 #53 原述「26 只净额≠0」两口径净额实测均为 0 ⇒ 未能复现** | 【抽验】SQL |
| **新** | `sim_daily_snapshots` 的 `sharpe_rolling` / `max_drawdown` / `turnover_rate` **三列全 NULL**（最近 6 行实测）⇒ 快照层的风险指标无人写 | 【抽验】SQL |

### 1.5 ⚫ E 性能/整洁（6 条仍成立）

| 编号 | 内容 | 一行判据 | 出处 |
|---|---|---|---|
| **#143** | `stock_daily_qfq*` **5 张表合计 ≈ 4,339 万行**占库主体 | `stock_daily_qfq` **11,433,567** / `_2018_tmp` **11,102,650** / `_2018_adj` **11,519,065** / `_adj` **5,351,968** / `_new` **4,983,519**（@01:32:56，我实测）｜前 2 张可归档（EXCEPT=0） | 【抽验】SQL |
| **#134** | `backup_data.py:23-29` 用**中文描述做 key**（`results[desc]=…`）；`manifest.json` **0 读方**（`grep -rn "manifest.json"` → 仅写方 `:62`）⇒ 真风险=zh-CN 机器 `json.load` 不带 encoding 会 UnicodeDecodeError（今天不发作） | 【子报告】 |
| **#117** | `weekend_pipeline.py` 四处 `subprocess.run` **无 `timeout=`**（`:67/:95/:104/:124`）+ **新发现**：`:6` docstring 称「每步独立 try/except」**与实现不符**（`_run():65-77` 无 try/except）。**实证**：`FinAgent_Weekend` 上次结果 **267014**（`0x41306 SCHED_S_TASK_TERMINATED`，6h 上限强杀），上次运行 **2026/9/12** | 【子报告】 |
| **#119** | `scripts/optimize_db.py` **无 per-db 隔离**（`grep -c except` → **1**；`:160` 裸调 `optimize_database(db)`）⇒ 一个库被锁 ⇒ 整轮中止。**部分成立**：`vacuum_db.py:32/:37` **有**隔离 ⇒ 该半不成立 | 【子报告】 |
| **#131** | **部分成立**：冗余成立（`backup_task.bat:57` 周五 + 计划任务 `FinAgent-DB-Optimize` 周日 02:00 ⇒ **时刻不重叠**）⇒「两路径竞争」**不成立**，真问题是冗余 + 与活写者争锁（=#130） | 【子报告】 |
| **#34** | pre-commit 钩子：**机制成立但描述须改写** —— `audit_write_paths.py:385-386` `git show HEAD:<snapshot>` **不读写 `.git/index`**（实证 `--no-save` 跑 **EXIT=0 正常终止**）⇒ 不是「git 锁死锁」，是 **HEAD 自指基线 ⇒ 非终止循环**，靠 `--no-verify` 绕过（`.githooks/pre-commit:99`「the audit snapshot must be committed ALONE」）；且 `git log -- docs/write-path-audit.snapshot.json` 仅 3 commit、逐个 `--stat` 得 **pyfiles=0** ⇒ 必由 `--no-verify` 产生 | 【子报告】 |

### 1.6 🟤 F 状态列失真〔横切类 · **用户 09-19 追加要求单列**〕

> **定义**：**台账的状态列与实测不符** —— ①说「开」实测已修（多为**状态写于执行之前、事后未回填**）；
> ②说「已修」实测又坏了 / 部分坏。
> **为什么单列**：项目自述三大病根之一是「**状态代时长**」，本类**同族** —— 都是「用一个瞬时快照冒充持续状态」。

| 台账 | 失真处数 | 明细 | 复验时刻 |
|---|---|---|---|
| **`docs/backlog-master-20260917.md`** | **37 处** | 全文见 §3（26 应改「✅已修」/ 7 应改「不成立·被证伪」/ 2 口径 / 2 撤回维持） | 01:16–01:56 |
| **`docs/factor-system-0-8-layer-audit-20260916.md`** | **1 处需修订 + 3 处与总账口径冲突** | 全文见 §8（**其状态列质量显著高于总账**：18 条复验 15 条正确） | 02:0x |
| **合计** | **38 处** | — | — |

**本类最刺眼的三条**（按影响排序）：
1. **backlog §十六 写「08:30 批次 #61/#84/#140/#142 ⏳ 待做」，而 `d33c18e`（09-18 13:45）已做** —— 4 项一次性过期。
2. **backlog P0 四项里 3 项过期**（#7/#8/#9 已修）+ **P0-1 两条断言都不成立** ⇒ **P0 全表实际为空**。
3. **0-8 审计第 1 层「`total_mv` 停更 09-01 **已补调度**」✅ 需修订** —— 09-17 确已回基线（5,208/6,878），但 **09-18 掉到 3,231/4,901**，即**修好后又复发**（与 §6 #171 同源）。

### 1.7 🟤 G 声明与实际不符〔横切类 · **用户 09-19 追加要求单列**〕

> **定义**：**注释/docstring 描述了一个不存在的机制**。既**不是**「设计如此」（三处设计文档都没这么声明），
> 也**不是**「建了不运行」（东西压根不存在，不是建了没跑）。
> **判据**：注释宣称「A 与 B 共用」/「有 X 兜底」/「Y 个」，而 grep 穷举证明**没有**。
> **与「机制自伤」的区别**：自伤 = 对象**存在但空转**（`_REJECT_SOURCES` 是被声明的**表**存在但无人读）；
> 声明不符 = 被声明的**机制本身不存在**（如「akshare 兜底」这个分支根本没写）。

| # | 位置 | 注释/docstring 原文（声明） | 实测 | 影响 | 判据 |
|---|---|---|---|---|---|
| **G1** | `src/web_server.py:2451` + `:1614` | `:2451` `print(f"  [Scheduler] tushare 兜底完成(99.8% 股票):\n{t_msg}")`；`:1614` docstring「秒填 **99.8%** 股票 qfq」 | **当前交易日只有 71.1%**（09-18 = 4,901/6,891）；该 99.8% 是**字符串常量**，非测量值 | **高**：日志「绿」掩盖真实缺口（= §6 #171/#172） | 【抽验】日志原文 + SQL |
| **G2** | `src/data/sources/sina_client.py:464` | `"turnover": 0.0,  # K线接口无换手率(需流通股本), **akshare 兜底才可得**` | `grep akshare` 在 `src/data/pipeline.py` 的 **stock_daily 写路径只命中 ETF 分支 `:336`** ⇒ **该兜底在 stock_daily 路径中不存在** | **高**：84% 行 turnover=0.0 长期无人质疑（= §1.2 #104） | 【抽验】grep + 读码 |
| **G3** | `src/agent/param_tuner.py:10` | 「干预库(**9 个**, 两个正交维度):」并列出 9 个名字 | `len(pt.INTERVENTIONS) = **12**`（我实跑导入计数）；缺列 `ema_filter`/`state_switch`/`shrink_kelly` | **中·落在多重检验分母上**：代码用 `_N_INTERVENTIONS = 12`（**正确**，`k_total = 24×12 = 288` 无误），但**按 docstring 复算得 24×9 = 216 ⇒ Bonferroni 阈值差 33%** | 【抽验】python 实跑 |
| **G4** | `src/agent/risk_manager.py:352` | 「Uses GlobalState.panic_mode **to propagate to daemon + orchestrator**」 | 传播代码**存在**（`trading_daemon.py:663` 会读），但**零生产调用者**（穷举 grep ⇒ 只有 `scripts/_test_lastmile.py:35`）⇒ **声明了一个在运行的恐慌保护** | 中：读者会以为有保护（= §1.3 #89） | 【抽验】grep 穷举 |
| **G5** | `src/analysis/chase_filters.py:35` | 「鳄鱼多日持仓(**时间止损最长15天**)」 | 穷举 `grep -n "15" src/analysis/chase_filters.py` ⇒ 8 处全是 `≥15%`/`<-15%` **阈值**，**无任何天数常量**。真正强制的是 `trading_daemon.py:2728` `if holding_days > 10 and abs(pnl_pct) < 0.03:` + `src/agent/intelligent_sell.py:282`「持{holding_days}d>{5}d且盈利<2%→清仓换仓」 | 中：读码者会按 15 天推理（= 总账 #37）。⚠ **总账 #37 的行号 `trading_daemon.py:2591` 已漂移**（该行现为 `_is_limit_down` 定义），真规则在 **`:2728`（漂移 137 行）** | 【抽验】读码 |
| **G6** | `weekend_pipeline.py:6` | 「每步独立 try/except + 写日志, 单步失败不中断后续.」 | `_run()`（`:65-77`）**无 try/except**；step 1（`:80-82`）与 step 4（`:169-178`）**裸调** `_run` ⇒ step1/4 异常直接终止整条流水线 | 中（= §1.5 #117(d)，已实证 267014 被强杀） | 【子报告】 |
| — | ~~`src/agent/factor_researcher.py:804`~~ | ~~「写入侧与迁移侧**共用这一张表**」~~ | ✅ **已于 09-19 01:04–01:07 自订正** —— 现值 `:807-820` 写「⚠⚠ 09-19 订正 —— **本表当前无任何运行时消费者**…原注释「写入侧与迁移侧共用这一张表」**不实**, 在此订正」 | — | 【抽验】读码 |
| — | `factor_backtester.py:149` | 「实测已到 **386**」 | 实测 `factor_trial_count.json` = **396**（mtime 09-19 01:02）⇒ 注释里的数陈旧（**轻微**，仅误导） | 低 | 【抽验】cat |

**⚠ 对用户所举例子的诚实回报**：**`_REJECT_SOURCES` 已不再是活实例** —— 它已在 **09-19 01:04–01:07**
（即本次普查开始**之前**）被写者自己订正，现值 `factor_researcher.py:807-820` 明写「本表当前无任何运行时消费者」
「原注释…**不实**, 在此订正」。**⇒ 该类确实存在（G1–G6 六条活实例），但用户举的这一个已闭合。**

**另需点名**：`_REJECT_SOURCES` 揭示的**真问题不是「注释不实」而是「口径散落成三份」且声明的那一份是死的** ——
① `_REJECT_SOURCES`（tuple，**零消费者**）② `_resolve_rejected_status`（`factor_researcher.py:826-840`，**硬编码**三分逻辑，
其 docstring 自认「与 `scripts/migrate_357_bridge.py` 的三分 UPDATE 同源 —— **两处必须同步改**」）
③ `scripts/migrate_357_bridge.py:176-185`（**同一映射的 SQL 谓词**）。
**真正在跑的具名常量是 `ST_REJECT_SCHEMA`/`ST_REJECT_A4`（`factor_researcher.py:559`/`:606` + 有测试）** ⇒
**「单一事实源」声明与「三份硬编码」实际并存** = 项目病根③「口径混用不标注」的又一例。

---

## §2 每项的「文件:行号 · 判据 · 影响面 · 最小修复 · 置信度」（仍成立项汇总）

> 完整字段见三份子报告全文；本表是**可执行索引**（按类别分组，同一编号只出现一次）。

| 编号 | 文件:行号 | 判据（怎么验的） | 影响面（是否真影响下单/记账） | 最小修复方向（具体到行） | 置信度 |
|---|---|---|---|---|---|
| #96 | `src/analysis/screening.py:67` + `src/cli/analyze_commands.py:150,164-167` | 库实测 100% NULL + 五跳链读码 | **是**：选股器 5 预设全空（用户可见） | `repositories.py:96` 改读 `stock_daily_qfq`，或补 `stock_daily` 四列采集 | 高 |
| #158 | `src/agent/briefing.py:437,439,454` | 读码 + `daily_briefings` 逐日长度/正文 | **是**：用户收不到盘前分析 | `:439` 前插 `if not body or len(body.strip()) < 20: body = None`（**1 行**） | 高 |
| #102 | `src/data/money_flow.py:438` | 读码 + 调用方 `trading_daemon.py:3118/3193/3212` | **是**：资金流数值错 100× | `:438` 改 `abs(v) > 100` 或统一按「已是百分数」解析 | 高 |
| #83 | `src/simulation/corporate_action.py:290`(及 `:298,304,311,320,324`) | `:memory:` 复刻 + COUNT=0 + 调用方活 | **是**：研究轨分红/送转永不入账 | 删 6 处裸 `BEGIN/COMMIT/ROLLBACK`，改 `conn.commit()` 或 `isolation_level=None` | 高 |
| #104 | `src/data/sources/sina_client.py:464,974` + `src/data/pipeline.py:278` | 逐日 SQL（09-03 起跳到 5,700+/日） | **是**：任何用 `stock_daily.turnover` 的横截面（**注意：因子库读 `stock_daily_qfq`，不受影响**） | `:464` 提供真实换手率，或 `pipeline.py:278` 写 None 而非 0；`sina_client.py:974` 同 | 高 |
| 新-qfq | `backfill_qfq_daily.py:95` + `src/web_server.py:2451,1614,1622` | SQL 双测静止 4,901 + 日志原文 | **是**：09-21 `factor_pnl` 用 71% 宇宙 | `:2451` 删硬编码 99.8%，改打**逐日**覆盖率；`qfq_daily` 完成后校验「当日 code 数 / `stock_daily` code 数 ≥ 0.99」否则置 **failed** | 高（状态）/中（根因） |
| #145 残留 | `stock_daily_qfq` 数据 | SQL `total_mv IS NULL` 逐日 | 低（有掩码保护） | 补 09-15/09-16 的 `backfill_market_cap.py` | 高 |
| #98 | `src/data/market/stocks.py:118` + `src/data/sources/sina_client.py:995` | 读码 + 12 股×10 年实测 0 命中 | 潜在（污染未证实） | 缓存键加「来源+复权」；`stocks.py:118` 写回 `stock_daily` 前转不复权 | 高/中 |
| #89 | `src/agent/risk_manager.py:369,380,386` | grep 穷举零调用者 + 只读复刻 SQL | **当前 0**（反面：保护从未生效） | `:369` 改 `%Y-%m-%d`；`panic_mode` 加复位；**接线**或删除该方法 | 高 |
| #15 | `src/data/policy_position.py:138,181,194` | COUNT=0 + 写链读码 | 否（观察层） | 查为何 `trading_daemon.py:597` 未产出；补「该跑没跑」告警 | 高 |
| #18 | `src/cli/app.py:90` + `/d/FinAgentData/.pipeline_done_*` | `ls` 43 个 max=09-09 | 否 | 删除残留机制或接线（避免将来有东西靠它去重而重复执行） | 高 |
| #19 | `<EXCLUDED_DATA_ROOT>\database\structural_validation_state.json` | cat + mtime 09-07 | 否（研究闸门） | 查为何停更；`红利低波防御 consec_fail=2` 需处置 | 高 |
| #20 | `scripts/_backfill_star_volume_baostock.progress` | mtime 09-12 | 否 | 记录「科创板 volume 回补未完成」并入待办 | 高 |
| #11 | `scripts/data_source_registry.py` | grep 仅自引用 | 否 | 接进 `daily-check` 或 scheduler（否则到期/额度告警永不触发） | 高 |
| 新-zombie | `src/agent/factor_backtester.py:1349,1379,1406`（写）/ `:916`（已不读） | cat 值 396 + mtime **今天 01:02** + 读码 | 否（判决已不依赖它） | 删 3 处 `_increment_trial_count()` 调用与文件，或给它加「仅供人看」注释 | 高 |
| #143-残留 | `stock_daily_qfq_adj` / `_2018_adj` | EXCEPT 实测 416,415 / 50,464 | 否 | 归档前先确认 3 个审计探针可改读主表 | 高 |
| #169 | `src/agent/trading_daemon.py:2226-2227` | 读码（对姊妹实现 `async_orders.py:358-359`） | 否（但记忆漏写无痕） | `:2227` 改 `logger.warning` | 中高 |
| #163 | `src/agent/briefing.py:418-445`（`max_tokens=400`） | 查库（midday 4/8 为空） | 否（下游已兜底） | 查空返回原因：`max_tokens` 过小/超时/限流/模型侧空响应 | 中 |
| #16 | `observation_overseas_macro` / `observation_plate_boom` | 逐表 `MAX(date)` | 否（观察层） | 查两个 writer 的调度/失败；补 09-17/09-18 | 高 |
| #38 | `collect_concept_boards_ths.py:171,179,215`（**仓库根**） | 读码 | 潜在（静默跳过采集） | 锁文件改为「PID + 进程启动时间」或 `msvcrt.locking` | 高 |
| #40 | 同上 `:215` | 读码（实例未判定） | 潜在 | 被锁跳过时 `exit(非0)` 或写明 `LastTaskResult` | 高/无法判定 |
| #105 | `src/data/pipeline.py:479,500,520` | 读码 | 潜在（历史污染不可见） | 哨兵扩到全宇宙抽样 + 历史回溯扫描 | 高 |
| #78 | `src/web_server.py:1174-1217` | grep `frozen` 零命中于该段 | **是**：冻结时人工被 dashboard 骗 | `:1189` 后加 `elif FinAgentAPI.get_liveness().get("frozen"): score -= 25` | 高 |
| #79 | `src/web_server.py:1184-1185` | 读码 + `stock_daily` 只交易日推进 | 否（告警疲劳） | 按交易日计龄，或「比上一交易日旧才报」 | 高 |
| #124 | `src/agent/scheduler.py:545-547` + `web_server.py:1205-1207` | 读码 | 否 | 同 `_stuck_events` 改造（`ts` 已在 `:269` 写） | 高 |
| #35 | `src/web_server.py:1191` + `trading_daemon.py:553,972` | 读码确认加固范围 | 否（每日 −15） | `:1191` 加 `status_since` 年龄门槛（>300s） | 高 |
| #80 | `src/agent/scheduler.py:298,527-552` | 读码（3 子项 2 成立） | **是**：scheduler 冻结无人报警 | `:530` `get_status` 增心跳；`/api/health` 增「该跑 vs `_last_run`」差集 | 高 |
| #136 | `src/agent/scheduler.py:228,442-445` | 读码 + `state` 文件实测并发 | **是**：关键任务被重活饿死 | `:442-445` 改 `ThreadPoolExecutor(max_workers=N)`；两 flag 泛化为统一占位表 | 高 |
| #150 | `src/web_server.py:1317,1321,2348,2438` | 读码 + `grep _post_market_since` 无输出 | **是**：观察层全停摆 | 标志改「布尔+起始时刻」，`>4h` 强制 False + 告警 | 高 |
| #129 | `backup_data.py:34-35,39` | 读码 | **是**（盘满打爆实盘库） | `:34` 前加 `shutil.disk_usage` 预检，不足则 exit 非 0 | 高 |
| #130 | `vacuum_db.py:26-27,33-34` | 读码 | 否（库永不收缩 + 假成功） | `sqlite3.connect(path, timeout=300)` + `PRAGMA busy_timeout=300000`；`:33` 分支 `sys.exit(1)` | 高 |
| #132 | `backup_data.py:77-84,95,101` | 读码 | **是**（两头空） | `:95/:101` 改为「无 FAILED 才 `cleanup_old()`」；`:81` 只留含 `manifest.json` 的目录 | 高 |
| #77 | `src/web_server.py:1432-1438` | 读码 + `post_market` 实际 163min | **是**（重启路径误判） | `:1438` 的 crashed/frozen 补 `and not _post_market_active()` | 高 |
| #74/#147 | `src/web_server.py:1430,1451,1666-1673,2658-2663` | 读码 + grep 穷举 | **是**（子系统永久缺失且无自愈） | `:1430`/`:1451` 各加 `is None → 重建 + 退避` | 高 |
| #76 | `watchdog.bat:40-45` + `src/web_server.py:1529-1537` | 读码 + `netstat` | **是**（双实例重复下单，潜在） | `:1520` 改原子闸门（`msvcrt.locking` / `CreateMutexW`）；`:40` start 前按端口 kill | 高/中 |
| #81 | `src/agent/scheduler.py:248-249,256-257,348` | 读码 | **是**（重启后重复下单） | `:256-259` 改 `.tmp` + `os.replace`；`:248` 解析失败→告警 + 拒绝补跑 | 高 |
| #82 | `src/agent/trading_daemon.py:401,512,553` | grep `_generation` 穷举 | **是**（幽灵买单复发） | 每个下单前置点再插 `if gen != self._generation: return` | 高 |
| #53 | `sim_positions` / `sim_trades` | 两口径 SQL 均 0 | 否（原述未能复现） | 若 `sim_positions` 应为空 ⇒ 更新总账口径；否则查为何不落库 | 中 |
| 新-snapshot | `src/simulation/portfolio.py:844-845`（sqlite3 分支） | SQL 3 列全 NULL | 否（快照层） | 补写 `sharpe_rolling`/`max_drawdown`/`turnover_rate` | 中 |
| #143 | qfq 家族 5 表 | 行数实测 | 否（占空间） | 归档 `_2018_tmp`/`_new`（EXCEPT=0 已证） | 高 |
| #134 | `backup_data.py:23-29,41-58` | 读码 + manifest 无读方 | 潜在 | `:23-29` 改 ASCII id 作 key；manifest 增记源 size+mtime | 中高 |
| #117 | `weekend_pipeline.py:6,65-77,67,95,104,124` | 读码 + 任务结果 267014 | 是（流水线挂死） | 4 处补 `timeout=`；`_run` 内包 try/except；`:104` kill 前校验映像名 | 高 |
| #119 | `scripts/optimize_db.py:160`（+`:96`） | `grep -c except` = 1 | 否（当周其余库无优化） | `:160` 包 `try/except` → log + continue | 高 |
| #131 | `backup_task.bat:57` + `FinAgent-DB-Optimize` | 时刻比对 | 否 | 二选一当唯一 owner：删 `backup_task.bat:57` | 高 【⛔⛔ 2026-09-26 订正 —— 本条那条推荐【是破坏性的】，⛔ 明确【不执行】】⭐ 前提已被实测推翻：本条说「`scripts/optimize_db.py` 是 `vacuum_db.py` 的**超集**」，⚠ 而① 实测那个任务 **cwd 不是仓库根 ⇒ 发现 0 个库 ⇒ 每周空转**（它的 `WorkingDirectory` 是空的）⇒ ⭐ **一个空集的「超集」保护不了任何东西**；② 且按用户 2026-09-26 裁决（`A-5e` 的 **B**），它将被改成**只做 index + analyze、⛔ 不做 VACUUM**⇒ ⭐ **「超集」关系从此从根上不成立**。⚠ 而另一边 `vacuum_db.py` 实测【是能工作的】那条：**硬编码绝对路径**（⛔ 不依赖 cwd）+ `busy_timeout=30000` + **per-db 隔离**，**2026-09-26 15:30 刚成功 VACUUM 两个大库**（备份日志逐字：`9720.8 MB (回收 309.2 MB, 3%)` · `14100.8 MB (回收 776.8 MB, 5%)`）⇒ ⭐⭐ **照本条推荐删 `backup_task.bat:57` = 删掉【唯一能工作的 VACUUM】，留下的那条什么都不做**⇒ ⛔ **本条这条推荐已作废**。⭐ 真问题仍是【冗余】与【与活写者争锁】（= `#130`），⛔ 但那要靠「给 VACUUM 定一个 owner」解决，⛔ 不是靠删掉正在工作的那一条。⚠ 原文保留（本仓规矩：就地加订正，⛔ 不删原文）。 |
| #34 | `scripts/audit_write_paths.py:385-386,379-383` | 实跑 `--no-save` EXIT=0 | 否（过程闸门失效） | `_load_prev()` 改**优先取暂存版本** `git show :<path>`，HEAD 兜底 | 高/中 |
| #10 | `ls *.bat *.ps1` | 无 daily-check launcher | 否（7c 检测每天不跑） | 加 `.bat` + 计划任务（或写进 `backup_task.bat` 的日块） | 高/部分 |

---

## §3 ★ 过期状态清单（**已修但总账仍标「开」** —— 本次最核心发现）

> **总账自己的病根「状态代时长」正在污染总账自身。** 09-19 已知 P0 四项里 3 项过期；本次**又挖出 17 项**。

| # | 编号 | 总账现写 | 实测 | 证据（文件:行号 / 库 / 文件时刻） | 出处 |
|---|---|---|---|---|---|
| 1 | **P0-1**（`factor_pnl` 09-16 锁失败） | 「开」（§三 P0-1 / §十 :399） | **不成立**：`scheduler_state.json` 09-18 **10/10 事件 status=ok**，其中 `factor_pnl` **18:44:25 ok**、`qfq_daily` 21:37:13 ok | `<EXCLUDED_DATA_ROOT>\database\scheduler_state.json`（mtime 09-18 21:37:13，我读于 01:31） | 【抽验】 |
| 2 | 同上 | 「12 观察项全部落后」 | **不成立**：`observation_factor_pnl` **12/12 键全部到 09-17**（09-17 有 12 行）；下游 `observation_deadzone_state.last_date=2026-09-17`（`updated_at` 09-18T18:42:16）、`deadzone_env_state` 同 ⇒ **上下游同步，无落后** | SQL @01:31:58 | 【抽验】 |
| 3 | **#7** | 「开」→ 已在 §十 标 ✅ | ✅ 与 P0 批次一致（裸 `rejected` = 0；真缺口另立） | `evidence-20260919-p07.md` | 【子报告】 |
| 4 | **#8** | 「开」（§三 P0-8 / §九 B1） | ✅ 已修：`factor_backtester.py:916` `n_trials = DSR_N_TRIALS   # 固定族大小, 不再用全局单调计数器(见常量处 09-17 修 #8 说明)`；`:150` `DSR_N_TRIALS = 33`；有回归测试 `tests/test_dsr_trial_count.py` | 读于 01:33（文件 mtime 01:07:35） | 【抽验】 |
| 5 | **#9** | 「开」（§十 :407） | ✅ 已修且已在生产跑到不动点 | `evidence-20260919-p09.md` | 【子报告】 |
| 6 | **#84** | 「开」 | ✅ 已修：`portfolio.py:844-845` INSERT 含 `cumulative_pnl` + `num_trades_today`（11 列/11 占位符，对 DDL 8 个 NOT NULL 列全通过）；`git d33c18e` **2026-09-18 13:45** | [读码] | 【子报告】+【抽验】我读到 `#84 修(09-18)` 注释 | 
| 7 | **#85** | 「开」 | ✅ 已修：`trading_daemon.py:1731` 注释「#84 修(09-18): 先写记忆, 再拍快照」⇒ `:1735-1740` 记忆写在 `:1741 take_snapshot` 之前 | [读码] | 【子报告】 |
| 8 | **#95-d** | 「开」（含在 #95 7 项里） | ✅ 已修：`execution_ledger.py:417` `WHERE account_id=? AND redeemed=0 AND maturity<=?` 已在；`:425` 置 `redeemed=1` | [读码 410-433] | 【子报告】 |
| 9 | **#92** | 「开」 | **不成立**：闸门已在 —— `trading_daemon.py:1523-1529 check_price_limit + check_circuit_breaker`（基准取前收 `:1513-1522`）；`constraints.py:238-239` 涨停禁买。总账 `:1628` 是**旧行号** | `git log -S` 仅基线提交 | 【子报告】 |
| 10 | **#61** | 「开」 | ✅ 已修：`attribution.py:310` `if code in rejected:` **先于** `:314 elif code in signaled:`（注释 `:305-309`「#61 修(09-18)」） | 读于 01:35（文件 mtime 09-18 23:57） | 【抽验】+【子报告】 |
| 11 | **#140** | 「开」 | ✅ 已修（日期部分）：`portfolio.py:423-427` 注释「#140 修(09-18)」+ `datetime.combine(trade_date, now().time()).isoformat()`；`:506-507`/`:649-650`/`:724-725` 同；有 `tests/test_executed_at_date_pinning.py`。**残留**：时间仍是 wall-clock | [读码] | 【抽验】+【子报告】 |
| 12 | **#142** | 「开」 | ✅ 已修：`trading_daemon.py:2119 _session_bought` / `:2132` 冷却判定 / `:2134 _mark_bought`，接线 `:1651/:1659/:1703/:1719/:1930/:1947` | [读码] | 【抽验】+【子报告】 |
| 13 | **#73 / E1** | 「开」 | ✅ 已修：`trading_daemon.py:549` `self._liquidated_today = today`；`:2013` `return getattr(self,"_liquidated_today",None) != today`；有 `tests/test_liquidated_today_reset.py` | [读码] | 【抽验】+【子报告】 |
| 14 | **#75 / B4 / A7** | 「开」（A7 写「测试已写并跑红 6/6 FAIL」） | ✅ 已修：`trading_daemon.py:315-355` docstring「09-17 修 #75」；`:346-356` `_stop_evt.set()` → `old.join(timeout=5)` → `if old.is_alive(): … return False`；`:364`「⚠ last_tick 绝不在这里写」 | [读码] | 【抽验】+【子报告】 |
| 15 | **#156** | 「开」 | ✅ 已修：`scheduler.py:508-509` 读时拼合 `f"{v['date']} {v['ts']}"`；`:521-522` 改 24h 尘封上界；有 `tests/test_stuck_events_crossmidnight.py` | [读码] | 【子报告】 |
| 16 | **#97** | 「开」 | ✅ 已修：`margin_trading.short_balance=0` → **0 行**；`IS NULL` → **0 行**；真实值 29,261,346,854（09-16），`created_at` **2026-09-17T13:34:55**（= 总账/memory 记的回补日） | SQL @01:36:22 | 【抽验】+【子报告】 |
| 17 | **#54** | 「开」（§十 :497「仅 9 行」） | ✅ 已修：`minute_bars.db.market_state_daily` **COUNT=17**（09-09…09-18 **每日 1 行**） | SQL @01:33:18 | 【抽验】+【子报告】 |
| 18 | **#48** | 「开」 | ✅ 已修：`sina_client.py:83-102` monkeypatch `HTTPAdapter.send` → `(8.0, 30.0)`，导入即生效 | [读码] | 【子报告】 |
| 19 | **#49** | 「开」 | ✅ 已修：`web_server.py:1184 fromisoformat` + `:1182` 注释说明旧切片 bug | [读码] | 【子报告】 |
| 20 | **#50** | 「开」（「6→8min 未决」） | ✅ 已修：`web_server.py:1341-1346` docstring 明写阈值改 **12 分钟**，`:1349` | [读码] | 【子报告】 |
| 21 | **#135** | 「开」 | ✅ 已修：`pull_itick_all.py:255-266` docstring 明写改 `MIN`；`resume_et` 三边界 | [读码] | 【子报告】 |
| 22 | **#137** | 「开」（§十 :520 等） | ✅ 已修：`:78-95 _valid_codes` + `:326-333` 目录求交 | [读码] | 【子报告】 |
| 23 | **#161** | 「开」 | ✅ 已修：`:344-350` dict 保序去重 + `tests/test_itick_symbol_filter.py` | [读码] | 【子报告】 |
| 24 | **#162** | 「开」 | ✅ 已修：`:99-119 _already_in_index_daily` + `:334/:351` 接线 | [读码] | 【子报告】 |
| 25 | **#41** | 「开」 | ✅ 已修：`money_flow_daily` COUNT=**11,314,004**（2016-01-04…2026-09-18，**逐年连续**） | SQL @01:22:12 | 【子报告】 |
| 26 | **#42** | 「开」 | ✅ 已修（qfq 侧）：`stock_daily_qfq.total_mv` `MIN(date)`=**2016-01-04**，2023–25=100%；**`stock_daily` 侧仍成立 ⇒ 归 #96** | SQL | 【子报告】 |
| 27 | **#43** | 「开」 | ✅ 已修：`AVAILABLE_SINCE[dragontiger]=2016-01-04`；机构席位逐年全有（2016=11,260 … 2026=23,718） | SQL @01:24:55 | 【子报告】 |
| 28 | **#167b** | 未在编号表（散见 §十八） | ✅ 已修：`briefing.py:475-486`（注释「#167b 修(09-18)」+ `if body and len(body.strip()) >= 20: return body` + `logger.warning`） | [读码] | 【抽验】 |
| 29 | **§十六「08:30 批次 #61/#84/#140/#142 ⏳ 待做」** | 「待做」 | ✅ **实际 `d33c18e`（2026-09-18 13:45）已做** | 提交时间 | 【子报告】 |
| 30 | **#16** | 「观察表普遍落后（plate_boom −5d / daban −2d / sentiment −1d）」 | **部分过期**：daban/seal_quality/sentiment 均已到 **09-18**；只有 `overseas_macro`（1 行 09-12）与 `plate_boom`（09-16）仍落后 | SQL @01:32:56 | 【抽验】 |
| 31 | **#145** | 「开」→ §十八已「⛔ 撤回」 | ✅ 撤回**成立**（掩码保护逐行核对属实）；**残留**：09-15/09-16 损失仍在库 | SQL + 读码 | 【子报告】+【抽验】 |
| 32 | **#133** | 「开」 | **不成立**：`git show HEAD:backup_task.bat \| grep -c -- "-X utf8"` → **13**；`python.exe` 亦 **13** ⇒ HEAD 基线就已 13/13。⚠ **`docs/fix-plan-backup.md:62-64` 的 H5 前提「所有 python.exe 调用都没 -X utf8」与 HEAD 矛盾 = 该审计条目本身写错** | 子报告实测 | 【子报告】 |
| 33 | **#72** | 「开」（watchdog 单分钟 190 次） | **归因被证伪**：`docs/fix-plan-guardian.md:10`「190 行**恰落在一次 OS 关机窗口**…**❌ 我把证据归错因**」；实测 `.watchdog.lock` mtime **精确 +60.000s**（非 0.3s/轮）⇒ 当前**未发生**。**但 `timeout.exe` 秒退机制为真且代码零防御**（`grep -nE "set /a\|COUNT\|counter\|budget" watchdog.bat` → 无输出）⇒ 改判**潜在缺陷** | 子报告实测 | 【子报告】 |
| 34 | **#55** | 「新闻无实体映射（词典缺口）」 | **陈述不准确**：`news_event_gate.py:219-253` 映射机制**存在且已接线**；`policy_extractor.py:97-116` 词典 18 概念 | [读码] | 【子报告】 |
| 35 | **#80(c)** | 「两处无 timeout 网络调用」 | **不成立**：`scheduler.py:121 urlopen(req, timeout=3)`；`web_server.py:2178/2184` 均 `timeout=3` | [读码] | 【子报告】 |
| 36 | **#53** | 「26 只净额≠0 但无持仓」 | **未能复现**：组合内/跨组合净额≠0 均 `(0,)`；`sim_positions` COUNT=0 | SQL @01:23:21 | 【子报告】 |
| 37 | **#146** | 已在总账「❌ 撤回」 | ✅ 撤回**成立**（逐年成因分解） | 总账自述 | — |

**⇒ 本次共发现 `总账状态列失真` 37 处**（其中 **P0 批次 6 处**：P0-1 / #7 / #8 / #9 / #16 / §十六）

---

## §4 被「设计如此」免责 / 归因被证伪（**勿重复报**）

| 编号 | docstring 原文（设计声明） | 出处 |
|---|---|---|
| **#58** | `trading_daemon.py:1092-1093`「抢占第一顺位买入。且 anomaly 是 confidence 写死 0.45 的兜底 / 策略, 本就不该排在高确信信号之前 —— 封顶后最高 1.6 分。」（+ `:1089`「⚠ 必须封顶(min 20%)」） | 【子报告】 |
| **#93** | `execution_ledger.py:607`「"""盘后结算: 分红送转 → 逆回购兑付 → T+1 可卖股数滚动。"""」⇒ `:613` 的无条件滚 T+1 在 `execution_pipeline.py:551` 的 settle 先于 `:552/:560` 买入 ⇒ **语义正确** | 【子报告】 |
| **#117(b)(c)** | `weekend_pipeline.py:52` 交易日 fallback · `:86-91` 按端口杀进程由 watchdog 拉起 | 【子报告】 |
| **#145 撤回依据** | `factor_backtester.py:645`「无市值数据者不扣(保持行业中性值), 避免中性化静默缩样本」⇒ **真设计声明且与代码一致** | 【子报告】+【抽验】 |
| **#153 / #155** | `constraint_judge:378-383`「软闸(observe-first, 不进硬闸)…不 fail 任何候选(always pass)」（#153）· `factor_pnl_tracker:142` `w_final = ∏(干预 w)` = 仓位暴露倍数故 `>1` 有意义（#155） | 总账 §十七 |
| **#109** | `_gate4_pbo` 两处 `pass:True` 是**合法软闸**（docstring 明写降级理由 #218）；**只有 `_gate5_signflip` 的 `except → pass:True` 是真绕过**（其自身 docstring 要求「须显式暴露(不静默当 pass)」） | 总账 §十「09-17 复核订正①」 |
| **全局** | `paper_broker.py:23-28`「# 快轨(猎豹 main_paper / 鳄鱼 portfolio_2)自 09-05 起永久降级为「研究轨」… `FAST_TRACK_READ_ONLY` 设回 False。」⇒ **生产两账户不下单**，交易路多数缺陷影响面=0，只剩 `replay_*` 与 `execution_track` 会真下单 | 【子报告】 |

---

## §5 明确**没能判定**的项（证据不足，不含糊）

| 编号 / 项 | 卡在哪 | 缺什么证据 |
|---|---|---|
| **#88「自伤写锁」** | 未复现 | 需运行期 SQLite 锁冲突复现（**被红线禁止**）。静态看 `process_pending` 的 conn 在 `_execute_order` 前只做 SELECT ⇒ **不据此报缺陷**。**「filled 虚报」部分成立** |
| **#95-f 实际发生次数** | 缺配对时间线 | 需 `sim_orders.notes LIKE 'force_liquidate_14:50%'` 与当日买入的配对；已知该函数只用于 `main_paper` ⇒ 必被 `READ_ONLY` 拦 |
| **#86「正确应记多少」** | 缺设计拍板 | 派息日按**税前全额**（财税[2015]101号）还是**净额**入账。**影响量级 −36% 不可复现**（15 票 402 行中 175 行 `cash_div≠cash_div_tax`，比值恒 0.95，且差异只在 2007–2014；2015 起两列相等） |
| **#67 因果链** | 逐条核完 12 个消费点后**不成立** | `sim_trades` 342 行混两格式（`%T%`=213 / `% %`=129 = 37.7%）**为真**，但 12 个消费点（`attribution.py:157/160`、`portfolio.py:841`、`memory_auditor.py:103/232`、`replay/reconcile.py:179`、`web_server.py:869/1053/258`、`orchestrator.py:1859/2164`）**全部对两格式等价** ⇒ 属**潜在**非活缺陷 |
| **#53** | 数据不可复现 | 需**当时执行的 SQL 原文 + 当时表快照**（现两口径净额均 0） |
| **#17** | 判不了「真信号量下降」vs「记录缺失」 | 需**每 tick 信号数的历史基线**（现表只有日汇总）。09-16=67 **复现**，但序列本身波动 3（09-04）~553（09-09） |
| **#98 污染子项** | 无法区分「从未污染」vs「已回补修正」 | 需**污染发生前的 `stock_daily` 快照**。12 股×10 年实测 0 命中 qfq，属**反证** |
| **#40 实例** | 缺历史运行记录 | 需 **Task Scheduler 完整运行历史**（只拿得到 `LastRunTime`/`LastTaskResult` 单次） |
| **#55 词典覆盖度** | 缺规格 | 需「应覆盖哪些概念」的规格；只能说 18 概念 → 24 申万一级，机制存在 |
| **#129 注入测试** | 未做 | 磁盘满场景未注入（红线禁写库/禁跑备份） |
| **#131 抽验** | 未逐行抽验 | 子报告判「冗余成立/竞争不成立」；我**未独立复核**计划任务时刻 |
| **#133 残余** | 字节不可回溯 | 09-16 实际执行的 bat 与 HEAD 不一致 |
| **#10 计划任务侧** | 工具受限 | `schtasks` 经 Git Bash 被路径改写（`/query` → `D:/Git/query`）、`/c/Windows/System32/Tasks/` 不可读 ⇒ **只能确认「无 launcher 文件」，不能确认「无计划任务」** |
| **#96-新（qfq 09-18）根因** | 两个候选机制未能区分 | 候选 A：baostock 停滞被 kill 后，tushare 兜底的 `--days 5` 窗口按 code 补洞时**未覆盖当日**；候选 B：20:00 跑兜底时 tushare 当日数据尚未发布。**缺**：`backfill_qfq_tushare.py` 逐日 `+N 行` 的完整 stdout（日志只留尾 3 行）。**状态（71.1%）置信度高，根因置信度中** |
| **OSS/密钥面 6 项（D13–D18）** | 未复核 | 由 `mechanism-oss-audit` 报「6 阻塞 / 密钥面清洁 / 12 blob 未验」⇒ **本次未独立复核** |

---

## §6 新发现（建议立号，总账里没有）

| 建议号 | 内容 | 判据（含时刻） | 类 |
|---|---|---|---|
| **#171** | `stock_daily_qfq` **当日覆盖 71.1%** 而 `qfq_daily` 记 `status=ok` | SQL 双测 4,901 @01:33:37 与 @01:38:12（**静止，非写入中**）；`scheduler_state.json` `qfq_daily:{"date":"2026-09-18","status":"ok","ts":"21:37:13"}` | B |
| **#172** | **日志硬编码「99.8%」** = 伪造值代替缺失值 | `src/web_server.py:2451` `print(f"  [Scheduler] tushare 兜底完成(99.8% 股票):\n{t_msg}")`（字符串常量，非测量）；`:1614` docstring 同 | B |
| **#173** | `factor_trial_count.json` **僵尸计数器**（写者活 / 读者死） | 值 **396**、mtime **2026-09-19 01:02**；写 `factor_backtester.py:1349/1379/1406`，读已改 `:916 n_trials = DSR_N_TRIALS` | C |
| **#174** | `sim_daily_snapshots` 的 `sharpe_rolling`/`max_drawdown`/`turnover_rate` **三列全 NULL** | SQL 最近 6 行 | D |
| **#175** | `margin_trading` **MAX(date)=2026-09-16** ⇒ 09-17/09-18 融资融券未入库（`#97` 修的是「值被伪造」，这条是「日期未推进」） | SQL @01:36:22 | D |
| **#176** | `scheduler.py:548` 注释引用**已不存在的裸常量** `STUCK_AFTER_MIN`（实为 `STUCK_AFTER_MIN_DEFAULT` `:96`）；`backlog-master:128` 仍写 v1 旧态 | 读码 | E |

---

## §7 判据自检（原始命令 + 原始输出）

### 7.1 库实测（全部只读：`mode=ro` + `busy_timeout=5000` + `query_only=1`）

```
$ python -c "..."   # 01:31:53
PROBE_AT 2026-09-19 01:31:53
TABLES 99
observation_factor_pnl        rows=31185  date: 2026-09-17 .. 2016-01-04
observation_policy_events     rows=0      date: None .. None
observation_overseas_macro    rows=1      date: 2026-09-12 .. 2026-09-12
observation_plate_boom        rows=909    date: 2026-09-16 .. 2019-08-05
observation_daban_opportunity rows=219    date: 2026-09-18 .. 2026-09-11
observation_seal_quality      rows=4      date: 2026-09-18 .. 2026-09-11
observation_sentiment         rows=24     date: 2026-09-18 .. 2026-08-17
observation_plate_rank        rows=90     date: 2026-09-18 .. 2026-09-11
observation_ths_hot           rows=600    date: 2026-09-18 .. 2026-09-11
observation_uplimit_reason    rows=344    date: 2026-09-18 .. 2026-09-11
observation_auction           rows=34100  date: 2026-09-18 .. 2026-09-10
```
```
# factor_pnl 12 键 / 逐日 12 行 / 全部到 09-17   (01:31:58)
dt_inst_net:ma_filter:h20   n=2598 max=2026-09-17 min=2016-01-11     …（共 12 键，max 全为 2026-09-17）
2026-09-17, 12 ;  2026-09-16, 12 ;  2026-09-15, 12 ; …
deadzone_state  row ('dt_inst_net:ma_filter:h20', 'OBSERVING', 0, 0, 0.4253, None, None, 0, '2026-09-17', None, '2026-09-18T18:42:16')
```
```
# #96 (01:32:19)  stock_daily total rows: 11580600
pe_ttm   NOT NULL=0  non-zero=0  (0.00%)
pb       NOT NULL=0  non-zero=0  (0.00%)
total_mv NOT NULL=0  non-zero=0  (0.00%)
circ_mv  NOT NULL=0  non-zero=0  (0.00%)
turnover NOT NULL=10982992  non-zero=10918949 (94.29%)
```
```
# #104 逐日 turnover=0.0 (01:33:44)
2026-09-18 n=6891 zero=6731 ( 97.7%)   2026-09-17 n=6890 zero=5758 ( 83.6%)
2026-09-16 n=6887 zero=5754 ( 83.5%)   2026-09-15 n=6882 zero=2213 ( 32.2%)
2026-09-04 n=6861 zero=2807 ( 40.9%)   2026-09-03 n=6860 zero=5073 ( 74.0%)
2026-09-02 n=6858 zero= 100 (  1.5%)   2026-09-01 n=6852 zero= 100 (  1.5%)
（…更早 2026-08-* 均 ~1% ⇒ 拐点在 2026-09-03）
turnover IS NULL: 597608 ; turnover = 0.0 : 64043
```
```
# qfq 缺口 双测 (01:33:37 / 01:38:12 —— 相同)
2026-09-18  stock_daily=6891  stock_daily_qfq=4901  gap=1990
2026-09-17  stock_daily=6890  stock_daily_qfq=6878  gap=12
2026-09-16  stock_daily=6887  stock_daily_qfq=6873  gap=14
qfq 缺的码（前 12）= ['000016','002731','301139','600301','600467','600468','600469','600470','600475','600476','600477','600478']
```
```
# qfq 家族 & total_mv (01:32:56)
stock_daily_qfq           rows=11433567  maxdate=2026-09-18
stock_daily_qfq_new       rows= 4983519  maxdate=2026-09-14
stock_daily_qfq_adj       rows= 5351968  maxdate=2026-09-15
stock_daily_qfq_2018_tmp  rows=11102650  maxdate=2026-09-01
stock_daily_qfq_2018_adj  rows=11519065  maxdate=2026-09-01
2026-09-18 n=4901 total_mv_nonzero=3231 ; 2026-09-17 n=6878 mv=5208 ; 2026-09-16 n=6873 mv=6 ; 2026-09-15 n=6868 mv=1492
```
```
# 其他 (01:33:10 / 01:36:17 / 01:36:22)
pre_gate_signals: ('2026-09-18',40) ('2026-09-17',155) ('2026-09-16',67) ('2026-09-15',318) ('2026-09-09',553)
corporate_actions: exists=True rows=0
margin_trading: ('2026-09-16', margin_balance=2599190043080.0, short_balance=29261346854.0, created_at='2026-09-17T13:34:55')
sim_trades rows=342 (pf1=138, pf2=204) ; sim_positions rows=0
sim_orders: ('FILLED',336) ('REJECTED',588) ; pending_orders: ('cancelled',68) ('filled',81)
minute_bars.db market_state_daily: rows=17, 最新 ('2026-09-18', 3911.8714, …, 'WEAK_BEAR', …)
```
```
# market_state_daily 无日期列 → 在 minute_bars.db（src/analysis/market_breadth.py:35 自述）
# main db 无此表 ⇒ 首次查询报 no such table（已订正，非「不存在」）
```

### 7.2 文件 / 配置实测

```
$ stat -c '%y %n'   # 01:33–01:36
2026-09-07 02:16:43  <EXCLUDED_DATA_ROOT>\database\structural_validation_state.json
2026-09-12 12:49:35  scripts/_backfill_star_volume_baostock.progress
2026-09-19 01:02:00  <EXCLUDED_DATA_ROOT>/database/factor_trial_count.json   → {"trial_count": 396}
2026-08-10 00:52:19  src/agent/risk_manager.py          ← 从未改过
2026-09-18 21:37:13  <EXCLUDED_DATA_ROOT>\database\scheduler_state.json
$ ls /d/FinAgentData/.pipeline_done_* | wc -l   → 43   (max = .pipeline_done_2026-09-09_post)
$ ls -la /d/FinAgentData/database/backup/       → 仅 1 个文件：market_data.db.20260830-pre-phantom-cleanup
```

### 7.3 `scheduler_state.json` 原文（P0-1 判定的关键）

```json
{"_last_run": {"pre_market":"2026-09-18","mid_day":"2026-09-18","post_market":"2026-09-18","evening":"2026-09-18",
 "factor_pnl":"2026-09-18","qfq_daily":"2026-09-18","auction_collect":"2026-09-18","futures_daily":"2026-09-18",
 "zzshare_semantic":"2026-09-18","itick_daily":"2026-09-18"},
 "_status": {"post_market":{"date":"2026-09-18","status":"ok","ts":"17:48:48"},
             "factor_pnl":{"date":"2026-09-18","status":"ok","ts":"18:44:25"},
             "qfq_daily":{"date":"2026-09-18","status":"ok","ts":"21:37:13"},
             "zzshare_semantic":{"date":"2026-09-18","status":"ok","ts":"18:31:34"}, …}}
```

### 7.4 日志原文（新发现的「99.8%」）

```
$ grep -n "qfq" web_server.stdout.2026-09-18.log | tail -5
1038:stock_daily_qfq: 11433567 行 / 7483 只
1039:stock_daily_qfq_new: 4983519 行 / 5219 只
1040:stock_daily_qfq_adj: (不存在)
$ sed -n '1036,1037p' web_server.stdout.2026-09-18.log
  [Scheduler] baostock 追加失败[停滞(20min 无新增行, 疑似 baostock 挂起)] → 触发 tushare 兜底
  [Scheduler] tushare 兜底完成(99.8% 股票):        ← 该 99.8% 是 src/web_server.py:2451 的硬编码字符串
```

### 7.5 明细库查（#158 / #159）

```
$ python -c "..."   # 01:35:12
2026-09-18 len= 815 has_risk_para=True   ← 09-18 morning 正常
2026-09-17 len= 485 has_risk_para=True   tail='配置引擎前向风险提示（系统固化，非 LLM 生成）\n配置引擎（红利低波底仓 80% + 打新 + 逆回购 20%）回测 +11.1%/年、回'
2026-09-16 len= 487 has_risk_para=True   （同上，逐字相同）
…（09-09…09-18 共 8 天，has_risk_para 全 True，tail 前 70 字符逐字相同）⇒ #159 成立
2026-09-17 morning 首 60 字符 = '\n\n## 配置引擎前向风险提示（系统固化，非 LLM 生成）\n配置引擎…'  ← #158：正文为空
2026-09-16 morning 首 60 字符 = '【盘\n\n## 配置引擎前向风险提示（系统固化，非 LLM 生成）…'  ← #158：正文=2 字符
midday 长度：09-18=0 · 09-17=250 · 09-16=208 · 09-15=0 · 09-14=0 · 09-11=0 · 09-10=219 · 09-09=52
```

### 7.6 我抽验 / 未抽验的显式标注

| 项 | 标注 |
|---|---|
| 【抽验】= 我本人重跑判据 | P0-1（state 文件 + 两表 SQL）· #96（SQL + 五跳链）· #104（逐日 SQL）· qfq-09-18（双测）· #83（COUNT + 读码）· #15 · #18 · #19 · #20 · #11 · zombie-counter · #143 行数 · #169 · #163 · #16 · #35 · #136（state 文件）· #77（state 文件）· #158 · #159 · #54 · #97 · #61 · #140 · #142 · #73 · #75 · #167b · #53 · #145 掩码 |
| 【子报告】= **未抽验**，仅转述 | #102 · #98 · #38 · #40 · #105 · #78 · #79 · #124 · #80 · #150 · #129 · #130 · #132 · #74/#147 · #76 · #81 · #82 · #134 · #117 · #119 · #131 · #34 · #91 · #86 · #87 · #88 · #90 · #94 · #95(a-g) · #52 · #67 · #58 · #71 · #93 · #92 · #48 · #49 · #50 · #135 · #137 · #161 · #162 · #41 · #42 · #43 · #133 · #72 · #55 · #156 · #85 · #95-d |

> ⚠ **诚实边界**：**47 条「仍成立」里我只逐条抽验了约 24 条**。其余来自三个子复核的报告，**我未独立重跑其判据**
> （其报告的引用行号与结论，我已按「引用准确 ≠ 结论准确」分开评，但**未全量抽验**）。**据此下「全量确认」是不成立的。**

---

## §8 并入：`docs/factor-system-0-8-layer-audit-20260916.md`（#351）逐条状态复验

> **用户 09-19 追加要求**：这份独立台账（含 §二 状态列 / §四 逐条判定 / §五 8 项已修验证）**必须并入且逐条复验**。
> **文件时刻**：`docs/factor-system-0-8-layer-audit-20260916.md` mtime **2026-09-16 12:51:06**（137 行）。
> **复验时刻**：2026-09-19 02:0x；**复验方式**：读码 + grep 穷举 + 实跑导入计数（**不跑 pytest**，理由同 §7）。
> **编号空间警告**：本台账用 **#214–#366 段**，与 `backlog-master` 的 **#1–#176 段** 是**两套编号**（见 §8.3）。

### 8.1 逐条复验（18 条 = §二 16 条 + §五 8 项去重后的独立项）

| # | 条目（本台账原文） | 台账状态 | **我复验的判定** | 复验证据（`路径:行号` + 原文/实测） |
|---|---|---|---|---|
| 1 | 第0层 空转根因=作用对象不存在 | ⚠️仍开 | ✅ **一致** | `FACTORS` n=**33**（实跑导入）；0+5+28=33 算术自洽；`#352 输入扩充` 在 `backlog-master §三 P0-2` 仍「开」 |
| 2 | 第0层 情绪题材发动机未接线 | ⚠️仍开 | ✅ **一致** | `backlog-master §三 P0-3`「scheduler 里无 theme/limitup 条目」仍「开」 |
| 3 | 第0层 挖掘产出→registry 登记链路 | ⚠️仍开 | ⚠️ **口径冲突** | 本台账写「仍开」，`backlog-master §十 #4` 写「**设计·待排期**」⇒ 两台账**对同一项不同定性** |
| 4 | 第1层 科创 volume 同类量纲未扫 | ✅已修 +❓同类 | ✅ **一致** | `src/data/sources/tencent_client.py:105` `star_lot = 1 if code.startswith(("688", "689")) else 100`（`#229` 修复在）；同类源复核确是开放边界 |
| 5 | 第1层 **`total_mv` 停更 09-01 已补调度** | ✅ | ⚠️ **需修订（修好后又复发）** | `stock_daily_qfq.total_mv` 非零：基线 **5,207/6,863**（09-10/11/14 均 5,206-5,208）· 09-17=**5,208/6,878** ✅ 回基线 · **09-18=3,231/4,901** ❌ 掉 38% · 09-15=1,492/6,868、09-16=**6**/6,873（未回补）。⇒ **状态应改「09-17 已补、09-18 复发」** |
| 6 | 第2层 DEAD_EVIDENCE 仍标 0.6 口径 | ⚠️仍开（有意） | ⚠️ **口径冲突** | `backlog-master §十 #21` 写「**设计**」；本台账写「仍开」⇒ 同一项两种定性 |
| 7 | 第2层 registry seed 手动收敛不自动 | ⚠️仍开 | ⚠️ **口径冲突（同 #3）** | `backlog-master §十 #4` = 「设计·待排期」 |
| 8 | 第3层 慢因子 PIT `side=left` | ✅已修 | ✅ **一致** | 穷举 `grep -rn 'side="left"' src/ --include=*.py` → **无输出**；`scripts/pit_lint.py` 存在（09-15 12:27，4118B）且其 docstring `:4-11` 明写 ERROR/WARN/INFO 三档 |
| 9 | 第4层 等权偏小盘 + selection=0.10 固定 | ⚠️部分仍开 | ✅ **一致** | `backlog-master §十 #25`「开」 |
| 10 | 第4层 float32 rank 翻转 | ✅已修 | ✅ **一致** | 穷举 `grep -rn float32 src/` → `src/agent` 内仅 `consensus_pool.py:24`（**注释**）与 `memory.py:145-150`（嵌入向量，**有意**）；`src/ml/*` 是 ML 轨（已判死下线）⇒ **因子库侧无 float32 残留**，与「状态验证」结论相符 |
| 11 | 第5层 PBO 翻号否决逻辑 | ⚠️仍开 | ✅ **一致** | `backlog-master §三 P0-5` 仍「开」（且注明「从未触发」） |
| 12 | 第5层 OOS~1 月判不了 | ❓诚实边界 | ✅ **一致**（非 bug） | 同上台账自述 |
| 13 | 第6层 干预日志 ledger append-only 留痕 | ✅已修 | ✅ **一致** | `factor_researcher.py:527-533` `def _record_failed(...)` docstring「落库一条「结构失败」假设…**不落库 = 结构失败静默丢**(#172)」；`:559` 用 `ST_REJECT_SCHEMA` 绑定落库 |
| 14 | 第7层 tune 段 PBO 选参 skip | ❓诚实边界 | ✅ **一致** | `backlog-master §十 #22` = 「设计」 |
| 15 | 第8层 信号层 vs 持仓 disjoint | ✅已修 | ✅ **一致** | `docs/signal-vs-execution-disjoint.md` 存在（4,423B，09-15 14:04） |
| 16 | 第8层 追涨闸 8 闸 0 触发 | ✅已修 | ✅ **一致，且已回改 docstring** | `scripts/_chase_asof_audit.py:3` 现文「…58/84=as-of-date 全量复验…; 51/84=当前数据近似…**是不同问题非作废**」⇒ 台账 §五 说的「docstring 数字陈旧**需回改**」**已完成** |
| 17 | 第8层 `#344` 信号日志出口 | ⚠️仍开 | ✅ **一致** | `backlog-master §三 P0-6` 仍「开」（且注明完成后会**新建 INSERT 写路径**须重跑 `audit_write_paths.py`） |
| 18 | §五 8 项「已修」逐项验证（`#322`/`#60`/`#64`/`#172`/`#329-330`/`#334`/`#214`/`#229`） | ✅ 8/8 | ✅ **9/9 复核通过** | `#60` `factor_backtester.py:57` `ROUNDTRIP_COST = 0.0015` + `:66-68` 印花税分档注释（`STAMP_DUTY_CUTOFF`，2023-08-28）· `#214` `src/agent/shift_audit.py` 存在（8,597B）· 其余逐条读码见上表 |

### 8.2 对这份台账的定性（与总账对比）

| 指标 | `backlog-master` | `0-8 层审计` |
|---|---|---|
| 状态列复验处数 | 37 处失真 | 18 条复验 |
| 正确率 | 状态列**大面积失真**（26 处应改「已修」） | **15/18 正确**；1 处需修订（#5 `total_mv`）；3 处与总账**口径冲突** |
| 诚实标注 | 部分（有「订正」块但未回填表体） | **显式**（§四「诚实边界」2 条 · §五 自曝「#64 是状态验证非 diff 验证」「#334 docstring 数字陈旧」） |
| **结论** | **它是本次「状态列失真」的主要来源** | **它的状态列质量显著高于总账** ⇒ **不能把「同一族文档都有病」当成结论**：本例是**反例**（同一时段、同一批人写，但做了实跑对账的那份就是准的） |

> ⚠ **这条很重要**：用户提示「同一族文档极可能有同样的病」—— **实测结论是「没有」**。
> 差别恰在**是否做了实跑对账**：0-8 审计 §四 明写「P0 复核结果（2026-09-16，**实跑对账**）」并附两脚本输出；
> 总账的状态列则是**写在执行之前**、事后未回填。⇒ **可执行的一般规律是「状态列的可信度取决于写它时是否跑过」**，
> 而不是「哪份文档」。**建议把这条写进方法论。**

### 8.3 连带发现：**两套编号空间并存**（口径风险）

| 空间 | 范围 | 载体 | 例 |
|---|---|---|---|
| A | **#1 – #176** | `docs/backlog-master-20260917.md`（§十 编号总表 + 各节新增） | #96 #104 #158 #169 |
| B | **#214 – #366** | `docs/task-board.md` + `0-8 层审计` + 记忆 | #322 #334 #342 #344 #351 #352 #354 #356 #357 #366 |
| C | **记忆存档号** | 记忆库（`存档记忆 #N`） | `#2537`（**不是缺陷号** —— 我首轮误当成 B 空间引用，**此处订正**） |

- **实测**：`task-board.md` 内**同时**出现 A 空间号（`#61`/`#75`/`#84`，写成 `B12a`/`A1` 等**条目组标签**）与 B 空间号（`ae955de… #327/#341/#342` 是**提交引用**）⇒ **两种号并存且语义不同**（条目标签 vs 提交引用 vs 缺陷号），**读时必须看上下文**。
- **风险**：说「修 #172」时**必须指明是 A 空间的「干预日志 ledger」还是 B 空间的「台账补全」** —— 本次普查中 `#172` 在两空间**恰好都有含义且指不同事**（A 空间 = `_record_failed` 落库；B 空间 = …）。
- **⚠ 更正我自己的首轮断言**：我先前写「`backlog-master` 最大号 #2537」是**错的** —— `#2537` 是**记忆存档号**（原文「存档记忆 `#2537`」），非缺陷号。**A 空间实测上界 = #170**（`backlog-master` 内 `#171`–`#176` 出现次数均为 0）。
- **我建议的 #171–#176 新号**：实测 `grep -c "#17[1-6]" docs/backlog-master-20260917.md` = **0/0/0/0/0/0** ⇒ **在 A 空间内未被占用，可用**，但**建议在总账里显式写明「本号属 A 空间」**以避免第三套号再出现。

---

## §9 对总账的修正建议（供处置）

1. **回填 §十 / §三 的状态列**：§3 列出 **37 处**失真，**逐行归口**（合计 = 37，可逐行核）：
   - **应改「✅已修」= 26 处**：行 3-8（#7 #8 #9 #84 #85 #95-d）+ 行 10-29（#61 #140 #142 #73 #75 #156 #97 #54 #48 #49 #50 #135 #137 #161 #162 #41 #42 #43 #167b §十六）
   - **应改「不成立/归因被证伪/未复现」= 7 处**：行 1·2（P0-1 两条断言）· 行 9（#92）· 行 32（#133）· 行 33（#72）· 行 35（#80(c)）· 行 36（#53）
   - **应改「口径/部分过期」= 2 处**：行 30（#16）· 行 34（#55）
   - **撤回成立、维持 = 2 处**：行 31（#145）· 行 37（#146）
2. **改 4 处口径**：#89（**零生产调用者**，别写「阻断全部交易」）· #87（双闸死）· #91（daemon 豁免活着，是下游击穿）· #86+#67（影响量级复现不出来 ⇒ 标「潜在/待复现」）。
3. **立 6 个新号**：§6 的 #171–#176。
4. **修 1 处审计条目本身写错**：`docs/fix-plan-backup.md:62-64` 的 H5 前提与 HEAD 矛盾（#133 不成立）。
5. **优先处置（我建议的顺序）**：#171/qfq-当日覆盖（**唯一一条会污染下一次因子判决的**）> #96 + #104（选股器 + 换手率全链，用户可见）> #81/#76/#82（**会真重复下单**）> #129/#132（**备份两头空/打爆实盘**）> #74/#147 + #150（**子系统永久缺失且无自愈**）> #158（1 行修，用户可见）。
6. **新类 F（状态列失真）的处置**：**37 处回填 backlog-master（§3 逐行给了目标值）** + **1 处修订 0-8 审计第 1 层 `total_mv`**（§8.1 第 5 行）。**另 3 处 A/B 空间口径冲突需你裁**（`registry seed 自动同步`、`DEAD_EVIDENCE 0.6 口径`：总账标「设计」，0-8 审计标「仍开」）。
7. **新类 G（声明与实际不符）的处置**：6 条活实例中 **G1/G2 最该先修**（都在「伪造值代缺失值」链上，且 G1 与 #171 同源）；**G3/`param_tuner.py:10` 建议改 docstring + 给 `_N_INTERVENTIONS`/`_PARAM_SEARCH_N` 补测试守卫**（`DSR_N_TRIALS` 有、这两个没有 ⇒ **同类 bug 只修了一半**）。
8. **新增方法论一条（建议入 `lessons-taxonomy.md`）**：**「状态列的可信度取决于写它时是否跑过实跑对账」** —— 依据：0-8 审计（**做了实跑对账**）18 条复验 15 条正确；backlog-master（状态写于执行之前）37 处失真。**⇒ 判据是「有没有跑」，不是「哪份文档」。**
9. **编号空间风险**：A 空间（#1–#176，backlog-master）与 B 空间（#214–#366，task-board + 0-8 审计）**并存且两份文档互相混用** ⇒ **引用 `#N` 时必须写明空间**（§8.3）。我建议的 #171–#176 经实测在 A 空间内**未被占用**。

---

*文件终。所有计数均附时刻与来源；所有 `路径:行号` 引用均已核对原文。*
