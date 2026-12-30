# FACT_STILL_OPEN · 分片 S7 —— 27 条只读复核（对账本**当前**状态）

- **任务**：对 `docs/keep-reason-taxonomy-20260926/README.md` 里 `FACT_STILL_OPEN` 的 **S7 27 条**逐条给出**当前**判决。
- **口径**：⛔ 不修改任何被跟踪文件；⛔ 不写生产库（`<EXCLUDED_DATA_ROOT>/**` 只读）；⛔ 不打印凭据；⛔ 不跑 git 写命令、不跑采集/回补。
- **时间**：2026-09-27（本报告所有实测均在本日进行）。
- **定位口径**：一律用 `uid`（= 节名#id），⛔ 不用裸 id。纯数字 id 在账本里**每节各自计数**、不唯一 —— 本片实测 `H1`/`H2` 各命中 **2 个不同节**的 2 条不同条目。
- **判决汇总**：**已闭 6 · 部分闭 1 · 仍开 20**（27 条）。
- **首标记口径**：`✅/完/已修/已收口`=已收口 · `🧊/📝`=非待办 · `⏳/⛔/🚧` 或无标记=未收口。⚠ 本节另有 `开`/`未`/`未修` 这类**无 emoji 的在办首标记**（见 §4）。

---

## 1. 主表

| 条目 | 账本 uid（节名#id） | 当前首标记 | 判决 | 证据（可复跑） | 最小修法 | 做完判据（+ 现值） |
|---|---|---|---|---|---|---|
| `#139` | `十四、09-17 深夜新增编号（只增不改）##139` | `开` | **仍开** | `grep -rniE "不可归因\|unattribut" --include=*.py src/ scripts/` → **0 命中**；`clean_trades.py` 仍在（`:15`/`:17` 两条 DELETE）；①②两半进度不同，②未做 | 建 `src/` 下机器可读的「不可归因日」清单 + 一个消费者 | `grep -rn "unattributable_days\|不可归因" --include=*.py src/` **≥1 且存在读取点**；现值 **0** |
| `#147` | `十五、09-18 凌晨新增编号（只增不改）##147` | `开` | **仍开** | `grep -n "_spawn_scheduler" src/web_server.py` → **0 命中**；`_health_monitor`（`global` 在 `:1682`）`:1734 if _scheduler_instance is not None:` **无 else**；`TradingScheduler()` 唯一创建点 `:3326` 在 `try` 内 | 给 `_health_monitor` 加 else 重建分支（或抽 `_spawn_scheduler()`，与 `_spawn_daemon` 同构） | 判据须**注入构造失败**（「日志里有 scheduler 启动」未修时也会过）；断言 = 令 `TradingScheduler()` 抛异常后 `_scheduler_instance` 被重建为 not None；现值 = **无重建分支** |
| `#148` | `十五、09-18 凌晨新增编号（只增不改）##148` | `开` | **仍开** | `factor_backtester.py::_load_industry`（`:729`）逐字 `SELECT code, industry_sw_l1 FROM stocks`（`:732`）——**当前快照、无生效日列**；消费点 `:1271` | 加行业历史表（生效日）或改用带 PIT 的源 | `PRAGMA table_info(stocks)` 出现行业生效日列 **或** 库内出现行业历史表；现值 = **0 张**（`sqlite_master` 查 `%industr%`） |
| `#150` | `十五、09-18 凌晨新增编号（只增不改）##150`（另有 `十九、4 项 backlog 的当前代码核实…##150` 同载收口） | `✅` | **部分闭**（见 §3.1） | ①TTL 已落地：`POST_MARKET_TTL = timedelta(hours=8)` `web_server.py:1528`；`_post_market_running_live()` `:1536`；qfq_daily 等待点 `:3086` 已改用 `_post_market_running_live()`（**lead 说的两半都在** ✓）。②`tests/test_post_market_ttl_and_restart_exemption.py` → **7 passed**（本轮实跑） | 残留两条见 §3.1 | 见 §3.1 |
| `#151` | `十五、09-18 凌晨新增编号（只增不改）##151` | `开` | **仍开** | 实跑（项目解释器）`len(FACTORS)`=**48** / `len(MECHANISM_FAMILY)`=**42** / 差集=**6**（`current_ratio, holder_change, idio_skewness, idio_vol, max_ret_20, quick_ratio`），反向差集=0 | 先对齐 `factor_env_map` docstring 自陈的「32 因子」与 `FACTORS` 的 48（或声明「只覆盖有环境分解能力的子集」） | `len(FACTORS) == len(MECHANISM_FAMILY)` **或** docstring 范围声明与集合显式一致；现值 = **48 vs 42，差 6** |
| `#152` | `十五、09-18 凌晨新增编号（只增不改）##152` | `开` | **仍开** | `len(DEAD_EVIDENCE)`=**32** · `len(DEAD_BUY_SOURCES)`=**6** · `docs/factor-resurrection-registry.json['factors']`=**32**；键集漂移各 **5**：JSON−DEAD=`analyst_upside, dt_inst_net, insider_net, size, smart_analyst`，DEAD−JSON=`bm_lf, bm_ttm, ev_ebit_lyr, holder_change, sp_ttm`；`check_summary_consistency.py` 只对账其中一处 | 先定义「三处一致」的目标（语义层级不同时该判什么），再决定是否加校验 | 一条比对三处（或显式声明各自覆盖域）的断言；现值 = 两处无校验 + 键集双向各差 5 |
| `#154` | `十七、09-18 凌晨追加（只增不改）##154` | `开` | **仍开** | `factor_library.py::compute_composite`（`:1503`）`:1522` 逐字 `raise ValueError(f"权重必须 ∈ {{-1,0,1}}, 得 {w}")` → 各分量等权 | 放开 `weights` 取值域（或在文档层把该限制限定到因子层，见格内 09-27 限定） | 存在非 {-1,0,1} 的权重被接受的路径 **或** 判决改为「资产层权重分配存在、本条限定到因子层」；现值 = 仍硬限 |
| `#158` | `十七、09-18 凌晨追加（只增不改）##158` | `✅` | **已闭** | `briefing.py:547` 逐字 `if len((body or "").strip()) < 20:` → 不达长度走数据兜底；`tests/test_morning_briefing_rejects_truncated_body.py` **9 passed**（本轮实跑） | — | 已满足 |
| `#159` | `十七、09-18 凌晨追加（只增不改）##159` | `✅` | **已闭** | `briefing.py::_forward_risk_section`（`:189`）+ 模块级 `FORWARD_RISK_STAMP`（`:183`）+ `FORWARD_RISK_MAX_SILENT_DAYS = 7`（`:186`）；拼接点 `:566` 改为条件拼接；`tests/test_forward_risk_not_daily.py` **6 passed**（本轮实跑） | — | 已满足 |
| `#169` | `十八、09-18 下午追加（只增不改）##169` | `✅` | **已闭** | `trading_daemon.py:2533` 逐字 `logger.warning("成交记忆写入失败(不阻断撮合): %s %s %s", …)`；第二条静默路（`memory.py` 的 `return -1`）已由 `#116①` 覆盖（`:342`/`:476`/`:587` 三处，`:471-476` 有 2026-09-26 注释）；`tests/test_trade_memory_failure_is_audible.py` **5 passed**（本轮实跑） | — | 已满足（⚠ `#71` 是同函数另一面，**判据各写各的**，本收口不覆盖它） |
| `#80` | `十八、09-18 下午追加（只增不改）##80` | `✅`（裸） | **已闭** | `scheduler.py::is_loop_stuck`（`:815`）· `::missing_events`（`:825`）· `get_status()` 暴露（`:988`/`:990`）∈HEAD；⭐ **K13 残余「零消费方」已修**：`web_server.py:1168 if (s or {}).get("loop_stuck"):` · `:1173 (s or {}).get("missing_today") or []`（提交 `98ce88c`，`git merge-base --is-ancestor` 实测 ∈HEAD） | — | 已满足（⚠ 残余①「>24h 真卡死无检测」已裁不做；⚠ 本行格是**裸 `✅` 无证据**，建议补证） |
| `K1` | `二十四、09-20 追加（只增不改）—— 卖方金工知识档的可执行条目 K1–K7#K1` | `⏳` | **仍开** | `docs/knowledge-gf-quant-sources.md` 是**渠道/源**档（§五「边界与未做」自陈「只验了 2/6 条可读性」），**非正文阅读产物**；`docs/` 下无「Alpha 因子月报 / Level-2 系列 / CogAlpha」**三类正文**的阅读产物 | 按已定死读序逐篇读（限速、只公开页） | `ls docs/` 出现覆盖三类的正文摘录产物；现值 = **0** |
| `K2` | `…K1–K7#K2` | `⏳` | **仍开** | `grep -rln "滞后期" docs/*.md` 仅命中账本与知识档本身；**无对照表产物** | 出「我们 available_since vs 卖方滞后期规则」逐条对照表 | 对照表文件存在且含逐条「我们是否更保守 + 理由」；现值 = **无产物** |
| `K3` | `…K1–K7#K3` | `⏳`（`候选`） | **仍开** | `grep -rln "众数投票" --include=*.py .` 仅命中 `logs/tmp/_shard1_build.py`（**临时脚本，非实现**）；`src/`+`scripts/` 0 命中 | 先检验「滚动优选 + 众数投票」在横截面上有无增量，再过 PBO/置换闸 | 出现检验产物（含 PBO/置换结论）；现值 = **无实现、无检验** |
| `W7` | `E. 分片回交后追加（同日 12:0x，只增不改）—— 三条核验结论 + 一条新缺陷#W7` | `⏳` | **仍开**（仅剩后半） | 前半**已落地**：`tests/test_tick_path_network_registry.py:79-87` 订正段 + tuple 尾注「`# **真**：未修（总账 W8；原写 FP 是错的）`」（`:87`）。后半**未做**：`:88-90` 只有一句免责声明「核验分片**没有逐条复核这 19 条注释** ⇒ ⛔ 别把它们当已核」，**不是机制** | 把「判错条目也要能被推翻」做成机制（⛔ 不是删 PINNED、⛔ 不是再写一句免责） | 存在一条能被错判输入触发的复核机制（喂已知错判样本 ⇒ 会红）；现值 = 只有免责声明，且 `validate_buy_intent`（`:91`）仍带未复核的 `# FP: 体内无网络` |
| `W9` | `…三条核验结论 + 一条新缺陷#W9` | `⏳` | **仍开**（K6 依赖未解） | `pipeline.py:1081 is_analyzed=False` · `:1094 "is_analyzed": False` · `:1143 article.is_analyzed = True`（该 article 未 `session.add`） | ⛔ 先别修：归属 `#160` 口径（用户 09-18 定调「学习价值偏低」）⇒ 等 `#160` 定口径 | `#160` 口径已定 且 `is_analyzed` 在库内分布与新口径一致；现值 = 依赖仍开 |
| `W2` | `C. 新待办（W 系列）#W2` | `⏳` | **仍开** | 实测（AST，`AnnAssign` 口径）：**8 张表 / 18 列**满足「`Mapped[非 Optional]` + `default=` + 无 `server_default=` + 非主键」（`news_articles`(2) `policy_events`(1) `strategy_signals`(1) `sim_portfolios`(4) `sim_positions`(4) `sim_orders`(1) `sim_daily_snapshots`(3) `agent_memories`(2)）；`grep -c server_default` = **0** ⇒ 全仓无该形状巡检 | 落成只读巡检，**形状须与 A86 一致（只看新增行）**，否则一上线红一片 | 巡检存在且对「手写 INSERT 漏点名 NOT-NULL-无默认列」会红；现值 = **无巡检** |
| `W3` | `C. 新待办（W 系列）#W3` | `⏳` | **仍开**（仅剩后半） | 前半「订正文档」**已做（2026-09-27）**：`backfill_money_standalone.py` 文件头现逐字「⚠ 2026-09-27 订正（账本 `W3`）：原文逐字写「Run daily at 08:30…」—— ⛔ 那是**错的**」。后半「补上真调度」**未做且与已裁决设计相反**（D8）：实测 20 个 `FinAgent*` 计划任务**无** `backfill_money`/`backfill_task` | ⛔ 不建议补 Windows 计划任务（与「调度在进程内 `TradingScheduler`」的设计相反）⇒ 应改判该半为「⛔ 不做」并记明理由 | 该半显式改为「已裁不做 + 理由」，或出现非计划任务入口的证据；现值 = 无同名任务（20 项全列已核） |
| `N8` | `C. ⏳ 新待办#N8` | `✅` | **已闭** | `tests/test_freshness_sentinel_rc_is_delta.py` **8 passed**（本轮实跑）；退出码由「存在量」改「变化量」（0/1/3，`2` 仍专供 fail-loud）；`tests/test_freshness_sentinel.py::test_strict_exit_code_1_on_bad` 已同步改判据 | — | 已满足（⚠ 行内自陈 `money_flow_sina` 驱动者是**当时快照**，⛔ 不当常量引用） |
| `C6` | `G. ⏳ 待用户（累计）#C6` | `✅` | **已闭** | `<EXCLUDED_DATA_ROOT>/backups/20260925_153739/minute_bars.db` = **10,517,131,264 B**（本轮实读） | — | 已满足（⚠ 注意目录是 `backups/` **复数**；`backup/` **单数**里只有 rollback tsv，审计当时查的是单数目录） |
| `H1` | `H. 健康监控 —— 同一类假阳性，三个实例#H1` | `未`（`未修`） | **仍开** | `scripts/audit_write_paths.py::_load_prev`（`:496`）唯一通路 `subprocess.run(["git","show", f"HEAD:{…}"])`（`:503`），**无 staged 回退**；`:499` docstring 把「只读 HEAD」固化为设计（⚠ 它禁的是**工作区**文件，与「读 staged/index」**不是同一对象** ⇒ 不构成「设计如此」） | `_load_prev()` 增 staged 回退（`git show :path`）作为 HEAD 无基准时的次选 | 存在读 index 的回退分支 **且** 有一条「HEAD 无快照 ⇒ 不再死锁」的断言；现值 = 仅 HEAD 一条通路 |
| `H2` | `…三个实例#H2` | `未`（`未修`） | **仍开** | `web_server.py:1290` 逐字 `elif d.get("last_scan") is None and d.get("status") == "trading": score -= 15; issues.append("守护未扫描")`（**无时长维度**）；daemon 侧 `trading_daemon.py:292` 初值 `last_scan: None` · `:1053` 仅在扫描完成时写 ⇒ 开盘瞬间必扣 15 | 加 `status_since`（全仓 0 命中，需新增且由 daemon 写），判据用「status 处于 trading 已多久」 | ⛔ **必须补反向**（喂「真停摆」样本仍要扣 15），否则新门槛会变成永不触发；现值 = 无时长维度 |
| `37` | `Bug · 其他手查#37` | `开`（`已标 skill`） | **仍开**（性质已变） | `chase_filters.py:35-36` 注释原样「（时间止损最长15天）」；⚠ 格内 09-27 实测**推翻了原处方前提**：`intelligent_sell.py:183` 逐字 `if holding_days > 15 and gain_pct < 0:` ⇒ **15 天规则确实存在（字面量比较式，非具名常量）** ⇒ ⛔ 不该改注释、应**指向它** | 把 `intelligent_sell.py::` 那条规则**作为出处**写进注释（⛔ 不抹掉数字） | 注释可被读码者核到具体规则（带符号名）；现值 = 注释无出处，待办实为「先把四条 grep 通路判据落格 + 与人确认要不要写出处」 |
| `38` | `Bug · 其他手查#38` | `开` | **仍开** | `collect_concept_boards_ths.py::_pid_running`（`:167-173`）逐字 `return str(pid) in r.stdout` —— 而 `/FI "PID eq {pid}"` 已限定到那一行 ⇒ **只判存在性、无进程身份校验** ⇒ PID 复用仍中 | 三元组校验（PID + 脚本路径 + 启动时刻） | 锁文件含身份信息且判活时比对；现值 = 裸 PID |
| `40` | `Bug · 其他手查#40` | `开` | **仍开**（潜伏） | `grep -rn "LastTaskResult" --include=*.py --include=*.bat --include=*.ps1 src/ scripts/ ./*.py ./*.bat ./*.ps1` → **6 处全是注释/REM**（`optimize_db.py:502` · `collect_concept_boards_ths.py:216`/`:357` · `backup_task.bat:8` · `mairui_task.bat:8` · `fix_backup_task.ps1:38`）⇒ **零真实读取点** | ⛔ 不改代码：把格补成「当前无消费方 ⇒ 潜伏；一旦新增消费者即爆」 | 触发条件可 grep：**读取点从 0 变成 ≥1**；现值 = **0** |
| `34` | `Bug · 健康监控（同一类假阳性）#34` | `开` | **仍开**（= `H1`，同一缺陷两编号） | 同 `H1`：`_load_prev` 仍 HEAD 唯一通路、无 staged 回退 | 同 `H1`；⚠ 建议**只留一个 ID 跟踪**，另一处标别名指向（本仓 `backlog-dupe-map` 已登记 `H1–H3 ↔ 34–36`） | 同 `H1` |
| `35` | `Bug · 健康监控（同一类假阳性）#35` | `开` | **仍开**（= `H2`，同一缺陷两编号） | 同 `H2`：`:1290` −15 行原样、无时长维度 | 同 `H2`；⚠ 同上，建议合并 ID | 同 `H2` |

---

## 2. 判决汇总

| 判决 | 条数 | 条目 |
|---|---|---|
| **已闭** | **6** | `#158` `#159` `#169` `#80` `C6` `N8` |
| **部分闭** | **1** | `#150` |
| **仍开** | **20** | `#139` `#147` `#148` `#151` `#152` `#154` `K1` `K2` `K3` `W7` `W9` `W2` `W3` `H1` `H2` `37` `38` `40` `34` `35` |

- **已闭 5 条有回归锁实跑**：本轮实跑 4 个文件 `33 passed` + `tests/test_trade_memory_failure_is_audible.py` `5 passed`。✅ 净副作用已双向核：跑完 `<EXCLUDED_DATA_ROOT>/briefing-forward-risk.json` 与 `logs/freshness_last_fails.json` **均不存在**。
- **与 09-25 审计的差异**：审计对 `#150`/`#80` 的 `action=keep`（`#150` 含 `D3` 否决语境）。⇒ 这两条的收口发生在审计之后，**证据在格内、可复跑**（见主表）。
- ⚠ **`#150` 的 `keep` 是 lead 点了头的当日收口**，我按「收口对象是整条」的口径发现两条残留，见 §3.1。

---

## 3. 需要 lead 裁决的两条

### 3.1 `#150` —— TTL 两半**都在**，但整条**不应算全闭**（残留 2 条）

**先回答 lead 的点名问题**：`_post_market_running` 卡 True 那一族的两半 —— (a) 标志本身加 TTL、(b) `:3056` 等待点绕过 TTL —— **两半都真的在**：

- `web_server.py:1528` `POST_MARKET_TTL = timedelta(hours=8)`；`:1529 _post_market_running_since`
- `:1536 def _post_market_running_live(...)`；`:1550-1554` 实现「标志 + TTL」
- 等待点现在在 **`:3086`**（漂 +30）且已改用 live：`while _post_market_running_live() or _factor_pnl_running:`
- `tests/test_post_market_ttl_and_restart_exemption.py` → **7 passed**（实跑）

**但整条 `#150` 的原始断言点的是【两个】标志**，格内首行逐字：「**纯标志无超时清除** —— `_post_market_running`(`web_server.py:1317`) / `_factor_pnl_running`(`:1321`) 为裸布尔」。现在：

1. **`_factor_pnl_running` 仍无 TTL**（`web_server.py:1533 _factor_pnl_running = False` 裸布尔）。⚠ **这件事是代码自己记下的**，`web_server.py:3083-3085` 逐字：「**未做（照实）**：`_factor_pnl_running` **仍无 TTL** —— … ⭐ 本笔**只统一了 `_post_market_running` 这一半**，那一半留作残余。」
2. **`:2964` 那个等待点仍读裸标志**（`while _post_market_running:`），且在 `event_name=="factor_pnl"` 分支内。⚠ **这不是遗漏，是有意的**：`:2950-2961` 逐字记「⚠⚠ 2026-09-26（账本 `#150`，用户点头的「**上界那半**」）… ⛔ 原来这是一个**无界**忙等 … ⚠⚠ **而【不能】按原建议加「有上界的强制复位」**（`:3120` 记着「误清标志」曾是实伤）⇒ ⭐ **上界加在【等待】上，⛔ 不加在【标志】上** … ⚠ **「等到上界之后到底该继续等 / 跳过 / 告警升级」是一个【行为决策】，已升级给用户**」。

**⇒ 我的判决 = 部分闭，理由是「收口对象是整条，而证据只覆盖了一半」**（本仓 `finagent-audit-output-contract` 记的同形状）。⚠ 我**没有**把它判成「错」：`:2964` 的边界是**它自己声明的**，且理由（加退出上界=行为变更=须用户裁）成立。**需 lead 裁的是**：`#150` 该保持 `✅`（并把残留①登记成独立条目 / 或标注为残余），还是回落为未收口。

### 3.2 行号指针**当天就烂** —— 包括 corrections 自己的行号

lead 说「`H1` 原指 `:2003`，实际在 `:2020` 附近」。**我当场复量：`:2020` 也是不对的。**

| 对象 | 账本/订正里写的行号 | 我本轮实测 | 备注 |
|---|---|---|---|
| `H1` 表行 | `:2003`（`#34` 指针）→ 订正写 `:2020` | **L2024** | `:2003` 是**空行**；`:2020` 是「**类共性**：判据用「状态」代替「状态+时长」…」那句**散文**，不是 H1 行 |
| `H2` 表行 | `:2004`（`#35` 指针） | **L2025** | `:2004` 是表头 `| 项 | 位置 | 说明 |` |
| `O2` 表行 | `:2015` → 订正写 `:2034` | **L2036** | `:2034` 是分隔行 `|---|---|---|---|` |
| `O4` 表行 | 无行号（只写别名） | **L2038** | — |

- **实测方法**（可复跑）：`python -c` 读账本逐行，取 `cells[0]` 规范化后按 `H1/H2/O2/O4` 定位。实测 H1/H2 在 `### H. 健康监控…`（节标题 `L2018`）下的表格；O2/O4 在 `### O. 其他`（`L2031`）下。
- ⚠ **重点不是"又漂了"，而是「订正本身也漂了」**：`:2020` 与 `:2034` 都是**同一天写下的**订正，而它们指向的分别是一句散文与一条分隔线。⇒ 这实证了本仓那条判据：**账本与文档里的指针一律写【符号名 / 别名 / 对象名】，行号只作附注且必须当场复量**。
- ⚠ 一个**必须说清的边界**：账本每天在插行，`L2024` 也只是**我这一刻**的值；⛔ 不要把它当成新的权威行号写进格 —— 写别名（`H1`/`O2`）才是稳定标识。

---

## 4. ⚠ 横切发现（影响本片 11 条，且不属于任何单条）

**`_is_done` 与 `_state_of` 对同一格给出相反判决** —— 09-26 的「收窄规则④」只改了一半。

- `scripts/backlog_status.py::_is_done` 的规则④已在 2026-09-26 收窄为**只认首标记**：`if _lead_mark(status) in DONE_MARKS: return True`（其 docstring 逐字记着这次裁决与 +4 的影响面）。
- `scripts/backlog_status.py::_state_of` 的对应分支**仍扫全文**：`if any(m in status for m in DONE_MARKS): return STATE_DONE`。
- ⚠ **这直接违反 `_state_of` 自己的 docstring**（逐字）：「两处口径必须一致，否则「状态」与「判决」会各说各话」。
- **实测差异**（可复跑，见下）：本片有 **11 条**格首是在办词、而**格内叙述里含 `✅`** ⇒ `_is_done`=未收口、`_state_of`=done：

  `#139` `#147` `#151` `#152` `H1` `H2` `37` `38` `40` `34` `35`

- **复跑命令**：

  ```
  C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 -c "import sys;sys.path.insert(0,'scripts');import backlog_status as B;d=B.parse();[print(i['uid'], B._lead_mark(i['status']), i['done'], B._state_of(i['status'])) for s in d['sections'] for i in s['items'] if i['id'] in ('#139','#147','#151','#152','H1','H2','37','38','40','34','35')]"
  ```

  现值（节选）：`#139 开 False done` · `#147 开 False done` · `#151 开 False done` · `H1 未 False done` · `37 开 False done` —— 即**每一条都是 `done=False` 而 `state_of=done`**。

- **消费者**：`_state_of` 被 `backlog_status.py:369` 消费（筛 `STATE_UNKNOWN`），`scripts/_ledger_edit.py:240` 也调它（写格后校验）。
- **影响**：`_state_of` 把「格首写着在办、但格内提到 ✅」的行报成 `done`。⚠ 本片这 11 条**恰好都是真未收口**（我逐条核过代码），所以**当前没有产生错的收口**；但它是**潜伏的**：任何一次「在办格里补一句带 ✅ 的实测」都会让 `_state_of` 单独翻面。
- **最小修法**：把 `_state_of` 的规则③与 `_is_done` 的规则④对齐（同构改成 `_lead_mark(status) in DONE_MARKS`）。⚠ 改前须**先在正确总体上量 delta**（本仓已定：改前必须量）。
- ⚠ **我没有改**（只读任务）：以上是**判定**，⛔ 未动 `scripts/`。

---

## 5. 最有把握 3 条 / 最没把握 3 条

### 最有把握（读码 + 可复跑命令，结论无歧义）

1. **`#158` / `#159` / `#169` 已闭** —— 三处修法都能在源码逐字看到，且**各自的回归锁本轮实跑全绿**（`9 + 6 + 5 passed`），且净副作用双向核过（两个戳文件跑完都不存在）。
2. **`H1` 仍开** —— `_load_prev`（`scripts/audit_write_paths.py:496`）只有 `git show HEAD:` 一条通路（`:503`），**无 staged 回退**；且它自己 docstring 禁的是**工作区**文件，与「读 index」不是同一对象 ⇒ D8「设计如此」不成立（**先读了它自己声明的规矩才敢这么说**）。
3. **`#152` 仍开** —— 三个数（**32 / 6 / 32**）与键集双向漂移（各 **5**）是本轮**项目解释器实跑**得出，且 `check_summary_consistency.py` 只对账其中一处。

### 最没把握（差一条通路或口径未裁）

1. **`#151` 的判决** —— 事实层（48 vs 42、差 6）我很确定；**但"缺登记是不是缺陷"我不敢定**。`factor_env_map` 自己的 docstring 逐字声明范围是「**32 因子**」（`:7` 与 `:17` 两处 `run` 也写「全铺 32 因子」）⇒ 这可能是**有意的子集**（准则 19/20：它存在，只是被一个"该覆盖谁"的未定义口径挡着）。⇒ 我判**仍开**是因为**口径未裁**，⛔ 不是因为我证了缺陷。**修法第一步不是改代码，是先裁「该覆盖 48 还是子集」。**
2. **`#150` 的「部分闭」定性** —— 事实层（两条残留）有代码逐字自陈支撑；**但"整条该不该算闭"是 lead 的裁决面**：lead 明确点了头当日收口，而残留①（`_factor_pnl_running` 无 TTL）**是否已作为独立条目登记**我**未核**（`grep` 账本 `_factor_pnl_running` 只命中 2 处，均为**别的语境**：`L1895` 讲并发互斥、`L2696` 讲事件嫌疑，**没有一处是"残留①登记为一个新条目"**。⚠ 这是我唯一一条"可能漏"的：它也许登记在 `D3`/`#77` 批里，我**没有**去读那批）。
3. **`37` 的"仍开"** —— `chase_filters.py:35-36` 注释原样、`intelligent_sell.py:183` 的 `> 15` 规则也在，两条我都读到了。**但"该不该开"我判不了**：格内 09-27 自己写了「本条 ⏳ 开（⚠ 但待办不是"改注释" —— 是先把判据落到格内，⚠ 以及**与人确认**「要不要把出处写进注释」）」⇒ 它已从**代码缺陷**变成**一个待确认的措辞决定**，而**那个确认归用户**，不归我。

### 边界条（没进 top3 但同类风险）

- **`#139`**：我说「②标注不可归因未做」用的是 `grep -rniE "不可归因|unattribut"` = **0**。⚠ 这是**一条 grep、一个词表**（准则 24：grep 只在我猜对词时有效）。格的判据写的是「机器可读的不可归因日清单 + 一个消费方」，清单**未必**叫这个名字 ⇒ 我的 0 只证明「这两个词不存在」，⛔ 不等于「清单不存在」。**换通路的做法**：去 `src/` 里找「按日期排除某些统计日」的读取点。
- **`W2`**：审计给的是 **7 表 / 17 列**，我实测 **8 表 / 18 列**（多 `sim_orders.status`）。⚠ 我第一版探针用 `ast.Assign` 扫出 **0**（注解赋值实为 `ast.AnnAssign`）—— 那是**我的仪器错**，⛔ 不是发现。**两版数不同**的真因（模型新增列 vs 扫描口径差）我**未核** ⇒ 只报我这一版并附命令。
- **`34`/`35`/`38`/`40` 是编号行，判词在表行**（`H1`/`H2`/`O2`/`O4`）。⚠ 我**只核了编号行的指针指向**，⛔ **没有**逐条去读那四行表行判词全文（`O2` 那行极长，本轮只读了与 TOCTOU/PID 相关的段）。⇒ 若表行判词与编号行结论冲突，**以表行为准**（本仓已定），而我这一片的主表对 `34/35` 的判决是**照 `H1`/`H2` 给的**（二者同源、同结论）。

---

## 6. 附着：一条**已被账本自己推翻**的怀疑（记以免下一个人重推）

我一度认为 `#38` 的格「O2 记的真问题 —— PID 复用 + **TOCTOU** + `_release_lock` 属主盲 —— 三件都仍在」是**过时**的，因为 `2724d3a fix(D-5)` 已把 `_acquire_lock` 改成 `open(LOCK_FILE, "x")` 且 ∈HEAD（我实测 `git show HEAD:… | grep open(LOCK_FILE)` → `:196 with open(LOCK_FILE, "x", …)`）。

**⚠ 读全账本后撤回该怀疑**：`O2` 表行（`L2036`）有一条 **2026-09-27 14:3x** 的更新，逐字记着我漏掉的那一半：

> ① ⛔ 复现：`open(...,"x")` **挡不住「读陈旧→删」** —— B 的 `os.remove` 落在 A 建锁【之后】⇒ 删掉的是 A 刚拿到的锁 ⇒ 双方都持有；钩 `os.remove` 第 2 次调用先延时 ⇒ **30/30 轮**双方同时得锁 … ③ ⭐ 而 `src/web_server.py:1826-1828` 早已给出一条同时关掉【两个方向】的修法：内核锁 `msvcrt.locking` … ⑤ ✅ 判据已落 `tests/test_lock_stale_delete_race_is_closed.py`（**5 passed + 1 xfail(strict)**）

⇒ **「TOCTOU 仍在」在实质上是对的**（那个 `x` 修复**不足以**关掉竞态，且作者已构造性地证了 30/30）。⛔ 我若只读编号行就报「TOCTOU 已修、账本过时」，就是**拿一半证据推翻一份完整记录**。

- ⭐ 同一条还顺手印证了本片 §3.2：它逐字写「本行引的「账本 `D-5`」按原样 grep **追不到** —— 账本写 `D5`，而账本里的 `D5` 指的是【执行层门禁】那件**别的事** ⇒ ⛔ 引用形状不可追（本仓「编号空间撞车」同族）」。

**⇒ 判据（给下一个人）**：复核「同一对象两条编号」的条目时，**先读表行全文再下结论**；编号行的指针若与表行冲突，⛔ 以编号行为准是反的。

---

## 7. 我没做的

- ⛔ 未修改任何被跟踪文件（账本 / `src/` / `tests/` / `scripts/` 一字未动）；⛔ 未跑 git 写命令；⛔ 未写生产库；⛔ 未读 `.env`、未打印任何凭据。
- ⛔ **未核**：`#150` 残留①是否已在 `D3`/`#77` 批登记；`W2` 两版计数差异的真因；`K1` 除「不可归因/unattribut」外的其它命名通路；`O2`/`O4` 表行判词全文。
- ⛔ 未验证 `why` 里所有**外部前提**（如 `K2`/`K3` 的「卖方金工原文滞后期规则是否仍为该版本」）—— 本片未上网，相关半句**标未核**。
