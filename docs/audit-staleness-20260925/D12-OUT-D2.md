# D12 批 · D2 片产出（人读）

> 范围：`logs/tmp_handoff/D12-IN-D2.json` 的 14 条，按 `(节, id)` 定位到 `docs/backlog-master-20260917.md` 的**那一行原文**。
> ⛔ 本批只读：未改账本 / `src/**` / 未跑 git 写 / ⛔ 未写记忆库。DB 全部 `uri=True` + `mode=ro`。
> ⚠ 引用一律 `文件:符号名`，⛔ 不写行号。

## 汇总

**分配 14 = 已判 14** · **A 11 · B 3 · C 0**

| 类 | id |
|---|---|
| **A · 补判据** | 51 · 53 · 55 · 56 · 57 · 14 · 18 · U6 · U17 · #139 · W25 |
| **B · 改判为记录/已裁决** | K4 · K6 · K7（三条同形，全为 `记录`） |
| **C · 判不了** | —（无） |

**一条也没闭**（close 不在本批授权面内）。

⭐ 本片最重要的三个实测结果（都会**改变上游判断**）：
1. **#51 上游「合盖动作判不了」是工具假象**：`powercfg -q SCHEME_CURRENT SUB_BUTTONS` 不显示 LIDACTION，但**同机注册表两条 Index 都在**，值 = `0x0/0x0` = 同机定义键逐字写的「Do nothing」⇒ **该条两个半边都已满足 ⇒ 今天就可闭**。
2. **#55 上游「无实体映射」不仅被证伪，还牵出一个真缺陷**：`news_sentiments.entities_json` **1823/2711 行不是合法 JSON**（写者 `src/data/pipeline.py` 用 `str(entities)` 落库，而 ORM 列注释写的是「Entities as JSON」）⇒ 任何 `json.loads` 消费方必抛。
3. **#56 / #51 各有一个「口径不钉死就双向错」的活样本**（详见 A 类 crit_check）。

---

## A 类（补判据）：命令 + 期望输出 +「它在什么输入下为假」

### 51 · OS 层 Modern Standby / 合盖未禁用
**判据（三条只读命令同时成立）**
1. `powercfg -a` → 「待机(S0 低电量待机)」在**「此系统上没有以下睡眠状态」**段（固件不支持）；「休眠」在同段。
2. `powercfg -q SCHEME_CURRENT SUB_SLEEP STANDBYIDLE` → 当前**交流/直流设置索引 = 0x00000000**（永不自动睡眠）。
3. `reg query 'HKLM\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes\<②打印的方案 GUID>\4f971e89-eebd-4455-a8de-9e59040e7347\5ca83367-6e45-459f-a27b-476b1d01c936' //s` → **ACSettingIndex=0x0 且 DCSettingIndex=0x0**；`0x0` 的语义由同机 `...\PowerSettings\...\5ca83367-...\0` 的 FriendlyName 逐字给出 = **「Do nothing」**。

**实测（今天）**：S0 低电量待机 = 固件不支持 · 休眠 = 尚未启用 · STANDBYIDLE = 0x0/0x0 · LIDACTION = **0x0/0x0** ⇒ **三条全中 ⇒ 可闭为「已满足」**。
**它在什么输入下为假**：STANDBYIDLE ≠ 0（自动睡眠回来）／LIDACTION 任一 Index ≠ 0（合盖会睡/休眠/关机）／`powercfg -a` 里「休眠」变成可用、或 S0 低电量待机变成固件支持（换机、更新固件后 Modern Standby 前提重新成立）／注册表键不存在或 `reg query` 返回非 0 ⇒ **判红（读不到 ≠ 没开启）**。
⛔ **不得**用 `powercfg -q SCHEME_CURRENT SUB_BUTTONS` 的空输出当「没有该设置」——这是 `powercfg` 对未在 UI 暴露的设置**不显示**的已知行为。

### 53 · `sim_trades` 净额≠0 但无持仓
**判据（脚本化后）**：分母 = `SELECT COUNT(*) FROM sim_positions`。分母 **= 0 ⇒ 输出 `SKIP(空表,无可查对象)`，⛔ 不许输出 PASS**；分母 > 0 ⇒ 输出 `mismatches`（net≠0 且该 (portfolio_id,symbol) 在 sim_positions 无行的组数），期望 **0**。
**实测**：83 组数量口径净额，**非零 = 0**（上游「26 只」复现不出）；金额口径非零 68 组、量级 +110/−162/−36 = 手续费残差；`sim_positions` = **0** 行；`sim_trades` 342 行、末笔 2026-09-14。
**它在什么输入下为假**：① 空表而输出 PASS（**空满足**，这正是它「永不可红」的机制）② 存在 net≠0 的组且其 symbol 无持仓行而脚本不报 ③ 分母>0 但脚本未区分「查过通过」与「没人可查」④ 脚本不存在（今天就是这状态）。**反向**：构造一组 net≠0 并删其持仓行，脚本必须变红。

### 55 · 「新闻无实体映射」
**判据**：分母先钉死 = `SELECT COUNT(*) FROM news_sentiments`（⚠ 数据在 **`news_sentiments`**，⛔ 不是 `news_articles`）。
① `SELECT COUNT(*) FROM news_sentiments WHERE entities_json IS NOT NULL AND entities_json<>'' AND json_valid(entities_json)=0` ⇒ 期望 **0**；
② 覆盖率 = 含 `type='stock_code'` 的行数 ÷ 全表行数 ⇒ 期望 **≥ 2.4%**（现基线），**分母 < 100 行 ⇒ SKIP 不 PASS**。
**实测**：2711 行；**json_valid=0 → 1823**；`json.loads` 成功仅 888/2711；type 分布 money 7857 / percentage 1095 / government 253 / **stock_code 81**；含 stock_code 的行 **64/2711 = 2.4%**。
**它在什么输入下为假**：① `json_valid=0` > 0（**今天成立 ⇒ 红**，根因 `src/data/pipeline.py` 的 `entities_json=str(entities)`）② 覆盖率跌破 2.4%（**放松方向** —— 只断言「有抽取器」会对此失明）③ 分母 < 100 而行数判 PASS（空满足）。**反向**：把 `str()` 换回 `json.dumps()`，①必须变绿。

### 56 · 「鳄鱼盘后 5 笔 BUY 从未回测」
**判据**：分母 = `agent_memories` 中 context 含 `check_date` 且**已到期**的行数；分子 = 其中含 `actual_change_tn` 的行数。判据 = **已到期而缺 `actual_change_tn` 的行数 = 0**，同屏打印分母（分母=0 ⇒ SKIP）。到期口径以 `src/agent/memory.py:backfill_tn_outcomes(horizon_days=3)` 自己写的为准，⛔ 不许两处各写一个。
**实测**：含 `check_date` 共 **23** 条；`≤ 今天` 20 条，其中缺 `actual_change_tn` = **5**（check_date 全为 2026-09-25）；`< 今天` 口径则缺 **0** 条 ⇒ **同一份数据两个答案**。键名 `tn_backfilled` = 15、`actual_change_tn` = 15（**上游转述正确**，两键都在）。`portfolio_id=2` 的 BUY 小时分布 00:3/09:8/10:15/11:14/13:9/14:33 ⇒ **hour≥15 = 0**，「那 5 笔」在成交表里定位不到（上游判断复现）。
**它在什么输入下为假**：① 已到期而缺的行 > 0；② **到期口径不钉死 ⇒ 双向错**（见上，5 vs 0）；③ 分母=0 时判 PASS（空满足）；④ 回填通路无调用方也会红。

### 57 · 猎豹全宇宙轮转 vs replay 宇宙模型
**判据**：① 对拍（同一交易日内逐 tick 比较 replay 扫描池 与 实盘 `_acct_tick` 相位下 `_is_full_scan` 分支所选池）⇒ MISMATCH 次数期望 **0**；② **自证**：把**旧模型**（固定有界池）喂进同一对拍 ⇒ 必须 MISMATCH **> 0**；③ 该日猎豹 `_is_full_scan=True` 的 tick 数 **> 0**。三条同时成立才算前提已修。
**实测（只读读码）**：`src/replay/universe.py` 模块 docstring 逐字「750 轮转是鳄鱼(portfolio_2)行为，**猎豹稳态只跑核心扫描**」；而 `src/agent/trading_daemon.py:TradingDaemon.__init__` 里 `_acct_tick` 的注释逐字「`_tick_counter % 10 == 0` 只有其中一个账户能命中，另一个**永远轮不到全扫**」（实盘注释自己把旧写法判死），现行码 `_full_phase = 0 if portfolio_2 else FULL_SCAN_EVERY_N // 2` ⇒ **两账户各自每 10 个自己的 tick 全扫一次**。
**它在什么输入下为假**：① MISMATCH>0；② 旧模型喂进去也输出 0 ⇒ **对拍恒真，判据作废**；③ 猎豹全扫 tick 数 = 0 而 MISMATCH=0 ⇒ **空满足**（两边都不跑全扫当然一致）；④ 读不到 `_acct_tick` 时静默返回 0 ⇒ 判红。

### 14 · 期货分钟线无人消费（未立项）
**判据**：`grep -rn "futures_minute" src/ scripts/ --include=*.py` 的**每个命中文件**归类到 {写入方 / 哨兵·注册表·一次性探针 / **分析消费**}；判据 = **分析消费 ≥ 1** 且其产出进入因子/信号/对外接口。行数**一律现算**（⛔ 不写「699 万」——已实测腐烂约 8 倍）。
**实测**：引用 **6** 个文件，全部非分析消费——`src/data/market/futures_minute.py`(写) · `scripts/pull_all_futures_minute.py`(写) · `scripts/longrun_sentinel.py`(哨兵 tol=12) · `scripts/data_source_registry.py`(到期登记) · `scripts/_scan_series_dup.py`(一次性探针) · `scripts/_verify_longrun_sentinel_0919.py`(一次性验收) ⇒ **分析消费 = 0**。表实测 **56,632,579** 行 / 88 symbol。
**它在什么输入下为假**：① 全部落前两类（今天正是 ⇒ 红）② 把健康检查的 `COUNT(*)` 当消费方 ⇒ 假绿（清单须写明「产出进入因子/信号路径」才计）③ 分母=0 时 SKIP 不 PASS ④ grep 因非交互 shell 无 globstar 静默返回空（本仓已实测过这类静默失败）⇒ **空输出判红不判绿**。**反向**：新增一个真消费方 ⇒ 可闭。

### 18 · `.pipeline_done_*` 停在 09-09
**判据**：① **陈旧标记数 = 0** —— `find /d/FinAgentData -maxdepth 1 -name '.pipeline_done_*'` 中，文件名日期 ≠ 当日 `most_recent_trading_day` 的个数；② **引用面 = 1** —— `grep -rn "pipeline_done" src/ scripts/ --include=*.py` 的命中数（即「将来有东西靠它去重而重复执行」的风险面）。
**实测**：writer 只有 **1** 处（`src/cli/app.py:run_daily` 的 `marker = marker_dir / f".pipeline_done_{dt}_{_session}"`，`dt = get_calendar().most_recent_trading_day()` ⇒ **只对当日生效**）；文件 **43** 个、每日期 2 个(pre/post)、max = 2026-09-09 ⇒ **43 个全是陈旧文件，有效标记 0**。
⚠ 因此「残留机制」的真意仅是**陈旧文件**，守卫本身对当日仍是有效的（历史日期的标记永不被读到）。
**它在什么输入下为假**：① 陈旧标记 > 0（今天成立 ⇒ 红）② 引用面 ≥ 2（出现第二个消费者 ⇒ 必须重审）③ `find` 空输出/目录不存在而判 PASS（**读不到 ≠ 已清理**）⇒ 判红。

### U6 · 闸门「从未触发」
**判据**：分母**必须先钉死并写进判据**（上游写 22、我用另一口径测得 25 ⇒ 换口径即换答案）：① 枚举 = `grep -rno '_log_gate_rejections\?([^,]*,\s*"[a-z0-9_]*"' src/agent/trading_daemon.py` 去重；② 逐 gate 在**全部落点**查触发证据（`gate_rejections.gate` / `_log_gate_rejections_bulk` 落点 / 快照前落点）；③ 判据 = **未分类数 = 0**，每个 gate 二选一：(a) 有触发证据（计数+最近日期）或 (b) 有「不可达」论证（引用代码路径）。
**实测**：call-site gate 名去重 = **25** 个；`gate_rejections` 3579 行 / **9** 个 gate 非零（factor_graveyard 3084 · t1_no_position 378 · chase_tail_filter 81 · ST 21 · board_lot 9 · chase_filter 3 · t1_qty 1 · min_trade_value_shrink 1 · circuit_breaker 1）⇒ **16 个待分类**。另 `src/agent/attribution.py` 与 `scripts/freshness_sentinel.py` 也引用该表。
**它在什么输入下为假**：① 存在 gate 既无触发证据又无不可达论证 ② 分母 = 0（正则失配/globstar 静默空）⇒ 判红 ③ **只查 `gate_rejections` 一条通路就下「从未触发」**（本仓已实测另有两条落点）⇒ 单通路结论必须标「未核」 ④ 表空时把「表空」读成「闸门都健康」= 空满足。

### U17 · `limit_board_ladder` 的消费者
**判据**：① 每个命中点归类到 {写入方 / 运维·哨兵·验收 / **分析消费**}；② 若分析消费 = 0 ⇒ 必须有一条**机器可读**登记（形状照 `scripts/data_source_registry.py:DATA_SOURCES`，带 `status` 枚举字段）**且该 status 被至少一个脚本读取并输出**。判据 = 「分析消费 ≥1」或「登记存在且其 status 有真实消费者」。
**实测**：命中 7 处 —— `src/data/market/limit_board_ladder.py`(写) · `src/agent/scheduler.py`(注释) · `src/web_server.py`(采集 `collect` + A16 产出声明) · `scripts/freshness_sentinel.py`(新鲜度 trade_date/tol=0) · `scripts/post_deploy_verify.py`(查询 + **自带 CREATE TABLE/INSERT fixture**) ⇒ **分析消费 = 0**；运维/哨兵/验收 ≥3 ⇒ 「无消费者」字面已证伪、「有分析消费者」仍不成立。
**它在什么输入下为假**：① 标了「原料层」而**没有任何脚本读这个标签** ⇒ **空满足**（上游 D9-① 指出的正是这个坑）② 引用点数 = 0（正则失配）⇒ 判红 ③ 把 `post_deploy_verify` 的**测试桩**当生产消费方 ⇒ 假绿（清单须写明命中点属测试桩还是生产路径）。**反向**：出现一个读该表并产出因子/信号的调用点 ⇒ 可闭。

### #139 · 08-10 `sim_trades` 可归因性永久丢失
**判据**：**防重演半 = 已达成**；**标注半 = 待做**：① `grep -rn "2026-08-10" src/ scripts/ --include=*.py` ⇒ 期望 ≥1 且命中处是**可被程序读取的数据**（模块级常量 / JSON / 库表行），⛔ 注释不算；② **消费者自证**：注入一条 2026-08-10 的成交行后，对账脚本必须报「不可归因日」而不是普通差异。
**实测**：全仓 **0 处**引用（复现上游）；`clean_trades.py` 模块 docstring 逐字「手动运维脚本…⚠ **禁止接入调度(.bat/计划任务)**, 手动运行」+ `if os.environ.get("FINAGENT_SCHEDULED") == "1": raise SystemExit(...)`，两处 DELETE 仍在。
**它在什么输入下为假**：① 命中 0 处（今天成立 ⇒ 红）② 命中处是注释 ⇒ 不算（**grep 命中 ≠ 代码存在**）③ 清单存在但零消费者 ⇒ 死代码 ④ 防重演半的**反向**：docstring 禁用语或 `FINAGENT_SCHEDULED` 守卫被删即判红 ⑤ 注入后脚本仍按普通差异报 ⇒ 清单没被真正消费。

### W25 · 日历残留风险
**判据**：把两条自标「未核」各换成一个**可复算的数**（写命令，⛔ 不写数）：① **分歧天数** = 窗口内（周一至周五 且 #1 `trading_calendar.json` 判非交易日）的天数；② **日历 vs 库内实测** = `trading_calendar.json` 中 `date <= today` 的交易日里不在 `stock_daily` 出现的日期数，期望 **0**（或逐条解释）。判据 = ①给出数并落账本（带日期）② = 0。
**实测**：日历 8797 条 / 1990-12-19→2026-12-31。① 2026 年周一至周五 **261** 天、JSON 判交易日 242 ⇒ 分歧 = **19 天**（2026-01-01/01-02/02-16..02-23/04-06/05-01/05-04/05-05 …）。② 2026-01-01..09-25 的 **178** 个 JSON 交易日**全部**在 `stock_daily` 有行，差集 **0**。③ `scheduler._is_trading_day` 逐字：超时/异常后 `return d.weekday() < 5`（退避期内走周几兜底，只缓存成功答案——docstring 自己承认该兜底在节假日是错的）。
**它在什么输入下为假**：① ②出现「JSON 说交易日 / 库里无行 / 该日已过」⇒ 红；② ①的分母（周一至周五数）为 0 而分歧报 0 ⇒ 空满足，**必须同屏打印分母**；③ 把 #2 换成 #1 的「优化」会让判据在「日历故障 + 节假日」方向上失明 ⇒ **判据必须键在 #2 上**（该条自己的方法资产，⛔ 不改）；④ JSON 不存在/解析失败 ⇒ 判红。

---

## B 类（改判）：为什么它们永远不会有「做完」这一天

### K4 · 工具层摩擦（ETF 跟踪误差/申赎费/成分调整）→ `记录`
该行**判据栏自己逐字写着**「现在**只标注缺口，不盲加**；走 ETF 落地时才加一层成本」—— 它的「做完」被它自己定义成「**不做**」⇒ 永无做完这一天。触发条件（ETF 落地）属**尚未出现的零对象**（K11）：一出现即激活，届时若已被闭则**无人知**。
**出处**：账本 §24 K4 行原文 · 同节 **K5 已标 `✅ 已结`**（记录类的另一种收口写法：把「无需动作」写成已结，而不是挂在 `⏳`）· `W30②`/`W35①`（`⏳ 登记` 与 `⏳ 待办` 共符号 ⇒ 被自动汇总计入未收口，本仓已实测这条系统性虚高）。

### K6 · Level-2 逐笔 = 数据层硬缺口 → `记录`
判据栏逐字「记为**能力边界**；**无数据源则不立项**」—— 「记」是动作本身，落笔即完；而条目的存活条件（无 Level-2 数据源）可以**永远成立**。K11 零对象类：数据源一出现就应激活 ⇒ 不能闭。
**出处**：账本 §24 K6 行原文 · 同行状态标记 `⏳ 边界` · `W30②`。

### K7 · 财务附注层 = 维度缺口 → `记录`
判据栏逐字「**只登记，不立项**（非结构化，采集成本高）」—— 同 K4/K6，自陈即无动作，且「非结构化+成本高」这个前提不会自行消失。
**出处**：账本 §24 K7 行原文 · 同行状态标记 `⏳ 登记` · `W35①` 建议的「🧊 已裁决（设计如此）」标记。
⛔ **三行应一并改标记，不是删掉**（它们是「必须留下」清单的成员）。

---

## C 类（判不了）

**无。** 本片 14 条中，11 条能给出可跑且**当前可红**的判据，3 条是自陈无动作的登记记录。

---

## ⚠ 我复核过的上游判据：哪些其实是【可空满足 / 恒真 / 单向】

1. **#53「净额≠0 但无持仓」= 可空满足（现存实例）**：`sim_positions` **0 行** ⇒ 该检查**零对象也通过**。实测：数量口径 83 组非零 = 0。⇒ 判据必须改成三态（SKIP/PASS/FAIL）。
2. **#51「合盖动作判不了」= 工具假象被当成缺项（不是空满足，是**假阴性**）**：`powercfg -q SCHEME_CURRENT SUB_BUTTONS` **不显示** LIDACTION，而上游据此写「本活动方案里未暴露该设置项 ⇒ 判不了」；同机注册表 `...\PowerSchemes\85d583c5-...\4f971e89-...\5ca83367-...` 的 **ACSettingIndex=0x0 / DCSettingIndex=0x0 都在**，且定义键 `\0` 的 FriendlyName 逐字「Do nothing」⇒ **判得了，且结论是「已关」**。⚠ 同族风险：**任何「某工具的输出里没有」都不能直接当「该设置不存在」**。
3. **#56 到期口径未钉死 ⇒ 双向错**：`check_date ≤ 今天` 缺 5 行、`< 今天` 缺 0 行。上游只写「15 条回填记录」而没写口径 ⇒ 换口径即换结论。**这不是空满足，是「口径可任选」⇒ 任一方向都能被满足**。
4. **#14 判据数字腐烂 8 倍**：账本「699 万根」= 09-17 抢拉前的快照，实测 **56,632,579** 行（`pull_all_futures_minute.py` 的文件头自己还写着「已 699 万根」）⇒ 按本仓规矩，判据里应写**派生命令**而不是数字。
5. **#55「无实体映射」被证伪，且真缺陷在别处**：抽取器存在（`src/data/news/nlp_pipeline.py:extract_entities`，4 类含 stock_code），覆盖率 2.4%；同时 **`entities_json` 1823/2711 行不是合法 JSON** ⇒ 任何 `json.loads` 消费方必抛（`src/data/pipeline.py` 用 `str(entities)` 落库）。⚠ 该表**无生产消费者**（全仓只有 ORM 引用）。
6. **U6 上游数 22 / 我测得 25 = 口径未写明**：我没有推翻它的数（`grep -rho` 与「抽 `_log_gate_rejection*` 第 2 参数」是两个量）⇒ ⚠ **两个数都可能对，但判据必须钉死枚举命令**，否则下一个人换口径就换答案。我**未核**它的 grep 原文，故只报口径差，⛔ 不报「上游错」。
7. **U17 的选项 (b)「明确标为原料层」可被空满足**（上游 D9-① 已指出，我复核**成立**）：我实测分析消费 = 0，而运维/哨兵/验收 ≥3 处。⇒ 判据必须要求**标签本身有消费者**，否则等于「不做任何事也算完成」。
8. **#57 上游判据腐烂（未被列为 D12 但同族）**：`src/replay/universe.py` 的模块 docstring 断言「猎豹稳态只跑核心扫描」，而实盘 `_acct_tick` 的注释逐字说旧写法「另一个账户永远轮不到全扫」⇒ **被断言的行为与断言相反**，故「用 replay 回测」这条路线在模型修好前不可能产出有效结论。

---

## 覆盖自查

**分配 = 已读 = 已判（三数相等）**

| 项 | 数 |
|---|---|
| 分配（`D12-IN-D2.json` 条数） | **14** |
| 已读（按 `(节, id)` 在账本中定位到原文的行数） | **14** |
| 已判（写入 `D12-OUT-D2.json` 的条数） | **14** |
| `id` 与 `sec` 与输入逐条逐字一致 | **14/14**（脚本核对） |
| A / B / C | **11 / 3 / 0** |

**异常**：
- 无凭据打印（本片未触碰 `.env` / 未整对象 dump）。
- 未写记忆库、未改账本 / `src/**`、未跑 git 写；DB 全部 `mode=ro`。
- ⚠ 一处**只读但非命令**的探查：`reg query` 与 `powercfg`（读系统配置，未做任何 `powercfg /set*`）。
- ⚠ 一处**未核并已标注**：U6 上游的 `grep -rho 去重=22` 原文我没复跑其确切命令，只报口径差。
- ⚠ 一处**借用了本机的独立口径**（W25 的「日历 vs 库内实测」用 `stock_daily` 当 oracle，而不是去问 akshare）—— 这是**有意的**：akshare 调用会走网络且 `SinaClient(cache_enabled=True)` 会写缓存，与「只读铁律」冲突；`stock_daily` 是**离线且独立**的实测证据。
