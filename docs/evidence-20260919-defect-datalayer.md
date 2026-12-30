# 数据层 + 采集缺陷复核（只读，34 条）

> **来源**：`defect-census` 子代理 `aa9b15857ca25a962`，投递于 2026-09-19 01:2x。
> **本文由 team-lead 从会话记录逐字导出**（子代理当时未落盘 ⇒ 补 R13）。
> 汇总与分类见 `docs/evidence-20260919-defect-census.md`。

---

读于 2026-09-19 01:17–01:27，HEAD `c5b2918`，`market_data.db` 只读（`mode=ro` + `busy_timeout=5000` + `query_only=1`）。
⚠ 并发编辑：`docs/backlog-master-20260917.md` 于 **01:25:47** 被重写（行号漂移）、`factor_backtester.py` 01:07:35、`backup_task.bat` 00:59:46 —— 引用均已按新版本复核。
**注**：本报告已同时通过 SendMessage 投递给 `defect-census`（msg_id `83760974-5eaa-4138-a0e6-a6c64263908b`，投递成功）；SubagentHandback 此前 4 次返回 `the agent that spawned you is no longer running`。

## 1. 一行判定表（34/34 有结论）

| 编号 | 判定 | 一行证据（path:行号 / SQL + 原始输出） | 置信 |
|---|---|---|---|
| #96 | **仍成立** | `stock_daily` 四估值列 NULL=(11580600/11580600)；`analyze_commands.py:166 "total_mv": d.total_mv or 0` 把 NULL→**0** ⇒ `screening.py:67 >= min_market_cap*1e4` 恒 False；5 预设(:173-208)全带 min_market_cap | 高 |
| #97 | ✅已修 | `short_balance=0`→`(0,)`；`IS NULL`→`(0,)`；08-25~09-16 逐日 sb0=sbn=tbn=0 | 高 |
| #98 | 仍成立(口径)/污染未证实 | `stocks.py:118` `adjust="qfq"` 写回 `stock_daily`；缓存键 `sina_client.py:995` 不含来源/复权 TTL_24H；实测 12 股×2016–25 close 命中 qfq=**0/年** | 高/中 |
| #99 | **仍成立** | `sina_client.py:264 _last_request_time=0.0` ⇒ 首调不 sleep；`stocks.py:141` 每 symbol 新建 client | 高 |
| #100 | **仍成立** | `repositories.py:96 limit=5000` 无 ORDER BY；调用方 `analyze_commands.py:150 date.today()` | 高 |
| #101 | **仍成立** | `calendar.py:180 while` 无上界；`:135 get(d,False)`；缓存 8797 条 max=**2026-12-31** | 高 |
| #102 | **仍成立** | `money_flow.py:438 if abs(v)>1` ⇒ `\|v\|<=1` 错 100×（v=1→1.0 应 0.01）；生产在用 | 高 |
| #103 | fund_holdings 仍成立 / fundamentals **不成立** | fund_holdings 无 ann_date（created_at=采集时间）；反证 `fundamental_indicators` **有 pub_date** | 高 |
| #104 | **仍成立且更严重** | `sina_client.py:974 df["turnover"]=0.0`；**64,043 行/6,787 只**；09-03 起 5,700+/日，**09-18=6,731/6,891(97.7%)** | 高 |
| #105 | **仍成立** | `pipeline.py:479` 只查 600519；`:500 _CANARY_CODES` 5 只；`:520` 单 target_date | 高 |
| #106 | **部分(4/6)** | datalen=500(:404)✅／`sqlite_cache.py:118` target_rows 当删除数✅／`itick_client.py:181 min()` 用未过滤 bars✅／残bar TTL_24H✅／北交所 tencent:48+baostock:153 仍 5,6,9→sh,sz(**2/4**)✅／akshare 无 pre_close✅ | 高 |
| #38 | **仍成立** | `collect_concept_boards_ths.py`(**仓库根**):179 裸 PID + `:171 str(pid) in stdout`(子串) + `:215 sys.exit(0)` | 高 |
| #40 | 机制成立/无实例 | `LastTaskResult=0` @09-18 23:30（实为真成功 35min）；锁跳过走 `:215 exit(0)`；log 内 0 次跳过 | 高/无法判定 |
| #48 | ✅已修 | `sina_client.py:83-102` monkeypatch `HTTPAdapter.send`→`(8.0,30.0)`，导入即生效 | 高 |
| #49 | ✅已修 | `web_server.py:1184 fromisoformat` + `:1182` 注释说明旧切片 bug | 高 |
| #50 | ✅已修 | `web_server.py:1341-1346` docstring 明写阈值改 **12 分钟**；`:1349` | 高 |
| #54 | ✅已修 | `minute_bars.db` `market_state_daily` COUNT=**17**（原 9），09-09..09-18 每日 1 行 | 高 |
| #55 | 陈述不准确 | `news_event_gate.py:219-253` 映射机制存在且已接线；`policy_extractor.py:97-116` 词典 18 概念 | 高 |
| #135 | ✅已修 | `pull_itick_all.py:255-266` docstring 明写改 `MIN`；`resume_et` 三边界 | 高 |
| #137 | ✅已修 | `:78-95 _valid_codes` + `:326-333` 目录求交 | 高 |
| #161 | ✅已修 | `:344-350` dict 保序去重 + `tests/test_itick_symbol_filter.py` | 高 |
| #162 | ✅已修（总账标「开」已过期） | `:99-119 _already_in_index_daily` + `:334/:351` 接线 | 高 |
| #15 | **仍成立(0 行·零触发)** | `observation_policy_events` COUNT=**0**；写入链 `policy_position.py:181→:194→:138` 完整 | 高 |
| #16 | 部分（陈述半过期） | `overseas_macro`=09-12 仅 **1 行**✅；`plate_boom`=09-16 落后✅；daban/seal_quality/sentiment 均到 **09-18**（原述已过期） | 高 |
| #17 | 未判为缺陷 | 09-16=**67** 复现；但序列波动 3~553（09-04=3），tick 数正常 | 中 |
| #18 | **仍成立** | `.pipeline_done_*` **43 个**，max=**09-09_post**；`app.py:90` | 高 |
| #19 | **仍成立** | `structural_validation_state.json` mtime **09-07 02:16**，last_date=2026-09-07 | 高 |
| #20 | **仍成立** | `scripts/_backfill_star_volume_baostock.progress` mtime **09-12 12:49** | 高 |
| #53 | 未能复现 | 组合内/跨组合净额≠0 均 `(0,)`；`sim_positions` COUNT=**0** | 中 |
| #41 | ✅已修 | `money_flow_daily` 2016–2026 逐年连续（2016=703,688 行） | 高 |
| #42 | ✅已修(qfq)/stock_daily 侧=#96 | `qfq.total_mv` `MIN(date)`=**2016-01-04**，2023–25=100% | 高 |
| #43 | ✅已修 | `AVAILABLE_SINCE[dragontiger]=2016-01-04`；机构席位逐年全有 | 高 |
| #143 | 总账判定核实=**正确** | EXCEPT：`_2018_tmp`=**0**、`_new`=**0**（子集）；`_2018_adj`=**416,415**、`_adj`=**50,464**（与总账**逐位吻合**） | 高 |
| #145 | 撤回成立/理由①不精确 | 09-17/18 回基线(1670)；09-15/16 损失**仍在库**；09-16 超基线 ~5,199 行是**真股票非 ETF** | 高 |

## 2.「仍成立」条数 = **17**
#96 #98 #99 #100 #101 #102 #103(fund_holdings) #104 #105 #106(4/6 子项) #38 #40(机制) #15 #16(部分) #18 #19 #20
另：✅已修 **12** 条 · 陈述不准确/未复现 **3** 条 · 总账判定核实通过 **2** 条 = 合计 **34 条，全部有结论**。

## 3. 没能判定的条目 + 缺什么证据
- **#53**：数据不可复现（两口径净额均 0，sim_positions 空表）。缺 **当时执行的 SQL 原文 + 当时表快照**。
- **#17**：判不了「真信号量下降」vs「记录缺失」。缺 **每 tick 信号数的历史基线**（现表只有日汇总）。
- **#98 污染子项**：缺 **污染发生前的 stock_daily 快照**（无法区分「从未污染」vs「已回补修正」）。我的 12 股×10 年实测 0 命中 qfq，属**反证**。
- **#40 实例**：缺 **Task Scheduler 历史运行记录**（只拿得到 LastRunTime/LastTaskResult 单次）。
- **#55 词典覆盖**：缺「应覆盖哪些概念」的规格；只能说 18 概念→24 申万一级，机制存在。

## 4. 确认「设计如此」的条目 = **0 条**
34 条无一条判「设计如此」。所有「有意/设计/record-only」措辞均**不覆盖被报缺陷本身**：
- `policy_position.py:15`「record-only: 只写 observation_policy_events(幂等), 不碰任何执行账本/信号」→ **作用域**声明，未说表可为空 ⇒ #15 仍缺陷。
- `pipeline.py:501-504`「log-only 哨兵(只报警不修, 修走 baostock 回补)」→ **处置方式**声明，未说只能查 5 canary×当日 ⇒ #105 仍缺陷。
- `factor_backtester.py:645`「无市值数据者不扣(保持行业中性值), 避免中性化静默缩样本」→ **真设计声明且与代码一致** ⇒ 正是 #145 撤回的依据。
- `overseas_macro.py:234`「record-only, 幂等」→ 作用域声明，不含「可以停更」。
- 备查全局开关：`factor_graveyard.py:33 RECORD_ONLY=False`、`hunter_strategy.py:84 RECORD_ONLY_AGGRESSIVE=True`、`strategist.py:32 DISABLED_STRATEGIES={"ml_minute","ml_daily"}`、`data_lifecycle.py:3`「Minute bar DELETE…PERMANENTLY DISABLED」。

## 5.「设计文档已查」+ 全局开关扫描
**设计文档已查**：`docs/backlog-master-20260917.md`（因 01:25:47 并发重写重新核对 #143/#145 行号与内容）、`docs/db-inventory.md`、`docs/ARCHITECTURE.md`、各源文件模块级/函数级 docstring。三处（注释／docstring／设计文档）**逐条查过**，上表每条均给 `path:行号`。
**未查**：`docs/backup-task-notes.md` 全文、`docs/evidence-20260919-{a6,p07,p08,p09}.md` 全文（仅见总账转述）。
**全局开关扫描**：`grep -rn "READ_ONLY\|DISABLED\|RECORD_ONLY\|SKIP\|故意\|降级\|永久" src/ scripts/`（01:17:23，100+ 命中）。摘要：`factor_graveyard.py:33`／`hunter_strategy.py:84`／`strategist.py:32`／`data_lifecycle.py:3`／`paper_broker FAST_TRACK_READ_ONLY`（`trading_daemon.py:1681,2417,2547,2677` 尊重）／`scheduler.py:39`「故意不进 _TRADING_DAY_EVENTS」／`:409-411`「故意在执行前标记 _last_run」／`:96 STUCK_AFTER_MIN_DEFAULT=90`／`web_server.py:1345` 心跳 12 分钟／`family_wise.py:20` observe-first／`constraint_judge.py:380`。
**结论**：**未发现**任何能解释「仍成立」项的全局开关 ⇒ 是真缺陷。顺序遵守：全局开关→代码→数据。

## 6. 关键 DB 实测数字（表名 + COUNT + 查询时刻）
- `stock_daily`：COUNT=**11,580,600**；四估值列 NULL=**11,580,600(100%)**；`turnover=0` → **64,043**；DISTINCT code=**6,787**（01:17:43 / 01:19:07）
- `stock_daily` 逐日 `turnover=0`：09-01=**100**, 09-03=**5,073**, 09-17=**5,758**, **09-18=6,731 / 总 6,891**（01:19:24）
- 整段 JOIN 同日同码「本地 0 / qfq>0」：`(09-01,6852,96,6127,624) … (09-17,6878,5738,1132,0) (09-18,4901,4738,160,0)`（01:19:31）
- `stock_daily_qfq` `turnover=0` 逐日仅 **1–8**；`total_mv IS NULL`：09-15=**5,376** / 09-16=**6,867** / 09-17=**1,670** / 09-18=**1,670**（01:21:36）
- `margin_trading`：**2,601** 行，MAX(date)=**2026-09-16**；`short_balance=0`→**0**；`IS NULL`→**0**（01:18:32）
- `observation_policy_events` COUNT=**0**；`observation_overseas_macro` COUNT=**1**(09-12)（01:19:24）
- `observation_plate_boom` MAX=09-16（全表 909）；`observation_daban_opportunity` MAX=09-18(77)；`observation_seal_quality` 全表 **4**；`observation_sentiment` MAX=09-18（01:19:24）
- `pre_gate_signals`：09-16=**67** / 09-17=155 / 09-18=40 / 09-09=**553** / 09-04=**3**（01:19:24）
- `minute_bars.db`.`market_state_daily` COUNT=**17**（09-09..09-18 每日 1 行）（01:21:56）
- `money_flow_daily` COUNT=**11,314,004**（2016-01-04..2026-09-18）（01:22:12）
- `dragon_tiger_seat`(机构) 逐年 2016=**11,260** … 2026=**23,718**（01:24:55）
- `sim_trades` COUNT=**342**，净额≠0 = **0**；`sim_positions` COUNT=**0**（01:23:21）
- qfq 家族行数：`stock_daily_qfq` **11,433,567** / `_2018_tmp` **11,102,650** / `_new` **4,983,519** / `_2018_adj` **11,519,065** / `_adj` **5,351,968**（01:23:35）
- 文件：`.pipeline_done_*` **43 个** max=09-09_post；`structural_validation_state.json` mtime 09-07 02:16；`_backfill_star_volume_baostock.progress` mtime 09-12 12:49

## 7. 高价值新发现（建议立号）
1. **#104 是活体回归**：09-03 起 `turnover=0` 从 ~100/日跳到 **5,700+/日**（09-18=**97.7%**）；根因 `sina_client.py:974`；缓解脚本 `backup_task.bat:44` **失效**（09-17 仍有 **5,358 行** `turnover=0 且 amount>1e7` = 其目标集）。影响面比 #96 更广。
2. **`stock_daily_qfq` 09-18 仅 4,901 行**（09-17=6,878，−1,977）；WAL mtime 01:17 ⇒ 疑写入中途，建议盘后复核。
3. **#143 的 `_adj`/`_2018_adj`「必须保留」只有集合论依据** —— 全库 grep 无生产消费者（仅 3 个审计探针引用：`_probe_143_sample.py:25`/`_probe_146_gap.py:34`/`_probe_146_trend.py:44`）。
4. **`margin_trading` MAX(date)=2026-09-16** ⇒ 09-17/18 融券未入库。

## 8. 只读合规
未改任何文件；未写任何库（含 scratch）；未 git 写；未杀进程；未跑回测/回补。所有 DB 访问均为 `file:...?mode=ro` + `busy_timeout=5000` + `query_only=1`。`Get-ScheduledTaskInfo` 为只读查询。唯一一次重查询（ID `btdf2uiya`）因跨 11M×11M 表 JOIN 超 120s 移入后台，**已于 01:19:31 完成**，结果已并入 #104 作独立互证（不改变任何结论）。

---

## 【补充】作者终稿（2026-09-19 01:5x 收到）—— 比上面初次投递更细的关键增量

| 编号 | 终稿补的**关键**内容 |
|---|---|
| **#102** | **补生产调用方**：`trading_daemon.py:3118 / 3193 / 3212` —— **证明它真在生产在用**（初版只说「生产在用」未给行号）。完整表达式：`money_flow.py:438 return round(v/100,2) if abs(v)>1 else round(v,2)` ⇒ `\|v\|<=1` 时错 **100×**（v=1→1.0，应 0.01） |
| **#104** | 补 `:464`；并**订正原述数字**：合计 **64,043 行 / 6,787 只**（原述 51,554/5,932 **已过期**）|
| **#40** | **判定改写**为「**仍成立(机制) / 实例无法判定**」；机制 = `:215` 锁跳过即 `exit(0)` ⇒ Task Scheduler 记 `LastTaskResult=0` = **成功假象** |
| **#15** | 补调用方 `trading_daemon.py:597`；写入链细化 `policy_position.py:181→:194 _scrape_recent_news→:198-203→:138` |
| **#145** | 补 `factor_backtester.py:644-656`（掩码保护逐行核对属实）；「09-16 NULL 集超基线 ~5,199 行是**真股票非 ETF**」 |
| **#98** | 补 `stocks.py:185-205`（写回路径）；`TTL_24H(:154,:1041,:1095)` |
| **#99** | 补 `:275`（首调不 sleep）；`stocks.py:141` 新建 `SinaClient(300)` |
| **#48** | 补 `_urlopen(timeout=15)` |
| **#106** | 逐子项补行号：`sina_client.py:404` / `sqlite_cache.py:118-123` / `itick_client.py:181` / `:1041,:1095` / `tencent_client.py:48`+`baostock_client.py:153` / `akshare_client.py:263-267` |
| **#38** | `:214-215` |
| **#143** | 补「`_2018_tmp`/`_new` **子集 ⇒ 可归档**」的判据 |

### 终稿的计数（与初版一致，表述更清晰）

- **仍成立 17** · **✅已修 12** · **无法判定 5** · 合计 34（#143/#145 计入「已修/核实」）
- 终稿明确「**5 条无法判定**」= #53 #17 #55 #40(实例) #98(污染子项)

### 终稿补充的自律

> 「未调用 `risk_manager.check_market_breadth()` 本身（它**内部开非只读连接**），改为只读连接**复刻同一 SQL 逻辑**取等价证据。
> **`grep` 无输出前均已先 `ls` 确认文件存在。**」

---

## team-lead 抽验记录（本文件导出时补充）

**#96 端到端抽验（五跳代码链，全部走通）** @01:33:36：
```
analyze_commands.py:150   repo.get_daily_by_date(date.today())
  → repositories.py:96    select(StockDaily).where(StockDaily.date == d).limit(limit)
    → models.py:60-61     class StockDaily(Base): __tablename__ = "stock_daily"     ← ★
      → 实测 stock_daily 行数 11,580,600，pe_ttm/pb/total_mv/circ_mv 四列 NULL 均 = 11,580,600（100.0%）
        → analyze_commands.py:164-167   d.pe_ttm or 0 / d.pb or 0 / d.total_mv or 0 / d.circ_mv or 0
          → screening.py:67  total_mv >= min_market_cap*1e4    ← 恒 False
对照 stock_daily_qfq（同四列）：pe_ttm 21.4% / pb 3.8% / total_mv 3.1% / circ_mv 3.1% NULL
```
⇒ **该路径读的是 `stock_daily`，不是有数据的 `stock_daily_qfq`** ⇒ #96 **成立且为生产级**。

**附带（与 #100 同源）**：`analyze_commands.py:150` 用 `date.today()` 而非「最近交易日」⇒ 周末/节假日运行会短路到 `No daily data`（今日周六）。
